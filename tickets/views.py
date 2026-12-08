from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils.decorators import method_decorator
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, TemplateView, UpdateView

from accounts.decorators import app_admin_required, has_app_admin_access
from accounts.models import UserProfile
from organization.models import Sector

from .forms import (
    PriorityForm,
    StatusForm,
    TicketAttachmentForm,
    TicketCommentForm,
    TicketForm,
    TicketInteractionForm,
    TicketRoutingForm,
    TicketSectorForm,
)
from .models import Priority, Ticket, TicketAttachment, TicketComment, TicketInteraction, TicketRouting, TicketStatus


def _tickets_visible_to(user):
    queryset = Ticket.objects.all()
    if has_app_admin_access(user):
        return queryset
    sector_ids = UserProfile.objects.filter(user=user).values_list('sectors', flat=True)
    return queryset.filter(
        Q(requester=user) | Q(assignee=user) | Q(sectors__in=sector_ids)
    ).distinct()


def _filtered_tickets(user, params):
    queryset = _tickets_visible_to(user).select_related(
        'requester', 'assignee', 'priority', 'status'
    ).prefetch_related('sectors')
    query = params.get('q', '').strip()
    status = params.get('status', '')
    priority = params.get('priority', '')

    if query:
        queryset = queryset.filter(
            Q(title__icontains=query)
            | Q(description__icontains=query)
            | Q(requester__username__icontains=query)
        )
    if status:
        queryset = queryset.filter(status_id=status)
    if priority:
        queryset = queryset.filter(priority_id=priority)
    return queryset


class VisibleTicketRelatedMixin:
    def get_queryset(self):
        return super().get_queryset().filter(
            ticket__in=_tickets_visible_to(self.request.user)
        )


class TicketListView(LoginRequiredMixin, ListView):
    model = Ticket
    template_name = 'tickets/ticket_list.html'
    context_object_name = 'tickets'
    paginate_by = 10

    def get_queryset(self):
        return _filtered_tickets(self.request.user, self.request.GET)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['status_choices'] = TicketStatus.objects.all()
        context['priority_choices'] = Priority.objects.all()
        return context


class TicketKanbanView(LoginRequiredMixin, TemplateView):
    template_name = 'tickets/ticket_kanban.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        statuses = list(TicketStatus.objects.all())
        tickets_by_status = {status.pk: [] for status in statuses}

        for ticket in _filtered_tickets(self.request.user, self.request.GET):
            tickets_by_status[ticket.status_id].append(ticket)

        context['board_columns'] = [
            {
                'status': status,
                'tickets': tickets_by_status[status.pk],
                'count': len(tickets_by_status[status.pk]),
            }
            for status in statuses
        ]
        context['status_choices'] = statuses
        context['priority_choices'] = Priority.objects.all()
        context['can_manage_ticket_status'] = has_app_admin_access(self.request.user)
        return context


@login_required
@require_POST
def TicketStatusChangeView(request, pk):
    ticket = get_object_or_404(_tickets_visible_to(request.user), pk=pk)
    if (
        ticket.requester_id != request.user.pk
        and ticket.assignee_id != request.user.pk
        and not has_app_admin_access(request.user)
    ):
        raise PermissionDenied(
            'Somente o solicitante, o responsável ou um administrador pode alterar o status.'
        )

    try:
        target_status = TicketStatus.objects.get(pk=request.POST.get('status'))
    except (TicketStatus.DoesNotExist, TypeError, ValueError):
        return JsonResponse(
            {'ok': False, 'error': 'Selecione um status válido.'},
            status=400,
        )

    with transaction.atomic():
        ticket = Ticket.objects.select_for_update().select_related('status').get(pk=ticket.pk)
        previous_status = ticket.status
        if previous_status.pk != target_status.pk:
            ticket.status = target_status
            ticket.save(update_fields=['status', 'updated_at'])
            TicketInteraction.objects.create(
                ticket=ticket,
                author=request.user,
                interaction_type=TicketInteraction.InteractionType.STATUS,
                description=(
                    f'Status alterado de "{previous_status.name}" '
                    f'para "{target_status.name}" no quadro Kanban.'
                ),
            )

    return JsonResponse({
        'ok': True,
        'status_id': target_status.pk,
        'status_name': target_status.name,
    })


class TicketDetailView(LoginRequiredMixin, DetailView):
    model = Ticket
    template_name = 'tickets/ticket_detail.html'

    def get_queryset(self):
        return _tickets_visible_to(self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['comment_form'] = TicketCommentForm()
        context['interaction_form'] = TicketInteractionForm()
        context['attachment_form'] = TicketAttachmentForm()
        context['sector_form'] = TicketSectorForm(instance=self.object)
        routing_form = TicketRoutingForm()
        routing_form.fields['target_sector'].queryset = Sector.objects.all().order_by('name')
        context['routing_form'] = routing_form
        context['available_sectors'] = Sector.objects.all().order_by('name')
        profile = getattr(self.request.user, 'profile', None)
        user_sector_ids = set(profile.sectors.values_list('pk', flat=True)) if profile else set()
        ticket_sector_ids = set(self.object.sectors.values_list('pk', flat=True))
        context['can_assume_ticket'] = (not self.object.assignee) and (
            has_app_admin_access(self.request.user)
            or bool(user_sector_ids & ticket_sector_ids)
        )
        return context


class TicketCreateView(LoginRequiredMixin, CreateView):
    model = Ticket
    form_class = TicketForm
    template_name = 'tickets/ticket_form.html'

    def form_valid(self, form):
        form.instance.requester = self.request.user
        return super().form_valid(form)


class TicketUpdateView(LoginRequiredMixin, UpdateView):
    model = Ticket
    form_class = TicketForm
    template_name = 'tickets/ticket_form.html'

    def get_queryset(self):
        return _tickets_visible_to(self.request.user)

    def dispatch(self, request, *args, **kwargs):
        ticket = self.get_object()
        if ticket.requester != request.user and not has_app_admin_access(request.user):
            raise PermissionDenied('Somente o solicitante que abriu o chamado pode alterar suas informações base.')
        return super().dispatch(request, *args, **kwargs)


class TicketDeleteView(LoginRequiredMixin, DeleteView):
    model = Ticket
    template_name = 'tickets/ticket_confirm_delete.html'
    success_url = reverse_lazy('tickets:list')

    def get_queryset(self):
        return _tickets_visible_to(self.request.user)

    def dispatch(self, request, *args, **kwargs):
        ticket = self.get_object()
        if ticket.requester != request.user and not has_app_admin_access(request.user):
            raise PermissionDenied('Somente o solicitante que abriu o chamado pode excluir este chamado.')
        return super().dispatch(request, *args, **kwargs)


@method_decorator(app_admin_required, name='dispatch')
class PriorityListView(LoginRequiredMixin, ListView):
    model = Priority
    template_name = 'tickets/priority_list.html'
    context_object_name = 'priorities'


@method_decorator(app_admin_required, name='dispatch')
class PriorityCreateView(LoginRequiredMixin, CreateView):
    model = Priority
    form_class = PriorityForm
    template_name = 'tickets/priority_form.html'
    success_url = reverse_lazy('tickets:priorities')


@method_decorator(app_admin_required, name='dispatch')
class PriorityUpdateView(LoginRequiredMixin, UpdateView):
    model = Priority
    form_class = PriorityForm
    template_name = 'tickets/priority_form.html'
    success_url = reverse_lazy('tickets:priorities')


@method_decorator(app_admin_required, name='dispatch')
class PriorityDeleteView(LoginRequiredMixin, DeleteView):
    model = Priority
    template_name = 'tickets/priority_confirm_delete.html'
    success_url = reverse_lazy('tickets:priorities')


class TicketCommentCreateView(LoginRequiredMixin, CreateView):
    model = TicketComment
    form_class = TicketCommentForm

    def form_valid(self, form):
        form.instance.ticket = get_object_or_404(
            _tickets_visible_to(self.request.user), pk=self.kwargs['pk']
        )
        form.instance.author = self.request.user
        return super().form_valid(form)

    def get_success_url(self):
        return reverse('tickets:detail', kwargs={'pk': self.kwargs['pk']})


class TicketCommentUpdateView(VisibleTicketRelatedMixin, LoginRequiredMixin, UpdateView):
    model = TicketComment
    form_class = TicketCommentForm
    template_name = 'tickets/comment_form.html'

    def dispatch(self, request, *args, **kwargs):
        comment = self.get_object()
        if not has_app_admin_access(request.user) and comment.author != request.user and comment.ticket.requester != request.user:
            raise PermissionDenied('Você não pode alterar este comentário.')
        return super().dispatch(request, *args, **kwargs)

    def get_success_url(self):
        return reverse('tickets:detail', kwargs={'pk': self.object.ticket_id})


class TicketCommentDeleteView(VisibleTicketRelatedMixin, LoginRequiredMixin, DeleteView):
    model = TicketComment
    template_name = 'tickets/comment_confirm_delete.html'

    def dispatch(self, request, *args, **kwargs):
        comment = self.get_object()
        if not has_app_admin_access(request.user) and comment.author != request.user and comment.ticket.requester != request.user:
            raise PermissionDenied('Você não pode excluir este comentário.')
        return super().dispatch(request, *args, **kwargs)

    def get_success_url(self):
        return reverse('tickets:detail', kwargs={'pk': self.object.ticket_id})


class TicketInteractionCreateView(LoginRequiredMixin, CreateView):
    model = TicketInteraction
    form_class = TicketInteractionForm

    def form_valid(self, form):
        form.instance.ticket = get_object_or_404(
            _tickets_visible_to(self.request.user), pk=self.kwargs['pk']
        )
        form.instance.author = self.request.user
        return super().form_valid(form)

    def get_success_url(self):
        return reverse('tickets:detail', kwargs={'pk': self.kwargs['pk']})


class TicketInteractionUpdateView(VisibleTicketRelatedMixin, LoginRequiredMixin, UpdateView):
    model = TicketInteraction
    form_class = TicketInteractionForm
    template_name = 'tickets/interaction_form.html'

    def get_success_url(self):
        return reverse('tickets:detail', kwargs={'pk': self.object.ticket_id})


class TicketInteractionDeleteView(VisibleTicketRelatedMixin, LoginRequiredMixin, DeleteView):
    model = TicketInteraction
    template_name = 'tickets/interaction_confirm_delete.html'

    def get_success_url(self):
        return reverse('tickets:detail', kwargs={'pk': self.object.ticket_id})


class TicketAttachmentCreateView(LoginRequiredMixin, CreateView):
    model = TicketAttachment
    form_class = TicketAttachmentForm

    def form_valid(self, form):
        form.instance.ticket = get_object_or_404(
            _tickets_visible_to(self.request.user), pk=self.kwargs['pk']
        )
        form.instance.uploaded_by = self.request.user
        return super().form_valid(form)

    def get_success_url(self):
        return reverse('tickets:detail', kwargs={'pk': self.kwargs['pk']})


class TicketAttachmentUpdateView(VisibleTicketRelatedMixin, LoginRequiredMixin, UpdateView):
    model = TicketAttachment
    form_class = TicketAttachmentForm
    template_name = 'tickets/attachment_form.html'

    def dispatch(self, request, *args, **kwargs):
        attachment = self.get_object()
        if not has_app_admin_access(request.user) and attachment.uploaded_by != request.user and attachment.ticket.requester != request.user:
            raise PermissionDenied('Você não pode alterar este anexo.')
        return super().dispatch(request, *args, **kwargs)

    def get_success_url(self):
        return reverse('tickets:detail', kwargs={'pk': self.object.ticket_id})


class TicketAttachmentDeleteView(VisibleTicketRelatedMixin, LoginRequiredMixin, DeleteView):
    model = TicketAttachment
    template_name = 'tickets/attachment_confirm_delete.html'

    def dispatch(self, request, *args, **kwargs):
        attachment = self.get_object()
        if not has_app_admin_access(request.user) and attachment.uploaded_by != request.user and attachment.ticket.requester != request.user:
            raise PermissionDenied('Você não pode excluir este anexo.')
        return super().dispatch(request, *args, **kwargs)

    def get_success_url(self):
        return reverse('tickets:detail', kwargs={'pk': self.object.ticket_id})


@method_decorator(app_admin_required, name='dispatch')
class StatusListView(LoginRequiredMixin, ListView):
    model = TicketStatus
    template_name = 'tickets/status_list.html'
    context_object_name = 'statuses'


@method_decorator(app_admin_required, name='dispatch')
class StatusCreateView(LoginRequiredMixin, CreateView):
    model = TicketStatus
    form_class = StatusForm
    template_name = 'tickets/status_form.html'
    success_url = reverse_lazy('tickets:statuses')


@method_decorator(app_admin_required, name='dispatch')
class StatusUpdateView(LoginRequiredMixin, UpdateView):
    model = TicketStatus
    form_class = StatusForm
    template_name = 'tickets/status_form.html'
    success_url = reverse_lazy('tickets:statuses')


@method_decorator(app_admin_required, name='dispatch')
class StatusDeleteView(LoginRequiredMixin, DeleteView):
    model = TicketStatus
    template_name = 'tickets/status_confirm_delete.html'
    success_url = reverse_lazy('tickets:statuses')


class TicketSectorUpdateView(LoginRequiredMixin, UpdateView):
    model = Ticket
    form_class = TicketSectorForm
    template_name = 'tickets/ticket_sectors.html'

    def get_queryset(self):
        return _tickets_visible_to(self.request.user)

    def dispatch(self, request, *args, **kwargs):
        ticket = self.get_object()
        if not has_app_admin_access(request.user) and ticket.assignee != request.user:
            raise PermissionDenied('Somente o responsável ou um administrador pode alterar os setores envolvidos.')
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        ticket = form.instance
        old_sectors = set(Ticket.objects.get(pk=ticket.pk).sectors.all())
        response = super().form_valid(form)
        new_sectors = set(ticket.sectors.all())
        added = new_sectors - old_sectors
        removed = old_sectors - new_sectors

        for sector in removed:
            TicketRouting.objects.filter(ticket=ticket, target_sector=sector).delete()
            TicketRouting.objects.filter(ticket=ticket, source_sector=sector).delete()

        for sector in added:
            if not TicketRouting.objects.filter(ticket=ticket, target_sector=sector).exists():
                previous_route = TicketRouting.objects.filter(ticket=ticket).order_by('-created_at').first()
                source_sector = previous_route.target_sector if previous_route else None
                TicketRouting.objects.create(
                    ticket=ticket,
                    author=self.request.user,
                    source_sector=source_sector,
                    target_sector=sector,
                    note='Setor adicionado à linha de resolução.',
                )

        descriptions = []
        if added:
            descriptions.append('Setores anexados: ' + ', '.join(sector.name for sector in sorted(added, key=lambda item: item.name)))
        if removed:
            descriptions.append('Setores removidos: ' + ', '.join(sector.name for sector in sorted(removed, key=lambda item: item.name)))
        if descriptions:
            TicketInteraction.objects.create(
                ticket=ticket,
                author=self.request.user,
                interaction_type=TicketInteraction.InteractionType.ATRIBUICAO,
                description='; '.join(descriptions),
            )
        return response

    def get_success_url(self):
        return reverse('tickets:detail', kwargs={'pk': self.object.pk})


@login_required
def TicketSectorRemoveView(request, pk, sector_id):
    ticket = get_object_or_404(_tickets_visible_to(request.user), pk=pk)
    if request.method != 'POST':
        raise PermissionDenied
    if not has_app_admin_access(request.user) and ticket.assignee != request.user:
        raise PermissionDenied('Somente o responsável ou um administrador pode alterar os setores envolvidos.')

    sector = get_object_or_404(ticket.sectors, pk=sector_id)
    ticket.sectors.remove(sector)
    TicketRouting.objects.filter(ticket=ticket, target_sector=sector).delete()
    TicketRouting.objects.filter(ticket=ticket, source_sector=sector).delete()

    TicketInteraction.objects.create(
        ticket=ticket,
        author=request.user,
        interaction_type=TicketInteraction.InteractionType.ATRIBUICAO,
        description=f'Setor removido: {sector.name}',
    )
    return redirect('tickets:detail', pk=ticket.pk)


@login_required
def TicketAssumeView(request, pk):
    ticket = get_object_or_404(_tickets_visible_to(request.user), pk=pk)
    if request.method != 'POST':
        raise PermissionDenied
    if ticket.assignee:
        raise PermissionDenied('Este chamado já possui um responsável.')

    profile = getattr(request.user, 'profile', None)
    if not has_app_admin_access(request.user):
        if not profile:
            raise PermissionDenied('Seu perfil não está associado a um setor.')
        matching_sector = profile.sectors.filter(pk__in=ticket.sectors.values_list('pk', flat=True)).first()
        if not matching_sector:
            raise PermissionDenied('Você não pertence ao setor responsável por este chamado.')

    ticket.assignee = request.user
    ticket.save(update_fields=['assignee', 'updated_at'])

    source_sector = None
    if not has_app_admin_access(request.user):
        source_sector = matching_sector
    TicketRouting.objects.create(
        ticket=ticket,
        author=request.user,
        source_sector=None,
        target_sector=source_sector or ticket.sectors.first(),
        note='Chamado assumido pelo responsável.',
    )
    TicketInteraction.objects.create(
        ticket=ticket,
        author=request.user,
        interaction_type=TicketInteraction.InteractionType.ATRIBUICAO,
        description=f'Chamado assumido por {request.user.get_full_name() or request.user.username}.',
    )
    return redirect('tickets:detail', pk=ticket.pk)


@login_required
def TicketRoutingView(request, pk):
    ticket = get_object_or_404(_tickets_visible_to(request.user), pk=pk)
    if request.method != 'POST':
        raise PermissionDenied
    if not has_app_admin_access(request.user) and ticket.assignee != request.user:
        raise PermissionDenied('Somente o responsável ou um administrador pode encaminhar o chamado.')

    form = TicketRoutingForm(request.POST)
    form.fields['target_sector'].queryset = Sector.objects.all().order_by('name')
    if not form.is_valid():
        return redirect('tickets:detail', pk=ticket.pk)

    target_sector = form.cleaned_data['target_sector']
    note = form.cleaned_data['note']

    profile = getattr(request.user, 'profile', None)
    source_sector = profile.sectors.filter(pk__in=ticket.sectors.values_list('pk', flat=True)).first() if profile else None

    ticket.sectors.add(target_sector)
    ticket.assignee = None
    ticket.save(update_fields=['assignee', 'updated_at'])

    TicketRouting.objects.create(
        ticket=ticket,
        author=request.user,
        source_sector=source_sector,
        target_sector=target_sector,
        note=note,
    )
    TicketInteraction.objects.create(
        ticket=ticket,
        author=request.user,
        interaction_type=TicketInteraction.InteractionType.ATRIBUICAO,
        description=f'Chamado encaminhado para o setor {target_sector.name}' + (f': {note}' if note else '.'),
    )
    return redirect('tickets:detail', pk=ticket.pk)

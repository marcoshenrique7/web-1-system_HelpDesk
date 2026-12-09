from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import get_user_model
from datetime import timedelta
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_http_methods, require_POST

from accounts.decorators import has_app_admin_access
from accounts.models import UserProfile
from organization.models import Sector

from .forms import (
    PriorityForm,
    StatusForm,
    TicketAttachmentForm,
    TicketCommentForm,
    TicketDependencyForm,
    TicketForm,
    TicketInteractionForm,
    TicketRoutingForm,
    TicketSectorForm,
    TicketWorkflowSettingsForm,
)
from .models import (
    Priority,
    Ticket,
    TicketAttachment,
    TicketComment,
    TicketDependency,
    TicketInteraction,
    TicketNotification,
    TicketRouting,
    TicketStatus,
    TicketWorkflowSettings,
)
from .services import (
    add_waiting_alerts,
    escalate_overdue_tickets,
    get_workflow_settings,
    notify_requester,
    preferred_active_status,
    transition_ticket,
)

User = get_user_model()


def _tickets_visible_to(user):
    queryset = Ticket.objects.all()
    if has_app_admin_access(user):
        return queryset
    sector_ids = UserProfile.objects.filter(user=user).values_list('sectors', flat=True)
    return queryset.filter(
        Q(requester=user)
        | Q(assignee=user)
        | Q(sectors__in=sector_ids)
        | Q(routing_history__author=user)
    ).distinct()


def _filtered_tickets(user, params):
    can_filter_by_sector = has_app_admin_access(user)
    queryset = _tickets_visible_to(user).select_related(
        'requester', 'assignee', 'priority', 'status'
    ).prefetch_related('sectors')
    query = params.get('q', '').strip()
    status_id = _positive_id(params.get('status'))
    priority_id = _positive_id(params.get('priority'))
    sector_id = _positive_id(params.get('sector'))
    assignee_id = _positive_id(params.get('assignee'))
    date_from = parse_date(params.get('date_from', ''))
    date_to = parse_date(params.get('date_to', ''))

    if query:
        queryset = queryset.filter(
            Q(title__icontains=query)
            | Q(description__icontains=query)
            | Q(requester__username__icontains=query)
        )
    if status_id:
        queryset = queryset.filter(status_id=status_id)
    if priority_id:
        queryset = queryset.filter(priority_id=priority_id)
    if can_filter_by_sector and sector_id:
        queryset = queryset.filter(sectors__pk=sector_id)
    if params.get('assignee') == 'unassigned':
        queryset = queryset.filter(assignee__isnull=True)
    elif assignee_id:
        queryset = queryset.filter(assignee_id=assignee_id)
    if date_from:
        queryset = queryset.filter(created_at__date__gte=date_from)
    if date_to:
        queryset = queryset.filter(created_at__date__lte=date_to)
    if params.get('queue') == 'pending':
        queryset = queryset.filter(status__is_final=False)
    elif params.get('queue') == 'completed':
        queryset = queryset.filter(status__is_final=True)
    elif params.get('queue') == 'waiting':
        queryset = queryset.filter(status__is_final=False, assignee__isnull=True)
    return queryset


def _positive_id(value):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def _filter_choices(user):
    can_filter_by_sector = has_app_admin_access(user)
    visible_tickets = _tickets_visible_to(user)
    return {
        'status_choices': TicketStatus.objects.all(),
        'priority_choices': Priority.objects.all(),
        'sector_choices': (
            Sector.objects.all().order_by('name') if can_filter_by_sector else ()
        ),
        'can_filter_by_sector': can_filter_by_sector,
        'assignee_choices': User.objects.filter(
            assigned_tickets__in=visible_tickets
        ).values_list('pk', 'username').distinct(),
    }


def _visible_related_or_404(model, user, pk):
    return get_object_or_404(
        model.objects.filter(ticket__in=_tickets_visible_to(user)),
        pk=pk,
    )


def _form_context(form, obj=None, **extra):
    context = {'form': form}
    if obj is not None:
        context['object'] = obj
    context.update(extra)
    return context


@login_required
def ticket_list(request):
    escalate_overdue_tickets()
    workflow_settings = get_workflow_settings()
    paginator = Paginator(_filtered_tickets(request.user, request.GET), 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    add_waiting_alerts(page_obj.object_list, workflow_settings)
    return render(request, 'tickets/ticket_list.html', {
        'tickets': page_obj,
        'page_obj': page_obj,
        'paginator': paginator,
        'is_paginated': page_obj.has_other_pages(),
        **_filter_choices(request.user),
    })


@login_required
def ticket_kanban(request):
    escalate_overdue_tickets()
    workflow_settings = get_workflow_settings()
    statuses = list(TicketStatus.objects.all())
    tickets_by_status = {status.pk: [] for status in statuses}
    tickets = list(_filtered_tickets(request.user, request.GET))
    add_waiting_alerts(tickets, workflow_settings)
    for ticket in tickets:
        tickets_by_status[ticket.status_id].append(ticket)

    board_columns = [
        {
            'status': status,
            'tickets': tickets_by_status[status.pk],
            'count': len(tickets_by_status[status.pk]),
        }
        for status in statuses
    ]
    return render(request, 'tickets/ticket_kanban.html', {
        'board_columns': board_columns,
        **_filter_choices(request.user),
        'can_manage_ticket_status': has_app_admin_access(request.user),
    })


@login_required
@require_POST
def ticket_status_change(request, pk):
    ticket = get_object_or_404(_tickets_visible_to(request.user), pk=pk)
    can_change_status = (
        has_app_admin_access(request.user)
        or ticket.assignee_id == request.user.pk
        or (
            ticket.requester_id == request.user.pk
            and ticket.assignee_id is None
        )
    )
    if not can_change_status:
        raise PermissionDenied(
            'Somente o solicitante de um chamado não assumido, o responsável ou um administrador pode alterar o status.'
        )

    try:
        target_status = TicketStatus.objects.get(pk=request.POST.get('status'))
    except (TicketStatus.DoesNotExist, TypeError, ValueError):
        return JsonResponse(
            {'ok': False, 'error': 'Selecione um status válido.'},
            status=400,
        )

    ticket, error = transition_ticket(
        ticket,
        target_status,
        request.user,
        'no quadro Kanban',
    )
    if error:
        return JsonResponse({'ok': False, 'error': error}, status=400)

    return JsonResponse({
        'ok': True,
        'status_id': target_status.pk,
        'status_name': target_status.name,
    })


@login_required
def ticket_detail(request, pk):
    escalate_overdue_tickets()
    ticket = get_object_or_404(
        _tickets_visible_to(request.user).select_related(
            'status', 'priority', 'requester', 'assignee'
        ).prefetch_related(
            'sectors', 'comments__author', 'interactions__author',
            'attachments__uploaded_by', 'routing_history__target_sector',
        ),
        pk=pk,
    )
    profile = getattr(request.user, 'profile', None)
    user_sector_ids = set(profile.sectors.values_list('pk', flat=True)) if profile else set()
    ticket_sector_ids = set(ticket.sectors.values_list('pk', flat=True))
    can_assume_ticket = (not ticket.assignee) and (
        has_app_admin_access(request.user)
        or bool(user_sector_ids & ticket_sector_ids)
    )
    routing_form = TicketRoutingForm()
    routing_form.fields['target_sector'].queryset = Sector.objects.all().order_by('name')
    workflow_settings = get_workflow_settings()
    dependency_form = TicketDependencyForm(ticket=ticket)
    existing_dependencies = ticket.dependencies.values_list('depends_on_id', flat=True)
    dependency_form.fields['depends_on'].queryset = (
        _tickets_visible_to(request.user)
        .exclude(pk=ticket.pk)
        .exclude(pk__in=existing_dependencies)
        .order_by('-created_at')
    )
    add_waiting_alerts([ticket], workflow_settings)
    can_manage = has_app_admin_access(request.user)
    can_reopen_ticket = (
        ticket.requester_id == request.user.pk
        and ticket.completed_at is not None
        and timezone.now()
        <= ticket.completed_at + timedelta(days=workflow_settings.reopen_window_days)
    )
    return render(request, 'tickets/ticket_detail.html', {
        'ticket': ticket,
        'comment_form': TicketCommentForm(),
        'interaction_form': TicketInteractionForm(),
        'attachment_form': TicketAttachmentForm(),
        'sector_form': TicketSectorForm(instance=ticket),
        'routing_form': routing_form,
        'dependency_form': dependency_form,
        'workflow_settings': workflow_settings,
        'available_sectors': Sector.objects.all().order_by('name'),
        'can_assume_ticket': can_assume_ticket,
        'can_manage_ticket': can_manage,
        'can_edit_ticket': can_manage or (
            ticket.requester_id == request.user.pk
            and ticket.assignee_id is None
            and not ticket.status.is_final
        ),
        'can_cancel_ticket': (can_manage or (
            ticket.requester_id == request.user.pk and ticket.assignee_id is None
        )) and not ticket.status.is_final,
        'can_delete_ticket': can_manage,
        'can_reopen_ticket': can_reopen_ticket,
        'unresolved_dependencies': ticket.dependencies.filter(
            depends_on__status__is_final=False
        ).select_related('depends_on', 'depends_on__status'),
    })


@login_required
@require_http_methods(['GET', 'POST'])
def ticket_create(request):
    form = TicketForm(request.POST or None, requester=request.user)
    if request.method == 'POST' and form.is_valid():
        initial_status = preferred_active_status('Aberto')
        if initial_status is None:
            form.add_error(None, 'Cadastre um status não final antes de abrir chamados.')
            return render(request, 'tickets/ticket_form.html', _form_context(form))
        ticket = form.save(commit=False)
        ticket.requester = request.user
        ticket.status = initial_status
        ticket.waiting_since = timezone.now()
        ticket.save()
        form.save_m2m()
        TicketInteraction.objects.create(
            ticket=ticket,
            author=request.user,
            interaction_type=TicketInteraction.InteractionType.ATUALIZACAO,
            description='Chamado aberto.',
        )
        return redirect('tickets:detail', pk=ticket.pk)
    return render(request, 'tickets/ticket_form.html', _form_context(form))


@login_required
@require_http_methods(['GET', 'POST'])
def ticket_update(request, pk):
    ticket = get_object_or_404(_tickets_visible_to(request.user), pk=pk)
    if ticket.status.is_final and not has_app_admin_access(request.user):
        raise PermissionDenied('Um chamado encerrado não pode ser editado.')
    if ticket.requester != request.user and not has_app_admin_access(request.user):
        raise PermissionDenied(
            'Somente o solicitante que abriu o chamado pode alterar suas informações base.'
        )
    if ticket.assignee_id and not has_app_admin_access(request.user):
        raise PermissionDenied('O chamado já foi assumido e não pode mais ser editado pelo solicitante.')

    form = TicketForm(request.POST or None, instance=ticket, requester=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('tickets:detail', pk=ticket.pk)
    return render(request, 'tickets/ticket_form.html', _form_context(form, ticket))


@login_required
@require_http_methods(['GET', 'POST'])
def ticket_delete(request, pk):
    ticket = get_object_or_404(_tickets_visible_to(request.user), pk=pk)
    if not has_app_admin_access(request.user):
        raise PermissionDenied('Somente um administrador pode excluir chamados.')
    if request.method == 'POST':
        ticket.delete()
        return redirect('tickets:list')
    return render(request, 'tickets/ticket_confirm_delete.html', {'object': ticket})


@login_required
@require_POST
def ticket_cancel(request, pk):
    ticket = get_object_or_404(_tickets_visible_to(request.user), pk=pk)
    if not has_app_admin_access(request.user) and (
        ticket.requester_id != request.user.pk or ticket.assignee_id is not None
    ):
        raise PermissionDenied('Só é possível cancelar um chamado próprio ainda não assumido.')
    if ticket.status.is_final:
        messages.error(request, 'Este chamado já está encerrado.')
        return redirect('tickets:detail', pk=ticket.pk)
    cancel_status = TicketStatus.objects.filter(
        name__iexact='Cancelado',
        is_final=True,
    ).first()
    if cancel_status is None:
        messages.error(request, 'O status final "Cancelado" não está configurado.')
        return redirect('tickets:detail', pk=ticket.pk)
    _, error = transition_ticket(ticket, cancel_status, request.user, 'ao cancelar o chamado')
    if error:
        messages.error(request, error)
    else:
        messages.success(request, 'Chamado cancelado.')
    return redirect('tickets:detail', pk=ticket.pk)


@login_required
@require_POST
def ticket_reopen(request, pk):
    ticket = get_object_or_404(_tickets_visible_to(request.user), pk=pk)
    if ticket.requester_id != request.user.pk:
        raise PermissionDenied('Somente o solicitante pode reabrir o chamado.')
    workflow_settings = get_workflow_settings()
    reopen_until = (
        ticket.completed_at + timedelta(days=workflow_settings.reopen_window_days)
        if ticket.completed_at else None
    )
    if (
        ticket.completed_at is None
        or ticket.status.name.casefold() in {'cancelado', 'cancelled'}
        or timezone.now() > reopen_until
    ):
        messages.error(request, 'O prazo para reabrir este chamado expirou.')
        return redirect('tickets:detail', pk=ticket.pk)
    active_status = preferred_active_status('Em andamento')
    if active_status is None:
        messages.error(request, 'Não há um status não final configurado para reabertura.')
        return redirect('tickets:detail', pk=ticket.pk)
    ticket, error = transition_ticket(
        ticket,
        active_status,
        request.user,
        'ao reabrir o chamado',
    )
    if error:
        messages.error(request, error)
    else:
        messages.success(request, 'Chamado reaberto.')
    return redirect('tickets:detail', pk=ticket.pk)


@login_required
@require_http_methods(['GET', 'POST'])
def ticket_workflow_settings(request):
    if not has_app_admin_access(request.user):
        raise PermissionDenied
    settings_object, _ = TicketWorkflowSettings.objects.get_or_create(pk=1)
    form = TicketWorkflowSettingsForm(
        request.POST or None,
        instance=settings_object,
    )
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Configurações do fluxo atualizadas.')
        return redirect('tickets:workflow-settings')
    return render(request, 'tickets/workflow_settings_form.html', {'form': form})


@login_required
@require_POST
def ticket_dependency_create(request, pk):
    ticket = get_object_or_404(_tickets_visible_to(request.user), pk=pk)
    if (
        not has_app_admin_access(request.user)
        and ticket.requester_id != request.user.pk
        and ticket.assignee_id != request.user.pk
    ):
        raise PermissionDenied
    form = TicketDependencyForm(request.POST, ticket=ticket)
    form.fields['depends_on'].queryset = (
        _tickets_visible_to(request.user)
        .exclude(pk=ticket.pk)
        .exclude(pk__in=ticket.dependencies.values_list('depends_on_id', flat=True))
    )
    if form.is_valid():
        dependency = form.save(commit=False)
        dependency.ticket = ticket
        dependency.save()
        TicketInteraction.objects.create(
            ticket=ticket,
            author=request.user,
            interaction_type=TicketInteraction.InteractionType.ATUALIZACAO,
            description=f'Dependência adicionada: chamado #{dependency.depends_on_id}.',
        )
        messages.success(request, 'Dependência adicionada.')
    else:
        messages.error(request, 'Não foi possível adicionar essa dependência.')
    return redirect('tickets:detail', pk=ticket.pk)


@login_required
@require_POST
def ticket_dependency_remove(request, pk, dependency_id):
    ticket = get_object_or_404(_tickets_visible_to(request.user), pk=pk)
    if (
        not has_app_admin_access(request.user)
        and ticket.requester_id != request.user.pk
        and ticket.assignee_id != request.user.pk
    ):
        raise PermissionDenied
    dependency = get_object_or_404(
        TicketDependency.objects.filter(ticket=ticket),
        pk=dependency_id,
    )
    dependency.delete()
    messages.success(request, 'Dependência removida.')
    return redirect('tickets:detail', pk=ticket.pk)


@login_required
@require_POST
def notification_read(request, pk):
    notification = get_object_or_404(
        TicketNotification,
        pk=pk,
        user=request.user,
    )
    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=['read_at'])
    return redirect('tickets:detail', pk=notification.ticket_id)


@login_required
def priority_list(request):
    if not has_app_admin_access(request.user):
        raise PermissionDenied
    return render(request, 'tickets/priority_list.html', {
        'priorities': Priority.objects.all(),
    })


@login_required
def priority_detail(request, pk):
    if not has_app_admin_access(request.user):
        raise PermissionDenied
    priority = get_object_or_404(Priority, pk=pk)
    return render(request, 'tickets/priority_detail.html', {
        'priority': priority,
        'ticket_count': priority.tickets.count(),
    })


@login_required
@require_http_methods(['GET', 'POST'])
def priority_create(request):
    if not has_app_admin_access(request.user):
        raise PermissionDenied
    form = PriorityForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('tickets:priorities')
    return render(request, 'tickets/priority_form.html', _form_context(form))


@login_required
@require_http_methods(['GET', 'POST'])
def priority_update(request, pk):
    if not has_app_admin_access(request.user):
        raise PermissionDenied
    priority = get_object_or_404(Priority, pk=pk)
    form = PriorityForm(request.POST or None, instance=priority)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('tickets:priorities')
    return render(request, 'tickets/priority_form.html', _form_context(form, priority))


@login_required
@require_http_methods(['GET', 'POST'])
def priority_delete(request, pk):
    if not has_app_admin_access(request.user):
        raise PermissionDenied
    priority = get_object_or_404(Priority, pk=pk)
    if request.method == 'POST':
        priority.delete()
        return redirect('tickets:priorities')
    return render(request, 'tickets/priority_confirm_delete.html', {'object': priority})


@login_required
@require_POST
def comment_create(request, pk):
    ticket = get_object_or_404(_tickets_visible_to(request.user), pk=pk)
    form = TicketCommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.ticket = ticket
        comment.author = request.user
        comment.save()
    return redirect('tickets:detail', pk=ticket.pk)


@login_required
@require_http_methods(['GET', 'POST'])
def comment_update(request, pk):
    comment = _visible_related_or_404(TicketComment, request.user, pk)
    if (
        not has_app_admin_access(request.user)
        and comment.author != request.user
        and comment.ticket.requester != request.user
    ):
        raise PermissionDenied('Você não pode alterar este comentário.')
    form = TicketCommentForm(request.POST or None, instance=comment)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('tickets:detail', pk=comment.ticket_id)
    return render(request, 'tickets/comment_form.html', _form_context(form, comment))


@login_required
@require_http_methods(['GET', 'POST'])
def comment_delete(request, pk):
    comment = _visible_related_or_404(TicketComment, request.user, pk)
    if (
        not has_app_admin_access(request.user)
        and comment.author != request.user
        and comment.ticket.requester != request.user
    ):
        raise PermissionDenied('Você não pode excluir este comentário.')
    if request.method == 'POST':
        ticket_id = comment.ticket_id
        comment.delete()
        return redirect('tickets:detail', pk=ticket_id)
    return render(request, 'tickets/comment_confirm_delete.html', {'object': comment})


@login_required
@require_POST
def interaction_create(request, pk):
    ticket = get_object_or_404(_tickets_visible_to(request.user), pk=pk)
    form = TicketInteractionForm(request.POST)
    if form.is_valid():
        interaction = form.save(commit=False)
        interaction.ticket = ticket
        interaction.author = request.user
        interaction.save()
    return redirect('tickets:detail', pk=ticket.pk)


@login_required
@require_http_methods(['GET', 'POST'])
def interaction_update(request, pk):
    interaction = _visible_related_or_404(TicketInteraction, request.user, pk)
    if (
        not has_app_admin_access(request.user)
        and interaction.author != request.user
        and interaction.ticket.requester != request.user
    ):
        raise PermissionDenied('Você não pode alterar esta interação.')
    form = TicketInteractionForm(request.POST or None, instance=interaction)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('tickets:detail', pk=interaction.ticket_id)
    return render(
        request,
        'tickets/interaction_form.html',
        _form_context(form, interaction),
    )


@login_required
@require_http_methods(['GET', 'POST'])
def interaction_delete(request, pk):
    interaction = _visible_related_or_404(TicketInteraction, request.user, pk)
    if (
        not has_app_admin_access(request.user)
        and interaction.author != request.user
        and interaction.ticket.requester != request.user
    ):
        raise PermissionDenied('Você não pode excluir esta interação.')
    if request.method == 'POST':
        ticket_id = interaction.ticket_id
        interaction.delete()
        return redirect('tickets:detail', pk=ticket_id)
    return render(
        request,
        'tickets/interaction_confirm_delete.html',
        {'object': interaction},
    )


@login_required
@require_POST
def attachment_create(request, pk):
    ticket = get_object_or_404(_tickets_visible_to(request.user), pk=pk)
    form = TicketAttachmentForm(request.POST, request.FILES)
    if form.is_valid():
        attachment = form.save(commit=False)
        attachment.ticket = ticket
        attachment.uploaded_by = request.user
        attachment.save()
    return redirect('tickets:detail', pk=ticket.pk)


@login_required
@require_http_methods(['GET', 'POST'])
def attachment_update(request, pk):
    attachment = _visible_related_or_404(TicketAttachment, request.user, pk)
    if (
        not has_app_admin_access(request.user)
        and attachment.uploaded_by != request.user
        and attachment.ticket.requester != request.user
    ):
        raise PermissionDenied('Você não pode alterar este anexo.')
    form = TicketAttachmentForm(
        request.POST or None,
        request.FILES or None,
        instance=attachment,
    )
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('tickets:detail', pk=attachment.ticket_id)
    return render(
        request,
        'tickets/attachment_form.html',
        _form_context(form, attachment),
    )


@login_required
@require_http_methods(['GET', 'POST'])
def attachment_delete(request, pk):
    attachment = _visible_related_or_404(TicketAttachment, request.user, pk)
    if (
        not has_app_admin_access(request.user)
        and attachment.uploaded_by != request.user
        and attachment.ticket.requester != request.user
    ):
        raise PermissionDenied('Você não pode excluir este anexo.')
    if request.method == 'POST':
        ticket_id = attachment.ticket_id
        attachment.delete()
        return redirect('tickets:detail', pk=ticket_id)
    return render(
        request,
        'tickets/attachment_confirm_delete.html',
        {'object': attachment},
    )


@login_required
def status_list(request):
    if not has_app_admin_access(request.user):
        raise PermissionDenied
    return render(request, 'tickets/status_list.html', {
        'statuses': TicketStatus.objects.all(),
    })


@login_required
def status_detail(request, pk):
    if not has_app_admin_access(request.user):
        raise PermissionDenied
    status = get_object_or_404(TicketStatus, pk=pk)
    return render(request, 'tickets/status_detail.html', {
        'status': status,
        'ticket_count': status.tickets.count(),
    })


@login_required
@require_http_methods(['GET', 'POST'])
def status_create(request):
    if not has_app_admin_access(request.user):
        raise PermissionDenied
    form = StatusForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('tickets:statuses')
    return render(request, 'tickets/status_form.html', _form_context(form))


@login_required
@require_http_methods(['GET', 'POST'])
def status_update(request, pk):
    if not has_app_admin_access(request.user):
        raise PermissionDenied
    status = get_object_or_404(TicketStatus, pk=pk)
    form = StatusForm(request.POST or None, instance=status)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('tickets:statuses')
    return render(request, 'tickets/status_form.html', _form_context(form, status))


@login_required
@require_http_methods(['GET', 'POST'])
def status_delete(request, pk):
    if not has_app_admin_access(request.user):
        raise PermissionDenied
    status = get_object_or_404(TicketStatus, pk=pk)
    if request.method == 'POST':
        status.delete()
        return redirect('tickets:statuses')
    return render(request, 'tickets/status_confirm_delete.html', {'object': status})


@login_required
@require_http_methods(['GET', 'POST'])
def ticket_sectors(request, pk):
    ticket = get_object_or_404(_tickets_visible_to(request.user), pk=pk)
    if not has_app_admin_access(request.user) and ticket.assignee != request.user:
        raise PermissionDenied(
            'Somente o responsável ou um administrador pode alterar os setores envolvidos.'
        )
    form = TicketSectorForm(request.POST or None, instance=ticket)
    if request.method == 'POST' and form.is_valid():
        old_sectors = set(ticket.sectors.all())
        form.save()
        new_sectors = set(ticket.sectors.all())
        added = new_sectors - old_sectors
        removed = old_sectors - new_sectors

        for sector in removed:
            TicketRouting.objects.filter(ticket=ticket, target_sector=sector).delete()
            TicketRouting.objects.filter(ticket=ticket, source_sector=sector).delete()

        for sector in added:
            if not TicketRouting.objects.filter(ticket=ticket, target_sector=sector).exists():
                previous_route = TicketRouting.objects.filter(ticket=ticket).order_by('-created_at').first()
                TicketRouting.objects.create(
                    ticket=ticket,
                    author=request.user,
                    source_sector=previous_route.target_sector if previous_route else None,
                    target_sector=sector,
                    note='Setor adicionado à linha de resolução.',
                )

        descriptions = []
        if added:
            descriptions.append(
                'Setores anexados: '
                + ', '.join(sector.name for sector in sorted(added, key=lambda item: item.name))
            )
        if removed:
            descriptions.append(
                'Setores removidos: '
                + ', '.join(sector.name for sector in sorted(removed, key=lambda item: item.name))
            )
        if descriptions:
            TicketInteraction.objects.create(
                ticket=ticket,
                author=request.user,
                interaction_type=TicketInteraction.InteractionType.ATRIBUICAO,
                description='; '.join(descriptions),
            )
        return redirect('tickets:detail', pk=ticket.pk)
    return render(
        request,
        'tickets/ticket_sectors.html',
        _form_context(form, ticket),
    )


@login_required
@require_POST
def ticket_sector_remove(request, pk, sector_id):
    ticket = get_object_or_404(_tickets_visible_to(request.user), pk=pk)
    if not has_app_admin_access(request.user) and ticket.assignee != request.user:
        raise PermissionDenied(
            'Somente o responsável ou um administrador pode alterar os setores envolvidos.'
        )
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
@require_POST
def ticket_assume(request, pk):
    ticket = get_object_or_404(_tickets_visible_to(request.user), pk=pk)
    if ticket.assignee:
        raise PermissionDenied('Este chamado já possui um responsável.')
    if ticket.status.is_final:
        raise PermissionDenied('Um chamado encerrado não pode ser assumido.')

    profile = getattr(request.user, 'profile', None)
    matching_sector = None
    if not has_app_admin_access(request.user):
        if not profile:
            raise PermissionDenied('Seu perfil não está associado a um setor.')
        matching_sector = profile.sectors.filter(
            pk__in=ticket.sectors.values_list('pk', flat=True)
        ).first()
        if not matching_sector:
            raise PermissionDenied('Você não pertence ao setor responsável por este chamado.')

    in_progress_status = preferred_active_status('Em andamento')
    if in_progress_status is None:
        messages.error(request, 'Cadastre um status não final antes de assumir chamados.')
        return redirect('tickets:detail', pk=ticket.pk)

    status_changed = ticket.status_id != in_progress_status.pk
    ticket.assignee = request.user
    ticket.waiting_since = None
    ticket.save(update_fields=['assignee', 'waiting_since', 'updated_at'])
    ticket, error = transition_ticket(
        ticket,
        in_progress_status,
        request.user,
        'ao assumir o chamado',
    )
    if error:
        messages.error(request, error)
        return redirect('tickets:detail', pk=ticket.pk)
    target_sector = matching_sector or ticket.sectors.first()
    if target_sector:
        TicketRouting.objects.create(
            ticket=ticket,
            author=request.user,
            source_sector=None,
            target_sector=target_sector,
            note='Chamado assumido pelo responsável.',
        )
    TicketInteraction.objects.create(
        ticket=ticket,
        author=request.user,
        interaction_type=TicketInteraction.InteractionType.ATRIBUICAO,
        description=f'Chamado assumido por {request.user.get_full_name() or request.user.username}.',
    )
    if not status_changed:
        notify_requester(
            ticket,
            request.user,
            f'O chamado #{ticket.pk} foi assumido por '
            f'{request.user.get_full_name() or request.user.username}.',
        )
    return redirect('tickets:detail', pk=ticket.pk)


@login_required
@require_POST
def ticket_routing(request, pk):
    ticket = get_object_or_404(_tickets_visible_to(request.user), pk=pk)
    if not has_app_admin_access(request.user) and ticket.assignee != request.user:
        raise PermissionDenied('Somente o responsável ou um administrador pode encaminhar o chamado.')

    form = TicketRoutingForm(request.POST)
    form.fields['target_sector'].queryset = Sector.objects.all().order_by('name')
    if not form.is_valid():
        return redirect('tickets:detail', pk=ticket.pk)

    target_sector = form.cleaned_data['target_sector']
    note = form.cleaned_data['note']
    profile = getattr(request.user, 'profile', None)
    source_sector = (
        profile.sectors.filter(pk__in=ticket.sectors.values_list('pk', flat=True)).first()
        if profile else None
    )

    open_status = preferred_active_status('Aberto')
    if open_status is None:
        messages.error(request, 'Cadastre um status não final antes de encaminhar chamados.')
        return redirect('tickets:detail', pk=ticket.pk)
    status_changed = ticket.status_id != open_status.pk
    # Encaminhar transfere a responsabilidade: o setor de origem deixa de
    # enxergar a fila pendente e apenas o setor de destino pode assumi-la.
    ticket.sectors.set([target_sector])
    ticket.assignee = None
    ticket.waiting_since = timezone.now()
    ticket.save(update_fields=['assignee', 'waiting_since', 'updated_at'])
    ticket, error = transition_ticket(
        ticket,
        open_status,
        request.user,
        'ao encaminhar o chamado',
    )
    if error:
        messages.error(request, error)
        return redirect('tickets:detail', pk=ticket.pk)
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
        description=(
            f'Chamado encaminhado para o setor {target_sector.name}'
            + (f': {note}' if note else '.')
        ),
    )
    if not status_changed:
        notify_requester(
            ticket,
            request.user,
            f'O chamado #{ticket.pk} foi encaminhado para o setor {target_sector.name}.',
        )
    return redirect('tickets:detail', pk=ticket.pk)

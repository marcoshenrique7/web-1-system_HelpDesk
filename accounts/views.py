from django.contrib import messages
from django.contrib.auth import (
    authenticate,
    login as auth_login,
    logout as auth_logout,
    update_session_auth_hash,
)
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render, resolve_url
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .decorators import app_admin_required, has_app_admin_access
from .forms import (
    AccountProfileForm,
    EmailAuthenticationForm,
    ProfileSetPasswordForm,
    StyledPasswordChangeForm,
    UserForm,
)
from .models import UserProfile

User = get_user_model()

from organization.models import Sector
from tickets.models import Ticket, TicketStatus
from tickets.services import average_resolution_hours, escalate_overdue_tickets


def login_view(request):
    if request.user.is_authenticated:
        return redirect(resolve_url(settings.LOGIN_REDIRECT_URL))

    form = EmailAuthenticationForm(
        request,
        data=request.POST if request.method == 'POST' else None,
    )
    next_url = request.POST.get('next') or request.GET.get('next', '')
    if request.method == 'POST' and form.is_valid():
        authenticated_user = form.get_user()
        if authenticated_user.is_superuser:
            UserProfile.objects.get_or_create(
                user=authenticated_user,
                defaults={"role": UserProfile.Role.ADMIN},
            )
        auth_login(request, authenticated_user)
        if url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return redirect(next_url)
        return redirect(resolve_url(settings.LOGIN_REDIRECT_URL))
    return render(request, 'registration/login.html', {
        'form': form,
        'next': next_url,
    })


@require_POST
def logout_view(request):
    auth_logout(request)
    return redirect('accounts:login')


@login_required
def password_change_view(request):
    form = StyledPasswordChangeForm(
        request.user,
        request.POST if request.method == 'POST' else None,
    )
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        messages.success(request, 'Sua senha foi alterada com sucesso.')
        return redirect('accounts:profile')
    return render(request, 'accounts/password_change.html', {'form': form})


@login_required
@require_POST
def profile_password_update(request):
    form = ProfileSetPasswordForm(request.user, request.POST)
    if form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        messages.success(request, 'Sua senha foi alterada com sucesso.')
        return redirect('accounts:profile')
    profile_form = AccountProfileForm(instance=request.user)
    return render(
        request,
        'accounts/profile_form.html',
        {'form': profile_form, 'password_form': form},
    )


def _role_label(user, profile):
    if profile:
        return profile.get_role_display()
    if user.is_superuser or user.is_staff:
        return UserProfile.Role.ADMIN.label
    return UserProfile.Role.COMMON.label


@login_required
def dashboard(request):
    escalate_overdue_tickets()
    tickets = Ticket.objects.all()
    if not has_app_admin_access(request.user):
        sector_ids = UserProfile.objects.filter(
            user=request.user
        ).values_list("sectors", flat=True)
        tickets = tickets.filter(
            Q(requester=request.user)
            | Q(assignee=request.user)
            | Q(sectors__in=sector_ids)
        ).distinct()
    recent_tickets = tickets.select_related(
        'status', 'priority', 'requester', 'assignee'
    ).order_by('-created_at')[:6]
    can_manage = has_app_admin_access(request.user)
    if can_manage:
        status_reports = TicketStatus.objects.annotate(
            ticket_count=Count(
                'tickets',
                filter=Q(tickets__in=tickets),
                distinct=True,
            )
        ).order_by('order', 'name')
        sector_reports = Sector.objects.annotate(
            ticket_count=Count(
                'ticket',
                filter=Q(ticket__in=tickets),
                distinct=True,
            )
        ).order_by('name')
        assignment_reports = User.objects.filter(
            assigned_tickets__in=tickets,
        ).annotate(
            assigned_ticket_count=Count(
                'assigned_tickets',
                filter=Q(assigned_tickets__in=tickets),
                distinct=True,
            )
        ).order_by('-assigned_ticket_count', 'username')
        average_hours = average_resolution_hours(tickets)
    else:
        status_reports = ()
        sector_reports = ()
        assignment_reports = ()
        average_hours = None
    context = {
        'total_tickets': tickets.count(),
        'open_tickets': tickets.exclude(status__is_final=True).count(),
        'assigned_tickets': tickets.filter(assignee__isnull=False).count(),
        'unassigned_tickets': tickets.filter(assignee__isnull=True).count(),
        'recent_tickets': recent_tickets,
        'ticket_statuses': TicketStatus.objects.all(),
        'can_view_ticket_reports': can_manage,
        'status_reports': status_reports,
        'sector_reports': sector_reports,
        'assignment_reports': assignment_reports,
        'average_resolution_hours': average_hours,
    }
    return render(request, "index.html", context)


@app_admin_required
def user_list(request):
    users = list(User.objects.order_by("last_name", "first_name", "email"))
    profiles = UserProfile.objects.filter(user__in=users).prefetch_related("sectors")
    profiles_by_user = {profile.user_id: profile for profile in profiles}
    user_rows = [
        {
            "user": user,
            "role_label": _role_label(user, profiles_by_user.get(user.pk)),
            "sectors": profiles_by_user[user.pk].sectors.all()
            if user.pk in profiles_by_user
            else (),
        }
        for user in users
    ]
    return render(request, "accounts/user_list.html", {"user_rows": user_rows})


@app_admin_required
def user_detail(request, pk):
    managed_user = get_object_or_404(User, pk=pk)
    profile = (
        UserProfile.objects.filter(user=managed_user)
        .prefetch_related("sectors")
        .first()
    )
    sectors = profile.sectors.all() if profile else ()
    role_label = _role_label(managed_user, profile)
    return render(
        request,
        "accounts/user_detail.html",
        {"managed_user": managed_user, "sectors": sectors, "role_label": role_label},
    )


@app_admin_required
def user_create(request):
    form = UserForm(
        request.POST if request.method == "POST" else None,
        actor=request.user,
    )
    if request.method == "POST" and form.is_valid():
        managed_user = form.save()
        messages.success(request, "Usuário cadastrado com sucesso.")
        return redirect("accounts:user-detail", pk=managed_user.pk)
    return render(
        request,
        "accounts/user_form.html",
        {"form": form, "page_title": "Cadastrar usuário"},
    )


@app_admin_required
def user_edit(request, pk):
    managed_user = get_object_or_404(User, pk=pk)
    if managed_user.is_superuser and not request.user.is_superuser:
        raise PermissionDenied
    form = UserForm(
        request.POST if request.method == "POST" else None,
        instance=managed_user,
        actor=request.user,
    )
    if request.method == "POST" and form.is_valid():
        if managed_user.pk == request.user.pk and not form.cleaned_data["is_active"]:
            form.add_error("is_active", "Você não pode desativar sua própria conta.")
        elif (
            managed_user.pk == request.user.pk
            and form.cleaned_data["role"] != UserProfile.Role.ADMIN
        ):
            form.add_error(
                "role", "Você não pode remover seu próprio acesso administrativo."
            )
        else:
            form.save()
            messages.success(request, "Usuário atualizado com sucesso.")
            return redirect("accounts:user-detail", pk=managed_user.pk)
    return render(
        request,
        "accounts/user_form.html",
        {"form": form, "page_title": "Editar usuário", "managed_user": managed_user},
    )


@app_admin_required
@require_POST
def user_toggle_status(request, pk):
    managed_user = get_object_or_404(User, pk=pk)
    if managed_user.pk == request.user.pk:
        messages.error(
            request, "Você não pode alterar o status da sua própria conta."
        )
    elif managed_user.is_superuser:
        messages.error(request, "Não é possível desativar um superusuário.")
    else:
        managed_user.is_active = not managed_user.is_active
        managed_user.save(update_fields=["is_active"])
        message = "ativado" if managed_user.is_active else "desativado"
        messages.success(request, f"Usuário {message} com sucesso.")
    return redirect("accounts:user-detail", pk=managed_user.pk)


@login_required
def account_profile(request):
    form = AccountProfileForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        instance=request.user,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Seus dados foram atualizados.")
        return redirect("accounts:profile")
    return render(
        request,
        "accounts/profile_form.html",
        {"form": form, "password_form": ProfileSetPasswordForm(request.user)},
    )

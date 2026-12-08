from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .decorators import app_admin_required, has_app_admin_access
from .forms import AccountProfileForm, UserForm
from .models import UserProfile

User = get_user_model()

from tickets.models import Ticket, TicketStatus


def _role_label(user, profile):
    if profile:
        return profile.get_role_display()
    if user.is_superuser or user.is_staff:
        return UserProfile.Role.ADMIN.label
    return UserProfile.Role.COMMON.label


@login_required
def dashboard(request):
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
    context = {
        'total_tickets': tickets.count(),
        'open_tickets': tickets.exclude(status__is_final=True).count(),
        'assigned_tickets': tickets.filter(assignee__isnull=False).count(),
        'unassigned_tickets': tickets.filter(assignee__isnull=True).count(),
        'recent_tickets': recent_tickets,
        'ticket_statuses': TicketStatus.objects.all(),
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
        instance=request.user,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Seus dados foram atualizados.")
        return redirect("accounts:profile")
    return render(request, "accounts/profile_form.html", {"form": form})

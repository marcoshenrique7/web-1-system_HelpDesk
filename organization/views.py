from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from accounts.decorators import app_admin_required

from .forms import SectorForm
from .models import Sector


@app_admin_required
def sector_list(request):
    sectors = Sector.objects.order_by("name")
    return render(request, "organization/sector_list.html", {"sectors": sectors})


@app_admin_required
def sector_detail(request, pk):
    sector = get_object_or_404(Sector, pk=pk)
    return render(request, "organization/sector_detail.html", {"sector": sector})


@app_admin_required
def sector_create(request):
    form = SectorForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Setor cadastrado com sucesso.")
        return redirect("organization:sector-list")
    return render(
        request,
        "organization/sector_form.html",
        {"form": form, "page_title": "Cadastrar setor"},
    )


@app_admin_required
def sector_edit(request, pk):
    sector = get_object_or_404(Sector, pk=pk)
    form = SectorForm(
        request.POST if request.method == "POST" else None,
        instance=sector,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Setor atualizado com sucesso.")
        return redirect("organization:sector-list")
    return render(
        request,
        "organization/sector_form.html",
        {"form": form, "page_title": "Editar setor", "object": sector},
    )


@app_admin_required
@require_POST
def sector_toggle_status(request, pk):
    sector = get_object_or_404(Sector, pk=pk)
    sector.is_active = not sector.is_active
    sector.save(update_fields=["is_active"])
    status = "ativado" if sector.is_active else "desativado"
    messages.success(request, f"Setor {status} com sucesso.")
    return redirect("organization:sector-list")


@app_admin_required
@require_http_methods(["GET", "POST"])
def sector_deactivate(request, pk):
    sector = get_object_or_404(Sector, pk=pk)
    if request.method == "POST":
        sector.is_active = False
        sector.save(update_fields=["is_active"])
        messages.success(request, "Setor desativado com sucesso.")
        return redirect("organization:sector-list")
    return render(
        request,
        "organization/sector_confirm_delete.html",
        {"object": sector},
    )

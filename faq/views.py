from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from accounts.decorators import has_app_admin_access

from .forms import FAQForm
from .models import FAQ


@login_required
def faq_list(request):
    return render(request, 'faq/faq_list.html', {
        'faqs': FAQ.objects.all(),
        'can_manage_faq': has_app_admin_access(request.user),
    })


@login_required
def faq_detail(request, pk):
    faq = get_object_or_404(FAQ, pk=pk)
    return render(request, 'faq/faq_detail.html', {
        'faq': faq,
        'can_manage_faq': has_app_admin_access(request.user),
    })


@login_required
@require_http_methods(['GET', 'POST'])
def faq_create(request):
    if not has_app_admin_access(request.user):
        raise PermissionDenied
    form = FAQForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Pergunta frequente cadastrada.')
        return redirect('faq:list')
    return render(request, 'faq/faq_form.html', {'form': form})


@login_required
@require_http_methods(['GET', 'POST'])
def faq_update(request, pk):
    if not has_app_admin_access(request.user):
        raise PermissionDenied
    faq = get_object_or_404(FAQ, pk=pk)
    form = FAQForm(request.POST or None, instance=faq)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Pergunta frequente atualizada.')
        return redirect('faq:list')
    return render(request, 'faq/faq_form.html', {
        'form': form,
        'object': faq,
    })


@login_required
@require_http_methods(['GET', 'POST'])
def faq_delete(request, pk):
    if not has_app_admin_access(request.user):
        raise PermissionDenied
    faq = get_object_or_404(FAQ, pk=pk)
    if request.method == 'POST':
        faq.delete()
        messages.success(request, 'Pergunta frequente excluída.')
        return redirect('faq:list')
    return render(request, 'faq/faq_confirm_delete.html', {'object': faq})

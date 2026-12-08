from django.shortcuts import render

from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .forms import FAQForm
from .models import FAQ


class FAQListView(LoginRequiredMixin, ListView):
	model = FAQ
	template_name = 'faq/faq_list.html'
	context_object_name = 'faqs'


class FAQCreateView(LoginRequiredMixin, CreateView):
	model = FAQ
	form_class = FAQForm
	template_name = 'faq/faq_form.html'
	success_url = reverse_lazy('faq:list')


class FAQUpdateView(LoginRequiredMixin, UpdateView):
	model = FAQ
	form_class = FAQForm
	template_name = 'faq/faq_form.html'
	success_url = reverse_lazy('faq:list')


class FAQDeleteView(LoginRequiredMixin, DeleteView):
	model = FAQ
	template_name = 'faq/faq_confirm_delete.html'
	success_url = reverse_lazy('faq:list')

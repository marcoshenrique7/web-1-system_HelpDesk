from django import forms

from .models import Priority, Ticket, TicketAttachment, TicketComment, TicketInteraction, TicketStatus
from organization.models import Sector


class TicketForm(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = ['title', 'description', 'priority', 'sectors', 'assignee', 'deadline', 'status']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 5}),
            'priority': forms.Select(attrs={'class': 'form-select'}),
            'sectors': forms.SelectMultiple(attrs={'class': 'form-select', 'size': 5}),
            'assignee': forms.Select(attrs={'class': 'form-select'}),
            'deadline': forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }


class PriorityForm(forms.ModelForm):
    class Meta:
        model = Priority
        fields = ['name', 'level', 'color']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'level': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'color': forms.TextInput(attrs={'class': 'form-control'}),
        }


class TicketCommentForm(forms.ModelForm):
    class Meta:
        model = TicketComment
        fields = ['content']
        widgets = {'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 4})}


class TicketInteractionForm(forms.ModelForm):
    class Meta:
        model = TicketInteraction
        fields = ['interaction_type', 'description']
        widgets = {
            'interaction_type': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
        }


class TicketAttachmentForm(forms.ModelForm):
    class Meta:
        model = TicketAttachment
        fields = ['file', 'description']
        widgets = {
            'file': forms.ClearableFileInput(attrs={'class': 'form-control'}),
            'description': forms.TextInput(attrs={'class': 'form-control'}),
        }


class StatusForm(forms.ModelForm):
    class Meta:
        model = TicketStatus
        fields = ['name', 'order', 'color', 'is_final']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'order': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'color': forms.TextInput(attrs={'class': 'form-control'}),
            'is_final': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class TicketSectorForm(forms.ModelForm):
    sectors = forms.ModelMultipleChoiceField(
        queryset=Sector.objects.all().order_by('name'),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label='Setores envolvidos',
    )

    class Meta:
        model = Ticket
        fields = ['sectors']


class TicketRoutingForm(forms.Form):
    target_sector = forms.ModelChoiceField(
        queryset=Sector.objects.none(),
        widget=forms.Select(attrs={'class': 'form-select'}),
        label='Encaminhar para o setor',
    )
    note = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        label='Observação',
    )

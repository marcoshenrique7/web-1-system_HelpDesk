from django import forms
from django.core.exceptions import ValidationError

from .models import (
    Priority,
    Ticket,
    TicketAttachment,
    TicketComment,
    TicketDependency,
    TicketInteraction,
    TicketStatus,
    TicketWorkflowSettings,
)
from accounts.models import UserProfile
from organization.models import Sector


class TicketForm(forms.ModelForm):
    def __init__(self, *args, requester=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.requester = requester

    def clean_sectors(self):
        sectors = self.cleaned_data['sectors']
        if self.requester is None:
            return sectors

        profile = UserProfile.objects.filter(user=self.requester).first()
        if profile is None:
            return sectors

        own_sector_ids = set(profile.sectors.values_list('pk', flat=True))
        existing_sector_ids = (
            set(self.instance.sectors.values_list('pk', flat=True))
            if self.instance.pk else set()
        )
        selected_sector_ids = {sector.pk for sector in sectors}
        if (selected_sector_ids - existing_sector_ids) & own_sector_ids:
            raise ValidationError(
                'Não é permitido abrir ou encaminhar um chamado para o próprio setor.'
            )
        return sectors

    class Meta:
        model = Ticket
        fields = ['title', 'description', 'priority', 'sectors', 'deadline']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 5}),
            'priority': forms.Select(attrs={'class': 'form-select'}),
            'sectors': forms.SelectMultiple(attrs={'class': 'form-select', 'size': 5}),
            'deadline': forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'}),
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


class TicketWorkflowSettingsForm(forms.ModelForm):
    class Meta:
        model = TicketWorkflowSettings
        fields = [
            'wait_warning_hours',
            'wait_critical_hours',
            'reopen_window_days',
        ]
        widgets = {
            'wait_warning_hours': forms.NumberInput(
                attrs={'class': 'form-control', 'min': 1}
            ),
            'wait_critical_hours': forms.NumberInput(
                attrs={'class': 'form-control', 'min': 2}
            ),
            'reopen_window_days': forms.NumberInput(
                attrs={'class': 'form-control', 'min': 0}
            ),
        }

    def clean(self):
        cleaned_data = super().clean()
        warning = cleaned_data.get('wait_warning_hours')
        critical = cleaned_data.get('wait_critical_hours')
        if warning is not None and critical is not None and critical <= warning:
            self.add_error(
                'wait_critical_hours',
                'O alerta crítico deve ocorrer depois do alerta de espera.',
            )
        return cleaned_data


class TicketDependencyForm(forms.ModelForm):
    class Meta:
        model = TicketDependency
        fields = ['depends_on']
        widgets = {'depends_on': forms.Select(attrs={'class': 'form-select'})}

    def __init__(self, *args, ticket=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.ticket = ticket
        if ticket is not None:
            self.fields['depends_on'].queryset = Ticket.objects.exclude(
                pk=ticket.pk
            ).order_by('-created_at')

    def clean_depends_on(self):
        depends_on = self.cleaned_data['depends_on']
        if self.ticket is None:
            return depends_on

        pending = [depends_on.pk]
        visited = set()
        while pending:
            current_id = pending.pop()
            if current_id == self.ticket.pk:
                raise ValidationError(
                    'Essa dependência criaria um ciclo entre chamados.'
                )
            if current_id in visited:
                continue
            visited.add(current_id)
            pending.extend(
                TicketDependency.objects.filter(ticket_id=current_id)
                .values_list('depends_on_id', flat=True)
            )
        return depends_on

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone

from organization.models import Sector


class Priority(models.Model):
    name = models.CharField(max_length=50, unique=True, verbose_name='Nome')
    level = models.PositiveIntegerField(default=1, verbose_name='Nível')
    color = models.CharField(max_length=20, default='secondary', verbose_name='Cor')

    class Meta:
        verbose_name = 'prioridade'
        verbose_name_plural = 'prioridades'
        ordering = ['level', 'name']

    def __str__(self):
        return self.name


class TicketStatus(models.Model):
    name = models.CharField(max_length=50, unique=True, verbose_name='Nome')
    order = models.PositiveIntegerField(default=1, verbose_name='Ordem')
    color = models.CharField(max_length=20, default='secondary', verbose_name='Cor')
    is_final = models.BooleanField(default=False, verbose_name='Status final')

    class Meta:
        verbose_name = 'status do chamado'
        verbose_name_plural = 'status dos chamados'
        ordering = ['order', 'name']

    def __str__(self):
        return self.name


class Ticket(models.Model):
    title = models.CharField(max_length=150, verbose_name='Título')
    description = models.TextField(verbose_name='Descrição')
    status = models.ForeignKey(TicketStatus, on_delete=models.PROTECT, related_name='tickets', verbose_name='Status')
    priority = models.ForeignKey(Priority, on_delete=models.PROTECT, related_name='tickets', verbose_name='Prioridade')
    requester = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='requested_tickets', verbose_name='Solicitante')
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_tickets', verbose_name='Responsável')
    sectors = models.ManyToManyField(Sector, verbose_name='Setores responsáveis')
    deadline = models.DateTimeField(null=True, blank=True, verbose_name='Prazo')
    waiting_since = models.DateTimeField(null=True, blank=True, verbose_name='Aguardando desde')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='Concluído em')
    priority_escalated_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Prioridade elevada em',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Criado em')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Atualizado em')

    class Meta:
        verbose_name = 'chamado'
        verbose_name_plural = 'chamados'
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('tickets:detail', kwargs={'pk': self.pk})


class TicketWorkflowSettings(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    wait_warning_hours = models.PositiveIntegerField(
        default=24,
        verbose_name='Horas até alerta de espera',
    )
    wait_critical_hours = models.PositiveIntegerField(
        default=72,
        verbose_name='Horas até alerta crítico',
    )
    reopen_window_days = models.PositiveIntegerField(
        default=7,
        verbose_name='Dias para reabrir um chamado concluído',
    )

    class Meta:
        verbose_name = 'configuração do fluxo de chamados'
        verbose_name_plural = 'configurações do fluxo de chamados'

    def clean(self):
        if self.wait_warning_hours < 1:
            raise ValidationError({
                'wait_warning_hours': 'O alerta de espera deve ser de pelo menos uma hora.',
            })
        if self.wait_critical_hours <= self.wait_warning_hours:
            raise ValidationError({
                'wait_critical_hours': (
                    'O alerta crítico deve ocorrer depois do alerta de espera.'
                ),
            })


class TicketNotification(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='ticket_notifications',
    )
    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name='notifications',
    )
    message = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['user', 'read_at'])]


class TicketDependency(models.Model):
    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name='dependencies',
        verbose_name='Chamado bloqueado',
    )
    depends_on = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name='blocking_tickets',
        verbose_name='Chamado que precisa ser concluído',
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['ticket', 'depends_on'],
                name='unique_ticket_dependency',
            ),
        ]
        verbose_name = 'dependência de chamado'
        verbose_name_plural = 'dependências de chamados'

    def clean(self):
        if self.ticket_id and self.ticket_id == self.depends_on_id:
            raise ValidationError('Um chamado não pode depender de si mesmo.')


class TicketComment(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name='comments', verbose_name='Chamado')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='ticket_comments', verbose_name='Autor')
    content = models.TextField(verbose_name='Comentário')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'Comentário em {self.ticket}'


class TicketInteraction(models.Model):
    class InteractionType(models.TextChoices):
        ATUALIZACAO = 'ATUALIZACAO', 'Atualização'
        ATRIBUICAO = 'ATRIBUICAO', 'Atribuição'
        STATUS = 'STATUS', 'Mudança de status'
        OBSERVACAO = 'OBSERVACAO', 'Observação'

    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name='interactions', verbose_name='Chamado')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='ticket_interactions', verbose_name='Autor')
    interaction_type = models.CharField(max_length=20, choices=InteractionType.choices, default=InteractionType.OBSERVACAO, verbose_name='Tipo')
    description = models.TextField(verbose_name='Descrição')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.get_interaction_type_display()} — {self.ticket}'


class TicketAttachment(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name='attachments', verbose_name='Chamado')
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='ticket_attachments', verbose_name='Enviado por')
    file = models.FileField(upload_to='tickets/attachments/%Y/%m/', verbose_name='Arquivo')
    description = models.CharField(max_length=150, blank=True, verbose_name='Descrição')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.description or self.file.name


class TicketRouting(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name='routing_history', verbose_name='Chamado')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='ticket_routing', verbose_name='Autor')
    source_sector = models.ForeignKey(Sector, on_delete=models.PROTECT, null=True, blank=True, related_name='+', verbose_name='Setor de origem')
    target_sector = models.ForeignKey(Sector, on_delete=models.PROTECT, related_name='+', verbose_name='Setor de destino')
    note = models.TextField(blank=True, verbose_name='Observação')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'{self.source_sector or "Solicitante"} → {self.target_sector}'

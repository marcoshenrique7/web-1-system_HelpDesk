from django.db import transaction
from django.db.models import Avg, DurationField, ExpressionWrapper, F
from django.utils import timezone

from .models import (
    Priority,
    Ticket,
    TicketInteraction,
    TicketNotification,
    TicketStatus,
    TicketWorkflowSettings,
)


def get_workflow_settings():
    settings, _ = TicketWorkflowSettings.objects.get_or_create(pk=1)
    return settings


def notify_requester(ticket, actor, message):
    if ticket.requester_id != actor.pk:
        TicketNotification.objects.create(
            user_id=ticket.requester_id,
            ticket=ticket,
            message=message,
        )


def transition_ticket(ticket, target_status, actor, source):
    with transaction.atomic():
        ticket = Ticket.objects.select_for_update().select_related(
            'status', 'requester'
        ).get(pk=ticket.pk)
        is_cancelled = target_status.name.casefold() in {'cancelado', 'cancelled'}
        if target_status.is_final and not is_cancelled and ticket.dependencies.filter(
            depends_on__status__is_final=False
        ).exists():
            return None, 'Conclua os chamados dos quais este chamado depende primeiro.'

        previous_status = ticket.status
        if previous_status.pk == target_status.pk:
            return ticket, None

        now = timezone.now()
        ticket.status = target_status
        ticket.completed_at = (
            now if target_status.is_final and not is_cancelled else None
        )
        ticket.waiting_since = (
            now if not target_status.is_final and ticket.assignee_id is None else None
        )
        ticket.save(update_fields=[
            'status', 'completed_at', 'waiting_since', 'updated_at',
        ])
        TicketInteraction.objects.create(
            ticket=ticket,
            author=actor,
            interaction_type=TicketInteraction.InteractionType.STATUS,
            description=(
                f'Status alterado de "{previous_status.name}" '
                f'para "{target_status.name}" {source}.'
            ),
        )
        notify_requester(
            ticket,
            actor,
            f'O status do chamado #{ticket.pk} mudou para {target_status.name}.',
        )
        return ticket, None


def preferred_active_status(name):
    return (
        TicketStatus.objects.filter(name__iexact=name, is_final=False).first()
        or TicketStatus.objects.filter(is_final=False).order_by('order', 'name').first()
    )


def escalate_overdue_tickets():
    now = timezone.now()
    priorities = list(Priority.objects.order_by('level', 'name'))
    next_priority = {
        priority.pk: next(
            (candidate for candidate in priorities if candidate.level > priority.level),
            None,
        )
        for priority in priorities
    }
    candidates = Ticket.objects.filter(
        deadline__lte=now,
        status__is_final=False,
        priority_escalated_at__isnull=True,
    ).select_related('priority')

    for candidate in candidates:
        higher_priority = next_priority.get(candidate.priority_id)
        if higher_priority is None:
            continue
        with transaction.atomic():
            ticket = Ticket.objects.select_for_update().get(pk=candidate.pk)
            if (
                ticket.deadline is None
                or ticket.deadline > now
                or ticket.priority_escalated_at is not None
            ):
                continue
            higher_priority = next_priority.get(ticket.priority_id)
            if higher_priority is None:
                continue
            old_name = ticket.priority.name
            ticket.priority = higher_priority
            ticket.priority_escalated_at = now
            ticket.save(update_fields=[
                'priority', 'priority_escalated_at', 'updated_at',
            ])
            TicketNotification.objects.create(
                user_id=ticket.requester_id,
                ticket=ticket,
                message=(
                    f'A prioridade do chamado #{ticket.pk} foi elevada '
                    f'de {old_name} para {higher_priority.name} pelo prazo vencido.'
                ),
            )


def add_waiting_alerts(tickets, settings):
    now = timezone.now()
    for ticket in tickets:
        ticket.wait_alert = ''
        if ticket.waiting_since is None or ticket.assignee_id or ticket.status.is_final:
            continue
        waiting_hours = (now - ticket.waiting_since).total_seconds() / 3600
        if waiting_hours >= settings.wait_critical_hours:
            ticket.wait_alert = 'critical'
        elif waiting_hours >= settings.wait_warning_hours:
            ticket.wait_alert = 'warning'
    return tickets


def average_resolution_hours(queryset):
    average = queryset.filter(completed_at__isnull=False).aggregate(
        value=Avg(ExpressionWrapper(
            F('completed_at') - F('created_at'),
            output_field=DurationField(),
        ))
    )['value']
    return round(average.total_seconds() / 3600, 1) if average else None


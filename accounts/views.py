from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from tickets.models import Ticket, TicketStatus


@login_required
def dashboard(request):
    tickets = Ticket.objects.all()
    recent_tickets = tickets.select_related('status', 'priority', 'requester', 'assignee').order_by('-created_at')[:6]

    context = {
        'total_tickets': tickets.count(),
        'open_tickets': tickets.exclude(status__is_final=True).count(),
        'assigned_tickets': tickets.filter(assignee__isnull=False).count(),
        'unassigned_tickets': tickets.filter(assignee__isnull=True).count(),
        'recent_tickets': recent_tickets,
        'ticket_statuses': TicketStatus.objects.all(),
    }
    return render(request, 'index.html', context)

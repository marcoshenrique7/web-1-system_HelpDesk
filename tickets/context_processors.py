from .models import TicketNotification


def ticket_notifications(request):
    if not request.user.is_authenticated:
        return {
            'ticket_notifications': (),
            'ticket_notification_count': 0,
        }
    notifications = TicketNotification.objects.filter(
        user=request.user,
        read_at__isnull=True,
    ).select_related('ticket')[:5]
    return {
        'ticket_notifications': notifications,
        'ticket_notification_count': TicketNotification.objects.filter(
            user=request.user,
            read_at__isnull=True,
        ).count(),
    }

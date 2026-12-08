from django.contrib import admin

from .models import Priority, Ticket, TicketAttachment, TicketComment, TicketInteraction, TicketRouting, TicketStatus

admin.site.register(Priority)
admin.site.register(Ticket)
admin.site.register(TicketComment)
admin.site.register(TicketInteraction)
admin.site.register(TicketRouting)
admin.site.register(TicketAttachment)
admin.site.register(TicketStatus)

from django.urls import path

from .views import (
    TicketCreateView,
    TicketDeleteView,
    TicketDetailView,
    TicketListView,
    TicketUpdateView,
)

app_name = 'tickets'

urlpatterns = [
    path('', TicketListView.as_view(), name='list'),
    path('novo/', TicketCreateView.as_view(), name='create'),
    path('<int:pk>/', TicketDetailView.as_view(), name='detail'),
    path('<int:pk>/editar/', TicketUpdateView.as_view(), name='update'),
    path('<int:pk>/excluir/', TicketDeleteView.as_view(), name='delete'),
]

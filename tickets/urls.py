from django.urls import path

from . import views

app_name = 'tickets'

urlpatterns = [
    path('', views.ticket_list, name='list'),
    path('quadro/', views.ticket_kanban, name='kanban'),
    path('novo/', views.ticket_create, name='create'),
    path('prioridades/', views.priority_list, name='priorities'),
    path('prioridades/nova/', views.priority_create, name='priority-create'),
    path('prioridades/<int:pk>/', views.priority_detail, name='priority-detail'),
    path('prioridades/<int:pk>/editar/', views.priority_update, name='priority-update'),
    path('prioridades/<int:pk>/excluir/', views.priority_delete, name='priority-delete'),
    path('<int:pk>/', views.ticket_detail, name='detail'),
    path('<int:pk>/editar/', views.ticket_update, name='update'),
    path('<int:pk>/excluir/', views.ticket_delete, name='delete'),
    path('<int:pk>/cancelar/', views.ticket_cancel, name='cancel'),
    path('<int:pk>/reabrir/', views.ticket_reopen, name='reopen'),
    path('<int:pk>/dependencias/', views.ticket_dependency_create, name='dependency-create'),
    path('<int:pk>/dependencias/<int:dependency_id>/remover/', views.ticket_dependency_remove, name='dependency-remove'),
    path('notificacoes/<int:pk>/ler/', views.notification_read, name='notification-read'),
    path('<int:pk>/comentarios/novo/', views.comment_create, name='comment-create'),
    path('comentarios/<int:pk>/editar/', views.comment_update, name='comment-update'),
    path('comentarios/<int:pk>/excluir/', views.comment_delete, name='comment-delete'),
    path('<int:pk>/interacoes/nova/', views.interaction_create, name='interaction-create'),
    path('interacoes/<int:pk>/editar/', views.interaction_update, name='interaction-update'),
    path('interacoes/<int:pk>/excluir/', views.interaction_delete, name='interaction-delete'),
    path('<int:pk>/anexos/novo/', views.attachment_create, name='attachment-create'),
    path('anexos/<int:pk>/excluir/', views.attachment_delete, name='attachment-delete'),
    path('anexos/<int:pk>/editar/', views.attachment_update, name='attachment-update'),
    path('status/', views.status_list, name='statuses'),
    path('status/nova/', views.status_create, name='status-create'),
    path('status/<int:pk>/', views.status_detail, name='status-detail'),
    path('status/<int:pk>/editar/', views.status_update, name='status-update'),
    path('status/<int:pk>/excluir/', views.status_delete, name='status-delete'),
    path('configuracoes/fluxo/', views.ticket_workflow_settings, name='workflow-settings'),
    path('<int:pk>/status/', views.ticket_status_change, name='status-change'),
    path('<int:pk>/setores/', views.ticket_sectors, name='ticket-sectors'),
    path('<int:pk>/setores/<int:sector_id>/remover/', views.ticket_sector_remove, name='ticket-sector-remove'),
    path('<int:pk>/assumir/', views.ticket_assume, name='ticket-assume'),
    path('<int:pk>/encaminhar/', views.ticket_routing, name='ticket-routing'),
]

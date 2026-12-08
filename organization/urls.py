from django.urls import path

from . import views

app_name = "organization"

urlpatterns = [
    path("", views.sector_list, name="list"),
    path("novo/", views.sector_create, name="create"),
    path("<int:pk>/editar/", views.sector_edit, name="update"),
    path("<int:pk>/excluir/", views.sector_deactivate, name="delete"),
    path("sectors/", views.sector_list, name="sector-list"),
    path("sectors/new/", views.sector_create, name="sector-create"),
    path("sectors/<int:pk>/", views.sector_detail, name="sector-detail"),
    path("sectors/<int:pk>/edit/", views.sector_edit, name="sector-edit"),
    path(
        "sectors/<int:pk>/status/",
        views.sector_toggle_status,
        name="sector-status",
    ),
]

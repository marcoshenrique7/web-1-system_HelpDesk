from django.urls import path

from . import views

app_name = "organization"

urlpatterns = [
    path("sectors/", views.sector_list, name="sector-list"),
    path("sectors/new/", views.sector_create, name="sector-create"),
    path("sectors/<int:pk>/edit/", views.sector_edit, name="sector-edit"),
    path(
        "sectors/<int:pk>/status/",
        views.sector_toggle_status,
        name="sector-status",
    ),
]

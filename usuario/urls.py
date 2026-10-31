from django.urls import path
from . import views

app_name = 'usuario'

from django.urls import path
from . import views

app_name = 'usuario'

urlpatterns = [
    path('visualizar/', views.visualizar, name='visualizar'),
    path('add/', views.add, name='add'),
    path('<int:id>/', views.detail, name='detail'),
    path('<int:id>/update/', views.update, name='update'),
    path('<int:id>/delete/', views.delete, name='delete'),
]
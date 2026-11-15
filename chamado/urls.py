from django.urls import path 
from . import views 

app_name = 'chamado'

urlpatterns = [
    path('add/', views.add, name='add'),
    path('<int:id>/', views.detail, name='detail'),
    path('update/', views.update, name='update'),
    path('delete/', views.delete, name='delete'),
    path('visualizar/', views.visualizar, name='visualizar'),
]
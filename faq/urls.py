from django.urls import path

from . import views

app_name = 'faq'

urlpatterns = [
    path('', views.faq_list, name='list'),
    path('nova/', views.faq_create, name='create'),
    path('<int:pk>/', views.faq_detail, name='detail'),
    path('<int:pk>/editar/', views.faq_update, name='update'),
    path('<int:pk>/excluir/', views.faq_delete, name='delete'),
]
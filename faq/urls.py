from django.urls import path

from .views import FAQCreateView, FAQDeleteView, FAQListView, FAQUpdateView

app_name = 'faq'

urlpatterns = [
    path('', FAQListView.as_view(), name='list'),
    path('nova/', FAQCreateView.as_view(), name='create'),
    path('<int:pk>/editar/', FAQUpdateView.as_view(), name='update'),
    path('<int:pk>/excluir/', FAQDeleteView.as_view(), name='delete'),
]
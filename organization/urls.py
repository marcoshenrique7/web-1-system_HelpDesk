from django.urls import path

from .views import SectorCreateView, SectorDeleteView, SectorListView, SectorUpdateView

app_name = 'organization'

urlpatterns = [
    path('', SectorListView.as_view(), name='list'),
    path('novo/', SectorCreateView.as_view(), name='create'),
    path('<int:pk>/editar/', SectorUpdateView.as_view(), name='update'),
    path('<int:pk>/excluir/', SectorDeleteView.as_view(), name='delete'),
]

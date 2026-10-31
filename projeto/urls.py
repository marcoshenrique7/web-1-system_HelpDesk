from django.contrib import admin
from django.urls import include, path
from usuario import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.index, name='home'),
    path('usuario/', include('usuario.urls')),
    path('chamado/', include('chamado.urls')),
]


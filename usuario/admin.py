from django.contrib import admin
from .models import Usuario, UsuarioSetor

class UsuarioSetorInline(admin.TabularInline):
    model = UsuarioSetor
    extra = 1


@admin.register(Usuario)
class UsuarioAdmin(admin.ModelAdmin):
    list_display = ('nome', 'cpf', 'data_nascimento')
    search_fields = ('nome', 'cpf')
    inlines = (UsuarioSetorInline,)


@admin.register(UsuarioSetor)
class UsuarioSetorAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'setor', 'dt_vinculo')
    list_filter = ('setor__dpto', 'setor')
    search_fields = ('usuario__nome', 'setor__nome')

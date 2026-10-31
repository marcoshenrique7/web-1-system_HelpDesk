from django.contrib import admin

from .models import Dpto, Setor


@admin.register(Dpto)
class DptoAdmin(admin.ModelAdmin):
    list_display = ('nome', 'sigla')
    search_fields = ('nome', 'sigla')


@admin.register(Setor)
class SetorAdmin(admin.ModelAdmin):
    list_display = ('nome', 'dpto')
    list_filter = ('dpto',)
    search_fields = ('nome', 'dpto__nome', 'dpto__sigla')

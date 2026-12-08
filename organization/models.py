from django.db import models


class Sector(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name='Nome')
    description = models.TextField(blank=True, verbose_name='Descrição')
    is_active = models.BooleanField("ativo", default=True)

    class Meta:
        verbose_name = 'setor'
        verbose_name_plural = 'setores'
        ordering = ['name']

    def __str__(self):
        return self.name

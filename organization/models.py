from django.db import models


class Sector(models.Model):
    name = models.CharField("nome", max_length=100, unique=True)
    is_active = models.BooleanField("ativo", default=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "setor"
        verbose_name_plural = "setores"

    def __str__(self):
        return self.name

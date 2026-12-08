from django.conf import settings
from django.db import models

from organization.models import Sector


class UserProfile(models.Model):
    class Role(models.TextChoices):
        ADMIN = "admin", "Administrador"
        COMMON = "user", "Usuário comum"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile')
    image = models.ImageField('foto de perfil', upload_to='profile_photos/', blank=True)
    sectors = models.ManyToManyField(
        Sector,
        blank=True,
        related_name='users',
        verbose_name='Setores',
    )
    role = models.CharField(
        "tipo de acesso",
        max_length=5,
        choices=Role.choices,
        default=Role.COMMON,
    )

    class Meta:
        verbose_name = 'perfil de usuário'
        verbose_name_plural = 'perfis de usuários'

    def __str__(self):
        return f'Perfil de {self.user.username}'

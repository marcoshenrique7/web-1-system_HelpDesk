from django.conf import settings
from django.db import models


class UserProfile(models.Model):
    class Role(models.TextChoices):
        ADMIN = "admin", "Administrador"
        COMMON = "user", "Usuário comum"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    role = models.CharField(
        "tipo de acesso",
        max_length=5,
        choices=Role.choices,
        default=Role.COMMON,
    )
    sectors = models.ManyToManyField(
        "organization.Sector",
        related_name="user_profiles",
    )

    def __str__(self):
        return self.user.get_full_name() or self.user.get_username()

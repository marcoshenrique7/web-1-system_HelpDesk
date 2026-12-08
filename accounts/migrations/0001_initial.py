from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def create_profile_if_missing(apps, schema_editor):
    UserProfile = apps.get_model("accounts", "UserProfile")
    table_name = UserProfile._meta.db_table
    existing_tables = set(
        schema_editor.connection.introspection.table_names()
    )
    if table_name not in existing_tables:
        schema_editor.create_model(UserProfile)
        return

    for field in UserProfile._meta.local_many_to_many:
        through_model = field.remote_field.through
        if through_model._meta.db_table not in existing_tables:
            schema_editor.create_model(through_model)


def delete_profile_if_present(apps, schema_editor):
    UserProfile = apps.get_model("accounts", "UserProfile")
    if UserProfile._meta.db_table in schema_editor.connection.introspection.table_names():
        schema_editor.delete_model(UserProfile)


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("organization", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name="UserProfile",
                    fields=[
                        (
                            "id",
                            models.BigAutoField(
                                auto_created=True,
                                primary_key=True,
                                serialize=False,
                                verbose_name="ID",
                            ),
                        ),
                        (
                            "sectors",
                            models.ManyToManyField(
                                blank=True,
                                related_name="users",
                                to="organization.sector",
                                verbose_name="Setores",
                            ),
                        ),
                        (
                            "user",
                            models.OneToOneField(
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="profile",
                                to=settings.AUTH_USER_MODEL,
                            ),
                        ),
                    ],
                    options={
                        "verbose_name": "perfil de usuário",
                        "verbose_name_plural": "perfis de usuários",
                    },
                )
            ],
        ),
        migrations.RunPython(
            create_profile_if_missing,
            delete_profile_if_present,
        ),
    ]

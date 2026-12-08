from django.db import migrations, models


def add_sector_field_if_missing(apps, schema_editor):
    Sector = apps.get_model("organization", "Sector")
    field = Sector._meta.get_field("description")
    with schema_editor.connection.cursor() as cursor:
        columns = schema_editor.connection.introspection.get_table_description(
            cursor, Sector._meta.db_table
        )
    if not any(column.name == field.column for column in columns):
        schema_editor.add_field(Sector, field)


def remove_sector_field_if_present(apps, schema_editor):
    Sector = apps.get_model("organization", "Sector")
    field = Sector._meta.get_field("description")
    with schema_editor.connection.cursor() as cursor:
        columns = schema_editor.connection.introspection.get_table_description(
            cursor, Sector._meta.db_table
        )
    if any(column.name == field.column for column in columns):
        schema_editor.remove_field(Sector, field)


class Migration(migrations.Migration):

    dependencies = [
        ("organization", "0003_sector_is_active"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddField(
                    model_name="sector",
                    name="description",
                    field=models.TextField(blank=True, verbose_name="Descrição"),
                )
            ],
        ),
        migrations.RunPython(
            add_sector_field_if_missing,
            remove_sector_field_if_present,
        ),
    ]

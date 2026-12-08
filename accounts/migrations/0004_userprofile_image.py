from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0003_merge_profile_histories"),
    ]

    operations = [
        migrations.AddField(
            model_name="userprofile",
            name="image",
            field=models.ImageField(
                blank=True,
                upload_to="profile_photos/",
                verbose_name="foto de perfil",
            ),
        ),
    ]

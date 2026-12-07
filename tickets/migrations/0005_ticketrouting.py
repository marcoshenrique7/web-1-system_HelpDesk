from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ('organization', '0002_alter_sector_id'),
        ('tickets', '0004_ticketstatus'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='TicketRouting',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('note', models.TextField(blank=True, verbose_name='Observação')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('author', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='ticket_routing', to=settings.AUTH_USER_MODEL, verbose_name='Autor')),
                ('source_sector', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='+', to='organization.sector', verbose_name='Setor de origem')),
                ('target_sector', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='+', to='organization.sector', verbose_name='Setor de destino')),
                ('ticket', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='routing_history', to='tickets.ticket', verbose_name='Chamado')),
            ],
            options={'ordering': ['created_at']},
        ),
    ]

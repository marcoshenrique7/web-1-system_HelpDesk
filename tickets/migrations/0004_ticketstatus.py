from django.db import migrations, models
import django.db.models.deletion


def seed_statuses(apps, schema_editor):
    TicketStatus = apps.get_model('tickets', 'TicketStatus')
    Ticket = apps.get_model('tickets', 'Ticket')

    seed = [
        ('Aberto', 1, 'primary', False),
        ('Em andamento', 2, 'warning', False),
        ('Concluído', 3, 'success', True),
        ('Cancelado', 4, 'danger', True),
    ]
    statuses = {}
    for name, order, color, is_final in seed:
        status, _ = TicketStatus.objects.get_or_create(
            name=name,
            defaults={'order': order, 'color': color, 'is_final': is_final},
        )
        statuses[name] = status

    legacy_map = {
        'ABERTO': 'Aberto',
        'EM_ANDAMENTO': 'Em andamento',
        'CONCLUIDO': 'Concluído',
        'CANCELADO': 'Cancelado',
    }
    for ticket in Ticket.objects.all():
        ticket.status_new = statuses[legacy_map.get(ticket.status, 'Aberto')]
        ticket.save(update_fields=['status_new'])


class Migration(migrations.Migration):
    dependencies = [('tickets', '0003_priority_and_ticket_records')]

    operations = [
        migrations.CreateModel(
            name='TicketStatus',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=50, unique=True, verbose_name='Nome')),
                ('order', models.PositiveIntegerField(default=1, verbose_name='Ordem')),
                ('color', models.CharField(default='secondary', max_length=20, verbose_name='Cor')),
                ('is_final', models.BooleanField(default=False, verbose_name='Status final')),
            ],
            options={'verbose_name': 'status do chamado', 'verbose_name_plural': 'status dos chamados', 'ordering': ['order', 'name']},
        ),
        migrations.AddField(
            model_name='ticket',
            name='status_new',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name='+', to='tickets.ticketstatus', verbose_name='Status'),
        ),
        migrations.RunPython(seed_statuses, migrations.RunPython.noop),
        migrations.RemoveField(model_name='ticket', name='status'),
        migrations.RenameField(model_name='ticket', old_name='status_new', new_name='status'),
        migrations.AlterField(
            model_name='ticket',
            name='status',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='tickets', to='tickets.ticketstatus', verbose_name='Status'),
        ),
    ]

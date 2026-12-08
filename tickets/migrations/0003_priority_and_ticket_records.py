from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def seed_priorities(apps, schema_editor):
    Priority = apps.get_model('tickets', 'Priority')
    Ticket = apps.get_model('tickets', 'Ticket')

    seed = [
        ('Baixa', 1, 'success'),
        ('Média', 2, 'secondary'),
        ('Alta', 3, 'warning'),
        ('Crítica', 4, 'danger'),
    ]
    priorities = {}
    for name, level, color in seed:
        priority, _ = Priority.objects.get_or_create(name=name, defaults={'level': level, 'color': color})
        priorities[name] = priority

    legacy_map = {
        'BAIXA': 'Baixa',
        'MEDIA': 'Média',
        'ALTA': 'Alta',
        'CRITICA': 'Crítica',
    }
    for ticket in Ticket.objects.all():
        ticket.priority_new = priorities[legacy_map.get(ticket.priority, 'Média')]
        ticket.save(update_fields=['priority_new'])


class Migration(migrations.Migration):
    dependencies = [('tickets', '0002_alter_ticket_id')]

    operations = [
        migrations.CreateModel(
            name='Priority',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=50, unique=True, verbose_name='Nome')),
                ('level', models.PositiveIntegerField(default=1, verbose_name='Nível')),
                ('color', models.CharField(default='secondary', max_length=20, verbose_name='Cor')),
            ],
            options={'verbose_name': 'prioridade', 'verbose_name_plural': 'prioridades', 'ordering': ['level', 'name']},
        ),
        migrations.AddField(
            model_name='ticket',
            name='priority_new',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name='+', to='tickets.priority', verbose_name='Prioridade'),
        ),
        migrations.RunPython(seed_priorities, migrations.RunPython.noop),
        migrations.RemoveField(model_name='ticket', name='priority'),
        migrations.RenameField(model_name='ticket', old_name='priority_new', new_name='priority'),
        migrations.AlterField(
            model_name='ticket',
            name='priority',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='tickets', to='tickets.priority', verbose_name='Prioridade'),
        ),
        migrations.CreateModel(
            name='TicketComment',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('content', models.TextField(verbose_name='Comentário')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('author', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='ticket_comments', to=settings.AUTH_USER_MODEL, verbose_name='Autor')),
                ('ticket', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='comments', to='tickets.ticket', verbose_name='Chamado')),
            ],
            options={'ordering': ['created_at']},
        ),
        migrations.CreateModel(
            name='TicketInteraction',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('interaction_type', models.CharField(choices=[('ATUALIZACAO', 'Atualização'), ('ATRIBUICAO', 'Atribuição'), ('STATUS', 'Mudança de status'), ('OBSERVACAO', 'Observação')], default='OBSERVACAO', max_length=20, verbose_name='Tipo')),
                ('description', models.TextField(verbose_name='Descrição')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('author', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='ticket_interactions', to=settings.AUTH_USER_MODEL, verbose_name='Autor')),
                ('ticket', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='interactions', to='tickets.ticket', verbose_name='Chamado')),
            ],
            options={'ordering': ['-created_at']},
        ),
        migrations.CreateModel(
            name='TicketAttachment',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('file', models.FileField(upload_to='tickets/attachments/%Y/%m/', verbose_name='Arquivo')),
                ('description', models.CharField(blank=True, max_length=150, verbose_name='Descrição')),
                ('uploaded_at', models.DateTimeField(auto_now_add=True)),
                ('ticket', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='attachments', to='tickets.ticket', verbose_name='Chamado')),
                ('uploaded_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='ticket_attachments', to=settings.AUTH_USER_MODEL, verbose_name='Enviado por')),
            ],
        ),
    ]

# Várias contas: um perfil por conta
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

from config.migracoes import dar_dono


class Migration(migrations.Migration):

    dependencies = [
        ('dashboard', '0002_perfil_flashcards_novos_por_dia'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='perfil',
            name='usuario',
            field=models.OneToOneField(null=True, on_delete=django.db.models.deletion.CASCADE,
                                       related_name='perfil', to=settings.AUTH_USER_MODEL),
        ),
        # o perfil que já existia é o da Bruna
        migrations.RunPython(dar_dono('dashboard', 'perfil', campo='usuario'), migrations.RunPython.noop),
        migrations.AlterField(
            model_name='perfil',
            name='usuario',
            field=models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,
                                       related_name='perfil', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AlterField(
            model_name='perfil',
            name='nome',
            field=models.CharField(blank=True, max_length=60),
        ),
        migrations.AlterModelOptions(
            name='perfil',
            options={'verbose_name_plural': 'perfis'},
        ),
    ]

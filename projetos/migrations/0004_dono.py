# Várias contas: cada item passa a ter dono (ver config/donos.py)
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

from config.migracoes import dar_dono


class Migration(migrations.Migration):

    dependencies = [
        ('projetos', '0003_projeto_data_fim_projeto_data_inicio_projeto_tipo'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        # 1. o campo nasce vazio (os dados que já existem ainda não têm dono)
        migrations.AddField(
            model_name='projeto',
            name='dono',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name='+',
                                    to=settings.AUTH_USER_MODEL, verbose_name='dono'),
        ),
        # 2. os dados que já existiam ficam com a primeira conta de administradora (a Bruna)
        migrations.RunPython(dar_dono('projetos', 'projeto'), migrations.RunPython.noop),
        # 3. daqui para frente, todo item precisa ter dono
        migrations.AlterField(
            model_name='projeto',
            name='dono',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='+',
                                    to=settings.AUTH_USER_MODEL, verbose_name='dono'),
        ),
    ]

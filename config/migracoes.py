"""Ajuda para as migrações que deram dono aos dados (quando o Studyhub passou a ter várias contas).

Os dados que já existiam no banco eram todos da Bruna: ficam com a primeira conta de
administradora (a criada com `createsuperuser`).
"""
from django.conf import settings


def dar_dono(app_label, model_name, campo='dono'):
    """Função para o migrations.RunPython: preenche o dono de quem ainda não tem."""

    def aplicar(apps, schema_editor):
        Modelo = apps.get_model(app_label, model_name)
        sem_dono = Modelo.objects.filter(**{f'{campo}__isnull': True})
        if not sem_dono.exists():
            return
        Conta = apps.get_model(settings.AUTH_USER_MODEL)
        conta = (Conta.objects.filter(is_superuser=True).order_by('id').first()
                 or Conta.objects.order_by('id').first())
        if conta is None:
            raise RuntimeError('Há dados no banco, mas nenhuma conta para ser a dona deles. '
                               'Crie a sua com "manage.py createsuperuser" e rode o migrate de novo.')
        sem_dono.update(**{campo: conta})

    return aplicar

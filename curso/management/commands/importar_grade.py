from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from config.donos import conta_principal
from curso.importacao import importar_grade_cc
from estudos.models import Categoria


class Command(BaseCommand):
    help = 'Importa a grade de Ciência da Computação (Unisinos). Pode rodar de novo: não duplica nem apaga situações.'

    def add_arguments(self, parser):
        parser.add_argument('--usuario', help='nome da conta (padrão: a primeira conta de administradora)')
        parser.add_argument('--categoria', type=int, help='id da categoria de Estudos (graduação) a ligar')

    def handle(self, *args, **opcoes):
        if opcoes['usuario']:
            usuario = get_user_model().objects.filter(username=opcoes['usuario']).first()
        else:
            usuario = conta_principal()
        if usuario is None:
            raise CommandError('Conta não encontrada. Crie com "manage.py createsuperuser".')

        categoria = None
        if opcoes['categoria']:
            categoria = Categoria.objects.do_usuario(usuario).filter(id=opcoes['categoria']).first()
            if categoria is None:
                raise CommandError('Categoria não encontrada (nessa conta).')

        grade, criada = importar_grade_cc(usuario, categoria)
        self.stdout.write(self.style.SUCCESS(
            f'{"Criada" if criada else "Atualizada"}: {grade} com {grade.disciplinas.count()} disciplinas '
            f'(conta {usuario.username}).'))

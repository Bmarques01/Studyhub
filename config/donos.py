"""Cada conta só enxerga o que é dela.

Os models "de cima" (Categoria, Projeto, Caderno, Evento, Grade, Sessão de pomodoro, Geração de IA)
guardam o dono num campo `dono`. Os "de baixo" herdam o dono do pai: a Disciplina é de quem é a
Categoria, a Página é de quem é o Caderno, e assim por diante.

Cada model diz onde está o dono em CAMINHO_DO_DONO (ex.: 'categoria__dono'), e aí qualquer
consulta pode pedir só o que é de uma conta:

    Disciplina.objects.do_usuario(request.user)

Nas views, buscar um item pelo id SEMPRE passa por aí. Assim, se alguém digitar o id de uma
coisa de outra conta no endereço, recebe "não encontrado" (404), como se ela não existisse.
"""
from django.conf import settings
from django.db import models


class DoUsuarioQuerySet(models.QuerySet):
    def do_usuario(self, usuario):
        return self.filter(**{self.model.CAMINHO_DO_DONO: usuario})


# O "objects" dos models: igual ao normal, mais o .do_usuario()
DoUsuarioManager = models.Manager.from_queryset(DoUsuarioQuerySet)


def campo_dono():
    """O campo `dono` dos models de cima. Apagar a conta apaga os dados dela (CASCADE).
    related_name='+': a conta não ganha um atalho de volta (não precisamos)."""
    return models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+',
                             verbose_name='dono')


class SoDoUsuario:
    """Para formulários: recebe a conta (usuario=request.user) e faz duas coisas.

    1. As listas de escolha (disciplina, tópico, página...) só aceitam o que é dessa conta.
       Sem isso, alguém poderia mandar o id da disciplina de outra pessoa e o formulário aceitaria.
    2. Num formulário que cria um item "de cima" (ex.: Caderno), o item já nasce com esse dono.
    """

    def __init__(self, *args, usuario, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario
        for campo in self.fields.values():
            consulta = getattr(campo, 'queryset', None)
            if consulta is not None and hasattr(consulta, 'do_usuario'):
                campo.queryset = consulta.do_usuario(usuario)
        instancia = getattr(self, 'instance', None)
        if instancia is not None and instancia.pk is None and hasattr(instancia, 'dono_id'):
            instancia.dono = usuario


def conta_principal():
    """A conta de quem usa o Studyhub neste computador: a primeira conta de administradora
    (a criada com `createsuperuser`). Usada pelas migrações e pela sincronização entre computadores."""
    from django.contrib.auth import get_user_model
    return get_user_model().objects.filter(is_superuser=True).order_by('id').first()

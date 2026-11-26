import secrets
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


def novo_codigo():
    """Um código aleatório e comprido (ex.: 'pX3k...'): impossível de adivinhar."""
    return secrets.token_urlsafe(24)


class Convite(models.Model):
    """Um link para criar uma conta no Studyhub. Só quem é administradora cria convites,
    e cada convite vale para UMA conta, por VALIDADE dias.

    Não vai na sincronização entre computadores: ele aponta para contas, e as contas
    são de cada computador (no servidor, os convites são criados lá mesmo).
    """

    VALIDADE = timedelta(days=7)

    codigo = models.CharField(max_length=64, unique=True, default=novo_codigo, editable=False)
    para = models.CharField('para quem', max_length=60, blank=True)  # só um lembrete, ex.: "Ana (colega)"
    criado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                   related_name='convites_criados')
    criado_em = models.DateTimeField(auto_now_add=True)
    usado_por = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name='convite')
    usado_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-criado_em', '-id']

    def __str__(self):
        return f'Convite {self.para or self.codigo[:6]}'

    @property
    def expira_em(self):
        return self.criado_em + self.VALIDADE

    @property
    def usado(self):
        return self.usado_em is not None

    @property
    def vencido(self):
        return not self.usado and timezone.now() > self.expira_em

    @property
    def valido(self):
        return not self.usado and not self.vencido

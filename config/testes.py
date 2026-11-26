"""Base dos testes: o Studyhub exige login em todas as páginas.

Os testes dos apps usam este TestCase em vez do do Django. O cliente dele entra
numa conta de teste sozinho antes da primeira página, então cada teste não
precisa se preocupar com login. `self.usuario` é essa conta: os dados que o teste cria
precisam ser dela (dono=self.usuario), senão as páginas não os mostram.
"""
from django.contrib.auth import get_user_model
from django.test import Client
from django.test import TestCase as TestCaseDoDjango


def conta_de_teste():
    conta, _ = get_user_model().objects.get_or_create(username='teste')
    return conta


class ClienteLogado(Client):
    def request(self, **request):
        if '_auth_user_id' not in self.session:
            self.force_login(conta_de_teste())
        return super().request(**request)


class TestCase(TestCaseDoDjango):
    client_class = ClienteLogado

    @property
    def usuario(self):
        """A conta em que o cliente de teste entra: os dados criados nos testes são dela."""
        return conta_de_teste()

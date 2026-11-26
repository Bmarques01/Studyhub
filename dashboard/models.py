from django.conf import settings
from django.db import models


class Perfil(models.Model):
    """As preferências de cada conta (nome na saudação, meta da semana, cartões novos por dia)."""

    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='perfil')
    nome = models.CharField(max_length=60, blank=True)  # vazio = usa o nome da conta
    meta_semanal_horas = models.PositiveSmallIntegerField(default=10)
    # quantos cartões novos de flashcards entram na revisão por dia (os vencidos não têm limite)
    flashcards_novos_por_dia = models.PositiveSmallIntegerField(default=20)

    class Meta:
        verbose_name_plural = 'perfis'

    def __str__(self):
        return self.nome_de_exibicao

    @property
    def nome_de_exibicao(self):
        return self.nome or self.usuario.first_name or self.usuario.username

    @classmethod
    def de(cls, usuario):
        """O perfil da conta; se ainda não existir, cria com os valores padrão."""
        perfil, _ = cls.objects.get_or_create(usuario=usuario)
        return perfil

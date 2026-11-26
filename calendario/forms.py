from django import forms

from config.donos import SoDoUsuario
from .models import Evento


class EventoForm(SoDoUsuario, forms.ModelForm):
    class Meta:
        model = Evento
        fields = ['titulo', 'tipo', 'data', 'hora', 'disciplina', 'descricao']

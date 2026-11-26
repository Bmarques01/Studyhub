from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import Convite


class CadastroForm(UserCreationForm):
    """Criar a conta pelo convite: usuário, como quer ser chamada e senha (duas vezes).
    O UserCreationForm do Django já confere se o usuário existe e se a senha é forte."""

    first_name = forms.CharField(label='Como quer ser chamada', max_length=60, required=False)

    class Meta(UserCreationForm.Meta):
        fields = ['username', 'first_name']


class ConviteForm(forms.ModelForm):
    class Meta:
        model = Convite
        fields = ['para']

"""Contas: trocar a senha, convites e o cadastro pelo convite.

Não existe cadastro aberto (num servidor na internet, qualquer pessoa poderia se cadastrar):
a administradora (a Bruna) gera um convite, manda o link, e só quem tem o link cria uma conta.
Entrar e sair usam as telas prontas do Django (ver config/urls.py).
"""
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_not_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST

from curso.importacao import importar_grade_cc
from dashboard.models import Perfil
from estudos.models import Categoria

from .forms import CadastroForm, ConviteForm
from .models import Convite


class TrocarSenha(auth_views.PasswordChangeView):
    template_name = 'registration/trocar_senha.html'
    success_url = reverse_lazy('dashboard:index')

    def form_valid(self, form):
        # O Django já mantém a pessoa logada depois de trocar a senha; só avisamos.
        resposta = super().form_valid(form)
        messages.success(self.request, 'Senha trocada.')
        return resposta


# ===== Convites (só a administradora) =====

def so_administradora(request):
    """Quem não é administradora nem fica sabendo que a página existe (404)."""
    if not request.user.is_superuser:
        raise Http404


def convites(request):
    so_administradora(request)
    if request.method == 'POST':
        form = ConviteForm(request.POST)
        if form.is_valid():
            convite = form.save(commit=False)
            convite.criado_por = request.user
            convite.save()
            messages.success(request, 'Convite criado. Copie o link e mande para a pessoa.')
            return redirect(reverse('convites') + f'#convite-{convite.id}')
    lista = Convite.objects.select_related('usado_por')
    for convite in lista:
        convite.link = request.build_absolute_uri(reverse('cadastro', args=[convite.codigo]))
    return render(request, 'contas/convites.html', {'convites': lista, 'validade': Convite.VALIDADE.days})


@require_POST
def cancelar_convite(request, convite_id):
    so_administradora(request)
    convite = get_object_or_404(Convite, id=convite_id, usado_em__isnull=True)  # um convite usado fica no histórico
    convite.delete()
    messages.success(request, 'Convite cancelado: o link não funciona mais.')
    return redirect('convites')


# ===== Cadastro pelo convite (aberto: quem chega aqui ainda não tem conta) =====

def preparar_conta_nova(usuario):
    """O que a conta nova já ganha: o perfil e a grade de Ciência da Computação (Unisinos),
    ligada a uma categoria de graduação em Estudos."""
    Perfil.de(usuario)
    categoria = Categoria.objects.create(dono=usuario, nome='Ciência da Computação', tipo='graduacao')
    importar_grade_cc(usuario, categoria)


@login_not_required
def cadastro(request, codigo):
    convite = Convite.objects.filter(codigo=codigo).first()
    if convite is None or not convite.valido:
        return render(request, 'registration/cadastro.html', {'invalido': True}, status=404)
    if request.user.is_authenticated:
        messages.error(request, 'Você já está numa conta. Saia dela para usar o convite.')
        return redirect('dashboard:index')

    form = CadastroForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():  # tudo ou nada: conta, convite usado e grade
            # marca o convite como usado só se ninguém usou antes (evita duas contas no mesmo link)
            pego = Convite.objects.filter(id=convite.id, usado_em__isnull=True).update(usado_em=timezone.now())
            if not pego:
                return render(request, 'registration/cadastro.html', {'invalido': True}, status=404)
            usuario = form.save()
            Convite.objects.filter(id=convite.id).update(usado_por=usuario)
            preparar_conta_nova(usuario)
        login(request, usuario)
        nome = usuario.first_name or usuario.username
        messages.success(request, f'Boas-vindas ao Studyhub, {nome}! A grade de Ciência da Computação já está no Curso.')
        return redirect('dashboard:index')
    return render(request, 'registration/cadastro.html', {'form': form, 'convite': convite})

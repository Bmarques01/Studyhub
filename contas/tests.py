from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase as TestCaseDoDjango
from django.urls import reverse
from django.utils import timezone

from config.testes import TestCase
from curso.models import Grade
from estudos.models import Categoria

from .models import Convite

SENHA = 'uma-senha-bem-forte-42'


def dados_da_conta(usuario='ana', nome='Ana'):
    return {'username': usuario, 'first_name': nome, 'password1': SENHA, 'password2': SENHA}


class ConvitesTests(TestCase):
    """A página dos convites (a conta de teste vira administradora quando precisa)."""

    def virar_administradora(self):
        get_user_model().objects.filter(id=self.usuario.id).update(is_superuser=True)

    def test_so_administradora_ve_os_convites(self):
        self.assertEqual(self.client.get(reverse('convites')).status_code, 404)
        self.assertEqual(self.client.post(reverse('convites'), {'para': 'x'}).status_code, 404)
        self.assertFalse(Convite.objects.exists())
        self.assertNotContains(self.client.get(reverse('dashboard:index')), reverse('convites'))

    def test_criar_e_ver_o_link(self):
        self.virar_administradora()
        self.assertContains(self.client.get(reverse('dashboard:index')), reverse('convites'))  # link no menu
        resposta = self.client.post(reverse('convites'), {'para': 'Ana (colega)'}, follow=True)
        convite = Convite.objects.get()
        self.assertEqual(convite.criado_por, self.usuario)
        self.assertEqual(len(convite.codigo), 32)
        self.assertContains(resposta, 'Ana (colega)')
        self.assertContains(resposta, f'http://testserver/convite/{convite.codigo}/')

    def test_cancelar(self):
        self.virar_administradora()
        convite = Convite.objects.create(criado_por=self.usuario)
        self.client.post(reverse('cancelar_convite', args=[convite.id]))
        self.assertFalse(Convite.objects.exists())

    def test_convite_usado_nao_se_cancela(self):
        self.virar_administradora()
        ana = get_user_model().objects.create_user('ana')
        convite = Convite.objects.create(criado_por=self.usuario, usado_por=ana, usado_em=timezone.now())
        self.assertEqual(self.client.post(reverse('cancelar_convite', args=[convite.id])).status_code, 404)
        self.assertContains(self.client.get(reverse('convites')), 'usado por ana')


class CadastroTests(TestCaseDoDjango):
    """Aqui o cliente é o normal do Django: quem usa o convite ainda não tem conta."""

    def setUp(self):
        self.bruna = get_user_model().objects.create_superuser('bruna', password=SENHA)
        self.convite = Convite.objects.create(criado_por=self.bruna, para='Ana')
        self.url = reverse('cadastro', args=[self.convite.codigo])

    def test_abre_sem_login(self):
        resposta = self.client.get(self.url)
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'criar conta')
        self.assertNotContains(resposta, 'class="menu"')

    def test_criar_conta_entra_e_ja_tem_a_grade(self):
        resposta = self.client.post(self.url, dados_da_conta())
        self.assertRedirects(resposta, reverse('dashboard:index'), fetch_redirect_response=False)
        ana = get_user_model().objects.get(username='ana')
        self.assertFalse(ana.is_superuser)
        self.assertEqual(ana.first_name, 'Ana')

        # entrou na conta nova, com a grade de CC ligada a uma categoria de graduação dela
        resposta = self.client.get(reverse('dashboard:index'))
        self.assertContains(resposta, 'Ana')
        self.assertContains(resposta, 'Boas-vindas ao Studyhub')
        categoria = Categoria.objects.do_usuario(ana).get()
        self.assertEqual(categoria.tipo, 'graduacao')
        grade = Grade.objects.do_usuario(ana).get()
        self.assertEqual(grade.categoria, categoria)
        self.assertGreater(grade.disciplinas.count(), 40)
        self.assertEqual(self.client.get(reverse('curso:index')).status_code, 200)

        self.convite.refresh_from_db()
        self.assertEqual(self.convite.usado_por, ana)
        self.assertIsNotNone(self.convite.usado_em)

    def test_convite_so_vale_uma_vez(self):
        self.client.post(self.url, dados_da_conta())
        self.client.logout()
        resposta = self.client.post(self.url, dados_da_conta('outra'))
        self.assertEqual(resposta.status_code, 404)
        self.assertContains(resposta, 'convite inválido', status_code=404)
        self.assertFalse(get_user_model().objects.filter(username='outra').exists())

    def test_convite_vencido_ou_inexistente(self):
        Convite.objects.filter(id=self.convite.id).update(criado_em=timezone.now() - timedelta(days=8))
        self.assertContains(self.client.get(self.url), 'convite inválido', status_code=404)
        self.assertContains(self.client.get(reverse('cadastro', args=['nao-existe'])), 'convite inválido',
                            status_code=404)

    def test_senha_fraca_ou_usuario_repetido(self):
        resposta = self.client.post(self.url, {**dados_da_conta(), 'password1': '123', 'password2': '123'})
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'erro-form')
        resposta = self.client.post(self.url, dados_da_conta(usuario='bruna'))
        self.assertContains(resposta, 'erro-form')
        self.assertEqual(get_user_model().objects.count(), 1)
        self.convite.refresh_from_db()
        self.assertIsNone(self.convite.usado_em)  # deu erro: o convite continua valendo

    def test_logada_nao_usa_convite(self):
        self.client.force_login(self.bruna)
        resposta = self.client.post(self.url, dados_da_conta())
        self.assertRedirects(resposta, reverse('dashboard:index'), fetch_redirect_response=False)
        self.assertFalse(get_user_model().objects.filter(username='ana').exists())

    def test_conta_nova_nao_ve_os_dados_da_bruna(self):
        Categoria.objects.create(dono=self.bruna, nome='Cloud Computing da Bruna', tipo='pos')
        self.client.post(self.url, dados_da_conta())
        self.assertNotContains(self.client.get(reverse('estudos:index')), 'Cloud Computing da Bruna')

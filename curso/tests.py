import io
from datetime import date
from decimal import Decimal

from django.core.management import call_command
from config.testes import TestCase
from django.urls import reverse
from django.utils import timezone

from estudos.models import Categoria, Disciplina, semestre_letivo

from .models import DisciplinaGrade, Grade
from .planejador import montar_plano
from .views import contar_horas


def g(codigo):
    return DisciplinaGrade.objects.get(codigo=codigo)


class ImportacaoTests(TestCase):
    def test_importa_e_pode_rodar_de_novo(self):
        call_command('importar_grade', usuario=self.usuario.username, stdout=io.StringIO())
        call_command('importar_grade', usuario=self.usuario.username, stdout=io.StringIO())
        self.assertEqual(Grade.objects.count(), 1)
        obrigatorias = DisciplinaGrade.objects.filter(bloco='obrigatoria')
        self.assertEqual(obrigatorias.count(), 40)
        self.assertEqual(sum(d.carga_horaria for d in obrigatorias), 2880)
        self.assertEqual(list(g('061967').pre_requisitos.values_list('codigo', flat=True)), ['061950'])


class GradeTests(TestCase):
    def setUp(self):
        self.cc = Categoria.objects.create(dono=self.usuario, nome='Ciência da Computação', tipo='graduacao')
        call_command('importar_grade', usuario=self.usuario.username, categoria=self.cc.id, stdout=io.StringIO())

    def marcar(self, situacao, *codigos):
        DisciplinaGrade.objects.filter(codigo__in=codigos).update(situacao=situacao)

    def test_contar_horas_respeita_o_exigido(self):
        class D:
            def __init__(self, s, h): self.situacao, self.carga_horaria = s, h
        partes = contar_horas([D('concluida', 80), D('concluida', 80), D('cursando', 80)], 160)
        self.assertEqual((partes['concluida'], partes['cursando'], partes['falta']), (160, 0, 0))

    def test_liberada_e_travada(self):
        self.assertTrue(g('061921').liberada)        # Cálculo Diferencial: sem pré-requisito
        self.assertFalse(g('061932').liberada)       # Cálculo Integral: falta Cálculo Diferencial
        self.marcar('concluida', '061921')
        self.assertTrue(g('061932').liberada)
        self.marcar('cursando', '061932')
        self.assertFalse(g('061932').liberada)       # já está cursando

    def test_compensada_conta_como_pre_requisito(self):
        self.marcar('compensada', '062123')
        self.assertTrue(g('061939').liberada)

    def test_progresso_na_pagina(self):
        self.marcar('concluida', '062123', '062136')    # 160h
        self.marcar('compensada', '001010')             # 40h
        self.marcar('cursando', '061949')               # 80h
        resposta = self.client.get(reverse('curso:index'))
        total = resposta.context['total']
        self.assertEqual((total['concluida'], total['compensada'], total['cursando']), (160, 40, 80))
        self.assertEqual(total['exigido'], 3200)
        self.assertAlmostEqual(total['pct_feito'], 200 / 3200 * 100)
        self.assertContains(resposta, 'mapa da grade')

    def test_marcar_cursando_cria_disciplina_em_estudos(self):
        apa = g('061949')
        self.client.post(reverse('curso:situacao', args=[apa.id]), {'situacao': 'cursando'})
        apa.refresh_from_db()
        self.assertEqual(apa.disciplina.nome, 'Análise e Projeto de Algoritmos')
        self.assertEqual(apa.disciplina.categoria, self.cc)
        self.assertEqual(apa.disciplina.periodo.nome, semestre_letivo(timezone.localdate()))
        self.assertEqual(apa.semestre_cursado, semestre_letivo(timezone.localdate()))
        # marcar de novo não cria outra
        self.client.post(reverse('curso:situacao', args=[apa.id]), {'situacao': 'cursando'})
        self.assertEqual(Disciplina.objects.filter(nome='Análise e Projeto de Algoritmos').count(), 1)

    def test_concluir_aproveita_grau_final_de_estudos(self):
        apa = g('061949')
        self.client.post(reverse('curso:situacao', args=[apa.id]), {'situacao': 'cursando'})
        apa.refresh_from_db()
        apa.disciplina.nota_ga, apa.disciplina.nota_gb = Decimal('7'), Decimal('6')
        apa.disciplina.save()

        pagina = self.client.get(reverse('estudos:disciplina', args=[apa.disciplina.id]))
        self.assertContains(pagina, 'marcar como concluída')

        self.client.post(reverse('curso:situacao', args=[apa.id]),
                         {'situacao': 'concluida', 'semestre_cursado': '2026/2'})
        apa.refresh_from_db()
        self.assertEqual(apa.nota_final, Decimal('6.33'))

    def test_media_geral_ponderada(self):
        DisciplinaGrade.objects.filter(codigo='001010').update(situacao='concluida', nota_final=Decimal('10'))  # 40h
        DisciplinaGrade.objects.filter(codigo='062123').update(situacao='concluida', nota_final=Decimal('7'))   # 80h
        resposta = self.client.get(reverse('curso:index'))
        self.assertEqual(resposta.context['media'], Decimal('8'))  # (10×40 + 7×80) / 120

    def test_nota_invalida_nao_salva(self):
        apa = g('061949')
        self.client.post(reverse('curso:situacao', args=[apa.id]), {'situacao': 'concluida', 'nota_final': '12'})
        apa.refresh_from_db()
        self.assertEqual(apa.situacao, 'nao_cursada')


class SemGradeTests(TestCase):
    def test_pagina_sem_grade(self):
        resposta = self.client.get(reverse('curso:index'))
        self.assertContains(resposta, 'importar_grade')


class PlanejadorTests(TestCase):
    HOJE = date(2026, 12, 9)  # 2026/2

    def setUp(self):
        self.cc = Categoria.objects.create(dono=self.usuario, nome='Ciência da Computação', tipo='graduacao')
        call_command('importar_grade', usuario=self.usuario.username, categoria=self.cc.id, stdout=io.StringIO())
        self.grade = Grade.objects.get()

    def plano(self, limite=None):
        disciplinas = list(self.grade.disciplinas.prefetch_related('pre_requisitos', 'libera'))
        return montar_plano(Grade.objects.get(), disciplinas, limite=limite, hoje=self.HOJE)

    def onde(self, plano):
        """{código: semestre letivo} das disciplinas no plano."""
        return {i.disciplina.codigo: s.letivo for s in plano.semestres for i in s.itens if i.disciplina.codigo}

    def test_plano_completo_respeita_tudo(self):
        plano = self.plano()
        self.assertEqual(plano.inicio, '2026/2')  # nada cursando: começa no semestre atual
        self.assertEqual(plano.horas, 3200)        # obrigatórias + vagas de optativa e transversal
        self.assertEqual(plano.sobraram, [])
        onde = self.onde(plano)
        ordem = lambda letivo: tuple(map(int, letivo.split('/')))
        for d in DisciplinaGrade.objects.filter(bloco='obrigatoria').prefetch_related('pre_requisitos'):
            for p in d.pre_requisitos.all():  # pré-requisito sempre num semestre anterior
                self.assertLess(ordem(onde[p.codigo]), ordem(onde[d.codigo]), d.nome)
            if d.semestre >= 3:  # oferta: ímpares no /1, pares no /2
                self.assertTrue(onde[d.codigo].endswith('/1' if d.semestre % 2 else '/2'), d.nome)
        for semestre in plano.semestres:
            self.assertLessEqual(semestre.horas, 320)
            self.assertFalse(any(i.avisos for i in semestre.itens))

    def test_cursando_comeca_no_proximo_e_conta_como_pre_requisito(self):
        DisciplinaGrade.objects.filter(codigo__in=['062123', '061939']).update(situacao='concluida')
        DisciplinaGrade.objects.filter(codigo='061943').update(situacao='cursando')  # Estruturas de Dados
        plano = self.plano(limite=2000)  # folgado: só os pré-requisitos e a oferta seguram
        self.assertEqual(plano.inicio, '2027/1')
        onde = self.onde(plano)
        self.assertNotIn('061943', onde)
        self.assertEqual(onde['061951'], '2027/1')  # Estruturas Avançadas (5º, ímpar) já no primeiro /1

    def test_mais_horas_formatura_mais_cedo(self):
        self.assertLess(self.plano(limite=480).formatura, self.plano(limite=240).formatura)

    def test_fixar_arrastando_e_avisos(self):
        compiladores = g('061967')  # exige Linguagens Formais
        resposta = self.client.post(reverse('curso:ajustar_planejada', args=[compiladores.id]),
                                    {'semestre_planejado': '2027/1'}, HTTP_X_REQUESTED_WITH='fetch')
        self.assertEqual(resposta.json(), {'ok': True})
        plano = self.plano()
        item = next(i for s in plano.semestres for i in s.itens if i.disciplina.codigo == '061967')
        self.assertTrue(item.fixada)
        self.assertEqual(self.onde(plano)['061967'], '2027/1')
        self.assertTrue(any('Linguagens Formais' in a for a in item.avisos))
        self.assertIn('normalmente só abre no /2', item.avisos)  # 8º semestre da grade: par → /2
        self.assertEqual(plano.fixadas, 1)

        # soltar todas volta ao automático
        self.client.post(reverse('curso:soltar_ajustes'))
        self.assertEqual(g('061967').semestre_planejado, '')

    def test_fixada_num_semestre_que_passou_volta_ao_automatico(self):
        DisciplinaGrade.objects.filter(codigo='061921').update(semestre_planejado='2025/1')
        plano = self.plano()
        self.assertEqual(plano.fixadas, 0)
        self.assertIn('061921', self.onde(plano))

    def test_oferta_com_excecao(self):
        calculo = g('061921')  # 2º semestre: pela regra, abre sempre
        self.client.post(reverse('curso:ajustar_planejada', args=[calculo.id]), {'oferta': '1'})
        self.assertEqual(g('061921').oferta, '1')
        self.assertTrue(self.onde(self.plano())['061921'].endswith('/1'))

    def test_valores_invalidos(self):
        calculo = g('061921')
        url = reverse('curso:ajustar_planejada', args=[calculo.id])
        self.assertEqual(self.client.post(url, {'semestre_planejado': '2027/3'}).status_code, 400)
        self.assertEqual(self.client.post(url, {'oferta': 'nunca'}).status_code, 400)
        self.client.post(reverse('curso:planejar_limite'), {'horas_por_semestre': '5'})
        self.assertEqual(Grade.objects.get().horas_por_semestre, 320)

    def test_paginas(self):
        self.client.post(reverse('curso:planejar_limite'), {'horas_por_semestre': '360'})
        self.assertEqual(Grade.objects.get().horas_por_semestre, 360)
        resposta = self.client.get(reverse('curso:planejador'))
        self.assertContains(resposta, 'formatura prevista')
        self.assertContains(resposta, 'Optativa')
        self.assertEqual(len(resposta.context['alternativas']), 4)
        self.assertContains(self.client.get(reverse('curso:index')), 'Formatura prevista')

    def test_transversal_no_intensivo(self):
        self.assertEqual(self.plano().horas, 3200)
        self.client.post(reverse('curso:transversal_intensivo'), {'valor': '1'})
        plano = self.plano()
        self.assertEqual(plano.horas, 3200 - 160)  # as 4 transversais saem dos semestres...
        self.assertEqual(sum(v.carga_horaria for v in plano.no_intensivo), 160)  # ...mas continuam lembradas
        self.assertFalse(any(i.disciplina.bloco == 'transversal' for s in plano.semestres for i in s.itens))
        self.assertContains(self.client.get(reverse('curso:planejador')), 'fora dos semestres')
        self.client.post(reverse('curso:transversal_intensivo'), {'valor': '0'})
        self.assertEqual(self.plano().horas, 3200)

    def test_escolher_optativa(self):
        redes = g('061976')  # Redes Avançadas, optativa de 40h
        self.client.post(reverse('curso:escolher_vaga'), {'disciplina': redes.id, 'semestre_planejado': '2027/1'})
        plano = self.plano()
        self.assertEqual(self.onde(plano)['061976'], '2027/1')
        self.assertEqual(plano.horas, 3200)  # a vaga de 160h virou 40h escolhidas + 120h de vaga
        vagas = [i.disciplina.carga_horaria for s in plano.semestres for i in s.itens
                 if getattr(i.disciplina, 'vaga', False) and i.disciplina.bloco == 'optativa']
        self.assertEqual(sorted(vagas), [40, 80])
        # obrigatória não entra por aqui; semestre inválido não salva
        self.assertEqual(self.client.post(reverse('curso:escolher_vaga'), {
            'disciplina': g('061921').id, 'semestre_planejado': '2027/1'}).status_code, 404)
        self.assertEqual(self.client.post(reverse('curso:escolher_vaga'), {
            'disciplina': redes.id, 'semestre_planejado': 'x'}).status_code, 400)
        # tirar do plano: volta a ser vaga
        self.client.post(reverse('curso:ajustar_planejada', args=[redes.id]), {'semestre_planejado': ''})
        self.assertNotIn('061976', self.onde(self.plano()))
        self.assertContains(self.client.get(reverse('curso:planejador')), 'Redes Avançadas')  # nas escolhas

    def test_tudo_feito(self):
        DisciplinaGrade.objects.update(situacao='concluida')
        self.assertContains(self.client.get(reverse('curso:planejador')), 'Nada para planejar')

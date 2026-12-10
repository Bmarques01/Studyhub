"""Cada conta só enxerga o que é dela.

Criamos uma "outra conta" com um item de cada tipo e, logadas na conta de teste, tentamos
abrir, editar e apagar cada um. Tudo precisa responder 404 ("não encontrado") e nada pode mudar.
Se uma tela nova esquecer o .do_usuario(), um destes testes falha.
"""
import json

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from calendario.models import Evento
from cadernos.models import Caderno, Pagina
from curso.models import DisciplinaGrade, Grade
from estudos.models import Categoria, Disciplina, Periodo, Topico
from flashcards.models import Flashcard, Revisao
from ia.models import Geracao
from pomodoro.models import SessaoPomodoro
from projetos.models import EntradaDiario, Funcionalidade, Projeto, Tarefa
from questoes.models import Alternativa, Erro, Questao, Questionario, Resposta

from .testes import TestCase

SEGREDO = 'Segredo-da-outra'  # aparece no nome de tudo o que é da outra conta


class IsolamentoTests(TestCase):
    def setUp(self):
        outra = get_user_model().objects.create_user('outra', password='x')
        self.outra = outra
        self.categoria = Categoria.objects.create(dono=outra, nome=f'{SEGREDO} categoria', tipo='graduacao')
        self.periodo = Periodo.objects.create(categoria=self.categoria, nome='2026/2')
        self.disciplina = Disciplina.objects.create(categoria=self.categoria, periodo=self.periodo,
                                                    nome=f'{SEGREDO} disciplina')
        self.topico = Topico.objects.create(disciplina=self.disciplina, nome=f'{SEGREDO} tópico')
        self.cartao = Flashcard.objects.create(disciplina=self.disciplina, topico=self.topico,
                                               frente=f'{SEGREDO} frente', verso='verso')
        Revisao.objects.create(flashcard=self.cartao, nota=1)
        self.questao = Questao.objects.create(disciplina=self.disciplina, topico=self.topico, tipo='multipla',
                                              enunciado=f'{SEGREDO} enunciado')
        Alternativa.objects.create(questao=self.questao, texto='certa', correta=True)
        self.questionario = Questionario.objects.create(disciplina=self.disciplina, questoes=[self.questao.id])
        self.resposta = Resposta.objects.create(questionario=self.questionario, questao=self.questao,
                                                acertou=False, resposta_dada='A')
        self.erro = Erro.objects.create(questao=self.questao)
        self.projeto = Projeto.objects.create(dono=outra, nome=f'{SEGREDO} projeto')
        self.funcionalidade = Funcionalidade.objects.create(projeto=self.projeto, titulo=f'{SEGREDO} cartão')
        self.tarefa = Tarefa.objects.create(funcionalidade=self.funcionalidade, texto='tarefa')
        self.entrada = EntradaDiario.objects.create(projeto=self.projeto, fiz='fiz')
        self.caderno = Caderno.objects.create(dono=outra, nome=f'{SEGREDO} caderno', disciplina=self.disciplina)
        self.pagina = Pagina.objects.create(caderno=self.caderno, tipo='material', titulo=f'{SEGREDO} página',
                                            html='<html><head></head><body>guia</body></html>')
        self.evento = Evento.objects.create(dono=outra, titulo=f'{SEGREDO} evento', tipo='prova',
                                            data=timezone.localdate(), disciplina=self.disciplina)
        self.grade = Grade.objects.create(dono=outra, nome=f'{SEGREDO} grade', categoria=self.categoria)
        self.disciplina_grade = DisciplinaGrade.objects.create(grade=self.grade, codigo='1', nome='Algo',
                                                               carga_horaria=80, semestre=1)
        self.sessao = SessaoPomodoro.objects.create(dono=outra, duracao_minutos=25, disciplina=self.disciplina,
                                                    tarefa=f'{SEGREDO} tarefa')
        self.geracao = Geracao.objects.create(dono=outra, disciplina=self.disciplina, material=f'{SEGREDO}.pdf',
                                              texto_questoes='P: x')

    def test_paginas_de_itens_da_outra_conta_dao_404(self):
        enderecos = [
            reverse('estudos:disciplina', args=[self.disciplina.id]),
            reverse('flashcards:disciplina', args=[self.disciplina.id]),
            reverse('questoes:disciplina', args=[self.disciplina.id]),
            reverse('questoes:editar', args=[self.questao.id]),
            reverse('questoes:questionario', args=[self.questionario.id]),
            reverse('projetos:projeto', args=[self.projeto.id]),
            reverse('projetos:funcionalidade', args=[self.funcionalidade.id]),
            reverse('cadernos:caderno', args=[self.caderno.id]),
            reverse('cadernos:pagina', args=[self.pagina.id]),
            reverse('cadernos:material_html', args=[self.pagina.id]),
            reverse('calendario:editar', args=[self.evento.id]),
            reverse('ia:revisao', args=[self.geracao.id]),
        ]
        for endereco in enderecos:
            with self.subTest(endereco=endereco):
                self.assertEqual(self.client.get(endereco).status_code, 404)

    def test_acoes_em_itens_da_outra_conta_dao_404_e_nada_muda(self):
        acoes = [
            ('estudos:editar_categoria', self.categoria.id, {'nome': 'mudou', 'tipo': 'outro'}),
            ('estudos:excluir_categoria', self.categoria.id, {}),
            ('estudos:criar_periodo', self.categoria.id, {'nome': 'novo'}),
            ('estudos:editar_periodo', self.periodo.id, {'nome': 'mudou'}),
            ('estudos:excluir_periodo', self.periodo.id, {}),
            ('estudos:salvar_notas', self.disciplina.id, {'nota_ga': '1'}),
            ('estudos:editar_disciplina', self.disciplina.id, {'nome': 'mudou', 'cor': '#000000',
                                                               'local': f'c:{self.categoria.id}'}),
            ('estudos:arquivar_disciplina', self.disciplina.id, {}),
            ('estudos:excluir_disciplina', self.disciplina.id, {}),
            ('estudos:criar_topico', self.disciplina.id, {'nome': 'novo'}),
            ('estudos:editar_topico', self.topico.id, {'nome': 'mudou'}),
            ('estudos:excluir_topico', self.topico.id, {}),
            ('flashcards:editar', self.cartao.id, {'frente': 'mudou', 'verso': 'mudou'}),
            ('flashcards:excluir', self.cartao.id, {}),
            ('questoes:excluir', self.questao.id, {}),
            ('questoes:responder', self.questionario.id, {'questao': self.questao.id}),
            ('questoes:refazer_erradas', self.questionario.id, {}),
            ('questoes:salvar_erro', self.erro.id, {'motivo': 'atencao'}),
            ('questoes:erro_dominei', self.erro.id, {}),
            ('projetos:editar_projeto', self.projeto.id, {'nome': 'mudou'}),
            ('projetos:excluir_projeto', self.projeto.id, {}),
            ('projetos:criar_funcionalidade', self.projeto.id, {'titulo': 'novo'}),
            ('projetos:criar_entrada', self.projeto.id, {'fiz': 'invadi'}),
            ('projetos:excluir_entrada', self.entrada.id, {}),
            ('projetos:funcionalidade', self.funcionalidade.id, {'titulo': 'mudou'}),
            ('projetos:criar_tarefa', self.funcionalidade.id, {'texto': 'nova'}),
            ('projetos:alternar_tarefa', self.tarefa.id, {}),
            ('projetos:excluir_tarefa', self.tarefa.id, {}),
            ('cadernos:editar_caderno', self.caderno.id, {'nome': 'mudou'}),
            ('cadernos:excluir_caderno', self.caderno.id, {}),
            ('cadernos:criar_pagina', self.caderno.id, {}),
            ('cadernos:criar_material', self.caderno.id, {'html': '<html></html>'}),
            ('cadernos:excluir_pagina', self.pagina.id, {}),
            ('calendario:editar', self.evento.id, {'titulo': 'mudou'}),
            ('calendario:excluir', self.evento.id, {}),
            ('calendario:concluir', self.evento.id, {}),
            ('curso:situacao', self.disciplina_grade.id, {'situacao': 'concluida'}),
            ('curso:ajustar_planejada', self.disciplina_grade.id, {'semestre_planejado': '2027/1', 'oferta': '1'}),
            ('ia:salvar', self.geracao.id, {'texto': 'P: invadi'}),
            ('ia:resumo', self.caderno.id, {'texto': 'aula'}),
        ]
        self.assertEqual(self.client.post(reverse('curso:escolher_vaga'), {
            'disciplina': self.disciplina_grade.id, 'semestre_planejado': '2027/1'}).status_code, 404)
        for nome, item_id, dados in acoes:
            argumentos = [item_id, 'questoes'] if nome == 'ia:salvar' else [item_id]
            with self.subTest(acao=nome):
                self.assertEqual(self.client.post(reverse(nome, args=argumentos), dados).status_code, 404)

        # nada foi apagado nem mudou
        for modelo in (Categoria, Periodo, Disciplina, Topico, Flashcard, Questao, Questionario, Erro, Projeto,
                       Funcionalidade, Tarefa, EntradaDiario, Caderno, Pagina, Evento, Grade, DisciplinaGrade):
            self.assertTrue(modelo.objects.do_usuario(self.outra).exists(), modelo.__name__)
        self.assertEqual(Categoria.objects.get().nome, f'{SEGREDO} categoria')
        self.assertEqual(Disciplina.objects.get().nome, f'{SEGREDO} disciplina')
        self.assertIsNone(Disciplina.objects.get().nota_ga)
        self.assertEqual(Topico.objects.count(), 1)
        self.assertEqual(Funcionalidade.objects.count(), 1)
        self.assertEqual(Pagina.objects.count(), 1)
        self.assertEqual(Resposta.objects.count(), 1)
        self.assertEqual(Questionario.objects.count(), 1)
        self.assertEqual(Erro.objects.get().motivo, '')
        self.assertFalse(Evento.objects.get().concluido)
        self.assertEqual(DisciplinaGrade.objects.get().situacao, 'nao_cursada')
        self.assertEqual(DisciplinaGrade.objects.get().oferta, '')
        self.assertEqual(Geracao.objects.get().texto_questoes, 'P: x')

    def test_respostas_em_json_tambem_dao_404(self):
        json_post = {'content_type': 'application/json'}
        self.assertEqual(self.client.post(reverse('flashcards:responder', args=[self.cartao.id]),
                                          json.dumps({'nota': 3}), **json_post).status_code, 404)
        self.assertEqual(self.client.post(reverse('cadernos:salvar_pagina', args=[self.pagina.id]),
                                          json.dumps({'titulo': 'mudou'}), **json_post).status_code, 404)
        self.assertEqual(self.client.post(reverse('projetos:mover', args=[self.funcionalidade.id]),
                                          json.dumps({'status': 'feito'}), **json_post).status_code, 404)
        self.assertEqual(Pagina.objects.get().titulo, f'{SEGREDO} página')
        self.assertEqual(Funcionalidade.objects.get().status, 'a_fazer')

    def test_listas_nao_mostram_nada_da_outra_conta(self):
        enderecos = [
            reverse('dashboard:index'), reverse('estudos:index'), reverse('flashcards:index'),
            reverse('flashcards:revisar'), reverse('questoes:index'), reverse('questoes:nova'),
            reverse('questoes:importar'), reverse('questoes:erros'), reverse('questoes:novo_erro'),
            reverse('projetos:index'), reverse('cadernos:index'), reverse('calendario:index'),
            reverse('curso:index'), reverse('curso:planejador'), reverse('pomodoro:index'), reverse('ia:gerar'), reverse('desempenho:index'),
            # pedir o item da outra conta pelo endereço também não pode mostrar nada
            reverse('flashcards:revisar') + f'?disciplina={self.disciplina.id}&topico={self.topico.id}',
            reverse('flashcards:proximo') + f'?disciplina={self.disciplina.id}',
            reverse('questoes:erros') + f'?disciplina={self.disciplina.id}',
            reverse('cadernos:index') + f'?disciplina={self.disciplina.id}',
            reverse('pomodoro:index') + f'?topico={self.topico.id}',
            reverse('ia:gerar') + f'?pagina={self.pagina.id}',
        ]
        for endereco in enderecos:
            with self.subTest(endereco=endereco):
                resposta = self.client.get(endereco)
                self.assertEqual(resposta.status_code, 200)
                self.assertNotContains(resposta, SEGREDO)

    def test_formularios_nao_aceitam_itens_da_outra_conta(self):
        d, t = self.disciplina.id, self.topico.id
        self.client.post(reverse('flashcards:criar'), {'disciplina': d, 'frente': 'a', 'verso': 'b'})
        self.client.post(reverse('flashcards:importar'), {'disciplina': d, 'texto': 'F: a\nV: b'})
        self.client.post(reverse('flashcards:criar_baralho'), {'disciplina': d, 'nome': 'novo'})
        self.client.post(reverse('questoes:nova'), {'disciplina': d, 'tipo': 'vf', 'enunciado': 'x',
                                                    'resposta_vf': 'V'})
        self.client.post(reverse('questoes:criar_questionario'), {'disciplina': d, 'quantidade': 10})
        self.client.post(reverse('questoes:revisar_erros'), {'disciplina': d})
        self.client.post(reverse('questoes:novo_erro'), {'disciplina': d, 'enunciado': 'x', 'resposta_certa': 'y'})
        self.client.post(reverse('estudos:criar_disciplina'), {'nome': 'invasora', 'cor': '#000000',
                                                               'local': f'p:{self.periodo.id}'})
        self.client.post(reverse('cadernos:criar_caderno'), {'nome': 'meu', 'disciplina': d, 'cor_capa': '#000000'})
        self.client.post(reverse('calendario:criar'), {'titulo': 'x', 'tipo': 'prova', 'data': '2026-12-01',
                                                       'disciplina': d})
        self.assertEqual(Flashcard.objects.count(), 1)
        self.assertEqual(Topico.objects.count(), 1)
        self.assertEqual(Questao.objects.count(), 1)
        self.assertEqual(Questionario.objects.count(), 1)
        self.assertEqual(Disciplina.objects.count(), 1)
        self.assertFalse(Caderno.objects.do_usuario(self.usuario).exists())
        self.assertFalse(Evento.objects.do_usuario(self.usuario).exists())

        # pomodoro: a sessão é salva, mas sem a disciplina/projeto da outra conta
        resposta = self.client.post(reverse('pomodoro:registrar'), json.dumps(
            {'duracao_minutos': 25, 'disciplina_id': d, 'topico_id': t}), content_type='application/json')
        self.assertEqual(resposta.status_code, 200)
        minha = SessaoPomodoro.objects.do_usuario(self.usuario).get()
        self.assertIsNone(minha.disciplina)
        self.client.post(reverse('pomodoro:registrar'), json.dumps(
            {'duracao_minutos': 25, 'projeto_id': self.projeto.id}), content_type='application/json')
        self.assertFalse(SessaoPomodoro.objects.do_usuario(self.usuario).filter(projeto__isnull=False).exists())

    def test_o_que_cada_conta_cria_e_dela(self):
        self.client.post(reverse('estudos:criar_categoria'), {'nome': 'Minha', 'tipo': 'outro'})
        minha = Categoria.objects.do_usuario(self.usuario).get()
        self.assertEqual(minha.nome, 'Minha')
        self.client.post(reverse('projetos:criar_projeto'), {'nome': 'Meu projeto', 'status': 'ativo',
                                                             'cor': '#a77bf3'})
        self.assertTrue(Projeto.objects.do_usuario(self.usuario).filter(nome='Meu projeto').exists())
        # a outra conta continua vendo só o dela
        self.assertEqual(list(Categoria.objects.do_usuario(self.outra)), [self.categoria])

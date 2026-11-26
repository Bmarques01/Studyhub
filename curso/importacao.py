"""Importar a grade de Ciência da Computação (Unisinos) para uma conta.

Usada pelo comando `manage.py importar_grade` e pela criação de conta (a conta nova já nasce
com a grade). Pode rodar de novo: não duplica nem apaga as situações já marcadas.
"""
from django.db import transaction

from .grade_cc_unisinos import DISCIPLINAS, GRADE
from .models import DisciplinaGrade, Grade


@transaction.atomic  # tudo ou nada: se der erro no meio, nada fica pela metade
def importar_grade_cc(usuario, categoria=None):
    """Cria (ou atualiza) a grade na conta. `categoria`: a categoria de graduação em Estudos a ligar.
    Devolve (grade, criada)."""
    grade, criada = Grade.objects.do_usuario(usuario).get_or_create(
        nome=GRADE['nome'], defaults={**GRADE, 'dono': usuario})
    if categoria:
        grade.categoria = categoria
        grade.save()

    por_codigo = {}
    for codigo, nome, horas, semestre, bloco, _ in DISCIPLINAS:
        disciplina, _ = DisciplinaGrade.objects.update_or_create(
            grade=grade, codigo=codigo,
            defaults={'nome': nome, 'carga_horaria': horas, 'semestre': semestre, 'bloco': bloco},
        )
        por_codigo[codigo] = disciplina

    for codigo, *_, requisitos in DISCIPLINAS:
        por_codigo[codigo].pre_requisitos.set([por_codigo[r] for r in requisitos])
    return grade, criada

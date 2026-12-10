"""Planejador de semestres: monta, semestre a semestre, o que falta da grade até a formatura.

Como o plano é montado (um "algoritmo guloso": em cada semestre, pega o melhor que cabe):
1. Começa no próximo semestre letivo (ou no atual, se não há nada sendo cursado).
2. Em cada semestre, primeiro entram as disciplinas que a Bruna fixou ali (arrastando).
3. Depois, das que faltam, entram as que (a) já têm os pré-requisitos cumpridos em semestres
   anteriores, (b) são oferecidas naquele semestre e (c) cabem no limite de horas.
   A ordem de preferência: as que "puxam" a corrente de pré-requisitos mais longa primeiro
   (atrasar essas atrasa a formatura), depois as do semestre mais cedo da grade.
4. Vagas de optativa e transversal entram por último, para preencher as sobras de horas.

O plano não fica guardado: é recalculado sempre, a partir das situações da grade, do limite
de horas e das disciplinas fixadas. Assim ele nunca fica desatualizado.
"""
from dataclasses import dataclass, field

from django.utils import timezone

from estudos.models import proximo_letivo, semestre_letivo

LIMITE_DE_SEMESTRES = 40  # segurança: nunca planejar mais do que isso (20 anos)
ALTERNATIVAS = (240, 320, 360, 400)  # limites de horas para o "e se"
PENDENTES = ('nao_cursada', 'reprovada')


def ordem_do_letivo(letivo):
    """'2027/1' → (2027, 1), para comparar semestres."""
    ano, semestre = letivo.split('/')
    return int(ano), int(semestre)


def letivo_valido(texto):
    try:
        ano, semestre = ordem_do_letivo(texto)
    except ValueError:
        return False
    return 2000 <= ano <= 2100 and semestre in (1, 2) and texto == f'{ano}/{semestre}'


def regra_de_oferta(disciplina):
    """Em que semestre do ano a disciplina costuma ser oferecida: 'sempre', '1' ou '2'.
    Regra da Unisinos (combinada com a Bruna): 1º e 2º semestres da grade abrem sempre;
    do 3º em diante, os semestres ímpares da grade abrem no /1 e os pares no /2.
    Uma disciplina pode ter uma exceção (campo `oferta`)."""
    if disciplina.oferta:
        return disciplina.oferta
    if disciplina.semestre is None or disciplina.semestre <= 2:
        return 'sempre'
    return '1' if disciplina.semestre % 2 else '2'


def oferecida_em(disciplina, letivo):
    regra = regra_de_oferta(disciplina)
    return regra == 'sempre' or letivo.endswith('/' + regra)


@dataclass(eq=False)
class Vaga:
    """Uma vaga de optativa ou transversal ainda não escolhida (ex.: 'Optativa · 80h')."""
    nome: str
    carga_horaria: int
    bloco: str
    id: None = None
    codigo: str = ''
    semestre: None = None
    oferta: str = 'sempre'
    semestre_planejado: str = ''
    vaga: bool = True

    def requisitos(self):
        return []


@dataclass
class Item:
    """Uma disciplina (ou vaga) dentro de um semestre do plano, com os avisos dela."""
    disciplina: object
    fixada: bool = False
    avisos: list = field(default_factory=list)


@dataclass
class Semestre:
    letivo: str
    itens: list = field(default_factory=list)
    limite: int = 0

    @property
    def horas(self):
        return sum(i.disciplina.carga_horaria for i in self.itens)

    @property
    def passou_do_limite(self):
        return self.horas > self.limite


@dataclass
class Plano:
    semestres: list
    sobraram: list  # não couberam em LIMITE_DE_SEMESTRES (ex.: oferta que nunca acontece)
    inicio: str
    limite: int
    no_intensivo: list = field(default_factory=list)  # vagas feitas fora dos semestres (intensivo)

    @property
    def formatura(self):
        com_algo = [s for s in self.semestres if s.itens]
        return com_algo[-1].letivo if com_algo else None

    @property
    def horas(self):
        return sum(s.horas for s in self.semestres)

    @property
    def disciplinas(self):
        return sum(len(s.itens) for s in self.semestres)

    @property
    def fixadas(self):
        return sum(1 for s in self.semestres for i in s.itens if i.fixada)


def inicio_do_plano(disciplinas, hoje=None):
    """O plano começa no semestre seguinte se algo está sendo cursado agora; senão, no atual."""
    atual = semestre_letivo(hoje or timezone.localdate())
    if any(d.situacao == 'cursando' for d in disciplinas):
        return proximo_letivo(atual)
    return atual


def vagas_que_faltam(grade, disciplinas, escolhidas=()):
    """Horas de optativa/transversal ainda sem disciplina, divididas em vagas (80h e 40h).
    `escolhidas`: optativas/transversais já colocadas no plano (essas horas não viram vaga)."""
    vagas = []
    for bloco, exigido, tamanho, nome in (('optativa', grade.horas_optativas, 80, 'Optativa'),
                                         ('transversal', grade.horas_transversais, 40, 'Transversal')):
        andando = sum(d.carga_horaria for d in disciplinas
                      if d.bloco == bloco and (d.situacao not in PENDENTES or d in escolhidas))
        falta = max(exigido - andando, 0)
        while falta > 0:
            horas = min(tamanho, falta)
            vagas.append(Vaga(nome=nome, carga_horaria=horas, bloco=bloco))
            falta -= horas
    return vagas


def alturas(pendentes):
    """Tamanho da corrente de disciplinas pendentes que dependem de cada uma.
    Ex.: Linguagens Formais → Compiladores: Linguagens Formais tem altura 1, Compiladores 0."""
    ids = {d.id for d in pendentes}
    memoria = {}

    def altura(d):
        if d.id not in memoria:
            memoria[d.id] = 0  # evita laço infinito se a grade tiver um ciclo por engano
            memoria[d.id] = max((1 + altura(x) for x in d.libera.all() if x.id in ids), default=0)
        return memoria[d.id]

    return {d.id: altura(d) for d in pendentes}


def montar_plano(grade, disciplinas, limite=None, hoje=None):
    """Monta o plano. `disciplinas`: todas as da grade, com pre_requisitos e libera já carregados."""
    limite = limite or grade.horas_por_semestre
    inicio = inicio_do_plano(disciplinas, hoje)
    pendentes = [d for d in disciplinas if d.bloco == 'obrigatoria' and d.situacao in PENDENTES]

    # Já cumpridas (ou terminando agora) contam como pré-requisito atendido
    cumpridas = {d.id for d in disciplinas if d.situacao not in PENDENTES}
    altura = alturas(pendentes)

    def fixada(d):
        return bool(d.semestre_planejado) and ordem_do_letivo(d.semestre_planejado) >= ordem_do_letivo(inicio)

    # Optativas/transversais escolhidas (pela vaga "escolher") entram fixadas no semestre delas
    escolhidas = [d for d in disciplinas if d.bloco != 'obrigatoria' and d.situacao in PENDENTES and fixada(d)]
    fixas = [d for d in pendentes if fixada(d)] + escolhidas
    automaticas = sorted((d for d in pendentes if not fixada(d)),
                         key=lambda d: (-altura[d.id], d.semestre or 99, d.codigo))
    vagas = vagas_que_faltam(grade, disciplinas, escolhidas)
    no_intensivo = [v for v in vagas if v.bloco == 'transversal' and grade.transversal_no_intensivo]
    automaticas += [v for v in vagas if v not in no_intensivo]  # vagas por último: preenchem as sobras

    semestres = []
    letivo = inicio
    for _ in range(LIMITE_DE_SEMESTRES):
        if not automaticas and not fixas:
            break
        semestre = Semestre(letivo=letivo, limite=limite)
        for d in [d for d in fixas if d.semestre_planejado == letivo]:
            semestre.itens.append(Item(d, fixada=True))
            fixas.remove(d)

        for d in list(automaticas):
            cabe = semestre.horas + d.carga_horaria <= limite or not semestre.itens  # semestre vazio aceita
            requisitos_ok = all(p.id in cumpridas for p in requisitos(d))
            if cabe and requisitos_ok and oferecida_em(d, letivo):
                semestre.itens.append(Item(d))
                automaticas.remove(d)

        # Avisos das fixadas (as automáticas já respeitam tudo)
        for item in semestre.itens:
            if item.fixada:
                avisar(item, letivo, cumpridas)

        cumpridas |= {i.disciplina.id for i in semestre.itens if i.disciplina.id}
        semestres.append(semestre)
        letivo = proximo_letivo(letivo)

    # Tira semestres vazios do fim (ex.: esperando oferta de algo que acabou fixado antes)
    while semestres and not semestres[-1].itens:
        semestres.pop()
    return Plano(semestres=semestres, sobraram=automaticas + fixas, inicio=inicio, limite=limite,
                 no_intensivo=no_intensivo)


def requisitos(d):
    return d.requisitos() if getattr(d, 'vaga', False) else d.pre_requisitos.all()


def avisar(item, letivo, cumpridas):
    d = item.disciplina
    faltando = [p.nome for p in d.pre_requisitos.all() if p.id not in cumpridas]
    if faltando:
        item.avisos.append('falta antes: ' + ', '.join(faltando))
    if not oferecida_em(d, letivo):
        item.avisos.append(f'normalmente só abre no /{regra_de_oferta(d)}')


def formaturas_alternativas(grade, disciplinas, hoje=None):
    """'E se' eu fizer X horas por semestre? → [(horas, formatura), ...]"""
    return [(horas, montar_plano(grade, disciplinas, limite=horas, hoje=hoje).formatura)
            for horas in ALTERNATIVAS]

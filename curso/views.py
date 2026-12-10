from django import forms
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from estudos.models import proximo_letivo, semestre_letivo

from .models import DisciplinaGrade, Grade
from .planejador import formaturas_alternativas, letivo_valido, montar_plano, regra_de_oferta

SEMESTRES = range(1, 9)


class SituacaoForm(forms.ModelForm):
    class Meta:
        model = DisciplinaGrade
        fields = ['situacao', 'semestre_cursado', 'nota_final']


# ===== Cálculos =====

def contar_horas(disciplinas, exigido):
    """Horas de um bloco por situação, sem passar do exigido.
    Ex.: optativas exigem 160h; se você fez 240h, contam só 160h.
    A ordem de preenchimento é: concluída → compensada → cursando → falta."""
    def soma(situacao):
        return sum(d.carga_horaria for d in disciplinas if d.situacao == situacao)

    restante = exigido
    partes = {}
    for situacao in ('concluida', 'compensada', 'cursando'):
        partes[situacao] = min(soma(situacao), restante)
        restante -= partes[situacao]
    partes['falta'] = restante
    partes['exigido'] = exigido
    partes['feito'] = partes['concluida'] + partes['compensada']
    return partes


def com_porcentagens(partes):
    """Acrescenta a largura (%) de cada pedaço da barra."""
    total = partes['exigido'] or 1
    for chave in ('concluida', 'compensada', 'cursando', 'falta'):
        partes[f'pct_{chave}'] = partes[chave] / total * 100
    partes['pct_feito'] = partes['feito'] / total * 100
    return partes


def progresso(grade, disciplinas):
    por_bloco = {b: [d for d in disciplinas if d.bloco == b] for b, _ in DisciplinaGrade.BLOCOS}
    blocos = [
        ('Obrigatórias', contar_horas(por_bloco['obrigatoria'],
                                      sum(d.carga_horaria for d in por_bloco['obrigatoria']))),
        ('Optativas', contar_horas(por_bloco['optativa'], grade.horas_optativas)),
        ('Transversais', contar_horas(por_bloco['transversal'], grade.horas_transversais)),
    ]
    total = {chave: sum(b[chave] for _, b in blocos)
             for chave in ('concluida', 'compensada', 'cursando', 'falta', 'exigido', 'feito')}
    total = com_porcentagens(total)
    total['pct_projecao'] = (total['feito'] + total['cursando']) / (total['exigido'] or 1) * 100
    return total, [(nome, com_porcentagens(partes)) for nome, partes in blocos]


def media_geral(disciplinas):
    """Média das notas finais, ponderada pela carga horária."""
    com_nota = [d for d in disciplinas if d.situacao == 'concluida' and d.nota_final is not None]
    horas = sum(d.carga_horaria for d in com_nota)
    if not horas:
        return None
    return sum(d.nota_final * d.carga_horaria for d in com_nota) / horas


# ===== Páginas =====

def index(request):
    grade = Grade.objects.do_usuario(request.user).select_related('categoria').first()
    if grade is None:
        return render(request, 'curso/sem_grade.html')

    disciplinas = list(grade.disciplinas.select_related('disciplina').prefetch_related('pre_requisitos', 'libera'))
    total, blocos = progresso(grade, disciplinas)
    obrigatorias = [d for d in disciplinas if d.bloco == 'obrigatoria']

    for d in disciplinas:
        d.pendentes = d.pre_requisitos_pendentes()
    plano = montar_plano(grade, disciplinas)

    # Liberadas: as que destravam mais disciplinas vêm primeiro (bom critério para a matrícula)
    liberadas = sorted([d for d in obrigatorias if d.liberada],
                       key=lambda d: (-len(d.libera.all()), d.semestre))
    travadas = [d for d in obrigatorias if d.situacao in ('nao_cursada', 'reprovada') and d.pendentes]

    mapa = [{
        'semestre': s,
        'disciplinas': [d for d in obrigatorias if d.semestre == s],
    } for s in SEMESTRES]
    for coluna in mapa:
        coluna['horas_feitas'] = sum(d.carga_horaria for d in coluna['disciplinas'] if d.feita)
        coluna['horas'] = sum(d.carga_horaria for d in coluna['disciplinas'])

    return render(request, 'curso/index.html', {
        'grade': grade,
        'total': total,
        'blocos': blocos,
        'media': media_geral(disciplinas),
        'mapa': mapa,
        'optativas': [d for d in disciplinas if d.bloco == 'optativa'],
        'transversais': [d for d in disciplinas if d.bloco == 'transversal'],
        'liberadas': liberadas,
        'travadas': travadas,
        'situacoes': DisciplinaGrade.SITUACOES,
        'letivo_atual': semestre_letivo(timezone.localdate()),
        'plano': plano,
    })


@require_POST
def mudar_situacao(request, disciplina_id):
    item = get_object_or_404(DisciplinaGrade.objects.do_usuario(request.user)
                             .select_related('grade__categoria', 'disciplina'), id=disciplina_id)
    form = SituacaoForm(request.POST, instance=item)
    if not form.is_valid():
        for erros in form.errors.values():
            for erro in erros:
                messages.error(request, erro)
    else:
        item = form.save()
        if item.situacao == 'cursando':
            if not item.semestre_cursado:
                item.semestre_cursado = semestre_letivo(timezone.localdate())
                item.save(update_fields=['semestre_cursado'])
            if item.ligar_aos_estudos():
                messages.success(request, f'"{item.nome}" está em Estudos, no semestre {item.disciplina.periodo}.')
        elif item.situacao == 'concluida' and item.nota_final is None and item.disciplina:
            # aproveita o Grau Final calculado em Estudos (GA e GB)
            if item.disciplina.grau_final is not None:
                item.nota_final = item.disciplina.grau_final
                item.save(update_fields=['nota_final'])

    destino = request.POST.get('proximo')
    if destino and url_has_allowed_host_and_scheme(destino, allowed_hosts={request.get_host()}):
        return redirect(destino)
    return redirect(reverse('curso:index') + f'#d{item.id}')


# ===== Planejador de semestres =====

def disciplinas_do_planejador(grade):
    return list(grade.disciplinas.prefetch_related('pre_requisitos', 'libera'))


def planejador(request):
    grade = Grade.objects.do_usuario(request.user).first()
    if grade is None:
        return render(request, 'curso/sem_grade.html')
    disciplinas = disciplinas_do_planejador(grade)
    plano = montar_plano(grade, disciplinas)

    for semestre in plano.semestres:
        for item in semestre.itens:
            item.regra = regra_de_oferta(item.disciplina)
    # uma coluna vazia a mais no fim, para dar para empurrar alguma disciplina para depois
    letivos = [s.letivo for s in plano.semestres]
    extra = proximo_letivo(letivos[-1]) if letivos else None

    # para o "escolher" das vagas: optativas/transversais ainda não feitas nem colocadas no plano
    no_plano = {i.disciplina.id for s in plano.semestres for i in s.itens}
    escolhas = {bloco: [d for d in disciplinas if d.bloco == bloco and d.situacao in ('nao_cursada', 'reprovada')
                        and d.id not in no_plano]
                for bloco in ('optativa', 'transversal')}

    return render(request, 'curso/planejador.html', {
        'escolhas': escolhas,
        'grade': grade,
        'plano': plano,
        'extra': extra,
        'letivos': letivos + [extra] if extra else letivos,
        'alternativas': formaturas_alternativas(grade, disciplinas),
        'ofertas': DisciplinaGrade.OFERTAS,
    })


@require_POST
def planejar_limite(request):
    grade = get_object_or_404(Grade.objects.do_usuario(request.user))
    try:
        horas = int(request.POST.get('horas_por_semestre', ''))
    except ValueError:
        horas = 0
    if 40 <= horas <= 800:
        grade.horas_por_semestre = horas
        grade.save(update_fields=['horas_por_semestre'])
    else:
        messages.error(request, 'O limite precisa ficar entre 40 e 800 horas.')
    return redirect('curso:planejador')


@require_POST
def ajustar_planejada(request, disciplina_id):
    """Fixa a disciplina num semestre (arrastando ou pela janela), solta (volta ao automático)
    ou muda a oferta dela. Só os campos enviados mudam."""
    item = get_object_or_404(DisciplinaGrade.objects.do_usuario(request.user), id=disciplina_id)
    campos = []
    if 'semestre_planejado' in request.POST:
        letivo = request.POST['semestre_planejado'].strip()
        if letivo and not letivo_valido(letivo):
            return JsonResponse({'erro': 'semestre inválido'}, status=400)
        item.semestre_planejado = letivo
        campos.append('semestre_planejado')
    if 'oferta' in request.POST:
        oferta = request.POST['oferta']
        if oferta not in dict(DisciplinaGrade.OFERTAS):
            return JsonResponse({'erro': 'oferta inválida'}, status=400)
        item.oferta = oferta
        campos.append('oferta')
    if campos:
        item.save(update_fields=campos)
    if request.headers.get('X-Requested-With') == 'fetch':
        return JsonResponse({'ok': True})
    return redirect(reverse('curso:planejador') + f'#p{item.id}')


@require_POST
def escolher_vaga(request):
    """Troca uma vaga de optativa/transversal por uma disciplina de verdade, fixada no semestre da vaga."""
    item = get_object_or_404(DisciplinaGrade.objects.do_usuario(request.user).exclude(bloco='obrigatoria'),
                             id=request.POST.get('disciplina') or 0)
    letivo = request.POST.get('semestre_planejado', '')
    if not letivo_valido(letivo):
        return JsonResponse({'erro': 'semestre inválido'}, status=400)
    item.semestre_planejado = letivo
    item.save(update_fields=['semestre_planejado'])
    messages.success(request, f'"{item.nome}" entrou no plano em {letivo}.')
    return redirect(reverse('curso:planejador') + f'#p{item.id}')


@require_POST
def transversal_no_intensivo(request):
    """Liga/desliga: a transversal que falta é feita no intensivo, fora dos semestres."""
    grade = get_object_or_404(Grade.objects.do_usuario(request.user))
    grade.transversal_no_intensivo = request.POST.get('valor') == '1'
    grade.save(update_fields=['transversal_no_intensivo'])
    return redirect('curso:planejador')


@require_POST
def soltar_ajustes(request):
    grade = get_object_or_404(Grade.objects.do_usuario(request.user))
    grade.disciplinas.update(semestre_planejado='')
    messages.success(request, 'Ajustes desfeitos: o plano voltou a ser todo automático.')
    return redirect('curso:planejador')

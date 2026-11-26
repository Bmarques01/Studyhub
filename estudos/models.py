from decimal import ROUND_UP, Decimal

from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone

from config.donos import DoUsuarioManager, campo_dono

validar_cor = RegexValidator(r'^#[0-9a-fA-F]{6}$', 'Use uma cor no formato #rrggbb.')


class Categoria(models.Model):
    """Nível mais alto: ex. Ciência da Computação, Cloud Computing, Estudos livres."""

    # choices = lista fechada de opções: (valor salvo no banco, texto mostrado na tela)
    TIPOS = [
        ('graduacao', 'Graduação'),
        ('pos', 'Pós-graduação'),
        ('outro', 'Outro'),
    ]

    # O tipo decide como a categoria se divide. Para mudar a regra, é só mexer aqui.
    DIVISAO_POR_TIPO = {
        'graduacao': 'semestre',  # semestre letivo: 2026/1, 2026/2...
        'pos': 'modulo',
        'outro': '',
    }

    dono = campo_dono()
    nome = models.CharField(max_length=100)
    tipo = models.CharField(max_length=10, choices=TIPOS, default='outro')
    criado_em = models.DateTimeField(auto_now_add=True)

    # Quem é o dono (ver config/donos.py): aqui é o próprio campo; nos de baixo, o da categoria
    CAMINHO_DO_DONO = 'dono'
    objects = DoUsuarioManager()

    class Meta:
        ordering = ['criado_em']

    def __str__(self):
        return self.nome

    @property
    def divisao(self):
        """'semestre', 'modulo' ou '' (sem divisão), de acordo com o tipo."""
        return self.DIVISAO_POR_TIPO.get(self.tipo, '')

    @property
    def nome_periodo(self):
        """Como chamar cada período desta categoria: 'semestre', 'módulo' ou ''."""
        return {'semestre': 'semestre', 'modulo': 'módulo'}.get(self.divisao, '')


def semestre_letivo(dia):
    """Semestre letivo de uma data: janeiro a junho = /1, julho a dezembro = /2. Ex.: '2026/2'."""
    return f'{dia.year}/{1 if dia.month <= 6 else 2}'


def proximo_letivo(nome):
    """'2026/1' → '2026/2' → '2027/1'."""
    ano, semestre = map(int, nome.split('/'))
    return f'{ano}/2' if semestre == 1 else f'{ano + 1}/1'


class Periodo(models.Model):
    """Um semestre ou módulo dentro de uma categoria. Ex.: 5º semestre, Módulo 2."""

    categoria = models.ForeignKey(Categoria, on_delete=models.CASCADE, related_name='periodos')
    nome = models.CharField(max_length=100)
    ordem = models.PositiveIntegerField(default=0)  # define a ordem na tela

    CAMINHO_DO_DONO = 'categoria__dono'
    objects = DoUsuarioManager()

    class Meta:
        ordering = ['ordem', 'id']
        verbose_name = 'período'

    def __str__(self):
        return f'{self.categoria} · {self.nome}'

    @classmethod
    def letivo_atual(cls, categoria):
        """O período do semestre letivo de hoje (ex.: '2026/2') nesta categoria; cria se não existir."""
        nome = semestre_letivo(timezone.localdate())
        periodo = categoria.periodos.filter(nome=nome).first()
        if periodo is None:
            periodo = cls.objects.create(categoria=categoria, nome=nome,
                                         ordem=categoria.periodos.count() + 1)
        return periodo


class Disciplina(models.Model):
    """Ex.: Redes 2, Kubernetes. Pertence a uma categoria e, opcionalmente, a um período."""

    # ForeignKey = "pertence a". on_delete=CASCADE: apagar a categoria apaga as disciplinas dela.
    categoria = models.ForeignKey(Categoria, on_delete=models.CASCADE, related_name='disciplinas')
    # SET_NULL: apagar o período não apaga a disciplina, ela só fica "sem período"
    periodo = models.ForeignKey(Periodo, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='disciplinas')
    nome = models.CharField(max_length=100)
    cor = models.CharField(max_length=7, default='#e0609a', validators=[validar_cor])
    arquivada = models.BooleanField(default=False)  # some das listas, mas o histórico fica
    criada_em = models.DateTimeField(auto_now_add=True)

    CAMINHO_DO_DONO = 'categoria__dono'
    objects = DoUsuarioManager()

    # Notas (de 0 a 10). Vazias até você lançar.
    nota_ga = models.DecimalField('Grau A', max_digits=4, decimal_places=2, null=True, blank=True,
                                  validators=[MinValueValidator(0), MaxValueValidator(10)])
    nota_gb = models.DecimalField('Grau B', max_digits=4, decimal_places=2, null=True, blank=True,
                                  validators=[MinValueValidator(0), MaxValueValidator(10)])

    # Regra da faculdade: Grau Final = GA × 0,33 + GB × 0,67, aprova com 6,0
    PESO_GA = Decimal('0.33')
    PESO_GB = Decimal('0.67')
    MEDIA_APROVACAO = Decimal('6.0')

    class Meta:
        ordering = ['nome']

    def __str__(self):
        return self.nome

    @property
    def grau_final(self):
        """Nota final, se GA e GB já foram lançados; senão None."""
        if self.nota_ga is None or self.nota_gb is None:
            return None
        return (self.nota_ga * self.PESO_GA + self.nota_gb * self.PESO_GB).quantize(Decimal('0.01'))

    @property
    def gb_necessario(self):
        """Quanto precisa tirar no GB para chegar na média, sabendo o GA.
        Arredonda para cima (6,4925 vira 6,50), para garantir a aprovação."""
        if self.nota_ga is None:
            return None
        falta = (self.MEDIA_APROVACAO - self.nota_ga * self.PESO_GA) / self.PESO_GB
        return max(Decimal('0'), falta.quantize(Decimal('0.01'), rounding=ROUND_UP))

    @property
    def situacao(self):
        """'aprovada', 'reprovada', 'possivel' (dá para passar), 'impossivel' (GB > 10) ou 'sem_notas'."""
        if self.grau_final is not None:
            return 'aprovada' if self.grau_final >= self.MEDIA_APROVACAO else 'reprovada'
        if self.gb_necessario is not None:
            return 'impossivel' if self.gb_necessario > 10 else 'possivel'
        return 'sem_notas'


class Topico(models.Model):
    """Ex.: Serviços de Enlace. Pertence a uma disciplina."""

    disciplina = models.ForeignKey(Disciplina, on_delete=models.CASCADE, related_name='topicos')
    nome = models.CharField(max_length=150)

    CAMINHO_DO_DONO = 'disciplina__categoria__dono'
    objects = DoUsuarioManager()

    class Meta:
        ordering = ['nome']
        verbose_name = 'tópico'

    def __str__(self):
        return self.nome

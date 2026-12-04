from django.db import models
from django.contrib.auth.models import User
import secrets
from datetime import timedelta
from django.utils import timezone


class Perfil(models.Model):
    """Perfil completo do usuario/responsavel"""
    
    GENERO_CHOICES = [
        ('M', 'Masculino'),
        ('F', 'Feminino'),
        ('O', 'Outro'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='perfil')
    telefone = models.CharField(max_length=20, blank=True, null=True)
    cpf = models.CharField(max_length=14, blank=True, null=True)
    rg = models.CharField(max_length=30, blank=True, null=True)
    data_nascimento = models.DateField(null=True, blank=True)
    endereco = models.CharField(max_length=200, blank=True, null=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    is_responsavel = models.BooleanField(default=True)
    is_tambem_aluno = models.BooleanField(default=False)
    genero = models.CharField(max_length=1, choices=GENERO_CHOICES, blank=True, null=True)
    
    def __str__(self):
        return f"Perfil de {self.user.get_full_name() or self.user.username}"
    
    class Meta:
        verbose_name = 'Perfil'
        verbose_name_plural = 'Perfis'


class Turma(models.Model):
    """Turmas de ballet (unificada com Aulas)"""
    
    DIAS_SEMANA = [
        ('Segunda', 'Segunda-feira'),
        ('Terça', 'Terça-feira'),
        ('Quarta', 'Quarta-feira'),
        ('Quinta', 'Quinta-feira'),
        ('Sexta', 'Sexta-feira'),
        ('Sábado', 'Sábado'),
    ]
    
    TIPOS = [
        ('turma', 'Turma'),
        ('aula_experimental', 'Aula Experimental'),
    ]
    
    nome = models.CharField(max_length=100, unique=True)
    descricao = models.TextField(blank=True)
    faixa_etaria = models.CharField(
        max_length=50,
        blank=True,
        help_text="Ex: 3 a 5 anos (aparece no card da turma no site)",
    )
    horario = models.CharField(max_length=100, blank=True, help_text="Ex: Segunda e Quarta 14h-15h")
    professor = models.CharField(max_length=100, blank=True)
    capacidade_maxima = models.IntegerField(default=20, help_text="Número máximo de alunas")
    ativa = models.BooleanField(default=True)

    REGIMES_PRECO = [
        ('normal', 'Normal (recebe descontos e campanhas)'),
        ('fixo', 'Preço fixo (não recebe descontos e não conta como modalidade)'),
        ('fixo_conta', 'Preço fixo (não recebe descontos, mas conta como modalidade)'),
    ]
    valor_mensalidade = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True,
        verbose_name='Valor da mensalidade',
        help_text='Valor cheio da mensalidade desta turma (usado no cálculo automático).',
    )
    regime_preco = models.CharField(
        max_length=12, choices=REGIMES_PRECO, default='normal', verbose_name='Preço e descontos',
    )
    disponivel_experimental = models.BooleanField(
        default=True,
        verbose_name='Disponível para aula experimental'
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    
    dia_semana = models.CharField(max_length=20, choices=DIAS_SEMANA, blank=True, null=True)
    tipo = models.CharField(max_length=20, choices=TIPOS, default='turma')
    
    professor_responsavel = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='turmas_ministradas',
        verbose_name='Professor responsável'
    )
    
    def __str__(self):
        return self.nome
    
    @property
    def total_alunas(self):
        return self.alunas.filter(ativa=True).count()
    
    @property
    def vagas_disponiveis(self):
        return self.capacidade_maxima - self.total_alunas
    
    @property
    def percentual_ocupacao(self):
        if self.capacidade_maxima == 0:
            return 0
        return int((self.total_alunas / self.capacidade_maxima) * 100)
    
    class Meta:
        verbose_name = 'Turma'
        verbose_name_plural = 'Turmas'
        ordering = ['nome']


class Aluna(models.Model):
    TIPO_ALUNAS = [
        ('infantil', 'Infantil (com responsável)'),
        ('adulto', 'Adulto (sem responsável)'),
    ]
    
    GENERO_CHOICES = [
        ('M', 'Masculino'),
        ('F', 'Feminino'),
        ('O', 'Outro'),
    ]
    
    responsavel = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='alunas')
    usuario = models.OneToOneField(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='aluna_vinculada'
    )
    tipo_aluna = models.CharField(max_length=20, choices=TIPO_ALUNAS, default='infantil')
    nome = models.CharField(max_length=100)
    genero = models.CharField(max_length=1, choices=GENERO_CHOICES, blank=True, null=True)
    data_nascimento = models.DateField(null=True, blank=True)
    turmas = models.ManyToManyField(Turma, blank=True, related_name='alunas')
    ativa = models.BooleanField(default=True)
    data_matricula = models.DateField(auto_now_add=True)
    observacoes = models.TextField(blank=True)

    valor_mensalidade = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='Valor base da mensalidade'
    )
    dia_vencimento = models.PositiveSmallIntegerField(
        default=10,
        verbose_name='Dia do vencimento'
    )
    gerar_mensalidade_automatica = models.BooleanField(
        default=True,
        verbose_name='Gerar mensalidade automática'
    )

    def __str__(self):
        genero_texto = dict(self.GENERO_CHOICES).get(self.genero, '')
        return f"{self.nome} ({genero_texto})" if genero_texto else self.nome

    @property
    def turmas_ativas(self):
        """Turmas ativas em que está matriculada, em ordem alfabética."""
        return sorted((t for t in self.turmas.all() if t.ativa), key=lambda t: t.nome.lower())

    @property
    def turmas_texto(self):
        """'Ballet' · 'Ballet e Jazz' · 'Ballet, Jazz e Sapateado'."""
        from .textos import juntar_nomes

        return juntar_nomes([t.nome for t in self.turmas_ativas])

    @property
    def rotulo_turmas(self):
        """'Turma' quando é uma só, 'Turmas' quando são várias."""
        return 'Turmas' if len(self.turmas_ativas) > 1 else 'Turma'

    @property
    def referente_texto(self):
        """'à turma Ballet' · 'às turmas Ballet e Jazz' · '' (sem turma)."""
        turmas = self.turmas_ativas

        if not turmas:
            return ''

        return ('às turmas ' if len(turmas) > 1 else 'à turma ') + self.turmas_texto

    @property
    def idade(self):
        from datetime import date
        if not self.data_nascimento:
            return None
        hoje = date.today()
        idade = hoje.year - self.data_nascimento.year
        if (hoje.month, hoje.day) < (self.data_nascimento.month, self.data_nascimento.day):
            idade -= 1
        return idade

    # Faixas pelo Estatuto da Criança e do Adolescente: criança até 11 anos (12 incompletos),
    # adolescente de 12 a 17 e adulto a partir dos 18. É só para EXIBIÇÃO: quem acessa a
    # conta e quem paga continua sendo definido por "tipo_aluna".
    IDADE_MAXIMA_INFANTIL = 11
    IDADE_MAIORIDADE = 18

    @property
    def faixa_etaria(self):
        """'infantil' · 'menor' (menor de idade) · 'adulto', calculada pela data de nascimento.
        Sem data de nascimento, segue o tipo cadastrado."""
        idade = self.idade

        if idade is None:
            return 'adulto' if self.tipo_aluna == 'adulto' else 'infantil'

        if idade >= self.IDADE_MAIORIDADE:
            return 'adulto'

        if idade > self.IDADE_MAXIMA_INFANTIL:
            return 'menor'

        return 'infantil'

    @property
    def tem_login_proprio(self):
        return self.tipo_aluna == 'adulto' and self.usuario_id is not None

    class Meta:
        verbose_name = 'Aluna'
        verbose_name_plural = 'Alunas'
        ordering = ['nome']


class RecuperacaoSenha(models.Model):
    """Token para recuperacao de senha via email"""
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    token = models.CharField(max_length=100, unique=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    usado = models.BooleanField(default=False)
    
    def __str__(self):
        return f"Token de {self.user.email}"
    
    def is_valido(self):
        expiracao = self.criado_em + timedelta(hours=24)
        return not self.usado and timezone.now() < expiracao
    
    @classmethod
    def criar_token(cls, user):
        token = secrets.token_urlsafe(32)
        return cls.objects.create(user=user, token=token)
    
    class Meta:
        verbose_name = 'Recuperacao de Senha'
        verbose_name_plural = 'Recuperacoes de Senha'
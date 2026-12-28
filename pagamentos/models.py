from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from usuarios.models import Aluna
from core.feriados import calculadora_da_escola
from datetime import date, datetime
from decimal import Decimal


class Mensalidade(models.Model):
    STATUS_CHOICES = [
        ('pendente', 'Pendente'),
        ('pago', 'Pago'),
        ('atrasado', 'Atrasado'),
        ('cancelado', 'Cancelado'),
    ]

    FORMA_PAGAMENTO_CHOICES = [
        ('pix', 'PIX'),
        ('cartao', 'Cartão de Crédito'),
        ('dinheiro', 'Dinheiro'),
        ('transferencia', 'Transferência'),
    ]

    AVISO_CHOICES = [
        ('vencimento_amanha', 'Aviso 1 dia antes do vencimento'),
        ('vencimento_hoje', 'Aviso no dia do vencimento'),
        ('atraso_1', 'Atraso - dia 1'),
        ('atraso_3', 'Atraso - dia 3'),
        ('atraso_7', 'Atraso - dia 7'),
        ('atraso_15', 'Atraso - dia 15'),
        ('atraso_30', 'Atraso - dia 30'),
    ]

    aluna = models.ForeignKey(Aluna, on_delete=models.CASCADE, related_name='mensalidades')
    responsavel = models.ForeignKey(User, on_delete=models.CASCADE, related_name='mensalidades')
    mes_referencia = models.DateField(verbose_name="Mês de referência")
    valor = models.DecimalField(max_digits=10, decimal_places=2)
    data_vencimento = models.DateField()
    valor_pago = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        verbose_name='Valor pago',
        help_text='Quanto foi de fato recebido, com multa se houve.',
    )
    data_pagamento = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pendente')
    forma_pagamento = models.CharField(max_length=20, choices=FORMA_PAGAMENTO_CHOICES, null=True, blank=True)
    comprovante = models.TextField(blank=True, help_text="ID da transação ou observações")
    asaas_payment_id = models.CharField(max_length=100, blank=True, null=True)
    asaas_customer_id = models.CharField(max_length=100, blank=True, null=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    ultimo_aviso_enviado = models.CharField(
        max_length=30,
        choices=AVISO_CHOICES,
        blank=True,
        null=True,
        verbose_name='Último aviso de WhatsApp enviado'
    )
    data_ultimo_aviso = models.DateField(
        null=True,
        blank=True,
        verbose_name='Data do último aviso enviado'
    )

    class Meta:
        ordering = ['-mes_referencia']
        verbose_name = 'Mensalidade'
        verbose_name_plural = 'Mensalidades'
        constraints = [
            models.UniqueConstraint(
                fields=['aluna', 'mes_referencia'],
                name='unique_mensalidade_aluna_mes_referencia'
            )
        ]

    def __str__(self):
        return f"{self.aluna.nome} - {self.mes_referencia.strftime('%m/%Y')}"

    @property
    def vencimento_efetivo(self):
        """Vencimento que vale para multa e atraso: o próximo dia útil, se cair em dia sem expediente."""
        guardado = getattr(self, '_vencimento_efetivo', None)

        if not guardado or guardado[0] != self.data_vencimento:
            guardado = (self.data_vencimento, calculadora_da_escola()(self.data_vencimento))
            self._vencimento_efetivo = guardado

        return guardado[1]

    def dias_apos_vencimento(self, dia):
        # Até o próprio vencimento não há o que calcular (nem precisa olhar os feriados).
        if dia <= self.data_vencimento:
            return 0
        return max((dia - self.vencimento_efetivo).days, 0)

    @property
    def data_pagamento_dia(self):
        dia = self.data_pagamento
        if isinstance(dia, datetime):
            return timezone.localtime(dia).date() if timezone.is_aware(dia) else dia.date()
        return dia

    @property
    def pago_com_atraso(self):
        dia = self.data_pagamento_dia
        return self.esta_paga and bool(dia) and self.dias_apos_vencimento(dia) > 0

    @property
    def dias_atraso(self):
        if self.status == 'cancelado':
            return 0
        if self.data_pagamento or self.status == 'pago':
            return 0
        if not self.data_vencimento:
            return 0

        return self.dias_apos_vencimento(date.today())

    @property
    def esta_atrasada(self):
        return self.dias_atraso > 0

    @property
    def esta_paga(self):
        return self.status != 'cancelado' and bool(self.data_pagamento or self.status == 'pago')

    def multa_em(self, dia):
        """Multa da regra para um pagamento feito (ou a fazer) no dia informado."""
        dias = self.dias_apos_vencimento(dia)
        if dias <= 0:
            return Decimal('0.00')
        if dias <= 9:
            return Decimal('10.00')
        return Decimal('15.00')

    @property
    def valor_recebido(self):
        """
        O que foi pago. Nas baixas antigas, sem valor registrado, é estimado pela
        regra da multa na data do pagamento.
        """
        if self.valor_pago is not None:
            return Decimal(self.valor_pago)

        dia = self.data_pagamento_dia
        if not dia:
            return Decimal(self.valor)
        return Decimal(self.valor) + self.multa_em(dia)

    @property
    def pagamento_estimado(self):
        return self.esta_paga and self.valor_pago is None and self.valor_recebido != self.valor

    @property
    def acrescimo_atraso(self):
        if self.status == 'cancelado':
            return Decimal('0.00')
        if self.esta_paga:
            return max(self.valor_recebido - Decimal(self.valor), Decimal('0.00'))
        if self.dias_atraso <= 0:
            return Decimal('0.00')
        return self.multa_em(date.today())

    @property
    def valor_atualizado(self):
        if self.esta_paga:
            return self.valor_recebido.quantize(Decimal('0.01'))
        return (Decimal(self.valor) + self.acrescimo_atraso).quantize(Decimal('0.01'))

    @property
    def status_atual(self):
        if self.status == 'cancelado':
            return 'cancelado'
        if self.data_pagamento or self.status == 'pago':
            return 'pago'
        if self.esta_atrasada:
            return 'atrasado'
        return 'pendente'

    def save(self, *args, **kwargs):
        if self.data_pagamento:
            self.status = 'pago'
        elif self.status != 'cancelado':
            self.status = self.status_atual

        # Baixa desfeita: o valor pago deixa de valer.
        if not self.data_pagamento and self.status != 'pago':
            self.valor_pago = None

        super().save(*args, **kwargs)


class WhatsAppMensagemRecebida(models.Model):
    """
    Registro de cada mensagem que alguém envia para o número de WhatsApp
    usado só para disparo de avisos (mensalidades, ensaios).

    Serve para duas coisas:
      * não processar duas vezes a mesma mensagem (a Meta reenvia o aviso
        quando não recebe resposta rápida do servidor); e
      * responder automaticamente no máximo uma vez a cada 24 horas por
        pessoa, informando o número correto de atendimento.

    Por privacidade, o TEXTO da mensagem recebida não é guardado: só quem
    escreveu, o tipo da mensagem e o que o sistema fez com ela.
    """

    STATUS_PROCESSANDO = 'processando'
    STATUS_RESPONDIDA = 'respondida'
    STATUS_IGNORADA = 'ignorada'
    STATUS_ERRO = 'erro'

    STATUS_CHOICES = [
        (STATUS_PROCESSANDO, 'Processando'),
        (STATUS_RESPONDIDA, 'Resposta automática enviada'),
        (STATUS_IGNORADA, 'Ignorada'),
        (STATUS_ERRO, 'Erro ao responder'),
    ]

    # ID da mensagem na Meta (wamid...). Único: evita processar o mesmo
    # aviso duas vezes quando a Meta reenvia.
    wamid = models.CharField(max_length=255, unique=True)
    telefone = models.CharField(max_length=20)
    tipo = models.CharField(max_length=30, blank=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PROCESSANDO,
    )
    motivo = models.CharField(
        max_length=255,
        blank=True,
        help_text='Por que foi ignorada, ou o erro retornado ao responder.',
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-criado_em']
        verbose_name = 'Mensagem recebida no WhatsApp de avisos'
        verbose_name_plural = 'Mensagens recebidas no WhatsApp de avisos'
        indexes = [
            models.Index(fields=['telefone', 'criado_em']),
        ]

    def __str__(self):
        return f'{self.telefone} - {self.get_status_display()}'


class ControlePagamento(models.Model):
    """
    Controle do que a escola paga a quem dá aula numa turma, em um mês.

    As alunas e os valores vêm das mensalidades do mês; os acertos feitos pela administração
    ficam em AjusteControlePagamento e valem SÓ para este controle (a cobrança da família não
    muda). A professora só enxerga o controle depois de "enviado", e vê a cópia que foi enviada.
    """

    turma = models.ForeignKey('usuarios.Turma', on_delete=models.CASCADE, related_name='controles_pagamento')
    mes_referencia = models.DateField(verbose_name='Mês de referência', help_text='Sempre o dia 1 do mês.')
    enviado = models.BooleanField(default=False, verbose_name='Enviado para a professora')
    enviado_em = models.DateTimeField(null=True, blank=True)
    # Cópia do que a professora vê: [{"nome": "...", "valor": "250.00"}, ...]
    enviado_linhas = models.JSONField(default=list, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Controle de pagamento da professora'
        verbose_name_plural = 'Controles de pagamento das professoras'
        unique_together = ('turma', 'mes_referencia')
        ordering = ['-mes_referencia', 'turma__nome']

    def __str__(self):
        return f'{self.turma} · {self.mes_referencia:%m/%Y}'


class AjusteControlePagamento(models.Model):
    """Valor acertado pela administração para uma aluna em um controle (substitui o da mensalidade)."""

    controle = models.ForeignKey(ControlePagamento, on_delete=models.CASCADE, related_name='ajustes')
    aluna = models.ForeignKey(Aluna, on_delete=models.CASCADE, related_name='+')
    valor = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        unique_together = ('controle', 'aluna')

    def __str__(self):
        return f'{self.aluna} · {self.valor}'

"""
Link de pagamento sem login.

O aviso de mensalidade leva um link para uma página com o Pix daquela cobrança. O link
carrega um token ASSINADO (impossível de adivinhar ou de trocar por outra mensalidade) e
vence depois de alguns dias. A página só mostra o necessário e paga a MESMA cobrança que o
site já gera pelo login: pagou por um, o outro passa a mostrar "pago".
"""

from decimal import Decimal

from django.conf import settings
from django.core import signing
from django.urls import reverse

from . import cobranca as cobranca_unica
from .asaas_helper import AsaasAPI
from .models import Mensalidade

SALT = 'pagamentos.link-pagamento'
RECEBIDOS = ('RECEIVED', 'CONFIRMED', 'RECEIVED_IN_CASH')
ABERTOS_ASAAS = ('PENDING', 'OVERDUE')
CPF_PADRAO = '24971563792'  # mesmo valor do pagamento pelo login (mantido de propósito)


def gerar_token(mensalidade):
    return signing.dumps({'m': mensalidade.pk}, salt=SALT, compress=True)


def mensalidade_do_token(token):
    """A mensalidade do link, ou None se o link for inválido, adulterado ou vencido."""
    try:
        dados = signing.loads(
            token or '',
            salt=SALT,
            max_age=settings.LINK_PAGAMENTO_VALIDADE_DIAS * 86400,
        )
        pk = int(dados['m'])
    except (signing.BadSignature, KeyError, TypeError, ValueError):
        return None

    return Mensalidade.objects.select_related('aluna', 'responsavel').filter(pk=pk).first()


def url_pagamento(mensalidade):
    caminho = reverse('pagar_por_link', args=[gerar_token(mensalidade)])

    return f'{settings.SITE_URL}{caminho}'


def _baixar(cobranca, payment_id, valor=None):
    from .views import marcar_cobranca_como_paga

    marcar_cobranca_como_paga(cobranca.itens, 'pix', payment_id, valor)

    return cobranca_unica.Cobranca(cobranca_unica.itens_do_pagamento(payment_id) or cobranca.itens)


def _dados_do_cliente(responsavel):
    perfil = getattr(responsavel, 'perfil', None)
    cpf = ''.join(c for c in (getattr(perfil, 'cpf', '') or '') if c.isdigit())

    if len(cpf) != 11:
        cpf = CPF_PADRAO

    return {
        'name': responsavel.get_full_name() or responsavel.username,
        'email': responsavel.email,
        'cpfCnpj': cpf,
    }


def situacao_do_pagamento(mensalidade):
    """'pago' · 'cancelado' · 'aberto' (olha o banco e, se preciso, o Asaas)."""
    cobranca = cobranca_unica.cobranca_da_mensalidade(mensalidade)
    estado = mensalidade.status_atual

    if estado == 'cancelado':
        return 'cancelado', cobranca

    if estado == 'pago':
        return 'pago', cobranca

    payment_id = cobranca.payment_id_existente

    if payment_id:
        dados = AsaasAPI().consultar_cobranca(payment_id)

        if dados and dados.get('status') in RECEBIDOS:
            return 'pago', _baixar(cobranca, payment_id, dados.get('value'))

    return 'aberto', cobranca


def obter_pix(mensalidade):
    """
    Devolve o Pix da cobrança desta mensalidade (reaproveita o existente se o valor bate).

    Retorna um dict: estado ('pago' | 'cancelado' | 'pix' | 'erro'), cobranca e, quando for
    'pix', payment_id, pix_data e valor.
    """
    estado, cobranca = situacao_do_pagamento(mensalidade)

    if estado != 'aberto':
        return {'estado': estado, 'cobranca': cobranca}

    asaas = AsaasAPI()
    valor = Decimal(str(cobranca.valor_atualizado)).quantize(Decimal('0.01'))
    existente = cobranca.payment_id_existente

    try:
        if existente:
            dados = asaas.consultar_cobranca(existente)

            if dados and dados.get('status') in ABERTOS_ASAAS:
                valor_asaas = Decimal(str(dados.get('value', '0'))).quantize(Decimal('0.01'))

                if valor_asaas == valor:
                    qr = asaas.obter_qrcode_pix(existente)

                    if qr:
                        return _como_pix(cobranca, existente, qr, valor)

        resultado = asaas.criar_cobranca_pix(
            valor=valor,
            descricao=cobranca.descricao,
            customer_data=_dados_do_cliente(mensalidade.responsavel),
            external_reference=cobranca.referencia_externa,
        )
    except Exception:  # a página mostra uma mensagem simples; o detalhe vai para o log
        import logging
        logging.getLogger(__name__).exception('Erro ao gerar Pix pelo link de pagamento')
        return {'estado': 'erro', 'cobranca': cobranca}

    if not resultado or 'error' in resultado or 'id' not in resultado:
        return {'estado': 'erro', 'cobranca': cobranca}

    from .views import guardar_pagamento_na_cobranca

    guardar_pagamento_na_cobranca(cobranca, resultado['id'], resultado.get('customer'))

    if resultado.get('status') in RECEBIDOS:
        return {'estado': 'pago', 'cobranca': _baixar(cobranca, resultado['id'], resultado.get('value'))}

    qr = asaas.obter_qrcode_pix(resultado['id'])

    if not qr:
        return {'estado': 'erro', 'cobranca': cobranca}

    return _como_pix(cobranca, resultado['id'], qr, valor)


def _como_pix(cobranca, payment_id, qr, valor):
    from .views import guardar_pagamento_na_cobranca, extrair_pix_data

    guardar_pagamento_na_cobranca(cobranca, payment_id)

    return {
        'estado': 'pix',
        'cobranca': cobranca,
        'payment_id': payment_id,
        'pix_data': extrair_pix_data(qr),
        'valor': valor,
    }

"""Lógica do controle de pagamento da professora (alunas e valores vindos das mensalidades)."""

import re
from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone

from usuarios.models import Aluna, Turma

from .models import AjusteControlePagamento, ControlePagamento, Mensalidade

CENTAVOS = Decimal('0.01')
MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho',
         'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']


def formatar_numero(valor):
    """Decimal -> '1.234,56'."""
    texto = f'{Decimal(valor).quantize(CENTAVOS):,.2f}'

    return texto.replace(',', '#').replace('.', ',').replace('#', '.')


def formatar_moeda(valor):
    return f'R$ {formatar_numero(valor)}'


def ler_valor(texto):
    """'1.234,56' · '250,5' · '250.50' · 'R$ 90' -> Decimal. Vazio -> None. Inválido/negativo -> ValueError."""
    texto = re.sub(r'[Rr]\$|\s', '', texto or '')

    if not texto:
        return None

    if ',' in texto:
        texto = texto.replace('.', '').replace(',', '.')

    try:
        valor = Decimal(texto).quantize(CENTAVOS)
    except InvalidOperation:
        raise ValueError(texto)

    if not valor.is_finite() or valor < 0 or valor > Decimal('99999999.99'):
        raise ValueError(texto)

    return valor


def primeiro_dia(texto):
    """'2026-12' -> date(2026, 12, 1). Inválido -> None."""
    try:
        ano, mes = (texto or '').split('-')
        return date(int(ano), int(mes), 1)
    except (ValueError, TypeError):
        return None


def nome_do_mes(mes_referencia):
    return f'{MESES[mes_referencia.month - 1]} de {mes_referencia.year}'


def mes_curto(mes_referencia):
    return f'{MESES[mes_referencia.month - 1][:3]}/{mes_referencia.year}'


def obter_controle(turma, mes_referencia):
    controle, _ = ControlePagamento.objects.get_or_create(turma=turma, mes_referencia=mes_referencia)

    return controle


def _situacao(mensalidades):
    if not mensalidades:
        return 'sem'

    abertas = [m for m in mensalidades if m.status_atual != 'cancelado']

    if not abertas:
        return 'cancelado'

    situacoes = {m.status_atual for m in abertas}

    if situacoes == {'pago'}:
        return 'pago'

    return 'atrasado' if 'atrasado' in situacoes else 'pendente'


def linhas(controle):
    """
    Uma linha por aluna ATIVA da turma (inativas ficam de fora). Quem não tem mensalidade no mês
    entra com valor vazio; mensalidade cancelada entra marcada como "cancelada".
    """
    turma = controle.turma
    mes = controle.mes_referencia

    alunas = list(
        Aluna.objects.filter(turmas=turma, ativa=True).distinct().prefetch_related('turmas').order_by('nome')
    )

    mensalidades = {}
    for m in Mensalidade.objects.filter(
        aluna__in=alunas, mes_referencia__year=mes.year, mes_referencia__month=mes.month,
    ):
        mensalidades.setdefault(m.aluna_id, []).append(m)

    ajustes = {a.aluna_id: a.valor for a in controle.ajustes.all()} if controle.pk else {}

    # Aluna em duas turmas da MESMA professora: o valor da mensalidade conta uma vez só, na
    # primeira turma (por nome); na outra o valor padrão é 0,00 (dá para acertar a mão).
    irmas = []
    if turma.professor_responsavel_id:
        irmas = list(
            Turma.objects.filter(professor_responsavel_id=turma.professor_responsavel_id, ativa=True)
            .exclude(tipo='aula_experimental').order_by('nome', 'pk')
        )

    resultado = []

    for aluna in alunas:
        itens = mensalidades.get(aluna.pk, [])
        validas = [m for m in itens if m.status_atual != 'cancelado']
        base = validas or itens
        da_mensalidade = sum((m.valor for m in base), Decimal('0.00')) if base else None
        ajustado = ajustes.get(aluna.pk)

        minhas = {t.pk for t in aluna.turmas.all()}
        dona = next((t for t in irmas if t.pk in minhas), None)
        contada_em = dona.nome if dona is not None and dona.pk != turma.pk else ''
        padrao = Decimal('0.00') if contada_em else da_mensalidade
        valor = ajustado if ajustado is not None else (padrao or Decimal('0.00'))

        resultado.append({
            'aluna': aluna,
            'nome': aluna.nome,
            'situacao': _situacao(itens),
            'mensalidade': da_mensalidade,
            'mensalidade_txt': formatar_moeda(da_mensalidade) if da_mensalidade is not None else '—',
            'mensalidade_num': formatar_numero(da_mensalidade) if da_mensalidade is not None else '',
            'padrao': padrao,
            'padrao_num': formatar_numero(padrao) if padrao is not None else '',
            'contada_em': contada_em,
            'valor': valor,
            'valor_txt': formatar_numero(valor) if (ajustado is not None or padrao is not None) else '',
            'editado': ajustado is not None,
            'tambem': [t.nome for t in aluna.turmas.all() if t.ativa and t.pk != turma.pk],
        })

    return resultado


def total(linhas_):
    return sum((l['valor'] for l in linhas_), Decimal('0.00'))


@transaction.atomic
def salvar_valores(controle, post):
    """
    Lê os campos "valor_<id da turma>_<id da aluna>" e guarda só o que difere da mensalidade.
    Campo vazio = volta ao valor da mensalidade. Levanta ValueError("<nome>") se algum valor for inválido.
    """
    atuais = linhas(controle)
    novos = {}

    for linha in atuais:
        campo = post.get(f'valor_{controle.turma_id}_{linha["aluna"].pk}')

        if campo is None:  # campo não veio no formulário: não mexe
            continue

        try:
            novos[linha['aluna'].pk] = ler_valor(campo)
        except ValueError:
            raise ValueError(linha['nome'])

    for linha in atuais:
        pk = linha['aluna'].pk

        if pk not in novos:
            continue

        valor = novos[pk]
        padrao = linha['padrao']

        if valor is None or (padrao is not None and valor == padrao):
            controle.ajustes.filter(aluna_id=pk).delete()
        else:
            AjusteControlePagamento.objects.update_or_create(
                controle=controle, aluna_id=pk, defaults={'valor': valor},
            )


def enviar(controle):
    """Guarda a cópia que a professora vai ver e libera o acesso."""
    todas = linhas(controle)
    controle.enviado_linhas = [{'nome': l['nome'], 'valor': str(l['valor'])} for l in todas]
    controle.enviado = True
    controle.enviado_em = timezone.now()
    controle.save(update_fields=['enviado_linhas', 'enviado', 'enviado_em', 'atualizado_em'])


def retirar(controle):
    controle.enviado = False
    controle.save(update_fields=['enviado', 'atualizado_em'])


def linhas_enviadas(controle):
    """O que a professora vê: a cópia enviada (não muda se a mensalidade mudar depois)."""
    resultado = [
        {'nome': l['nome'], 'valor': Decimal(l['valor']), 'valor_txt': formatar_numero(Decimal(l['valor']))}
        for l in (controle.enviado_linhas or [])
    ]

    return resultado, total(resultado)

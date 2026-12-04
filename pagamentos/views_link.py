"""Página pública de pagamento (sem login), aberta pelo link do aviso de mensalidade."""

from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from . import link_pagamento

LIMITE_PAGINA = 60  # aberturas da página por endereço, a cada 10 minutos
INTERVALO_CONSULTA = 4  # segundos entre consultas ao Asaas por link


def _ip(request):
    encaminhado = request.META.get('HTTP_X_FORWARDED_FOR', '')

    return (encaminhado.split(',')[0].strip() or request.META.get('REMOTE_ADDR', '')) or 'desconhecido'


def _passou_do_limite(request):
    chave = f'link-pagamento-ip:{_ip(request)}'
    cache.add(chave, 0, 600)

    try:
        return cache.incr(chave) > LIMITE_PAGINA
    except ValueError:
        return False


@never_cache
@require_GET
def pagar_por_link(request, token):
    if _passou_do_limite(request):
        return render(request, 'pagamentos/pagar_link.html', {'estado': 'limite'}, status=429)

    mensalidade = link_pagamento.mensalidade_do_token(token)

    if mensalidade is None:
        return render(request, 'pagamentos/pagar_link.html', {'estado': 'invalido'}, status=404)

    contexto = link_pagamento.obter_pix(mensalidade)
    contexto['mensalidade'] = mensalidade
    contexto['token'] = token

    resposta = render(request, 'pagamentos/pagar_link.html', contexto)
    resposta['Referrer-Policy'] = 'no-referrer'
    resposta['X-Robots-Tag'] = 'noindex, nofollow'

    return resposta


@never_cache
@require_GET
def status_por_link(request, token):
    mensalidade = link_pagamento.mensalidade_do_token(token)

    if mensalidade is None:
        return JsonResponse({'status': 'invalido'}, status=404)

    # Sem pagamento aberto não há o que consultar no Asaas; com um, no máximo 1 consulta a cada poucos segundos.
    if mensalidade.status_atual not in ('pendente', 'atrasado'):
        return JsonResponse({'status': 'paid' if mensalidade.status_atual == 'pago' else 'cancelado'})

    chave = f'link-pagamento-consulta:{mensalidade.pk}'

    if not cache.add(chave, 1, INTERVALO_CONSULTA):
        return JsonResponse({'status': 'pending'})

    estado, _ = link_pagamento.situacao_do_pagamento(mensalidade)

    return JsonResponse({'status': {'pago': 'paid', 'cancelado': 'cancelado'}.get(estado, 'pending')})

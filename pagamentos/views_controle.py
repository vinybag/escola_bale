"""Controle de pagamento da professora: tela da administração e tela da professora."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from usuarios.models import Turma

from . import controle_professora as cp
from .models import ControlePagamento


def _turmas():
    return Turma.objects.filter(ativa=True).exclude(tipo='aula_experimental').select_related(
        'professor_responsavel').order_by('nome')


def _eh_professora(user):
    return user.groups.filter(name='Professores').exists()


def _voltar(turmas, mes):
    from urllib.parse import urlencode

    consulta = urlencode([('turma', t.pk) for t in turmas] + [('mes', f'{mes:%Y-%m}')])

    return redirect(f"{_url_controle()}?{consulta}")


def _url_controle():
    from django.urls import reverse
    return reverse('admin_dashboard:controle_pagamentos')


def _turmas_escolhidas(dados):
    """Turmas marcadas (uma ou várias), sem repetir, na ordem alfabética."""
    ids = [int(v) for v in dados.getlist('turma') if str(v).isdigit()]

    return list(_turmas().filter(pk__in=ids)) if ids else []


@login_required
@require_http_methods(['GET', 'POST'])
def controle_pagamentos(request):
    if not request.user.is_staff:
        return redirect('home')

    dados = request.POST if request.method == 'POST' else request.GET
    hoje = timezone.localdate()
    mes = cp.primeiro_dia(dados.get('mes')) or hoje.replace(day=1)
    escolhidas = _turmas_escolhidas(dados)

    if request.method == 'POST' and escolhidas:
        acao = request.POST.get('acao')
        controles = [cp.obter_controle(t, mes) for t in escolhidas]

        if acao in ('salvar', 'enviar'):
            try:
                for controle in controles:
                    cp.salvar_valores(controle, request.POST)
            except ValueError as erro:
                messages.error(request, f'Valor inválido para {erro}. Use números, por exemplo 250,00.')
                return _voltar(escolhidas, mes)

        if acao == 'salvar':
            messages.success(request, 'Valores salvos.')

        elif acao == 'enviar':
            enviados, sem_professora = [], []

            for controle in controles:
                if controle.turma.professor_responsavel_id:
                    cp.enviar(controle)
                    enviados.append(controle.turma)
                else:
                    sem_professora.append(controle.turma.nome)

            if enviados:
                nomes = sorted({
                    t.professor_responsavel.get_full_name() or t.professor_responsavel.username for t in enviados
                })
                messages.success(
                    request,
                    f'Enviado ({len(enviados)} turma{"s" if len(enviados) > 1 else ""}). '
                    f'{", ".join(nomes)} já pode ver.',
                )

            if sem_professora:
                messages.error(
                    request,
                    'Sem professora responsável (vincule uma na turma para poder enviar): '
                    + ', '.join(sem_professora) + '.',
                )

        elif acao == 'retirar':
            for controle in controles:
                cp.retirar(controle)
            messages.success(request, 'A professora não vê mais este controle.')

        return _voltar(escolhidas, mes)

    secoes = []
    for turma in escolhidas:
        controle = ControlePagamento.objects.filter(turma=turma, mes_referencia=mes).first() or \
            ControlePagamento(turma=turma, mes_referencia=mes)
        lista = cp.linhas(controle)
        soma = cp.total(lista)
        secoes.append({
            'turma': turma, 'controle': controle, 'linhas': lista,
            'total': soma, 'total_txt': cp.formatar_moeda(soma), 'professora': turma.professor_responsavel,
        })

    geral = sum((s['total'] for s in secoes), cp.Decimal('0.00'))
    por_professora = {}
    for sec in secoes:
        chave = sec['turma'].professor_responsavel_id or 0
        item = por_professora.setdefault(chave, {
            'chave': chave,
            'nome': (sec['professora'].get_full_name() or sec['professora'].username) if sec['professora'] else 'Sem professora responsável',
            'total': cp.Decimal('0.00'),
        })
        item['total'] += sec['total']
        sec['chave_professora'] = chave
    resumo_professoras = [
        {**i, 'total_txt': cp.formatar_moeda(i['total'])} for i in por_professora.values()
    ]
    grupos = {}
    for turma in _turmas():
        grupos.setdefault(turma.professor_responsavel, []).append(turma)

    contexto = {
        'turmas': _turmas(),
        'grupos': [
            {'professora': prof, 'turmas': turmas_}
            for prof, turmas_ in sorted(grupos.items(), key=lambda kv: (kv[0] is None, (kv[0].get_full_name() or kv[0].username).lower() if kv[0] else ''))
        ],
        'escolhidas_ids': {t.pk for t in escolhidas},
        'secoes': secoes,
        'resumo_professoras': resumo_professoras if len(resumo_professoras) > 1 else [],
        'varias': len(secoes) > 1,
        'total_geral_txt': cp.formatar_moeda(geral),
        'algum_enviado': any(s['controle'].enviado for s in secoes),
        'algum_nao_enviado': any(not s['controle'].enviado for s in secoes),
        'mes': mes,
        'mes_valor': f'{mes:%Y-%m}',
        'mes_nome': cp.nome_do_mes(mes),
        'mes_curto': cp.mes_curto(mes),
        'tem_linhas': any(s['linhas'] for s in secoes),
    }

    return render(request, 'admin_dashboard/controle_pagamentos/editar.html', contexto)


@login_required
def professor_pagamentos(request):
    if not _eh_professora(request.user):
        return redirect('home')

    controles = (
        ControlePagamento.objects
        .filter(turma__professor_responsavel=request.user, enviado=True)
        .select_related('turma')
        .order_by('-mes_referencia', 'turma__nome')
    )

    meses = {}
    for controle in controles:
        _, soma = cp.linhas_enviadas(controle)
        grupo = meses.setdefault(controle.mes_referencia, {'itens': [], 'total': cp.Decimal('0.00')})
        grupo['itens'].append({'controle': controle, 'total_txt': cp.formatar_moeda(soma)})
        grupo['total'] += soma

    itens = [
        {'mes_nome': cp.nome_do_mes(mes), 'total_txt': cp.formatar_moeda(g['total']),
         'varias': len(g['itens']) > 1, 'itens': g['itens']}
        for mes, g in sorted(meses.items(), reverse=True)
    ]

    return render(request, 'admin_dashboard/controle_pagamentos/professor_lista.html', {'itens': itens})


@login_required
def professor_pagamento_detalhe(request, pk):
    if not _eh_professora(request.user):
        return redirect('home')

    controle = get_object_or_404(
        ControlePagamento.objects.select_related('turma'),
        pk=pk, turma__professor_responsavel=request.user, enviado=True,
    )
    lista, soma = cp.linhas_enviadas(controle)

    return render(request, 'admin_dashboard/controle_pagamentos/professor_detalhe.html', {
        'controle': controle,
        'turma': controle.turma,
        'linhas': lista,
        'total_txt': cp.formatar_moeda(soma),
        'mes_nome': cp.nome_do_mes(controle.mes_referencia),
        'mes_curto': cp.mes_curto(controle.mes_referencia),
        'mes_valor': f'{controle.mes_referencia:%Y-%m}',
    })

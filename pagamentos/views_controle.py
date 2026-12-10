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


def _voltar(turma, mes):
    return redirect(f"{_url_controle()}?turma={turma.pk}&mes={mes:%Y-%m}")


def _url_controle():
    from django.urls import reverse
    return reverse('admin_dashboard:controle_pagamentos')


@login_required
@require_http_methods(['GET', 'POST'])
def controle_pagamentos(request):
    if not request.user.is_staff:
        return redirect('home')

    dados = request.POST if request.method == 'POST' else request.GET
    hoje = timezone.localdate()
    mes = cp.primeiro_dia(dados.get('mes')) or hoje.replace(day=1)
    turma = _turmas().filter(pk=dados.get('turma') or 0).first() if str(dados.get('turma') or '').isdigit() else None

    if request.method == 'POST' and turma:
        acao = request.POST.get('acao')
        controle = cp.obter_controle(turma, mes)

        if acao in ('salvar', 'enviar'):
            try:
                cp.salvar_valores(controle, request.POST)
            except ValueError as erro:
                messages.error(request, f'Valor inválido para {erro}. Use números, por exemplo 250,00.')
                return _voltar(turma, mes)

        if acao == 'salvar':
            messages.success(request, 'Valores salvos.')

        elif acao == 'enviar':
            if not turma.professor_responsavel_id:
                messages.error(
                    request,
                    'Esta turma não tem professora responsável. Vincule uma professora à turma para poder enviar.',
                )
            else:
                cp.enviar(controle)
                nome = turma.professor_responsavel.get_full_name() or turma.professor_responsavel.username
                messages.success(request, f'Enviado. {nome} já pode ver este controle.')

        elif acao == 'retirar':
            cp.retirar(controle)
            messages.success(request, 'A professora não vê mais este controle.')

        return _voltar(turma, mes)

    contexto = {
        'turmas': _turmas(),
        'turma': turma,
        'mes': mes,
        'mes_valor': f'{mes:%Y-%m}',
        'mes_nome': cp.nome_do_mes(mes),
        'mes_curto': cp.mes_curto(mes),
    }

    if turma:
        controle = ControlePagamento.objects.filter(turma=turma, mes_referencia=mes).first() or \
            ControlePagamento(turma=turma, mes_referencia=mes)
        lista = cp.linhas(controle)
        contexto.update({
            'controle': controle,
            'linhas': lista,
            'total': cp.total(lista),
            'total_txt': cp.formatar_moeda(cp.total(lista)),
            'professora': turma.professor_responsavel,
        })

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

    itens = []
    for controle in controles:
        _, soma = cp.linhas_enviadas(controle)
        itens.append({'controle': controle, 'total_txt': cp.formatar_moeda(soma),
                      'mes_nome': cp.nome_do_mes(controle.mes_referencia)})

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

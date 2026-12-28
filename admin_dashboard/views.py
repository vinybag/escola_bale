from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from datetime import datetime
from decimal import Decimal
from django.utils import timezone
from django.db.models import Sum
from django.db import IntegrityError
from django.urls import reverse
from django.db import models
from django.db.models import Case, When, Value, IntegerField
from django.conf import settings
from espetaculo.models import Espetaculo, PedidoIngressoEvento, IngressoEvento
from django.db.models import Q
from datetime import date, timedelta

from django.http import JsonResponse
from espetaculo.models import Espetaculo, AgendaMaquiagemTurma, HorarioMaquiagem, AgendamentoMaquiagem 

from django.views.decorators.http import require_POST



from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from pagamentos.models import Mensalidade
from usuarios.models import Aluna, Turma

from espetaculo.models import (
    Assento,
    Espetaculo,
    AgendaMaquiagemTurma,
    HorarioMaquiagem,
    AgendamentoMaquiagem,
    
)


@login_required
def dashboard(request):
    """Dashboard com dados reais do banco e gráficos."""

    if not request.user.is_staff:
        return redirect("home")

    meses_pt = {
        1: "Janeiro",
        2: "Fevereiro",
        3: "Março",
        4: "Abril",
        5: "Maio",
        6: "Junho",
        7: "Julho",
        8: "Agosto",
        9: "Setembro",
        10: "Outubro",
        11: "Novembro",
        12: "Dezembro",
    }

    hoje = timezone.localdate()
    mes = hoje.month
    ano = hoje.year

    mes_atual = f"{meses_pt[mes]} {ano}"

    total_alunas = Aluna.objects.filter(
        ativa=True,
    ).count()

    total_turmas = Turma.objects.filter(
        ativa=True,
    ).count()

    mensalidades_mes = Mensalidade.objects.filter(
        mes_referencia__month=mes,
        mes_referencia__year=ano,
    )

    mensalidades_pagas_qs = mensalidades_mes.filter(
        status="pago",
    )

    mensalidades_pagas = mensalidades_pagas_qs.count()

    total_recebido = sum(
        (m.valor_recebido for m in mensalidades_pagas_qs),
        Decimal("0.00"),
    )

    mensalidades_pendentes_qs = (
        mensalidades_mes
        .filter(
            data_vencimento__gte=hoje,
            data_pagamento__isnull=True,
        )
        .exclude(
            status__in=[
                "pago",
                "cancelado",
            ],
        )
    )

    mensalidades_pendentes = (
        mensalidades_pendentes_qs.count()
    )

    mensalidades_atrasadas_qs = (
        mensalidades_mes
        .filter(
            data_vencimento__lt=hoje,
            data_pagamento__isnull=True,
        )
        .exclude(
            status__in=[
                "pago",
                "cancelado",
            ],
        )
    )

    mensalidades_atrasadas = (
        mensalidades_atrasadas_qs.count()
    )

    mensalidades_em_aberto_qs = (
        mensalidades_mes
        .filter(
            data_pagamento__isnull=True,
        )
        .exclude(
            status__in=[
                "pago",
                "cancelado",
            ],
        )
    )

    total_a_receber = (
        mensalidades_pendentes_qs.aggregate(
            total=Sum("valor"),
        )["total"]
        or Decimal("0.00")
    )

    total_atrasado = Decimal("0.00")

    for mensalidade in mensalidades_atrasadas_qs:
        try:
            total_atrasado += Decimal(
                str(mensalidade.valor_atualizado)
            )
        except (
            AttributeError,
            TypeError,
            ValueError,
        ):
            total_atrasado += (
                mensalidade.valor
                or Decimal("0.00")
            )

    total_em_aberto = (
        total_atrasado + total_a_receber
    )

    faturamento_meses = []
    faturamento_valores = []

    primeiro_dia_mes_atual = hoje.replace(day=1)

    for quantidade_meses_atras in range(5, -1, -1):
        mes_calculado = primeiro_dia_mes_atual

        for _ in range(quantidade_meses_atras):
            mes_anterior = (
                mes_calculado.replace(day=1)
                - timedelta(days=1)
            )

            mes_calculado = mes_anterior.replace(day=1)

        valor_mes = sum(
            (
                m.valor_recebido
                for m in Mensalidade.objects.filter(
                    mes_referencia__month=mes_calculado.month,
                    mes_referencia__year=mes_calculado.year,
                    status="pago",
                )
            ),
            Decimal("0.00"),
        )

        faturamento_meses.append(
            (
                f"{meses_pt[mes_calculado.month][:3]}/"
                f"{str(mes_calculado.year)[2:]}"
            )
        )

        faturamento_valores.append(
            float(valor_mes)
        )

    turmas_labels = []
    turmas_valores = []

    turmas = Turma.objects.filter(
        ativa=True,
    ).order_by("nome")

    for turma in turmas:
        total_alunas_turma = Aluna.objects.filter(
            turmas=turma,
            ativa=True,
        ).count()

        if total_alunas_turma > 0:
            turmas_labels.append(turma.nome)
            turmas_valores.append(total_alunas_turma)

    status_labels = [
        "Pagas",
        "Pendentes",
        "Atrasadas",
    ]

    status_valores = [
        mensalidades_pagas,
        mensalidades_pendentes,
        mensalidades_atrasadas,
    ]

    context = {
        "total_alunas": total_alunas,
        "total_turmas": total_turmas,
        "total_recebido": total_recebido,
        "mensalidades_pendentes": mensalidades_pendentes,
        "mensalidades_atrasadas": mensalidades_atrasadas,
        "mensalidades_pagas": mensalidades_pagas,
        "total_a_receber": total_a_receber,
        "total_atrasado": total_atrasado,
        "total_em_aberto": total_em_aberto,
        "mes_atual": mes_atual,
        "faturamento_meses": faturamento_meses,
        "faturamento_valores": faturamento_valores,
        "turmas_labels": turmas_labels,
        "turmas_valores": turmas_valores,
        "status_labels": status_labels,
        "status_valores": status_valores,
    }

    return render(
        request,
        "admin_dashboard/dashboard.html",
        context,
    )

@login_required
def alunas_list(request):
    """Lista de todas as alunas com busca e filtros"""

    if not request.user.is_staff:
        return redirect('home')

    from presenca.services import rotulo_mes_atual

    try:
        from usuarios.models import Aluna, Turma
        from django.db.models import Q

        alunas = Aluna.objects.select_related('responsavel', 'usuario').prefetch_related('turmas').all()

        busca = request.GET.get('busca', '')
        if busca:
            alunas = alunas.filter(
                Q(nome__icontains=busca) |
                Q(responsavel__first_name__icontains=busca) |
                Q(responsavel__last_name__icontains=busca) |
                Q(usuario__first_name__icontains=busca) |
                Q(usuario__last_name__icontains=busca) |
                Q(usuario__email__icontains=busca)
            )

        turma = request.GET.get('turma', '')
        if turma:
            alunas = alunas.filter(turmas__nome=turma)

        status = request.GET.get('status', '')
        if status == 'ativas':
            alunas = alunas.filter(ativa=True)
        elif status == 'inativas':
            alunas = alunas.filter(ativa=False)

        # Acompanhar quem ainda falta: filtro "sem data de nascimento" + contagem das ativas
        nascimento = request.GET.get('nascimento', '')
        if nascimento == 'sem':
            alunas = alunas.filter(data_nascimento__isnull=True)

        sem_nascimento_total = Aluna.objects.filter(ativa=True, data_nascimento__isnull=True).count()

        alunas = alunas.distinct().order_by('nome')
        turmas = Turma.objects.filter(ativa=True).values_list('nome', flat=True).distinct()

        # Faltas do mês atual (mesmo cálculo da Lista de presença)
        try:
            from presenca.services import anexar_faltas_do_mes
            alunas = anexar_faltas_do_mes(alunas)
        except Exception as erro_faltas:
            print(f"Erro ao calcular faltas do mês: {erro_faltas}")
            alunas = list(alunas)
            for aluna in alunas:
                aluna.faltas_mes = None

    except Exception as e:
        print(f"Erro ao buscar alunas: {e}")
        import traceback
        traceback.print_exc()
        alunas = []
        turmas = []
        busca = ''
        turma = ''
        status = ''
        nascimento = ''
        sem_nascimento_total = 0

    context = {
        'alunas': alunas,
        'turmas': turmas,
        'busca': busca,
        'turma_filtro': turma,
        'status_filtro': status,
        'nascimento_filtro': nascimento,
        'sem_nascimento_total': sem_nascimento_total,
        'total_alunas': len(alunas) if alunas else 0,
        'faltas_mes_rotulo': rotulo_mes_atual(),
    }

    return render(request, 'admin_dashboard/alunas/list.html', context)

@login_required
def aluna_criar(request):
    """Criar nova aluna (infantil com responsável existente ou adulta com usuário existente)"""

    if not request.user.is_staff:
        return redirect('home')

    from decimal import Decimal, InvalidOperation
    from django.contrib import messages
    from django.contrib.auth.models import User
    from usuarios.models import Aluna, Turma, Perfil

    if request.method == 'POST':
        try:
            nome = request.POST.get('nome', '').strip()
            genero = request.POST.get('genero') or None
            data_nascimento = request.POST.get('data_nascimento') or None
            turmas_ids = request.POST.getlist('turmas')
            ativa = request.POST.get('ativa') == 'on'
            observacoes = request.POST.get('observacoes', '').strip()
            tipo_aluna = request.POST.get('tipo_aluna', 'infantil')

            responsavel_id = request.POST.get('responsavel', '').strip()
            usuario_id = request.POST.get('usuario', '').strip()
            cpf = request.POST.get('cpf', '').strip()
            telefone_aluna = request.POST.get('telefone_aluna', '').strip()

            valor_mensalidade = request.POST.get('valor_mensalidade')
            dia_vencimento = request.POST.get('dia_vencimento') or 10
            gerar_mensalidade_automatica = request.POST.get('gerar_mensalidade_automatica') == 'on'

            if not nome:
                messages.error(request, 'O nome da aluna é obrigatório!')
                return redirect('admin_dashboard:aluna_criar')

            valor_mensalidade_decimal = None
            if valor_mensalidade:
                try:
                    valor_mensalidade_decimal = Decimal(valor_mensalidade)
                    if valor_mensalidade_decimal < 0:
                        messages.error(request, 'O valor da mensalidade não pode ser negativo!')
                        return redirect('admin_dashboard:aluna_criar')
                except (InvalidOperation, ValueError):
                    messages.error(request, 'Informe um valor de mensalidade válido!')
                    return redirect('admin_dashboard:aluna_criar')

            # Cálculo automático (a menos que "Valor manual" esteja marcado)
            from precos import servico as precos_servico

            dados_preco, valor_calculado, erro_preco = precos_servico.valor_calculado_do_formulario(request.POST)

            if erro_preco:
                messages.error(request, erro_preco)
                return redirect('admin_dashboard:aluna_criar')

            if valor_calculado is not None:
                valor_mensalidade_decimal = valor_calculado

            try:
                dia_vencimento = int(dia_vencimento)
                if dia_vencimento < 1 or dia_vencimento > 31:
                    messages.error(request, 'O dia de vencimento deve estar entre 1 e 31!')
                    return redirect('admin_dashboard:aluna_criar')
            except (TypeError, ValueError):
                messages.error(request, 'Informe um dia de vencimento válido!')
                return redirect('admin_dashboard:aluna_criar')

            from contratos import servicos as contratos_servicos

            erro_bolsa = contratos_servicos.validar_bolsa_post(
                request.POST, valor_mensalidade_decimal
            )

            if erro_bolsa:
                messages.error(request, erro_bolsa)
                return redirect('admin_dashboard:aluna_criar')

            responsavel = None
            usuario = None

            if tipo_aluna == 'infantil':
                if not responsavel_id:
                    messages.error(request, 'Selecione um responsável!')
                    return redirect('admin_dashboard:aluna_criar')

                try:
                    responsavel = User.objects.get(
                        id=responsavel_id,
                        is_staff=False,
                        perfil__is_responsavel=True
                    )
                except User.DoesNotExist:
                    messages.error(request, 'Responsável inválido!')
                    return redirect('admin_dashboard:aluna_criar')

                if cpf:
                    perfil, created = Perfil.objects.get_or_create(
                        user=responsavel,
                        defaults={'telefone': '', 'is_responsavel': True}
                    )
                    perfil.cpf = cpf
                    perfil.is_responsavel = True
                    perfil.save()

            else:
                if not usuario_id:
                    messages.error(request, 'Selecione o usuário de acesso da aluna!')
                    return redirect('admin_dashboard:aluna_criar')

                try:
                    usuario = User.objects.get(
                        id=usuario_id,
                        is_staff=False
                    )
                except User.DoesNotExist:
                    messages.error(request, 'Usuário de acesso da aluna inválido!')
                    return redirect('admin_dashboard:aluna_criar')

                perfil, created = Perfil.objects.get_or_create(
                    user=usuario,
                    defaults={
                        'telefone': '',
                        'cpf': cpf or None,
                        'is_responsavel': False
                    }
                )
                if cpf:
                    perfil.cpf = cpf
                if telefone_aluna:
                    perfil.telefone = telefone_aluna
                perfil.is_responsavel = False
                perfil.save()

            turmas_selecionadas = []
            for turma_id in turmas_ids:
                try:
                    turma = Turma.objects.get(id=turma_id, ativa=True)
                    turmas_selecionadas.append(turma)
                except Turma.DoesNotExist:
                    pass

            aluna = Aluna.objects.create(
                nome=nome,
                genero=genero,
                data_nascimento=data_nascimento,
                responsavel=responsavel,
                usuario=usuario,
                tipo_aluna=tipo_aluna,
                ativa=ativa,
                observacoes=observacoes,
                valor_mensalidade=valor_mensalidade_decimal,
                dia_vencimento=dia_vencimento,
                gerar_mensalidade_automatica=gerar_mensalidade_automatica,
            )

            aluna.turmas.set(turmas_selecionadas)
            precos_servico.salvar_formulario(aluna, dados_preco, valor=valor_calculado)
            precos_servico.atualizar_valores_da_familia(aluna)
            contratos_servicos.salvar_bolsa_da_aluna(aluna, request.POST)

            messages.success(request, f'Aluna {nome} criada com sucesso!')
            return redirect('admin_dashboard:alunas_list')

        except Exception as e:
            messages.error(request, f'Erro ao criar aluna: {e}')
            print(f"Erro detalhado: {e}")
            import traceback
            traceback.print_exc()
            return redirect('admin_dashboard:aluna_criar')

    try:
        responsaveis = User.objects.filter(
            is_staff=False,
            perfil__is_responsavel=True
        ).order_by('first_name', 'last_name', 'username')

        usuarios_adultas = User.objects.filter(
            is_staff=False
        ).exclude(
            aluna_vinculada__isnull=False
        ).order_by('first_name', 'last_name', 'username')

        turmas = Turma.objects.filter(ativa=True).order_by('nome')

    except Exception as e:
        print(f"Erro ao buscar dados: {e}")
        responsaveis = []
        usuarios_adultas = []
        turmas = []

    context = {
        'responsaveis': responsaveis,
        'usuarios_adultas': usuarios_adultas,
        'turmas': turmas,
    }

    return render(request, 'admin_dashboard/alunas/criar.html', context)

@login_required
def aluna_detalhes(request, pk):
    """Detalhes de uma aluna"""

    if not request.user.is_staff:
        return redirect('home')

    try:
        from decimal import Decimal
        from usuarios.models import Aluna
        from pagamentos.models import Mensalidade
        from django.db.models import Sum
        from django.contrib import messages

        aluna = Aluna.objects.select_related(
            'responsavel',
            'usuario'
        ).prefetch_related(
            'turmas'
        ).get(pk=pk)

        mensalidades = Mensalidade.objects.filter(aluna=aluna).order_by('-mes_referencia')

        total_pago = sum(
            (m.valor_recebido for m in mensalidades.filter(status='pago')),
            Decimal('0.00'),
        )

        total_pendente = mensalidades.filter(status='pendente').count()

    except Exception as e:
        from django.contrib import messages
        messages.error(request, f'Aluna nao encontrada: {e}')
        return redirect('admin_dashboard:alunas_list')

    context = {
        'aluna': aluna,
        'mensalidades': mensalidades[:12],
        'total_pago': total_pago,
        'total_pendente': total_pendente,
    }

    return render(request, 'admin_dashboard/alunas/detalhes.html', context)


@login_required
def aluna_editar(request, pk):
    """Editar aluna existente."""

    if not request.user.is_staff:
        return redirect('home')

    from django.contrib import messages
    from django.contrib.auth.models import User
    from django.db.models import Q
    from django.shortcuts import get_object_or_404, redirect, render
    from decimal import Decimal, InvalidOperation

    from usuarios.models import Aluna, Perfil, Turma

    aluna = get_object_or_404(
        Aluna.objects.select_related('responsavel', 'usuario'),
        pk=pk
    )

    if request.method == 'POST':
        try:
            aluna.nome = request.POST.get('nome', '').strip()
            aluna.genero = request.POST.get('genero') or None
            aluna.data_nascimento = request.POST.get('data_nascimento') or None
            aluna.ativa = request.POST.get('ativa') == 'on'
            aluna.observacoes = request.POST.get('observacoes', '').strip()
            aluna.tipo_aluna = request.POST.get('tipo_aluna') or aluna.tipo_aluna

            if not aluna.nome:
                messages.error(request, 'O nome da aluna é obrigatório.')
                return redirect(
                    'admin_dashboard:aluna_editar',
                    pk=pk
                )

            valor_mensalidade = request.POST.get('valor_mensalidade', '').strip()
            dia_vencimento = request.POST.get('dia_vencimento') or 10
            gerar_mensalidade_automatica = (
                request.POST.get('gerar_mensalidade_automatica') == 'on'
            )

            if valor_mensalidade:
                try:
                    valor_mensalidade_decimal = Decimal(valor_mensalidade)

                    if valor_mensalidade_decimal < 0:
                        messages.error(
                            request,
                            'O valor da mensalidade não pode ser negativo.'
                        )
                        return redirect(
                            'admin_dashboard:aluna_editar',
                            pk=pk
                        )

                    aluna.valor_mensalidade = valor_mensalidade_decimal

                except (InvalidOperation, ValueError):
                    messages.error(
                        request,
                        'Informe um valor de mensalidade válido.'
                    )
                    return redirect(
                        'admin_dashboard:aluna_editar',
                        pk=pk
                    )
            else:
                aluna.valor_mensalidade = None

            try:
                dia_vencimento = int(dia_vencimento)

                if dia_vencimento < 1 or dia_vencimento > 31:
                    messages.error(
                        request,
                        'O dia de vencimento deve estar entre 1 e 31.'
                    )
                    return redirect(
                        'admin_dashboard:aluna_editar',
                        pk=pk
                    )

                aluna.dia_vencimento = dia_vencimento

            except (TypeError, ValueError):
                messages.error(
                    request,
                    'Informe um dia de vencimento válido.'
                )
                return redirect(
                    'admin_dashboard:aluna_editar',
                    pk=pk
                )

            # Cálculo automático (a menos que "Valor manual" esteja marcado)
            from precos import servico as precos_servico

            dados_preco, valor_calculado, erro_preco = precos_servico.valor_calculado_do_formulario(
                request.POST, aluna
            )

            if erro_preco:
                messages.error(request, erro_preco)
                return redirect('admin_dashboard:aluna_editar', pk=pk)

            if valor_calculado is not None:
                aluna.valor_mensalidade = valor_calculado

            from contratos import servicos as contratos_servicos

            erro_bolsa = contratos_servicos.validar_bolsa_post(
                request.POST, aluna.valor_mensalidade, aluna=aluna
            )

            if erro_bolsa:
                messages.error(request, erro_bolsa)
                return redirect('admin_dashboard:aluna_editar', pk=pk)

            aluna.gerar_mensalidade_automatica = (
                gerar_mensalidade_automatica
            )

            responsavel_id = request.POST.get('responsavel', '').strip()
            usuario_id = request.POST.get('usuario', '').strip()
            telefone_aluna = request.POST.get(
                'telefone_aluna',
                ''
            ).strip()
            cpf = request.POST.get('cpf', '').strip()

            if aluna.tipo_aluna == 'adulto':
                aluna.responsavel = None

                if usuario_id:
                    try:
                        usuario = User.objects.get(
                            id=usuario_id,
                            is_staff=False
                        )
                    except User.DoesNotExist:
                        messages.error(
                            request,
                            'Usuário selecionado não foi encontrado.'
                        )
                        return redirect(
                            'admin_dashboard:aluna_editar',
                            pk=pk
                        )

                    conflito = (
                        Aluna.objects
                        .filter(usuario=usuario)
                        .exclude(pk=aluna.pk)
                        .exists()
                    )

                    if conflito:
                        messages.error(
                            request,
                            'Este usuário já está vinculado a outra aluna.'
                        )
                        return redirect(
                            'admin_dashboard:aluna_editar',
                            pk=pk
                        )

                    aluna.usuario = usuario

                    perfil_aluna, _ = Perfil.objects.get_or_create(
                        user=usuario,
                        defaults={
                            'telefone': '',
                            'is_responsavel': False,
                        }
                    )

                    perfil_aluna.telefone = telefone_aluna
                    perfil_aluna.is_responsavel = False
                    perfil_aluna.save()

                else:
                    aluna.usuario = None

            else:
                aluna.usuario = None

                if responsavel_id:
                    try:
                        aluna.responsavel = User.objects.get(
                            id=responsavel_id,
                            is_staff=False
                        )
                    except User.DoesNotExist:
                        messages.error(
                            request,
                            'Responsável selecionado não foi encontrado.'
                        )
                        return redirect(
                            'admin_dashboard:aluna_editar',
                            pk=pk
                        )
                else:
                    aluna.responsavel = None

            if aluna.responsavel:
                perfil_responsavel, _ = Perfil.objects.get_or_create(
                    user=aluna.responsavel,
                    defaults={
                        'telefone': '',
                        'is_responsavel': True,
                    }
                )

                perfil_responsavel.cpf = cpf
                perfil_responsavel.is_responsavel = True
                perfil_responsavel.save()

            turmas_ids = request.POST.getlist('turmas')
            turmas_selecionadas = []

            for turma_id in turmas_ids:
                try:
                    turma = Turma.objects.get(
                        id=turma_id,
                        ativa=True
                    )
                    turmas_selecionadas.append(turma)
                except Turma.DoesNotExist:
                    pass

            aluna.save()
            aluna.turmas.set(turmas_selecionadas)
            precos_servico.salvar_formulario(aluna, dados_preco)
            precos_servico.atualizar_valores_da_familia(aluna)
            contratos_servicos.salvar_bolsa_da_aluna(aluna, request.POST)

            messages.success(
                request,
                f'Aluna {aluna.nome} atualizada com sucesso!'
            )

            return redirect(
                'admin_dashboard:aluna_detalhes',
                pk=aluna.pk
            )

        except Exception as e:
            messages.error(
                request,
                f'Erro ao atualizar aluna: {e}'
            )
            print(f'Erro detalhado ao atualizar aluna: {e}')

            import traceback
            traceback.print_exc()

            return redirect(
                'admin_dashboard:aluna_editar',
                pk=pk
            )

    try:
        responsaveis = (
            User.objects
            .filter(
                is_staff=False,
                perfil__is_responsavel=True
            )
            .order_by('first_name', 'last_name', 'username')
        )

        usuarios_adultas = (
            User.objects
            .filter(is_staff=False)
            .exclude(aluna_vinculada__isnull=False)
        )

        if aluna.usuario_id:
            usuarios_adultas = (
                User.objects
                .filter(
                    Q(is_staff=False) &
                    (
                        Q(aluna_vinculada__isnull=True) |
                        Q(id=aluna.usuario_id)
                    )
                )
                .order_by('first_name', 'last_name', 'username')
            )
        else:
            usuarios_adultas = usuarios_adultas.order_by(
                'first_name',
                'last_name',
                'username'
            )

        turmas = (
            Turma.objects
            .filter(ativa=True)
            .order_by('nome')
        )

        perfil_responsavel = None
        if aluna.responsavel_id:
            perfil_responsavel = (
                Perfil.objects
                .filter(user_id=aluna.responsavel_id)
                .first()
            )

        perfil_aluna = None
        if aluna.usuario_id:
            perfil_aluna = (
                Perfil.objects
                .filter(user_id=aluna.usuario_id)
                .first()
            )

        if aluna.valor_mensalidade is not None:
            valor_mensalidade_str = (
                f'{aluna.valor_mensalidade:.2f}'
            )
        else:
            valor_mensalidade_str = ''

    except Exception as e:
        print(f'Erro ao buscar dados da edição: {e}')

        responsaveis = []
        usuarios_adultas = []
        turmas = []
        perfil_responsavel = None
        perfil_aluna = None
        valor_mensalidade_str = ''

    context = {
        'aluna': aluna,
        'responsaveis': responsaveis,
        'usuarios_adultas': usuarios_adultas,
        'turmas': turmas,
        'perfil': perfil_responsavel,
        'perfil_aluna': perfil_aluna,
        'valor_mensalidade_str': valor_mensalidade_str,
    }

    return render(
        request,
        'admin_dashboard/alunas/editar.html',
        context
    )

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render

from usuarios.models import Aluna


@login_required
def aluna_definir_senha(request, pk):
    if not request.user.is_staff:
        return redirect('home')

    aluna = get_object_or_404(Aluna, pk=pk)

    if aluna.tipo_aluna != 'adulto':
        messages.error(request, 'Apenas alunas com login próprio podem ter senha definida por aqui.')
        return redirect('admin_dashboard:alunas_list')

    if not aluna.usuario:
        messages.error(request, ('Este aluno ainda não possui um usuário vinculado.' if aluna.genero == 'M' else 'Esta aluna ainda não possui um usuário vinculado.'))
        return redirect('admin_dashboard:alunas_list')

    if request.method == 'POST':
        senha = request.POST.get('senha', '').strip()
        confirmar_senha = request.POST.get('confirmar_senha', '').strip()

        if not senha or not confirmar_senha:
            messages.error(request, 'Preencha os dois campos de senha.')
        elif senha != confirmar_senha:
            messages.error(request, 'As senhas não coincidem.')
        elif len(senha) < 6:
            messages.error(request, 'A senha deve ter pelo menos 6 caracteres.')
        else:
            usuario = aluna.usuario
            usuario.set_password(senha)
            usuario.save()
            messages.success(request, f'Senha da aluna {aluna.nome} atualizada com sucesso.')
            return redirect('admin_dashboard:alunas_list')

    context = {
        'aluna': aluna,
    }
    return render(request, 'admin_dashboard/alunas/definir_senha.html', context)

@login_required
def mensalidades_list(request):
    if not request.user.is_staff:
        return redirect('home')

    try:
        from pagamentos.models import Mensalidade
        from django.db.models import Q
        from django.utils import timezone

        hoje = timezone.localdate()

        mensalidades_qs = Mensalidade.objects.select_related(
            'aluna',
            'aluna__responsavel'
        ).all()

        busca = request.GET.get('busca', '').strip()
        if busca:
            mensalidades_qs = mensalidades_qs.filter(
                Q(aluna__nome__icontains=busca) |
                Q(aluna__responsavel__first_name__icontains=busca) |
                Q(aluna__responsavel__last_name__icontains=busca)
            )

        # Sem filtro na URL: mês e ano atuais. Escolhendo "Todos" (vazio), não filtra.
        mes = request.GET.get('mes', str(hoje.month)).strip()
        ano = request.GET.get('ano', str(hoje.year)).strip()

        if mes:
            mensalidades_qs = mensalidades_qs.filter(mes_referencia__month=int(mes))
        if ano:
            mensalidades_qs = mensalidades_qs.filter(mes_referencia__year=int(ano))

        anos = {d.year for d in Mensalidade.objects.dates('mes_referencia', 'year')}
        anos = [str(a) for a in sorted(anos | {hoje.year}, reverse=True)]

        mensalidades_qs = mensalidades_qs.order_by('-mes_referencia', 'aluna__nome')

        mensalidades = list(mensalidades_qs)

        status = request.GET.get('status', '').strip()
        if status:
            mensalidades = [m for m in mensalidades if m.status_atual == status]

    except Exception as e:
        print(f"Erro ao buscar mensalidades: {e}")
        mensalidades = []
        busca = ''
        status = ''
        mes = ''
        ano = ''
        anos = []

    context = {
        'mensalidades': mensalidades,
        'ano_filtro': ano,
        'anos': anos,
        'busca': busca,
        'status_filtro': status,
        'mes_filtro': mes,
        'total_mensalidades': len(mensalidades),
    }

    return render(request, 'admin_dashboard/mensalidades/list.html', context)


from decimal import Decimal, InvalidOperation
from datetime import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.shortcuts import redirect, render

from pagamentos.models import Mensalidade
from usuarios.models import Aluna


@login_required
def mensalidade_criar(request):
    """Criar mensalidade manual"""

    if not request.user.is_staff:
        return redirect('home')

    def get_alunas():
        return Aluna.objects.filter(ativa=True).order_by('nome')

    def resolver_responsavel_financeiro(aluna):
        if aluna.responsavel:
            return aluna.responsavel

        if aluna.tipo_aluna == 'adulto' and aluna.usuario:
            return aluna.usuario

        return None

    if request.method == 'POST':
        aluna_id = (request.POST.get('aluna') or '').strip()
        mes_referencia = (request.POST.get('mes_referencia') or '').strip()
        data_vencimento = (request.POST.get('data_vencimento') or '').strip()
        valor = (request.POST.get('valor') or '').strip()
        status = (request.POST.get('status') or 'pendente').strip()

        alunas = get_alunas()

        context = {
            'alunas': alunas,
            'form_data': {
                'aluna': aluna_id,
                'mes_referencia': mes_referencia,
                'data_vencimento': data_vencimento,
                'valor': valor,
                'status': status or 'pendente',
            }
        }

        if not all([aluna_id, mes_referencia, data_vencimento, valor]):
            messages.error(request, 'Preencha todos os campos obrigatórios.')
            return render(request, 'admin_dashboard/mensalidades/criar.html', context)

        try:
            aluna = Aluna.objects.get(id=aluna_id, ativa=True)
        except Aluna.DoesNotExist:
            messages.error(request, 'Aluna não encontrada ou inativa.')
            return render(request, 'admin_dashboard/mensalidades/criar.html', context)

        responsavel_financeiro = resolver_responsavel_financeiro(aluna)

        if not responsavel_financeiro:
            if aluna.tipo_aluna == 'infantil':
                mensagem = (
                    f'Não foi possível criar a mensalidade de {aluna.nome}, '
                    'pois ela é infantil e não possui responsável vinculado.'
                )
            else:
                mensagem = (
                    f'Não foi possível criar a mensalidade de {aluna.nome}, '
                    'pois ela não possui responsável financeiro nem usuário próprio vinculado.'
                )

            messages.error(request, mensagem)
            return render(request, 'admin_dashboard/mensalidades/criar.html', context)

        try:
            mes_ref_date = datetime.strptime(f'{mes_referencia}-01', '%Y-%m-%d').date()
        except ValueError:
            messages.error(request, 'Mês de referência inválido.')
            return render(request, 'admin_dashboard/mensalidades/criar.html', context)

        try:
            data_venc_date = datetime.strptime(data_vencimento, '%Y-%m-%d').date()
        except ValueError:
            messages.error(request, 'Data de vencimento inválida.')
            return render(request, 'admin_dashboard/mensalidades/criar.html', context)

        try:
            valor_decimal = Decimal(valor)
        except (InvalidOperation, TypeError):
            messages.error(request, 'Valor inválido para a mensalidade.')
            return render(request, 'admin_dashboard/mensalidades/criar.html', context)

        if valor_decimal <= 0:
            messages.error(request, 'O valor da mensalidade deve ser maior que zero.')
            return render(request, 'admin_dashboard/mensalidades/criar.html', context)

        if status not in ['pendente', 'pago', 'atrasado', 'cancelado']:
            messages.error(request, 'Status inválido.')
            return render(request, 'admin_dashboard/mensalidades/criar.html', context)

        mensalidade_existente = Mensalidade.objects.filter(
            aluna=aluna,
            mes_referencia=mes_ref_date
        ).first()

        if mensalidade_existente:
            messages.error(
                request,
                f'Já existe uma mensalidade para {aluna.nome} no mês {mes_ref_date.strftime("%m/%Y")}.'
            )
            return render(request, 'admin_dashboard/mensalidades/criar.html', context)

        try:
            mensalidade = Mensalidade.objects.create(
                aluna=aluna,
                responsavel=responsavel_financeiro,
                mes_referencia=mes_ref_date,
                data_vencimento=data_venc_date,
                valor=valor_decimal,
                status=status,
            )
        except IntegrityError:
            messages.error(
                request,
                f'Não foi possível criar a mensalidade de {aluna.nome}. Verifique se já existe uma mensalidade para esse mês.'
            )
            return render(request, 'admin_dashboard/mensalidades/criar.html', context)

        messages.success(
            request,
            f'Mensalidade criada com sucesso para {mensalidade.aluna.nome}.'
        )
        return redirect('admin_dashboard:mensalidades_list')

    try:
        alunas = Aluna.objects.filter(ativa=True).order_by('nome')
    except Exception as e:
        print(f"Erro ao buscar alunas: {e}")
        alunas = []

    context = {
        'alunas': alunas,
        'form_data': {
            'aluna': '',
            'mes_referencia': '',
            'data_vencimento': '',
            'valor': '',
            'status': 'pendente',
        }
    }

    return render(request, 'admin_dashboard/mensalidades/criar.html', context)

@login_required
def avisos_list(request):
    """Lista de avisos"""

    if not request.user.is_staff:
        return redirect('home')

    try:
        from calendario_avisos.models import Aviso

        hoje = timezone.localdate()
        busca = request.GET.get('busca', '').strip()
        tipo = request.GET.get('tipo', '').strip()
        tipo_data = request.GET.get('tipo_data', 'proximos')

        avisos = Aviso.objects.all().prefetch_related(
            'turmas', 'alunas', 'professoras'
        )

        if busca:
            avisos = avisos.filter(
                Q(titulo__icontains=busca) |
                Q(descricao__icontains=busca)
            )

        if tipo:
            avisos = avisos.filter(tipo=tipo)

        if tipo_data == 'passados':
            avisos = avisos.filter(
                data_evento__lt=hoje
            ).order_by('-data_evento', '-data_publicacao')
        else:
            avisos = avisos.filter(
                data_evento__gte=hoje
            ).order_by('data_evento', '-data_publicacao')

        total_avisos = avisos.count()

        # Pin "Já enviado" (só quem foi enviado por WhatsApp). Falha aqui
        # nunca esconde a listagem.
        from calendario_avisos.envio_whatsapp import anexar_pin_de_envio
        avisos = anexar_pin_de_envio(avisos)

    except Exception as e:
        print(f"Erro ao buscar avisos: {e}")
        import traceback
        traceback.print_exc()
        avisos = []
        busca = ''
        tipo = ''
        tipo_data = 'proximos'
        total_avisos = 0

    context = {
        'avisos': avisos,
        'busca': busca,
        'tipo_filtro': tipo,
        'tipo_data': tipo_data,
        'total_avisos': total_avisos,
    }

    return render(request, 'admin_dashboard/avisos/list.html', context)


@login_required
def aviso_criar(request):
    """Criar novo aviso"""

    if not request.user.is_staff:
        return redirect('home')

    from django.contrib.auth.models import User
    from usuarios.models import Turma, Aluna
    from calendario_avisos.models import Aviso

    if request.method == 'POST':
        try:
            from django.contrib import messages

            # Pega dados do form
            titulo = request.POST.get('titulo')
            descricao = request.POST.get('descricao')
            data_evento = request.POST.get('data_evento')
            horario = request.POST.get('horario', '').strip()
            tipo = request.POST.get('tipo', 'geral')

            turmas_ids = request.POST.getlist('turmas')
            alunas_ids = request.POST.getlist('alunas')
            professoras_ids = request.POST.getlist('professoras')
            personagens_ids = request.POST.getlist('personagens')
            enviar_whatsapp = request.POST.get('enviar_whatsapp') == 'on'
            lembrar_vespera = request.POST.get('lembrar_vespera') == 'on'

            # Validacao
            if not all([titulo, descricao, data_evento]):
                messages.error(request, 'Preencha todos os campos obrigatorios!')
                return redirect('admin_dashboard:aviso_criar')

            # Cria aviso
            aviso = Aviso.objects.create(
                titulo=titulo,
                descricao=descricao,
                data_evento=data_evento,
                horario=horario,
                tipo=tipo,
                autor=request.user,
                enviar_whatsapp=enviar_whatsapp,
                lembrar_vespera=lembrar_vespera,
            )

            if turmas_ids:
                aviso.turmas.set(Turma.objects.filter(id__in=turmas_ids))

            if alunas_ids:
                aviso.alunas.set(Aluna.objects.filter(id__in=alunas_ids))

            if professoras_ids:
                aviso.professoras.set(
                    User.objects.filter(id__in=professoras_ids, groups__name='Professores')
                )

            if personagens_ids:
                from espetaculo.models import Personagem
                aviso.personagens.set(Personagem.objects.filter(id__in=personagens_ids))

            messages.success(request, f'Aviso "{titulo}" criado com sucesso!')
            return redirect('admin_dashboard:avisos_list')

        except Exception as e:
            from django.contrib import messages
            messages.error(request, f'Erro ao criar aviso: {e}')
            print(f"Erro detalhado: {e}")
            import traceback
            traceback.print_exc()
            return redirect('admin_dashboard:aviso_criar')

    # GET - mostra form
    from espetaculo.models import Personagem
    context = {
        'turmas': Turma.objects.filter(ativa=True).order_by('nome'),
        'professoras': User.objects.filter(
            groups__name='Professores'
        ).order_by('first_name', 'last_name', 'username'),
        'personagens': Personagem.objects.filter(ativo=True).select_related('espetaculo').order_by('espetaculo__titulo', 'ordem', 'nome'),
    }
    return render(request, 'admin_dashboard/avisos/criar.html', context)


@login_required
def aviso_editar(request, pk):
    """Editar aviso existente"""

    if not request.user.is_staff:
        return redirect('home')

    from django.contrib.auth.models import User
    from usuarios.models import Turma, Aluna

    try:
        from calendario_avisos.models import Aviso
        aviso = Aviso.objects.get(pk=pk)
    except Exception as e:
        from django.contrib import messages
        messages.error(request, f'Aviso nao encontrado: {e}')
        return redirect('admin_dashboard:avisos_list')

    if request.method == 'POST':
        try:
            from django.contrib import messages

            # Atualiza dados
            aviso.titulo = request.POST.get('titulo')
            aviso.descricao = request.POST.get('descricao')
            nova_data = request.POST.get('data_evento')
            # Se a data mudou, o lembrete de véspera vale de novo para a data
            # nova (mesmo que o da data antiga já tenha saído).
            if str(aviso.data_evento) != (nova_data or ''):
                aviso.notificacao_vespera_enviada = False
            aviso.data_evento = nova_data
            aviso.horario = request.POST.get('horario', '').strip()
            aviso.tipo = request.POST.get('tipo', 'geral')
            aviso.enviar_whatsapp = request.POST.get('enviar_whatsapp') == 'on'
            aviso.lembrar_vespera = request.POST.get('lembrar_vespera') == 'on'

            aviso.save()

            turmas_ids = request.POST.getlist('turmas')
            alunas_ids = request.POST.getlist('alunas')
            professoras_ids = request.POST.getlist('professoras')
            personagens_ids = request.POST.getlist('personagens')

            aviso.turmas.set(Turma.objects.filter(id__in=turmas_ids)) if turmas_ids else aviso.turmas.clear()
            aviso.alunas.set(Aluna.objects.filter(id__in=alunas_ids)) if alunas_ids else aviso.alunas.clear()

            if professoras_ids:
                aviso.professoras.set(
                    User.objects.filter(id__in=professoras_ids, groups__name='Professores')
                )
            else:
                aviso.professoras.clear()

            if personagens_ids:
                from espetaculo.models import Personagem
                aviso.personagens.set(Personagem.objects.filter(id__in=personagens_ids))
            else:
                aviso.personagens.clear()

            messages.success(request, f'Aviso "{aviso.titulo}" atualizado com sucesso!')
            return redirect('admin_dashboard:avisos_list')

        except Exception as e:
            from django.contrib import messages
            messages.error(request, f'Erro ao atualizar aviso: {e}')
            return redirect('admin_dashboard:aviso_editar', pk=pk)

    # GET - mostra form preenchido
    from espetaculo.models import Personagem

    turmas_selecionadas_ids = list(aviso.turmas.values_list('id', flat=True))
    alunas_selecionadas_ids = list(aviso.alunas.values_list('id', flat=True))
    professoras_selecionadas_ids = list(aviso.professoras.values_list('id', flat=True))
    personagens_selecionados_ids = list(aviso.personagens.values_list('id', flat=True))

    # Alunas das turmas já selecionadas (para popular o segundo select ao carregar a página)
    alunas_das_turmas = Aluna.objects.filter(
        turmas__id__in=turmas_selecionadas_ids,
        ativa=True,
    ).distinct().order_by('nome') if turmas_selecionadas_ids else Aluna.objects.none()

    context = {
        'aviso': aviso,
        'turmas': Turma.objects.filter(ativa=True).order_by('nome'),
        'professoras': User.objects.filter(
            groups__name='Professores'
        ).order_by('first_name', 'last_name', 'username'),
        'personagens': Personagem.objects.filter(ativo=True).select_related('espetaculo').order_by('espetaculo__titulo', 'ordem', 'nome'),
        'alunas_das_turmas': alunas_das_turmas,
        'turmas_selecionadas_ids': turmas_selecionadas_ids,
        'alunas_selecionadas_ids': alunas_selecionadas_ids,
        'professoras_selecionadas_ids': professoras_selecionadas_ids,
        'personagens_selecionados_ids': personagens_selecionados_ids,
    }

    # Bloco "Enviar agora por WhatsApp" (ver aviso_enviar_agora).
    from calendario_avisos.envio_whatsapp import (
        anexar_pin_de_envio,
        historico_completo,
        motivo_bloqueio,
        previsao_envio_automatico,
        situacao_do_envio,
    )
    anexar_pin_de_envio([aviso])
    context['envio_pin'] = aviso.pin
    context['envio_motivo_bloqueio'] = motivo_bloqueio(aviso)
    context['envio_previsao'] = (
        '' if context['envio_motivo_bloqueio']
        else previsao_envio_automatico(aviso)
    )
    context['envio_situacao'] = situacao_do_envio(aviso)
    context['envio_historico'] = historico_completo(aviso)

    return render(request, 'admin_dashboard/avisos/editar.html', context)


@login_required
def aviso_enviar_agora(request, pk):
    """
    "Enviar agora por WhatsApp": dispara na hora o aviso de ensaio para os
    destinatários, para quando o aviso foi criado ou esquecido depois do
    envio de domingo (o cron só olha a semana seguinte aos domingos).

    GET  -> tela de confirmação: mostra o que será enviado e para quem.
    POST -> envia. Marca os mesmos controles do cron, então o cron não manda
            a mesma mensagem de novo.
    """
    if not request.user.is_staff:
        return redirect('home')

    from django.http import HttpResponseNotAllowed

    from calendario_avisos.envio_whatsapp import (
        EnvioNaoPermitido,
        ReenvioPrecisaConfirmacao,
        contatos_sem_whatsapp,
        destinatarios_do_aviso,
        enviar_agora,
        historico_de_envios,
        motivo_bloqueio,
        situacao_do_envio,
    )
    from calendario_avisos.models import Aviso

    if request.method not in ('GET', 'POST'):
        return HttpResponseNotAllowed(['GET', 'POST'])

    aviso = get_object_or_404(Aviso, pk=pk)

    if request.method == 'POST':
        try:
            resultado = enviar_agora(
                aviso,
                request.user,
                confirmou_reenvio=request.POST.get('confirmo_reenvio') == 'on',
            )
        except ReenvioPrecisaConfirmacao as exc:
            messages.error(request, str(exc))
            return redirect('admin_dashboard:aviso_enviar_agora', pk=pk)
        except EnvioNaoPermitido as exc:
            messages.error(request, str(exc))
            return redirect('admin_dashboard:aviso_editar', pk=pk)

        if resultado.erros == 0:
            messages.success(
                request,
                f'Aviso "{aviso.titulo}" enviado para '
                f'{resultado.enviados} pessoa(s).',
            )
        else:
            nomes = '; '.join(
                f'{nome} ({motivo})'
                for nome, motivo in resultado.falhas[:10]
            )
            mais = resultado.erros - 10
            if mais > 0:
                nomes += f'; e mais {mais}'

            # O base.html só estiliza sucesso e erro: falha parcial usa o
            # estilo de erro para a secretaria não deixar passar.
            if resultado.enviados > 0:
                messages.error(
                    request,
                    f'Enviado para {resultado.enviados} de {resultado.total} '
                    f'pessoa(s). Não foi possível enviar para: {nomes}',
                )
            else:
                messages.error(
                    request,
                    f'Nenhuma mensagem foi enviada. Motivo: {nomes}',
                )

        return redirect('admin_dashboard:aviso_editar', pk=pk)

    # GET: tela de confirmação
    context = {
        'aviso': aviso,
        'motivo_bloqueio': motivo_bloqueio(aviso),
    }

    if not context['motivo_bloqueio']:
        destinatarios = destinatarios_do_aviso(aviso)
        context.update({
            'situacao': situacao_do_envio(aviso),
            # Só o final do número: o suficiente para conferir, sem expor
            # telefone inteiro numa tela de conferência.
            'destinatarios': [
                {'contato': contato, 'aluna': aluna, 'final': numero[-4:]}
                for numero, contato, aluna in destinatarios
            ],
            'sem_whatsapp': contatos_sem_whatsapp(aviso),
            'historico': historico_de_envios(aviso),
        })

    return render(
        request, 'admin_dashboard/avisos/enviar_agora.html', context
    )


@login_required
def aviso_excluir(request, pk):
    """Excluir aviso"""

    if not request.user.is_staff:
        return redirect('home')

    if request.method == 'POST':
        try:
            from calendario_avisos.models import Aviso
            from django.contrib import messages

            aviso = Aviso.objects.get(pk=pk)
            titulo = aviso.titulo
            aviso.delete()

            messages.success(request, f'Aviso "{titulo}" excluido com sucesso!')

        except Exception as e:
            messages.error(request, f'Erro ao excluir aviso: {e}')

    return redirect('admin_dashboard:avisos_list')


def alunas_por_turmas_multiplas(request):
    """
    Endpoint AJAX usado no formulário de avisos: recebe uma lista de IDs de
    turma (?turmas=1&turmas=2...) e retorna todas as alunas ativas dessas
    turmas, sem duplicar quem estiver em mais de uma.
    """
    from usuarios.models import Aluna
    from django.http import JsonResponse

    turmas_ids = request.GET.getlist('turmas')

    if not turmas_ids:
        return JsonResponse([], safe=False)

    alunas = Aluna.objects.filter(
        turmas__id__in=turmas_ids,
        ativa=True,
    ).distinct().order_by('nome').values('id', 'nome')

    return JsonResponse(list(alunas), safe=False)

@login_required
def aluna_excluir(request, pk):
    """Excluir aluna"""
    
    if not request.user.is_staff:
        return redirect('home')
    
    if request.method == 'POST':
        try:
            from usuarios.models import Aluna
            from django.contrib import messages
            
            aluna = Aluna.objects.get(pk=pk)
            nome = aluna.nome
            aluna.delete()
            
            messages.success(request, f'Aluna "{nome}" excluida com sucesso!')
            
        except Exception as e:
            from django.contrib import messages
            messages.error(request, f'Erro ao excluir aluna: {e}')
    
    return redirect('admin_dashboard:alunas_list')


@login_required
def mensalidade_editar(request, pk):
    """Editar mensalidade, status e data de pagamento."""

    if not request.user.is_staff:
        return redirect("home")

    mensalidade = get_object_or_404(Mensalidade, pk=pk)

    if request.method == "POST":
        try:
            mes_referencia_str = request.POST.get("mes_referencia", "").strip()
            data_vencimento_str = request.POST.get("data_vencimento", "").strip()
            data_pagamento_str = request.POST.get("data_pagamento", "").strip()
            valor_str = request.POST.get("valor", "").strip()
            status = request.POST.get("status", "").strip()

            status_permitidos = {"pendente", "pago", "vencido"}

            if status not in status_permitidos:
                raise ValueError("Status de pagamento inválido.")

            if not mes_referencia_str:
                raise ValueError("Informe o mês de referência.")

            if not data_vencimento_str:
                raise ValueError("Informe a data de vencimento.")

            if not valor_str:
                raise ValueError("Informe o valor da mensalidade.")

            try:
                mes_referencia = date.fromisoformat(f"{mes_referencia_str}-01")
            except ValueError:
                raise ValueError("O mês de referência é inválido.")

            try:
                data_vencimento = date.fromisoformat(data_vencimento_str)
            except ValueError:
                raise ValueError("A data de vencimento é inválida.")

            try:
                valor = Decimal(valor_str.replace(",", "."))
            except (InvalidOperation, ValueError):
                raise ValueError("O valor informado é inválido.")

            if valor < 0:
                raise ValueError("O valor não pode ser negativo.")

            data_pagamento = None
            valor_pago = None

            if status == "pago":
                if not data_pagamento_str:
                    raise ValueError(
                        "Informe a data em que o pagamento foi recebido."
                    )

                try:
                    data_pagamento = date.fromisoformat(data_pagamento_str)
                except ValueError:
                    raise ValueError("A data de pagamento é inválida.")

                hoje = timezone.localdate()

                if data_pagamento > hoje:
                    raise ValueError(
                        "A data de pagamento não pode ser futura."
                    )

                valor_pago_str = request.POST.get("valor_pago", "").strip()

                if valor_pago_str:
                    try:
                        valor_pago = Decimal(valor_pago_str.replace(",", "."))
                    except (InvalidOperation, ValueError):
                        raise ValueError("O valor pago informado é inválido.")

                    if valor_pago < 0:
                        raise ValueError("O valor pago não pode ser negativo.")

            mensalidade.mes_referencia = mes_referencia
            mensalidade.data_vencimento = data_vencimento
            mensalidade.valor = valor
            mensalidade.status = status
            mensalidade.data_pagamento = data_pagamento

            # Em branco: valor com a multa devida na data do pagamento.
            if data_pagamento and valor_pago is None:
                valor_pago = valor + mensalidade.multa_em(data_pagamento)
            mensalidade.valor_pago = valor_pago

            mensalidade.save()

            messages.success(
                request,
                "Mensalidade atualizada com sucesso!"
            )

            return redirect(
                "admin_dashboard:mensalidades_list"
            )

        except Exception as erro:
            messages.error(
                request,
                f"Erro ao atualizar mensalidade: {erro}"
            )

            return redirect(
                "admin_dashboard:mensalidade_editar",
                pk=pk,
            )

    context = {
        "mensalidade": mensalidade,
    }

    return render(
        request,
        "admin_dashboard/mensalidades/editar.html",
        context,
    )


@login_required
def mensalidade_excluir(request, pk):
    """Excluir mensalidade"""
    
    if not request.user.is_staff:
        return redirect('home')
    
    if request.method == 'POST':
        try:
            from pagamentos.models import Mensalidade
            from django.contrib import messages
            
            mensalidade = Mensalidade.objects.get(pk=pk)
            aluna_nome = mensalidade.aluna.nome
            mensalidade.delete()
            
            messages.success(request, f'Mensalidade de {aluna_nome} excluida com sucesso!')
            
        except Exception as e:
            from django.contrib import messages
            messages.error(request, f'Erro ao excluir mensalidade: {e}')
    
    return redirect('admin_dashboard:mensalidades_list')

@login_required
def espetaculos_list(request):
    """Lista de espetáculos"""

    if not request.user.is_staff:
        return redirect('home')

    try:
        from espetaculo.models import Espetaculo

        from django.db.models import Count

        from espetaculo.models import IngressoEvento, PedidoIngressoEvento

        espetaculos = list(
            Espetaculo.objects.all().order_by('-data_apresentacao')
        )

        ids_espetaculos = [esp.pk for esp in espetaculos]

        # CORREÇÃO (lentidão): antes, o sistema fazia UMA consulta ao banco
        # para cada pedido pago só para contar os ingressos — o que
        # crescia a cada venda e a cada espetáculo, e deixava esta página
        # lenta (centenas de consultas). Agora são só 2 consultas
        # agrupadas, independente de quantos pedidos existam. Os números
        # mostrados são os mesmos de antes.
        compradores_por_espetaculo = dict(
            PedidoIngressoEvento.objects
            .filter(status='pago', evento_id__in=ids_espetaculos)
            .order_by()
            .values_list('evento_id')
            .annotate(total=Count('id'))
        )

        ingressos_por_espetaculo = dict(
            IngressoEvento.objects
            .filter(pedido__status='pago', pedido__evento_id__in=ids_espetaculos)
            .order_by()
            .values_list('pedido__evento_id')
            .annotate(total=Count('id'))
        )

        for esp in espetaculos:
            esp.total_compradores = compradores_por_espetaculo.get(esp.pk, 0)
            esp.total_ingressos_vendidos = ingressos_por_espetaculo.get(esp.pk, 0)

    except Exception as e:
        print(f"Erro ao buscar espetáculos: {e}")
        espetaculos = []

    context = {
        'espetaculos': espetaculos,
        'total_espetaculos': len(espetaculos),
    }

    return render(request, 'admin_dashboard/espetaculos/list.html', context)


@login_required
def espetaculo_criar(request):
    """Criar novo espetáculo/evento"""

    if not request.user.is_staff:
        return redirect('home')

    if request.method == 'POST':
        try:
            from espetaculo.models import Espetaculo
            from django.contrib import messages
            from datetime import datetime

            titulo = request.POST.get('titulo')
            subtitulo = request.POST.get('subtitulo', '')
            descricao = request.POST.get('descricao')
            tipo = request.POST.get('tipo', 'espetaculo')
            publico = request.POST.get('publico') == 'on'

            data_apresentacao = request.POST.get('data_apresentacao')
            local = request.POST.get('local')
            endereco = request.POST.get('endereco')

            audicao_aberta = request.POST.get('audicao_aberta') == 'on'
            audicao_data_inicio = request.POST.get('audicao_data_inicio')
            audicao_data_fim = request.POST.get('audicao_data_fim')
            audicao_instrucoes = request.POST.get('audicao_instrucoes', '')

            venda_aberta = request.POST.get('venda_aberta') == 'on'
            venda_data_inicio = request.POST.get('venda_data_inicio')
            preco_ingresso = request.POST.get('preco_ingresso', '0')

            permite_ingresso_gratuito_aluna = request.POST.get('permite_ingresso_gratuito_aluna') == 'on'

            venda_com_assentos_numerados = request.POST.get('venda_com_assentos_numerados') == 'on'
            exige_login_para_compra = request.POST.get('exige_login_para_compra') == 'on'

            ativo = request.POST.get('ativo') == 'on'

            imagem = request.FILES.get('imagem')
            imagem_ingresso = request.FILES.get('imagem_ingresso')
            arquivo_divulgacao = request.FILES.get('arquivo_divulgacao')
            arquivo_informacoes = request.FILES.get('arquivo_informacoes')
            arquivo_edital = request.FILES.get('arquivo_edital')

            if not all([titulo, descricao, data_apresentacao, local, endereco]):
                messages.error(request, 'Preencha todos os campos obrigatórios!')
                return redirect('admin_dashboard:espetaculo_criar')

            data_apres = datetime.strptime(data_apresentacao, '%Y-%m-%dT%H:%M')

            Espetaculo.objects.create(
                titulo=titulo,
                subtitulo=subtitulo,
                descricao=descricao,
                tipo=tipo,
                publico=publico,
                data_apresentacao=data_apres,
                local=local,
                endereco=endereco,
                imagem=imagem,
                imagem_ingresso=imagem_ingresso,
                arquivo_divulgacao=arquivo_divulgacao,
                arquivo_informacoes=arquivo_informacoes,
                arquivo_edital=arquivo_edital,
                audicao_aberta=audicao_aberta,
                audicao_data_inicio=audicao_data_inicio if audicao_data_inicio else None,
                audicao_data_fim=audicao_data_fim if audicao_data_fim else None,
                audicao_instrucoes=audicao_instrucoes,
                venda_aberta=venda_aberta,
                venda_data_inicio=venda_data_inicio if venda_data_inicio else None,
                preco_ingresso=preco_ingresso,
                permite_ingresso_gratuito_aluna=permite_ingresso_gratuito_aluna,
                venda_com_assentos_numerados=venda_com_assentos_numerados,
                exige_login_para_compra=exige_login_para_compra,
                ativo=ativo
            )

            messages.success(request, f'"{titulo}" criado com sucesso!')
            return redirect('admin_dashboard:espetaculos_list')

        except Exception as e:
            from django.contrib import messages
            messages.error(request, f'Erro ao criar espetáculo/evento: {e}')
            import traceback
            traceback.print_exc()
            return redirect('admin_dashboard:espetaculo_criar')

    return render(request, 'admin_dashboard/espetaculos/criar.html', {})


@login_required
def espetaculo_editar(request, pk):
    """Editar espetáculo/evento existente"""

    if not request.user.is_staff:
        return redirect('home')

    try:
        from espetaculo.models import Espetaculo
        espetaculo = Espetaculo.objects.get(pk=pk)
    except Exception as e:
        from django.contrib import messages
        messages.error(request, f'Cadastro não encontrado: {e}')
        return redirect('admin_dashboard:espetaculos_list')

    if request.method == 'POST':
        from django.contrib import messages
        from datetime import datetime

        data_apresentacao_raw = request.POST.get('data_apresentacao')

        try:
            data_apresentacao_convertida = datetime.strptime(data_apresentacao_raw, '%Y-%m-%dT%H:%M')
        except (TypeError, ValueError) as e:
            messages.error(
                request,
                f'Data e horário de apresentação inválidos ("{data_apresentacao_raw}"). '
                f'Corrija esse campo e salve novamente. Detalhe: {e}'
            )
            return redirect('admin_dashboard:espetaculo_editar', pk=pk)

        try:
            espetaculo.titulo = request.POST.get('titulo')
            espetaculo.subtitulo = request.POST.get('subtitulo', '')
            espetaculo.descricao = request.POST.get('descricao')
            espetaculo.tipo = request.POST.get('tipo', 'espetaculo')
            espetaculo.publico = request.POST.get('publico') == 'on'

            espetaculo.data_apresentacao = data_apresentacao_convertida

            espetaculo.local = request.POST.get('local')
            espetaculo.endereco = request.POST.get('endereco')

            espetaculo.audicao_aberta = request.POST.get('audicao_aberta') == 'on'
            audicao_data_inicio = request.POST.get('audicao_data_inicio')
            espetaculo.audicao_data_inicio = audicao_data_inicio if audicao_data_inicio else None

            audicao_data_fim = request.POST.get('audicao_data_fim')
            espetaculo.audicao_data_fim = audicao_data_fim if audicao_data_fim else None
            espetaculo.audicao_instrucoes = request.POST.get('audicao_instrucoes', '')

            espetaculo.venda_aberta = request.POST.get('venda_aberta') == 'on'
            venda_data_inicio = request.POST.get('venda_data_inicio')
            espetaculo.venda_data_inicio = venda_data_inicio if venda_data_inicio else None
            espetaculo.preco_ingresso = request.POST.get('preco_ingresso', '0')

            espetaculo.permite_ingresso_gratuito_aluna = request.POST.get('permite_ingresso_gratuito_aluna') == 'on'

            espetaculo.venda_com_assentos_numerados = request.POST.get('venda_com_assentos_numerados') == 'on'
            espetaculo.exige_login_para_compra = request.POST.get('exige_login_para_compra') == 'on'

            espetaculo.ativo = request.POST.get('ativo') == 'on'

            imagem = request.FILES.get('imagem')
            if imagem:
                espetaculo.imagem = imagem

            imagem_ingresso = request.FILES.get('imagem_ingresso')
            if imagem_ingresso:
                espetaculo.imagem_ingresso = imagem_ingresso

            arquivo_divulgacao = request.FILES.get('arquivo_divulgacao')
            if arquivo_divulgacao:
                espetaculo.arquivo_divulgacao = arquivo_divulgacao

            arquivo_informacoes = request.FILES.get('arquivo_informacoes')
            if arquivo_informacoes:
                espetaculo.arquivo_informacoes = arquivo_informacoes

            arquivo_edital = request.FILES.get('arquivo_edital')
            if arquivo_edital:
                espetaculo.arquivo_edital = arquivo_edital

            espetaculo.save()

            messages.success(request, f'"{espetaculo.titulo}" atualizado com sucesso!')
            return redirect('admin_dashboard:espetaculos_list')

        except Exception as e:
            import traceback
            traceback.print_exc()
            messages.error(request, f'Erro ao atualizar espetáculo/evento: {e}')
            return redirect('admin_dashboard:espetaculo_editar', pk=pk)

    context = {
        'espetaculo': espetaculo,
    }
    return render(request, 'admin_dashboard/espetaculos/editar.html', context)

@login_required
def responsaveis_list(request):
    """Lista de responsaveis"""
    
    if not request.user.is_staff:
        return redirect('home')
    
    try:
        from django.contrib.auth.models import User
        from usuarios.models import Aluna, Perfil
        from django.db.models import Count
        
        # Pega apenas usuários que são responsáveis (marcados como True)
        responsaveis = User.objects.filter(
            is_staff=False,
            perfil__is_responsavel=True  # SÓ RESPONSÁVEIS DE VERDADE
        ).annotate(
            total_alunas=Count('alunas')
        ).order_by('first_name', 'last_name')
        
        # Busca
        busca = request.GET.get('busca', '')
        if busca:
            from django.db.models import Q
            responsaveis = responsaveis.filter(
                Q(first_name__icontains=busca) |
                Q(last_name__icontains=busca) |
                Q(email__icontains=busca)
            )
        
    except Exception as e:
        print(f"Erro ao buscar responsaveis: {e}")
        responsaveis = []
        busca = ''
    
    context = {
        'responsaveis': responsaveis,
        'busca': busca,
        'total_responsaveis': responsaveis.count() if responsaveis else 0,
    }
    
    return render(request, 'admin_dashboard/responsaveis/list.html', context)

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import redirect, render

User = get_user_model()


@login_required
@transaction.atomic
def responsavel_criar(request):
    """Criar novo responsável no admin_dashboard"""

    if not request.user.is_staff:
        return redirect('home')

    from usuarios.models import Perfil

    if request.method == 'POST':
        nome = request.POST.get('nome', '').strip()
        email = request.POST.get('email', '').strip().lower()
        username = request.POST.get('username', '').strip()
        senha = request.POST.get('senha', '')
        confirmar_senha = request.POST.get('confirmar_senha', '')
        cpf = request.POST.get('cpf', '').strip()
        telefone = request.POST.get('telefone', '').strip()
        data_nascimento = request.POST.get('data_nascimento', '').strip()
        endereco = request.POST.get('endereco', '').strip()
        genero = request.POST.get('genero', '').strip()
        ativo = request.POST.get('ativo') == 'on'

        form_data = request.POST

        if not nome:
            messages.error(request, 'Informe o nome completo do responsável.')
            return render(request, 'admin_dashboard/responsaveis/criar.html', {
                'form_data': form_data
            })

        if not email:
            messages.error(request, 'Informe o e-mail do responsável.')
            return render(request, 'admin_dashboard/responsaveis/criar.html', {
                'form_data': form_data
            })

        if not username:
            messages.error(request, 'Informe o nome de usuário.')
            return render(request, 'admin_dashboard/responsaveis/criar.html', {
                'form_data': form_data
            })

        if not senha:
            messages.error(request, 'Informe a senha.')
            return render(request, 'admin_dashboard/responsaveis/criar.html', {
                'form_data': form_data
            })

        if len(senha) < 6:
            messages.error(request, 'A senha deve ter no mínimo 6 caracteres.')
            return render(request, 'admin_dashboard/responsaveis/criar.html', {
                'form_data': form_data
            })

        if senha != confirmar_senha:
            messages.error(request, 'A confirmação da senha não confere.')
            return render(request, 'admin_dashboard/responsaveis/criar.html', {
                'form_data': form_data
            })

        if User.objects.filter(username__iexact=username).exists():
            messages.error(request, 'Já existe um responsável com esse nome de usuário.')
            return render(request, 'admin_dashboard/responsaveis/criar.html', {
                'form_data': form_data
            })

        if User.objects.filter(email__iexact=email).exists():
            messages.error(request, 'Já existe um usuário com esse e-mail.')
            return render(request, 'admin_dashboard/responsaveis/criar.html', {
                'form_data': form_data
            })

        partes_nome = nome.split()
        first_name = partes_nome[0] if partes_nome else ''
        last_name = ' '.join(partes_nome[1:]) if len(partes_nome) > 1 else ''

        responsavel = User.objects.create_user(
            username=username,
            email=email,
            password=senha,
            first_name=first_name,
            last_name=last_name,
            is_active=ativo,
            is_staff=False,
            is_superuser=False,
        )

        Perfil.objects.create(
            user=responsavel,
            telefone=telefone or None,
            cpf=cpf or None,
            data_nascimento=data_nascimento or None,
            endereco=endereco or None,
            genero=genero or None,
            is_responsavel=True,
            is_tambem_aluno=False,
        )

        messages.success(request, f'Responsável "{responsavel.get_full_name() or responsavel.username}" criado com sucesso!')
        return redirect('admin_dashboard:responsaveis_list')

    return render(request, 'admin_dashboard/responsaveis/criar.html')

@login_required
def responsavel_editar(request, pk):
    """Editar dados do responsavel"""

    if not request.user.is_staff:
        return redirect('home')

    try:
        from django.contrib.auth.models import User
        from usuarios.models import Perfil, Aluna, Turma
        from django.contrib import messages

        responsavel = User.objects.get(pk=pk, is_staff=False)

        # Pega ou cria perfil, garantindo is_responsavel=True
        perfil, created = Perfil.objects.get_or_create(
            user=responsavel,
            defaults={'is_responsavel': True}
        )
        if not perfil.is_responsavel:
            perfil.is_responsavel = True
            perfil.save()

        alunas_vinculadas = Aluna.objects.filter(responsavel=responsavel).order_by('nome')
        alunas_nao_vinculadas = Aluna.objects.filter(responsavel__isnull=True, tipo_aluna='infantil').order_by('nome')
        aluna_associada = Aluna.objects.filter(responsavel=responsavel, tipo_aluna='adulto').first()

        if request.method == 'POST':
            responsavel.first_name = request.POST.get('first_name', '')
            responsavel.last_name = request.POST.get('last_name', '')
            responsavel.email = request.POST.get('email', '')
            responsavel.save()

            perfil.telefone = request.POST.get('telefone', '')
            perfil.cpf = request.POST.get('cpf', '')
            perfil.endereco = request.POST.get('endereco', '')
            perfil.genero = request.POST.get('genero', '') or None

            data_nascimento = request.POST.get('data_nascimento')
            if data_nascimento:
                perfil.data_nascimento = data_nascimento
            else:
                perfil.data_nascimento = None

            is_tambem_aluno = request.POST.get('is_tambem_aluno') == 'on'
            perfil.is_tambem_aluno = is_tambem_aluno
            perfil.save()

            if is_tambem_aluno:
                turmas_ids = request.POST.getlist('turmas_aluno')
                turmas_selecionadas = []
                for turma_id in turmas_ids:
                    try:
                        turma = Turma.objects.get(id=turma_id)
                        turmas_selecionadas.append(turma)
                    except Turma.DoesNotExist:
                        pass

                if aluna_associada:
                    aluna_associada.nome = responsavel.get_full_name() or responsavel.username
                    aluna_associada.data_nascimento = data_nascimento or None
                    aluna_associada.ativa = True
                    aluna_associada.save()
                    aluna_associada.turmas.set(turmas_selecionadas)
                    messages.success(request, f'Aluno {aluna_associada.nome} atualizado!')
                else:
                    aluna_associada = Aluna.objects.create(
                        nome=responsavel.get_full_name() or responsavel.username,
                        responsavel=responsavel,
                        tipo_aluna='adulto',
                        data_nascimento=data_nascimento or None,
                        ativa=True
                    )
                    aluna_associada.turmas.set(turmas_selecionadas)
                    messages.success(request, f'Aluno {aluna_associada.nome} cadastrado como aluno da escola!')
            else:
                if aluna_associada:
                    aluna_associada.responsavel = None
                    aluna_associada.ativa = False
                    aluna_associada.save()
                    messages.info(request, f'Aluno {aluna_associada.nome} foi desvinculado.')

            vincular_aluna_id = request.POST.get('vincular_aluna')
            if vincular_aluna_id:
                try:
                    aluna = Aluna.objects.get(id=vincular_aluna_id)
                    aluna.responsavel = responsavel
                    aluna.save()
                    messages.success(request, f'Aluna {aluna.nome} vinculada com sucesso!')
                except Aluna.DoesNotExist:
                    messages.error(request, 'Aluna não encontrada!')

            remover_aluna_id = request.POST.get('remover_aluna')
            if remover_aluna_id:
                try:
                    aluna = Aluna.objects.get(id=remover_aluna_id, responsavel=responsavel)
                    aluna.responsavel = None
                    aluna.save()
                    messages.success(request, f'Vínculo com {aluna.nome} removido!')
                except Aluna.DoesNotExist:
                    messages.error(request, 'Aluna não encontrada!')

            return redirect('admin_dashboard:responsavel_editar', pk=responsavel.pk)

        context = {
            'responsavel': responsavel,
            'perfil': perfil,
            'alunas_vinculadas': alunas_vinculadas,
            'alunas_nao_vinculadas': alunas_nao_vinculadas,
            'aluna_associada': aluna_associada,
            'turmas': Turma.objects.filter(ativa=True).order_by('nome'),
        }
        return render(request, 'admin_dashboard/responsaveis/editar.html', context)

    except Exception as e:
        from django.contrib import messages
        messages.error(request, f'Responsável não encontrado: {e}')
        return redirect('admin_dashboard:responsaveis_list')


@login_required
def responsavel_redefinir_senha(request, pk):
    """Redefinir senha de um responsavel"""
    
    if not request.user.is_staff:
        return redirect('home')
    
    try:
        from django.contrib.auth.models import User
        from django.contrib import messages
        
        responsavel = User.objects.get(pk=pk, is_staff=False)
        
        if request.method == 'POST':
            nova_senha = request.POST.get('nova_senha')
            confirma_senha = request.POST.get('confirma_senha')
            
            if not nova_senha or not confirma_senha:
                messages.error(request, 'Preencha todos os campos!')
                return redirect('admin_dashboard:responsavel_redefinir_senha', pk=pk)
            
            if nova_senha != confirma_senha:
                messages.error(request, 'As senhas nao coincidem!')
                return redirect('admin_dashboard:responsavel_redefinir_senha', pk=pk)
            
            if len(nova_senha) < 6:
                messages.error(request, 'A senha deve ter no minimo 6 caracteres!')
                return redirect('admin_dashboard:responsavel_redefinir_senha', pk=pk)
            
            # Redefine a senha
            responsavel.set_password(nova_senha)
            responsavel.save()
            
            messages.success(request, f'Senha de {responsavel.get_full_name()} redefinida com sucesso!')
            return redirect('admin_dashboard:responsaveis_list')
        
        # GET - mostra form
        context = {
            'responsavel': responsavel,
        }
        return render(request, 'admin_dashboard/responsaveis/redefinir_senha.html', context)
        
    except Exception as e:
        from django.contrib import messages
        messages.error(request, f'Responsavel nao encontrado: {e}')
        return redirect('admin_dashboard:responsaveis_list')


@login_required
def responsavel_excluir(request, pk):
    """Excluir responsavel"""
    
    if not request.user.is_staff:
        return redirect('home')
    
    if request.method == 'POST':
        try:
            from django.contrib.auth.models import User
            from django.contrib import messages
            from usuarios.models import Aluna
            
            responsavel = User.objects.get(pk=pk, is_staff=False)
            
            # Verifica se o responsável tem alunas vinculadas
            total_alunas = Aluna.objects.filter(responsavel=responsavel).count()
            
            if total_alunas > 0:
                messages.error(
                    request, 
                    f'Não é possível excluir {responsavel.get_full_name()} pois ele(a) tem {total_alunas} aluna(s) vinculada(s).'
                )
                return redirect('admin_dashboard:responsaveis_list')
            
            nome = responsavel.get_full_name() or responsavel.username
            responsavel.delete()
            
            messages.success(request, f'Responsável "{nome}" excluído com sucesso!')
            
        except Exception as e:
            from django.contrib import messages
            messages.error(request, f'Erro ao excluir responsável: {e}')
    
    return redirect('admin_dashboard:responsaveis_list')


@login_required
def turmas_list(request):
    """Lista de turmas"""
    
    if not request.user.is_staff:
        return redirect('home')
    
    try:
        from usuarios.models import Turma
        
        turmas = Turma.objects.all().order_by('nome')
        
        # Busca
        busca = request.GET.get('busca', '')
        if busca:
            turmas = turmas.filter(nome__icontains=busca)
        
        # Filtro por status
        status = request.GET.get('status', '')
        if status == 'ativas':
            turmas = turmas.filter(ativa=True)
        elif status == 'inativas':
            turmas = turmas.filter(ativa=False)
        
    except Exception as e:
        print(f"Erro ao buscar turmas: {e}")
        turmas = []
        busca = ''
        status = ''
    
    context = {
        'turmas': turmas,
        'busca': busca,
        'status_filtro': status,
        'total_turmas': turmas.count() if turmas else 0,
    }
    
    return render(request, 'admin_dashboard/turmas/list.html', context)


@login_required
def turma_criar(request):
    """Criar nova turma"""

    if not request.user.is_staff:
        return redirect('home')

    if request.method == 'POST':
        try:
            from usuarios.models import Turma
            from django.contrib import messages

            nome = request.POST.get('nome')
            descricao = request.POST.get('descricao', '')
            faixa_etaria = request.POST.get('faixa_etaria', '')
            horario = request.POST.get('horario', '')
            professor = request.POST.get('professor', '')
            capacidade_maxima = request.POST.get('capacidade_maxima', 20)
            ativa = request.POST.get('ativa') == 'on'
            disponivel_experimental = request.POST.get('disponivel_experimental') == 'on'
            dia_semana = request.POST.get('dia_semana') or None

            from precos.util import ler_preco_da_turma
            valor_mensalidade, regime_preco, erro_preco = ler_preco_da_turma(request.POST)

            if erro_preco:
                messages.error(request, erro_preco)
                return redirect('admin_dashboard:turma_criar')

            if not nome:
                messages.error(request, 'O nome da turma é obrigatório!')
                return redirect('admin_dashboard:turma_criar')

            turma = Turma.objects.create(
                nome=nome,
                descricao=descricao,
                faixa_etaria=faixa_etaria,
                horario=horario,
                professor=professor,
                capacidade_maxima=int(capacidade_maxima),
                ativa=ativa,
                disponivel_experimental=disponivel_experimental,
                dia_semana=dia_semana,
                valor_mensalidade=valor_mensalidade,
                regime_preco=regime_preco,
            )

            # Horários das aulas (lista de presença)
            from presenca.services import salvar_horarios_turma
            for aviso in salvar_horarios_turma(turma, request.POST):
                messages.warning(request, aviso)

            messages.success(request, f'Turma "{nome}" criada com sucesso!')
            return redirect('admin_dashboard:turmas_list')

        except Exception as e:
            from django.contrib import messages
            messages.error(request, f'Erro ao criar turma: {e}')
            import traceback
            traceback.print_exc()
            return redirect('admin_dashboard:turma_criar')

    return render(request, 'admin_dashboard/turmas/criar.html')


@login_required
def turma_editar(request, pk):
    """Editar turma existente"""

    if not request.user.is_staff:
        return redirect('home')

    try:
        from usuarios.models import Turma
        turma = Turma.objects.get(pk=pk)
    except Exception as e:
        from django.contrib import messages
        messages.error(request, f'Turma não encontrada: {e}')
        return redirect('admin_dashboard:turmas_list')

    if request.method == 'POST':
        try:
            from django.contrib import messages

            turma.nome = request.POST.get('nome')
            turma.descricao = request.POST.get('descricao', '')
            turma.faixa_etaria = request.POST.get('faixa_etaria', '')
            turma.horario = request.POST.get('horario', '')
            turma.professor = request.POST.get('professor', '')
            turma.capacidade_maxima = int(request.POST.get('capacidade_maxima', 20))
            turma.ativa = request.POST.get('ativa') == 'on'
            turma.disponivel_experimental = request.POST.get('disponivel_experimental') == 'on'
            turma.dia_semana = request.POST.get('dia_semana') or None

            from precos.util import ler_preco_da_turma
            valor_mensalidade, regime_preco, erro_preco = ler_preco_da_turma(request.POST)

            if erro_preco:
                messages.error(request, erro_preco)
                return redirect('admin_dashboard:turma_editar', pk=pk)

            turma.valor_mensalidade = valor_mensalidade
            turma.regime_preco = regime_preco

            turma.save()

            # Horários das aulas (lista de presença)
            from presenca.services import salvar_horarios_turma
            for aviso in salvar_horarios_turma(turma, request.POST):
                messages.warning(request, aviso)

            messages.success(request, f'Turma "{turma.nome}" atualizada com sucesso!')
            return redirect('admin_dashboard:turmas_list')

        except Exception as e:
            from django.contrib import messages
            messages.error(request, f'Erro ao atualizar turma: {e}')
            return redirect('admin_dashboard:turma_editar', pk=pk)

    context = {
        'turma': turma,
    }

    return render(request, 'admin_dashboard/turmas/editar.html', context)

@login_required
def turma_toggle_experimental(request, pk):
    """Ativa ou desativa a turma para aula experimental"""
    
    if not request.user.is_staff:
        return redirect('home')
    
    if request.method == 'POST':
        try:
            from usuarios.models import Turma
            from django.contrib import messages
            
            turma = Turma.objects.get(pk=pk)
            turma.disponivel_experimental = not turma.disponivel_experimental
            turma.save()
            
            if turma.disponivel_experimental:
                messages.success(request, f'Turma "{turma.nome}" ativada para aula experimental com sucesso!')
            else:
                messages.success(request, f'Turma "{turma.nome}" desativada da aula experimental com sucesso!')
        
        except Exception as e:
            messages.error(request, f'Erro ao alterar aula experimental: {e}')
    
    return redirect('admin_dashboard:turmas_list')


@login_required
def turma_excluir(request, pk):
    """Excluir turma"""
    
    if not request.user.is_staff:
        return redirect('home')
    
    if request.method == 'POST':
        try:
            from usuarios.models import Turma
            from django.contrib import messages
            
            turma = Turma.objects.get(pk=pk)
            
            # Verifica se tem alunas
            if turma.total_alunas > 0:
                messages.error(request, f'Nao e possivel excluir a turma "{turma.nome}" pois ela possui {turma.total_alunas} alunas!')
                return redirect('admin_dashboard:turmas_list')
            
            nome = turma.nome
            turma.delete()
            
            messages.success(request, f'Turma "{nome}" excluida com sucesso!')
            
        except Exception as e:
            from django.contrib import messages
            messages.error(request, f'Erro ao excluir turma: {e}')
    
    return redirect('admin_dashboard:turmas_list')


@login_required
def turma_detalhes(request, pk):
    """Detalhes da turma com lista de alunas matriculadas"""
    
    if not request.user.is_staff:
        return redirect('home')
    
    try:
        from usuarios.models import Turma, Aluna
        from datetime import date
        
        turma = Turma.objects.get(pk=pk)
        
        # Busca todas as alunas da turma
        alunas = Aluna.objects.filter(
            turmas=turma,  # CORRETO: usa ManyToMany
            ativa=True
        ).order_by('nome')
        
        # Calcula tempo de matrícula para cada aluna
        hoje = date.today()
        for aluna in alunas:
            if aluna.data_matricula:
                # Cálculo manual de anos e meses
                anos = hoje.year - aluna.data_matricula.year
                meses = hoje.month - aluna.data_matricula.month
                
                if meses < 0:
                    anos -= 1
                    meses += 12
                
                # Ajuste de dias
                if hoje.day < aluna.data_matricula.day:
                    meses -= 1
                    if meses < 0:
                        meses += 12
                        anos -= 1
                
                if anos > 0:
                    aluna.tempo_matricula = f"{anos} ano{'s' if anos > 1 else ''}"
                    if meses > 0:
                        aluna.tempo_matricula += f" e {meses} mes{'es' if meses > 1 else ''}"
                elif meses > 0:
                    aluna.tempo_matricula = f"{meses} mes{'es' if meses > 1 else ''}"
                else:
                    aluna.tempo_matricula = "Recém matriculada"
            else:
                aluna.tempo_matricula = "Data não registrada"
        
        total_alunas = alunas.count()
        
        # Estatísticas
        if turma.capacidade_maxima > 0:
            turma.capacidade_percentual = int((total_alunas / turma.capacidade_maxima) * 100)
        else:
            turma.capacidade_percentual = 0
        
    except Exception as e:
        from django.contrib import messages
        messages.error(request, f'Turma não encontrada: {e}')
        return redirect('admin_dashboard:turmas_list')
    
    context = {
        'turma': turma,
        'alunas': alunas,
        'total_alunas': total_alunas,
    }
    
    return render(request, 'admin_dashboard/turmas/detalhes.html', context)

def _url_inscricoes_do_espetaculo(espetaculo_id):
    if not espetaculo_id:
        return reverse('admin_dashboard:espetaculos_list')

    return reverse('admin_dashboard:espetaculo_inscricoes_audicao', args=[espetaculo_id])


def _url_elenco_do_espetaculo(espetaculo_id):
    if not espetaculo_id:
        return reverse('admin_dashboard:espetaculos_list')

    return reverse('admin_dashboard:espetaculo_elenco', args=[espetaculo_id])


@login_required
def inscricoes_audicao_list(request):
    """
    Endereço antigo (menu lateral). As inscrições agora ficam dentro de cada
    espetáculo; quem chegar aqui por um favorito é levado ao espetáculo mais recente.
    """
    if not request.user.is_staff:
        return redirect('home')

    espetaculo = Espetaculo.objects.order_by('-id').first()

    return redirect(_url_inscricoes_do_espetaculo(espetaculo.pk if espetaculo else None))


@login_required
def espetaculo_inscricoes_audicao(request, pk):
    """Inscrições para audição de UM espetáculo, com filtro por personagem."""
    if not request.user.is_staff:
        return redirect('home')

    from espetaculo.models import InscricaoAudicao

    espetaculo = get_object_or_404(Espetaculo, pk=pk)

    inscricoes = InscricaoAudicao.objects.filter(espetaculo=espetaculo)

    # Inscrições antigas, de antes de existir o vínculo com o espetáculo,
    # aparecem no espetáculo mais recente para não se perderem.
    ultimo = Espetaculo.objects.order_by('-id').first()

    if ultimo and ultimo.pk == espetaculo.pk:
        inscricoes = InscricaoAudicao.objects.filter(
            Q(espetaculo=espetaculo) | Q(espetaculo__isnull=True)
        )

    inscricoes = inscricoes.order_by('-data_inscricao')

    personagem_filtro = request.GET.get('personagem', '').strip()
    if personagem_filtro:
        inscricoes = inscricoes.filter(personagens__icontains=personagem_filtro)

    context = {
        'espetaculo': espetaculo,
        'inscricoes': inscricoes,
        'personagem_filtro': personagem_filtro,
        'total_inscricoes': inscricoes.count(),
    }
    return render(request, 'admin_dashboard/espetaculos/inscricoes.html', context)


@login_required
def inscricao_audicao_excluir(request, pk):
    """Excluir inscrição para audição"""
    if not request.user.is_staff:
        return redirect('home')

    espetaculo_id = None

    if request.method == 'POST':
        try:
            from espetaculo.models import InscricaoAudicao
            from django.contrib import messages

            inscricao = InscricaoAudicao.objects.get(pk=pk)
            nome = inscricao.nome_completo
            espetaculo_id = inscricao.espetaculo_id
            inscricao.delete()

            messages.success(request, f'Inscrição de {nome} excluída com sucesso!')

        except Exception as e:
            from django.contrib import messages
            messages.error(request, f'Erro ao excluir inscrição: {e}')

    if espetaculo_id:
        return redirect(_url_inscricoes_do_espetaculo(espetaculo_id))

    return redirect('admin_dashboard:inscricoes_audicao')

from datetime import date
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from agenda.models import Agendamento, ConfiguracaoAgendamento
from agenda.services import liberar_gratuita
from usuarios.models import Turma


@login_required
def agendamentos_list(request):
    if not request.user.is_staff:
        return redirect("home")

    configuracao = ConfiguracaoAgendamento.obter()

    turmas_disponiveis = (
        Turma.objects
        .filter(
            ativa=True,
            disponivel_experimental=True,
        )
        .order_by("nome")
    )

    if request.method == "POST":
        acao = request.POST.get("acao")

        if acao == "toggle_campanha_gratuita":
            campanha_ativa = (
                request.POST.get(
                    "campanha_gratuita_ativa"
                )
                == "on"
            )

            configuracao.campanha_gratuita_ativa = (
                campanha_ativa
            )

            configuracao.save(
                update_fields=[
                    "campanha_gratuita_ativa",
                    "atualizado_em",
                ]
            )

            messages.success(
                request,
                "Campanha gratuita atualizada com sucesso.",
            )

        elif acao == "atualizar_valor":
            valor_str = (
                request.POST.get(
                    "valor_aula_experimental",
                    "",
                )
                .replace(",", ".")
                .strip()
            )

            try:
                novo_valor = Decimal(valor_str)

                if novo_valor < 0:
                    raise InvalidOperation

                configuracao.valor_aula_experimental = (
                    novo_valor
                )

                configuracao.save(
                    update_fields=[
                        "valor_aula_experimental",
                        "atualizado_em",
                    ]
                )

                messages.success(
                    request,
                    "Valor atualizado com sucesso.",
                )

            except (
                InvalidOperation,
                TypeError,
                ValueError,
            ):
                messages.error(
                    request,
                    "Informe um valor válido.",
                )

        elif acao == "atualizar_turmas_gratuitas":
            ids_turmas = request.POST.getlist(
                "turmas_gratuitas"
            )

            turmas_selecionadas = turmas_disponiveis.filter(
                id__in=ids_turmas
            )

            configuracao.turmas_gratuitas.set(
                turmas_selecionadas
            )

            messages.success(
                request,
                "Turmas gratuitas atualizadas com sucesso.",
            )

        query_params = {}

        if request.POST.get("tipo"):
            query_params["tipo"] = request.POST.get(
                "tipo"
            )

        if request.POST.get("mes"):
            query_params["mes"] = request.POST.get(
                "mes"
            )

        if request.POST.get("semana"):
            query_params["semana"] = request.POST.get(
                "semana"
            )

        url = reverse(
            "admin_dashboard:agendamentos_list"
        )

        if query_params:
            url += "?" + urlencode(query_params)

        return redirect(url)

    hoje = date.today()

    tipo = request.GET.get(
        "tipo",
        "proximos",
    )

    mes = request.GET.get(
        "mes",
        "",
    )

    semana = request.GET.get(
        "semana",
        "",
    )

    agendamentos = Agendamento.objects.all()

    if tipo == "antigos":
        agendamentos = agendamentos.filter(
            data__lt=hoje,
        )
    else:
        tipo = "proximos"

        agendamentos = agendamentos.filter(
            data__gte=hoje,
        )

    if mes:
        try:
            ano, mes_num = mes.split("-")

            agendamentos = agendamentos.filter(
                data__year=int(ano),
                data__month=int(mes_num),
            )

        except ValueError:
            pass

    if semana:
        try:
            ano_str, semana_str = semana.split("-W")

            ano = int(ano_str)
            num_semana = int(semana_str)

            inicio_semana = date.fromisocalendar(
                ano,
                num_semana,
                1,
            )

            fim_semana = date.fromisocalendar(
                ano,
                num_semana,
                7,
            )

            agendamentos = agendamentos.filter(
                data__gte=inicio_semana,
                data__lte=fim_semana,
            )

        except (
            ValueError,
            TypeError,
        ):
            pass

    agendamentos = agendamentos.order_by(
        "data",
        "horario",
    )

    meses_disponiveis = Agendamento.objects.dates(
        "data",
        "month",
        order="DESC",
    )

    total_geral = Agendamento.objects.count()

    total_proximos = Agendamento.objects.filter(
        data__gte=hoje,
    ).count()

    total_antigos = Agendamento.objects.filter(
        data__lt=hoje,
    ).count()

    turmas_gratuitas_ids = set(
        configuracao.turmas_gratuitas.values_list(
            "id",
            flat=True,
        )
    )

    context = {
        "agendamentos": agendamentos,
        "tipo": tipo,
        "mes": mes,
        "semana": semana,
        "hoje": hoje,
        "meses_disponiveis": meses_disponiveis,
        "total_geral": total_geral,
        "total_proximos": total_proximos,
        "total_antigos": total_antigos,
        "configuracao": configuracao,
        "turmas_disponiveis": turmas_disponiveis,
        "turmas_gratuitas_ids": turmas_gratuitas_ids,
    }

    return render(
        request,
        "admin_dashboard/agendamentos/list.html",
        context,
    )


@login_required
def agendamento_detalhes(request, pk):
    """Exibe os detalhes de um agendamento."""

    if not request.user.is_staff:
        return redirect("home")

    agendamento = get_object_or_404(
        Agendamento,
        pk=pk,
    )

    if (
        request.method == "POST"
        and request.POST.get("acao")
        == "liberar_gratuita"
    ):
        liberar_gratuita(agendamento)

        messages.success(
            request,
            (
                "Aula liberada como gratuita e evento "
                "criado na agenda."
            ),
        )

        return redirect(
            "admin_dashboard:agendamento_detalhes",
            pk=agendamento.pk,
        )

    return render(
        request,
        "admin_dashboard/agendamentos/detalhes.html",
        {
            "agendamento": agendamento,
        },
    )

@login_required
def agendamento_detalhes(request, pk):
    """Detalhes do agendamento"""
    if not request.user.is_staff:
        return redirect('home')

    from django.contrib import messages
    from agenda.models import Agendamento
    from agenda.services import liberar_gratuita

    agendamento = get_object_or_404(Agendamento, pk=pk)

    if request.method == 'POST' and request.POST.get('acao') == 'liberar_gratuita':
        liberar_gratuita(agendamento)
        messages.success(request, 'Aula liberada como gratuita e evento criado na agenda.')
        return redirect('admin_dashboard:agendamento_detalhes', pk=agendamento.pk)

    return render(request, 'admin_dashboard/agendamentos/detalhes.html', {'agendamento': agendamento})

@login_required
def agendamento_excluir(request, pk):
    """Excluir agendamento de aula experimental"""
    if not request.user.is_staff:
        return redirect('home')
    
    if request.method == 'POST':
        try:
            from agenda.models import Agendamento
            agendamento = Agendamento.objects.get(pk=pk)
            nome = agendamento.nome_aluna
            agendamento.delete()
            
            messages.success(request, f'Agendamento de {nome} excluído com sucesso!')
            
        except Exception as e:
            messages.error(request, f'Erro ao excluir agendamento: {e}')
    
    return redirect('admin_dashboard:agendamentos_list')

# ==================== VIEWS PARA PROFESSORES ====================

@login_required
def professor_dashboard(request):
    """Dashboard do professor - mostra apenas suas turmas"""

    from usuarios.models import Turma, Aluna
    from django.db.models import Case, When, Value, IntegerField, Q

    nomes_possiveis = []

    if request.user.first_name:
        nomes_possiveis.append(request.user.first_name.strip())

    nome_completo = request.user.get_full_name().strip()
    if nome_completo:
        nomes_possiveis.append(nome_completo)

    if request.user.username:
        nomes_possiveis.append(request.user.username.strip())

    nomes_possiveis = [nome for nome in nomes_possiveis if nome]
    nomes_possiveis = list(dict.fromkeys(nomes_possiveis))

    filtro_professor = Q()
    for nome in nomes_possiveis:
        filtro_professor |= Q(professor__iexact=nome)

    turmas = (
        Turma.objects
        .filter(ativa=True)
        .filter(filtro_professor)
        .annotate(
            ordem_dia=Case(
                When(dia_semana='Segunda', then=Value(1)),
                When(dia_semana='Terça', then=Value(2)),
                When(dia_semana='Quarta', then=Value(3)),
                When(dia_semana='Quinta', then=Value(4)),
                When(dia_semana='Sexta', then=Value(5)),
                When(dia_semana='Sábado', then=Value(6)),
                default=Value(99),
                output_field=IntegerField(),
            )
        )
        .order_by('ordem_dia', 'horario', 'nome')
    )

    total_turmas = turmas.count()
    total_alunas = Aluna.objects.filter(turmas__in=turmas, ativa=True).distinct().count()

    context = {
        'turmas': turmas,
        'total_turmas': total_turmas,
        'total_alunas': total_alunas,
        'nomes_possiveis': nomes_possiveis,
    }
    return render(request, 'admin_dashboard/professor/dashboard.html', context)

@login_required
def professor_turma_detalhes(request, pk):
    """Detalhes da turma para professor"""
    
    if not request.user.groups.filter(name='Professores').exists():
        return redirect('home')
    
    from usuarios.models import Turma, Aluna
    from django.shortcuts import get_object_or_404
    
    turma = get_object_or_404(Turma, pk=pk, professor_responsavel=request.user)
    alunas = Aluna.objects.filter(turmas=turma, ativa=True).order_by('nome')
    
    context = {
        'turma': turma,
        'alunas': alunas,
    }
    return render(request, 'admin_dashboard/professor/turma_detalhes.html', context)

@login_required
def professor_avisos(request):
    """Lista de avisos para professor"""

    if not request.user.groups.filter(name='Professores').exists():
        return redirect('home')

    from calendario_avisos.models import Aviso

    hoje = timezone.localdate()
    busca = request.GET.get('busca', '').strip()
    tipo_data = request.GET.get('tipo_data', 'proximos')

    avisos = Aviso.objects.filter(ativo=True)

    if busca:
        avisos = avisos.filter(
            Q(titulo__icontains=busca) |
            Q(descricao__icontains=busca)
        )

    if tipo_data == 'passados':
        avisos = avisos.filter(
            data_evento__lt=hoje
        ).order_by('-data_evento', '-data_publicacao')
    else:
        avisos = avisos.filter(
            data_evento__gte=hoje
        ).order_by('data_evento', '-data_publicacao')

    return render(
        request,
        'admin_dashboard/professor/avisos.html',
        {
            'avisos': avisos,
            'busca': busca,
            'tipo_data': tipo_data,
        }
    )

def _guardar_telefone_da_professora(user, telefone):
    """
    Telefone da professora (é por ele que os avisos por WhatsApp chegam até ela).
    Quem ainda não tem perfil ganha um, sem virar "responsável" nas listas de famílias.
    """
    from usuarios.models import Perfil

    perfil, criado = Perfil.objects.get_or_create(
        user=user, defaults={'telefone': telefone, 'is_responsavel': False},
    )

    if not criado and (perfil.telefone or '') != telefone:
        perfil.telefone = telefone
        perfil.save(update_fields=['telefone'])


@login_required
def professor_criar(request):
    """Criar novo professor (apenas para admin)"""
    
    if not request.user.is_staff:
        return redirect('home')
    
    from django.contrib.auth.models import User, Group
    from usuarios.models import Turma
    from django.contrib import messages
    
    if request.method == 'POST':
        nome = request.POST.get('nome')
        email = request.POST.get('email')
        senha = request.POST.get('senha')
        turmas_ids = request.POST.getlist('turmas')

        from usuarios.telefone import formatar_telefone

        try:
            telefone = formatar_telefone(request.POST.get('telefone'))
        except ValueError:
            messages.error(request, 'Telefone inválido. Use o DDD e o número, por exemplo (11) 99999-0000.')
            return redirect('admin_dashboard:professor_criar')
        
        # Validações
        if not nome or not email or not senha:
            messages.error(request, 'Preencha todos os campos obrigatórios!')
            return redirect('admin_dashboard:professor_criar')
        
        if User.objects.filter(email=email).exists():
            messages.error(request, f'Email {email} já cadastrado!')
            return redirect('admin_dashboard:professor_criar')
        
        if len(senha) < 6:
            messages.error(request, 'A senha deve ter no mínimo 6 caracteres!')
            return redirect('admin_dashboard:professor_criar')
        
        # Cria o usuário
        username = email.split('@')[0]
        base_username = username
        counter = 1
        while User.objects.filter(username=username).exists():
            username = f"{base_username}{counter}"
            counter += 1
        
        user = User.objects.create_user(
            username=username,
            email=email,
            password=senha,
            first_name=nome
        )
        
        # Adiciona ao grupo Professores
        grupo, _ = Group.objects.get_or_create(name='Professores')
        user.groups.add(grupo)

        _guardar_telefone_da_professora(user, telefone)
        
        # Vincula as turmas selecionadas
        for turma_id in turmas_ids:
            try:
                turma = Turma.objects.get(id=turma_id)
                turma.professor_responsavel = user
                turma.save()
            except Turma.DoesNotExist:
                pass
        
        messages.success(request, f'Professor {nome} criado com sucesso!')
        return redirect('admin_dashboard:professores_list')
    
    # GET - mostra formulário
    turmas = Turma.objects.filter(ativa=True).order_by('nome')
    
    context = {
        'turmas': turmas,
    }
    return render(request, 'admin_dashboard/professores/criar.html', context)

@login_required
def professores_list(request):
    """Lista de professores"""

    if not request.user.is_staff:
        return redirect('home')

    from django.contrib.auth.models import User
    from django.db.models import Count

    professores = (
        User.objects
        .filter(groups__name='Professores')
        .select_related('aluna_vinculada', 'perfil')
        .annotate(total_turmas=Count('turmas_ministradas'))
        .order_by('first_name')
    )

    return render(request, 'admin_dashboard/professores/list.html', {'professores': professores})

@login_required
def professor_editar(request, pk):
    """Editar professor"""
    
    if not request.user.is_staff:
        return redirect('home')
    
    from django.contrib.auth.models import User
    from usuarios.models import Turma
    from django.contrib import messages
    from django.shortcuts import get_object_or_404
    
    professor = get_object_or_404(User, pk=pk, groups__name='Professores')
    
    if request.method == 'POST':
        # Atualiza dados básicos
        from usuarios.telefone import formatar_telefone

        try:
            telefone = formatar_telefone(request.POST.get('telefone'))
        except ValueError:
            messages.error(request, 'Telefone inválido. Use o DDD e o número, por exemplo (11) 99999-0000.')
            return redirect('admin_dashboard:professor_editar', pk=professor.pk)

        professor.first_name = request.POST.get('nome')
        professor.email = request.POST.get('email')
        
        # Atualiza senha se fornecida
        nova_senha = request.POST.get('senha')
        if nova_senha:
            if len(nova_senha) >= 6:
                professor.set_password(nova_senha)
                messages.info(request, 'Senha alterada com sucesso!')
            else:
                messages.error(request, 'A senha deve ter no mínimo 6 caracteres!')
        
        professor.save()
        _guardar_telefone_da_professora(professor, telefone)
        
        # Atualiza turmas vinculadas
        turmas_ids = request.POST.getlist('turmas')
        # Remove vínculos antigos
        Turma.objects.filter(professor_responsavel=professor).update(professor_responsavel=None)
        # Adiciona novos vínculos
        for turma_id in turmas_ids:
            Turma.objects.filter(id=turma_id).update(professor_responsavel=professor)
        
        messages.success(request, f'Professor {professor.first_name} atualizado com sucesso!')
        return redirect('admin_dashboard:professores_list')
    
    # GET - mostra formulário
    turmas_disponiveis = Turma.objects.filter(ativa=True).order_by('nome')
    turmas_vinculadas = professor.turmas_ministradas.all()
    
    perfil = getattr(professor, 'perfil', None)

    context = {
        'professor': professor,
        'telefone': (perfil.telefone if perfil else '') or '',
        'turmas_disponiveis': turmas_disponiveis,
        'turmas_vinculadas': turmas_vinculadas,
    }
    return render(request, 'admin_dashboard/professores/editar.html', context)

@login_required
def professor_excluir(request, pk):
    """Excluir professor"""
    
    if not request.user.is_staff:
        return redirect('home')
    
    if request.method == 'POST':
        from django.contrib.auth.models import User
        from usuarios.models import Turma
        
        professor = get_object_or_404(User, pk=pk, groups__name='Professores')
        nome = professor.first_name
        
        # Remove vínculo com turmas
        Turma.objects.filter(professor_responsavel=professor).update(professor_responsavel=None)
        
        professor.delete()
        messages.success(request, f'Professor {nome} excluído com sucesso!')
    
    return redirect('admin_dashboard:professores_list')

# ==================== VIEWS PARA PROFESSORES ====================

@login_required
def professor_transformar_em_aluna(request, pk):
    """Cadastra um professor também como aluna, usando o mesmo login."""

    if not request.user.is_staff:
        return redirect('home')

    if request.method != 'POST':
        return redirect('admin_dashboard:professores_list')

    from django.contrib.auth.models import User
    from django.contrib import messages
    from django.shortcuts import get_object_or_404
    from usuarios.models import Aluna, Perfil

    professor = get_object_or_404(User, pk=pk, groups__name='Professores')

    if hasattr(professor, 'aluna_vinculada') and professor.aluna_vinculada:
        messages.warning(
            request,
            f'{professor.get_full_name() or professor.username} já está cadastrada como aluna.'
        )
        return redirect('admin_dashboard:professores_list')

    nome_aluna = (
        professor.get_full_name().strip()
        or professor.first_name.strip()
        or professor.username
    )

    genero = None
    data_nascimento = None

    if hasattr(professor, 'perfil'):
        genero = professor.perfil.genero
        data_nascimento = professor.perfil.data_nascimento

    Aluna.objects.create(
        responsavel=None,
        usuario=professor,
        tipo_aluna='adulto',
        nome=nome_aluna,
        genero=genero,
        data_nascimento=data_nascimento,
        ativa=True,
        observacoes='Cadastro criado automaticamente a partir do perfil de professora.'
    )

    if hasattr(professor, 'perfil'):
        professor.perfil.is_tambem_aluno = True
        professor.perfil.save(update_fields=['is_tambem_aluno'])

    messages.success(
        request,
        f'{nome_aluna} foi cadastrada como aluna com sucesso, usando o mesmo login.'
    )
    return redirect('admin_dashboard:professores_list')

@login_required
def professor_dashboard(request):
    """Dashboard do professor - mostra apenas suas turmas"""
    
    if not request.user.groups.filter(name='Professores').exists():
        return redirect('home')
    
    from usuarios.models import Turma, Aluna
    
    # Turmas do professor
    turmas = Turma.objects.filter(professor_responsavel=request.user, ativa=True)
    
    # Totais
    total_turmas = turmas.count()
    total_alunas = Aluna.objects.filter(turmas__in=turmas, ativa=True).distinct().count()
    
    context = {
        'turmas': turmas,
        'total_turmas': total_turmas,
        'total_alunas': total_alunas,
    }
    return render(request, 'admin_dashboard/professor/dashboard.html', context)

@login_required
def professor_turma_detalhes(request, pk):
    """Detalhes da turma para professor"""
    
    if not request.user.groups.filter(name='Professores').exists():
        return redirect('home')
    
    from usuarios.models import Turma, Aluna
    from django.shortcuts import get_object_or_404
    
    turma = get_object_or_404(Turma, pk=pk, professor_responsavel=request.user)
    alunas = Aluna.objects.filter(turmas=turma, ativa=True).order_by('nome')
    
    # Calcula idade de cada aluna
    for aluna in alunas:
        aluna.idade_calculada = aluna.idade if aluna.idade else '--'
    
    context = {
        'turma': turma,
        'alunas': alunas,
        'total_alunas': alunas.count(),
    }
    return render(request, 'admin_dashboard/professor/turma_detalhes.html', context)

@login_required
def professor_agendamentos(request):
    """Lista os agendamentos das turmas do professor logado, com os mesmos filtros do admin"""

    if not request.user.groups.filter(name='Professores').exists():
        return redirect('home')

    from usuarios.models import Turma
    from agenda.models import Agendamento
    from django.utils import timezone
    import datetime

    turmas_professor = Turma.objects.filter(professor_responsavel=request.user, ativa=True)

    agendamentos = (
        Agendamento.objects
        .filter(aula__in=turmas_professor)
        .select_related('aula')
        .order_by('data', 'horario')
    )

    hoje = timezone.localdate()

    tipo = request.GET.get('tipo', 'proximos')
    mes = request.GET.get('mes', '')
    semana = request.GET.get('semana', '')

    if tipo == 'antigos':
        agendamentos = agendamentos.filter(data__lt=hoje).order_by('-data', '-horario')
    else:
        tipo = 'proximos'
        agendamentos = agendamentos.filter(data__gte=hoje)

    if mes:
        try:
            ano_str, mes_str = mes.split('-')
            agendamentos = agendamentos.filter(data__year=int(ano_str), data__month=int(mes_str))
        except (ValueError, AttributeError):
            pass

    if semana:
        try:
            ano_str, semana_str = semana.split('-W')
            ano_semana = int(ano_str)
            num_semana = int(semana_str)
            inicio_semana = datetime.date.fromisocalendar(ano_semana, num_semana, 1)
            fim_semana = datetime.date.fromisocalendar(ano_semana, num_semana, 7)
            agendamentos = agendamentos.filter(data__gte=inicio_semana, data__lte=fim_semana)
        except (ValueError, AttributeError):
            pass

    total_geral = Agendamento.objects.filter(aula__in=turmas_professor).count()
    total_proximos = Agendamento.objects.filter(aula__in=turmas_professor, data__gte=hoje).count()
    total_antigos = Agendamento.objects.filter(aula__in=turmas_professor, data__lt=hoje).count()

    meses_disponiveis = (
        Agendamento.objects
        .filter(aula__in=turmas_professor)
        .dates('data', 'month', order='DESC')
    )

    context = {
        'agendamentos': agendamentos,
        'total_geral': total_geral,
        'total_proximos': total_proximos,
        'total_antigos': total_antigos,
        'meses_disponiveis': meses_disponiveis,
        'tipo': tipo,
        'mes': mes,
        'semana': semana,
        'hoje': hoje,
    }
    return render(request, 'admin_dashboard/professor/agendamentos.html', context)

@login_required
def ficha_audicao(request, pk):
    """Página de ficha de avaliação para audição"""
    if not request.user.is_staff:
        return redirect('home')
    
    from espetaculo.models import InscricaoAudicao, AvaliacaoAudicao
    import ast
    
    inscricao = get_object_or_404(InscricaoAudicao, pk=pk)
    voltar_url = (
        _url_inscricoes_do_espetaculo(inscricao.espetaculo_id)
        if inscricao.espetaculo_id
        else reverse('admin_dashboard:inscricoes_audicao')
    )

    # Converte a lista de personagens corretamente
    try:
        personagens_lista = ast.literal_eval(inscricao.personagens)
        if not isinstance(personagens_lista, list):
            personagens_lista = [inscricao.personagens]
    except:
        # Fallback: tenta com split
        valor_limpo = inscricao.personagens.replace('[', '').replace(']', '').replace("'", "").strip()
        personagens_lista = [p.strip() for p in valor_limpo.split(',')] if valor_limpo else []
    
    # Dicionário para converter nomes dos personagens
    personagens_dict = {
        'thessalia': 'Thessália',
        'zyara': 'Zyara',
        'zyar': 'Zyar',  # mantido só para exibir inscrições antigas corretamente
        'astela_nur': 'Astela Nur',
        'kai_ignus': 'Kai Ignus',
        'eldrick_felicius': 'Eldrick Felicius',
        'florine': 'Florine',
        'odessa': 'Odessa',
        'aurelia': 'Aurélia',
        'cora_del_amour': 'Cora del Amour',
        'dora_del_amour': 'Dora del Amour',
        '3_marias': '3 Marias',
        'rosa_branca': 'Rosa Branca',  # mantido só para exibir inscrições antigas corretamente
        'quarteto_das_rosas': 'Quarteto das Rosas',
    }
    
    # Converte os nomes dos personagens para exibição legível
    personagens_legiveis = [personagens_dict.get(p, p) for p in personagens_lista]
    
    # Busca ou cria avaliações para cada personagem
    avaliacoes = {}
    for personagem, personagem_legivel in zip(personagens_lista, personagens_legiveis):
        aval, created = AvaliacaoAudicao.objects.get_or_create(
            inscricao=inscricao,
            personagem=personagem_legivel,
            defaults={
                'nome_participante': inscricao.nome_completo,
                'nivel': 'regular'
            }
        )
        avaliacoes[personagem_legivel] = aval
    
    if request.method == 'POST':
        # Salvar avaliações
        for personagem_legivel in personagens_legiveis:
            aval, created = AvaliacaoAudicao.objects.get_or_create(
                inscricao=inscricao,
                personagem=personagem_legivel
            )
            aval.nome_participante = request.POST.get(f'nome_{personagem_legivel}', inscricao.nome_completo)
            aval.nivel = request.POST.get(f'nivel_{personagem_legivel}', 'regular')
            aval.observacoes = request.POST.get(f'obs_{personagem_legivel}', '')
            aval.save()
        
        messages.success(request, 'Avaliação salva com sucesso!')
        return redirect(voltar_url)
    
    context = {
        'inscricao': inscricao,
        'avaliacoes': avaliacoes,
        'personagens_lista': personagens_legiveis,
        'nivel_opcoes': AvaliacaoAudicao.NIVEL_OPCOES,
        'voltar_url': voltar_url,
    }
    return render(request, 'admin_dashboard/espetaculos/ficha.html', context)

#from weasyprint import HTML
from django.template.loader import render_to_string
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from datetime import datetime

@login_required
def ficha_pdf(request, pk):
    """Gera PDF da ficha de avaliação"""
    messages.warning(request, 'Função de PDF temporariamente indisponível. Use Ctrl+P para imprimir.')
    return redirect('admin_dashboard:inscricoes_audicao')


@login_required
def espetaculo_participacoes(request, pk):
    if not request.user.is_staff:
        return redirect('home')

    try:
        from decimal import Decimal
        from django.contrib import messages
        from django.db.models import Prefetch
        from django.shortcuts import get_object_or_404, redirect, render

        from usuarios.models import Aluna, Turma
        from espetaculo.models import (
            Espetaculo,
            IngressoGratuitoAluna,
            ParticipacaoEspetaculo,
            CobrancaEspetaculo,
            ParcelaCobrancaEspetaculo,
        )

        espetaculo = get_object_or_404(Espetaculo, pk=pk)

        if request.method == 'POST':
            aluna_id = request.POST.get('aluna_id')

            if not aluna_id:
                messages.error(request, 'Selecione uma aluna.')
                return redirect('admin_dashboard:espetaculo_participacoes', pk=pk)

            participacao_existente = ParticipacaoEspetaculo.objects.filter(
                espetaculo=espetaculo,
                aluna_id=aluna_id
            ).first()

            if participacao_existente:
                messages.warning(request, 'Essa aluna já está vinculada a este espetáculo.')
                return redirect('admin_dashboard:espetaculo_participacoes', pk=pk)

            ParticipacaoEspetaculo.objects.create(
                espetaculo=espetaculo,
                aluna_id=aluna_id,
                vai_dancar=True
            )

            messages.success(request, 'Participação adicionada com sucesso.')
            return redirect('admin_dashboard:espetaculo_participacoes', pk=pk)

        turma_id = request.GET.get('turma')

        parcelas_qs = ParcelaCobrancaEspetaculo.objects.order_by('numero_parcela', 'id')

        cobrancas_qs = (
            CobrancaEspetaculo.objects
            .prefetch_related(
                Prefetch('parcelas', queryset=parcelas_qs)
            )
            .order_by('-criado_em', '-id')
        )

        participacoes = (
            ParticipacaoEspetaculo.objects
            .filter(espetaculo=espetaculo)
            .select_related('aluna', 'aluna__responsavel', 'espetaculo')
            .prefetch_related(
                'aluna__turmas',
                Prefetch('cobrancas', queryset=cobrancas_qs)
            )
            .order_by('aluna__nome')
        )

        if turma_id:
            participacoes = participacoes.filter(aluna__turmas__id=turma_id).distinct()

        alunas_disponiveis = (
            Aluna.objects
            .exclude(participacoes_espetaculo__espetaculo=espetaculo)
            .order_by('nome')
        )

        turmas = Turma.objects.order_by('nome')

        status_por_participacao = {}
        quantidade_cobrancas_por_participacao = {}

        total_recebido_taxa_palco = Decimal('0.00')
        total_recebido_figurino = Decimal('0.00')
        total_a_receber_taxa_palco = Decimal('0.00')
        total_a_receber_figurino = Decimal('0.00')

        def resumir_status(lista_cobrancas):
            if not lista_cobrancas:
                return None

            total_pago = sum(
                (c.total_pago() or Decimal('0.00') for c in lista_cobrancas),
                Decimal('0.00')
            )

            total_cobrado = sum(
                (c.valor_total_efetivo() or Decimal('0.00') for c in lista_cobrancas),
                Decimal('0.00')
            )

            if total_pago <= Decimal('0.00'):
                return 'pendente'

            if total_pago < total_cobrado:
                return 'parcial'

            return 'pago'

        for participacao in participacoes:
            cobrancas = list(participacao.cobrancas.all())

            cobrancas_taxa_palco = [c for c in cobrancas if c.tipo == 'taxa_palco']
            cobrancas_figurino = [c for c in cobrancas if c.tipo == 'figurino']

            pago_taxa_palco = sum(
                (c.total_pago() or Decimal('0.00') for c in cobrancas_taxa_palco),
                Decimal('0.00')
            )

            pago_figurino = sum(
                (c.total_pago() or Decimal('0.00') for c in cobrancas_figurino),
                Decimal('0.00')
            )

            pendente_taxa_palco = sum(
                (c.total_pendente() or Decimal('0.00') for c in cobrancas_taxa_palco),
                Decimal('0.00')
            )

            pendente_figurino = sum(
                (c.total_pendente() or Decimal('0.00') for c in cobrancas_figurino),
                Decimal('0.00')
            )

            total_recebido_taxa_palco += pago_taxa_palco
            total_recebido_figurino += pago_figurino
            total_a_receber_taxa_palco += pendente_taxa_palco
            total_a_receber_figurino += pendente_figurino

            status_por_participacao[participacao.pk] = {
                'taxa_palco_status': resumir_status(cobrancas_taxa_palco),
                'figurino_status': resumir_status(cobrancas_figurino),
                'taxa_palco_pago': pago_taxa_palco,
                'figurino_pago': pago_figurino,
                'total_pago': pago_taxa_palco + pago_figurino,
            }

            quantidade_cobrancas_por_participacao[participacao.pk] = len(cobrancas)

        total_recebido_geral = total_recebido_taxa_palco + total_recebido_figurino
        total_a_receber_geral = total_a_receber_taxa_palco + total_a_receber_figurino

        # CORREÇÃO: o checkbox exibido precisa refletir a situação REAL da
        # gratuidade, não só o campo manual (ainda_tem_gratuidade, que por
        # padrão é sempre True até alguém mexer nele). Uma aluna que já
        # usou a gratuidade de verdade (existe um IngressoGratuitoAluna
        # para ela neste evento) deve aparecer com o checkbox já
        # DESMARCADO, mesmo que ninguém tenha tocado no campo manual
        # ainda. Isso combina as duas informações só para a EXIBIÇÃO —
        # o campo manual em si continua existindo separado, e é ele que
        # a ação de marcar/desmarcar grava.
        alunas_ids_desta_pagina = [p.aluna_id for p in participacoes]

        alunas_com_gratuidade_ja_usada = set(
            IngressoGratuitoAluna.objects
            .filter(evento=espetaculo, aluna_id__in=alunas_ids_desta_pagina)
            .values_list('aluna_id', flat=True)
        )

        gratuidade_disponivel_por_participacao = {}
        for participacao in participacoes:
            gratuidade_disponivel_por_participacao[participacao.pk] = (
                participacao.ainda_tem_gratuidade
                and participacao.aluna_id not in alunas_com_gratuidade_ja_usada
            )

        context = {
            'espetaculo': espetaculo,
            'participacoes': participacoes,
            'alunas_disponiveis': alunas_disponiveis,
            'turmas': turmas,
            'turma_selecionada': turma_id,
            'total_participacoes': participacoes.count(),
            'status_por_participacao': status_por_participacao,
            'quantidade_cobrancas_por_participacao': quantidade_cobrancas_por_participacao,
            'gratuidade_disponivel_por_participacao': gratuidade_disponivel_por_participacao,
            'total_recebido_taxa_palco': total_recebido_taxa_palco,
            'total_recebido_figurino': total_recebido_figurino,
            'total_recebido_geral': total_recebido_geral,
            'total_a_receber_taxa_palco': total_a_receber_taxa_palco,
            'total_a_receber_figurino': total_a_receber_figurino,
            'total_a_receber_geral': total_a_receber_geral,
        }

        return render(
            request,
            'admin_dashboard/espetaculos/participacoes.html',
            context
        )

    except Exception as e:
        from django.contrib import messages
        messages.error(request, f'Erro ao carregar participações: {e}')
        return redirect('admin_dashboard:espetaculos_list')

@login_required
def espetaculo_participantes_png(request, pk):
    if not request.user.is_staff:
        return redirect('home')

    import os
    from io import BytesIO
    from PIL import Image, ImageDraw, ImageFont
    from django.http import HttpResponse
    from django.shortcuts import get_object_or_404
    from django.conf import settings

    from usuarios.models import Turma
    from espetaculo.models import Espetaculo, ParticipacaoEspetaculo

    espetaculo = get_object_or_404(Espetaculo, pk=pk)
    turma_id = request.GET.get('turma')

    participacoes = (
        ParticipacaoEspetaculo.objects
        .filter(espetaculo=espetaculo)
        .select_related('aluna')
        .prefetch_related('aluna__turmas')
        .order_by('aluna__nome')
    )

    if turma_id:
        participacoes = participacoes.filter(aluna__turmas__id=turma_id).distinct()

    # Buscar a turma selecionada (se houver)
    turma_selecionada_obj = None
    if turma_id:
        turma_selecionada_obj = Turma.objects.filter(id=turma_id).first()

    grupos = {}
    for participacao in participacoes:
        if turma_id and turma_selecionada_obj:
            # Se há filtro, usar apenas a turma selecionada como rótulo
            turmas_para_agrupar = [turma_selecionada_obj]
        else:
            # Sem filtro, usar todas as turmas da aluna
            turmas_para_agrupar = list(participacao.aluna.turmas.all())

        if not turmas_para_agrupar:
            grupos.setdefault('Sem turma', []).append(participacao.aluna.nome)
        else:
            for turma in turmas_para_agrupar:
                grupos.setdefault(turma.nome, []).append(participacao.aluna.nome)

    for nomes in grupos.values():
        nomes.sort()

    grupos_ordenados = dict(sorted(grupos.items(), key=lambda x: x[0]))

    # Caminho absoluto da fonte
    fonte_path = os.path.join(
        settings.BASE_DIR,
        'static',
        'fonts',
        'NotoSans-VariableFont_wdth,wght.ttf'
    )

    try:
        ImageFont.truetype(fonte_path, 20)
        fonte_existe = True
    except Exception:
        fonte_existe = False

    escala = 2 if fonte_existe else 1

    def carregar_fonte(tamanho, negrito=False):
        if not fonte_existe:
            return ImageFont.load_default()
        fonte = ImageFont.truetype(fonte_path, tamanho)
        try:
            if negrito:
                fonte.set_variation_by_name('Bold')
            else:
                fonte.set_variation_by_name('Regular')
        except Exception:
            try:
                if negrito:
                    fonte.set_variation_by_axes([100, 700])
                else:
                    fonte.set_variation_by_axes([100, 400])
            except Exception:
                pass
        return fonte

    def quebrar_texto(texto, fonte, largura_maxima, draw):
        palavras = texto.split(' ')
        linhas = []
        linha_atual = ''

        for palavra in palavras:
            linha_teste = f"{linha_atual} {palavra}".strip()
            bbox = draw.textbbox((0, 0), linha_teste, font=fonte)
            largura_linha = bbox[2] - bbox[0]

            if largura_linha <= largura_maxima or not linha_atual:
                linha_atual = linha_teste
            else:
                linhas.append(linha_atual)
                linha_atual = palavra

        if linha_atual:
            linhas.append(linha_atual)

        return linhas

    fonte_titulo = carregar_fonte(36 * escala, negrito=True)
    fonte_turma = carregar_fonte(26 * escala, negrito=True)
    fonte_nome = carregar_fonte(22 * escala, negrito=False)

    largura = 1000 * escala
    margem = 60 * escala
    altura_linha_nome = 34 * escala
    altura_espaco_turma = 60 * escala
    altura_linha_titulo = 46 * escala

    largura_maxima_titulo = largura - (2 * margem)

    # Imagem temporária apenas para medir o texto antes de saber a altura final
    imagem_temp = Image.new("RGB", (10, 10))
    draw_temp = ImageDraw.Draw(imagem_temp)

    # Se houver turma selecionada, mostra no título
    if turma_selecionada_obj:
        titulo = f"Participantes - {turma_selecionada_obj.nome}"
    else:
        titulo = f"Participantes - {espetaculo.titulo}"

    linhas_titulo = quebrar_texto(titulo, fonte_titulo, largura_maxima_titulo, draw_temp)

    altura_bloco_titulo = 40 * escala + (len(linhas_titulo) * altura_linha_titulo) + (30 * escala)

    altura_total = altura_bloco_titulo
    for nomes in grupos_ordenados.values():
        altura_total += altura_espaco_turma + (len(nomes) * altura_linha_nome) + (25 * escala)
    altura_total += margem

    imagem = Image.new("RGB", (largura, altura_total), "white")
    draw = ImageDraw.Draw(imagem)

    y = 40 * escala
    for linha in linhas_titulo:
        draw.text((margem, y), linha, fill="#2f2438", font=fonte_titulo)
        y += altura_linha_titulo

    y += 30 * escala

    for turma_nome, nomes in grupos_ordenados.items():
        draw.rectangle(
            [(margem, y), (largura - margem, y + 42 * escala)],
            fill="#ede7f5"
        )
        draw.text((margem + 14 * escala, y + 8 * escala), turma_nome, fill="#6b2d8f", font=fonte_turma)
        y += altura_espaco_turma

        for nome in nomes:
            draw.text((margem + 24 * escala, y), f"• {nome}", fill="#2f2438", font=fonte_nome)
            y += altura_linha_nome

        y += 25 * escala

    if fonte_existe:
        largura_final = largura // escala
        altura_final = altura_total // escala
        imagem = imagem.resize((largura_final, altura_final), Image.LANCZOS)

    buffer = BytesIO()
    imagem.save(buffer, format='PNG', optimize=True)
    buffer.seek(0)

    if turma_selecionada_obj:
        nome_arquivo = f"participantes-{turma_selecionada_obj.nome.lower().replace(' ', '-')}.png"
    else:
        nome_arquivo = f"participantes-{espetaculo.titulo.lower().replace(' ', '-')}.png"

    response = HttpResponse(buffer.getvalue(), content_type='image/png')
    response['Content-Disposition'] = f'attachment; filename="{nome_arquivo}"'
    return response
    
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render


from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.dateparse import parse_date


@login_required
def participacao_cobrancas(request, pk):
    if not request.user.is_staff:
        return redirect('home')

    try:
        from decimal import Decimal, InvalidOperation
        from django.contrib import messages
        from django.core.exceptions import ValidationError
        from django.db.models import Prefetch
        from django.shortcuts import get_object_or_404, render, redirect
        from django.utils.dateparse import parse_date

        from espetaculo.models import (
            ParticipacaoEspetaculo,
            CobrancaEspetaculo,
            ParcelaCobrancaEspetaculo,
        )

        participacao = get_object_or_404(
            ParticipacaoEspetaculo.objects.select_related(
                'espetaculo',
                'aluna',
                'aluna__responsavel'
            ),
            pk=pk
        )

        if request.method == 'POST':
            tipo = (request.POST.get('tipo') or '').strip()
            descricao = (request.POST.get('descricao') or '').strip()
            valor_total = (request.POST.get('valor_total') or '').strip()
            permitir_parcelamento = request.POST.get('permitir_parcelamento') == 'on'
            desconto_irmaos = request.POST.get('desconto_irmaos') == 'on'
            sem_desconto = request.POST.get('sem_desconto') == 'on'
            max_parcelas = request.POST.get('max_parcelas') or 1
            vencimento_primeira_parcela = request.POST.get('vencimento_primeira_parcela')

            valor_figurino_avista = (request.POST.get('valor_figurino_avista') or '').strip()
            valor_figurino_parcelado = (request.POST.get('valor_figurino_parcelado') or '').strip()

            if not tipo or not descricao or not valor_total:
                messages.error(request, 'Preencha os campos obrigatórios da cobrança.')
                return redirect('admin_dashboard:participacao_cobrancas', pk=pk)

            try:
                valor_total = Decimal(valor_total.replace(',', '.'))
            except (InvalidOperation, AttributeError):
                messages.error(request, 'Valor total inválido.')
                return redirect('admin_dashboard:participacao_cobrancas', pk=pk)

            valor_figurino_avista_decimal = None
            valor_figurino_parcelado_decimal = None

            if tipo == 'figurino':
                if not valor_figurino_avista:
                    messages.error(request, 'Informe o valor à vista do figurino.')
                    return redirect('admin_dashboard:participacao_cobrancas', pk=pk)

                try:
                    valor_figurino_avista_decimal = Decimal(valor_figurino_avista.replace(',', '.'))
                except (InvalidOperation, AttributeError):
                    messages.error(request, 'Valor à vista do figurino inválido.')
                    return redirect('admin_dashboard:participacao_cobrancas', pk=pk)

                if permitir_parcelamento:
                    if not valor_figurino_parcelado:
                        messages.error(request, 'Informe o valor parcelado do figurino.')
                        return redirect('admin_dashboard:participacao_cobrancas', pk=pk)

                    try:
                        valor_figurino_parcelado_decimal = Decimal(valor_figurino_parcelado.replace(',', '.'))
                    except (InvalidOperation, AttributeError):
                        messages.error(request, 'Valor parcelado do figurino inválido.')
                        return redirect('admin_dashboard:participacao_cobrancas', pk=pk)

            try:
                max_parcelas = int(max_parcelas)
            except Exception:
                max_parcelas = 1

            if max_parcelas < 1:
                max_parcelas = 1

            if not permitir_parcelamento:
                max_parcelas = 1

            data_vencimento = None
            if vencimento_primeira_parcela:
                data_vencimento = parse_date(vencimento_primeira_parcela)

            if vencimento_primeira_parcela and not data_vencimento:
                messages.error(request, 'Data de vencimento inválida.')
                return redirect('admin_dashboard:participacao_cobrancas', pk=pk)

            cobranca = CobrancaEspetaculo(
                participacao=participacao,
                tipo=tipo,
                descricao=descricao,
                valor_total=valor_total,
                permitir_parcelamento=permitir_parcelamento,
                max_parcelas=max_parcelas,
                vencimento_primeira_parcela=data_vencimento,
                desconto_irmaos=desconto_irmaos,
                sem_desconto=sem_desconto,
                valor_figurino_avista=valor_figurino_avista_decimal,
                valor_figurino_parcelado=valor_figurino_parcelado_decimal,
            )

            try:
                cobranca.full_clean()
                cobranca.save()
            except ValidationError as e:
                if hasattr(e, 'message_dict'):
                    for mensagens_validacao in e.message_dict.values():
                        for mensagem in mensagens_validacao:
                            messages.error(request, mensagem)
                else:
                    messages.error(request, 'Erro de validação ao criar cobrança.')
                return redirect('admin_dashboard:participacao_cobrancas', pk=pk)

            messages.success(request, 'Cobrança criada com sucesso.')
            return redirect('admin_dashboard:participacao_cobrancas', pk=pk)

        parcelas_qs = ParcelaCobrancaEspetaculo.objects.order_by('numero_parcela', 'id')

        cobrancas = (
            CobrancaEspetaculo.objects
            .filter(participacao=participacao)
            .prefetch_related(
                Prefetch('parcelas', queryset=parcelas_qs)
            )
            .order_by('-criado_em', '-id')
        )

        context = {
            'participacao': participacao,
            'cobrancas': cobrancas,
            'total_cobrancas': cobrancas.count(),
        }

        return render(
            request,
            'admin_dashboard/espetaculos/participacao_cobrancas.html',
            context
        )

    except Exception as e:
        messages.error(request, f'Erro ao carregar cobranças: {e}')
        return redirect('admin_dashboard:espetaculos_list')


@login_required
def cobranca_espetaculo_enviar_asaas(request, pk):
    if not request.user.is_staff:
        return redirect('home')

    if request.method != 'POST':
        messages.error(request, 'Método inválido.')
        return redirect('admin_dashboard:espetaculos_list')

    try:
        from django.shortcuts import get_object_or_404
        from espetaculo.models import CobrancaEspetaculo

        cobranca = get_object_or_404(
            CobrancaEspetaculo.objects.select_related(
                'participacao',
                'participacao__aluna',
                'participacao__aluna__responsavel',
                'participacao__aluna__usuario',
                'participacao__espetaculo',
            ).prefetch_related('parcelas'),
            pk=pk
        )

        if cobranca.enviado_asaas:
            messages.warning(request, 'Essa cobrança já foi enviada ao Asaas.')
            return redirect(
                'admin_dashboard:participacao_cobrancas',
                pk=cobranca.participacao.pk
            )

        aluna = cobranca.participacao.aluna
        responsavel = aluna.responsavel

        # AJUSTE: aluna adulta sem responsável usa o próprio usuário como titular da cobrança
        titular_cobranca = responsavel if responsavel else (
            aluna.usuario if aluna.tipo_aluna == 'adulto' else None
        )

        if not titular_cobranca:
            messages.error(
                request,
                'A aluna não possui responsável nem login próprio vinculado para gerar cobrança.'
            )
            return redirect(
                'admin_dashboard:participacao_cobrancas',
                pk=cobranca.participacao.pk
            )

        if not cobranca.vencimento_primeira_parcela:
            messages.error(
                request,
                'Defina o vencimento da primeira parcela antes de disponibilizar a cobrança.'
            )
            return redirect(
                'admin_dashboard:participacao_cobrancas',
                pk=cobranca.participacao.pk
            )

        if not cobranca.opcoes_parcelas:
            messages.error(
                request,
                'Esta cobrança não possui opções de pagamento válidas no período atual.'
            )
            return redirect(
                'admin_dashboard:participacao_cobrancas',
                pk=cobranca.participacao.pk
            )

        # AJUSTE: mensagem ajustada para contemplar aluna adulta titular
        if responsavel:
            texto_titular = 'pela responsável'
        else:
            texto_titular = 'pela própria aluna'

        messages.info(
            request,
            f'A escolha de pagamento é feita {texto_titular} na área dela. '
            'A cobrança será enviada ao Asaas somente quando ela escolher à vista ou a quantidade de parcelas.'
        )
        return redirect(
            'admin_dashboard:participacao_cobrancas',
            pk=cobranca.participacao.pk
        )

    except Exception as e:
        messages.error(request, f'Erro ao processar cobrança: {e}')
        return redirect('admin_dashboard:espetaculos_list')
    
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from django.db import transaction


@login_required
def cobranca_espetaculo_escolher_parcelas(request, pk):
    """Responsável (ou aluna adulta titular) escolhe quantidade de parcelas e cria cobranças Pix no Asaas."""

    if request.method != 'POST':
        messages.error(request, 'Método inválido.')
        return redirect('home')

    try:
        from decimal import Decimal
        from django.db import transaction
        from django.shortcuts import get_object_or_404
        from django.utils import timezone
        from espetaculo.models import CobrancaEspetaculo, ParcelaCobrancaEspetaculo
        from pagamentos.services.asaas import (
            AsaasError,
            get_or_create_customer,
            create_payment,
            create_installment_payment,
            list_installment_payments,
        )

        cobranca = get_object_or_404(
            CobrancaEspetaculo.objects.select_related(
                'participacao',
                'participacao__aluna',
                'participacao__aluna__responsavel',
                'participacao__aluna__usuario',
                'participacao__espetaculo',
            ).prefetch_related('parcelas'),
            pk=pk
        )

        aluna = cobranca.participacao.aluna
        responsavel = aluna.responsavel

        # AJUSTE 1: aluna adulta sem responsável usa o próprio usuário como titular da cobrança
        titular_cobranca = responsavel if responsavel else (
            aluna.usuario if aluna.tipo_aluna == 'adulto' else None
        )

        if not request.user.is_staff and request.user != titular_cobranca:
            messages.error(request, 'Acesso negado.')
            return redirect('home')

        if cobranca.enviado_asaas:
            messages.warning(request, 'Essa cobrança já foi enviada ao Asaas.')
            return redirect('cobrancas_espetaculos')

        # AJUSTE 2: mensagem e checagem agora consideram o titular (responsável OU aluna adulta)
        if not titular_cobranca:
            messages.error(
                request,
                'A aluna não possui responsável nem login próprio vinculado para gerar cobrança.'
            )
            return redirect('cobrancas_espetaculos')

        if not cobranca.vencimento_primeira_parcela:
            messages.error(request, 'O vencimento da primeira parcela não foi definido.')
            return redirect('cobrancas_espetaculos')

        try:
            num_parcelas = int(request.POST.get('num_parcelas', 1))
        except (ValueError, TypeError):
            num_parcelas = 1

        opcoes_validas = cobranca.opcoes_parcelas

        if not opcoes_validas:
            messages.error(
                request,
                'Esta cobrança não possui opções de pagamento disponíveis neste período.'
            )
            return redirect('cobrancas_espetaculos')

        if num_parcelas not in opcoes_validas:
            messages.error(
                request,
                'A opção de pagamento escolhida não está mais disponível.'
            )
            return redirect('cobrancas_espetaculos')

        valor_final = cobranca.valor_com_desconto(num_parcelas)
        percentual_desconto = cobranca.percentual_desconto_para(num_parcelas)

        hoje = timezone.localdate()
        due_date = cobranca.vencimento_primeira_parcela

        if due_date < hoje:
            due_date = hoje

        # AJUSTE 3: cliente Asaas criado a partir do titular (responsável OU aluna adulta)
        customer = get_or_create_customer(titular_cobranca)

        if not customer or not customer.get('id'):
            raise AsaasError('Não foi possível obter o cliente no Asaas.')

        descricao_base = (
            f'{cobranca.get_tipo_display()} - '
            f'{cobranca.participacao.espetaculo.titulo} - '
            f'{cobranca.participacao.aluna.nome}'
        )

        if cobranca.tipo == 'figurino':
            if num_parcelas == 1:
                descricao_base += ' - valor à vista'
            else:
                descricao_base += f' - {num_parcelas}x com valor parcelado'
        elif percentual_desconto > Decimal('0.00'):
            descricao_base += f' - desconto de {percentual_desconto}%'

        billing_type = 'PIX'

        parcelas_existentes = list(cobranca.parcelas.all())
        if parcelas_existentes:
            existe_pagamento = any(
                (parcela.valor_pago or Decimal('0.00')) > Decimal('0.00')
                or parcela.status in ('parcial', 'pago')
                for parcela in parcelas_existentes
            )
            if existe_pagamento:
                messages.error(
                    request,
                    'Esta cobrança já possui parcelas com pagamento registrado e não pode ser recriada.'
                )
                return redirect('cobrancas_espetaculos')

        if num_parcelas > 1:
            retorno = create_installment_payment(
                customer_id=customer['id'],
                total_value=valor_final,
                installment_count=num_parcelas,
                due_date=due_date,
                description=descricao_base,
                external_reference=f'cobranca_espetaculo:{cobranca.pk}',
                billing_type=billing_type,
            )

            installment_id = retorno.get('installment')
            if not installment_id:
                raise AsaasError('O Asaas não retornou o installment da cobrança parcelada.')

            parcelas_response = list_installment_payments(installment_id)
            parcelas_asaas = parcelas_response.get('data', [])

            parcelas_asaas = sorted(
                parcelas_asaas,
                key=lambda item: item.get('dueDate') or ''
            )

            with transaction.atomic():
                if parcelas_existentes:
                    cobranca.parcelas.all().delete()

                cobranca.asaas_customer_id = customer.get('id')
                cobranca.billing_type = billing_type
                cobranca.enviado_asaas = True
                cobranca.save(update_fields=['asaas_customer_id', 'billing_type', 'enviado_asaas'])

                for idx, item in enumerate(parcelas_asaas, start=1):
                    parcela = ParcelaCobrancaEspetaculo.objects.create(
                        cobranca=cobranca,
                        numero_parcela=idx,
                        total_parcelas=len(parcelas_asaas),
                        valor=item.get('value') or 0,
                        vencimento=item.get('dueDate'),
                        asaas_payment_id=item.get('id'),
                        asaas_installment_id=installment_id,
                        asaas_invoice_url=item.get('invoiceUrl'),
                        asaas_bank_slip_url=item.get('bankSlipUrl'),
                        asaas_transaction_receipt_url=item.get('transactionReceiptUrl'),
                        asaas_nosso_numero=item.get('nossoNumero'),
                        asaas_status=item.get('status'),
                        billing_type=item.get('billingType') or billing_type,
                    )
                    parcela.atualizar_status_asaas(item.get('status'))

                cobranca.atualizar_status()

            if cobranca.vencimento_primeira_parcela < hoje:
                messages.warning(
                    request,
                    f'A data original de vencimento já havia passado. A primeira parcela foi ajustada para {due_date.strftime("%d/%m/%Y")}.'
                )

            if cobranca.tipo == 'figurino':
                messages.success(
                    request,
                    f'Cobrança de figurino em {num_parcelas}x enviada com sucesso! Pague via Pix abaixo.'
                )
            elif percentual_desconto > Decimal('0.00'):
                messages.success(
                    request,
                    f'Cobrança em {num_parcelas}x enviada com sucesso, com {percentual_desconto}% de desconto! Pague via Pix abaixo.'
                )
            else:
                messages.success(
                    request,
                    f'Cobrança em {num_parcelas}x enviada com sucesso! Pague via Pix abaixo.'
                )

        else:
            retorno = create_payment(
                customer_id=customer['id'],
                value=valor_final,
                due_date=due_date,
                description=descricao_base,
                external_reference=f'cobranca_espetaculo:{cobranca.pk}',
                billing_type=billing_type,
            )

            with transaction.atomic():
                if parcelas_existentes:
                    cobranca.parcelas.all().delete()

                cobranca.asaas_customer_id = customer.get('id')
                cobranca.billing_type = billing_type
                cobranca.enviado_asaas = True
                cobranca.save(update_fields=['asaas_customer_id', 'billing_type', 'enviado_asaas'])

                parcela = ParcelaCobrancaEspetaculo.objects.create(
                    cobranca=cobranca,
                    numero_parcela=1,
                    total_parcelas=1,
                    valor=retorno.get('value') or valor_final,
                    vencimento=retorno.get('dueDate') or due_date,
                    asaas_payment_id=retorno.get('id'),
                    asaas_invoice_url=retorno.get('invoiceUrl'),
                    asaas_bank_slip_url=retorno.get('bankSlipUrl'),
                    asaas_transaction_receipt_url=retorno.get('transactionReceiptUrl'),
                    asaas_nosso_numero=retorno.get('nossoNumero'),
                    asaas_status=retorno.get('status'),
                    billing_type=retorno.get('billingType') or billing_type,
                )
                parcela.atualizar_status_asaas(retorno.get('status'))

                cobranca.atualizar_status()

            if cobranca.vencimento_primeira_parcela < hoje:
                messages.warning(
                    request,
                    f'A data original de vencimento já havia passado. O vencimento foi ajustado para {due_date.strftime("%d/%m/%Y")}.'
                )

            if cobranca.tipo == 'figurino':
                messages.success(
                    request,
                    'Cobrança de figurino à vista enviada com sucesso! Pague via Pix abaixo.'
                )
            elif percentual_desconto > Decimal('0.00'):
                messages.success(
                    request,
                    f'Cobrança à vista enviada com sucesso, com {percentual_desconto}% de desconto! Pague via Pix abaixo.'
                )
            else:
                messages.success(
                    request,
                    'Cobrança à vista enviada com sucesso! Pague via Pix abaixo.'
                )

        return redirect('cobrancas_espetaculos')

    except Exception as e:
        messages.error(request, f'Erro ao gerar cobrança: {e}')
        return redirect('cobrancas_espetaculos')

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from django.db import transaction


@login_required
def cobranca_espetaculo_excluir(request, pk):
    if not request.user.is_staff:
        return redirect('home')

    if request.method != 'POST':
        messages.error(request, 'Método inválido para excluir cobrança.')
        return redirect('admin_dashboard:espetaculos_list')

    try:
        from espetaculo.models import CobrancaEspetaculo

        cobranca = get_object_or_404(
            CobrancaEspetaculo.objects.select_related('participacao'),
            pk=pk
        )

        participacao_pk = cobranca.participacao.pk
        descricao = str(cobranca)

        with transaction.atomic():
            cobranca.delete()

        messages.success(request, f'Cobrança "{descricao}" excluída com sucesso.')
        return redirect('admin_dashboard:participacao_cobrancas', pk=participacao_pk)

    except Exception as e:
        messages.error(request, f'Erro ao excluir cobrança: {e}')
        return redirect('admin_dashboard:espetaculos_list')

@login_required
def parcela_cobranca_espetaculo_marcar_pago(request, pk):
    if not request.user.is_staff:
        return redirect('home')

    if request.method != 'POST':
        messages.error(request, 'Método inválido.')
        return redirect('admin_dashboard:espetaculos_list')

    try:
        from django.shortcuts import get_object_or_404
        from espetaculo.models import ParcelaCobrancaEspetaculo

        parcela = get_object_or_404(
            ParcelaCobrancaEspetaculo.objects.select_related(
                'cobranca',
                'cobranca__participacao',
                'cobranca__participacao__aluna',
                'cobranca__participacao__espetaculo',
            ),
            pk=pk
        )

        if parcela.status == 'pago':
            messages.info(request, 'Essa parcela já está marcada como paga.')
            return redirect(
                'admin_dashboard:participacao_cobrancas',
                pk=parcela.cobranca.participacao.pk
            )

        parcela.marcar_como_pago()

        messages.success(
            request,
            f'Parcela {parcela.numero_parcela}/{parcela.total_parcelas} marcada como paga com sucesso.'
        )
        return redirect(
            'admin_dashboard:participacao_cobrancas',
            pk=parcela.cobranca.participacao.pk
        )

    except Exception as e:
        messages.error(request, f'Erro ao marcar parcela como paga: {e}')
        return redirect('admin_dashboard:espetaculos_list')
    
@login_required
def espetaculo_ingressos_vendidos(request, pk):
    # Mostra nome, WhatsApp e e-mail dos compradores: só para a equipe.
    # (A compra de ingressos sem login é outro fluxo, em espetaculo/views.py,
    # e não é afetada por esta proteção.)
    if not request.user.is_staff:
        return redirect('home')

    espetaculo = get_object_or_404(Espetaculo, pk=pk)

    busca = request.GET.get('q', '').strip()

    from django.db.models import Prefetch

    # CORREÇÃO (lentidão): os ingressos de cada pedido agora já vêm
    # carregados junto com o assento de cada um (select_related). Antes,
    # a tela fazia uma consulta ao banco POR INGRESSO só para descobrir o
    # assento (centenas de consultas, crescendo a cada venda).
    pedidos = (
        PedidoIngressoEvento.objects
        .filter(evento=espetaculo, status='pago')
        .select_related('aluna_vinculada')
        .prefetch_related(
            Prefetch(
                'ingressos',
                queryset=IngressoEvento.objects.select_related('assento'),
            )
        )
        .order_by('-criado_em')
    )

    if busca:
        pedidos = pedidos.filter(
            Q(nome_completo__icontains=busca) |
            Q(email__icontains=busca) |
            Q(whatsapp__icontains=busca)
        )

    total_pedidos = pedidos.count()

    # Conta a partir dos ingressos já carregados (sem uma consulta por
    # pedido, como era antes). O resultado é o mesmo: ingressos ativos
    # ou usados.
    total_ingressos = sum(
        1
        for pedido in pedidos
        for ingresso in pedido.ingressos.all()
        if ingresso.status in ('ativo', 'usado')
    )

    # Dados de turma -> alunas deste espetáculo, para o dropdown de
    # "vincular a uma aluna" em cada pedido (usado para corrigir vendas
    # pagas/avulsas que ficaram sem o vínculo e, com isso, sem e-mail
    # para aparecer em "Meus Ingressos").
    from usuarios.models import Aluna

    alunas_participantes = (
        Aluna.objects
        .filter(
            ativa=True,
            participacoes_espetaculo__espetaculo=espetaculo,
            participacoes_espetaculo__vai_dancar=True,
        )
        .prefetch_related('turmas')
        .distinct()
        .order_by('nome')
    )

    turmas_com_alunas_vinculo = {}
    for aluna in alunas_participantes:
        turmas_da_aluna = list(aluna.turmas.all()) or [None]
        for turma in turmas_da_aluna:
            nome_turma = turma.nome if turma else 'Sem turma definida'
            turmas_com_alunas_vinculo.setdefault(nome_turma, []).append(
                {'id': aluna.id, 'nome': aluna.nome}
            )

    turmas_com_alunas_vinculo = dict(sorted(turmas_com_alunas_vinculo.items()))

    context = {
        'espetaculo': espetaculo,
        'pedidos': pedidos,
        'busca': busca,
        'total_pedidos': total_pedidos,
        'total_ingressos': total_ingressos,
        'turmas_com_alunas_vinculo_json': turmas_com_alunas_vinculo,
    }

    return render(
        request,
        'admin_dashboard/espetaculos/espetaculo_ingressos_vendidos.html',
        context
    )

@login_required
def espetaculo_contatos_ingressos(request, pk):
    """
    Tela de contatos dentro de "Ingressos vendidos": todas as pessoas que
    tentaram comprar ingresso (pagaram ou não), agrupadas pelo WhatsApp,
    para a equipe poder chamar quem gerou o PIX e não finalizou.

    O status é calculado na hora a partir dos pedidos existentes: casos
    antigos entram sozinhos e, se quem não comprou pagar depois, passa a
    aparecer como "Comprou".
    """
    if not request.user.is_staff:
        return redirect('home')

    from .contatos_ingressos import (
        contar_por_status,
        filtrar_contatos,
        montar_contatos,
        ROTULOS,
    )

    espetaculo = get_object_or_404(Espetaculo, pk=pk)

    status = request.GET.get('status', '').strip()
    busca = request.GET.get('q', '').strip()

    todos, sem_whatsapp = montar_contatos(espetaculo)
    contagem = contar_por_status(todos)
    contatos = filtrar_contatos(todos, status=status, busca=busca)

    context = {
        'espetaculo': espetaculo,
        'contatos': contatos,
        'total_contatos': len(todos),
        'contagem': contagem,
        'sem_whatsapp': sem_whatsapp,
        'status_atual': status if status in ROTULOS else '',
        'busca': busca,
    }

    return render(
        request,
        'admin_dashboard/espetaculos/espetaculo_contatos_ingressos.html',
        context,
    )


@login_required
@require_POST
def vincular_pedido_aluna(request, pedido_id):
    """
    Vincula manualmente um pedido já existente a uma aluna — útil para
    corrigir vendas feitas na correria (avulsas, ou vinculadas mas
    marcadas como "pago" em vez de cortesia) que ficaram sem essa
    informação registrada.

    Ao vincular, se o pedido não tiver e-mail cadastrado, já preenche
    automaticamente com o e-mail da responsável da aluna (ou dela mesma,
    se tiver login próprio) — é esse e-mail que a página "Meus
    Ingressos" usa para encontrar os ingressos da família.
    """
    if not request.user.is_staff:
        return redirect('home')

    from usuarios.models import Aluna

    pedido = get_object_or_404(PedidoIngressoEvento, pk=pedido_id)

    aluna_id = request.POST.get('aluna_id', '').strip()

    if not aluna_id:
        messages.error(request, 'Selecione uma aluna para vincular.')
        return redirect(
            'admin_dashboard:espetaculo_ingressos_vendidos',
            pk=pedido.evento_id,
        )

    try:
        aluna = Aluna.objects.get(pk=int(aluna_id))
    except (Aluna.DoesNotExist, TypeError, ValueError):
        messages.error(request, 'Aluna selecionada é inválida.')
        return redirect(
            'admin_dashboard:espetaculo_ingressos_vendidos',
            pk=pedido.evento_id,
        )

    pedido.aluna_vinculada = aluna

    campos_atualizados = ['aluna_vinculada', 'atualizado_em']

    if not pedido.email:
        if aluna.responsavel_id and aluna.responsavel.email:
            pedido.email = aluna.responsavel.email
            campos_atualizados.append('email')
        elif aluna.usuario_id and aluna.usuario.email:
            pedido.email = aluna.usuario.email
            campos_atualizados.append('email')

    pedido.save(update_fields=campos_atualizados)

    if 'email' in campos_atualizados:
        messages.success(
            request,
            f'Pedido #{pedido.id} vinculado a "{aluna.nome}" — e-mail '
            f'preenchido automaticamente ({pedido.email}). Já deve '
            'aparecer em "Meus Ingressos" para a família dela.',
        )
    else:
        messages.success(
            request,
            f'Pedido #{pedido.id} vinculado a "{aluna.nome}".',
        )

    return redirect(
        'admin_dashboard:espetaculo_ingressos_vendidos',
        pk=pedido.evento_id,
    )


@login_required
def toggle_gratuidade_participacao(request, pk):
    """
    Liga/desliga o controle manual "ainda tem ingresso gratuito" de uma
    participação — usado para corrigir manualmente casos em que a
    gratuidade de uma aluna precisou ser ajustada fora do fluxo normal
    (ex.: depois de uma correção manual no banco que a devolveu por
    engano). Quando desmarcado, a aluna deixa de aparecer como elegível
    à gratuidade deste evento, tanto no site quanto no admin — mesmo que
    ela nunca tenha de fato usado o ingresso grátis.
    """
    if not request.user.is_staff:
        return redirect('home')

    from espetaculo.models import ParticipacaoEspetaculo

    participacao = get_object_or_404(ParticipacaoEspetaculo, pk=pk)
    espetaculo_pk = participacao.espetaculo.pk

    if request.method == 'POST':
        # CORREÇÃO: usa o estado que veio do checkbox marcado/desmarcado
        # na tela (em vez de inverter cegamente o valor salvo antes).
        # Isso é necessário porque o checkbox exibido na tela reflete o
        # status REAL (considerando também se a gratuidade já foi usada
        # de verdade), que pode já estar diferente do campo manual puro
        # — inverter o valor salvo às cegas poderia fazer o clique
        # funcionar ao contrário do que a tela estava mostrando.
        novo_valor = request.POST.get('ainda_tem_gratuidade') == 'on'

        participacao.ainda_tem_gratuidade = novo_valor
        participacao.save(update_fields=['ainda_tem_gratuidade'])

        if novo_valor:
            messages.success(
                request,
                f'Gratuidade de {participacao.aluna.nome} marcada como '
                'disponível. Se ela já tiver um ingresso gratuito '
                'realmente emitido para este evento, ela continua sem '
                'poder pegar outro — este controle não desfaz isso '
                'sozinho.',
            )
        else:
            messages.success(
                request,
                f'Gratuidade de {participacao.aluna.nome} removida — '
                'ela não vai mais aparecer como elegível à gratuidade '
                'deste evento, nem no site nem no admin.',
            )
    else:
        messages.error(request, 'Ação inválida.')

    return redirect('admin_dashboard:espetaculo_participacoes', pk=espetaculo_pk)


@login_required
def excluir_participacao(request, pk):
    if not request.user.is_staff:
        return redirect('home')

    from espetaculo.models import ParticipacaoEspetaculo

    participacao = get_object_or_404(ParticipacaoEspetaculo, pk=pk)
    espetaculo_pk = participacao.espetaculo.pk

    if request.method == 'POST':
        nome = participacao.aluna.nome
        participacao.delete()
        messages.success(request, f'Participação de {nome} removida com sucesso.')
    else:
        messages.error(request, 'Ação inválida.')

    return redirect('admin_dashboard:espetaculo_participacoes', pk=espetaculo_pk)


@login_required
def marcar_parcela_pago_dinheiro(request, pk):
    if not request.user.is_staff:
        return redirect('home')

    from django.contrib import messages
    from django.shortcuts import get_object_or_404, redirect
    from espetaculo.models import ParcelaCobrancaEspetaculo

    parcela = get_object_or_404(
        ParcelaCobrancaEspetaculo.objects.select_related('cobranca', 'cobranca__participacao'),
        pk=pk
    )
    participacao_pk = parcela.cobranca.participacao.pk

    if request.method == 'POST':
        if parcela.status != 'pago':
            parcela.forma_pagamento_manual = 'DINHEIRO'
            parcela.save(update_fields=['forma_pagamento_manual'])
            parcela.marcar_como_pago()
            messages.success(
                request,
                f'Parcela {parcela.numero_parcela}/{parcela.total_parcelas} marcada como paga em dinheiro.'
            )
        else:
            messages.warning(request, 'Esta parcela já está paga.')

    return redirect('admin_dashboard:participacao_cobrancas', pk=participacao_pk)

@login_required
def cobranca_espetaculo_marcar_pago(request, pk):
    if not request.user.is_staff:
        return redirect('home')

    if request.method != 'POST':
        messages.error(request, 'Método inválido.')
        return redirect('admin_dashboard:espetaculos_list')

    try:
        from django.shortcuts import get_object_or_404
        from django.db import transaction
        from espetaculo.models import CobrancaEspetaculo, ParcelaCobrancaEspetaculo

        cobranca = get_object_or_404(
            CobrancaEspetaculo.objects.select_related(
                'participacao',
                'participacao__aluna',
                'participacao__espetaculo',
            ).prefetch_related('parcelas'),
            pk=pk
        )

        if cobranca.parcelas.filter(status='pago').exists():
            messages.info(request, 'Essa cobrança já possui parcela paga.')
            return redirect(
                'admin_dashboard:participacao_cobrancas',
                pk=cobranca.participacao.pk
            )

        with transaction.atomic():
            parcela = cobranca.parcelas.exclude(status='pago').order_by('numero_parcela').first()

            if not parcela:
                parcela = ParcelaCobrancaEspetaculo.objects.create(
                    cobranca=cobranca,
                    numero_parcela=1,
                    total_parcelas=1,
                    valor=cobranca.valor_total,
                    vencimento=cobranca.vencimento_primeira_parcela,
                    status='pendente',
                    billing_type=cobranca.billing_type or 'MANUAL',
                )

            parcela.marcar_como_pago()

            if hasattr(cobranca, 'atualizar_status'):
                cobranca.atualizar_status()
            else:
                cobranca.status = 'pago'
                cobranca.save(update_fields=['status'])

        messages.success(request, 'Cobrança marcada como paga com sucesso.')
        return redirect(
            'admin_dashboard:participacao_cobrancas',
            pk=cobranca.participacao.pk
        )

    except Exception as e:
        messages.error(request, f'Erro ao marcar cobrança como paga: {e}')
        return redirect('admin_dashboard:espetaculos_list')


@login_required
def cobranca_espetaculo_marcar_pago_dinheiro(request, pk):
    if not request.user.is_staff:
        return redirect('home')

    if request.method != 'POST':
        messages.error(request, 'Método inválido.')
        return redirect('admin_dashboard:espetaculos_list')

    try:
        from django.shortcuts import get_object_or_404
        from django.db import transaction
        from espetaculo.models import CobrancaEspetaculo, ParcelaCobrancaEspetaculo

        cobranca = get_object_or_404(
            CobrancaEspetaculo.objects.select_related(
                'participacao',
                'participacao__aluna',
                'participacao__espetaculo',
            ).prefetch_related('parcelas'),
            pk=pk
        )

        if cobranca.parcelas.filter(status='pago').exists():
            messages.info(request, 'Essa cobrança já possui parcela paga.')
            return redirect(
                'admin_dashboard:participacao_cobrancas',
                pk=cobranca.participacao.pk
            )

        with transaction.atomic():
            parcela = cobranca.parcelas.exclude(status='pago').order_by('numero_parcela').first()

            if not parcela:
                parcela = ParcelaCobrancaEspetaculo.objects.create(
                    cobranca=cobranca,
                    numero_parcela=1,
                    total_parcelas=1,
                    valor=cobranca.valor_total,
                    vencimento=cobranca.vencimento_primeira_parcela,
                    status='pendente',
                    billing_type='DINHEIRO',
                )
            else:
                if hasattr(parcela, 'billing_type'):
                    parcela.billing_type = 'DINHEIRO'
                    parcela.save(update_fields=['billing_type'])

            parcela.marcar_como_pago()

            if hasattr(cobranca, 'billing_type') and not cobranca.billing_type:
                cobranca.billing_type = 'DINHEIRO'
                campos_update = ['billing_type']
                if hasattr(cobranca, 'status'):
                    pass
                cobranca.save(update_fields=campos_update)

            if hasattr(cobranca, 'atualizar_status'):
                cobranca.atualizar_status()
            else:
                cobranca.status = 'pago'
                cobranca.save(update_fields=['status'])

        messages.success(request, 'Cobrança marcada como paga em dinheiro com sucesso.')
        return redirect(
            'admin_dashboard:participacao_cobrancas',
            pk=cobranca.participacao.pk
        )

    except Exception as e:
        messages.error(request, f'Erro ao marcar cobrança como paga em dinheiro: {e}')
        return redirect('admin_dashboard:espetaculos_list')
    
@login_required
def parcela_cobranca_espetaculo_registrar_pagamento_parcial(request, pk):
    if not request.user.is_staff:
        return redirect('home')

    if request.method != 'POST':
        messages.error(request, 'Método inválido.')
        return redirect('admin_dashboard:espetaculos_list')

    try:
        from django.shortcuts import get_object_or_404
        from django.db import transaction
        from espetaculo.models import ParcelaCobrancaEspetaculo

        parcela = get_object_or_404(
            ParcelaCobrancaEspetaculo.objects.select_related(
                'cobranca',
                'cobranca__participacao',
                'cobranca__participacao__aluna',
                'cobranca__participacao__espetaculo',
            ),
            pk=pk
        )

        valor_pago = (request.POST.get('valor_pago') or '').replace(',', '.').strip()
        observacao = (request.POST.get('observacao_pagamento') or '').strip()

        with transaction.atomic():
            parcela.registrar_pagamento(
                valor=valor_pago,
                forma_pagamento='DINHEIRO',
                observacao=observacao,
            )

        if parcela.status == 'pago':
            messages.success(
                request,
                f'Pagamento registrado e parcela {parcela.numero_parcela}/{parcela.total_parcelas} quitada com sucesso.'
            )
        else:
            messages.success(
                request,
                f'Pagamento parcial registrado com sucesso na parcela {parcela.numero_parcela}/{parcela.total_parcelas}.'
            )

        return redirect(
            'admin_dashboard:participacao_cobrancas',
            pk=parcela.cobranca.participacao.pk
        )

    except Exception as e:
        messages.error(request, f'Erro ao registrar pagamento parcial: {e}')
        return redirect('admin_dashboard:espetaculos_list')
    
@login_required
def cobranca_espetaculo_registrar_pagamento_parcial(request, pk):
    if not request.user.is_staff:
        return redirect('home')

    if request.method != 'POST':
        messages.error(request, 'Método inválido.')
        return redirect('admin_dashboard:espetaculos_list')

    try:
        from decimal import Decimal
        from django.shortcuts import get_object_or_404
        from django.db import transaction
        from espetaculo.models import CobrancaEspetaculo, ParcelaCobrancaEspetaculo

        cobranca = get_object_or_404(
            CobrancaEspetaculo.objects.select_related(
                'participacao',
                'participacao__aluna',
                'participacao__espetaculo',
            ).prefetch_related('parcelas'),
            pk=pk
        )

        valor_pago = (request.POST.get('valor_pago') or '').replace(',', '.').strip()
        observacao = (request.POST.get('observacao_pagamento') or '').strip()

        with transaction.atomic():
            parcela = cobranca.parcelas.order_by('numero_parcela').first()

            if not parcela:
                parcela = ParcelaCobrancaEspetaculo.objects.create(
                    cobranca=cobranca,
                    numero_parcela=1,
                    total_parcelas=1,
                    valor=cobranca.valor_total_efetivo(),
                    vencimento=cobranca.vencimento_primeira_parcela,
                    status='pendente',
                    billing_type='DINHEIRO',
                    forma_pagamento_manual='DINHEIRO',
                )

            parcela.registrar_pagamento(
                valor=valor_pago,
                forma_pagamento='DINHEIRO',
                observacao=observacao,
            )

            if hasattr(cobranca, 'billing_type') and not cobranca.billing_type:
                cobranca.billing_type = 'DINHEIRO'
                cobranca.save(update_fields=['billing_type'])

        if parcela.status == 'pago':
            messages.success(request, 'Pagamento registrado e cobrança quitada com sucesso.')
        else:
            messages.success(request, 'Pagamento parcial registrado com sucesso.')

        return redirect(
            'admin_dashboard:participacao_cobrancas',
            pk=cobranca.participacao.pk
        )

    except Exception as e:
        messages.error(request, f'Erro ao registrar pagamento parcial: {e}')
        return redirect('admin_dashboard:espetaculos_list')
    
@login_required
def marcar_cobranca_pago_dinheiro(request, pk):
    if not request.user.is_staff:
        return redirect('home')

    from django.contrib import messages
    from django.db import transaction
    from django.shortcuts import get_object_or_404, redirect
    from django.utils import timezone
    from espetaculo.models import CobrancaEspetaculo

    cobranca = get_object_or_404(
        CobrancaEspetaculo.objects.select_related('participacao').prefetch_related('parcelas'),
        pk=pk
    )
    participacao_pk = cobranca.participacao.pk

    if request.method == 'POST':
        parcelas = list(cobranca.parcelas.all())

        if not parcelas:
            messages.error(request, 'Essa cobrança não possui parcelas geradas.')
            return redirect('admin_dashboard:participacao_cobrancas', pk=participacao_pk)

        with transaction.atomic():
            for parcela in parcelas:
                if parcela.status != 'pago':
                    parcela.forma_pagamento_manual = 'DINHEIRO'
                    parcela.valor_pago = parcela.valor
                    parcela.status = 'pago'
                    if not parcela.data_pagamento:
                        parcela.data_pagamento = timezone.now()
                    parcela.save(update_fields=[
                        'forma_pagamento_manual',
                        'valor_pago',
                        'status',
                        'data_pagamento',
                    ])

            cobranca.atualizar_status()

        messages.success(request, 'Cobrança inteira marcada como paga em dinheiro.')

    return redirect('admin_dashboard:participacao_cobrancas', pk=participacao_pk)

@login_required
def espetaculo_mapa_assentos(request, pk):
    """Importar ou atualizar o mapa de assentos de um evento."""

    if not request.user.is_staff:
        return redirect('home')

    import json
    from decimal import Decimal, InvalidOperation

    from django.contrib import messages
    from django.db import transaction
    from django.shortcuts import get_object_or_404, redirect, render

    from espetaculo.models import Espetaculo, MapaAssentos, Assento

    espetaculo = get_object_or_404(
        Espetaculo,
        pk=pk
    )

    mapa = (
        MapaAssentos.objects
        .filter(evento=espetaculo)
        .first()
    )

    if request.method == 'POST':
        imagem_mapa = request.FILES.get('imagem_mapa')
        arquivo_json = request.FILES.get('arquivo_json')
        json_colado = request.POST.get('json_colado', '').strip()
        manter_vendidos = request.POST.get('manter_vendidos') == 'on'

        if arquivo_json:
            try:
                conteudo = arquivo_json.read().decode('utf-8-sig')
            except UnicodeDecodeError:
                messages.error(
                    request,
                    'O arquivo JSON precisa estar salvo em UTF-8.'
                )
                return redirect(
                    'admin_dashboard:espetaculo_mapa_assentos',
                    pk=pk
                )
        elif json_colado:
            conteudo = json_colado
        else:
            messages.error(
                request,
                'Envie um arquivo JSON ou cole o conteúdo do JSON.'
            )
            return redirect(
                'admin_dashboard:espetaculo_mapa_assentos',
                pk=pk
            )

        try:
            dados = json.loads(conteudo)
        except json.JSONDecodeError as erro:
            messages.error(
                request,
                f'JSON inválido na linha {erro.lineno}, '
                f'coluna {erro.colno}: {erro.msg}'
            )
            return redirect(
                'admin_dashboard:espetaculo_mapa_assentos',
                pk=pk
            )

        if not isinstance(dados, dict):
            messages.error(
                request,
                'O JSON precisa ser um objeto com a chave "assentos".'
            )
            return redirect(
                'admin_dashboard:espetaculo_mapa_assentos',
                pk=pk
            )

        lista_assentos = dados.get('assentos')

        if not isinstance(lista_assentos, list) or not lista_assentos:
            messages.error(
                request,
                'O JSON precisa conter uma lista não vazia na chave "assentos".'
            )
            return redirect(
                'admin_dashboard:espetaculo_mapa_assentos',
                pk=pk
            )

        dados_mapa = dados.get('mapa', {})

        if not isinstance(dados_mapa, dict):
            messages.error(
                request,
                'A chave "mapa" precisa ser um objeto JSON.'
            )
            return redirect(
                'admin_dashboard:espetaculo_mapa_assentos',
                pk=pk
            )

        try:
            largura_original = int(
                dados_mapa.get(
                    'largura_original',
                    mapa.largura_original if mapa else 1600
                )
            )

            altura_original = int(
                dados_mapa.get(
                    'altura_original',
                    mapa.altura_original if mapa else 1200
                )
            )
        except (TypeError, ValueError):
            messages.error(
                request,
                'Os campos mapa.largura_original e '
                'mapa.altura_original precisam ser números inteiros.'
            )
            return redirect(
                'admin_dashboard:espetaculo_mapa_assentos',
                pk=pk
            )

        if largura_original <= 0 or altura_original <= 0:
            messages.error(
                request,
                'A largura e a altura originais precisam ser maiores que zero.'
            )
            return redirect(
                'admin_dashboard:espetaculo_mapa_assentos',
                pk=pk
            )

        dados_validados = []
        identificadores_vistos = set()
        erros = []

        for indice, item in enumerate(lista_assentos, start=1):
            if not isinstance(item, dict):
                erros.append(
                    f'Item {indice}: precisa ser um objeto JSON.'
                )
                continue

            identificador = str(
                item.get('id', '')
            ).strip()

            if not identificador:
                erros.append(
                    f'Item {indice}: campo "id" não informado.'
                )
                continue

            if identificador in identificadores_vistos:
                erros.append(
                    f'Assento "{identificador}": ID duplicado no JSON.'
                )
                continue

            identificadores_vistos.add(identificador)

            fileira = str(
                item.get(
                    'fileira',
                    identificador[:1]
                )
            ).strip()

            setor = str(
                item.get(
                    'setor',
                    ''
                )
            ).strip()

            if not fileira:
                erros.append(
                    f'Assento "{identificador}": fileira não informada.'
                )
                continue

            try:
                numero = int(
                    item.get('numero')
                )
            except (TypeError, ValueError):
                erros.append(
                    f'Assento "{identificador}": número inválido.'
                )
                continue

            if numero < 0:
                erros.append(
                    f'Assento "{identificador}": número não pode ser negativo.'
                )
                continue

            try:
                x_pct = Decimal(
                    str(item.get('x_pct'))
                )

                y_pct = Decimal(
                    str(item.get('y_pct'))
                )
            except (
                InvalidOperation,
                TypeError,
                ValueError
            ):
                erros.append(
                    f'Assento "{identificador}": '
                    'x_pct/y_pct inválidos.'
                )
                continue

            if not (
                Decimal('0')
                <= x_pct
                <= Decimal('100')
            ):
                erros.append(
                    f'Assento "{identificador}": '
                    'x_pct precisa estar entre 0 e 100.'
                )
                continue

            if not (
                Decimal('0')
                <= y_pct
                <= Decimal('100')
            ):
                erros.append(
                    f'Assento "{identificador}": '
                    'y_pct precisa estar entre 0 e 100.'
                )
                continue

            dados_validados.append({
                'identificador': identificador,
                'fileira': fileira,
                'numero': numero,
                'setor': setor,
                'x_pct': x_pct,
                'y_pct': y_pct,
            })

        if erros:
            mensagens = '\n'.join(
                erros[:10]
            )

            if len(erros) > 10:
                mensagens += (
                    f'\nE mais {len(erros) - 10} erro(s).'
                )

            messages.error(
                request,
                'O JSON possui erros e não foi importado:\n'
                f'{mensagens}'
            )

            return redirect(
                'admin_dashboard:espetaculo_mapa_assentos',
                pk=pk
            )

        try:
            with transaction.atomic():
                if mapa is None:
                    mapa = MapaAssentos.objects.create(
                        evento=espetaculo,
                        imagem_mapa=imagem_mapa,
                        largura_original=largura_original,
                        altura_original=altura_original,
                    )
                else:
                    if imagem_mapa:
                        mapa.imagem_mapa = imagem_mapa

                    mapa.largura_original = largura_original
                    mapa.altura_original = altura_original
                    mapa.save()

                assentos_existentes = {
                    assento.identificador: assento
                    for assento in mapa.assentos.all()
                }

                ids_importados = {
                    item['identificador']
                    for item in dados_validados
                }

                para_criar = []
                para_atualizar = []

                criados = 0
                atualizados = 0
                preservados = 0

                for item in dados_validados:
                    identificador = item['identificador']

                    assento_existente = (
                        assentos_existentes.get(
                            identificador
                        )
                    )

                    if assento_existente:
                        if (
                            manter_vendidos
                            and assento_existente.status in (
                                'vendido',
                                'bloqueado_manual',
                            )
                        ):
                            preservados += 1
                            continue

                        assento_existente.fileira = item['fileira']
                        assento_existente.numero = item['numero']
                        assento_existente.setor = item['setor']
                        assento_existente.x_pct = item['x_pct']
                        assento_existente.y_pct = item['y_pct']

                        para_atualizar.append(
                            assento_existente
                        )

                        atualizados += 1

                    else:
                        para_criar.append(
                            Assento(
                                mapa=mapa,
                                identificador=identificador,
                                fileira=item['fileira'],
                                numero=item['numero'],
                                setor=item['setor'],
                                x_pct=item['x_pct'],
                                y_pct=item['y_pct'],
                                status='disponivel',
                            )
                        )

                        criados += 1

                if para_criar:
                    Assento.objects.bulk_create(
                        para_criar,
                        batch_size=500
                    )

                if para_atualizar:
                    Assento.objects.bulk_update(
                        para_atualizar,
                        fields=[
                            'fileira',
                            'numero',
                            'setor',
                            'x_pct',
                            'y_pct',
                        ],
                        batch_size=500
                    )

                assentos_orfaos = (
                    mapa.assentos.exclude(
                        identificador__in=ids_importados
                    )
                )

                removidos = 0

                for assento_orfao in assentos_orfaos:
                    if (
                        manter_vendidos
                        and assento_orfao.status in (
                            'vendido',
                            'bloqueado_manual',
                        )
                    ):
                        preservados += 1
                        continue

                    assento_orfao.delete()
                    removidos += 1

        except Exception as erro:
            import traceback

            traceback.print_exc()

            messages.error(
                request,
                f'Erro ao salvar o mapa de assentos: {erro}'
            )

            return redirect(
                'admin_dashboard:espetaculo_mapa_assentos',
                pk=pk
            )

        resumo = (
            f'{criados} criado(s), '
            f'{atualizados} atualizado(s), '
            f'{removidos} removido(s).'
        )

        if preservados:
            resumo += (
                f' {preservados} vendido(s)/bloqueado(s) preservado(s).'
            )

        messages.success(
            request,
            f'Mapa importado com sucesso: {resumo}'
        )

        return redirect(
            'admin_dashboard:espetaculo_mapa_assentos',
            pk=pk
        )

    context = {
        'espetaculo': espetaculo,
        'mapa': mapa,
        'assentos': (
            mapa.assentos.all()
            if mapa
            else []
        ),
    }

    return render(
        request,
        'admin_dashboard/espetaculos/mapa_assentos.html',
        context
    )

@login_required
def espetaculo_assentos_gerenciar(request, pk):
    """Exibir e gerenciar visualmente os assentos de um evento."""

    if not request.user.is_staff:
        return redirect('home')

    from django.contrib import messages
    from django.shortcuts import get_object_or_404, redirect, render
    from espetaculo.models import Espetaculo, MapaAssentos

    espetaculo = get_object_or_404(
        Espetaculo,
        pk=pk
    )

    mapa = (
        MapaAssentos.objects
        .filter(evento=espetaculo)
        .prefetch_related('assentos')
        .first()
    )

    if mapa is None:
        messages.warning(
            request,
            'Este evento ainda não possui um mapa de assentos importado.'
        )

        return redirect(
            'admin_dashboard:espetaculo_mapa_assentos',
            pk=pk
        )

    # Limpa reservas temporárias já expiradas (15 min) sempre que o
    # admin abre esta página — reforço importante porque, diferente do
    # mapa público, esta página do admin é visitada mesmo quando as
    # vendas estão fechadas (venda_aberta=False), garantindo que a
    # limpeza automática continue acontecendo mesmo nessas horas.
    from espetaculo.views import liberar_assentos_expirados

    liberar_assentos_expirados(mapa)

    assentos = list(
        mapa.assentos.all().order_by(
            'fileira',
            'numero'
        )
    )

    print(
        f'[MAPA ASSENTOS] evento={espetaculo.pk} '
        f'mapa={mapa.pk} total={len(assentos)}'
    )

    context = {
        'espetaculo': espetaculo,
        'mapa': mapa,
        'assentos': assentos,
        'total_assentos': len(assentos),
    }

    return render(
        request,
        'admin_dashboard/espetaculos/assentos_gerenciar.html',
        context
    )


@login_required
def espetaculo_assento_acao(request, pk, assento_id):
    """
    Bloqueia, libera reservas temporárias, libera bloqueios manuais
    ou cancela pedido de assento vendido.
    """
    if not request.user.is_staff:
        return redirect('home')

    espetaculo = get_object_or_404(Espetaculo, pk=pk)
    assento = get_object_or_404(
        Assento.objects.select_related('mapa__evento'),
        pk=assento_id,
        mapa__evento=espetaculo,
    )

    if request.method != 'POST':
        return redirect('admin_dashboard:espetaculo_assentos_gerenciar', pk=pk)

    acao = request.POST.get('acao', '')
    motivo = request.POST.get('motivo', '').strip()

    if acao == 'bloquear':
        if assento.status != 'disponivel':
            messages.error(request, f'O assento {assento.identificador} não está disponível.')
        else:
            assento.bloquear_manualmente(motivo=motivo)
            messages.success(request, f'Assento {assento.identificador} bloqueado manualmente.')

    elif acao == 'liberar':
        status_liberaveis = ['bloqueado_manual', 'reservado_temporario']
        if assento.status not in status_liberaveis:
            messages.error(
                request,
                f'O assento {assento.identificador} não pode ser liberado porque está com status "{assento.status}". '
                'Assentos vendidos devem ser liberados cancelando o pedido correspondente.'
            )
        else:
            assento.liberar()
            messages.success(request, f'Assento {assento.identificador} liberado e disponível novamente.')

    elif acao == 'cancelar_pedido':
        # Encontrar o ingresso e pedido associados
        ingresso = IngressoEvento.objects.filter(
            assento=assento,
            pedido__status__in=['pago', 'pendente'],
        ).first()

        if not ingresso:
            messages.error(request, f'Não foi possível encontrar o pedido associado ao assento {assento.identificador}.')
        else:
            pedido = ingresso.pedido
            pedido.cancelar_e_liberar_assentos()
            messages.success(
                request,
                f'Pedido #{pedido.id} cancelado. O assento {assento.identificador} foi liberado.'
            )
    else:
        messages.error(request, 'Ação de assento inválida.')

    return redirect('admin_dashboard:espetaculo_assentos_gerenciar', pk=pk)


@login_required
@require_POST
def espetaculo_assentos_reservar_venda(request, pk):
    """
    Chamada pelo mapa interno do admin quando um ou mais assentos são
    marcados para "Vender". Trava esses assentos imediatamente por 15
    minutos — o MESMO mecanismo (select_for_update + status
    'reservado_temporario') já usado no site público, para que ninguém
    mais (nem o site, nem outra pessoa do admin) consiga pegar esse
    mesmo assento enquanto esta venda está sendo preenchida.

    A reserva fica marcada com um "token" próprio (não um pedido, já que
    o pedido ainda não existe nesse momento) guardado na sessão do
    admin; a tela de gerar ingresso manual usa esse token para saber
    quais assentos já estão reservados para ela.

    Se o admin abandonar o processo (fechar a aba, não finalizar), os
    15 minutos expiram sozinhos e o assento volta a ficar disponível,
    do mesmo jeito que já acontece com reservas do site público.
    """
    if not request.user.is_staff:
        return JsonResponse({'ok': False, 'erro': 'Acesso negado.'}, status=403)

    import uuid

    from django.db import transaction

    espetaculo = get_object_or_404(Espetaculo, pk=pk)

    assentos_ids_raw = request.POST.getlist('assento_id')

    try:
        assentos_ids = sorted({int(valor) for valor in assentos_ids_raw})
    except (TypeError, ValueError):
        return JsonResponse({'ok': False, 'erro': 'Assento inválido.'}, status=400)

    if not assentos_ids:
        return JsonResponse(
            {'ok': False, 'erro': 'Nenhum assento selecionado.'},
            status=400,
        )

    token = f'venda_admin:{request.user.id}:{uuid.uuid4().hex[:10]}'

    with transaction.atomic():
        assentos = list(
            Assento.objects.select_for_update().filter(
                id__in=assentos_ids,
                mapa__evento=espetaculo,
            )
        )

        if len(assentos) != len(assentos_ids):
            return JsonResponse(
                {
                    'ok': False,
                    'erro': 'Um ou mais assentos não foram encontrados.',
                },
                status=404,
            )

        indisponiveis = [
            a.identificador for a in assentos if a.status != 'disponivel'
        ]

        if indisponiveis:
            return JsonResponse(
                {
                    'ok': False,
                    'erro': (
                        'Os seguintes assentos não estão mais '
                        'disponíveis: ' + ', '.join(indisponiveis)
                    ),
                },
                status=409,
            )

        agora = timezone.now()

        for assento in assentos:
            assento.status = 'reservado_temporario'
            assento.reservado_em = agora
            assento.reservado_por_sessao = token
            assento.save(
                update_fields=[
                    'status',
                    'reservado_em',
                    'reservado_por_sessao',
                    'atualizado_em',
                ],
            )

    request.session[f'venda_manual_evento_{pk}_token'] = token
    request.session[f'venda_manual_evento_{pk}_assentos_ids'] = assentos_ids
    request.session.modified = True

    return JsonResponse({
        'ok': True,
        'redirect_url': reverse(
            'admin_dashboard:espetaculo_gerar_ingresso_manual',
            args=[pk],
        ),
    })


@login_required
@require_POST
def espetaculo_assentos_cancelar_reserva_venda(request, pk):
    """
    Libera de volta (antes dos 15 minutos) os assentos que o admin
    tinha travado para uma venda manual, mas decidiu não continuar —
    por exemplo, ao clicar em "Cancelar" na tela de gerar ingresso.
    """
    if not request.user.is_staff:
        return redirect('home')

    token = request.session.get(f'venda_manual_evento_{pk}_token')
    assentos_ids = request.session.get(
        f'venda_manual_evento_{pk}_assentos_ids', [],
    )

    if token and assentos_ids:
        assentos = Assento.objects.filter(
            id__in=assentos_ids,
            mapa__evento_id=pk,
            status='reservado_temporario',
            reservado_por_sessao=token,
        )

        for assento in assentos:
            assento.liberar()

        messages.success(
            request,
            'Reserva cancelada: os assentos foram liberados.',
        )

    request.session.pop(f'venda_manual_evento_{pk}_token', None)
    request.session.pop(f'venda_manual_evento_{pk}_assentos_ids', None)
    request.session.modified = True

    return redirect('admin_dashboard:espetaculo_assentos_gerenciar', pk=pk)


@login_required
@require_POST
def pedido_ingresso_cancelar(request, pedido_id):
    """
    Cancela um pedido de ingresso, cancela os ingressos
    vinculados e libera os assentos numerados associados.
    Uso: testes em produção e cancelamentos administrativos.
    """
    if not request.user.is_staff:
        return redirect('home')

    from espetaculo.models import PedidoIngressoEvento

    pedido = get_object_or_404(
        PedidoIngressoEvento,
        pk=pedido_id,
    )

    if pedido.status == 'cancelado':
        messages.warning(
            request,
            f'O pedido #{pedido.id} já está cancelado.',
        )
        return redirect(
            'admin_dashboard:espetaculo_assentos_gerenciar',
            pk=pedido.evento_id,
        )

    pedido.cancelar_e_liberar_assentos()

    messages.success(
        request,
        (
            f'Pedido #{pedido.id} cancelado. '
            'Os assentos vinculados foram liberados e '
            'já podem ser vendidos novamente.'
        ),
    )

    return redirect(
        'admin_dashboard:espetaculo_assentos_gerenciar',
        pk=pedido.evento_id,
    )

@login_required
def espetaculo_gerar_ingresso_manual(request, pk):
    """
    Gera um ingresso manualmente pelo admin, para quando a pessoa não
    conseguiu comprar pelo site (sem login, dificuldade com o site, etc.).

    Não passa pelo Asaas: o pedido já nasce como 'pago'.

    IMPORTANTE: quantidade_gratuita do pedido continua sempre 0 aqui, e o
    campo `gratuito` do IngressoEvento também não é usado para cortesias
    manuais — quem controla a gratuidade de fato é o modelo
    IngressoGratuitoAluna (aluna + evento, único). Quando a cortesia é
    vinculada a uma aluna específica no formulário, criamos esse registro
    aqui; assim, se a responsável dessa aluna tentar comprar (ou pegar a
    gratuidade) pelo site depois, o sistema já vai saber que a gratuidade
    daquela aluna, para este dia, já foi usada.
    """
    if not request.user.is_staff:
        return redirect('home')

    from decimal import Decimal, InvalidOperation

    from django.contrib import messages
    from django.db import IntegrityError, transaction
    from django.shortcuts import get_object_or_404, redirect, render
    from django.utils import timezone

    from espetaculo.models import (
        Assento,
        Espetaculo,
        IngressoGratuitoAluna,
        MapaAssentos,
        ParticipacaoEspetaculo,
        PedidoIngressoEvento,
    )
    from espetaculo.views import gerar_ingressos_do_pedido
    from usuarios.models import Aluna

    espetaculo = get_object_or_404(Espetaculo, pk=pk)

    # Se o admin veio do mapa interno e já travou assento(s) para esta
    # venda (via espetaculo_assentos_reservar_venda), recupera esse
    # token/ids da sessão — eles entram na lista de assentos
    # selecionáveis (mesmo estando 'reservado_temporario', porque essa
    # reserva específica é desta venda) e vêm pré-marcados no formulário.
    token_venda_mapa = request.session.get(
        f'venda_manual_evento_{pk}_token'
    )
    assentos_pre_selecionados_ids = request.session.get(
        f'venda_manual_evento_{pk}_assentos_ids', [],
    )

    mapa = None
    assentos_selecionaveis = []

    if espetaculo.venda_com_assentos_numerados:
        mapa = (
            MapaAssentos.objects
            .filter(evento=espetaculo)
            .prefetch_related('assentos')
            .first()
        )

        if mapa:
            filtro = models.Q(status__in=['disponivel', 'bloqueado_manual'])

            if token_venda_mapa and assentos_pre_selecionados_ids:
                filtro |= models.Q(
                    id__in=assentos_pre_selecionados_ids,
                    status='reservado_temporario',
                    reservado_por_sessao=token_venda_mapa,
                )

            assentos_selecionaveis = list(
                mapa.assentos.filter(filtro)
                .distinct()
                .order_by('fileira', 'numero')
            )

    # Alunas que participam deste espetáculo — TODAS, independente de já
    # terem usado a gratuidade ou não (quem decide isso agora é a tela,
    # mostrando o status de cada uma; antes, quem já tinha usado nem
    # aparecia na lista).
    alunas_participantes = (
        Aluna.objects
        .filter(
            ativa=True,
            participacoes_espetaculo__espetaculo=espetaculo,
            participacoes_espetaculo__vai_dancar=True,
        )
        .prefetch_related('turmas')
        .distinct()
        .order_by('nome')
    )

    alunas_com_gratuidade_ja_usada = set(
        IngressoGratuitoAluna.objects
        .filter(evento=espetaculo, aluna__in=alunas_participantes)
        .values_list('aluna_id', flat=True)
    )

    # Alunas cuja gratuidade foi removida manualmente pelo admin (tela de
    # participações), mesmo sem terem de fato usado o ingresso grátis.
    alunas_com_gratuidade_removida_manualmente = set(
        ParticipacaoEspetaculo.objects
        .filter(
            espetaculo=espetaculo,
            aluna__in=alunas_participantes,
            ainda_tem_gratuidade=False,
        )
        .values_list('aluna_id', flat=True)
    )

    turmas_com_alunas = {}
    for aluna in alunas_participantes:
        aluna.tem_gratuidade_disponivel = (
            aluna.id not in alunas_com_gratuidade_ja_usada
            and aluna.id not in alunas_com_gratuidade_removida_manualmente
        )

        turmas_da_aluna = list(aluna.turmas.all()) or [None]
        for turma in turmas_da_aluna:
            nome_turma = turma.nome if turma else 'Sem turma definida'
            turmas_com_alunas.setdefault(nome_turma, []).append(aluna)

    turmas_com_alunas = dict(sorted(turmas_com_alunas.items()))

    # Mesma informação, em formato simples para o JavaScript montar o
    # dropdown turma -> aluna e mostrar o status de gratuidade na hora,
    # sem precisar de outra consulta ao servidor.
    dados_turmas_alunas_json = {
        turma_nome: [
            {
                'id': aluna.id,
                'nome': aluna.nome,
                'tem_gratuidade': aluna.tem_gratuidade_disponivel,
            }
            for aluna in alunas
        ]
        for turma_nome, alunas in turmas_com_alunas.items()
    }

    if request.method == 'POST':
        nome_completo = request.POST.get('nome_completo', '').strip()
        whatsapp = request.POST.get('whatsapp', '').strip()
        email = request.POST.get('email', '').strip()
        cpf = request.POST.get('cpf', '').strip()
        tipo_registro = request.POST.get('tipo_registro', '')  # 'pago_manual' ou 'cortesia'
        aluna_gratuidade_id = request.POST.get('aluna_gratuidade_id', '').strip()

        # CORREÇÃO: busca a aluna selecionada ANTES de checar nome/
        # WhatsApp, porque agora isso decide se eles são obrigatórios ou
        # não. Essa é "a aluna da venda" para fins de nome/contexto —
        # repare que isso é independente de ela virar (ou não) uma
        # gratuidade vinculada (isso só acontece mais abaixo, e só se
        # tipo_registro for 'cortesia').
        aluna_selecionada = None

        if aluna_gratuidade_id:
            try:
                aluna_selecionada = Aluna.objects.get(
                    pk=int(aluna_gratuidade_id),
                )
            except (Aluna.DoesNotExist, TypeError, ValueError):
                messages.error(
                    request,
                    'Aluna selecionada é inválida.',
                )
                return redirect(
                    'admin_dashboard:espetaculo_gerar_ingresso_manual', pk=pk
                )

        # CORREÇÃO: nome e WhatsApp só são obrigatórios quando a venda
        # não está vinculada a nenhuma aluna.
        if not aluna_selecionada and (not nome_completo or not whatsapp):
            messages.error(request, 'Preencha nome completo e WhatsApp.')
            return redirect(
                'admin_dashboard:espetaculo_gerar_ingresso_manual', pk=pk
            )

        # CORREÇÃO: se tem aluna vinculada e os campos vieram em branco,
        # preenche automaticamente com o nome dela (e um traço no
        # WhatsApp, já que o campo não aceita vazio no banco).
        if aluna_selecionada and not nome_completo:
            nome_completo = aluna_selecionada.nome

        if aluna_selecionada and not whatsapp:
            whatsapp = '-'

        # CORREÇÃO: preenche o e-mail automaticamente com o da
        # responsável da aluna (ou o dela mesma, se a aluna tiver login
        # próprio) — é esse e-mail que a página "Meus Ingressos" usa
        # para encontrar os ingressos da pessoa, então sem isso o
        # ingresso fica gerado mas invisível pra ela no site.
        if aluna_selecionada and not email:
            if aluna_selecionada.responsavel_id and aluna_selecionada.responsavel.email:
                email = aluna_selecionada.responsavel.email
            elif aluna_selecionada.usuario_id and aluna_selecionada.usuario.email:
                email = aluna_selecionada.usuario.email

        if tipo_registro not in ('pago_manual', 'cortesia'):
            messages.error(request, 'Selecione o tipo de registro do ingresso.')
            return redirect(
                'admin_dashboard:espetaculo_gerar_ingresso_manual', pk=pk
            )

        assentos_ids_selecionados = []
        quantidade = 0

        if espetaculo.venda_com_assentos_numerados:
            assentos_ids_raw = request.POST.getlist('assento_id')

            try:
                assentos_ids_selecionados = [
                    int(valor) for valor in assentos_ids_raw
                ]
            except (TypeError, ValueError):
                messages.error(request, 'Assento inválido selecionado.')
                return redirect(
                    'admin_dashboard:espetaculo_gerar_ingresso_manual', pk=pk
                )

            if not assentos_ids_selecionados:
                messages.error(request, 'Selecione pelo menos um assento.')
                return redirect(
                    'admin_dashboard:espetaculo_gerar_ingresso_manual', pk=pk
                )

            quantidade = len(assentos_ids_selecionados)
        else:
            try:
                quantidade = int(request.POST.get('quantidade', '1'))
            except (TypeError, ValueError):
                quantidade = 1

            if quantidade < 1:
                quantidade = 1

        if tipo_registro == 'cortesia':
            valor_unitario = Decimal('0.00')
        else:
            valor_unitario_raw = request.POST.get('valor_unitario', '').strip()

            try:
                valor_unitario = (
                    Decimal(valor_unitario_raw)
                    if valor_unitario_raw
                    else (espetaculo.preco_ingresso or Decimal('0.00'))
                )
            except InvalidOperation:
                messages.error(request, 'Valor unitário inválido.')
                return redirect(
                    'admin_dashboard:espetaculo_gerar_ingresso_manual', pk=pk
                )

            if valor_unitario < Decimal('0.00'):
                messages.error(request, 'O valor unitário não pode ser negativo.')
                return redirect(
                    'admin_dashboard:espetaculo_gerar_ingresso_manual', pk=pk
                )

        # A gratuidade só é efetivamente vinculada (e bloqueada) quando o
        # registro é cortesia. Selecionar a aluna numa venda "já pagou"
        # serve só para preencher o nome/contexto, sem mexer na
        # gratuidade dela (ex: ingresso extra pago, não o grátis dela).
        aluna_gratuidade = (
            aluna_selecionada if tipo_registro == 'cortesia' else None
        )

        valor_total = valor_unitario * quantidade
        pedido = None

        try:
            with transaction.atomic():
                assentos_ids_confirmados = []

                if espetaculo.venda_com_assentos_numerados:
                    assentos_trava = list(
                        Assento.objects.select_for_update().filter(
                            id__in=assentos_ids_selecionados,
                            mapa__evento=espetaculo,
                        )
                    )

                    if len(assentos_trava) != len(assentos_ids_selecionados):
                        raise ValueError(
                            'Um ou mais assentos selecionados não existem mais.'
                        )

                    for assento in assentos_trava:
                        e_desta_venda_travada = (
                            assento.status == 'reservado_temporario'
                            and token_venda_mapa is not None
                            and assento.reservado_por_sessao == token_venda_mapa
                        )

                        if (
                            assento.status not in ('disponivel', 'bloqueado_manual')
                            and not e_desta_venda_travada
                        ):
                            raise ValueError(
                                f'O assento {assento.identificador} não está mais '
                                f'disponível (status atual: '
                                f'{assento.get_status_display()}). Atualize a '
                                'página e tente novamente.'
                            )

                    assentos_ids_confirmados = [
                        assento.id for assento in assentos_trava
                    ]

                pedido = PedidoIngressoEvento.objects.create(
                    evento=espetaculo,
                    nome_completo=nome_completo,
                    email=email,
                    whatsapp=whatsapp,
                    cpf=cpf,
                    quantidade=quantidade,
                    quantidade_gratuita=0,
                    assentos_ids=assentos_ids_confirmados,
                    valor_unitario=valor_unitario,
                    valor_total=valor_total,
                    status='pago',
                    # CORREÇÃO: guarda o vínculo com a aluna sempre que
                    # selecionada, independente de ser cortesia ou pago —
                    # antes, só ficava salvo (via IngressoGratuitoAluna)
                    # quando era cortesia, perdendo essa informação para
                    # vendas pagas vinculadas a uma aluna.
                    aluna_vinculada=aluna_selecionada,
                )

                pedido.data_pagamento = timezone.now()
                pedido.external_reference = (
                    f'ingresso_manual_{tipo_registro}_admin:{pedido.id}'
                )
                pedido.save(
                    update_fields=[
                        'data_pagamento',
                        'external_reference',
                        'atualizado_em',
                    ]
                )

                if aluna_gratuidade is not None:
                    try:
                        IngressoGratuitoAluna.objects.create(
                            aluna=aluna_gratuidade,
                            evento=espetaculo,
                            pedido=pedido,
                        )
                    except IntegrityError:
                        raise ValueError(
                            f'{aluna_gratuidade.nome} já teve a '
                            'gratuidade deste dia utilizada (pelo site '
                            'ou por outro ingresso manual). Gere este '
                            'ingresso como "Já pagou" ou desmarque a '
                            'vinculação com a aluna.'
                        )

                gerar_ingressos_do_pedido(
                    pedido,
                    assentos_ids=assentos_ids_confirmados,
                    quantidade_gratuita=0,
                )

        except ValueError as erro:
            messages.error(request, str(erro))
            return redirect(
                'admin_dashboard:espetaculo_gerar_ingresso_manual', pk=pk
            )
        except Exception as erro:
            import traceback
            traceback.print_exc()
            messages.error(request, f'Erro ao gerar ingresso: {erro}')
            return redirect(
                'admin_dashboard:espetaculo_gerar_ingresso_manual', pk=pk
            )

        request.session.pop(f'venda_manual_evento_{pk}_token', None)
        request.session.pop(f'venda_manual_evento_{pk}_assentos_ids', None)
        request.session.modified = True

        messages.success(
            request,
            f'Ingresso gerado com sucesso para {nome_completo} '
            f'({quantidade} unidade(s)). Pedido #{pedido.id}.'
        )

        if espetaculo.venda_com_assentos_numerados:
            return redirect('admin_dashboard:espetaculo_assentos_gerenciar', pk=pk)

        return redirect('admin_dashboard:espetaculo_gerar_ingresso_manual', pk=pk)

    context = {
        'espetaculo': espetaculo,
        'mapa': mapa,
        'assentos_selecionaveis': assentos_selecionaveis,
        'turmas_com_alunas': turmas_com_alunas,
        'assentos_pre_selecionados_ids': assentos_pre_selecionados_ids,
        'venda_via_mapa': bool(token_venda_mapa),
        'dados_turmas_alunas_json': dados_turmas_alunas_json,
    }

    return render(
        request,
        'admin_dashboard/espetaculos/gerar_ingresso_manual.html',
        context,
    )


def espetaculo_patrocinadores(request, pk):
    """
    Gerencia as logos de patrocinadores/apoiadores exibidas no site.

    Acessada a partir da tela de edição de um espetáculo específico, mas
    a lista de patrocinadores é COMPARTILHADA entre todos os espetáculos
    (não é um cadastro por dia) — assim, o mesmo patrocinador aparece
    automaticamente nos dois dias do evento, sem precisar cadastrar duas
    vezes. O parâmetro `pk` serve apenas para saber para onde voltar.

    Cada logo tem um nível (rodapé / destaque médio / destaque máximo,
    que define o TAMANHO/destaque visual dela) e dois interruptores
    independentes que definem ONDE ela aparece: na listagem pública de
    espetáculos e/ou no mapa de assentos. Pode haver quantas logos forem
    necessárias em cada nível.
    """
    if not request.user.is_staff:
        return redirect('home')

    from espetaculo.models import Espetaculo, Patrocinador

    espetaculo = get_object_or_404(Espetaculo, pk=pk)

    if request.method == 'POST':
        acao = request.POST.get('acao', 'adicionar')

        if acao == 'adicionar':
            nivel = request.POST.get('nivel', '')
            logo = request.FILES.get('logo')

            if nivel not in dict(Patrocinador.NIVEL_CHOICES):
                messages.error(request, 'Selecione um nível de destaque válido.')
            elif not logo:
                messages.error(request, 'Selecione uma imagem para a logo.')
            else:
                maior_ordem = (
                    Patrocinador.objects
                    .filter(nivel=nivel)
                    .order_by('-ordem')
                    .values_list('ordem', flat=True)
                    .first()
                ) or 0

                Patrocinador.objects.create(
                    nome=request.POST.get('nome', '').strip(),
                    logo=logo,
                    nivel=nivel,
                    site_url=request.POST.get('site_url', '').strip(),
                    exibir_na_listagem=bool(
                        request.POST.get('exibir_na_listagem')
                    ),
                    exibir_no_mapa_assentos=bool(
                        request.POST.get('exibir_no_mapa_assentos')
                    ),
                    ordem=maior_ordem + 1,
                )
                messages.success(
                    request,
                    'Logo adicionada com sucesso.',
                )

        elif acao == 'editar':
            patrocinador = get_object_or_404(
                Patrocinador,
                pk=request.POST.get('patrocinador_id'),
            )

            patrocinador.nome = request.POST.get('nome', '').strip()
            patrocinador.site_url = request.POST.get('site_url', '').strip()
            patrocinador.exibir_na_listagem = bool(
                request.POST.get('exibir_na_listagem')
            )
            patrocinador.exibir_no_mapa_assentos = bool(
                request.POST.get('exibir_no_mapa_assentos')
            )

            nova_logo = request.FILES.get('logo')
            if nova_logo:
                if patrocinador.logo:
                    patrocinador.logo.delete(save=False)
                patrocinador.logo = nova_logo

            patrocinador.save()
            messages.success(request, 'Logo atualizada.')

        elif acao == 'toggle_ativo':
            patrocinador = get_object_or_404(
                Patrocinador,
                pk=request.POST.get('patrocinador_id'),
            )
            patrocinador.ativo = not patrocinador.ativo
            patrocinador.save(update_fields=['ativo'])
            messages.success(
                request,
                'Logo "{}" agora está {}.'.format(
                    patrocinador,
                    'ativa' if patrocinador.ativo else 'inativa (oculta do site)',
                ),
            )

        elif acao == 'excluir':
            patrocinador = get_object_or_404(
                Patrocinador,
                pk=request.POST.get('patrocinador_id'),
            )
            if patrocinador.logo:
                patrocinador.logo.delete(save=False)
            patrocinador.delete()
            messages.success(request, 'Logo removida.')

        return redirect(
            'admin_dashboard:espetaculo_patrocinadores',
            pk=pk,
        )

    NIVEL_DESCRICOES = {
        Patrocinador.NIVEL_RODAPE: (
            'Logo pequena, exibida em faixa no rodapé do mapa de assentos.'
        ),
        Patrocinador.NIVEL_MEDIO: (
            'Logo em tamanho médio, com mais destaque que o rodapé.'
        ),
        Patrocinador.NIVEL_MAXIMO: (
            'Logo em tamanho máximo — maior destaque disponível.'
        ),
    }

    niveis_com_patrocinadores = [
        {
            'valor': nivel_valor,
            'label': nivel_label,
            'descricao': NIVEL_DESCRICOES.get(nivel_valor, ''),
            'itens': Patrocinador.objects.filter(
                nivel=nivel_valor,
            ).order_by('ordem', 'id'),
        }
        for nivel_valor, nivel_label in Patrocinador.NIVEL_CHOICES
    ]

    context = {
        'espetaculo': espetaculo,
        'niveis_com_patrocinadores': niveis_com_patrocinadores,
    }

    return render(
        request,
        'admin_dashboard/espetaculos/patrocinadores.html',
        context,
    )


@login_required
def espetaculo_filmagens(request, pk):
    """
    Cadastra o link da filmagem de UM espetáculo/dia e escolhe quais
    logins podem acessá-lo.

    Cada dia do evento é um registro de Espetáculo, então cada um tem o
    seu próprio link e a sua própria lista de logins.

    Quem aparece para ser marcado: responsáveis (que têm alunas) e
    alunas adultas com login próprio. Quem já estava marcado continua
    aparecendo mesmo que tenha deixado de se encaixar nisso, para poder
    ser desmarcado.
    """
    if not request.user.is_staff:
        return redirect('home')

    from django.contrib.auth import get_user_model
    from django.core.exceptions import ValidationError
    from django.core.validators import URLValidator

    User = get_user_model()
    espetaculo = get_object_or_404(Espetaculo, pk=pk)

    link_valor = espetaculo.link_filmagem
    selecionados_ids = set(
        espetaculo.usuarios_filmagem.values_list('pk', flat=True)
    )

    if request.method == 'POST':
        link = (request.POST.get('link_filmagem') or '').strip()

        ids_enviados = set()
        for valor in request.POST.getlist('usuarios'):
            try:
                ids_enviados.add(int(valor))
            except (TypeError, ValueError):
                continue

        erro_link = ''
        if link:
            if len(link) > 500:
                erro_link = 'O link é grande demais (máximo de 500 caracteres).'
            else:
                try:
                    URLValidator(schemes=['http', 'https'])(link)
                except ValidationError:
                    erro_link = (
                        'O link informado não é válido. Use o endereço '
                        'completo, começando com https://'
                    )

        if erro_link:
            # Não perde o que foi digitado/marcado: mostra a tela de novo.
            messages.error(request, erro_link)
            link_valor = link
            selecionados_ids = ids_enviados
        else:
            usuarios_validos = User.objects.filter(pk__in=ids_enviados)

            espetaculo.link_filmagem = link
            espetaculo.save(update_fields=['link_filmagem', 'atualizado_em'])
            espetaculo.usuarios_filmagem.set(usuarios_validos)

            total = usuarios_validos.count()
            if not link:
                messages.warning(
                    request,
                    'Salvo, mas sem link: ninguém verá a filmagem até você '
                    'informar o link.',
                )
            else:
                messages.success(
                    request,
                    f'Filmagem salva. {total} login(s) com acesso.',
                )
            return redirect('admin_dashboard:espetaculo_filmagens', pk=pk)

    candidatos = (
        User.objects.filter(
            Q(is_active=True, alunas__isnull=False)
            | Q(is_active=True, aluna_vinculada__isnull=False)
            | Q(pk__in=selecionados_ids)
        )
        .distinct()
        .select_related('aluna_vinculada')
        .prefetch_related('alunas')
        .order_by('first_name', 'last_name', 'username')
    )

    usuarios = []
    for usuario in candidatos:
        nomes_alunas = [aluna.nome for aluna in usuario.alunas.all()]
        aluna_propria = getattr(usuario, 'aluna_vinculada', None)

        if aluna_propria and aluna_propria.nome not in nomes_alunas:
            nomes_alunas.append(aluna_propria.nome)

        if usuario.alunas.all() and aluna_propria:
            tipo = 'Responsável e aluna'
        elif aluna_propria:
            tipo = 'Aluna adulta'
        elif nomes_alunas:
            tipo = 'Responsável'
        else:
            tipo = 'Sem aluna vinculada'

        nome = usuario.get_full_name() or usuario.username
        alunas_texto = ', '.join(nomes_alunas)

        usuarios.append({
            'id': usuario.pk,
            'nome': nome,
            'username': usuario.username,
            'email': usuario.email,
            'tipo': tipo,
            'alunas': alunas_texto,
            'marcado': usuario.pk in selecionados_ids,
            'busca': ' '.join(
                [nome, usuario.username, usuario.email, alunas_texto]
            ).lower(),
        })

    context = {
        'espetaculo': espetaculo,
        'link_filmagem': link_valor,
        'usuarios': usuarios,
        'total_marcados': sum(1 for u in usuarios if u['marcado']),
    }

    return render(
        request,
        'admin_dashboard/espetaculos/filmagens.html',
        context,
    )


def _nome_maquiadora(valor):
    """Normaliza o nome digitado: tira espaços sobrando no começo, no fim e no meio."""
    return ' '.join((valor or '').split())


def _agenda_maquiagem_do_post(request, espetaculo):
    """Agenda indicada em agenda_id (POST), do espetáculo, ou None."""
    try:
        return AgendaMaquiagemTurma.objects.select_related('turma').filter(
            pk=int(request.POST.get('agenda_id')),
            espetaculo=espetaculo,
        ).first()
    except (TypeError, ValueError):
        return None


@login_required
def espetaculo_maquiagens(request, pk):
    if not request.user.is_staff:
        return redirect('home')

    from espetaculo.maquiagem_agenda import (
        ErroAgendamento,
        agendar_aluna,
        formatar_horario,
        gerar_horarios,
        remover_agendamento,
        remover_horario_da_turma,
        sincronizar_horarios_da_turma,
    )

    espetaculo = get_object_or_404(Espetaculo, pk=pk)
    turmas = Turma.objects.all().order_by('nome')

    def voltar(agenda=None):
        url = reverse('admin_dashboard:espetaculo_maquiagens', args=[pk])
        if agenda is not None:
            url = f'{url}?agenda_id={agenda.pk}'
        return redirect(url)

    if request.method == 'POST':
        acao = request.POST.get('acao')

        # Uma turma pode ter VÁRIAS agendas no mesmo espetáculo, uma por
        # maquiadora. "Salvar" com uma maquiadora nova ADICIONA uma agenda;
        # ele nunca troca a maquiadora de uma agenda que já existe (para
        # corrigir um nome, use "Renomear").
        if acao == 'criar_agenda':
            maquiadora = _nome_maquiadora(request.POST.get('maquiadora'))
            turma = None
            try:
                turma = Turma.objects.filter(pk=int(request.POST.get('turma'))).first()
            except (TypeError, ValueError):
                pass

            if not turma or not maquiadora:
                messages.error(request, 'Selecione a turma e informe a maquiadora.')
                return voltar()

            if len(maquiadora) > 120:
                messages.error(request, 'O nome da maquiadora é grande demais (máximo 120 caracteres).')
                return voltar()

            existente = AgendaMaquiagemTurma.objects.filter(
                espetaculo=espetaculo,
                turma=turma,
                maquiadora__iexact=maquiadora,
            ).first()

            if existente:
                if existente.ativo:
                    messages.success(
                        request,
                        f'A turma {turma.nome} já tem uma agenda com {existente.maquiadora}. '
                        f'Nada foi alterado.',
                    )
                else:
                    existente.ativo = True
                    existente.save(update_fields=['ativo', 'atualizado_em'])
                    # Reativada: volta a ter todos os horários da turma.
                    sincronizar_horarios_da_turma(espetaculo, turma)
                    messages.success(
                        request,
                        f'A agenda de {existente.maquiadora} para a turma {turma.nome} '
                        f'estava desativada e foi reativada.',
                    )
                return voltar(existente)

            try:
                agenda = AgendaMaquiagemTurma.objects.create(
                    espetaculo=espetaculo, turma=turma, maquiadora=maquiadora,
                )
            except IntegrityError:
                # Duas pessoas salvando ao mesmo tempo: a outra venceu.
                agenda = AgendaMaquiagemTurma.objects.filter(
                    espetaculo=espetaculo, turma=turma, maquiadora__iexact=maquiadora,
                ).first()
                messages.success(request, 'Essa agenda já existia.')
                return voltar(agenda)

            outras = AgendaMaquiagemTurma.objects.filter(
                espetaculo=espetaculo, turma=turma,
            ).exclude(pk=agenda.pk).count()

            # Os horários são da turma: a maquiadora nova já nasce com todos.
            copiados = sincronizar_horarios_da_turma(espetaculo, turma)

            texto = f'Agenda criada: turma {turma.nome} com {maquiadora}.'
            if outras:
                texto += f' Essa turma agora tem {outras + 1} maquiadoras.'
            if copiados:
                texto += (
                    f' {maquiadora} já recebeu os {copiados} horário(s) '
                    f'que a turma tem.'
                )
            messages.success(request, texto)
            return voltar(agenda)

        if acao == 'renomear_agenda':
            agenda = _agenda_maquiagem_do_post(request, espetaculo)
            if agenda is None:
                messages.error(request, 'Agenda não encontrada.')
                return voltar()

            novo_nome = _nome_maquiadora(request.POST.get('maquiadora'))
            if not novo_nome or len(novo_nome) > 120:
                messages.error(request, 'Informe o nome da maquiadora (até 120 caracteres).')
                return voltar(agenda)

            conflito = AgendaMaquiagemTurma.objects.filter(
                espetaculo=espetaculo,
                turma=agenda.turma,
                maquiadora__iexact=novo_nome,
            ).exclude(pk=agenda.pk).exists()
            if conflito:
                messages.error(
                    request,
                    f'A turma {agenda.turma.nome} já tem outra agenda com o nome {novo_nome}.',
                )
                return voltar(agenda)

            agenda.maquiadora = novo_nome
            agenda.save(update_fields=['maquiadora', 'atualizado_em'])
            messages.success(request, 'Nome da maquiadora atualizado.')
            return voltar(agenda)

        if acao == 'alternar_agenda':
            agenda = _agenda_maquiagem_do_post(request, espetaculo)
            if agenda is None:
                messages.error(request, 'Agenda não encontrada.')
                return voltar()

            agenda.ativo = not agenda.ativo
            agenda.save(update_fields=['ativo', 'atualizado_em'])
            messages.success(
                request,
                f'Agenda de {agenda.maquiadora} ({agenda.turma.nome}) '
                + (
                    'ativada: as alunas já podem agendar.'
                    if agenda.ativo
                    else 'desativada: as alunas não veem mais os horários dela.'
                ),
            )
            return voltar(agenda)

        # ---- Agenda por horário (grade) ----
        from urllib.parse import urlencode

        from django.utils.dateparse import parse_date, parse_time

        def voltar_grade(turma_id, dia=None, tipo=None):
            parametros = {'turma': turma_id}
            if dia:
                parametros['dia'] = dia
            if tipo:
                parametros['tipo'] = tipo
            url = reverse('admin_dashboard:espetaculo_maquiagens', args=[pk])
            return redirect(f'{url}?{urlencode(parametros)}')

        def turma_do_post():
            try:
                return Turma.objects.filter(
                    pk=int(request.POST.get('turma'))
                ).first()
            except (TypeError, ValueError):
                return None

        if acao == 'gerar_horarios':
            turma = turma_do_post()
            if turma is None:
                messages.error(request, 'Turma não encontrada.')
                return voltar()

            dia = parse_date(request.POST.get('dia', ''))
            inicio = parse_time(request.POST.get('inicio', ''))
            fim = parse_time(request.POST.get('fim', ''))
            try:
                duracao = int(request.POST.get('duracao'))
                intervalo = int(request.POST.get('intervalo') or 0)
            except (TypeError, ValueError):
                duracao = intervalo = None

            # Os horários são da turma: valem para TODAS as maquiadoras ativas
            # dela. (Quem manda "agendas" explicitamente, por um formulário
            # antigo, continua sendo respeitado.)
            agendas_escolhidas = []
            if 'agendas' in request.POST:
                for valor in request.POST.getlist('agendas'):
                    try:
                        agenda = AgendaMaquiagemTurma.objects.filter(
                            pk=int(valor), espetaculo=espetaculo, turma=turma
                        ).first()
                    except (TypeError, ValueError):
                        agenda = None
                    if agenda is not None:
                        agendas_escolhidas.append(agenda)
            else:
                agendas_escolhidas = list(
                    AgendaMaquiagemTurma.objects.filter(
                        espetaculo=espetaculo, turma=turma, ativo=True
                    ).order_by('maquiadora', 'id')
                )

            if None in (dia, inicio, fim, duracao, intervalo):
                messages.error(
                    request,
                    'Preencha o dia, o início, o fim e a duração dos horários.',
                )
                return voltar_grade(turma.pk)

            try:
                resultado = gerar_horarios(
                    agendas_escolhidas, dia, inicio, fim, duracao, intervalo
                )
            except ErroAgendamento as exc:
                messages.error(request, str(exc))
                return voltar_grade(turma.pk)

            nomes = ', '.join(a.maquiadora for a in agendas_escolhidas)
            texto = (
                f'{resultado["criados"]} horário(s) criado(s) para {dia:%d/%m}, '
                f'valendo para a(s) maquiadora(s) da turma: {nomes}.'
            )
            if resultado['existentes']:
                texto += (
                    f' {resultado["existentes"]} já existia(m) e foi(ram) '
                    f'mantido(s).'
                )
            messages.success(request, texto)
            return voltar_grade(turma.pk, dia.isoformat())

        if acao == 'grade':
            turma = turma_do_post()
            if turma is None:
                messages.error(request, 'Turma não encontrada.')
                return voltar()

            dia = request.POST.get('dia', '')
            tipo = request.POST.get('tipo_servico', '')

            try:
                if 'remover_horario' in request.POST:
                    remover_horario_da_turma(
                        espetaculo, turma, request.POST.get('remover_horario')
                    )
                    messages.success(
                        request,
                        'Horário removido para todas as maquiadoras da turma.',
                    )
                elif 'remover' in request.POST:
                    nome = remover_agendamento(
                        espetaculo, int(request.POST.get('remover'))
                    )
                    messages.success(
                        request,
                        f'{nome} voltou para a lista de alunas sem horário.',
                    )
                elif 'agendar' in request.POST:
                    agendamento = agendar_aluna(
                        espetaculo,
                        turma,
                        request.POST.get('agendar'),
                        request.POST.get('aluna'),
                        tipo,
                    )
                    messages.success(
                        request,
                        f'{agendamento.aluna.nome} agendada: '
                        f'{formatar_horario(agendamento.horario.horario)} '
                        f'com {agendamento.horario.agenda.maquiadora}.',
                    )
            except ErroAgendamento as exc:
                messages.error(request, str(exc))
            except (TypeError, ValueError):
                messages.error(request, 'Pedido inválido. Tente de novo.')

            return voltar_grade(turma.pk, dia, tipo)

        if acao == 'alternar_escolha_familia':
            espetaculo.maquiagem_familia_escolhe_horario = (
                not espetaculo.maquiagem_familia_escolhe_horario
            )
            espetaculo.save(
                update_fields=['maquiagem_familia_escolhe_horario', 'atualizado_em']
            )
            messages.success(
                request,
                'Agora as famílias escolhem o próprio horário.'
                if espetaculo.maquiagem_familia_escolhe_horario
                else 'Agora só a escola agenda: as famílias veem apenas o '
                     'horário marcado para a aluna.',
            )
            return voltar()

        return voltar()

    agendas = AgendaMaquiagemTurma.objects.filter(
        espetaculo=espetaculo
    ).select_related('turma').order_by('turma__nome', 'maquiadora', 'id')

    agenda_selecionada = None
    horarios = HorarioMaquiagem.objects.none()

    try:
        agenda_id = int(request.GET.get('agenda_id', ''))
    except (TypeError, ValueError):
        agenda_id = None

    if agenda_id:
        agenda_selecionada = get_object_or_404(
            AgendaMaquiagemTurma, pk=agenda_id, espetaculo=espetaculo
        )
        HorarioMaquiagem.liberar_expirados(agenda=agenda_selecionada)
        horarios = agenda_selecionada.horarios.all().order_by('horario')

    agendamentos = AgendamentoMaquiagem.objects.filter(
        horario__agenda__espetaculo=espetaculo
    ).select_related(
        'horario', 'horario__agenda', 'horario__agenda__turma', 'aluna'
    ).order_by('horario__horario')

    turma_filtro = request.GET.get('turma_filtro', '')
    aluna_filtro = request.GET.get('aluna_filtro', '')

    if turma_filtro:
        agendamentos = agendamentos.filter(horario__agenda__turma_id=turma_filtro)

    if aluna_filtro:
        agendamentos = agendamentos.filter(aluna__nome__icontains=aluna_filtro)

    # Agenda por horário: a grade de uma turma (várias maquiadoras lado a lado).
    from django.utils.dateparse import parse_date

    from espetaculo.maquiagem_agenda import alunas_sem_horario, montar_grade

    turma_grade = None
    grade = None
    pendentes = []
    try:
        turma_grade = Turma.objects.filter(pk=int(request.GET.get('turma'))).first()
    except (TypeError, ValueError):
        turma_grade = None

    tipo_selecionado = request.GET.get('tipo', '')
    if tipo_selecionado not in dict(AgendamentoMaquiagem.TIPO_CHOICES):
        tipo_selecionado = 'maquiagem'

    # Abrir uma maquiadora (agenda_id) sempre mostra, no topo, a grade para
    # escolher as alunas da turma dela. Antes esse cartão não tinha onde
    # escolher a aluna, e a pessoa ficava sem saber como agendar.
    if turma_grade is None and agenda_selecionada is not None:
        turma_grade = agenda_selecionada.turma

    agendadas = []
    if turma_grade is not None:
        grade = montar_grade(
            espetaculo, turma_grade, parse_date(request.GET.get('dia', ''))
        )
        pendentes = list(alunas_sem_horario(espetaculo, turma_grade))
        # Quem já tem horário não aparece em "Sem horário": mostramos onde está.
        agendadas = list(
            AgendamentoMaquiagem.objects.filter(
                horario__agenda__espetaculo=espetaculo,
                horario__agenda__turma=turma_grade,
            ).select_related(
                'aluna', 'horario', 'horario__agenda'
            ).order_by('horario__horario', 'aluna__nome')
        )

    grupos_agendas = []
    for agenda in agendas:
        if not grupos_agendas or grupos_agendas[-1]['turma'].pk != agenda.turma_id:
            grupos_agendas.append({'turma': agenda.turma, 'agendas': []})
        grupos_agendas[-1]['agendas'].append(agenda)

    return render(
        request,
        'admin_dashboard/espetaculos/espetaculo_maquiagens.html',
        {
            'espetaculo': espetaculo,
            'turmas': turmas,
            'agendas': agendas,
            'grupos_agendas': grupos_agendas,
            'turmas_com_agenda': [g['turma'] for g in grupos_agendas],
            'turma_grade': turma_grade,
            'grade': grade,
            'pendentes': pendentes,
            'agendadas': agendadas,
            'tipo_selecionado': tipo_selecionado,
            'agenda_selecionada': agenda_selecionada,
            'horarios': horarios,
            'agendamentos': agendamentos,
            'turma_filtro': turma_filtro,
            'aluna_filtro': aluna_filtro,
            'tipos_servico': AgendamentoMaquiagem.TIPO_CHOICES,
        },
    )


@login_required
@require_POST
def adicionar_horario_maquiagem(request, agenda_id):
    if not request.user.is_staff:
        return redirect('home')

    agenda = get_object_or_404(AgendaMaquiagemTurma, pk=agenda_id)
    horario_str = request.POST.get('horario', '')
    duracao = request.POST.get('duracao_minutos', '30')

    if not horario_str:
        messages.error(request, 'Informe a data e o horário.')
        return redirect(
            f"{reverse('admin_dashboard:espetaculo_maquiagens', args=[agenda.espetaculo_id])}?agenda_id={agenda.id}"
        )

    horario_dt = parse_datetime(horario_str)
    if horario_dt is None:
        messages.error(request, 'Data/horário inválido.')
        return redirect(
            f"{reverse('admin_dashboard:espetaculo_maquiagens', args=[agenda.espetaculo_id])}?agenda_id={agenda.id}"
        )

    if timezone.is_naive(horario_dt):
        horario_dt = timezone.make_aware(horario_dt)

    try:
        HorarioMaquiagem.objects.create(
            agenda=agenda,
            horario=horario_dt,
            duracao_minutos=int(duracao) if duracao else 30,
        )
        messages.success(request, 'Horário adicionado.')
    except IntegrityError:
        messages.error(request, 'Já existe um horário cadastrado nesse exato dia/hora para essa agenda (turma e maquiadora).')

    return redirect(
        f"{reverse('admin_dashboard:espetaculo_maquiagens', args=[agenda.espetaculo_id])}?agenda_id={agenda.id}"
    )


@login_required
@require_POST
def excluir_horario_maquiagem(request, horario_id):
    if not request.user.is_staff:
        return redirect('home')

    from espetaculo.maquiagem_agenda import (
        ErroAgendamento,
        remover_horario_da_turma,
    )

    horario = get_object_or_404(HorarioMaquiagem, pk=horario_id)
    agenda = horario.agenda
    espetaculo_id = agenda.espetaculo_id

    # Os horários são da turma: remover um é remover para todas as maquiadoras
    # dela (senão a sincronização o recriaria na próxima vez).
    try:
        remover_horario_da_turma(
            agenda.espetaculo,
            agenda.turma,
            f'{timezone.localtime(horario.horario):%Y-%m-%dT%H:%M}',
        )
    except ErroAgendamento as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, 'Horário removido para todas as maquiadoras da turma.')

    return redirect(
        f"{reverse('admin_dashboard:espetaculo_maquiagens', args=[espetaculo_id])}?agenda_id={agenda.id}"
    )


@login_required
@require_POST
def agendar_maquiagem_admin(request, horario_id):
    if not request.user.is_staff:
        return redirect('home')

    from espetaculo.maquiagem_agenda import (
        ErroAgendamento,
        agendar_aluna,
    )

    horario = get_object_or_404(HorarioMaquiagem, pk=horario_id)
    agenda = horario.agenda

    redirect_url = (
        f"{reverse('admin_dashboard:espetaculo_maquiagens', args=[agenda.espetaculo_id])}"
        f"?agenda_id={agenda.id}"
    )

    HorarioMaquiagem.liberar_expirados(agenda=agenda)

    try:
        agendar_aluna(
            agenda.espetaculo,
            agenda.turma,
            horario.pk,
            request.POST.get('aluna'),
            request.POST.get('tipo_servico'),
        )
    except ErroAgendamento as exc:
        messages.error(request, str(exc))
        return redirect(redirect_url)

    messages.success(request, 'Agendamento criado com sucesso.')
    return redirect(redirect_url)


@login_required
def maquiagem_editar(request, pk):
    if not request.user.is_staff:
        return redirect('home')

    agendamento = get_object_or_404(
        AgendamentoMaquiagem.objects.select_related(
            'horario', 'horario__agenda', 'horario__agenda__turma', 'aluna'
        ),
        pk=pk,
    )
    agenda = agendamento.horario.agenda

    # Horários para onde esta aluna pode ir: os livres de TODAS as agendas
    # (maquiadoras) da mesma turma neste espetáculo, mais o horário atual.
    horarios_disponiveis_para_troca = HorarioMaquiagem.objects.filter(
        agenda__espetaculo_id=agenda.espetaculo_id,
        agenda__turma_id=agenda.turma_id,
    ).filter(
        Q(status='disponivel') | Q(pk=agendamento.horario_id)
    ).select_related('agenda').order_by('horario', 'agenda__maquiadora', 'id')

    # A aluna atual sempre aparece na lista, mesmo que tenha ficado inativa ou
    # saído da turma, para salvar o formulário não trocá-la sem querer.
    alunas_da_turma = Aluna.objects.filter(
        Q(turmas=agenda.turma, ativa=True) | Q(pk=agendamento.aluna_id)
    ).distinct().order_by('nome')

    def tela_de_edicao():
        return redirect('admin_dashboard:maquiagem_editar', pk=pk)

    if request.method == 'POST':
        tipo_servico = request.POST.get('tipo_servico')

        try:
            aluna_id = int(request.POST.get('aluna'))
            novo_horario_id = int(request.POST.get('horario'))
        except (TypeError, ValueError):
            messages.error(request, 'Preencha todos os campos.')
            return tela_de_edicao()

        if tipo_servico not in dict(AgendamentoMaquiagem.TIPO_CHOICES):
            messages.error(request, 'Tipo de serviço inválido.')
            return tela_de_edicao()

        if not alunas_da_turma.filter(pk=aluna_id).exists():
            messages.error(request, 'Aluna inválida para esta turma.')
            return tela_de_edicao()

        # Uma aluna só pode ter um horário por espetáculo.
        outro = AgendamentoMaquiagem.objects.filter(
            aluna_id=aluna_id,
            horario__agenda__espetaculo_id=agenda.espetaculo_id,
        ).exclude(pk=agendamento.pk).select_related('horario').first()
        if outro is not None:
            messages.error(
                request,
                f'{outro.aluna.nome} já tem outro horário neste espetáculo '
                f'({timezone.localtime(outro.horario.horario):%d/%m às %H:%M}). '
                f'Remova esse agendamento antes.',
            )
            return tela_de_edicao()

        with transaction.atomic():
            if novo_horario_id != agendamento.horario_id:
                novo_horario = HorarioMaquiagem.objects.select_for_update(
                    of=('self',)
                ).select_related('agenda').filter(
                    pk=novo_horario_id,
                    agenda__espetaculo_id=agenda.espetaculo_id,
                    agenda__turma_id=agenda.turma_id,
                ).first()

                if novo_horario is None:
                    messages.error(request, 'Horário inválido para esta turma.')
                    return tela_de_edicao()

                if novo_horario.esta_reservado_expirado:
                    novo_horario.liberar()

                if novo_horario.status != 'disponivel':
                    messages.error(request, 'O novo horário escolhido não está mais disponível.')
                    return tela_de_edicao()

                horario_antigo = agendamento.horario
                agendamento.horario = novo_horario
                agendamento.save(update_fields=['horario'])

                novo_horario.marcar_como_agendado()
                horario_antigo.liberar()

            agendamento.aluna_id = aluna_id
            agendamento.tipo_servico = tipo_servico
            agendamento.save(update_fields=['aluna', 'tipo_servico'])

        messages.success(request, 'Agendamento atualizado com sucesso.')
        return redirect(
            f"{reverse('admin_dashboard:espetaculo_maquiagens', args=[agenda.espetaculo_id])}"
            f"?agenda_id={agendamento.horario.agenda_id}"
        )

    return render(
        request,
        'admin_dashboard/espetaculos/maquiagem_editar.html',
        {
            'agendamento': agendamento,
            'horarios_disponiveis_para_troca': horarios_disponiveis_para_troca,
            'alunas_da_turma': alunas_da_turma,
            'tipos_servico': AgendamentoMaquiagem.TIPO_CHOICES,
            'voltar_url': (
                f"{reverse('admin_dashboard:espetaculo_maquiagens', args=[agenda.espetaculo_id])}"
                f"?agenda_id={agenda.id}"
            ),
        },
    )


@login_required
@require_POST
def maquiagem_excluir(request, pk):
    if not request.user.is_staff:
        return redirect('home')

    agendamento = get_object_or_404(AgendamentoMaquiagem, pk=pk)
    horario = agendamento.horario
    espetaculo_id = horario.agenda.espetaculo_id

    agendamento.delete()
    horario.liberar()

    messages.success(request, 'Agendamento excluído com sucesso.')
    return redirect(
        f"{reverse('admin_dashboard:espetaculo_maquiagens', args=[espetaculo_id])}?agenda_id={horario.agenda_id}"
    )


def alunas_por_turma(request, turma_id):
    turma = get_object_or_404(Turma, pk=turma_id)
    alunas = turma.alunas.filter(ativa=True).order_by('nome').values('id', 'nome')
    return JsonResponse(list(alunas), safe=False)


@login_required
def configuracoes_site(request):
    """
    Tela onde a escola edita o conteúdo da home pública (frase de
    destaque, texto "sobre", endereço, telefone, e-mail de contato).
    As turmas exibidas na home vêm direto do cadastro de Turmas — não
    são editadas aqui.
    """
    if not request.user.is_staff:
        return redirect('home')

    from core import feriados
    from core.models import ConfiguracaoEscola

    config = ConfiguracaoEscola.obter()

    if request.method == 'POST' and request.POST.get('acao') == 'local':
        estado = request.POST.get('estado', '')
        cidade = request.POST.get('cidade_ibge', '')
        municipais = request.POST.get('feriados_municipais', '').strip()
        cidade = int(cidade) if cidade.isdigit() else None
        try:
            feriados.ler_feriados_municipais(municipais)
            if estado not in feriados.UFS or not feriados.cidade_valida(cidade, estado):
                raise ValueError('Escolha o estado e a cidade.')
        except ValueError as erro:
            messages.error(request, str(erro))
        else:
            config.estado = estado
            config.cidade_ibge = cidade
            config.feriados_municipais = municipais
            config.save(update_fields=['estado', 'cidade_ibge', 'feriados_municipais'])
            messages.success(request, 'Local e feriados salvos com sucesso!')
        return redirect('admin_dashboard:configuracoes_site')

    if request.method == 'POST':
        config.subtitulo_hero = request.POST.get('subtitulo_hero', '').strip()
        config.texto_sobre = request.POST.get('texto_sobre', '').strip()
        config.endereco = request.POST.get('endereco', '').strip()
        config.telefone = request.POST.get('telefone', '').strip()
        config.email_contato = request.POST.get('email_contato', '').strip()
        config.save()

        messages.success(request, 'Configurações do site atualizadas com sucesso!')
        return redirect('admin_dashboard:configuracoes_site')

    from core import aparencia

    paletas = [{'nome': nome, 'cor': cor, 'mostrar': cor or '#b07a84', 'ativa': cor == config.cor_principal}
               for nome, cor in aparencia.PALETAS]
    propria = bool(config.cor_principal) and config.cor_principal not in [c for _, c in aparencia.PALETAS]

    return render(request, 'admin_dashboard/configuracoes/site.html', {
        'ufs': feriados.UFS,
        'cidades': feriados.cidades_da_uf(config.estado),
        'config': config, 'paletas': paletas, 'cor_propria_ativa': propria,
        'tem_logo': bool(config.logo_tipo), 'logo_url': f'/escola/logo/?v={config.logo_versao}',
    })


@login_required
def configuracoes_cidades(request, uf):
    """Cidades de um estado, com os feriados municipais sugeridos (para o formulário)."""
    if not request.user.is_staff:
        return redirect('home')

    from core import feriados

    return JsonResponse({'cidades': feriados.cidades_da_uf(uf.upper())})


@login_required
def configuracoes_aparencia(request):
    """Logo e cor das telas das famílias e do site público. A administração não muda."""
    if not request.user.is_staff:
        return redirect('home')

    if request.method != 'POST':
        return redirect('admin_dashboard:configuracoes_site')

    from core import aparencia
    from core.models import ConfiguracaoEscola

    config = ConfiguracaoEscola.obter()
    acao = request.POST.get('acao')

    try:
        if acao == 'cor':
            escolhida = request.POST.get('paleta', '')
            texto = request.POST.get('cor_propria', '') if escolhida == 'propria' else escolhida
            config.cor_principal = aparencia.validar_cor(texto)
            config.save(update_fields=['cor_principal'])
            messages.success(request, 'Cor atualizada. Ela já vale nas telas das famílias e no site.')
        elif acao == 'logo':
            arquivo = request.FILES.get('logo')

            if arquivo is None:
                raise ValueError('Escolha uma imagem para enviar.')

            config.logo_dados, config.logo_tipo = aparencia.processar_logo(arquivo)
            config.logo_versao += 1
            config.save(update_fields=['logo_dados', 'logo_tipo', 'logo_versao'])
            messages.success(request, 'Logo atualizada.')
        elif acao == 'remover_logo':
            config.logo_dados, config.logo_tipo = None, ''
            config.logo_versao += 1
            config.save(update_fields=['logo_dados', 'logo_tipo', 'logo_versao'])
            messages.success(request, 'Logo removida.')
    except ValueError as erro:
        messages.error(request, str(erro))

    return redirect('admin_dashboard:configuracoes_site')


@login_required
def personagens_list(request):
    """
    Endereço antigo (menu lateral). O elenco agora fica dentro de cada espetáculo;
    quem chegar aqui é levado ao espetáculo pedido (?espetaculo=) ou ao mais recente.
    """
    if not request.user.is_staff:
        return redirect('home')

    espetaculo = None
    espetaculo_id = request.GET.get('espetaculo')

    if espetaculo_id and str(espetaculo_id).isdigit():
        espetaculo = Espetaculo.objects.filter(pk=espetaculo_id).first()

    if not espetaculo:
        espetaculo = Espetaculo.objects.order_by('-id').first()

    return redirect(_url_elenco_do_espetaculo(espetaculo.pk if espetaculo else None))


@login_required
def espetaculo_elenco(request, pk):
    """Personagens e elenco (vagas preenchidas/vazias) de UM espetáculo."""
    if not request.user.is_staff:
        return redirect('home')

    from espetaculo.models import Personagem
    from usuarios.models import Turma

    espetaculo = get_object_or_404(Espetaculo, pk=pk)

    personagens = Personagem.objects.filter(
        espetaculo=espetaculo
    ).prefetch_related('elenco__aluna')

    context = {
        'espetaculo_selecionado': espetaculo,
        'personagens': personagens,
        'turmas': Turma.objects.filter(ativa=True).order_by('nome'),
    }
    return render(request, 'admin_dashboard/personagens/list.html', context)


@login_required
def personagem_criar(request):
    if not request.user.is_staff:
        return redirect('home')

    from espetaculo.models import Personagem

    if request.method == 'POST':
        espetaculo_id = request.POST.get('espetaculo')
        nome = request.POST.get('nome', '').strip()
        numero_vagas = request.POST.get('numero_vagas', '1')

        if not espetaculo_id or not nome:
            messages.error(request, 'Preencha o espetáculo e o nome do personagem.')
            return redirect(_url_elenco_do_espetaculo(espetaculo_id))

        try:
            Personagem.objects.create(
                espetaculo_id=espetaculo_id,
                nome=nome,
                numero_vagas=int(numero_vagas) if numero_vagas else 1,
            )
            messages.success(request, f'Personagem "{nome}" criado com sucesso!')
        except IntegrityError:
            messages.error(request, f'Já existe um personagem chamado "{nome}" nesse espetáculo.')

    return redirect(_url_elenco_do_espetaculo(request.POST.get('espetaculo')))


@login_required
@require_POST
def personagem_excluir(request, pk):
    if not request.user.is_staff:
        return redirect('home')

    from espetaculo.models import Personagem
    personagem = get_object_or_404(Personagem, pk=pk)
    espetaculo_id = personagem.espetaculo_id
    nome = personagem.nome
    personagem.delete()
    messages.success(request, f'Personagem "{nome}" excluído.')
    return redirect(_url_elenco_do_espetaculo(espetaculo_id))


@login_required
@require_POST
def elenco_atribuir(request, personagem_id):
    """Preenche uma vaga do personagem com uma aluna/aluno."""
    if not request.user.is_staff:
        return redirect('home')

    from espetaculo.models import Personagem, ElencoPersonagem
    from usuarios.models import Aluna

    personagem = get_object_or_404(Personagem, pk=personagem_id)
    aluna_id = request.POST.get('aluna')

    if not aluna_id:
        messages.error(request, 'Selecione uma aluna/aluno.')
        return redirect(_url_elenco_do_espetaculo(personagem.espetaculo_id))

    if personagem.vagas_disponiveis <= 0:
        messages.error(request, f'"{personagem.nome}" já tem todas as vagas preenchidas.')
        return redirect(_url_elenco_do_espetaculo(personagem.espetaculo_id))

    aluna = get_object_or_404(Aluna, pk=aluna_id)
    ElencoPersonagem.objects.get_or_create(personagem=personagem, aluna=aluna)
    messages.success(request, f'{aluna.nome} foi escalada(o) para "{personagem.nome}"!')
    return redirect(_url_elenco_do_espetaculo(personagem.espetaculo_id))


@login_required
@require_POST
def elenco_remover(request, pk):
    """Remove uma aluna/aluno de um personagem (a vaga volta a ficar livre)."""
    if not request.user.is_staff:
        return redirect('home')

    from espetaculo.models import ElencoPersonagem
    elenco = get_object_or_404(ElencoPersonagem, pk=pk)
    espetaculo_id = elenco.personagem.espetaculo_id
    elenco.delete()
    messages.success(request, 'Removido do elenco.')
    return redirect(_url_elenco_do_espetaculo(espetaculo_id))
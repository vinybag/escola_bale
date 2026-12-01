from datetime import date, datetime
from decimal import Decimal
import json
import re
import time

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from agenda.models import Agendamento, ConfiguracaoAgendamento
from agenda.services import (
    confirmar_pagamento_agendamento,
    criar_evento_se_necessario,
)
from pagamentos.asaas_helper import AsaasAPI
from usuarios.models import Aluna, Turma


DIAS_SEMANA = {
    "Segunda": 0,
    "Terça": 1,
    "Quarta": 2,
    "Quinta": 3,
    "Sexta": 4,
    "Sábado": 5,
}


def buscar_alunas_do_usuario(user):
    """Busca alunas vinculadas ao usuário logado."""

    if not user.is_authenticated:
        return Aluna.objects.none()

    aluna_propria = Aluna.objects.filter(
        usuario=user,
        ativa=True,
    )

    alunas_dependentes = Aluna.objects.filter(
        responsavel=user,
        ativa=True,
    )

    return (aluna_propria | alunas_dependentes).distinct()


def usuario_pode_agendar_como_responsavel(user):
    """
    Permite que o responsável agende para si mesmo
    quando ele ainda não possui um registro próprio de aluna.
    """

    if not user.is_authenticated:
        return False

    if Aluna.objects.filter(
        usuario=user,
        ativa=True,
    ).exists():
        return False

    return True


def numero_ou_none(valor):
    """
    Converte o id vindo do formulário em número. Campo vazio ou com lixo vira
    None, e a tela responde "selecione uma aula" em vez de dar erro 500.
    """
    try:
        return int(valor)
    except (TypeError, ValueError):
        return None


def calcular_idade(data_nascimento):
    if not data_nascimento:
        return 0

    hoje = date.today()

    idade = hoje.year - data_nascimento.year

    if (hoje.month, hoje.day) < (
        data_nascimento.month,
        data_nascimento.day,
    ):
        idade -= 1

    return idade


def obter_aulas_com_status(configuracao):
    aulas = list(
        Turma.objects.filter(
            ativa=True,
            disponivel_experimental=True,
        ).order_by("nome")
    )

    return [
        {
            "turma": aula,
            "gratuita": configuracao.turma_e_gratuita(aula),
        }
        for aula in aulas
    ]


CAMPOS_FORMULARIO_PUBLICO = (
    "nome_responsavel",
    "nome_aluna",
    "idade_aluna",
    "email",
    "telefone",
    "aula",
    "data",
)


def valores_do_formulario(post):
    """
    Guarda o que a pessoa digitou, para devolver o formulário já preenchido
    quando houver algum erro (ninguém precisa digitar tudo de novo).
    """
    return {
        campo: (post.get(campo) or "").strip()
        for campo in CAMPOS_FORMULARIO_PUBLICO
    }


def validar_dados_pessoais(valores):
    """
    Confere nome, idade, e-mail e telefone antes de gravar qualquer coisa.
    Devolve (dados_limpos, None) ou (None, mensagem_de_erro).
    """
    nome_responsavel = valores["nome_responsavel"]
    nome_aluna = valores["nome_aluna"]

    if not nome_responsavel or not nome_aluna:
        return None, "Preencha o nome do responsável e o nome da aluna(o)."

    if len(nome_responsavel) > 100 or len(nome_aluna) > 100:
        return None, "Os nomes podem ter no máximo 100 caracteres."

    idade_texto = valores["idade_aluna"]

    if not re.fullmatch(r"\d{1,3}", idade_texto) or int(idade_texto) > 120:
        return None, "Informe a idade só com números inteiros (exemplo: 7)."

    email = valores["email"]

    try:
        validate_email(email)
    except ValidationError:
        return None, "Informe um e-mail válido (exemplo: nome@email.com)."

    telefone = valores["telefone"]

    if len(re.sub(r"\D", "", telefone)) < 8:
        return None, "Informe um telefone com DDD."

    if len(telefone) > 20:
        return None, "O telefone pode ter no máximo 20 caracteres."

    return {
        "nome_responsavel": nome_responsavel,
        "nome_aluna": nome_aluna,
        "idade_aluna": int(idade_texto),
        "email": email,
        "telefone": telefone,
    }, None


def agendamento_ja_feito(dados, aula, data):
    """
    Se a mesma pessoa já enviou este mesmo agendamento (clique duplo, voltar
    e enviar de novo...), devolve o que já existe em vez de criar outro.
    """
    return (
        Agendamento.objects.filter(
            email__iexact=dados["email"],
            nome_aluna__iexact=dados["nome_aluna"],
            aula=aula,
            data=data,
        )
        .order_by("-id")
        .first()
    )


def montar_pix_data(asaas, payment_id, tentativas=3, espera=1.0):
    """
    O Asaas às vezes demora alguns segundos para liberar o QR Code de uma
    cobrança recém-criada. Tenta algumas vezes antes de desistir.
    """
    for tentativa in range(tentativas):
        qrcode_data = asaas.obter_qrcode_pix(payment_id)

        if qrcode_data:
            return {
                "payload": qrcode_data.get("payload", ""),
                "encodedImage": qrcode_data.get("encodedImage", ""),
                "expirationDate": qrcode_data.get("expirationDate", ""),
            }

        if tentativa < tentativas - 1:
            time.sleep(espera)

    return None


def contexto_agendamento_publico(
    aulas_com_status,
    configuracao,
    erro=None,
    valores=None,
):
    contexto = {
        "aulas_com_status": aulas_com_status,
        "configuracao": configuracao,
        "hoje": date.today(),
        "valores": valores or {},
    }

    if erro:
        contexto["erro"] = erro

    return contexto


def validar_data_da_aula(data_str, aula):
    if not data_str:
        return None, "Informe a data da aula."

    try:
        data_escolhida = datetime.strptime(
            data_str,
            "%Y-%m-%d",
        ).date()
    except ValueError:
        return None, "A data escolhida é inválida."

    if data_escolhida < date.today():
        return None, (
            "Não é possível agendar aulas em datas passadas."
        )

    dia_semana_aula = DIAS_SEMANA.get(aula.dia_semana)

    if dia_semana_aula is None:
        return None, "A turma não possui um dia da semana válido."

    if data_escolhida.weekday() != dia_semana_aula:
        return None, (
            "A data escolhida não corresponde ao dia da aula."
        )

    return data_escolhida, None


def agendar(request):
    """
    Fluxo público de agendamento.

    Pessoas sem login:
    - pagam quando a turma não está gratuita;
    - não pagam quando a turma participa da campanha.
    """

    if request.user.is_authenticated:
        tem_dependentes = buscar_alunas_do_usuario(
            request.user
        ).exists()

        pode_como_responsavel = (
            usuario_pode_agendar_como_responsavel(
                request.user
            )
        )

        if tem_dependentes or pode_como_responsavel:
            return redirect("agendar_aluna")

    configuracao = ConfiguracaoAgendamento.obter()
    aulas_com_status = obter_aulas_com_status(configuracao)

    if request.method == "POST":
        valores = valores_do_formulario(request.POST)
        aula_id = numero_ou_none(valores["aula"])
        data_str = valores["data"]

        def formulario_com_erro(mensagem):
            return render(
                request,
                "agenda/agendar.html",
                contexto_agendamento_publico(
                    aulas_com_status,
                    configuracao,
                    mensagem,
                    valores,
                ),
            )

        aula = Turma.objects.filter(
            id=aula_id,
            ativa=True,
            disponivel_experimental=True,
        ).first()

        if not aula:
            return formulario_com_erro(
                "Selecione uma aula válida. Toque na lista de aulas e escolha a turma."
            )

        data_escolhida, erro_data = validar_data_da_aula(
            data_str,
            aula,
        )

        if erro_data:
            return formulario_com_erro(erro_data)

        dados_pessoais, erro_dados = validar_dados_pessoais(valores)

        if erro_dados:
            return formulario_com_erro(erro_dados)

        gratuita = configuracao.turma_e_gratuita(aula)
        existente = agendamento_ja_feito(
            dados_pessoais,
            aula,
            data_escolhida,
        )

        if existente:
            if existente.status_pagamento in ("gratuito", "pago"):
                criar_evento_se_necessario(existente)

                return redirect(
                    "confirmacao",
                    agendamento_id=existente.id,
                )

            if not gratuita:
                # Mesmo pedido enviado de novo: segue para o PIX que já existe.
                if not existente.asaas_payment_id:
                    existente.nome_responsavel = (
                        dados_pessoais["nome_responsavel"]
                    )
                    existente.telefone = dados_pessoais["telefone"]
                    existente.idade_aluna = dados_pessoais["idade_aluna"]
                    existente.valor = configuracao.valor_aula_experimental
                    existente.save(
                        update_fields=[
                            "nome_responsavel",
                            "telefone",
                            "idade_aluna",
                            "valor",
                        ]
                    )

                return redirect(
                    "agendamento_pagamento",
                    agendamento_id=existente.id,
                )

        dados_comuns = {
            **dados_pessoais,
            "data": data_escolhida,
            "horario": aula.horario,
            "aula": aula,
        }

        if gratuita:
            agendamento = Agendamento.objects.create(
                **dados_comuns,
                status_pagamento="gratuito",
                valor=Decimal("0.00"),
                evento_calendario_criado=False,
            )

            criar_evento_se_necessario(agendamento)

            return redirect(
                "confirmacao",
                agendamento_id=agendamento.id,
            )

        agendamento = Agendamento.objects.create(
            **dados_comuns,
            status_pagamento="pendente",
            valor=configuracao.valor_aula_experimental,
            evento_calendario_criado=False,
        )

        return redirect(
            "agendamento_pagamento",
            agendamento_id=agendamento.id,
        )

    return render(
        request,
        "agenda/agendar.html",
        contexto_agendamento_publico(
            aulas_com_status,
            configuracao,
        ),
    )


@login_required
def agendar_aluna(request):
    """
    Fluxo para usuários logados.
    Continua sempre gratuito, independentemente da campanha.
    """

    alunas_vinculadas = buscar_alunas_do_usuario(
        request.user
    )

    pode_como_responsavel = (
        usuario_pode_agendar_como_responsavel(
            request.user
        )
    )

    if not alunas_vinculadas.exists() and not pode_como_responsavel:
        return redirect("agendar")

    opcoes = [
        {
            "value": str(aluna.id),
            "label": aluna.nome,
        }
        for aluna in alunas_vinculadas
    ]

    nome_responsavel_logado = (
        request.user.get_full_name()
        or request.user.username
    )

    if pode_como_responsavel:
        opcoes.append(
            {
                "value": "responsavel",
                "label": f"{nome_responsavel_logado} (você)",
            }
        )

    aulas = Turma.objects.filter(
        ativa=True,
        disponivel_experimental=True,
    ).order_by("nome")

    perfil = getattr(request.user, "perfil", None)

    if request.method == "POST":
        opcao_escolhida = request.POST.get("aluna_id")
        aula_id = numero_ou_none(request.POST.get("aula"))
        data_str = request.POST.get("data")

        aula = Turma.objects.filter(
            id=aula_id,
            ativa=True,
            disponivel_experimental=True,
        ).first()

        valores_validos = {
            opcao["value"]
            for opcao in opcoes
        }

        if (
            opcao_escolhida not in valores_validos
            or not aula
            or not data_str
        ):
            return render(
                request,
                "agenda/agendar_aluna.html",
                {
                    "aulas": aulas,
                    "opcoes": opcoes,
                    "hoje": date.today(),
                    "erro": (
                        "Preencha todos os campos corretamente."
                    ),
                },
            )

        data_escolhida, erro_data = validar_data_da_aula(
            data_str,
            aula,
        )

        if erro_data:
            return render(
                request,
                "agenda/agendar_aluna.html",
                {
                    "aulas": aulas,
                    "opcoes": opcoes,
                    "hoje": date.today(),
                    "erro": erro_data,
                },
            )

        if opcao_escolhida == "responsavel":
            nome_aluna = nome_responsavel_logado
            idade_aluna = calcular_idade(
                perfil.data_nascimento
                if perfil
                else None
            )
            aluna_vinculada = None
        else:
            aluna = alunas_vinculadas.filter(
                id=opcao_escolhida,
            ).first()

            if not aluna:
                return render(
                    request,
                    "agenda/agendar_aluna.html",
                    {
                        "aulas": aulas,
                        "opcoes": opcoes,
                        "hoje": date.today(),
                        "erro": "Aluna inválida.",
                    },
                )

            nome_aluna = aluna.nome
            idade_aluna = aluna.idade or 0
            aluna_vinculada = aluna

        # Clique duplo ou envio repetido: reaproveita o agendamento que já existe.
        ja_existe = Agendamento.objects.filter(
            aula=aula,
            data=data_escolhida,
            nome_aluna__iexact=nome_aluna,
            email__iexact=request.user.email,
        ).order_by("-id").first()

        if ja_existe:
            criar_evento_se_necessario(ja_existe)

            return redirect(
                "confirmacao",
                agendamento_id=ja_existe.id,
            )

        agendamento = Agendamento.objects.create(
            nome_responsavel=nome_responsavel_logado,
            nome_aluna=nome_aluna,
            idade_aluna=idade_aluna,
            email=request.user.email,
            telefone=(
                perfil.telefone
                if perfil and perfil.telefone
                else ""
            ),
            data=data_escolhida,
            horario=aula.horario,
            aula=aula,
            aluna_vinculada=aluna_vinculada,
            status_pagamento="gratuito",
            valor=Decimal("0.00"),
            evento_calendario_criado=False,
        )

        criar_evento_se_necessario(agendamento)

        return redirect(
            "confirmacao",
            agendamento_id=agendamento.id,
        )

    return render(
        request,
        "agenda/agendar_aluna.html",
        {
            "aulas": aulas,
            "opcoes": opcoes,
            "hoje": date.today(),
        },
    )


def agendamento_pagamento(request, agendamento_id):
    """Tela intermediária de pagamento PIX."""

    agendamento = get_object_or_404(
        Agendamento,
        id=agendamento_id,
    )

    if agendamento.status_pagamento in (
        "pago",
        "gratuito",
    ):
        return redirect(
            "confirmacao",
            agendamento_id=agendamento.id,
        )

    try:
        asaas = AsaasAPI()

        cpf_cliente = "24971563792"

        customer_data = {
            "name": agendamento.nome_responsavel,
            "email": agendamento.email,
            "cpfCnpj": cpf_cliente,
        }

        descricao = (
            f"Aula experimental - "
            f"{agendamento.nome_aluna} "
            f"({agendamento.aula.nome})"
        )

        external_reference = (
            f"agendamento_experimental:{agendamento.id}"
        )

        if agendamento.asaas_payment_id:
            cobranca_existente = asaas.consultar_cobranca(
                agendamento.asaas_payment_id
            )

            if cobranca_existente:
                status_existente = (
                    cobranca_existente.get("status")
                )

                if status_existente == "RECEIVED":
                    confirmar_pagamento_agendamento(
                        agendamento,
                        agendamento.asaas_payment_id,
                    )

                    return redirect(
                        "confirmacao",
                        agendamento_id=agendamento.id,
                    )

                if status_existente in (
                    "PENDING",
                    "OVERDUE",
                ):
                    pix_data = montar_pix_data(
                        asaas,
                        agendamento.asaas_payment_id,
                    )

                    return render(
                        request,
                        "agenda/pagamento_pix.html",
                        {
                            "agendamento": agendamento,
                            "payment_id": (
                                agendamento.asaas_payment_id
                            ),
                            "pix_data": pix_data,
                            "valor": agendamento.valor,
                        },
                    )

        resultado = asaas.criar_cobranca_pix(
            valor=agendamento.valor,
            descricao=descricao,
            customer_data=customer_data,
            external_reference=external_reference,
        )

        if resultado and "error" in resultado:
            erro_msg = resultado["error"]

            mensagem_erro = (
                json.dumps(
                    erro_msg,
                    ensure_ascii=False,
                )
                if isinstance(erro_msg, dict)
                else str(erro_msg)
            )

            return render(
                request,
                "agenda/pagamento_pix.html",
                {
                    "agendamento": agendamento,
                    "erro": f"Erro Asaas: {mensagem_erro}",
                },
            )

        if resultado and "id" in resultado:
            agendamento.asaas_payment_id = resultado["id"]

            campos = ["asaas_payment_id"]

            if "customer" in resultado:
                agendamento.asaas_customer_id = (
                    resultado["customer"]
                )
                campos.append("asaas_customer_id")

            agendamento.save(update_fields=campos)

            if resultado.get("status") == "RECEIVED":
                confirmar_pagamento_agendamento(
                    agendamento,
                    resultado["id"],
                )

                return redirect(
                    "confirmacao",
                    agendamento_id=agendamento.id,
                )

            pix_data = montar_pix_data(
                asaas,
                resultado["id"],
            )

            return render(
                request,
                "agenda/pagamento_pix.html",
                {
                    "agendamento": agendamento,
                    "payment_id": resultado["id"],
                    "pix_data": pix_data,
                    "valor": resultado.get(
                        "value",
                        agendamento.valor,
                    ),
                },
            )

        return render(
            request,
            "agenda/pagamento_pix.html",
            {
                "agendamento": agendamento,
                "erro": (
                    f"Resposta inesperada do Asaas: {resultado}"
                ),
            },
        )

    except Exception as erro:
        import traceback

        traceback.print_exc()

        return render(
            request,
            "agenda/pagamento_pix.html",
            {
                "agendamento": agendamento,
                "erro": f"Erro ao gerar PIX: {erro}",
            },
        )


def verificar_pagamento_agendamento(request, payment_id):
    try:
        asaas = AsaasAPI()
        resultado = asaas.consultar_cobranca(payment_id)

        if (
            resultado
            and resultado.get("status") == "RECEIVED"
        ):
            agendamento = Agendamento.objects.get(
                asaas_payment_id=payment_id,
            )

            confirmar_pagamento_agendamento(
                agendamento,
                payment_id,
            )

            return JsonResponse(
                {
                    "status": "paid",
                    "redirect": reverse(
                        "confirmacao",
                        args=[agendamento.id],
                    ),
                }
            )

        status = (
            resultado.get("status", "PENDING")
            if resultado
            else "ERROR"
        )

        return JsonResponse(
            {
                "status": status.lower(),
            }
        )

    except Exception as erro:
        return JsonResponse(
            {
                "error": str(erro),
            },
            status=400,
        )


def confirmacao(request, agendamento_id):
    agendamento = get_object_or_404(
        Agendamento,
        id=agendamento_id,
    )

    return render(
        request,
        "agenda/confirmacao.html",
        {
            "agendamento": agendamento,
        },
    )
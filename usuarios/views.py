import logging
from datetime import datetime

from django.http import Http404
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib import messages
from django.core.mail import send_mail
from django.conf import settings
from .models import Perfil, Aluna, RecuperacaoSenha
from django.db.models import Prefetch, Q
from django.utils.http import url_has_allowed_host_and_scheme
from decimal import Decimal, ROUND_HALF_UP

logger = logging.getLogger(__name__)


def user_login(request):
    """Pagina de login"""

    # Para onde voltar depois de entrar (ex.: a pessoa estava na página de
    # um espetáculo e clicou em "Entrar"). Só aceita endereços do próprio
    # site — qualquer outro (ex.: um link malicioso apontando para fora)
    # é descartado e o login segue o caminho de sempre (painel).
    proximo = request.POST.get('next') or request.GET.get('next') or ''

    if proximo and not url_has_allowed_host_and_scheme(
        url=proximo,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        proximo = ''

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        
        # Tenta autenticar pelo username
        user = authenticate(request, username=username, password=password)
        
        # Se não funcionar, tenta pelo email
        if user is None:
            try:
                user_obj = User.objects.get(email=username)
                user = authenticate(request, username=user_obj.username, password=password)
            except User.DoesNotExist:
                pass
        
        if user is not None:
            login(request, user)

            if proximo:
                return redirect(proximo)

            return redirect('dashboard')
        else:
            messages.error(request, 'Usuario ou senha incorretos!')
    
    return render(request, 'usuarios/login.html', {'next': proximo})

def user_logout(request):
    """Logout"""
    logout(request)
    return redirect('home')

def cadastro(request):
    if request.method == 'POST':
        # Implementaremos depois
        pass
    return render(request, 'usuarios/cadastro.html')

@login_required
def dashboard(request):
    """Dashboard do responsavel (e da aluna adulta, que tem login proprio)"""
    alunas = Aluna.objects.filter(
        Q(responsavel=request.user) | Q(usuario=request.user),
        ativa=True,
    ).prefetch_related('turmas')
    return render(request, 'usuarios/dashboard.html', {
        'alunas': alunas,
        'hoje': timezone.localdate().isoformat(),
    })


def _data_do_formulario(texto):
    """'2015-03-20' (campo de data) ou '20/03/2015' -> date; invalido -> None."""
    texto = (texto or '').strip()

    for formato in ('%Y-%m-%d', '%d/%m/%Y'):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            continue

    return None


@login_required
@require_POST
def aluna_data_nascimento(request, pk):
    """
    A responsavel (ou a propria aluna adulta) informa a data de nascimento que ainda
    esta em branco. Uma data ja salva NUNCA e sobrescrita por aqui: so a escola altera.
    """
    aluna = (
        Aluna.objects
        .filter(Q(responsavel=request.user) | Q(usuario=request.user), pk=pk, ativa=True)
        .first()
    )

    if aluna is None:
        raise Http404

    data = _data_do_formulario(request.POST.get('data_nascimento'))

    if data is None:
        messages.error(request, 'Informe uma data de nascimento válida.')
    elif data > timezone.localdate() or data.year < 1920:
        messages.error(request, 'Confira a data de nascimento: ela parece incorreta.')
    else:
        # update() condicionado a "ainda em branco": mesmo com dois cliques ao mesmo tempo,
        # nada que ja foi salvo e sobrescrito.
        salvas = Aluna.objects.filter(pk=aluna.pk, data_nascimento__isnull=True).update(
            data_nascimento=data,
        )

        if salvas:
            logger.info(
                'Data de nascimento da aluna %s (id %s) informada pelo usuario %s',
                aluna.nome, aluna.pk, request.user.pk,
            )
            messages.success(
                request,
                f'Data de nascimento de {aluna.nome} salva: {data:%d/%m/%Y}.',
            )
        else:
            messages.info(
                request,
                f'{aluna.nome} já tem a data de nascimento cadastrada. '
                'Para alterá-la, fale com a escola.',
            )

    return redirect('dashboard')

@login_required
def perfil(request):
    """Perfil do responsavel"""
    return render(request, 'usuarios/perfil.html')

@login_required
def alterar_senha(request):
    """Responsavel altera sua propria senha (logado)"""
    
    if request.method == 'POST':
        senha_atual = request.POST.get('senha_atual')
        nova_senha = request.POST.get('nova_senha')
        confirma_senha = request.POST.get('confirma_senha')
        
        # Validacoes
        if not all([senha_atual, nova_senha, confirma_senha]):
            messages.error(request, 'Preencha todos os campos!')
            return redirect('alterar_senha')
        
        # Verifica se senha atual esta correta
        if not request.user.check_password(senha_atual):
            messages.error(request, 'Senha atual incorreta!')
            return redirect('alterar_senha')
        
        # Verifica se senhas novas coincidem
        if nova_senha != confirma_senha:
            messages.error(request, 'As senhas novas nao coincidem!')
            return redirect('alterar_senha')
        
        # Verifica tamanho minimo
        if len(nova_senha) < 6:
            messages.error(request, 'A senha deve ter no minimo 6 caracteres!')
            return redirect('alterar_senha')
        
        # Altera a senha
        request.user.set_password(nova_senha)
        request.user.save()
        
        # Mantem usuario logado apos trocar senha
        update_session_auth_hash(request, request.user)
        
        messages.success(request, 'Senha alterada com sucesso!')
        return redirect('dashboard')
    
    return render(request, 'usuarios/alterar_senha.html')

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.shortcuts import render, redirect
from django.urls import reverse
import logging

from .models import RecuperacaoSenha

logger = logging.getLogger(__name__)


def esqueci_senha(request):
    """Recuperacao de senha via email"""

    if request.method == 'POST':
        email = (request.POST.get('email') or '').strip()

        mensagem_padrao = 'Se o email existir, voce recebera as instrucoes.'

        if not email:
            messages.error(request, 'Informe um email valido.')
            return redirect('esqueci_senha')

        try:
            # Busca usuario sem diferenciar maiusculas/minusculas
            user = User.objects.get(email__iexact=email, is_staff=False)

            # Cria token de recuperacao
            recuperacao = RecuperacaoSenha.criar_token(user)

            # Gera link de recuperacao
            link = request.build_absolute_uri(
                reverse('redefinir_senha', kwargs={'token': recuperacao.token})
            )

            try:
                send_mail(
                    subject=f'Recuperacao de Senha - {settings.SITE_NAME}',
                    message=f'''Ola {user.get_full_name() or user.username},

Recebemos uma solicitacao para redefinir sua senha.

Clique no link abaixo para criar uma nova senha:
{link}

Este link expira em 24 horas.

Se voce nao solicitou esta alteracao, ignore este email.

Atenciosamente,
Equipe {settings.SITE_NAME}
''',
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[user.email],
                    fail_silently=False,
                )
            except Exception:
                logger.exception("Erro ao enviar email de recuperacao para %s", email)

            # Sempre retorna a mesma mensagem, por seguranca
            messages.success(request, mensagem_padrao)

        except User.DoesNotExist:
            messages.success(request, mensagem_padrao)

        except Exception:
            logger.exception("Erro ao processar recuperacao de senha para %s", email)
            messages.error(request, 'Erro ao processar solicitacao.')

        return redirect('esqueci_senha')

    return render(request, 'usuarios/esqueci_senha.html')

def redefinir_senha(request, token):
    """Redefine senha com token do email"""
    
    try:
        recuperacao = RecuperacaoSenha.objects.get(token=token)
        
        # Verifica se token e valido
        if not recuperacao.is_valido():
            messages.error(request, 'Link expirado ou ja utilizado!')
            return redirect('login')
        
        if request.method == 'POST':
            nova_senha = request.POST.get('nova_senha')
            confirma_senha = request.POST.get('confirma_senha')
            
            if not nova_senha or not confirma_senha:
                messages.error(request, 'Preencha todos os campos!')
                return redirect('redefinir_senha', token=token)
            
            if nova_senha != confirma_senha:
                messages.error(request, 'As senhas nao coincidem!')
                return redirect('redefinir_senha', token=token)
            
            if len(nova_senha) < 6:
                messages.error(request, 'A senha deve ter no minimo 6 caracteres!')
                return redirect('redefinir_senha', token=token)
            
            # Redefine a senha
            user = recuperacao.user
            user.set_password(nova_senha)
            user.save()
            
            # Marca token como usado
            recuperacao.usado = True
            recuperacao.save()
            
            messages.success(request, 'Senha redefinida com sucesso! Faca login.')
            return redirect('login')
        
        context = {
            'token': token,
            'email': recuperacao.user.email,
        }
        return render(request, 'usuarios/redefinir_senha.html', context)
        
    except RecuperacaoSenha.DoesNotExist:
        messages.error(request, 'Link invalido!')
        return redirect('login')
    
@login_required
def redirecionar_dashboard(request):
    """Redireciona o usuário para o dashboard correto baseado no seu tipo"""
    
    # Verifica se é professor
    if request.user.groups.filter(name='Professores').exists():
        return redirect('admin_dashboard:professor_dashboard')
    
    # Verifica se é admin/staff
    if request.user.is_staff:
        return redirect('admin_dashboard:dashboard')
    
    # Caso contrário, é responsável/aluno
    return redirect('dashboard')

@login_required
def cobrancas_espetaculos(request):
    from django.db.models import Q, Prefetch
    from espetaculo.models import CobrancaEspetaculo, ParcelaCobrancaEspetaculo

    cobrancas = (
        CobrancaEspetaculo.objects
        .select_related(
            'participacao',
            'participacao__aluna',
            'participacao__aluna__responsavel',
            'participacao__aluna__usuario',
            'participacao__espetaculo',
        )
        .prefetch_related(
            Prefetch(
                'parcelas',
                queryset=ParcelaCobrancaEspetaculo.objects.order_by('numero_parcela')
            )
        )
        .filter(
            Q(participacao__aluna__responsavel=request.user) |
            Q(
                participacao__aluna__tipo_aluna='adulto',
                participacao__aluna__usuario=request.user
            ),
            ativo=True,
        )
        .distinct()
        .order_by('-criado_em')
    )

    context = {
        'cobrancas': cobrancas,
        'total_cobrancas': cobrancas.count(),
    }
    return render(request, 'usuarios/cobrancas_espetaculos.html', context)
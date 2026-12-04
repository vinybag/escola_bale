"""Página de pagamento sem login (link assinado dos avisos de mensalidade)."""

from datetime import date, timedelta
from decimal import Decimal
from io import StringIO
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.test import Client, override_settings
from django.urls import reverse

from . import link_pagamento
from .models import Mensalidade
from .tests_cobranca_unica import Base, ESTATICOS, D

ASAAS = 'pagamentos.link_pagamento.AsaasAPI'
QR = {'payload': '00020126PIXCOPIAECOLA', 'encodedImage': 'QUJD', 'expirationDate': '2026-12-31'}


def asaas_falso(criar=None, consultar=None):
    falso = mock.MagicMock()
    falso.criar_cobranca_pix.return_value = criar or {'id': 'pay_1', 'status': 'PENDING', 'value': 203.5, 'customer': 'cus_1'}
    falso.consultar_cobranca.return_value = consultar
    falso.obter_qrcode_pix.return_value = QR

    return falso


@ESTATICOS
class LinkPagamentoBase(Base):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.a = self.mensalidade('Ana', '110')
        self.b = self.mensalidade('Bia', '93.50')
        self.url = reverse('pagar_por_link', args=[link_pagamento.gerar_token(self.a)])
        self.cliente = Client()  # sem login

    def abrir(self, falso, url=None):
        with mock.patch(ASAAS, return_value=falso):
            return self.cliente.get(url or self.url)


class TokenTests(LinkPagamentoBase):
    def test_token_volta_para_a_mesma_mensalidade(self):
        self.assertEqual(link_pagamento.mensalidade_do_token(link_pagamento.gerar_token(self.a)), self.a)

    def test_token_adulterado_ou_lixo_nao_abre(self):
        token = link_pagamento.gerar_token(self.a)

        self.assertIsNone(link_pagamento.mensalidade_do_token(token[:-3] + 'xyz'))
        self.assertIsNone(link_pagamento.mensalidade_do_token('lixo'))
        self.assertIsNone(link_pagamento.mensalidade_do_token(''))

    def test_token_de_outro_uso_nao_vale(self):
        from django.core import signing
        falso = signing.dumps({'m': self.a.pk}, salt='outro-uso')

        self.assertIsNone(link_pagamento.mensalidade_do_token(falso))

    @override_settings(LINK_PAGAMENTO_VALIDADE_DIAS=-1)
    def test_link_vencido_nao_abre(self):
        self.assertIsNone(link_pagamento.mensalidade_do_token(link_pagamento.gerar_token(self.a)))

    def test_url_usa_o_endereco_do_site(self):
        with override_settings(SITE_URL='https://escola.exemplo.com'):
            self.assertTrue(link_pagamento.url_pagamento(self.a).startswith('https://escola.exemplo.com/pagamentos/link/'))


class PaginaTests(LinkPagamentoBase):
    def test_abre_sem_login_e_mostra_pix_com_selo_de_seguranca(self):
        resposta = self.abrir(asaas_falso())

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'Pagamento 100% Seguro')
        self.assertContains(resposta, '00020126PIXCOPIAECOLA')
        self.assertContains(resposta, 'Copiar Código PIX')
        self.assertContains(resposta, 'Ana e Bia')
        self.assertContains(resposta, 'R$ 203,50')  # um Pix só para as duas filhas
        self.assertEqual(resposta['Referrer-Policy'], 'no-referrer')
        self.assertIn('noindex', resposta['X-Robots-Tag'])

    def test_nao_mostra_cpf_telefone_nem_email(self):
        texto = self.abrir(asaas_falso()).content.decode()

        for segredo in ('529.982.247-25', '11999990000', 'mae@x.com'):
            self.assertNotIn(segredo, texto)

    def test_gera_um_unico_pix_para_as_duas_e_guarda_o_pagamento(self):
        falso = asaas_falso()
        self.abrir(falso)

        self.assertEqual(falso.criar_cobranca_pix.call_count, 1)
        self.assertEqual(falso.criar_cobranca_pix.call_args.kwargs['valor'], D('203.50'))
        self.assertEqual(set(Mensalidade.objects.values_list('asaas_payment_id', flat=True)), {'pay_1'})

    def test_reaproveita_o_pix_existente_quando_o_valor_bate(self):
        Mensalidade.objects.update(asaas_payment_id='pay_velho')
        falso = asaas_falso(consultar={'id': 'pay_velho', 'status': 'PENDING', 'value': 203.5})

        resposta = self.abrir(falso)

        self.assertEqual(falso.criar_cobranca_pix.call_count, 0)
        self.assertContains(resposta, '00020126PIXCOPIAECOLA')

    def test_valor_diferente_gera_novo_pix(self):
        Mensalidade.objects.update(asaas_payment_id='pay_velho')
        falso = asaas_falso(consultar={'id': 'pay_velho', 'status': 'PENDING', 'value': 100})

        self.abrir(falso)

        self.assertEqual(falso.criar_cobranca_pix.call_count, 1)

    def test_pix_ja_recebido_baixa_e_mostra_confirmado(self):
        Mensalidade.objects.update(asaas_payment_id='pay_velho')
        falso = asaas_falso(consultar={'id': 'pay_velho', 'status': 'RECEIVED', 'value': 203.5})

        resposta = self.abrir(falso)

        self.assertContains(resposta, 'Pagamento confirmado')
        self.assertEqual(set(Mensalidade.objects.values_list('status', flat=True)), {'pago'})
        self.assertEqual(falso.criar_cobranca_pix.call_count, 0)

    def test_mensalidade_ja_paga_nao_chama_o_asaas(self):
        Mensalidade.objects.update(status='pago', data_pagamento=date.today())
        falso = asaas_falso()

        resposta = self.abrir(falso)

        self.assertContains(resposta, 'Pagamento confirmado')
        self.assertNotContains(resposta, 'Copiar Código PIX')
        self.assertEqual(falso.criar_cobranca_pix.call_count, 0)

    def test_mensalidade_cancelada(self):
        Mensalidade.objects.update(status='cancelado')

        resposta = self.abrir(asaas_falso())

        self.assertContains(resposta, 'foi cancelada')
        self.assertNotContains(resposta, 'Copiar Código PIX')

    def test_link_invalido_da_404_e_oferece_o_login(self):
        resposta = self.abrir(asaas_falso(), url=reverse('pagar_por_link', args=['abc']))

        self.assertEqual(resposta.status_code, 404)
        self.assertContains(resposta, 'não está mais disponível', status_code=404)
        self.assertContains(resposta, reverse('login'), status_code=404)

    def test_erro_do_asaas_mostra_mensagem_simples_sem_detalhes(self):
        falso = asaas_falso()
        falso.criar_cobranca_pix.return_value = {'error': {'detalhe': 'segredo-interno'}}

        resposta = self.abrir(falso)

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'Não foi possível gerar o código PIX')
        self.assertNotContains(resposta, 'segredo-interno')

    def test_excecao_no_asaas_nao_derruba_a_pagina(self):
        falso = asaas_falso()
        falso.criar_cobranca_pix.side_effect = RuntimeError('boom')

        self.assertContains(self.abrir(falso), 'Não foi possível gerar o código PIX')

    def test_so_aceita_get(self):
        self.assertEqual(self.cliente.post(self.url).status_code, 405)

    def test_limite_de_aberturas_por_endereco(self):
        with mock.patch('pagamentos.views_link.LIMITE_PAGINA', 3):
            codigos = [self.abrir(asaas_falso()).status_code for _ in range(5)]

        self.assertEqual(codigos, [200, 200, 200, 429, 429])

    def test_funciona_junto_com_o_pagamento_pelo_login(self):
        self.abrir(asaas_falso())
        self.cliente.login(username='mae', password='x')

        # quem já pagou pelo link vê "pago" também na conta
        Mensalidade.objects.update(status='pago', data_pagamento=date.today())
        resposta = self.cliente.get(reverse('pagar', args=[self.a.pk]))

        self.assertEqual(resposta.status_code, 302)


class StatusTests(LinkPagamentoBase):
    def setUp(self):
        super().setUp()
        Mensalidade.objects.update(asaas_payment_id='pay_1')
        self.url_status = reverse('status_por_link', args=[link_pagamento.gerar_token(self.a)])

    def consultar(self, falso):
        cache.clear()
        with mock.patch(ASAAS, return_value=falso):
            return self.cliente.get(self.url_status).json()

    def test_pendente(self):
        self.assertEqual(self.consultar(asaas_falso(consultar={'status': 'PENDING'})), {'status': 'pending'})

    def test_recebido_baixa_as_duas_e_avisa_a_pagina(self):
        resposta = self.consultar(asaas_falso(consultar={'status': 'RECEIVED'}))

        self.assertEqual(resposta, {'status': 'paid'})
        self.assertEqual(set(Mensalidade.objects.values_list('status', flat=True)), {'pago'})
        self.assertEqual(set(Mensalidade.objects.values_list('forma_pagamento', flat=True)), {'pix'})

    def test_baixa_feita_pelo_webhook_aparece_sem_consultar_o_asaas(self):
        Mensalidade.objects.update(status='pago', data_pagamento=date.today())
        falso = asaas_falso()

        self.assertEqual(self.consultar(falso), {'status': 'paid'})
        falso.consultar_cobranca.assert_not_called()

    def test_nao_consulta_o_asaas_mais_de_uma_vez_a_cada_poucos_segundos(self):
        falso = asaas_falso(consultar={'status': 'PENDING'})
        cache.clear()

        with mock.patch(ASAAS, return_value=falso):
            for _ in range(4):
                self.cliente.get(self.url_status)

        self.assertEqual(falso.consultar_cobranca.call_count, 1)

    def test_token_invalido(self):
        resposta = self.cliente.get(reverse('status_por_link', args=['lixo']))

        self.assertEqual(resposta.status_code, 404)


class AvisosComLinkTests(LinkPagamentoBase):
    def rodar(self, resultados=None):
        with mock.patch(
            'pagamentos.management.commands.enviar_avisos_mensalidades.enviar_whatsapp_template',
            side_effect=resultados or (lambda *a, **k: (200, {})),
        ) as envio:
            call_command('enviar_avisos_mensalidades', stdout=StringIO())

        return envio

    def amanha(self):
        Mensalidade.objects.update(data_vencimento=date.today() + timedelta(days=1))

    def test_desligado_o_aviso_e_o_de_sempre(self):
        self.amanha()

        envio = self.rodar()

        self.assertEqual(envio.call_count, 1)
        self.assertEqual(envio.call_args[0][1], 'aviso_vencimento_amanha')
        self.assertEqual(len(envio.call_args[0][2]), 5)

    @override_settings(WHATSAPP_AVISOS_COM_LINK=True, SITE_URL='https://escola.exemplo.com')
    def test_ligado_leva_o_link_no_ultimo_parametro(self):
        self.amanha()

        envio = self.rodar()

        self.assertEqual(envio.call_count, 1)
        _, modelo, parametros = envio.call_args[0]
        self.assertEqual(modelo, 'aviso_vencimento_amanha_link')
        self.assertEqual(len(parametros), 6)
        self.assertTrue(parametros[-1].startswith('https://escola.exemplo.com/pagamentos/link/'))

        # o link do aviso abre a página de pagamento das duas filhas
        caminho = parametros[-1].replace('https://escola.exemplo.com', '')
        resposta = self.abrir(asaas_falso(), url=caminho)
        self.assertContains(resposta, 'Ana e Bia')

    @override_settings(WHATSAPP_AVISOS_COM_LINK=True)
    def test_atraso_tambem_leva_o_link(self):
        Mensalidade.objects.update(data_vencimento=date.today() - timedelta(days=3))

        envio = self.rodar()

        _, modelo, parametros = envio.call_args[0]
        self.assertEqual(modelo, 'aviso_atraso_link')
        self.assertEqual(len(parametros), 7)
        self.assertIn('/pagamentos/link/', parametros[-1])

    @override_settings(WHATSAPP_AVISOS_COM_LINK=True)
    def test_se_o_template_com_link_falhar_envia_o_de_sempre(self):
        self.amanha()

        envio = self.rodar(resultados=[(400, {'error': 'template não aprovado'}), (200, {})])

        self.assertEqual([c[0][1] for c in envio.call_args_list], ['aviso_vencimento_amanha_link', 'aviso_vencimento_amanha'])
        self.assertEqual(set(Mensalidade.objects.values_list('ultimo_aviso_enviado', flat=True)), {'vencimento_amanha'})

    @override_settings(WHATSAPP_AVISOS_COM_LINK=True)
    def test_rodar_de_novo_nao_repete(self):
        self.amanha()
        self.rodar()

        self.assertEqual(self.rodar().call_count, 0)

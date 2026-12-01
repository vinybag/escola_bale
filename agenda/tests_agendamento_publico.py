"""
Agendamento público de aula experimental: erros não apagam o que a pessoa
digitou, dados inválidos não viram erro 500, envio repetido não cria
agendamentos duplicados e o PIX tenta de novo quando o QR Code demora.
"""

import datetime as dt
from unittest import mock

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from agenda.models import Agendamento, ConfiguracaoAgendamento
from usuarios.models import Turma

STORAGES_TESTE = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {
        'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'
    },
}

DIAS = ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado']


def proxima_data(dia):
    data = dt.date.today() + dt.timedelta(days=1)

    while data.weekday() != DIAS.index(dia):
        data += dt.timedelta(days=1)

    return data


QR_OK = {'payload': 'PIX-COPIA-E-COLA', 'encodedImage': '', 'expirationDate': ''}
COBRANCA = {'id': 'pay_1', 'status': 'PENDING', 'customer': 'cus_1', 'value': 25}


@override_settings(STORAGES=STORAGES_TESTE, ASAAS_API_KEY='x', DEMO_MODE=False)
class AgendamentoPublicoTests(TestCase):
    def setUp(self):
        self.turma = Turma.objects.create(
            nome='Ballet Infantil', dia_semana='Quarta',
            horario=dt.time(17, 0), ativa=True, disponivel_experimental=True,
        )
        self.configuracao = ConfiguracaoAgendamento.obter()
        self.url = reverse('agendar')

    def dados(self, **extra):
        dados = {
            'nome_responsavel': 'Maria Souza', 'nome_aluna': 'Ana Souza',
            'idade_aluna': '7', 'email': 'maria@example.com',
            'telefone': '(21) 99999-9999', 'aula': str(self.turma.id),
            'data': str(proxima_data('Quarta')),
        }
        dados.update(extra)
        return dados

    # ---------- erros mantêm o que foi digitado ----------

    def test_sem_turma_mantem_os_dados_digitados(self):
        resposta = self.client.post(self.url, self.dados(aula=''))

        self.assertContains(resposta, 'Selecione uma aula válida.')
        self.assertContains(resposta, 'value="Maria Souza"')
        self.assertContains(resposta, 'value="maria@example.com"')
        self.assertEqual(Agendamento.objects.count(), 0)

    def test_data_em_outro_dia_da_semana_mantem_os_dados(self):
        resposta = self.client.post(
            self.url, self.dados(data=str(proxima_data('Quinta')))
        )

        self.assertContains(resposta, 'não corresponde ao dia da aula')
        self.assertContains(resposta, 'value="Ana Souza"')
        self.assertContains(resposta, 'value="%s"' % self.turma.id)
        self.assertEqual(Agendamento.objects.count(), 0)

    def test_data_minima_do_campo_vai_no_formato_certo(self):
        resposta = self.client.get(self.url)

        self.assertContains(resposta, 'min="%s"' % dt.date.today().isoformat())

    # ---------- dados inválidos não viram erro 500 ----------

    def test_dados_invalidos_voltam_com_mensagem(self):
        casos = {
            'idade_aluna': ['7.5', '-1', '1e1', '', '999', 'abc'],
            'email': ['sem-arroba', ''],
            'telefone': ['123', '1' * 25],
            'nome_aluna': ['', 'x' * 101],
            'nome_responsavel': ['   '],
        }

        for campo, valores in casos.items():
            for valor in valores:
                with self.subTest(campo=campo, valor=valor):
                    resposta = self.client.post(
                        self.url, self.dados(**{campo: valor})
                    )

                    self.assertEqual(resposta.status_code, 200)
                    self.assertContains(resposta, 'id="form-agendamento"')
                    self.assertEqual(Agendamento.objects.count(), 0)

    def test_telefone_com_ddi_e_formatacao_continua_valendo(self):
        with mock.patch('agenda.views.AsaasAPI'):
            resposta = self.client.post(
                self.url, self.dados(telefone='+55 (21) 99999-9999')
            )

        self.assertEqual(resposta.status_code, 302)
        self.assertEqual(Agendamento.objects.count(), 1)

    # ---------- envio repetido não duplica ----------

    def test_envio_repetido_nao_cria_outro_agendamento_pendente(self):
        primeira = self.client.post(self.url, self.dados())
        segunda = self.client.post(self.url, self.dados())

        self.assertEqual(Agendamento.objects.count(), 1)
        self.assertEqual(primeira.url, segunda.url)

    def test_envio_repetido_ignora_maiusculas_no_email_e_nome(self):
        self.client.post(self.url, self.dados())
        self.client.post(
            self.url,
            self.dados(email='MARIA@example.com', nome_aluna='ana souza'),
        )

        self.assertEqual(Agendamento.objects.count(), 1)

    def test_outra_data_ou_outra_aluna_continua_sendo_novo_agendamento(self):
        self.client.post(self.url, self.dados())
        self.client.post(
            self.url,
            self.dados(data=str(proxima_data('Quarta') + dt.timedelta(days=7))),
        )
        self.client.post(self.url, self.dados(nome_aluna='Bia Souza'))

        self.assertEqual(Agendamento.objects.count(), 3)

    def test_reenvio_atualiza_telefone_e_valor_enquanto_nao_ha_cobranca(self):
        self.client.post(self.url, self.dados())
        self.configuracao.valor_aula_experimental = 30
        self.configuracao.save()
        self.client.post(self.url, self.dados(telefone='(21) 98888-7777'))

        agendamento = Agendamento.objects.get()

        self.assertEqual(agendamento.telefone, '(21) 98888-7777')
        self.assertEqual(float(agendamento.valor), 30.0)

    def test_aula_gratuita_enviada_duas_vezes_cria_um_so(self):
        self.configuracao.campanha_gratuita_ativa = True
        self.configuracao.save()

        with mock.patch('agenda.views.criar_evento_se_necessario'):
            primeira = self.client.post(self.url, self.dados())
            segunda = self.client.post(self.url, self.dados())

        self.assertEqual(Agendamento.objects.count(), 1)
        self.assertEqual(Agendamento.objects.get().status_pagamento, 'gratuito')
        self.assertEqual(primeira.url, segunda.url)

    def test_pendente_antigo_nao_bloqueia_quando_a_turma_vira_gratuita(self):
        self.client.post(self.url, self.dados())
        self.configuracao.campanha_gratuita_ativa = True
        self.configuracao.save()

        with mock.patch('agenda.views.criar_evento_se_necessario'):
            self.client.post(self.url, self.dados())

        self.assertEqual(
            Agendamento.objects.filter(status_pagamento='gratuito').count(), 1
        )

    def test_agendamento_ja_pago_vai_direto_para_a_confirmacao(self):
        self.client.post(self.url, self.dados())
        agendamento = Agendamento.objects.get()
        agendamento.status_pagamento = 'pago'
        agendamento.save()

        with mock.patch('agenda.views.criar_evento_se_necessario'):
            resposta = self.client.post(self.url, self.dados())

        self.assertEqual(
            resposta.url, reverse('confirmacao', args=[agendamento.id])
        )
        self.assertEqual(Agendamento.objects.count(), 1)

    # ---------- PIX ----------

    @mock.patch('agenda.views.time.sleep')
    @mock.patch('agenda.views.AsaasAPI')
    def test_qrcode_demorando_e_tentado_de_novo(self, asaas, dormir):
        cliente = asaas.return_value
        cliente.criar_cobranca_pix.return_value = COBRANCA
        cliente.obter_qrcode_pix.side_effect = [None, None, QR_OK]

        resposta = self.client.post(self.url, self.dados(), follow=True)

        self.assertContains(resposta, 'PIX-COPIA-E-COLA')
        self.assertEqual(cliente.obter_qrcode_pix.call_count, 3)
        self.assertEqual(dormir.call_count, 2)

    @mock.patch('agenda.views.time.sleep')
    @mock.patch('agenda.views.AsaasAPI')
    def test_qrcode_que_nunca_vem_mostra_tentar_novamente(self, asaas, dormir):
        cliente = asaas.return_value
        cliente.criar_cobranca_pix.return_value = COBRANCA
        cliente.obter_qrcode_pix.return_value = None

        resposta = self.client.post(self.url, self.dados(), follow=True)

        self.assertContains(resposta, 'Tentar Novamente')
        self.assertEqual(Agendamento.objects.get().asaas_payment_id, 'pay_1')

    @mock.patch('agenda.views.time.sleep')
    @mock.patch('agenda.views.AsaasAPI')
    def test_reenvio_depois_de_falha_no_pix_reaproveita_a_cobranca(self, asaas, dormir):
        cliente = asaas.return_value
        cliente.criar_cobranca_pix.return_value = COBRANCA
        cliente.obter_qrcode_pix.return_value = None
        self.client.post(self.url, self.dados(), follow=True)

        cliente.consultar_cobranca.return_value = {'status': 'PENDING'}
        cliente.obter_qrcode_pix.return_value = QR_OK
        resposta = self.client.post(self.url, self.dados(), follow=True)

        self.assertContains(resposta, 'PIX-COPIA-E-COLA')
        self.assertEqual(Agendamento.objects.count(), 1)
        self.assertEqual(cliente.criar_cobranca_pix.call_count, 1)

    # ---------- tela ----------

    def test_pagina_trava_o_botao_e_empilha_colunas_no_celular(self):
        resposta = self.client.get(self.url)

        self.assertContains(resposta, 'id="botao-agendar"')
        self.assertContains(resposta, 'ag-duas-colunas')
        self.assertContains(resposta, 'data-dia="Quarta"')


@override_settings(STORAGES=STORAGES_TESTE)
class AgendamentoLogadoTests(TestCase):
    def test_envio_repetido_logado_nao_duplica(self):
        turma = Turma.objects.create(
            nome='Ballet', dia_semana='Quarta', horario=dt.time(17, 0),
            ativa=True, disponivel_experimental=True,
        )
        usuario = User.objects.create_user(
            'mae', 'mae@example.com', 'senha-forte-123'
        )
        self.client.force_login(usuario)
        dados = {
            'aluna_id': 'responsavel', 'aula': str(turma.id),
            'data': str(proxima_data('Quarta')),
        }

        with mock.patch('agenda.views.criar_evento_se_necessario'):
            primeira = self.client.post(reverse('agendar_aluna'), dados)
            segunda = self.client.post(reverse('agendar_aluna'), dados)

        self.assertEqual(Agendamento.objects.count(), 1)
        self.assertEqual(primeira.url, segunda.url)

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from pagamentos.models import Mensalidade
from pagamentos.views import marcar_cobranca_como_paga
from usuarios.models import Aluna


@override_settings(STORAGES={
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
})
class ValorPagoTests(TestCase):
    def setUp(self):
        self.adm = User.objects.create_user('adm', password='x', is_staff=True)
        self.hoje = timezone.localdate()

    def mensalidade(self, nome='Ana', atraso=3):
        aluna = Aluna.objects.create(nome=nome, ativa=True, responsavel=self.adm)
        return Mensalidade.objects.create(
            aluna=aluna, responsavel=self.adm, mes_referencia=self.hoje.replace(day=1),
            valor=Decimal('100'), data_vencimento=self.hoje - timedelta(days=atraso),
        )

    def test_baixa_sem_valor_do_asaas_guarda_a_multa(self):
        m = self.mensalidade()
        marcar_cobranca_como_paga([m], 'pix', 'p1')
        m.refresh_from_db()
        self.assertEqual(m.valor_pago, Decimal('110.00'))
        self.assertEqual(m.valor_atualizado, Decimal('110.00'))
        self.assertEqual(m.acrescimo_atraso, Decimal('10.00'))

    def test_vale_o_total_recebido_no_asaas_rateado(self):
        itens = [self.mensalidade('Ana'), self.mensalidade('Bia')]
        marcar_cobranca_como_paga(itens, 'pix', 'p1', 200.00)
        self.assertEqual([m.valor_pago for m in itens], [Decimal('100.00')] * 2)
        # aviso repetido do Asaas não muda o que já foi registrado
        marcar_cobranca_como_paga(itens, 'pix', 'p1', 220.00)
        self.assertEqual(itens[0].valor_pago, Decimal('100.00'))

    def test_baixa_antiga_e_estimada_sem_gravar(self):
        m = self.mensalidade(atraso=12)
        m.data_pagamento = timezone.now()
        m.save()
        m.refresh_from_db()
        self.assertIsNone(m.valor_pago)
        self.assertEqual(m.valor_atualizado, Decimal('115.00'))
        self.assertTrue(m.pagamento_estimado)

    def test_baixa_manual_pela_tela(self):
        m = self.mensalidade()
        url = reverse('admin_dashboard:mensalidade_editar', args=[m.pk])
        dados = {
            'mes_referencia': f'{m.mes_referencia:%Y-%m}', 'data_vencimento': str(m.data_vencimento),
            'data_pagamento': str(self.hoje), 'valor': '100', 'status': 'pago',
        }
        for informado, esperado in (('', '110.00'), ('100', '100.00')):
            self.client.force_login(self.adm)
            self.client.post(url, {**dados, 'valor_pago': informado}, secure=True)
            m.refresh_from_db()
            self.assertEqual(m.valor_pago, Decimal(esperado))

        self.assertContains(self.client.get(url, secure=True), 'value="100.00"')
        self.assertContains(self.client.get(reverse('admin_dashboard:mensalidades_list'), secure=True), 'Valor pago')

        self.client.post(url, {**dados, 'status': 'pendente'}, secure=True)
        m.refresh_from_db()
        self.assertIsNone(m.valor_pago)

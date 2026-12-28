from datetime import date, timedelta
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.feriados import ler_feriados_municipais, pascoa, proximo_dia_util
from core.models import ConfiguracaoEscola
from pagamentos.models import Mensalidade
from usuarios.models import Aluna

PIEDADE = 3537800


class DiaUtilTests(TestCase):
    def test_fim_de_semana(self):
        self.assertEqual(proximo_dia_util(date(2027, 1, 10)), date(2027, 1, 11))
        self.assertEqual(proximo_dia_util(date(2027, 1, 9)), date(2027, 1, 11))
        self.assertEqual(proximo_dia_util(date(2027, 1, 8)), date(2027, 1, 8))

    def test_feriados_moveis(self):
        self.assertEqual(pascoa(2027), date(2027, 3, 28))
        self.assertEqual(proximo_dia_util(date(2027, 2, 8)), date(2027, 2, 10))   # Carnaval
        self.assertEqual(proximo_dia_util(date(2027, 3, 26)), date(2027, 3, 29))  # Sexta-feira Santa
        self.assertEqual(proximo_dia_util(date(2027, 5, 27)), date(2027, 5, 28))  # Corpus Christi

    def test_estadual_e_municipal(self):
        self.assertEqual(proximo_dia_util(date(2027, 7, 9)), date(2027, 7, 9))
        self.assertEqual(proximo_dia_util(date(2027, 7, 9), 'SP'), date(2027, 7, 12))
        municipais = ler_feriados_municipais('20/05 Aniversário\n07/06/2027 Só este ano')
        self.assertEqual(proximo_dia_util(date(2027, 5, 20), 'SP', municipais), date(2027, 5, 21))
        self.assertEqual(proximo_dia_util(date(2027, 6, 7), 'SP', municipais), date(2027, 6, 8))
        self.assertEqual(proximo_dia_util(date(2028, 6, 7), 'SP', municipais), date(2028, 6, 7))

    def test_virada_de_mes(self):
        self.assertEqual(proximo_dia_util(date(2027, 1, 31)), date(2027, 2, 1))

    def test_linha_invalida(self):
        for texto in ('31/02 Errado', 'aniversário', '20-05'):
            with self.assertRaises(ValueError):
                ler_feriados_municipais(texto)


class GeracaoEAjusteTests(TestCase):
    def setUp(self):
        self.pai = User.objects.create_user('pai', password='x')
        self.aluna = Aluna.objects.create(
            nome='Ana', ativa=True, responsavel=self.pai, dia_vencimento=10,
            valor_mensalidade=Decimal('100'), gerar_mensalidade_automatica=True,
        )

    def test_comando_manual_gera_no_dia_util_e_sem_multa(self):
        call_command('gerar_mensalidades', ano=2027, mes=1, stdout=StringIO())
        m = Mensalidade.objects.get()
        self.assertEqual(m.data_vencimento, date(2027, 1, 11))
        for hoje, esperado in ((date(2027, 1, 11), '0.00'), (date(2027, 1, 12), '10.00')):
            with patch('pagamentos.models.date') as relogio:
                relogio.today.return_value = hoje
                self.assertEqual(m.acrescimo_atraso, Decimal(esperado))

    def test_comando_automatico_gera_no_dia_util(self):
        with patch('pagamentos.management.commands.gera_mensalidades_auto.date', wraps=date) as relogio:
            relogio.today.return_value = date(2026, 12, 25)
            call_command('gera_mensalidades_auto', stdout=StringIO())
        self.assertEqual(Mensalidade.objects.get().data_vencimento, date(2027, 1, 11))

    def test_ajuste_so_grava_com_aplicar_e_ignora_vencidas_e_pagas(self):
        hoje = timezone.localdate()
        sabado = hoje + timedelta(days=(5 - hoje.weekday()) % 7 + 70)
        sabado_antigo = sabado - timedelta(days=700)

        def criar(mes, vencimento, **extra):
            return Mensalidade.objects.create(
                aluna=self.aluna, responsavel=self.pai, mes_referencia=mes,
                valor=Decimal('100'), data_vencimento=vencimento, **extra,
            )

        futura = criar(date(2027, 1, 1), sabado)
        vencida = criar(date(2025, 1, 1), sabado_antigo)
        paga = criar(date(2027, 2, 1), sabado, data_pagamento=timezone.now())

        call_command('ajustar_vencimentos_dia_util', stdout=StringIO())
        futura.refresh_from_db()
        self.assertEqual(futura.data_vencimento, sabado)

        call_command('ajustar_vencimentos_dia_util', '--aplicar', stdout=StringIO())
        for m in (futura, vencida, paga):
            m.refresh_from_db()
        self.assertGreater(futura.data_vencimento, sabado)
        self.assertLess(futura.data_vencimento.weekday(), 5)
        self.assertEqual(vencida.data_vencimento, sabado_antigo)
        self.assertEqual(paga.data_vencimento, sabado)


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class TelaDeLocalTests(TestCase):
    def setUp(self):
        User.objects.create_user('adm', password='x', is_staff=True)
        self.client.login(username='adm', password='x')
        self.url = reverse('admin_dashboard:configuracoes_site')

    def test_sugere_salva_e_nao_apaga_o_conteudo_do_site(self):
        antes = ConfiguracaoEscola.obter().endereco
        cidades = self.client.get(reverse('admin_dashboard:configuracoes_cidades', args=['SP']), secure=True).json()['cidades']
        piedade = next(c for c in cidades if c['codigo'] == PIEDADE)
        self.assertIn('20/05', piedade['feriados'])

        self.client.post(self.url, {
            'acao': 'local', 'estado': 'SP', 'cidade_ibge': PIEDADE, 'feriados_municipais': '20/05 Aniversário',
        }, secure=True)
        config = ConfiguracaoEscola.obter()
        self.assertEqual((config.estado, config.cidade_ibge), ('SP', PIEDADE))
        self.assertEqual(config.endereco, antes)
        self.assertContains(self.client.get(self.url, secure=True), 'Piedade')

    def test_recusa_cidade_de_outro_estado(self):
        self.client.post(self.url, {'acao': 'local', 'estado': 'RJ', 'cidade_ibge': PIEDADE}, secure=True)
        self.assertEqual(ConfiguracaoEscola.obter().estado, '')

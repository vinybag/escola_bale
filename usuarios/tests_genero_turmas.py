"""
- Textos no masculino quando a tela é sobre um aluno em particular (no geral continua "alunas").
- Painel e perfil do responsável mostram a(s) turma(s) de cada aluna.
- Pagamento da mensalidade diz a que turma(s) ela se refere.
"""

import datetime as dt
from decimal import Decimal

from django.contrib.auth.models import User
from django.template import Context, Template
from django.test import TestCase, override_settings
from django.urls import reverse

from pagamentos import cobranca
from pagamentos.models import Mensalidade
from usuarios.models import Aluna, Perfil, Turma

STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}


def turma(nome, ativa=True):
    return Turma.objects.create(nome=nome, dia_semana='Quarta', horario=dt.time(17, 0), ativa=ativa)


def mensalidade(aluna, responsavel, valor='100'):
    return Mensalidade.objects.create(
        aluna=aluna, responsavel=responsavel, mes_referencia=dt.date(2026, 12, 1),
        valor=Decimal(valor), data_vencimento=dt.date(2026, 12, 10),
    )


class FiltroGeneroTests(TestCase):
    def renderizar(self, aluna):
        return Template('{% load genero %}{{ a|mf:"aluno,aluna" }}').render(Context({'a': aluna}))

    def test_masculino_vira_aluno(self):
        self.assertEqual(self.renderizar(Aluna(nome='Davi', genero='M')), 'aluno')

    def test_feminino_outro_vazio_e_sem_pessoa_ficam_aluna(self):
        for genero in ('F', 'O', '', None):
            self.assertEqual(self.renderizar(Aluna(nome='X', genero=genero)), 'aluna', genero)
        self.assertEqual(self.renderizar(None), 'aluna')


class TurmasDaAlunaTests(TestCase):
    def setUp(self):
        self.aluna = Aluna.objects.create(nome='Ana')

    def test_sem_turma(self):
        self.assertEqual(self.aluna.turmas_texto, '')
        self.assertEqual(self.aluna.referente_texto, '')
        self.assertEqual(self.aluna.rotulo_turmas, 'Turma')

    def test_uma_duas_e_tres_turmas(self):
        self.aluna.turmas.add(turma('Balé'))
        self.assertEqual(self.aluna.turmas_texto, 'Balé')
        self.assertEqual(self.aluna.referente_texto, 'à turma Balé')
        self.assertEqual(self.aluna.rotulo_turmas, 'Turma')

        self.aluna.turmas.add(turma('Ginástica'))
        self.assertEqual(self.aluna.turmas_texto, 'Balé e Ginástica')
        self.assertEqual(self.aluna.referente_texto, 'às turmas Balé e Ginástica')
        self.assertEqual(self.aluna.rotulo_turmas, 'Turmas')

        self.aluna.turmas.add(turma('Jazz'))
        self.assertEqual(self.aluna.turmas_texto, 'Balé, Ginástica e Jazz')

    def test_turma_inativa_nao_aparece(self):
        self.aluna.turmas.add(turma('Balé'), turma('Antiga', ativa=False))

        self.assertEqual(self.aluna.turmas_texto, 'Balé')
        self.assertEqual(self.aluna.rotulo_turmas, 'Turma')


@override_settings(STORAGES=STORAGES)
class TelasDoResponsavelTests(TestCase):
    def setUp(self):
        self.mae = User.objects.create_user('mae', email='mae@x.com', password='x', first_name='Maria')
        Perfil.objects.create(user=self.mae, is_responsavel=True, telefone='11999990000', cpf='529.982.247-25')
        self.client.force_login(self.mae)
        self.ana = Aluna.objects.create(
            nome='Ana', responsavel=self.mae, genero='F', data_nascimento=dt.date(2016, 1, 1))
        self.davi = Aluna.objects.create(
            nome='Davi', responsavel=self.mae, genero='M', data_nascimento=dt.date(2018, 1, 1))
        self.ana.turmas.add(turma('Balé'), turma('Ginástica'))
        self.davi.turmas.add(turma('Judô'))

    def test_painel_mostra_turmas_de_cada_aluna(self):
        resposta = self.client.get(reverse('dashboard'))

        self.assertContains(resposta, 'Turmas: Balé e Ginástica')
        self.assertContains(resposta, 'Turma: Judô')

    def test_perfil_mostra_turmas(self):
        resposta = self.client.get(reverse('perfil'))

        self.assertContains(resposta, 'Turmas: Balé e Ginástica')
        self.assertContains(resposta, 'Turma: Judô')

    def test_pagar_uma_aluna_diz_a_turma_e_concorda_no_masculino(self):
        m = mensalidade(self.davi, self.mae)

        resposta = self.client.get(reverse('pagar', args=[m.pk]))

        self.assertContains(resposta, 'mensalidade referente à turma Judô')
        self.assertContains(resposta, '<strong>Aluno:</strong> Davi')

    def test_pagar_aluna_com_duas_turmas(self):
        m = mensalidade(self.ana, self.mae)

        resposta = self.client.get(reverse('pagar', args=[m.pk]))

        self.assertContains(resposta, 'mensalidade referente às turmas Balé e Ginástica')
        self.assertContains(resposta, '<strong>Aluna:</strong> Ana')

    def test_pagar_varias_mostra_turmas_de_cada_uma(self):
        m = mensalidade(self.ana, self.mae)
        mensalidade(self.davi, self.mae, '80')

        resposta = self.client.get(reverse('pagar', args=[m.pk]))

        self.assertContains(resposta, 'Ana: R$ 100')
        self.assertContains(resposta, 'mensalidade referente às turmas Balé e Ginástica')
        self.assertContains(resposta, 'mensalidade referente à turma Judô')
        self.assertContains(resposta, '<strong>Alunas:</strong>')

    def test_lista_de_mensalidades_diz_a_turma(self):
        mensalidade(self.davi, self.mae)

        resposta = self.client.get(reverse('mensalidades'))

        self.assertContains(resposta, 'mensalidade referente à turma Judô')


class DescricaoDaCobrancaTests(TestCase):
    def setUp(self):
        self.mae = User.objects.create_user('mae', email='mae@x.com', password='x')

    def grupos(self):
        return cobranca.agrupar(Mensalidade.objects.all())

    def test_descricao_inclui_a_turma(self):
        ana = Aluna.objects.create(nome='Ana', responsavel=self.mae)
        ana.turmas.add(turma('Balé'), turma('Ginástica'))
        mensalidade(ana, self.mae)

        self.assertEqual(
            self.grupos()[0].descricao,
            'Mensalidade Ana (turmas Balé e Ginástica) - 12/2026',
        )

    def test_descricao_de_varias_alunas(self):
        ana = Aluna.objects.create(nome='Ana', responsavel=self.mae)
        ana.turmas.add(turma('Balé'))
        bia = Aluna.objects.create(nome='Bia', responsavel=self.mae)
        mensalidade(ana, self.mae)
        mensalidade(bia, self.mae)

        self.assertEqual(
            self.grupos()[0].descricao,
            'Mensalidade Ana (turma Balé) e Bia - 12/2026',
        )

    def test_todos_masculinos_viram_alunos(self):
        for nome in ('Davi', 'Caio'):
            mensalidade(Aluna.objects.create(nome=nome, responsavel=self.mae, genero='M'), self.mae)
        self.assertEqual(self.grupos()[0].rotulo_alunas, 'Alunos')

        mensalidade(Aluna.objects.create(nome='Eva', responsavel=self.mae, genero='F'), self.mae)
        self.assertEqual(self.grupos()[0].rotulo_alunas, 'Alunas')


@override_settings(STORAGES=STORAGES)
class TelasDoAdminTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user('adm', 'a@x.com', 'senha-forte-123', is_staff=True)
        self.client.force_login(self.admin)

    def test_detalhes_e_edicao_seguem_o_genero(self):
        davi = Aluna.objects.create(nome='Davi', genero='M')
        ana = Aluna.objects.create(nome='Ana', genero='F')

        for rota in ('aluna_detalhes', 'aluna_editar'):
            masculino = self.client.get(reverse('admin_dashboard:' + rota, args=[davi.pk])).content.decode()
            feminino = self.client.get(reverse('admin_dashboard:' + rota, args=[ana.pk])).content.decode()

            self.assertNotIn('da aluna', masculino, rota)  # nenhum texto no feminino
            self.assertNotIn('Aluna ativa', masculino, rota)
            self.assertIn('aluna', feminino, rota)

        detalhes = self.client.get(reverse('admin_dashboard:aluna_detalhes', args=[davi.pk]))
        self.assertContains(detalhes, 'Detalhes do aluno')
        self.assertContains(detalhes, 'Excluir Aluno')
        self.assertContains(detalhes, 'Aluno infantil')

        detalhes = self.client.get(reverse('admin_dashboard:aluna_detalhes', args=[ana.pk]))
        self.assertContains(detalhes, 'Detalhes da aluna')
        self.assertContains(detalhes, 'Excluir Aluna')

    def test_lista_de_alunas_continua_no_feminino_geral(self):
        Aluna.objects.create(nome='Davi', genero='M')

        resposta = self.client.get(reverse('admin_dashboard:alunas_list'))

        self.assertContains(resposta, '+ Nova Aluna')
        self.assertContains(resposta, 'presença deste aluno')


@override_settings(STORAGES=STORAGES)
class CardsEStatusPeloGeneroTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user('adm', 'a@x.com', 'senha-forte-123', is_staff=True)
        self.client.force_login(self.admin)
        self.davi = Aluna.objects.create(nome='Guilherme Waterman', genero='M')
        self.ana = Aluna.objects.create(nome='Ana Souza', genero='F')

    def lista(self):
        return self.client.get(reverse('admin_dashboard:alunas_list')).content.decode()

    def test_card_do_aluno_fica_no_masculino(self):
        pagina = self.lista()

        self.assertIn('>Aluno infantil</div>', pagina)
        self.assertIn('>Aluna infantil</div>', pagina)  # a Ana continua no feminino
        self.assertIn('class="aluna-card-status ativa">Ativo</span>', pagina)
        self.assertIn('class="aluna-card-status ativa">Ativa</span>', pagina)

    def test_aluno_adulto_e_inativo(self):
        self.davi.tipo_aluna = 'adulto'
        self.davi.ativa = False
        self.davi.save()

        pagina = self.lista()

        self.assertIn('>Aluno adulto</div>', pagina)
        self.assertIn('class="aluna-card-status inativa">Inativo</span>', pagina)
        self.assertNotIn('>Inativa</span>', pagina)

    def test_status_nos_detalhes_e_na_turma(self):
        detalhes = self.client.get(reverse('admin_dashboard:aluna_detalhes', args=[self.davi.pk]))
        self.assertContains(detalhes, 'Ativo')

        turma_ = turma('Judô')
        self.davi.turmas.add(turma_)
        self.ana.turmas.add(turma_)
        pagina = self.client.get(reverse('admin_dashboard:turma_detalhes', args=[turma_.pk])).content.decode()

        self.assertIn('Ativo', pagina)
        self.assertIn('Ativa', pagina)

    def test_criar_mensalidade_leva_o_genero_para_o_aviso(self):
        pagina = self.client.get(reverse('admin_dashboard:mensalidade_criar')).content.decode()

        self.assertIn('data-genero="M"', pagina)
        self.assertIn('data-genero="F"', pagina)

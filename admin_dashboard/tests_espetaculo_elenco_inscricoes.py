"""
Elenco e Inscrições Audição ficam dentro de cada espetáculo (botões na lista
de espetáculos), e os botões da lista nunca partem a palavra no celular.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from espetaculo.models import (
    ElencoPersonagem,
    Espetaculo,
    InscricaoAudicao,
    Personagem,
)
from usuarios.models import Aluna

STORAGES_TESTE = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {
        'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'
    },
}


def novo_espetaculo(titulo):
    return Espetaculo.objects.create(
        titulo=titulo,
        data_apresentacao=timezone.now() + timedelta(days=30),
    )


@override_settings(STORAGES=STORAGES_TESTE)
class ElencoEInscricoesDentroDoEspetaculoTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user(
            'admin', 'admin@example.com', 'senha-forte-123', is_staff=True
        )
        self.client.force_login(self.admin)
        self.antigo = novo_espetaculo('Espetáculo Antigo')
        self.atual = novo_espetaculo('Espetáculo Atual')

    # ---------- lista e menu ----------

    def test_lista_tem_os_seis_botoes_de_cada_espetaculo(self):
        resposta = self.client.get(reverse('admin_dashboard:espetaculos_list'))

        for nome in ('espetaculo_elenco', 'espetaculo_inscricoes_audicao'):
            for esp in (self.antigo, self.atual):
                self.assertContains(
                    resposta, reverse('admin_dashboard:' + nome, args=[esp.pk])
                )

        for texto in ('Maquiagens', 'Ingressos Vendidos', 'Participações',
                      'Elenco', 'Inscrições Audição', 'Editar'):
            self.assertContains(resposta, texto)

    def test_botoes_da_lista_nao_quebram_palavra(self):
        resposta = self.client.get(reverse('admin_dashboard:espetaculos_list'))

        self.assertContains(resposta, 'white-space: nowrap')
        self.assertContains(resposta, 'flex: 1 1 auto')

    def test_menu_lateral_nao_tem_mais_elenco_nem_inscricoes(self):
        resposta = self.client.get(reverse('admin_dashboard:espetaculos_list'))
        menu = resposta.content.decode().split('<nav')[1].split('</nav>')[0]

        self.assertNotIn('Inscrições Audição', menu)
        self.assertNotIn('>\n                    Elenco\n', menu)
        self.assertNotIn(reverse('admin_dashboard:personagens_list'), menu)
        self.assertNotIn(reverse('admin_dashboard:inscricoes_audicao'), menu)
        self.assertIn('Espetáculos', menu)

    # ---------- elenco ----------

    def test_elenco_mostra_so_os_personagens_do_espetaculo(self):
        Personagem.objects.create(espetaculo=self.antigo, nome='Fada Antiga')
        Personagem.objects.create(espetaculo=self.atual, nome='Fada Atual')

        resposta = self.client.get(
            reverse('admin_dashboard:espetaculo_elenco', args=[self.antigo.pk])
        )

        self.assertContains(resposta, 'Fada Antiga')
        self.assertNotContains(resposta, 'Fada Atual')
        self.assertContains(resposta, 'Espetáculo Antigo')
        self.assertContains(resposta, reverse('admin_dashboard:espetaculos_list'))

    def test_elenco_de_espetaculo_inexistente_da_404(self):
        resposta = self.client.get(
            reverse('admin_dashboard:espetaculo_elenco', args=[9999])
        )

        self.assertEqual(resposta.status_code, 404)

    def test_endereco_antigo_do_elenco_leva_ao_espetaculo_mais_recente(self):
        resposta = self.client.get(reverse('admin_dashboard:personagens_list'))

        self.assertRedirects(
            resposta,
            reverse('admin_dashboard:espetaculo_elenco', args=[self.atual.pk]),
        )

    def test_endereco_antigo_respeita_o_espetaculo_pedido(self):
        resposta = self.client.get(
            reverse('admin_dashboard:personagens_list'),
            {'espetaculo': self.antigo.pk},
        )

        self.assertRedirects(
            resposta,
            reverse('admin_dashboard:espetaculo_elenco', args=[self.antigo.pk]),
        )

    def test_criar_escalar_e_remover_voltam_para_o_elenco_do_espetaculo(self):
        destino = reverse('admin_dashboard:espetaculo_elenco', args=[self.antigo.pk])

        resposta = self.client.post(
            reverse('admin_dashboard:personagem_criar'),
            {'espetaculo': self.antigo.pk, 'nome': 'Rainha', 'numero_vagas': '1'},
        )
        self.assertRedirects(resposta, destino)
        personagem = Personagem.objects.get(nome='Rainha')

        aluna = Aluna.objects.create(nome='Ana')
        resposta = self.client.post(
            reverse('admin_dashboard:elenco_atribuir', args=[personagem.pk]),
            {'aluna': aluna.pk},
        )
        self.assertRedirects(resposta, destino)
        elenco = ElencoPersonagem.objects.get()

        resposta = self.client.post(
            reverse('admin_dashboard:elenco_remover', args=[elenco.pk])
        )
        self.assertRedirects(resposta, destino)

        resposta = self.client.post(
            reverse('admin_dashboard:personagem_excluir', args=[personagem.pk])
        )
        self.assertRedirects(resposta, destino)

    # ---------- inscrições ----------

    def inscricao(self, nome, espetaculo):
        return InscricaoAudicao.objects.create(
            nome_completo=nome, whatsapp='21999999999', idade=10,
            personagens='rosa_branca', espetaculo=espetaculo,
        )

    def test_inscricoes_mostram_so_as_do_espetaculo(self):
        self.inscricao('Maria do Antigo', self.antigo)
        self.inscricao('Joana do Atual', self.atual)

        resposta = self.client.get(
            reverse('admin_dashboard:espetaculo_inscricoes_audicao',
                    args=[self.antigo.pk])
        )

        self.assertContains(resposta, 'Maria do Antigo')
        self.assertNotContains(resposta, 'Joana do Atual')
        self.assertContains(resposta, 'Espetáculo Antigo')

    def test_inscricoes_sem_espetaculo_aparecem_no_mais_recente(self):
        self.inscricao('Inscrita Antiga Sem Vinculo', None)

        recente = self.client.get(
            reverse('admin_dashboard:espetaculo_inscricoes_audicao',
                    args=[self.atual.pk])
        )
        antigo = self.client.get(
            reverse('admin_dashboard:espetaculo_inscricoes_audicao',
                    args=[self.antigo.pk])
        )

        self.assertContains(recente, 'Inscrita Antiga Sem Vinculo')
        self.assertNotContains(antigo, 'Inscrita Antiga Sem Vinculo')

    def test_filtro_por_personagem_continua_funcionando(self):
        self.inscricao('Maria Rosa', self.atual)
        outra = self.inscricao('Joana Lirio', self.atual)
        outra.personagens = 'lirio'
        outra.save()

        resposta = self.client.get(
            reverse('admin_dashboard:espetaculo_inscricoes_audicao',
                    args=[self.atual.pk]),
            {'personagem': 'lirio'},
        )

        self.assertContains(resposta, 'Joana Lirio')
        self.assertNotContains(resposta, 'Maria Rosa')

    def test_endereco_antigo_das_inscricoes_leva_ao_espetaculo_mais_recente(self):
        resposta = self.client.get(reverse('admin_dashboard:inscricoes_audicao'))

        self.assertRedirects(
            resposta,
            reverse('admin_dashboard:espetaculo_inscricoes_audicao',
                    args=[self.atual.pk]),
        )

    def test_excluir_inscricao_volta_para_o_espetaculo_dela(self):
        inscricao = self.inscricao('Para Excluir', self.antigo)

        resposta = self.client.post(
            reverse('admin_dashboard:inscricao_audicao_excluir', args=[inscricao.pk])
        )

        self.assertRedirects(
            resposta,
            reverse('admin_dashboard:espetaculo_inscricoes_audicao',
                    args=[self.antigo.pk]),
        )
        self.assertFalse(InscricaoAudicao.objects.exists())

    def test_ficha_volta_para_as_inscricoes_do_espetaculo(self):
        inscricao = self.inscricao('Candidata', self.antigo)
        destino = reverse('admin_dashboard:espetaculo_inscricoes_audicao',
                          args=[self.antigo.pk])

        resposta = self.client.get(
            reverse('admin_dashboard:ficha_audicao', args=[inscricao.pk])
        )
        self.assertContains(resposta, 'href="%s"' % destino)

        resposta = self.client.post(
            reverse('admin_dashboard:ficha_audicao', args=[inscricao.pk]),
            {'salvar': '1'},
        )
        self.assertRedirects(resposta, destino)

    # ---------- permissão ----------

    def test_so_equipe_acessa(self):
        self.client.logout()
        User = get_user_model()
        User.objects.create_user('mae', 'mae@example.com', 'senha-forte-123')
        self.client.login(username='mae', password='senha-forte-123')

        for nome in ('espetaculo_elenco', 'espetaculo_inscricoes_audicao'):
            resposta = self.client.get(
                reverse('admin_dashboard:' + nome, args=[self.atual.pk])
            )
            self.assertEqual(resposta.status_code, 302)
            self.assertNotIn('admin_dashboard', resposta.url)

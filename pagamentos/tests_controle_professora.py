"""Controle de pagamento da professora: alunas e valores vindos das mensalidades."""

from datetime import date
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.test import Client, TestCase
from django.urls import reverse

from usuarios.models import Aluna, Perfil, Turma

from . import controle_professora as cp
from .models import AjusteControlePagamento, ControlePagamento, Mensalidade
from .tests_cobranca_unica import ESTATICOS

D = Decimal
MES = date(2026, 12, 1)


class ValoresTests(TestCase):
    def test_ler_valor(self):
        self.assertEqual(cp.ler_valor('250,50'), D('250.50'))
        self.assertEqual(cp.ler_valor('1.234,56'), D('1234.56'))
        self.assertEqual(cp.ler_valor('250.5'), D('250.50'))
        self.assertEqual(cp.ler_valor('R$ 90'), D('90.00'))
        self.assertIsNone(cp.ler_valor('  '))
        for ruim in ('abc', '-5', '1e999', 'NaN', '12,34,56x'):
            with self.assertRaises(ValueError):
                cp.ler_valor(ruim)

    def test_formatar(self):
        self.assertEqual(cp.formatar_moeda(D('1234.5')), 'R$ 1.234,50')
        self.assertEqual(cp.formatar_numero(D('90')), '90,00')

    def test_primeiro_dia(self):
        self.assertEqual(cp.primeiro_dia('2026-12'), MES)
        self.assertIsNone(cp.primeiro_dia('2026-13'))
        self.assertIsNone(cp.primeiro_dia('lixo'))
        self.assertIsNone(cp.primeiro_dia(None))


@ESTATICOS
class Base(TestCase):
    def setUp(self):
        grupo, _ = Group.objects.get_or_create(name='Professores')
        self.prof = User.objects.create_user('prof', password='x', first_name='Paula')
        self.prof.groups.add(grupo)
        self.outra_prof = User.objects.create_user('outra', password='x')
        self.outra_prof.groups.add(grupo)
        self.admin = User.objects.create_user('adm', password='x', is_staff=True)
        self.mae = User.objects.create_user('mae', password='x')
        Perfil.objects.create(user=self.mae, is_responsavel=True)

        self.gin = Turma.objects.create(nome='Ginástica', professor_responsavel=self.prof, valor_mensalidade=D('999'))
        self.bale = Turma.objects.create(nome='Balé', professor_responsavel=self.outra_prof)
        self.sem_prof = Turma.objects.create(nome='Jazz')

    def aluna(self, nome, turmas=None, valor=None, ativa=True, status='pendente', mes=MES, **kw):
        aluna = Aluna.objects.create(nome=nome, responsavel=self.mae, ativa=ativa)
        aluna.turmas.set(turmas or [self.gin])

        if valor is not None:
            Mensalidade.objects.create(
                aluna=aluna, responsavel=self.mae, mes_referencia=mes, valor=D(valor),
                data_vencimento=date(2026, 12, 10), status=status, **kw,
            )

        return aluna

    def controle(self, turma=None):
        return cp.obter_controle(turma or self.gin, MES)

    def nomes(self, linhas):
        return [l['nome'] for l in linhas]


class LinhasTests(Base):
    def test_alunas_ativas_da_turma_com_valor_da_mensalidade_e_nao_da_turma(self):
        self.aluna('Ana', valor='110')
        self.aluna('Bia', valor='93.50')

        linhas = cp.linhas(self.controle())

        self.assertEqual(self.nomes(linhas), ['Ana', 'Bia'])
        self.assertEqual([l['valor'] for l in linhas], [D('110'), D('93.50')])  # não 999 (valor da turma)
        self.assertEqual(cp.total(linhas), D('203.50'))

    def test_inativa_fica_de_fora_e_de_outra_turma_tambem(self):
        self.aluna('Ana', valor='110')
        self.aluna('Inativa', valor='100', ativa=False)
        self.aluna('Da Bale', turmas=[self.bale], valor='80')

        self.assertEqual(self.nomes(cp.linhas(self.controle())), ['Ana'])

    def test_sem_mensalidade_entra_com_valor_vazio(self):
        self.aluna('Sem Mens')

        linha = cp.linhas(self.controle())[0]

        self.assertEqual(linha['situacao'], 'sem')
        self.assertEqual(linha['valor'], D('0'))
        self.assertEqual(linha['valor_txt'], '')

    def test_mensalidade_de_outro_mes_nao_conta(self):
        self.aluna('Ana', valor='110', mes=date(2026, 11, 1))

        self.assertEqual(cp.linhas(self.controle())[0]['situacao'], 'sem')

    def test_cancelada_entra_marcada(self):
        self.aluna('Ana', valor='110', status='cancelado')

        linha = cp.linhas(self.controle())[0]

        self.assertEqual(linha['situacao'], 'cancelado')
        self.assertEqual(linha['valor'], D('110'))

    def test_situacoes(self):
        self.aluna('Paga', valor='100', status='pago', data_pagamento=None)
        Mensalidade.objects.filter(aluna__nome='Paga').update(status='pago')
        self.aluna('Pendente', valor='100')

        situacoes = {l['nome']: l['situacao'] for l in cp.linhas(self.controle())}

        self.assertEqual(situacoes, {'Paga': 'pago', 'Pendente': 'pendente'})

    def test_aluna_em_duas_turmas_mostra_a_outra(self):
        self.aluna('Ana', turmas=[self.gin, self.bale], valor='200')

        self.assertEqual(cp.linhas(self.controle())[0]['tambem'], ['Balé'])


class SalvarTests(Base):
    def setUp(self):
        super().setUp()
        self.ana = self.aluna('Ana', valor='110')
        self.bia = self.aluna('Bia', valor='90')
        self.controle_ = self.controle()

    def test_edicao_muda_o_valor_e_o_total_sem_mexer_na_mensalidade(self):
        cp.salvar_valores(self.controle_, {f'valor_{self.gin.pk}_{self.ana.pk}': '100,00', f'valor_{self.gin.pk}_{self.bia.pk}': '90,00'})

        linhas = cp.linhas(self.controle_)

        self.assertEqual([l['valor'] for l in linhas], [D('100'), D('90')])
        self.assertEqual(cp.total(linhas), D('190'))
        self.assertTrue(linhas[0]['editado'])
        self.assertFalse(linhas[1]['editado'])
        self.assertEqual(Mensalidade.objects.get(aluna=self.ana).valor, D('110'))  # cobrança intacta

    def test_valor_igual_ao_da_mensalidade_nao_guarda_ajuste(self):
        cp.salvar_valores(self.controle_, {f'valor_{self.gin.pk}_{self.ana.pk}': '110,00'})

        self.assertEqual(AjusteControlePagamento.objects.count(), 0)

    def test_campo_vazio_volta_ao_valor_da_mensalidade(self):
        cp.salvar_valores(self.controle_, {f'valor_{self.gin.pk}_{self.ana.pk}': '50'})
        cp.salvar_valores(self.controle_, {f'valor_{self.gin.pk}_{self.ana.pk}': ''})

        self.assertEqual(AjusteControlePagamento.objects.count(), 0)
        self.assertEqual(cp.linhas(self.controle_)[0]['valor'], D('110'))

    def test_valor_invalido_nao_salva_nada(self):
        with self.assertRaises(ValueError) as erro:
            cp.salvar_valores(self.controle_, {f'valor_{self.gin.pk}_{self.ana.pk}': '50', f'valor_{self.gin.pk}_{self.bia.pk}': 'abc'})

        self.assertEqual(str(erro.exception), 'Bia')
        self.assertEqual(AjusteControlePagamento.objects.count(), 0)

    def test_valor_para_quem_nao_tem_mensalidade(self):
        sem = self.aluna('Sem Mens')

        cp.salvar_valores(self.controle_, {f'valor_{self.gin.pk}_{sem.pk}': '75,00'})

        self.assertEqual({l['nome']: l['valor'] for l in cp.linhas(self.controle_)}['Sem Mens'], D('75'))

    def test_ignora_aluna_que_nao_e_da_turma(self):
        estranha = self.aluna('Da Bale', turmas=[self.bale], valor='80')

        cp.salvar_valores(self.controle_, {f'valor_{self.gin.pk}_{estranha.pk}': '1,00'})

        self.assertEqual(AjusteControlePagamento.objects.count(), 0)

    def test_ajuste_so_vale_para_aquele_mes(self):
        cp.salvar_valores(self.controle_, {f'valor_{self.gin.pk}_{self.ana.pk}': '50'})
        Mensalidade.objects.create(aluna=self.ana, responsavel=self.mae, mes_referencia=date(2027, 1, 1),
                                   valor=D('110'), data_vencimento=date(2027, 1, 10))

        janeiro = cp.obter_controle(self.gin, date(2027, 1, 1))

        self.assertEqual(cp.linhas(janeiro)[0]['valor'], D('110'))


class TelaAdminTests(Base):
    def setUp(self):
        super().setUp()
        self.ana = self.aluna('Ana', valor='110')
        self.bia = self.aluna('Bia', valor='90')
        self.cliente = Client()
        self.cliente.login(username='adm', password='x')
        self.url = reverse('admin_dashboard:controle_pagamentos')

    def abrir(self, turma=None):
        return self.cliente.get(self.url, {'turma': (turma or self.gin).pk, 'mes': '2026-12'})

    def post(self, acao, turma=None, **campos):
        dados = {'turma': (turma or self.gin).pk, 'mes': '2026-12', 'acao': acao}
        dados.update(campos)

        return self.cliente.post(self.url, dados, follow=True)

    def test_so_staff(self):
        for usuario in ('mae', 'prof'):
            outro = Client()
            outro.login(username=usuario, password='x')
            self.assertEqual(outro.get(self.url).status_code, 302)

        self.assertEqual(Client().get(self.url).status_code, 302)

    def test_abre_sem_turma(self):
        resposta = self.cliente.get(self.url)

        self.assertContains(resposta, 'Marque a turma')
        self.assertContains(resposta, 'Ginástica')

    def test_mostra_alunas_valores_e_total(self):
        resposta = self.abrir()

        self.assertContains(resposta, 'Ana')
        self.assertContains(resposta, 'Bia')
        self.assertContains(resposta, 'R$ 200,00')
        self.assertContains(resposta, 'Ainda não enviado')
        self.assertContains(resposta, 'Baixar PDF')
        self.assertContains(resposta, 'Baixar PNG')
        self.assertFalse(ControlePagamento.objects.exists())  # só olhar não cria nada

    def test_turma_de_aula_experimental_nao_aparece(self):
        Turma.objects.create(nome='Experimental X', tipo='aula_experimental')

        self.assertNotContains(self.cliente.get(self.url), 'Experimental X')

    def test_salvar_valores_e_total_novo(self):
        resposta = self.post('salvar', **{f'valor_{self.gin.pk}_{self.ana.pk}': '100,00', f'valor_{self.gin.pk}_{self.bia.pk}': '90,00'})

        self.assertContains(resposta, 'Valores salvos')
        self.assertContains(resposta, 'R$ 190,00')

    def test_valor_invalido_mostra_erro_e_nao_salva(self):
        resposta = self.post('salvar', **{f'valor_{self.gin.pk}_{self.ana.pk}': 'abc'})

        self.assertContains(resposta, 'Valor inválido para Ana')
        self.assertEqual(AjusteControlePagamento.objects.count(), 0)

    def test_enviar_sem_professora_nao_envia(self):
        sem = self.aluna('Zeca', turmas=[self.sem_prof], valor='50')

        resposta = self.post('enviar', turma=self.sem_prof)

        self.assertContains(resposta, 'não tem professora responsável')
        self.assertFalse(ControlePagamento.objects.get(turma=self.sem_prof).enviado)

    def test_enviar_salva_os_valores_da_tela_e_libera(self):
        resposta = self.post('enviar', **{f'valor_{self.gin.pk}_{self.ana.pk}': '100,00'})

        self.assertContains(resposta, 'Enviado')
        controle = ControlePagamento.objects.get(turma=self.gin)
        self.assertTrue(controle.enviado)
        self.assertEqual({l['nome']: l['valor'] for l in controle.enviado_linhas}, {'Ana': '100.00', 'Bia': '90.00'})

    def test_retirar(self):
        self.post('enviar')
        resposta = self.post('retirar')

        self.assertContains(resposta, 'não vê mais')
        self.assertFalse(ControlePagamento.objects.get(turma=self.gin).enviado)


class TelaProfessoraTests(Base):
    def setUp(self):
        super().setUp()
        self.ana = self.aluna('Ana', valor='110')
        self.bia = self.aluna('Bia', valor='90')
        self.controle_ = self.controle()
        self.cliente = Client()
        self.cliente.login(username='prof', password='x')
        self.lista = reverse('admin_dashboard:professor_pagamentos')

    def detalhe(self, controle=None):
        return reverse('admin_dashboard:professor_pagamento_detalhe', args=[(controle or self.controle_).pk])

    def test_nao_ve_nada_antes_de_enviar(self):
        self.assertContains(self.cliente.get(self.lista), 'Nenhum pagamento enviado ainda')
        self.assertEqual(self.cliente.get(self.detalhe()).status_code, 404)

    def test_ve_depois_de_enviar_com_os_valores_editados(self):
        cp.salvar_valores(self.controle_, {f'valor_{self.gin.pk}_{self.ana.pk}': '100,00'})
        cp.enviar(self.controle_)

        self.assertContains(self.cliente.get(self.lista), 'R$ 190,00')
        resposta = self.cliente.get(self.detalhe())
        self.assertContains(resposta, 'Ana')
        self.assertContains(resposta, 'R$ 100,00')
        self.assertContains(resposta, 'R$ 190,00')
        self.assertContains(resposta, 'Baixar PDF')

    def test_valor_para_o_pdf_vai_com_ponto_decimal(self):
        Mensalidade.objects.filter(aluna=self.ana).update(valor=D('110.50'))
        cp.enviar(self.controle_)

        # com vírgula, o JavaScript leria 110,50 como 110 e o PDF sairia com o total errado
        self.assertContains(self.cliente.get(self.detalhe()), 'data-valor="110.50"')

    def test_nao_ve_situacao_das_mensalidades_das_familias(self):
        cp.enviar(self.controle_)

        texto = self.cliente.get(self.detalhe()).content.decode()

        for palavra in ('Pendente', 'Atrasada', 'Cancelada', 'Sem mensalidade'):
            self.assertNotIn(palavra, texto)

    def test_cópia_enviada_nao_muda_quando_a_mensalidade_muda_depois(self):
        cp.enviar(self.controle_)
        Mensalidade.objects.filter(aluna=self.ana).update(valor=D('999'))

        resposta = self.cliente.get(self.detalhe())

        self.assertContains(resposta, 'R$ 110,00')
        self.assertNotContains(resposta, '999,00')

    def test_reenviar_atualiza_o_que_ela_ve(self):
        cp.enviar(self.controle_)
        cp.salvar_valores(self.controle_, {f'valor_{self.gin.pk}_{self.ana.pk}': '50,00'})
        cp.enviar(self.controle_)

        self.assertContains(self.cliente.get(self.detalhe()), 'R$ 140,00')

    def test_retirado_some(self):
        cp.enviar(self.controle_)
        cp.retirar(self.controle_)

        self.assertContains(self.cliente.get(self.lista), 'Nenhum pagamento enviado ainda')
        self.assertEqual(self.cliente.get(self.detalhe()).status_code, 404)

    def test_so_ve_as_proprias_turmas(self):
        cp.enviar(self.controle_)
        outra = Client()
        outra.login(username='outra', password='x')

        self.assertContains(outra.get(self.lista), 'Nenhum pagamento enviado ainda')
        self.assertEqual(outra.get(self.detalhe()).status_code, 404)

    def test_quem_nao_e_professora_nao_entra(self):
        cp.enviar(self.controle_)

        for usuario in ('mae', 'adm'):
            outro = Client()
            outro.login(username=usuario, password='x')
            self.assertEqual(outro.get(self.lista).status_code, 302)
            self.assertEqual(outro.get(self.detalhe()).status_code, 302)

        self.assertEqual(Client().get(self.lista).status_code, 302)

    def test_menu_da_professora_tem_o_link(self):
        resposta = self.cliente.get(self.lista)

        self.assertContains(resposta, 'Pagamento das aulas')


class VariasTurmasTests(Base):
    """Marcar várias turmas (ex.: todas as da professora) e ver o total de todas as aulas."""

    def setUp(self):
        super().setUp()
        self.gin2 = Turma.objects.create(nome='Ginástica Adulto', professor_responsavel=self.prof)
        self.ana = self.aluna('Ana', turmas=[self.gin], valor='110')
        self.bia = self.aluna('Bia', turmas=[self.gin2], valor='90')
        self.cris = self.aluna('Cris', turmas=[self.gin, self.gin2], valor='150')  # faz as duas
        self.cliente = Client()
        self.cliente.login(username='adm', password='x')
        self.url = reverse('admin_dashboard:controle_pagamentos')

    def abrir(self, *turmas):
        return self.cliente.get(self.url, {'turma': [t.pk for t in turmas], 'mes': '2026-12'})

    def post(self, acao, *turmas, **campos):
        dados = {'turma': [t.pk for t in turmas], 'mes': '2026-12', 'acao': acao}
        dados.update(campos)

        return self.cliente.post(self.url, dados, follow=True)

    def test_aluna_em_duas_turmas_da_mesma_professora_conta_uma_vez(self):
        # ordem alfabética: "Ginástica" vem antes de "Ginástica Adulto"
        primeira = {l['nome']: l for l in cp.linhas(self.controle(self.gin))}
        segunda = {l['nome']: l for l in cp.linhas(self.controle(self.gin2))}

        self.assertEqual(primeira['Cris']['valor'], D('150'))
        self.assertEqual(segunda['Cris']['valor'], D('0'))
        self.assertEqual(segunda['Cris']['contada_em'], 'Ginástica')
        self.assertEqual(segunda['Cris']['mensalidade'], D('150'))  # a mensalidade real continua visível
        total = cp.total(cp.linhas(self.controle(self.gin))) + cp.total(cp.linhas(self.controle(self.gin2)))
        self.assertEqual(total, D('350'))  # 110 + 90 + 150, e não 500

    def test_o_padrao_nao_depende_de_quais_turmas_estao_marcadas(self):
        sozinha = {l['nome']: l['valor'] for l in cp.linhas(self.controle(self.gin2))}

        self.assertEqual(sozinha['Cris'], D('0'))

    def test_professoras_diferentes_nao_se_misturam(self):
        extra = self.aluna('Dani', turmas=[self.gin, self.bale], valor='200')

        self.assertEqual({l['nome']: l['valor'] for l in cp.linhas(self.controle(self.gin))}['Dani'], D('200'))
        self.assertEqual({l['nome']: l['valor'] for l in cp.linhas(self.controle(self.bale))}['Dani'], D('200'))

    def test_pagina_mostra_as_duas_turmas_e_o_total_geral(self):
        resposta = self.abrir(self.gin, self.gin2)

        self.assertContains(resposta, 'Total de todas as turmas')
        self.assertContains(resposta, 'R$ 350,00')
        self.assertContains(resposta, 'Subtotal da turma', count=2)
        self.assertContains(resposta, 'Valor já contado em Ginástica')
        self.assertContains(resposta, 'Marcar todas')

    def test_uma_turma_so_continua_como_antes(self):
        resposta = self.abrir(self.gin)

        self.assertNotContains(resposta, 'Total de todas as turmas')
        self.assertContains(resposta, 'Total a pagar à professora')

    def test_link_antigo_com_uma_turma_continua_funcionando(self):
        resposta = self.cliente.get(self.url, {'turma': self.gin.pk, 'mes': '2026-12'})

        self.assertContains(resposta, 'Ana')

    def test_salvar_guarda_por_turma_sem_misturar_a_mesma_aluna(self):
        self.post('salvar', self.gin, self.gin2, **{
            f'valor_{self.gin.pk}_{self.cris.pk}': '100,00',
            f'valor_{self.gin2.pk}_{self.cris.pk}': '50,00',
        })

        self.assertEqual({l['nome']: l['valor'] for l in cp.linhas(self.controle(self.gin))}['Cris'], D('100'))
        self.assertEqual({l['nome']: l['valor'] for l in cp.linhas(self.controle(self.gin2))}['Cris'], D('50'))

    def test_valor_igual_ao_padrao_nao_guarda_ajuste_na_turma_que_nao_e_a_dona(self):
        self.post('salvar', self.gin, self.gin2, **{f'valor_{self.gin2.pk}_{self.cris.pk}': '0,00'})

        self.assertEqual(AjusteControlePagamento.objects.count(), 0)

    def test_enviar_varias_envia_todas_as_que_tem_professora(self):
        resposta = self.post('enviar', self.gin, self.gin2, self.sem_prof)

        self.assertContains(resposta, 'Enviado (2 turmas)')
        self.assertContains(resposta, 'Sem professora responsável')
        self.assertTrue(ControlePagamento.objects.get(turma=self.gin).enviado)
        self.assertTrue(ControlePagamento.objects.get(turma=self.gin2).enviado)
        self.assertFalse(ControlePagamento.objects.get(turma=self.sem_prof).enviado)

    def test_retirar_varias(self):
        self.post('enviar', self.gin, self.gin2)
        self.post('retirar', self.gin, self.gin2)

        self.assertFalse(ControlePagamento.objects.filter(enviado=True).exists())

    def test_professora_ve_o_total_do_mes_somando_as_turmas(self):
        self.post('enviar', self.gin, self.gin2)
        prof = Client()
        prof.login(username='prof', password='x')

        resposta = prof.get(reverse('admin_dashboard:professor_pagamentos'))

        self.assertContains(resposta, 'total de todas as turmas: R$ 350,00')
        self.assertContains(resposta, 'Ginástica Adulto')


class ConferenciaFinalTests(VariasTurmasTests):
    def test_bloco_final_soma_todas_as_turmas(self):
        resposta = self.abrir(self.gin, self.gin2)

        self.assertContains(resposta, 'Conferência final')
        self.assertContains(resposta, 'id="cp-total-final">R$ 350,00')
        self.assertContains(resposta, 'data-resumo-turma="0"')
        self.assertContains(resposta, 'data-resumo-turma="1"')
        self.assertNotContains(resposta, 'Por professora')  # só uma professora: não repete

    def test_com_professoras_diferentes_mostra_o_total_de_cada_uma(self):
        self.aluna('Dani', turmas=[self.bale], valor='80')

        resposta = self.abrir(self.gin, self.gin2, self.bale)

        self.assertContains(resposta, 'Por professora')
        self.assertContains(resposta, 'R$ 430,00')  # total geral: 350 + 80
        self.assertContains(resposta, 'R$ 80,00')

    def test_uma_turma_so_nao_mostra_o_bloco(self):
        self.assertNotContains(self.abrir(self.gin), 'Conferência final')


@ESTATICOS
class TelefoneProfessoraTests(TestCase):
    def setUp(self):
        grupo, _ = Group.objects.get_or_create(name='Professores')
        self.prof = User.objects.create_user('prof', email='p@x.com', password='x', first_name='Paula')
        self.prof.groups.add(grupo)
        self.admin = User.objects.create_user('adm', password='x', is_staff=True)
        self.cliente = Client()
        self.cliente.login(username='adm', password='x')

    def editar(self, telefone, **extra):
        dados = {'nome': 'Paula', 'email': 'p@x.com', 'telefone': telefone}
        dados.update(extra)

        return self.cliente.post(reverse('admin_dashboard:professor_editar', args=[self.prof.pk]), dados, follow=True)

    def test_formatar(self):
        from usuarios.telefone import formatar_telefone

        self.assertEqual(formatar_telefone('11999990000'), '(11) 99999-0000')
        self.assertEqual(formatar_telefone('+55 (11) 99999-0000'), '(11) 99999-0000')
        self.assertEqual(formatar_telefone('1133334444'), '(11) 3333-4444')
        self.assertEqual(formatar_telefone(''), '')
        for ruim in ('123', '119999900', '(11) 89999-0000', '0199990000', 'abc1'):
            with self.assertRaises(ValueError):
                formatar_telefone(ruim)

    def test_editar_guarda_o_telefone_e_cria_o_perfil_sem_virar_responsavel(self):
        self.assertFalse(Perfil.objects.filter(user=self.prof).exists())

        resposta = self.editar('11 99999-0000')

        self.assertContains(resposta, 'atualizado com sucesso')
        perfil = Perfil.objects.get(user=self.prof)
        self.assertEqual(perfil.telefone, '(11) 99999-0000')
        self.assertFalse(perfil.is_responsavel)

    def test_editar_mantem_o_perfil_existente(self):
        Perfil.objects.create(user=self.prof, telefone='(11) 90000-0000', is_responsavel=True, cpf='123')

        self.editar('(21) 98888-7777')

        perfil = Perfil.objects.get(user=self.prof)
        self.assertEqual(perfil.telefone, '(21) 98888-7777')
        self.assertTrue(perfil.is_responsavel)
        self.assertEqual(perfil.cpf, '123')

    def test_telefone_invalido_nao_salva_nada(self):
        resposta = self.editar('123', nome='Outro Nome')

        self.assertContains(resposta, 'Telefone inválido')
        self.prof.refresh_from_db()
        self.assertEqual(self.prof.first_name, 'Paula')

    def test_tela_de_editar_mostra_o_telefone(self):
        self.editar('11999990000')

        resposta = self.cliente.get(reverse('admin_dashboard:professor_editar', args=[self.prof.pk]))

        self.assertContains(resposta, 'value="(11) 99999-0000"')

    def test_criar_com_telefone(self):
        self.cliente.post(reverse('admin_dashboard:professor_criar'), {
            'nome': 'Nova Prof', 'email': 'nova@x.com', 'senha': 'abcdef', 'telefone': '21988887777',
        })

        nova = User.objects.get(email='nova@x.com')
        self.assertEqual(nova.perfil.telefone, '(21) 98888-7777')

    def test_criar_sem_telefone_continua_funcionando(self):
        self.cliente.post(reverse('admin_dashboard:professor_criar'), {
            'nome': 'Sem Tel', 'email': 'sem@x.com', 'senha': 'abcdef',
        })

        self.assertTrue(User.objects.filter(email='sem@x.com', groups__name='Professores').exists())

    def test_lista_avisa_quem_esta_sem_telefone(self):
        resposta = self.cliente.get(reverse('admin_dashboard:professores_list'))
        self.assertContains(resposta, 'sem telefone')

        self.editar('11999990000')
        self.assertContains(self.cliente.get(reverse('admin_dashboard:professores_list')), '(11) 99999-0000')

    def test_aviso_de_ensaio_passa_a_alcancar_a_professora(self):
        from calendario_avisos.envio_whatsapp import telefone_valido

        self.assertIsNone(telefone_valido(self.prof))

        self.editar('11999990000')
        self.prof.refresh_from_db()

        self.assertEqual(telefone_valido(User.objects.get(pk=self.prof.pk)), '5511999990000')

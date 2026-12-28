from django.urls import path
from . import views
from presenca import admin_views as presenca_views
from pagamentos import views_controle as pagamentos_views_controle

app_name = 'admin_dashboard'

urlpatterns = [
    # Dashboard
    path('', views.dashboard, name='dashboard'),
    
    # Alunas
    path('alunas/', views.alunas_list, name='alunas_list'),
    path('alunas/criar/', views.aluna_criar, name='aluna_criar'),
    path('alunas/<int:pk>/', views.aluna_detalhes, name='aluna_detalhes'),
    path('alunas/<int:pk>/editar/', views.aluna_editar, name='aluna_editar'),
    path('alunas/<int:pk>/excluir/', views.aluna_excluir, name='aluna_excluir'),
    path('alunas/<int:pk>/definir-senha/', views.aluna_definir_senha, name='aluna_definir_senha'),
    
    # Lista de presença
    path('presenca/', presenca_views.lista, name='presenca_lista'),
    path('presenca/resumo/', presenca_views.resumo, name='presenca_resumo'),
    path('presenca/aluna/<int:pk>/', presenca_views.aluna_detalhe, name='presenca_aluna'),
    path('presenca/marcar/', presenca_views.marcar_manual, name='presenca_marcar_manual'),
    path('presenca/marcar-varias/', presenca_views.marcar_varias, name='presenca_marcar_varias'),
    path('presenca/<int:pk>/desmarcar/', presenca_views.desmarcar, name='presenca_desmarcar'),
    path('presenca/<int:pk>/restaurar/', presenca_views.restaurar, name='presenca_restaurar'),
    path('presenca/dias-sem-aula/', presenca_views.dias_sem_aula, name='presenca_dias_sem_aula'),
    path('presenca/dias-sem-aula/<int:pk>/excluir/', presenca_views.dia_sem_aula_excluir, name='presenca_dia_sem_aula_excluir'),
    path('presenca/ajustes/', presenca_views.ajustes, name='presenca_ajustes'),
    path('presenca/qr-code.png', presenca_views.qr_png, name='presenca_qr_png'),
    path('presenca/qr-code/imprimir/', presenca_views.qr_imprimir, name='presenca_qr_imprimir'),

    # Turmas - NOVO
    path('turmas/', views.turmas_list, name='turmas_list'),
    path('turmas/criar/', views.turma_criar, name='turma_criar'),
    path('turmas/<int:pk>/', views.turma_detalhes, name='turma_detalhes'),
    path('turmas/<int:pk>/editar/', views.turma_editar, name='turma_editar'),
    path('turmas/<int:pk>/toggle-experimental/', views.turma_toggle_experimental, name='turma_toggle_experimental'),
    path('turmas/<int:pk>/excluir/', views.turma_excluir, name='turma_excluir'),
    
    # Mensalidades
    path('mensalidades/', views.mensalidades_list, name='mensalidades_list'),
    path('mensalidades/criar/', views.mensalidade_criar, name='mensalidade_criar'),
    path('mensalidades/<int:pk>/editar/', views.mensalidade_editar, name='mensalidade_editar'),
    path('mensalidades/<int:pk>/excluir/', views.mensalidade_excluir, name='mensalidade_excluir'),
    
    # Avisos
    path('avisos/', views.avisos_list, name='avisos_list'),
    path('avisos/criar/', views.aviso_criar, name='aviso_criar'),
    path('avisos/<int:pk>/editar/', views.aviso_editar, name='aviso_editar'),
    path('avisos/<int:pk>/enviar-agora/', views.aviso_enviar_agora, name='aviso_enviar_agora'),
    path('avisos/<int:pk>/excluir/', views.aviso_excluir, name='aviso_excluir'),
    path('avisos/ajax/alunas-por-turmas/',views.alunas_por_turmas_multiplas,name='alunas_por_turmas_multiplas',),
    
    # Espetáculos
    path('espetaculos/', views.espetaculos_list, name='espetaculos_list'),
    path('espetaculos/criar/', views.espetaculo_criar, name='espetaculo_criar'),
    path('espetaculos/<int:pk>/editar/', views.espetaculo_editar, name='espetaculo_editar'),
    path('espetaculos/<int:pk>/participacoes/', views.espetaculo_participacoes, name='espetaculo_participacoes'),
    path('espetaculos/<int:pk>/participantes-png/',views.espetaculo_participantes_png,name='espetaculo_participantes_png'),
    path('espetaculos/participacoes/<int:pk>/excluir/', views.excluir_participacao, name='excluir_participacao'),
    path('espetaculos/participacoes/<int:pk>/toggle-gratuidade/', views.toggle_gratuidade_participacao, name='toggle_gratuidade_participacao'),
    path('espetaculos/<int:pk>/ingressos-vendidos/', views.espetaculo_ingressos_vendidos, name='espetaculo_ingressos_vendidos'),
    path('espetaculos/<int:pk>/ingressos-vendidos/contatos/', views.espetaculo_contatos_ingressos, name='espetaculo_contatos_ingressos'),
    path('espetaculos/<int:pk>/maquiagens/', views.espetaculo_maquiagens, name='espetaculo_maquiagens'),
    path('espetaculos/<int:pk>/filmagens/', views.espetaculo_filmagens, name='espetaculo_filmagens'),
    path('espetaculos/<int:pk>/elenco/', views.espetaculo_elenco, name='espetaculo_elenco'),
    path('espetaculos/<int:pk>/inscricoes-audicao/', views.espetaculo_inscricoes_audicao, name='espetaculo_inscricoes_audicao'),
    path('maquiagens/agenda/<int:agenda_id>/horario/adicionar/', views.adicionar_horario_maquiagem, name='adicionar_horario_maquiagem'),
    path('maquiagens/horario/<int:horario_id>/excluir/', views.excluir_horario_maquiagem, name='excluir_horario_maquiagem'),
    path('maquiagens/horario/<int:horario_id>/agendar/', views.agendar_maquiagem_admin, name='agendar_maquiagem_admin'),
    path('maquiagens/<int:pk>/editar/', views.maquiagem_editar, name='maquiagem_editar'),
    path('maquiagens/<int:pk>/excluir/', views.maquiagem_excluir, name='maquiagem_excluir'),
    # Configurações do site público
    path('configuracoes/site/', views.configuracoes_site, name='configuracoes_site'),
    path('configuracoes/cidades/<str:uf>/', views.configuracoes_cidades, name='configuracoes_cidades'),
    path('configuracoes/aparencia/', views.configuracoes_aparencia, name='configuracoes_aparencia'),

    # Personagens e Elenco
    path('personagens/', views.personagens_list, name='personagens_list'),
    path('personagens/criar/', views.personagem_criar, name='personagem_criar'),
    path('personagens/<int:pk>/excluir/', views.personagem_excluir, name='personagem_excluir'),
    path('personagens/<int:personagem_id>/elenco/atribuir/', views.elenco_atribuir, name='elenco_atribuir'),
    path('elenco/<int:pk>/remover/', views.elenco_remover, name='elenco_remover'),

    path('turmas/<int:turma_id>/alunas/', views.alunas_por_turma, name='alunas_por_turma'),
    path('ajax/alunas-por-turma/<int:turma_id>/',views.alunas_por_turma,name='alunas_por_turma',),
    path('pedidos-ingresso/<int:pedido_id>/cancelar/',views.pedido_ingresso_cancelar,name='pedido_ingresso_cancelar',),
    path('pedidos-ingresso/<int:pedido_id>/vincular-aluna/',views.vincular_pedido_aluna,name='vincular_pedido_aluna',),
    path('espetaculos/<int:pk>/mapa-assentos/',views.espetaculo_mapa_assentos,name='espetaculo_mapa_assentos'),
    path('espetaculos/<int:pk>/assentos/',views.espetaculo_assentos_gerenciar,name='espetaculo_assentos_gerenciar'),
    path('espetaculos/<int:pk>/gerar-ingresso-manual/',views.espetaculo_gerar_ingresso_manual,name='espetaculo_gerar_ingresso_manual',),
    path('espetaculos/<int:pk>/patrocinadores/', views.espetaculo_patrocinadores, name='espetaculo_patrocinadores'),
    path('espetaculos/<int:pk>/assentos/<int:assento_id>/acao/',views.espetaculo_assento_acao,name='espetaculo_assento_acao'),
    path('espetaculos/<int:pk>/assentos/reservar-venda/',views.espetaculo_assentos_reservar_venda,name='espetaculo_assentos_reservar_venda'),
    path('espetaculos/<int:pk>/assentos/cancelar-reserva-venda/',views.espetaculo_assentos_cancelar_reserva_venda,name='espetaculo_assentos_cancelar_reserva_venda'),
    path('espetaculos/participacoes/<int:pk>/cobrancas/', views.participacao_cobrancas, name='participacao_cobrancas'),
    path('espetaculos/cobrancas/<int:pk>/enviar-asaas/', views.cobranca_espetaculo_enviar_asaas, name='cobranca_espetaculo_enviar_asaas'),
    path('espetaculos/cobrancas/<int:pk>/escolher-parcelas/', views.cobranca_espetaculo_escolher_parcelas, name='cobranca_espetaculo_escolher_parcelas'),
    path('espetaculos/parcelas/<int:pk>/marcar-pago/',views.parcela_cobranca_espetaculo_marcar_pago,name='parcela_cobranca_espetaculo_marcar_pago'),
    path('espetaculos/cobrancas/<int:pk>/marcar-pago/',views.cobranca_espetaculo_marcar_pago,name='cobranca_espetaculo_marcar_pago'),
    path('espetaculos/cobrancas/<int:pk>/marcar-pago-dinheiro/',views.cobranca_espetaculo_marcar_pago_dinheiro,name='cobranca_espetaculo_marcar_pago_dinheiro'),
    path('espetaculos/cobrancas/parcela/<int:pk>/pagar-dinheiro/', views.marcar_parcela_pago_dinheiro, name='marcar_parcela_pago_dinheiro'),
    path('parcelas-cobranca-espetaculo/<int:pk>/registrar-pagamento-parcial/',views.parcela_cobranca_espetaculo_registrar_pagamento_parcial,name='parcela_cobranca_espetaculo_registrar_pagamento_parcial'),
    path('cobrancas-espetaculo/<int:pk>/registrar-pagamento-parcial/',views.cobranca_espetaculo_registrar_pagamento_parcial,name='cobranca_espetaculo_registrar_pagamento_parcial'),
    path('espetaculos/cobrancas/<int:pk>/excluir/',views.cobranca_espetaculo_excluir,name='cobranca_espetaculo_excluir'),
    path('inscricoes-audicao/', views.inscricoes_audicao_list, name='inscricoes_audicao'),
    path('inscricoes-audicao/<int:pk>/excluir/', views.inscricao_audicao_excluir, name='inscricao_audicao_excluir'),
    
    # Responsáveis
    path('responsaveis/', views.responsaveis_list, name='responsaveis_list'),
    path('responsaveis/novo/', views.responsavel_criar, name='responsavel_criar'),
    path('responsaveis/<int:pk>/editar/', views.responsavel_editar, name='responsavel_editar'),
    path('responsaveis/<int:pk>/redefinir-senha/', views.responsavel_redefinir_senha, name='responsavel_redefinir_senha'),
    path('responsaveis/<int:pk>/excluir/', views.responsavel_excluir, name='responsavel_excluir'),

    # Agendamentos
    path('agendamentos/', views.agendamentos_list, name='agendamentos_list'),
    path('agendamentos/<int:pk>/', views.agendamento_detalhes, name='agendamento_detalhes'),
    path('agendamentos/<int:pk>/excluir/', views.agendamento_excluir, name='agendamento_excluir'),

    # Professores
    path('professores/', views.professores_list, name='professores_list'),
    path('professores/criar/', views.professor_criar, name='professor_criar'),
    path('professores/<int:pk>/editar/', views.professor_editar, name='professor_editar'),
    path('professores/<int:pk>/transformar-em-aluna/',views.professor_transformar_em_aluna,name='professor_transformar_em_aluna'),
    path('professores/<int:pk>/excluir/', views.professor_excluir, name='professor_excluir'),

    # Controle de pagamento da professora (admin) e a tela dela
    path('pagamento-professoras/', pagamentos_views_controle.controle_pagamentos, name='controle_pagamentos'),
    path('professor/pagamentos/', pagamentos_views_controle.professor_pagamentos, name='professor_pagamentos'),
    path('professor/pagamentos/<int:pk>/', pagamentos_views_controle.professor_pagamento_detalhe, name='professor_pagamento_detalhe'),

    # Professor
    path('professor/dashboard/', views.professor_dashboard, name='professor_dashboard'),
    path('professor/turma/<int:pk>/', views.professor_turma_detalhes, name='professor_turma_detalhes'),
    path('professor/avisos/', views.professor_avisos, name='professor_avisos'),
    path('professor/agendamentos/', views.professor_agendamentos, name='professor_agendamentos'),

    #Ficha
    path('ficha-audicao/<int:pk>/', views.ficha_audicao, name='ficha_audicao'),
    path('ficha-audicao/<int:pk>/pdf/', views.ficha_pdf, name='ficha_pdf'),
]
from django.urls import path
from . import views, views_link, views_whatsapp

urlpatterns = [
    path('mensalidades/', views.mensalidades, name='mensalidades'),
    path('pagar/<int:mensalidade_id>/', views.pagar, name='pagar'),
    path('pagar/pix/<int:mensalidade_id>/', views.pagar_pix, name='pagar_pix'),
    path('verificar-pix/<str:payment_id>/', views.verificar_pagamento_pix, name='verificar_pagamento_pix'),
    path('sucesso/', views.pagamento_sucesso, name='pagamento_sucesso'),
    path('cancelado/', views.pagamento_cancelado, name='pagamento_cancelado'),
    
    # Página de pagamento sem login (link assinado enviado nos avisos de mensalidade)
    path('link/<str:token>/', views_link.pagar_por_link, name='pagar_por_link'),
    path('link/<str:token>/status/', views_link.status_por_link, name='status_por_link'),

    # Webhook do Asaas (não requer autenticação)
    path('webhook/asaas/', views.webhook_asaas, name='webhook_asaas'),    

    # Webhook do WhatsApp (Meta): resposta automática no número de avisos.
    # Autenticado por token de verificação (GET) e assinatura HMAC (POST).
    path('webhook/whatsapp/', views_whatsapp.webhook_whatsapp, name='webhook_whatsapp'),
]
from pathlib import Path
from decouple import config
import os
import dj_database_url



BASE_DIR = Path(__file__).resolve().parent.parent



# SECURITY
SECRET_KEY = config('SECRET_KEY')
DEBUG = config('DEBUG', default=False, cast=bool)



# ALLOWED_HOSTS
ALLOWED_HOSTS = config(
    'ALLOWED_HOSTS',
    default='localhost,127.0.0.1,web-production-4389a.up.railway.app,bailahcorpoecia.com,www.bailahcorpoecia.com'
).split(',')



# =========================
# MARCA / WHITE LABEL
# =========================
# Estas variáveis permitem "clonar" o sistema para outra escola apenas
# configurando o .env do novo deploy, sem tocar no código.
# Os defaults abaixo reproduzem exatamente o comportamento atual (BAILAH),
# então nenhum ambiente existente muda de comportamento até que alguém
# defina essas variáveis explicitamente.
SITE_NAME = config('SITE_NAME', default='BAILAH - Corpo e Cia')
COOKIE_DOMAIN = config('COOKIE_DOMAIN', default='.bailahcorpoecia.com')

# Token único usado para proteger a tela de configuração inicial
# (/setup-inicial/<token>/), que cria o primeiro usuário administrador
# de uma instância recém-implantada. Cada cliente/deploy deve ter o
# seu próprio valor, gerado uma vez (ex: com `python -c "import secrets;
# print(secrets.token_urlsafe(32))"`) e configurado no .env daquele
# deploy. Sem essa variável configurada, a tela fica desativada.
SETUP_TOKEN = config('SETUP_TOKEN', default='')



# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Cloudinary - como usamos apenas para arquivos de MIDIA (uploads),
    # staticfiles precisa vir ANTES, senao o comando collectstatic do
    # cloudinary_storage substitui o do Django/Whitenoise e quebra.
    'cloudinary_storage',
    'cloudinary',

    # Apps do projeto
    'core',
    'usuarios',
    'agenda',
    'pagamentos',
    'calendario_avisos',
    'admin_dashboard',
    'espetaculo',
    'presenca',
    'contratos',  # contratos, assinatura digital e bolsistas
    'precos',  # valores das turmas, descontos e campanhas
    'cantina',  # produtos e estoque da cantina


    # Email
    'anymail',
]



MIDDLEWARE = [
    'core.middleware.RegistrarPaginasLentasMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'csp.middleware.CSPMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'django_permissions_policy.PermissionsPolicyMiddleware',
]



ROOT_URLCONF = 'config.urls'


# Páginas que demoram mais que isso (em segundos) são registradas no log do
# servidor (ver core/middleware.py). Pode ser ajustado pela variável de
# ambiente LENTO_LIMITE_SEGUNDOS.
LENTO_LIMITE_SEGUNDOS = config('LENTO_LIMITE_SEGUNDOS', default=3, cast=float)


# Registro (log) de erros e de lentidão.
#
# Por padrão, com DEBUG desligado, o Django NÃO escreve no log do servidor
# o motivo de um "Internal Server Error" (o erro só iria por e-mail para
# ADMINS, que não está configurado) — então, em produção, o motivo real do
# erro desaparecia. Aqui mandamos esses erros (com todos os detalhes) para
# a saída padrão, que é o que aparece nos logs do Railway.
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'simples': {
            'format': '[%(levelname)s] %(asctime)s %(name)s: %(message)s',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'simples',
        },
    },
    'loggers': {
        # Erros de página (500): inclui o rastreamento completo do erro.
        'django.request': {
            'handlers': ['console'],
            'level': 'ERROR',
            'propagate': False,
        },
        # Páginas lentas (ver core/middleware.py).
        'lentidao': {
            'handlers': ['console'],
            'level': 'WARNING',
            'propagate': False,
        },
    },
}



TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'core.context_processors.marca',
                'core.context_processors.demonstracao',
            ],
        },
    },
]



WSGI_APPLICATION = 'config.wsgi.application'



# Database
DATABASE_URL = config('DATABASE_URL', default=None)


if DATABASE_URL:
    # Produção (Railway com PostgreSQL)
    DATABASES = {
        # conn_health_checks: antes de reaproveitar uma conexão guardada, o
        # Django confirma que ela ainda está viva. Sem isso, se o banco
        # derrubar uma conexão parada, a primeira página aberta depois
        # falha com "Internal Server Error".
        'default': dj_database_url.parse(
            DATABASE_URL,
            conn_max_age=600,
            conn_health_checks=True,
        )
    }
else:
    # Desenvolvimento (SQLite local)
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }



# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]



# Internationalization
LANGUAGE_CODE = 'pt-br'
TIME_ZONE = 'America/Sao_Paulo'
USE_I18N = True
USE_TZ = True



# Static files
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'


# Media files - AGORA VIA CLOUDINARY
CLOUDINARY_STORAGE = {
    'CLOUD_NAME': config('CLOUDINARY_CLOUD_NAME', default=''),
    'API_KEY': config('CLOUDINARY_API_KEY', default=''),
    'API_SECRET': config('CLOUDINARY_API_SECRET', default=''),
}

# Django 5.1+ removeu DEFAULT_FILE_STORAGE/STATICFILES_STORAGE em favor
# do dicionario unico STORAGES. Usar a sintaxe antiga aqui era ignorado
# silenciosamente pelo Django, e por isso os uploads continuavam indo
# para o storage local (FileSystemStorage) em vez do Cloudinary.
STORAGES = {
    'default': {
        'BACKEND': 'cloudinary_storage.storage.MediaCloudinaryStorage',
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage',
    },
}

# NOTA: o Django 6 nao usa mais este atributo internamente (foi
# substituido pelo STORAGES acima), mas o pacote cloudinary_storage
# ainda tem uma versao antiga do comando collectstatic que le esse
# atributo diretamente. Mantemos aqui so por compatibilidade com essa
# biblioteca de terceiros - nao afeta o funcionamento real do Django.
STATICFILES_STORAGE = STORAGES['staticfiles']['BACKEND']

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')



# Login/Logout
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'redirecionar_dashboard'
LOGOUT_REDIRECT_URL = 'home'



# Google Calendar
GOOGLE_CALENDAR_CREDENTIALS = BASE_DIR / 'config' / 'credentials' / 'google_calendar.json'
GOOGLE_CALENDAR_ID = config('GOOGLE_CALENDAR_ID', default='')



# Stripe
STRIPE_PUBLIC_KEY = config('STRIPE_PUBLIC_KEY', default='')
STRIPE_SECRET_KEY = config('STRIPE_SECRET_KEY', default='')
STRIPE_WEBHOOK_SECRET = config('STRIPE_WEBHOOK_SECRET', default='')



# Asaas
ASAAS_API_KEY = config('ASAAS_API_KEY', default='')
ASAAS_SANDBOX = config('ASAAS_SANDBOX', default='True') == 'True'
ASAAS_BASE_URL = 'https://api.asaas.com/v3'
ASAAS_WEBHOOK_TOKEN = config('ASAAS_WEBHOOK_TOKEN', default='')
ASAAS_USER_AGENT = config('ASAAS_USER_AGENT', default='bailah-corpo-e-cia')



# Default primary key
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'



# Security settings for production
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_SSL_REDIRECT = False  # Railway já faz isso
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = 'DENY'
    CSRF_COOKIE_DOMAIN = COOKIE_DOMAIN
    SESSION_COOKIE_DOMAIN = COOKIE_DOMAIN

    SECURE_HSTS_SECONDS = 31536000  # 1 ano
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True



# Permissions-Policy
PERMISSIONS_POLICY = {
    "accelerometer": [],
    "camera": ["self"],
    "geolocation": [],
    "gyroscope": [],
    "magnetometer": [],
    "microphone": [],
    "payment": [],
    "usb": [],
}



# Content-Security-Policy
# IMPORTANTE: agora que as imagens de upload vem do Cloudinary,
# precisamos liberar o dominio do Cloudinary no img-src, senao
# elas serao bloqueadas igual aconteceu com o Chart.js.
CONTENT_SECURITY_POLICY = {
    'DIRECTIVES': {
        'default-src': ["'self'"],
        'script-src': ["'self'", "'unsafe-inline'", "https://cdn.jsdelivr.net"],
        'style-src': ["'self'", "'unsafe-inline'"],
        'img-src': ["'self'", 'data:', 'https://res.cloudinary.com'],
        'font-src': ["'self'"],
        'connect-src': ["'self'"],
        'frame-src': ["'none'"],
        'object-src': ["'none'"],
        'base-uri': ["'self'"],
        'form-action': ["'self'"],
    },
}



# =========================
# EMAIL - BREVO (API)
# =========================
EMAIL_BACKEND = "anymail.backends.brevo.EmailBackend"


ANYMAIL = {
    "BREVO_API_KEY": config("BREVO_API_KEY", default=""),
}


DEFAULT_FROM_EMAIL = config(
    'DEFAULT_FROM_EMAIL',
    default='BAILAH <naoresponda@bailahcorpoecia.com>'
)


SERVER_EMAIL = DEFAULT_FROM_EMAIL
EMAIL_SUBJECT_PREFIX = config('EMAIL_SUBJECT_PREFIX', default='[BAILAH] ')



# CSRF e Security settings
CSRF_TRUSTED_ORIGINS = config(
    'CSRF_TRUSTED_ORIGINS',
    default='https://bailahcorpoecia.com,https://www.bailahcorpoecia.com,https://web-production-4389a.up.railway.app'
).split(',')


# Endereço público do site (usado nos links enviados por WhatsApp).
SITE_URL = config('SITE_URL', default='https://bailahcorpoecia.com').rstrip('/')

# Avisos de mensalidade com o link da página de pagamento (sem login).
# Só ligue DEPOIS de os templates "<nome>_link" estarem aprovados na Meta; enquanto
# estiver desligado (ou se o envio do template novo falhar), vale o aviso de sempre.
WHATSAPP_AVISOS_COM_LINK = config('WHATSAPP_AVISOS_COM_LINK', default=False, cast=bool)
# Validade do link de pagamento, em dias.
LINK_PAGAMENTO_VALIDADE_DIAS = config('LINK_PAGAMENTO_VALIDADE_DIAS', default=60, cast=int)

# WhatsApp Business API (Meta)
WHATSAPP_PHONE_NUMBER_ID = os.environ.get('WHATSAPP_PHONE_NUMBER_ID')
WHATSAPP_ACCESS_TOKEN = os.environ.get('WHATSAPP_ACCESS_TOKEN')
WHATSAPP_NUMERO_ESCOLA = os.environ.get('WHATSAPP_NUMERO_ESCOLA')

# Resposta automática para quem responde ao número de WhatsApp que serve
# apenas para disparo de avisos (ver pagamentos/views_whatsapp.py).
#   WHATSAPP_NUMERO_ATENDIMENTO -> número em que a escola ATENDE (o que é
#                                  informado na resposta). NÃO é o número de
#                                  disparos; WHATSAPP_NUMERO_ESCOLA não é usado.
#   WHATSAPP_VERIFY_TOKEN   -> texto qualquer, o mesmo cadastrado na Meta
#   WHATSAPP_APP_SECRET     -> "Chave secreta do app" (Configurações > Básico)
#   WHATSAPP_AUTORESPOSTA_ATIVA=false desliga a resposta sem remover o webhook
WHATSAPP_NUMERO_ATENDIMENTO = os.environ.get('WHATSAPP_NUMERO_ATENDIMENTO')
WHATSAPP_VERIFY_TOKEN = os.environ.get('WHATSAPP_VERIFY_TOKEN')
WHATSAPP_APP_SECRET = os.environ.get('WHATSAPP_APP_SECRET')
WHATSAPP_AUTORESPOSTA_ATIVA = (
    os.environ.get('WHATSAPP_AUTORESPOSTA_ATIVA', 'true').strip().lower()
    not in ('0', 'false', 'no', 'nao', 'não', 'off')
)

# Resumo de última hora dos avisos de ensaio (comando enviar_avisos_ensaio):
# avisos da semana em curso que o domingo não cobriu são enviados no próximo
# disparo diário, em vez de esperar o lembrete do dia.
#   AVISOS_ENSAIO_ENVIO_ATRASADO_ATIVO=false desliga, sem mexer no resto.
AVISOS_ENSAIO_ENVIO_ATRASADO_ATIVO = (
    os.environ.get('AVISOS_ENSAIO_ENVIO_ATRASADO_ATIVO', 'true').strip().lower()
    not in ('0', 'false', 'no', 'nao', 'não', 'off')
)


# ----------------------------------------------------------------------------
# MODO DEMONSTRAÇÃO
# Ligado só na instalação de demonstração (DEMO_MODE=1). Dados fictícios, sem
# envio real de e-mail, WhatsApp ou cobrança. Na instalação de verdade NÃO existe.
# ----------------------------------------------------------------------------
DEMO_MODE = config('DEMO_MODE', default=False, cast=bool)

if DEMO_MODE:
    EMAIL_BACKEND = 'django.core.mail.backends.dummy.EmailBackend'
    MIDDLEWARE.insert(MIDDLEWARE.index('django.contrib.messages.middleware.MessageMiddleware') + 1,
                      'core.demo.DemoMiddleware')

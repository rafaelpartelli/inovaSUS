import base64
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from nucleo.cripto import ler_chaves

BASE_DIR = Path(__file__).resolve().parent.parent
DEBUG = os.environ.get("INOVASUS_DEBUG", "0") == "1"


def obrigatoria(nome):
    valor = os.environ.get(nome, "")
    if not valor:
        raise ImproperlyConfigured(f"Defina a variável {nome}. Veja .env.example.")
    return valor


SECRET_KEY = obrigatoria("INOVASUS_SEGREDO")
CHAVES_CAMPO = ler_chaves(obrigatoria("INOVASUS_CHAVES_CAMPO"))
CHAVE_INDICE = base64.b64decode(obrigatoria("INOVASUS_CHAVE_INDICE"))
if len(CHAVE_INDICE) < 32:
    raise ImproperlyConfigured("INOVASUS_CHAVE_INDICE precisa ter ao menos 32 bytes.")

ALLOWED_HOSTS = os.environ.get("INOVASUS_HOSTS", "localhost,127.0.0.1").split(",")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "nucleo",
    "aps",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "nucleo.middleware.ContextoMunicipioMiddleware",
]
ROOT_URLCONF = "inovasus.urls"
WSGI_APPLICATION = "inovasus.wsgi.application"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "nucleo.context.menu",
            ]
        },
    }
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("INOVASUS_DB_NOME", "inovasus"),
        "USER": os.environ.get("INOVASUS_DB_USUARIO", "inovasus_app"),
        "PASSWORD": os.environ.get("INOVASUS_DB_SENHA", ""),
        "HOST": os.environ.get("INOVASUS_DB_HOST", "127.0.0.1"),
        "PORT": os.environ.get("INOVASUS_DB_PORTA", "5432"),
        "ATOMIC_REQUESTS": True,
        "OPTIONS": {"sslmode": os.environ.get("INOVASUS_DB_SSLMODE", "prefer")},
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
# Papel do banco usado pela aplicação. As permissões são dadas a ele na migração.
PAPEL_APLICACAO = os.environ.get("INOVASUS_PAPEL_APLICACAO", "inovasus_app")

AUTH_USER_MODEL = "nucleo.Usuario"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.Argon2PasswordHasher"]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LOGIN_URL = "entrar"
TENTATIVAS_LOGIN = 5
BLOQUEIO_MINUTOS = 15

# Sessão encerra após 15 minutos sem uso.
SESSION_COOKIE_AGE = 15 * 60
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = not DEBUG
SECURE_SSL_REDIRECT = os.environ.get("INOVASUS_FORCAR_HTTPS", "0" if DEBUG else "1") == "1"
SECURE_HSTS_SECONDS = 0 if DEBUG else 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG
X_FRAME_OPTIONS = "DENY"
ATRAS_DE_PROXY = os.environ.get("INOVASUS_ATRAS_DE_PROXY") == "1"
if ATRAS_DE_PROXY:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

LANGUAGE_CODE = "pt-br"
TIME_ZONE = os.environ.get("INOVASUS_FUSO", "America/Sao_Paulo")
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "estaticos"
STORAGES = {"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}

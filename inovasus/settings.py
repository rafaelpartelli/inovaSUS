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
    "urgencia",
    "gestao",
    "farmacia",
    "documentos",
    "integracoes",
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
                "integracoes.context.ambiente",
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
# Fase de teste com dados fictícios: aceita senha de 6 caracteres, inclusive só números.
SENHA_TESTE = os.environ.get("INOVASUS_SENHA_TESTE") == "1"
SENHA_MINIMA = 6 if SENHA_TESTE else 12
_validador = "django.contrib.auth.password_validation."
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": _validador + "UserAttributeSimilarityValidator"},
    {"NAME": _validador + "MinimumLengthValidator", "OPTIONS": {"min_length": SENHA_MINIMA}},
]
if not SENHA_TESTE:
    AUTH_PASSWORD_VALIDATORS += [
        {"NAME": _validador + "CommonPasswordValidator"},
        {"NAME": _validador + "NumericPasswordValidator"},
    ]
LOGIN_URL = "entrar"
TENTATIVAS_LOGIN = 5
BLOQUEIO_MINUTOS = 15

# Sessão encerra após 15 minutos sem uso.
SESSION_COOKIE_AGE = 15 * 60
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_HTTPONLY = True
# "automatico" e "certificado" cifram o acesso. "desligado" é só para teste com dados fictícios.
HTTPS = os.environ.get("INOVASUS_HTTPS", "automatico")
if HTTPS not in ("automatico", "certificado", "desligado"):
    raise ImproperlyConfigured("INOVASUS_HTTPS aceita automatico, certificado ou desligado.")
SEM_HTTPS = HTTPS == "desligado"
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = not (DEBUG or SEM_HTTPS)
SECURE_SSL_REDIRECT = os.environ.get("INOVASUS_FORCAR_HTTPS", "0" if DEBUG else "1") == "1"
SECURE_HSTS_SECONDS = 0 if DEBUG or SEM_HTTPS else 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = not (DEBUG or SEM_HTTPS)
X_FRAME_OPTIONS = "DENY"
ATRAS_DE_PROXY = os.environ.get("INOVASUS_ATRAS_DE_PROXY") == "1"
if ATRAS_DE_PROXY:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

LANGUAGE_CODE = "pt-br"
TIME_ZONE = os.environ.get("INOVASUS_FUSO", "America/Sao_Paulo")
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
# Anexos e o XML do CNES ficam só em memória: nunca passam pelo disco sem cifra.
FILE_UPLOAD_MAX_MEMORY_SIZE = 31 * 1024 * 1024
STATIC_ROOT = BASE_DIR / "estaticos"
STORAGES = {"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}


# Integrações. Todas nascem desligadas: só funcionam depois de preenchidas no .env.
def _ambiente(nome):
    return os.environ.get(f"INOVASUS_{nome}", "").strip()


GOVBR_AMBIENTE = _ambiente("GOVBR_AMBIENTE") or "homologacao"
GOVBR_CLIENT_ID = _ambiente("GOVBR_CLIENT_ID")
GOVBR_SEGREDO = _ambiente("GOVBR_SEGREDO")
GOVBR_RETORNO = _ambiente("GOVBR_RETORNO")  # endereço cadastrado na credencial
GOVBR_URL = _ambiente("GOVBR_URL")  # em branco, segue o ambiente

RNDS_AMBIENTE = _ambiente("RNDS_AMBIENTE") or "homologacao"
RNDS_UF = _ambiente("RNDS_UF").lower()
RNDS_CERTIFICADO = _ambiente("RNDS_CERTIFICADO")  # e-CNPJ A1 em PEM
RNDS_CHAVE = _ambiente("RNDS_CHAVE")
RNDS_CHAVE_SENHA = _ambiente("RNDS_CHAVE_SENHA")
RNDS_CNS = _ambiente("RNDS_CNS")  # usado quando o usuário não tem CNS no cadastro profissional

CENTRALIZADOR_NACIONAL = _ambiente("CENTRALIZADOR_NACIONAL")
CENTRALIZADOR_ESTADUAL = _ambiente("CENTRALIZADOR_ESTADUAL")

IA_URL = _ambiente("IA_URL")  # modelo local, por exemplo http://ia:11434
IA_MODELO = _ambiente("IA_MODELO") or "llama3.2"
RNDS_CERT_PEM = RNDS_CHAVE_PEM = ""  # só pela tela de configuração

#!/bin/sh
# Instalação guiada: gera as chaves, pergunta o essencial e sobe o sistema.
# Uso, dentro da pasta do projeto: sh scripts/instalar.sh
# Pode rodar de novo para atualizar: o arquivo .env existente nunca é sobrescrito.
set -eu
cd "$(dirname "$0")/.."

command -v docker >/dev/null || { echo "Instale o Docker com Compose antes de continuar."; exit 1; }
docker compose version >/dev/null 2>&1 || { echo "Falta o Docker Compose."; exit 1; }

chave() { head -c 32 /dev/urandom | base64 | tr -d '\n'; }
senha() { head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n'; }
perguntar() { printf '%s [%s]: ' "$1" "$2" >&2; read -r r || r=""; printf '%s' "${r:-$2}"; }

novo=0
if [ ! -f .env ]; then
    novo=1
    dominio=$(perguntar "Endereço pelo qual o navegador vai acessar" localhost)
    https=$(perguntar "HTTPS: automatico, certificado ou desligado (só teste)" automatico)
    case "$https" in automatico | certificado | desligado) ;; *) echo "Opção inválida."; exit 1 ;; esac
    umask 077
    cat >.env <<FIM
INOVASUS_SEGREDO=$(chave)
INOVASUS_CHAVES_CAMPO=1:$(chave)
INOVASUS_CHAVE_INDICE=$(chave)
POSTGRES_SENHA=$(senha)
INOVASUS_SENHA_DONO=$(senha)
INOVASUS_SENHA_APP=$(senha)
INOVASUS_DOMINIO=$dominio
INOVASUS_HTTPS=$https
INOVASUS_FUSO=America/Sao_Paulo
FIM
    echo "Arquivo .env criado. GUARDE UMA CÓPIA FORA DO SERVIDOR: sem ele os dados não se recuperam."
fi

docker compose up -d --build

if [ "$(perguntar "Instalar IA local, sem enviar nada para fora? Precisa de 4 GB livres (serviço em nuvem se configura depois, na tela) (s/n)" n)" = s ]; then
    modelo=$(perguntar "Modelo aberto da biblioteca do Ollama" qwen3:4b)
    docker compose --profile ia up -d ia
    docker compose --profile ia exec ia ollama pull "$modelo"
    printf 'INOVASUS_IA_URL=http://ia:11434\nINOVASUS_IA_MODELO=%s\n' "$modelo" >>.env
    docker compose up -d
fi

if [ "$novo" = 1 ]; then
    echo "Agora o primeiro município e o Administrador."
    ibge=$(perguntar "Código IBGE do município (7 números)" 0000000)
    nome=$(perguntar "Nome do município" "Meu município")
    uf=$(perguntar "UF" UF)
    usuario=$(perguntar "Nome de usuário do Administrador" admin.municipio)
    docker compose run --rm migrar python manage.py iniciar_municipio \
        --ibge "$ibge" --nome "$nome" --uf "$uf" --usuario "$usuario"
fi
echo "Pronto. Entre no sistema com o Administrador e abra Gestão, Configuração."

#!/bin/sh
# Cópia cifrada do banco (AES-256). Uso: SENHA_COPIA=... scripts/copia.sh destino.dump.gpg
# Guarde a senha e as chaves do .env fora do servidor. Sem as chaves, CPF e CNS não se recuperam.
set -eu
: "${SENHA_COPIA:?defina SENHA_COPIA}"
destino="${1:?informe o arquivo de destino}"
temporario=$(mktemp)
trap 'rm -f "$temporario"' EXIT
pg_dump -Fc -f "$temporario" "${BANCO:-inovasus}"
printf '%s' "$SENHA_COPIA" | gpg --batch --yes --pinentry-mode loopback --passphrase-fd 0 \
  --symmetric --cipher-algo AES256 -o "$destino" "$temporario"
echo "Cópia gravada em $destino"

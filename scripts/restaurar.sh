#!/bin/sh
# Restaura em um banco vazio. Uso: SENHA_COPIA=... scripts/restaurar.sh arquivo.dump.gpg nome_do_banco
set -eu
: "${SENHA_COPIA:?defina SENHA_COPIA}"
temporario=$(mktemp)
trap 'rm -f "$temporario"' EXIT
printf '%s' "$SENHA_COPIA" | gpg --batch --yes --pinentry-mode loopback --passphrase-fd 0 -o "$temporario" -d "${1:?arquivo}"
pg_restore --exit-on-error -d "${2:?banco de destino}" "$temporario"
echo "Restaurado em $2"

#!/bin/sh
# Executado pelo contêiner do PostgreSQL na primeira subida.
set -e
psql -v ON_ERROR_STOP=1 -U postgres -v senha_dono="'$INOVASUS_SENHA_DONO'" -v senha_app="'$INOVASUS_SENHA_APP'" \
  -f /papeis.sql

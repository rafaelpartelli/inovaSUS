# Desenvolvimento

Python 3.13, Django 5.2 (suporte longo), PostgreSQL 16.

```sh
pip install -r requirements.txt -r requirements-dev.txt
sudo -u postgres psql -c "CREATE ROLE inovasus_dono LOGIN CREATEDB PASSWORD 'dev'" \
  -c "CREATE ROLE inovasus_app LOGIN PASSWORD 'dev'" -c "GRANT inovasus_app TO inovasus_dono" \
  -c "CREATE DATABASE inovasus OWNER inovasus_dono"
export INOVASUS_DEBUG=1 INOVASUS_DB_USUARIO=inovasus_dono INOVASUS_DB_SENHA=dev
# defina também INOVASUS_SEGREDO, INOVASUS_CHAVES_CAMPO e INOVASUS_CHAVE_INDICE (veja .env.example)
python manage.py migrate
INOVASUS_SENHA_DEMO='uma-senha-longa-de-teste' python manage.py dados_ficticios
INOVASUS_DB_USUARIO=inovasus_app python manage.py runserver
```

Usuários de teste (só no município fictício): `admin`, `gestor`, `acs` e, por local de trabalho, `medico.aps`, `medico.ps`, `enfermeiro.aps`, `enfermeiro.ps`, `recepcao.aps`, `recepcao.ps`, `multi.aps`, `multi.ps`, `gerente.aps`, `gerente.ps` e `dentista.aps`. Rodar o comando de novo troca a senha deles e desativa os antigos `demo.`, sem alterar outros usuários.

Na fase de teste, `INOVASUS_SENHA_TESTE=1` aceita senha de 6 dígitos. Recepção, gerente, planejamento, coordenação e agente comunitário entram sem autenticador, por isso use só dados fictícios e deixe a variável vazia no uso real. Rodar `dados_ficticios` de novo troca a senha dos usuários de demonstração.

O `superusuario` abre todas as telas e configurações, para teste. Ele só é criado e só funciona com `INOVASUS_SENHA_TESTE=1` e no município fictício, exige autenticador, não pode ser concedido pela tela e suas ações ficam na auditoria.

Testes: `python manage.py test --noinput`. Eles trocam para o papel restrito do banco, para o isolamento valer como em produção.

## Tabela nova

Toda tabela com dado do município herda `DoMunicipio` e, na própria migração, recebe política de RLS, chave composta e permissões (veja `0002_seguranca_no_banco.py`).

Qualquer mudança no formato da trilha precisa manter a conferência dos registros antigos.

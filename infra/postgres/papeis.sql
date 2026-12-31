-- Rode uma vez como superusuário do PostgreSQL:
--   psql -v senha_dono="'...'" -v senha_app="'...'" -f infra/postgres/papeis.sql
-- O dono cria e altera tabelas (migrações). A aplicação só lê e grava dentro do
-- município da requisição.
CREATE ROLE inovasus_dono LOGIN PASSWORD :senha_dono;
CREATE ROLE inovasus_app LOGIN PASSWORD :senha_app NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
CREATE DATABASE inovasus OWNER inovasus_dono ENCODING 'UTF8';

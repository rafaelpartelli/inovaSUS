# Instalação e atualização

Para um servidor alugado na internet, comece pelo guia de [instalação em nuvem](nuvem.md).

## Requisitos

- Servidor com Docker e Docker Compose, e acesso à internet para montar as imagens.
- Para uso em rede: endereço (domínio ou IP) e portas 80 e 443 liberadas.

Os testes automáticos do repositório cobrem a aplicação e o banco, não a montagem das imagens Docker.

## Instalar

```sh
git clone https://github.com/rafaelpartelli/inovaSUS.git
cd inovaSUS
sh scripts/instalar.sh
```

**Guarde uma cópia do arquivo `.env` fora do servidor.** Sem as chaves, CPF e Cartão SUS não se recuperam.

Para fazer à mão:

```sh
cp .env.example .env        # preencha as chaves e senhas
docker compose up -d --build
docker compose run --rm migrar python manage.py iniciar_municipio \
  --ibge 0000000 --nome "Nome do município" --uf UF --usuario nome.admin
```

Acesse `https://` seguido do endereço em `INOVASUS_DOMINIO`. Em `localhost` o navegador avisa sobre o
certificado interno. No primeiro acesso, leia o código QR com um aplicativo autenticador.

## Atualizar

Um bloco por vez. Não use `docker compose down -v`: ele apaga o banco.

1. Faça a [cópia de segurança](#cópia-de-segurança).
2. Baixe a versão:

```sh
cd inovaSUS
git checkout main
git pull
```

3. Suba. As tabelas do banco são atualizadas na subida:

```sh
docker compose up -d --build
```

4. Confira. `db`, `app` e `web` ficam em execução e `migrar` encerra com código 0:

```sh
docker compose ps -a
```

## Modo de teste, com dados fictícios

Use um servidor separado do de produção. A senha passa a aceitar 6 caracteres e aparece um aviso nas telas.
Recepção, gerente, planejamento, coordenação e agente comunitário entram **sem** autenticador.

Um bloco por vez:

```sh
grep -q '^INOVASUS_SENHA_TESTE=1' .env || printf '\nINOVASUS_SENHA_TESTE=1\n' >> .env
```

```sh
docker compose up -d --build
```

```sh
read -rsp 'Senha de teste: ' INOVASUS_SENHA_DEMO; echo; export INOVASUS_SENHA_DEMO
```

```sh
docker compose run --rm -e INOVASUS_DEBUG=1 -e INOVASUS_SENHA_DEMO migrar python manage.py dados_ficticios
unset INOVASUS_SENHA_DEMO
```

O comando cria o município fictício (IBGE 0000001), uma UBS, um hospital com quatro leitos, uma CAF e os usuários:

| Onde | Usuários |
| --- | --- |
| Geral | `superusuario`, `admin`, `gestor`, `acs` |
| APS | `medico.aps`, `enfermeiro.aps`, `recepcao.aps`, `gerente.aps`, `multi.aps`, `dentista.aps`, `social.aps`, `fisio.aps` |
| PS/Hospital | `medico.ps`, `enfermeiro.ps`, `recepcao.ps`, `gerente.ps`, `multi.ps` |
| Farmácia | `farmacia.aps`, `farmacia.caf` |

O `superusuario` abre todas as telas, só funciona no modo de teste e no município fictício, e suas ações
ficam na auditoria. Rodar o comando de novo troca a senha dos usuários de teste.

Para sair do modo de teste, apague a linha `INOVASUS_SENHA_TESTE=1` do `.env` e rode
`docker compose up -d`. As contas de teste já criadas mantêm a senha: não leve esse banco para produção.

## Cópia de segurança

Antes de cada atualização, na pasta do projeto:

```sh
umask 077
docker compose exec -T db pg_dump -U postgres -Fc inovasus > ../copia-inovasus.dump && ls -lh ../copia-inovasus.dump
```

Só siga se o arquivo tiver tamanho maior que zero. Ele **não é cifrado**: guarde em local protegido, junto com
uma cópia separada do `.env`.

### Restaurar em um servidor novo

Use o mesmo `.env` da origem e um banco ainda vazio (servidor novo). Um bloco por vez:

```sh
docker compose up -d --wait db && sleep 10
```

```sh
docker compose exec -T db pg_restore -U postgres -d inovasus --exit-on-error < ../copia-inovasus.dump
```

```sh
docker compose up -d --build
```

Testado em 31/12/2026 com dados fictícios: os totais conferidos (cidadãos, usuários, trilha e regras de acesso
do banco) voltaram iguais. Repita o teste no seu servidor uma vez por mês.

`scripts/copia.sh` grava uma cópia cifrada e `scripts/restaurar.sh` restaura em um banco vazio. Precisam de
`pg_dump` 16 e `gpg` numa máquina com acesso ao banco, pelas variáveis `PGHOST`, `PGUSER` e `PGPASSWORD`.
O `docker-compose.yml` não expõe o banco para fora, e esses dois scripts ainda não foram testados com Docker.

## Problemas comuns

| Sintoma | O que fazer |
| --- | --- |
| "preencha o .env" | Falta chave ou senha no arquivo `.env` |
| Navegador insiste em https no modo sem HTTPS | Use uma janela anônima |
| Conta bloqueada | Cinco erros bloqueiam por 15 minutos |
| Ver o que aconteceu | `docker compose ps` e `docker compose logs app` |

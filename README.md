# inovaSUS

Sistema público de saúde de código aberto para secretarias municipais (SUS). Funciona no navegador.

**Situação:** versão 0.1, Fase 0 (núcleo) e início da Fase 1 (agenda, lista de atendimento, escuta inicial e prontuário). Ainda **não** está liberado para dados reais de pacientes e **não** envia informação ao Ministério da Saúde.

## O que já faz

| Área | Funções |
| --- | --- |
| Cadastros base | Cidadão (CPF e Cartão SUS, com atendimento mesmo sem documento), estabelecimento (CNES), equipe (INE), profissional, lotação (CBO e carga horária), microárea e domicílio |
| Acesso | Perfis por função e unidade, escolha da lotação, segundo fator, bloqueio por tentativas, sessão de 15 minutos |
| Proteção de dados | CPF e CNS cifrados (AES-256-GCM), isolamento entre municípios no próprio PostgreSQL, acesso excepcional com justificativa |
| Auditoria | Trilha de quem leu e gravou, somente de inclusão, com conferência de integridade |
| Gestão | Painel de qualidade do cadastro em percentual, com meta |
| Integração local | API documentada em `/api/v1/openapi.json` |

## Instalar

Precisa de Docker com Compose.

O modo mais simples é o instalador, que gera as chaves e pergunta só o essencial:

```sh
sh scripts/instalar.sh
```

Depois, o usuário do TI abre **Gestão, Configuração** e segue os passos. Para fazer à mão:

```sh
cp .env.example .env        # preencha as chaves e senhas
docker compose up -d --build
docker compose run --rm migrar python manage.py iniciar_municipio \
  --ibge 0000000 --nome "Nome do município" --uf UF --usuario nome.ti
```

Acesse `https://` seguido do endereço configurado em `INOVASUS_DOMINIO`. Em `localhost` o navegador avisa sobre o certificado interno.

## Testar

Veja [docs/desenvolvimento.md](docs/desenvolvimento.md).

## Documentos

- [Manual de uso](docs/manual.md)
- [Aderência ao e-SUS PEC](docs/aderencia-pec.md)
- [Rastreabilidade, segurança e portões de checagem](docs/rastreabilidade.md)
- [Plano de construção](docs/roteiro.md)
- [Desenvolvimento](docs/desenvolvimento.md)

## Licença

AGPL-3.0 ou posterior (sugerida; confirmar com o jurídico antes da primeira publicação).

Este projeto não é do Ministério da Saúde. Os fluxos seguem o que as equipes já conhecem, sem código, marca ou identidade visual do e-SUS PEC.

## Integrações, HTTPS e assistente

Veja [docs/integracoes.md](docs/integracoes.md).

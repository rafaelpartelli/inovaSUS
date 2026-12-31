# Integrações, HTTPS e assistente

Tudo nasce desligado. O sistema não envia dado de atendimento a nenhum destino.

## Configuração guiada (perfil TI)

`sh scripts/instalar.sh` gera as chaves, pergunta endereço e HTTPS e sobe o sistema. Depois, em
**Gestão, Configuração**, o TI vê o percentual pronto e preenche gov.br, certificado A1 (.pfx),
centralizadores e assistente. O que for salvo na tela vale sobre o `.env` e fica cifrado no banco.
O modo HTTPS só se muda no `.env`, porque depende do servidor web.

## CNES (unidades, equipes e lotações)

Em Configuração, **Importar XML do CNES** (arquivo `ImportarXMLCNES` do e-Gestor, .xml ou .zip).
O sistema confere antes de gravar, não apaga nada e não duplica ao repetir. O código IBGE do arquivo
precisa ser o do município instalado. Não cria usuários: o TI cria e dá o perfil.
O arquivo tem CPF de profissionais: não o copie para o repositório nem envie por canais abertos.

## HTTPS

No arquivo `.env`, escolha e depois rode `docker compose up -d --build`.

| `INOVASUS_HTTPS` | Uso | Endereço |
|---|---|---|
| `automatico` (padrão) | Produção. Domínio público ganha certificado automático; `localhost` usa certificado interno | https:// |
| `certificado` | Certificado próprio em `infra/certificados/cert.pem` e `key.pem` | https:// |
| `desligado` | Somente teste com dados fictícios. Mostra aviso em todas as telas | http:// |

Sem HTTPS, senha, código de 6 números e prontuário passam abertos pela rede, e os cookies deixam
de ser marcados como seguros. Em modo `desligado` o gov.br e a RNDS de produção ficam bloqueados.
Para acessar de outro computador, ponha o IP do servidor em `INOVASUS_DOMINIO`.
Se o navegador insistir em https ou a entrada falhar depois da troca, use uma janela anônima.

## Entrar com gov.br

1. A secretaria pede a credencial do Login Único e cadastra o endereço de retorno
   `https://SEU-ENDERECO/entrar/govbr/retorno/`.
2. Preencha `INOVASUS_GOVBR_CLIENT_ID`, `INOVASUS_GOVBR_SEGREDO` e `INOVASUS_GOVBR_RETORNO`.
3. Só entra quem já tem conta ligada a um profissional com o mesmo CPF. O segundo fator continua valendo.

Fonte: https://acesso.gov.br/roteiro-tecnico/iniciarintegracao.html . O endereço de produção usado é
`https://sso.acesso.gov.br`; confirme na credencial recebida.

## RNDS e CadSUS

A consulta ao CadSUS é feita pela RNDS (recurso `Patient`), com uma única credencial.

1. Solicitar acesso no Portal de Serviços do DATASUS, primeiro em homologação.
2. Ter certificado digital ICP-Brasil A1 (e-CNPJ) da secretaria, convertido para PEM, e o CNES ativo.
3. Criar a pasta `segredos/` (fica fora do repositório e da imagem), copiar os dois arquivos e preencher
   `INOVASUS_RNDS_CERTIFICADO=/segredos/certificado.pem` e `INOVASUS_RNDS_CHAVE=/segredos/chave.pem`.
   Os arquivos precisam ser legíveis pelo usuário do contêiner.
4. Cada profissional que consulta precisa ter CNS no cadastro.

Guia: https://rnds-guia.saude.gov.br . Ainda não testado contra a RNDS: o formato do identificador e a
resposta precisam ser conferidos na homologação.

## Centralizadores nacional e estadual

Os endereços podem ser configurados e testados (só abre a conexão). O envio não foi programado.
Antes de programar faltam o leiaute oficial (LEDI), a homologação e a decisão da secretaria.

## Assistente

- Lembretes por regra na tela de atendimento, sem serviço externo.
- Perguntas em texto, opcionais, com modelo local:

```sh
docker compose --profile ia up -d
docker compose --profile ia exec ia ollama pull llama3.2
# no .env: INOVASUS_IA_URL=http://ia:11434
docker compose up -d
```

Precisa de memória livre no servidor (cerca de 4 GB ou mais). O sistema recusa endereço fora da rede
interna e perguntas com número de documento. Nomes de pessoas não são detectados: não os escreva.

## Relatórios

Menu Gestão, Relatórios: metas, percentuais, classificação de risco e problemas mais frequentes, com
planilha CSV. Contagem de diagnóstico abaixo de 5 aparece como "<5". As metas são propostas, a confirmar.

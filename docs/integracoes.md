# Integrações, HTTPS e assistente

Tudo nasce desligado. O sistema não envia dado de atendimento a nenhum destino.

## Configuração guiada (perfil Administrador)

`sh scripts/instalar.sh` gera as chaves, pergunta endereço e HTTPS e sobe o sistema. Depois, em
**Gestão, Configuração**, o Administrador vê o percentual pronto e preenche gov.br, certificado A1 (.pfx),
centralizadores e assistente. O que for salvo na tela vale sobre o `.env` e fica cifrado no banco.
O modo HTTPS só se muda no `.env`, porque depende do servidor web.

## CNES (unidades, equipes e lotações)

Em Configuração, **Importar XML do CNES** (arquivo `ImportarXMLCNES` do e-Gestor, .xml ou .zip).
O sistema confere antes de gravar, não apaga nada e não duplica ao repetir. O código IBGE do arquivo
precisa ser o do município instalado. Não cria usuários: o Administrador cria e dá o perfil.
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
Os campos já foram medidos contra o leiaute LEDI 8.7.5 ([aderência](aderencia-pec.md)). Faltam gerar o arquivo,
a homologação e a decisão da secretaria.

## gov.br: o que entregar

No inovaSUS não se sobe arquivo do gov.br: o Administrador cola o Client ID e o segredo na tela Configuração.
No pedido da credencial, porém, há um anexo obrigatório: a chave pública PGP (`*.asc`) do responsável
técnico. A tela Configuração gera a chave, entrega o `.asc` para anexar e lê o `.gpg` que o gov.br devolve
com o Client ID e o segredo. A chave privada fica cifrada no banco.

1. O município precisa ter aderido à Rede Nacional de Governo Digital (https://plataforma.rede.gov.br/adesoes).
2. Um agente público com conta prata ou ouro faz o pedido em
   https://www.gov.br/governodigital/pt-br/estrategias-e-governanca-digital/transformacao-digital/servico-de-integracao-aos-produtos-de-identidade-digital-gov.br
3. Informe as URLs de retorno e de saída que a tela Configuração mostra (são as do inovaSUS, não as do PEC).
4. Para a produção: HTTPS, domínio terminado em .gov.br e um vídeo mostrando entrar e sair.

Fonte: manual do e-SUS APS, "Login GOV.BR" (11ª versão, 16/11/2026).

## Certificado do e-Gestor (RNDS e CadSUS)

O e-Gestor APS gera um arquivo `.pfx` ou `.p12` com senha. O Administrador envia esse arquivo na tela Configuração.
Para gerar: criar o token de implantação no e-Gestor (vale até 23h59 do dia) e pedir o credenciamento.
O roteiro do manual usa uma "Contra Chave" que o PEC exibe. O inovaSUS não gera esse código: a secretaria
precisa confirmar com o Ministério como credenciar um sistema próprio.

Fonte: manual do e-SUS APS, "Certificado Digital e-Gestor APS" (2ª versão, 06/11/2026).

## HTTPS automatizado

Fonte: manual do e-SUS APS, "Habilitação do HTTPS".

Com `INOVASUS_HTTPS=automatico` o certificado é emitido e renovado sozinho. Precisa de IP público,
domínio apontando para ele e portas 80 e 443 abertas, os mesmos requisitos do manual do PEC.

## Envio de produção a um PEC (ainda desligado)

A API LEDI do e-SUS APS aceita fichas de sistema próprio. O Administrador da Instalação do PEC gera usuário
e senha; o envio é `POST /api/recebimento/login` e depois `POST /api/v1/recebimento/ficha`, com um arquivo
`.esus` por ficha. Exige HTTPS no PEC. Não usa contra-chave. Vale para município que mantém um PEC como
centralizador, e não cobre pronto atendimento hospitalar nem internação.

O PEC também permite abrir um sistema externo pelo menu ou dentro do atendimento, com URL assinada
(HMAC-SHA256). Não resolve o credenciamento na RNDS.

Fontes: manual do e-SUS APS, "API de transmissão LEDI" e "Sistemas Externos" (2ª versão, 06/11/2026).

## Assistente

- Lembretes por regra na tela de atendimento, sem serviço externo.
- Perguntas em texto, opcionais, com qualquer modelo. O Administrador configura em Gestão, Configuração.
  A chave é gravada cifrada, não volta para a tela e nunca segue para outro endereço.

| Opção | Precisa de | Texto da pergunta | Custo |
| --- | --- | --- | --- |
| Ollama no próprio servidor | Memória livre (cerca de 4 GB ou mais) | Não sai | Só o servidor |
| Outro servidor seu, compatível com a API da OpenAI (vLLM, LM Studio, LocalAI) | Endereço e modelo | Não sai, se for rede interna | Só o servidor |
| OpenRouter | Chave e, se quiser, o modelo (padrão: `openrouter/free`) | Sai | Há modelos gratuitos, com limite de uso |
| Groq | Chave e nome do modelo | Sai | Há camada gratuita, com limite de uso |
| Anthropic, OpenAI ou Google | Chave | Sai | Cobrado pelo provedor |

Fora da rede interna o sistema exige `https://` e chave. CPF e Cartão SUS são barrados, mas nome e outros
dados não têm como ser detectados: a equipe deve ser orientada e a secretaria deve avaliar o contrato e a LGPD.
Serviços gratuitos podem guardar as perguntas e usá-las para treinar modelos; no OpenRouter há opção na conta
para impedir. Limites e condições mudam: confira no site do serviço antes de contratar.

Modelo aberto no servidor, com [qwen3:4b](https://ollama.com/library/qwen3:4b) (licença Apache 2.0, cerca de 2,5 GB de download):

```sh
docker compose --profile ia up -d
docker compose --profile ia exec ia ollama pull qwen3:4b
```

Depois, na tela Configuração, escolha **Modelo aberto no próprio servidor (Ollama)** e o modelo `qwen3:4b`.
Sem placa de vídeo a resposta pode demorar; o sistema desiste após 75 segundos. O tempo não foi medido.

## Relatórios

Menu Gestão, Relatórios: cinco áreas com meta, cálculo e planilha CSV. Veja [farmacia.md](farmacia.md#relatórios).
Contagem de diagnóstico abaixo de 5 aparece como "<5".

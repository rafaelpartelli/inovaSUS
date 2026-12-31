# inovaSUS

Sistema de saúde de código aberto para secretarias municipais (SUS), usado pelo navegador.
Reúne, num só cadastro, a Atenção Primária (APS), o pronto atendimento e a internação.

## Situação

**Versão 0.1, em teste. Não use com dados reais de pacientes.**

| Ponto | Hoje |
| --- | --- |
| Envio de produção ao Ministério da Saúde | Não envia nada |
| Campos da ficha de atendimento individual do e-SUS APS (LEDI) | 26 de 32 completos (81%) |
| gov.br, CadSUS, RNDS e assistente por chave | Preparados, sem teste contra os serviços reais |
| Revisão humana do código, teste de invasão e relatório de impacto (LGPD) | Pendentes |
| Piloto em unidade de saúde | Pendente |

## O que já faz

| Área | Funções |
| --- | --- |
| Cadastros | Cidadão (atende mesmo sem documento), estabelecimento, equipe, profissional, lotação, microárea, domicílio e leitos; importação do XML do CNES |
| APS | Agenda, lista de atendimento, triagem com risco, prontuário SOAP com CIAP-2, CID-10 e SIGTAP, consumo alimentar, linhas de cuidado, anexos e resumo do cidadão |
| Pronto atendimento | Chegada, classificação em cinco cores, atendimento, observação e desfecho |
| Internação | Admissão, evolução e alta, com contato da UBS após a saída |
| Gestão | Qualidade do cadastro e relatórios em percentual, com metas propostas e planilha CSV |
| Acesso e proteção | Perfis por local de trabalho, segundo fator, CPF e CNS cifrados, isolamento entre municípios no banco e trilha de auditoria |

## O que ainda não existe

Receita e atestado, pedido e resultado estruturado de exame, prescrição hospitalar com checagem de
enfermagem, vacinação, saúde bucal (odontograma), visita domiciliar, farmácia, regulação, AIH,
assinatura digital ICP-Brasil e uso sem internet. Detalhes em [docs/roteiro.md](docs/roteiro.md).

## Começar

Precisa de um servidor com Docker e Docker Compose.

```sh
git clone https://github.com/rafaelpartelli/inovaSUS.git
cd inovaSUS
sh scripts/instalar.sh
```

Enquanto o pull request 1 não estiver no ramo principal, rode `git checkout claude/project-thread-iqwwcx`
antes do instalador.

O instalador gera as chaves, pergunta endereço e HTTPS e cria o primeiro Administrador.
Passo a passo, atualização, modo de teste e cópia de segurança: [docs/instalacao.md](docs/instalacao.md).

## Documentos

| Para quem | Documento |
| --- | --- |
| Gestor e equipe de saúde | [Manual de uso](docs/manual.md), [Pronto atendimento e internação](docs/urgencia.md) |
| Quem instala | [Instalação](docs/instalacao.md), [Integrações e HTTPS](docs/integracoes.md) |
| Proteção de dados e auditoria | [Rastreabilidade e checagem](docs/rastreabilidade.md), [Segurança](SECURITY.md) |
| Planejamento | [Roteiro](docs/roteiro.md), [Aderência ao e-SUS PEC](docs/aderencia-pec.md), [Mudanças](CHANGELOG.md) |
| Quem desenvolve | [Desenvolvimento](docs/desenvolvimento.md), [Como contribuir](CONTRIBUTING.md), [Código de conduta](CODE_OF_CONDUCT.md) |

## Licença

[AGPL-3.0 ou posterior](LICENSE), a confirmar com o jurídico. As tabelas de códigos têm origem e
condições próprias, descritas em [aps/dados/LEIAME.md](aps/dados/LEIAME.md).

Este projeto não é do Ministério da Saúde. Os fluxos seguem o que as equipes já conhecem, sem
código, marca ou identidade visual do e-SUS PEC.

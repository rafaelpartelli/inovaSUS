# inovaSUS

![inovaSUS](docs/marca/inovasus-horizontal.svg)

Sistema de saúde de código aberto para secretarias municipais (SUS), usado pelo navegador.
Reúne, num só cadastro, a Atenção Primária (APS) com saúde bucal, a farmácia, o pronto atendimento e a internação.

## Princípios

Todo módulo preza pela simplicidade, pela qualidade da informação e pela agilidade do atendimento, para que
quem usa o sistema e quem é atendido tenham a melhor experiência.

## Situação

**Versão 0.4.2, em teste. Não use com dados reais de pacientes.**

| Ponto | Hoje |
| --- | --- |
| Envio de produção ao Ministério da Saúde | Não envia nada |
| Campos da ficha de atendimento individual (LEDI APS 8.7.5) | 32 de 35 completos (91%) |
| Campos da ficha de atendimento odontológico (LEDI APS 8.7.5) | 27 de 29 completos (93%) |
| Arquivo LEDI para envio ao e-SUS | Ainda não é gerado |
| gov.br, CadSUS, RNDS e assistente de IA | Preparados, sem teste contra os serviços reais |
| Revisão humana do código, teste de invasão e relatório de impacto (LGPD) | Pendentes |
| Piloto em unidade de saúde | Pendente |

## O que já faz

| Área | Funções |
| --- | --- |
| Cadastros | Cidadão (atende mesmo sem documento), estabelecimento, equipe, profissional, lotação, microárea, domicílio e leitos; importação do XML do CNES |
| APS | Agenda, lista de atendimento, triagem com risco, prontuário SOAP com CIAP-2, CID-10 e SIGTAP, consumo alimentar, linhas de cuidado, anexos e resumo do cidadão |
| Saúde bucal | Atendimento odontológico com os campos da ficha, odontograma com CPO-D e histórico |
| Pronto atendimento | Chegada, classificação em cinco cores, atendimento, observação e desfecho |
| Internação | Mapa de leitos, admissão, evolução e alta, com contato da UBS após a saída |
| Farmácia e CAF | Prescrição ligada ao atendimento, dispensação por lote, pedidos das unidades, distribuição e validade |
| Documentos | Atestado, declaração, receitas, encaminhamento, laudo e orientações para imprimir, por categoria profissional |
| Vacina | Cartão de vacina no prontuário, com o calendário de apoio e baixa no estoque |
| Gestão das unidades | Painéis da APS, Hospitalar e do PS, com capacidade instalada, ocupação, estoque e consumo |
| Gestão | Qualidade do cadastro e relatórios por área em percentual, com metas, cálculo e planilha CSV |
| Acesso e proteção | Perfis por local de trabalho, segundo fator, CPF e CNS cifrados, isolamento entre municípios no banco e trilha de auditoria |

## O que ainda não existe

Pedido de exame para o laboratório, prescrição hospitalar com checagem de enfermagem,
envio de vacina à RNDS, geração do arquivo para o e-SUS, visita domiciliar, atividade coletiva, envio à BNAFAR,
regulação, AIH, assinatura digital ICP-Brasil e uso sem internet.
Detalhes em [docs/roteiro.md](docs/roteiro.md).

## O que ainda não foi testado

| Item | Situação |
| --- | --- |
| Montagem das imagens Docker | Fora dos testes automáticos; subida conferida à mão em 31/12/2026, sem o pacote do gov.br (`gpg`) |
| Restauração da cópia de segurança | Conferida à mão com dados fictícios; falta repetir no servidor real |
| Instalação em um provedor de nuvem | Não testada |
| gov.br, CadSUS, RNDS, centralizadores e assistente de IA | Nunca conectados ao serviço real |
| Telas | Sem validação por equipe de saúde |
| Calendário vacinal | Sem revisão de profissional de imunização |

## Começar

Precisa de um servidor com Docker e Docker Compose.

```sh
git clone https://github.com/rafaelpartelli/inovaSUS.git
cd inovaSUS
sh scripts/instalar.sh
```

O instalador gera as chaves, pergunta endereço e HTTPS e cria o primeiro Administrador.
Passo a passo, atualização, modo de teste e cópia de segurança: [docs/instalacao.md](docs/instalacao.md).

## Documentos

| Para quem | Documento |
| --- | --- |
| Gestor e equipe de saúde | [Manual de uso](docs/manual.md), [Documentos para imprimir](docs/documentos.md), [Saúde bucal](docs/odontologia.md), [Pronto atendimento e internação](docs/urgencia.md), [Gestão e vacina](docs/gestao.md), [Farmácia e relatórios](docs/farmacia.md), [Módulo CAF](docs/caf.md) |
| Quem instala | [Instalação](docs/instalacao.md), [Instalação em nuvem](docs/nuvem.md), [Atualizar para a 0.4.0](docs/atualizacao.md), [Integrações e HTTPS](docs/integracoes.md) |
| Proteção de dados e auditoria | [Rastreabilidade e checagem](docs/rastreabilidade.md), [Segurança](SECURITY.md) |
| Planejamento | [Roteiro](docs/roteiro.md), [Aderência ao e-SUS PEC](docs/aderencia-pec.md), [Mudanças](CHANGELOG.md), [Marca e design](docs/marca.md) |
| Quem desenvolve | [Desenvolvimento](docs/desenvolvimento.md), [Como contribuir](CONTRIBUTING.md), [Código de conduta](CODE_OF_CONDUCT.md) |

## Licença

[AGPL-3.0 ou posterior](LICENSE), a confirmar com o jurídico. As tabelas de códigos têm origem e
condições próprias, descritas em [aps/dados/LEIAME.md](aps/dados/LEIAME.md).

Este projeto não é do Ministério da Saúde. Os fluxos seguem o que as equipes já conhecem, sem
código, marca ou identidade visual do e-SUS PEC.

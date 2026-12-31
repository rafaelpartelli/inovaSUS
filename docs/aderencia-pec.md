# Aderência ao e-SUS PEC (31/12/2026)

**Não é 100%.** Só foi possível medir os campos de envio, pela documentação LEDI APS 6.3.4 da
[Ficha de Atendimento Individual](https://integracao.esusaps.bridge.ufsc.tech/v634/ledi/documentacao/estrutura_arquivos/dicionario-fai.html).
O manual de telas do PEC não respondeu nesta data; o comportamento das telas não foi conferido.

## Campos da ficha: 26 de 32 completos (81%), 1 parcial (3%), 5 faltando (16%)

| Situação | Campos |
|---|---|
| Parcial | Medicamentos: dose e posologia em texto livre; o PEC exige frequência codificada |
| Faltando | Número do prontuário, eMulti que participou, racionalidade em saúde, resultados de exames estruturados (datas e valor), participação de profissional convidado |

Sexo, nascimento, CPF e CNS vêm do cadastro; o turno sai do horário de início na hora do envio.
Os leiautes das outras fichas (odontológica, visita, atividade coletiva, vacinação, procedimentos) não foram medidos.

## Funções do PEC que ainda não existem aqui (lista não exaustiva, não conferida no manual)

Antecedentes, receita e atestado impressos, gráficos de crescimento, vacinação, visita domiciliar,
atendimento odontológico, atividade coletiva, assinatura digital e envio ao Siaps.

## Para chegar a 100%

1. Completar os 6 campos acima (maior ganho com menor esforço).
2. Validar as telas, seção por seção, com uma equipe que usa o PEC.
3. Gerar o arquivo LEDI e validar no ambiente de teste.

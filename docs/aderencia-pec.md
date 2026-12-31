# Aderência ao e-SUS APS (31/12/2026)

Medida campo a campo pelo leiaute oficial LEDI APS 8.7.5
([documentação](https://integracao.esusaps.bridge.ufsc.tech/8.7/8.7.5/ledi/documentacao/)).

**Nenhuma ficha está em 100%.** O número abaixo diz quantos campos o sistema registra. Ele não prova que o
e-SUS aceita o envio: o arquivo LEDI ainda não é gerado, e as telas não foram validadas por equipe que usa o PEC.

| Ficha | Campos | Completos | Parciais | Faltando |
| --- | --- | --- | --- | --- |
| Atendimento individual | 35 | 32 (91%) | 2 (6%) | 1 (3%) |
| Atendimento odontológico | 29 | 27 (93%) | 2 (7%) | 0 |

Na medição anterior, com o leiaute 6.3.4, a ficha individual estava em 26 de 32 (81%). A odontológica não existia.

## O que impede os 100%

| Campo | Fichas | Situação | O que falta |
| --- | --- | --- | --- |
| Medicamentos (código CATMAT) | As duas | Parcial | O leiaute exige o código. Ele é copiado do cadastro do item no estoque; não há tabela CATMAT no sistema |
| Problemas e condições (identificadores) | As duas | Parcial | Faltam os identificadores do problema e da sua evolução, que nascem junto com a geração do arquivo |
| Profissional que finaliza a observação | Individual | Faltando | Registrar o segundo profissional quando o cidadão fica em observação |

## Ficha de atendimento individual (35)

Os 34 campos numerados do atendimento e o bloco do profissional que finaliza a observação.

| Campos | Situação |
| --- | --- |
| Número do prontuário, local, tipo de atendimento | Completo |
| CNS, CPF, nascimento, sexo, sem CPF e justificativa | Completo, vem do cadastro |
| Turno, data e hora inicial e final | Completo, vem do horário do atendimento |
| Medições, aleitamento, DUM, idade gestacional, gravidez planejada, gestas, partos | Completo |
| Atenção domiciliar, exames, vacina em dia, observação, eMulti, condutas, racionalidade | Completo |
| Encaminhamentos, resultados de exames (18 com resultado estruturado), OCI, IVCF-20 | Completo |
| Participação do cidadão e do profissional convidado | Completo |
| Medicamentos | Parcial |
| Problemas e condições | Parcial |
| Profissional que finaliza a observação | Faltando |

## Ficha de atendimento odontológico (29)

| Campos | Situação |
| --- | --- |
| Identificação (nascimento, CNS, CPF, sexo, sem CPF e justificativa) | Completo, vem do cadastro |
| Número do prontuário, gestante, necessidades especiais, local, tipo de atendimento | Completo |
| Condutas e encaminhamentos odontológicos, material fornecido, vigilância em saúde bucal, tipo de consulta | Completo |
| Procedimentos com quantidade, exames, resultados, medições, participação, OCI, IVCF-20 | Completo |
| Turno, data e hora inicial e final | Completo, vem do horário do atendimento |
| Medicamentos | Parcial |
| Problemas e condições | Parcial |

O odontograma (dentes, faces e CPO-D) é apoio clínico: não faz parte da ficha enviada.

## Próximas metas

| Meta | Ganho | Alvo |
| --- | --- | --- |
| Carregar a tabela CATMAT oficial | Fecha medicamentos nas duas fichas | Individual 94%, odontológica 97% |
| Gerar o arquivo LEDI, com os identificadores | Fecha problemas e permite testar o aceite | Individual 97%, odontológica 100% |
| Registrar quem finaliza a observação | Fecha a ficha individual | Individual 100% |
| Validar telas e arquivo com equipe que usa o PEC | Comprova o que hoje é só medição de campo | Aceite no ambiente de teste |

Os leiautes de visita domiciliar, atividade coletiva, vacinação e procedimentos não foram medidos.

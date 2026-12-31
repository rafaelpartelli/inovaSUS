# Rastreabilidade, segurança e checagem

## Requisito, norma e teste

| Requisito | Base | Onde está | Teste | Envio ao Ministério |
| --- | --- | --- | --- | --- |
| Atender sem documento, com regularização | Universalidade (Lei 8.080/1990); CPF como identificador do cidadão | `Pessoa.sem_documento_motivo` | `test_sem_documento_e_atendido_com_prazo` | CadSUS (ainda não) |
| CPF e CNS válidos e sem duplicidade | Cadastro nacional | `validadores.py`, restrições únicas | `test_nao_duplica`, `test_cns_*` | CadSUS (ainda não) |
| Raça/cor obrigatória e autodeclarada | Portaria GM/MS 344/2017 | `Pessoa.raca_cor` | painel | Siaps e demais (ainda não) |
| CNPJ com letras | IN RFB 2.229/2024 | `cnpj_dv` | exemplo da Receita | não se aplica |
| Estabelecimento, equipe, profissional, carga horária | PNAB; SCNES | `Estabelecimento`, `Equipe`, `Lotacao` | `test_listas_e_formularios_abrem` | SCNES (ainda não) |
| Menor privilégio | LGPD (Lei 13.709/2018) | `acesso.py` | `Acesso.*` | não se aplica |
| Cifragem de identificadores | LGPD, dado sensível | `cripto.py` | `test_documento_vai_cifrado_para_o_banco` | não se aplica |
| Isolamento entre municípios | LGPD; descentralização | migração 0002 | `Isolamento.*` | não se aplica |
| Trilha de leitura e escrita | LGPD | `RegistroAuditoria` | `Trilha.*` | não se aplica |

## APS (Fase 1)

| Requisito | Base | Onde está | Teste | Envio |
| --- | --- | --- | --- | --- |
| Acolhimento com classificação de risco | PNAB; Caderno de Atenção Básica 28 | `aps.EscutaInicial` | `test_fluxo_da_chegada_ao_prontuario` | Siaps (ainda não) |
| Prontuário SOAP com CIAP-2 e CID-10 | Registro clínico orientado por problemas; e-SUS APS | `aps.Registro` | idem | Siaps (ainda não) |
| Campos e códigos da ficha de atendimento individual | LEDI APS 8.7.5, dicionário FAI | `aps/tabelas.py`, `aps/forms.py` | `test_fluxo_*`, `test_problema_em_aberto_*` | Siaps (ainda não gera o arquivo) |
| Marcadores de consumo alimentar | SISVAN; LEDI, ficha de marcadores | `aps/consumo.py` | `test_fila_por_risco_e_consumo_*` | SISVAN/Siaps (ainda não) |
| Registro finalizado não se altera | Lei 13.787/2018 | gatilho no banco | `test_texto_cifrado_e_registro_finalizado_imutavel` | não se aplica |
| Sigilo do prontuário | LGPD; sigilo profissional | `acesso.py`, `aps/regras.py` | `test_quem_nao_ve_dado_clinico` | não se aplica |

Metas propostas da APS, em 30 dias: 95% de quem aguardou com atendimento concluído, 90% da demanda espontânea com classificação de risco e 85% de comparecimento na agenda.

As bases normativas desta tabela ainda não foram conferidas em fonte oficial (portão G0).

| Atendimento odontológico | LEDI APS 8.7.5, dicionário FAO | `aps/forms.py`, `aps/tabelas.py` | `aps/tests/test_ficha.py` | Siaps (ainda não gera o arquivo) |
| Odontograma sem apagar registro | Registro clínico | `aps.RegistroDental` | `aps/tests/test_odonto.py` | não se aplica |

## Farmácia, vacina e gestão

| Requisito | Base | Onde está | Teste | Envio |
| --- | --- | --- | --- | --- |
| Entrega pelo lote que vence primeiro e bloqueio de vencido | Assistência Farmacêutica (PNAF) | `farmacia/regras.py` | `test_entrega_baixa_o_lote_que_vence_primeiro_e_bloqueia_vencido` | BNAFAR (ainda não) |
| Pedido da unidade e envio pela CAF | PNAF | `farmacia` | `test_pedido_da_unidade_e_envio_da_caf` | BNAFAR (ainda não) |
| Dose aplicada baixa o estoque e não se altera | PNI | `gestao` | `test_dose_aplicada_baixa_o_estoque_e_nao_muda` | RNDS (ainda não) |
| Capacidade e ocupação por município | Gestão do serviço | `gestao` | `test_paineis_por_perfil`, `test_outro_municipio_nao_entra_na_capacidade` | não se aplica |

## Classificação de risco

| Requisito | Base | Onde está | Teste | Envio |
| --- | --- | --- | --- | --- |
| Técnico de enfermagem não classifica risco | Resolução Cofen 661/2021 | `documentos/regras.py`, `aps/forms.py`, `urgencia/views.py` | `test_tecnico_de_enfermagem_faz_triagem_sem_classificar_risco` | não se aplica |

## Documentos para imprimir

| Requisito | Base | Onde está | Teste | Envio |
| --- | --- | --- | --- | --- |
| Cada categoria emite só o que pode | Conselhos profissionais; Portaria SVS/MS 344/1998; Resolução Cofen 801/2026 | `documentos/tipos.py`, `documentos/regras.py` | `test_cada_categoria_emite_so_o_que_pode` | não se aplica |
| Campos, vias e limites da receita de controle especial | Portaria SVS/MS 344/1998; RDC Anvisa 1.000/2025 | `documentos` | `test_receita_de_controle_exige_o_que_a_norma_pede` | SNCR (não integrado; só papel) |
| Documento emitido não se altera, só se cancela | Lei 13.787/2018 | permissão no banco | `test_recepcao_so_declara_e_documento_nao_muda` | não se aplica |
| Técnico e auxiliar de saúde bucal sem autorização | Lei 11.889/2008 | `nucleo/forms.py`, `documentos/regras.py` | `test_tecnico_de_saude_bucal_*` | não se aplica |

## Pronto atendimento e internação

| Requisito | Base | Onde está | Teste | Envio |
| --- | --- | --- | --- | --- |
| Classificação de risco e tempo-alvo | Rede de Urgência; protocolo a definir pelo serviço | `urgencia.Passagem` | `urgencia/tests` | SIA (ainda não) |
| Internação, evolução e alta | PNHOSP | `urgencia.Internacao` | `urgencia/tests` | SIH (ainda não) |
| Contato após a saída | Coordenação do cuidado pela APS | `urgencia.Contato` | `urgencia/tests` | não se aplica |

## Metas do painel (propostas, sem linha de base)

CPF 95%, CNS 90%, raça/cor 95%, domicílio 90%, profissionais com lotação 100%, equipes com profissional 100%, microáreas com agente 100%.

## O que a proteção não cobre

- Nome, nascimento, endereço e demais campos não são cifrados por campo. Cifre o disco e as cópias.
- Quem tem o dono do banco ou o servidor pode desativar proteções. A conferência da trilha detecta alteração e remoção no meio, mas **não** detecta o corte dos últimos registros nem a reescrita da sequência inteira. Exporte o último hash periodicamente para fora do servidor.
- No modo de teste há senha de 6 caracteres, perfis sem autenticador e um superusuário. Nada disso vale para dados reais.
- O Administrador cria acessos e poderia dar a si mesmo um perfil clínico. A criação fica na trilha e deve ser revisada por outra pessoa.
- O Cartão SUS e o nome aparecem nos resultados da busca para quem tem permissão.

## Portões de checagem

| Portão | Situação |
| --- | --- |
| G0 norma | Parcial. Parte das fontes oficiais não abriu na conferência de 31/12/2026; analista do SUS deve revisar |
| G1 protótipo | Pendente: teste com recepção, ACS e TI |
| G2 código | Testes automáticos verdes; falta revisão humana |
| G3 envio | Não se aplica ainda |
| G4 segurança e LGPD | Pendente: DPO, relatório de impacto e teste de invasão |
| G5 piloto | Pendente |
| G6 produção | Pendente |

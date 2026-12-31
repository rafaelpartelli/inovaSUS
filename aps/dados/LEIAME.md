# Tabelas de códigos

`cid10.tsv`: CID-10 em português, revisão 2008, dado público do Ministério da Saúde (DATASUS,
`CID10CSV.zip`). Obtida do pacote `@br-health-kit/cid10` 1.0.0 (npm), que declara redistribuir o
conteúdo sem alteração. Aqui ficam só código (sem ponto) e descrição. Falta conferir com o arquivo
original do DATASUS.

`ciap2.tsv`: CIAP-2, 686 códigos, do CodeSystem `BRCIAP2` 1.1.0 publicado pela SES-GO em
fhir.saude.go.gov.br/r4/reds-go (baixado em 31/12/2026; o arquivo declara situação "draft").
A CIAP é uma classificação da WONCA: o jurídico precisa confirmar as condições de redistribuição.

## sigtap.tsv

5.023 procedimentos, competência 08/2026. Cópia do pacote público `@br-health-kit/sigtap` (npm, MIT), que
declara como fonte o arquivo `TabelaUnificada_202608_v2608141139.zip` do FTP do DATASUS. **Não foi baixado
direto do site oficial.** Para usar o mês oficial: `python3 scripts/atualizar_sigtap.py TabelaUnificada_AAAAMM.zip`.

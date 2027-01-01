# Mudanças

## 0.4.2 (01/01/2027)

- A carga de dados fictícios volta a rodar em base criada por versão anterior (parava com CPF de profissional repetido).
- Documento do módulo CAF (`docs/caf.md`).

## 0.4.1 (31/12/2026)

Revisão da versão.

- **Muda o comportamento:** técnico e auxiliar de enfermagem registram a triagem, mas não classificam risco nem liberam o cidadão; no pronto atendimento, não classificam (Resolução Cofen 661/2021).
- Lista de atendimento mostra "Sem classificação"; a meta de classificação de risco conta só quem foi classificado.
- Aviso de erro do servidor de aplicação na subida do Docker corrigido.
- Roteiro de restauração da cópia de segurança, testado com dados fictícios.

## 0.4.0 (31/12/2026)

- Assistente com qualquer modelo: Ollama, servidor compatível com a API da OpenAI, OpenRouter, Groq, Anthropic, OpenAI ou Google.
- A chave gravada não é reaproveitada ao trocar de endereço; fora da rede interna exige HTTPS.
- Guia de instalação em nuvem.
- Modelo local sugerido em instalações novas: `qwen3:4b`.

## 0.3.0 (31/12/2026)

- Logomarca e design próprios.
- Documentos para imprimir: atestado, declaração de comparecimento, receita, receita de controle especial, encaminhamento, laudo ou relatório e orientações.
- Psicólogo, assistente social, fisioterapeuta e demais categorias de nível superior com atendimento e documentos da sua área.
- Prescrição limitada por CBO a médico, cirurgião-dentista e enfermeiro. **Muda o comportamento:** técnico de enfermagem e categorias não prescritoras deixam de lançar medicamento.
- Perfil de dentista recusado para técnico e auxiliar em saúde bucal.
- Endereço e telefone no cadastro de estabelecimento.

## 0.2.0 (31/12/2026)

- Cartão de vacina na APS, com calendário de apoio 2026 e baixa no estoque.
- Estoque e consumo por unidade; capacidade instalada e taxa de ocupação.
- Painéis de Gestão da APS, Hospitalar e do PS; mapa de leitos e telas com mais ícones.
- Farmácia: prescrição ligada à APS, ao PS e à internação, dispensação por lote, pedidos e distribuição pela CAF.
- Relatórios por área (APS, Urgência, Internação, Farmácia e Vacinação) com meta, cálculo, fonte e CSV.
- Perfil sugerido pelo CBO ao criar usuário; perfil Farmácia.
- Atendimento odontológico com os campos da ficha do e-SUS APS, odontograma, CPO-D e histórico.
- Ficha individual: número do prontuário, eMulti, racionalidade, profissional convidado, resultados de exames, OCI, frequência e via de medicamento codificadas e justificativas oficiais para quem não tem CPF.
- Código CATMAT no cadastro do item, copiado para a prescrição.

## 0.1.0 (31/12/2026)

- Senha de 6 caracteres e superusuário somente no modo de teste; usuários de teste sem o prefixo "demo.".
- Leiame, instalação, manual, segurança, contribuição e código de conduta revisados.
- Perfis por local de trabalho (APS ou PS/Hospital), com escolha da unidade ao entrar; TI passa a Administrador e Secretário a Gestor SUS.
- Pronto atendimento com classificação de risco, internação com leitos, evolução e alta, e pós-alta na UBS.
- Assistente por chave de API (Anthropic, OpenAI ou Google), com aviso de que a pergunta sai do município.
- gov.br: chave PGP gerada na tela, leitura do arquivo .gpg da credencial e saída também no gov.br.
- Caixa de seleção de CIAP-2, CID-10 e SIGTAP; resumo do cidadão com histórico completo, linhas de cuidado, exames sugeridos e anexos cifrados.
- Configuração guiada pelo perfil TI, instalador e importação do XML do CNES.
- Perfis de cirurgia-dentista e eMulti.
- Modo de teste sem HTTPS (`INOVASUS_HTTPS=desligado`) e opção de certificado próprio.
- Entrada com gov.br, consulta ao CadSUS pela RNDS e centralizadores preparados (desligados; nada é enviado).
- Relatórios agregados com planilha CSV e assistente com lembretes e modelo local opcional.
- Núcleo da Fase 0: cadastros base, perfis, segundo fator, isolamento por município, cifragem de CPF e CNS, trilha de auditoria, painel de qualidade do cadastro e API.
- APS: agenda, lista de atendimento, escuta inicial com classificação de risco, prontuário SOAP orientado a problemas com os campos da ficha de atendimento do e-SUS APS, adendo, alergias, busca de CID-10, triagem de enfermagem com fila por risco, marcadores de consumo alimentar do SISVAN, justificativa de 50 caracteres para consulta fora do atendimento e indicadores de 30 dias.
- Visual com menu lateral por grupos, menu rápido, folha de identificação do cidadão e alteração da própria senha.

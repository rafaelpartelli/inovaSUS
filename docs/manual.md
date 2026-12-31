# Manual de uso

## Entrar

1. Abra o endereço do sistema e informe usuário e senha.
2. Se o perfil for sensível, informe o código do aplicativo autenticador. No primeiro acesso, leia o QR.
3. Escolha onde vai trabalhar, quando o sistema perguntar. Só vale o local escolhido.

Cinco erros seguidos bloqueiam a conta por 15 minutos. A sessão encerra após 15 minutos sem uso.
O menu com o seu nome tem a troca de local, a alteração de senha e a saída.

## Perfis

| Perfil | Vê | Faz | Autenticador |
| --- | --- | --- | --- |
| Administrador | Rede, usuários, auditoria, configuração e painéis. Não abre cadastro de cidadão | Cadastros de rede, acessos, integrações, leitos, itens do estoque e capacidade | Sim |
| Gestor SUS | Painéis, rede, CAF e integrações | Consulta | Sim |
| Planejamento | Painéis, rede e CAF | Consulta | Não |
| Coordenação da APS | Painéis e rede | Equipes, microáreas e domicílios | Não |
| Gerente (APS ou PS/Hospital) | Painéis, rede, agenda e CAF | Lotações, microáreas, domicílios, leitos, estoque, capacidade e pedidos à CAF | Não |
| Auditoria | Painel, rede e trilha | Abre cadastro só com justificativa | Sim |
| Médico | Cidadãos, prontuário e estoque | Triagem, atendimento, vacina, prescrição, classificação, alta e admissão | Sim |
| Enfermagem | Cidadãos, prontuário e estoque | Triagem, atendimento, vacina, prescrição, entrega, pedidos, classificação e evolução | Sim |
| Cirurgia-dentista | Cidadãos e prontuário | Atendimento, odontograma, prescrição e documentos | Sim |
| Nível superior (eMulti) | Cidadãos, prontuário e internação | Atendimento, evolução e documentos da sua categoria | Sim |
| Farmácia (unidade ou CAF) | Estoque, filas de entrega e CAF | Entrega, itens, lançamentos, pedidos e distribuição | Sim |
| Recepção | Cidadãos, agenda e fila, sem dado clínico | Cadastra, agenda e registra chegada | Não |
| Agente comunitário | A própria microárea | Cadastra e atualiza | Não |

Prescrição é só para médico, cirurgião-dentista e enfermeiro, conferida pelo CBO. Psicologia, serviço social,
fisioterapia e as demais categorias de nível superior atendem e emitem os documentos da sua área.
Técnico e auxiliar não prescrevem nem emitem documentos. Veja [Documentos para imprimir](documentos.md).

**Triagem:** técnico e auxiliar de enfermagem registram queixa e medidas; a classificação de risco é do
enfermeiro (ou de outro profissional de nível superior na APS, e do médico no pronto atendimento).

Ao criar o usuário, o sistema sugere o perfil pelo CBO. Cargos de gestão o Administrador escolhe.

## Primeiros passos do município (Administrador)

1. Importe o XML do CNES em **Configuração**, ou cadastre estabelecimentos, equipes, profissionais e lotações.
2. Crie os usuários. Profissional de saúde fica ligado ao cadastro de profissional.
3. Cadastre os leitos do hospital.
4. A coordenação ou o gerente cria microáreas e domicílios.

**Sem vínculo do CNES:** crie o acesso sem unidade fixa, com o local de trabalho (APS ou PS/Hospital) e o
CBO. A pessoa escolhe a unidade ao entrar, o sistema cria a lotação se não existir e registra na auditoria.
Depois do vínculo, encerre esse acesso e crie outro com a unidade fixa.

## Cidadão

- Busque por CPF, Cartão SUS ou nome antes de criar. Não existe lista aberta.
- Sem CPF, informe o motivo. O atendimento não é negado e o cadastro tem um ano para regularizar.
- O agente comunitário vê a própria microárea. Para abrir outro cadastro, informa o documento e justifica.

## APS

1. A recepção adiciona o cidadão à lista de atendimento, ou clica em "Chegou" na agenda do dia.
2. A triagem registra queixa, CIAP-2, sinais vitais, medidas, risco e desfecho. A fila se ordena pelo risco.
3. Em "Atender", o profissional vê alergias, problemas e histórico e registra no SOAP orientado a problemas.
4. "Salvar rascunho" guarda sem encerrar. "Finalizar" exige tipo, local, um problema avaliado e uma
   conduta. Depois disso o registro não muda: use adendo.
5. Arquivos PDF, JPG ou PNG de até 5 MB podem ser anexados ao atendimento.
6. Medicamento prescrito vai para a fila da farmácia ao finalizar. Informe a frequência, que é obrigatória
   fora da dose única.

O prontuário abre enquanto há atendimento aberto na sua unidade. Fora disso, o sistema pede justificativa de
pelo menos 50 caracteres, sem contar espaços, e grava na auditoria.

## Saúde bucal

Atendimento odontológico e odontograma: [odontologia.md](odontologia.md).

## Farmácia

Da prescrição à entrega, pedidos e CAF: [farmacia.md](farmacia.md).

## Pronto atendimento e internação

Veja [urgencia.md](urgencia.md).

## Gestão, estoque e vacina

Veja [gestao.md](gestao.md).

## Relatórios e assistente

- **Relatórios:** APS, Urgência, Internação, Farmácia e Vacinação, em percentual por período, com planilha CSV.
  As metas são propostas, a confirmar.
- **Assistente:** lembretes no atendimento. Perguntas em texto dependem de configuração; não escreva nome
  nem documento de paciente. Veja [integracoes.md](integracoes.md).

## Sem internet ou energia

O sistema precisa de rede até o servidor. Registre em papel e digite depois.

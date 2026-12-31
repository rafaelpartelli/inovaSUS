# Manual de uso

## Entrar

1. Abra o endereço do sistema no navegador e informe usuário e senha.
2. Se tiver mais de uma lotação, escolha como quer acessar. Só vale a escolhida.
3. Perfis com acesso sensível usam um segundo fator: no primeiro acesso, leia o código QR com um aplicativo autenticador.

Cinco erros seguidos bloqueiam a conta por 15 minutos. A sessão encerra após 15 minutos sem uso.

O menu do seu nome, no alto à direita, tem a troca de lotação, a alteração de senha e a saída.

## Cidadão

- Busque por CPF, Cartão SUS ou nome. Não existe lista aberta.
- Antes de criar, busque. O sistema recusa CPF ou CNS repetido e avisa sobre nome e nascimento iguais.
- Sem CPF, informe o motivo. O atendimento não é negado e o cadastro recebe prazo de um ano para regularizar.
- O agente comunitário vê a própria microárea. Para abrir outro cadastro, informa o documento exato e justifica.

## Atendimento na unidade (APS)

1. A recepção busca o cidadão e adiciona à lista de atendimento, ou clica em "Chegou" na agenda do dia.
2. Enfermagem ou médico faz a triagem: queixa, CIAP-2, sinais vitais, antropometria, classificação de risco e desfecho (manter na lista ou orientar e liberar, só em risco baixo ou não agudo). Dali também se abrem os marcadores de consumo alimentar. A fila se ordena pelo risco e pela chegada.
3. Em "Atender", o profissional vê alergias, problemas e atendimentos anteriores e registra no SOAP orientado a problemas. Em Avaliação, a lista de problemas do cidadão já vem preenchida: marque o que foi avaliado e acrescente o que é novo. Em Plano ficam exames, procedimentos, medicamentos, encaminhamentos e, para pessoa idosa, o IVCF-20 (no Objetivo).
4. "Salvar rascunho" guarda sem encerrar. "Finalizar" exige tipo, local, ao menos um problema avaliado (CIAP-2 ou CID-10) e uma conduta. Depois disso o registro não muda: use adendo.
5. Quem sai antes é marcado como "Não aguardou".

Para agendar, abra a ficha do cidadão e use "Agendar consulta". O prontuário abre direto enquanto há atendimento aberto na sua unidade. Fora disso, o sistema pede justificativa com pelo menos 50 caracteres, sem contar espaços, e grava na trilha.

Ainda não há prescrição, atestado, pedido de exame, assinatura ICP-Brasil nem envio ao Ministério. Não substitui o e-SUS PEC.

## Primeiros passos do município

A TI cria, nesta ordem: estabelecimentos, equipes, profissionais, lotações e usuários. A coordenação ou o gerente cria microáreas e domicílios. Para um agente comunitário, ligue o usuário ao cadastro de profissional e à microárea.

## Local de trabalho

Enquanto o vínculo pelo CNES não estiver feito, o Administrador cria o acesso sem unidade fixa, informando o local de trabalho (APS ou PS/Hospital) e, para profissional de saúde, o CBO. Ao entrar, a pessoa escolhe a unidade. O sistema cria a lotação nessa unidade, se não existir, e registra a escolha na trilha. Depois do vínculo do CNES, o Administrador encerra esse acesso e cria outro com a unidade fixa.

## Perfis

| Perfil | Vê | Faz |
| --- | --- | --- |
| Gestor SUS e Planejamento | Painel e cadastros de rede | Consulta |
| Coordenação da APS | Painel e rede | Equipes, microáreas, domicílios |
| Gerente de unidade | Rede | Lotações, microáreas e domicílios da unidade |
| Administrador | Rede, usuários e trilha | Cadastros de rede e acessos; não abre cadastro de cidadão |
| Auditoria | Painel, rede e trilha | Abre cadastro somente com justificativa |
| Médico e Enfermagem | Cidadãos, agenda, lista e prontuário | Escuta inicial, atendimento SOAP, problemas e alergias |
| Recepção | Cidadãos, agenda e lista, sem dado clínico | Cadastra, agenda e organiza a fila |
| Agente comunitário | Própria microárea | Cadastra e atualiza |

## Cópia de segurança

Diariamente, com o dono do banco: `scripts/copia.sh`. Teste a restauração todo mês com `scripts/restaurar.sh`. Guarde uma cópia fora do prédio e as chaves do `.env` em cofre separado.

No Docker, rode os scripts em uma máquina com `pg_dump` 16 e `gpg`, apontando para o banco com as variáveis `PGHOST`, `PGUSER` e `PGPASSWORD`.

## Sem internet ou energia

Esta versão precisa de rede até o servidor. Registre em papel e digite depois. O funcionamento sem internet no território está no roteiro.

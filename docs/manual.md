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

## Primeiros passos do município

A TI cria, nesta ordem: estabelecimentos, equipes, profissionais, lotações e usuários. A coordenação ou o gerente cria microáreas e domicílios. Para um agente comunitário, ligue o usuário ao cadastro de profissional e à microárea.

## Perfis

| Perfil | Vê | Faz |
| --- | --- | --- |
| Secretário e Planejamento | Painel e cadastros de rede | Consulta |
| Coordenação da APS | Painel e rede | Equipes, microáreas, domicílios |
| Gerente de unidade | Rede | Lotações, microáreas e domicílios da unidade |
| TI e proteção de dados | Rede, usuários e trilha | Cadastros de rede e acessos; não abre cadastro de cidadão |
| Auditoria | Painel, rede e trilha | Abre cadastro somente com justificativa |
| Médico, Enfermagem, Recepção | Cidadãos | Cadastra e atualiza |
| Agente comunitário | Própria microárea | Cadastra e atualiza |

## Cópia de segurança

Diariamente, com o dono do banco: `scripts/copia.sh`. Teste a restauração todo mês com `scripts/restaurar.sh`. Guarde uma cópia fora do prédio e as chaves do `.env` em cofre separado.

No Docker, rode os scripts em uma máquina com `pg_dump` 16 e `gpg`, apontando para o banco com as variáveis `PGHOST`, `PGUSER` e `PGPASSWORD`.

## Sem internet ou energia

Esta versão precisa de rede até o servidor. Registre em papel e digite depois. O funcionamento sem internet no território está no roteiro.

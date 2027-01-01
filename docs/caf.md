# Módulo CAF: Central de Abastecimento Farmacêutico

Relatório executivo. Situação em 01/01/2027, versão 0.4.2, **em teste e sem dados reais**.

## Introdução

A CAF é onde o município recebe, guarda e distribui medicamentos e insumos. Quando ela não enxerga o saldo
das unidades, o resultado costuma ser falta em uma ponta e vencimento em outra. O módulo reúne num só lugar
os pedidos das unidades, o envio por lote, o que está abaixo do mínimo e o que vai vencer.

## Resultado

| Indicador | Situação |
| --- | --- |
| Funções essenciais listadas abaixo | 8 de 15 prontas (53%), 2 parciais (13%) e 5 não feitas (33%) |
| Testes automáticos do fluxo principal (entrega por lote e pedido com envio) | Passando |
| Uso por equipe de farmácia | 0%: ainda não validado |
| Envio à BNAFAR | 0%: não envia |

## Funções

| Função | Situação | Observação |
| --- | --- | --- |
| Entrada com lote e validade | Pronta | Lançada em **Estoque e consumo**, na CAF |
| Pedido da unidade | Pronta | Um toque pede o que está abaixo do mínimo, até o dobro do mínimo |
| Resposta ao pedido | Pronta | Envio total, parcial ou recusa, com o saldo da CAF à vista |
| Envio sem pedido | Pronta | Para campanha ou remanejamento a partir da CAF |
| Saída do que vence primeiro e bloqueio de vencido | Pronta | Vale para envio e entrega ao cidadão |
| Itens abaixo do mínimo em toda a rede | Pronta | Por unidade e item |
| Alerta de validade em 90 dias | Pronta | Saldo por lote é estimado |
| Trilha de quem pediu, enviou e lançou | Pronta | Lançamento não se apaga; erro se corrige com ajuste |
| Inventário | Parcial | Há ajuste para mais e para menos, sem contagem guiada |
| Relatório para a BNAFAR | Parcial | Planilha de movimentação; **não é o leiaute oficial** |
| Fornecedor, nota fiscal, preço e fonte do recurso | Não feita | |
| Conferência do recebimento pela unidade | Não feita | Hoje o envio já entra no estoque de destino |
| Programação de compras pelo consumo médio | Não feita | |
| Escrituração de medicamentos controlados (Portaria SVS/MS 344/1998) | Não feita | Não usar o sistema como livro de registro |
| Temperatura e rede de frio | Não feita | |

## Fluxo

| Passo | Quem | Onde |
| --- | --- | --- |
| 1. Receber o fornecedor | Farmácia da CAF | Estoque e consumo: entrada com lote e validade |
| 2. Pedir | Farmácia, enfermagem ou gerente da unidade | Estoque e consumo: **pedir à CAF** |
| 3. Responder | Farmácia com a CAF como local de trabalho | Farmácia, **CAF** |
| 4. Entregar ao cidadão | Farmácia ou enfermagem | Farmácia, **Dispensação** |
| 5. Acompanhar | Gestor, planejamento e gerente | Painéis da tela CAF e relatórios de Farmácia |

## Quem acessa

| Perfil | Vê a CAF | Distribui | Pede |
| --- | --- | --- | --- |
| Farmácia com local de trabalho CAF | Sim | Sim | Não |
| Farmácia da unidade | Sim | Não | Sim |
| Enfermagem | Não | Não | Sim |
| Gerente | Sim | Não | Sim |
| Gestor SUS, Planejamento e Administrador | Sim | Não | Não |

## Preparar

1. Cadastre um estabelecimento do tipo **Central de Abastecimento Farmacêutico**.
2. Crie o usuário com perfil **Farmácia** e local de trabalho **CAF**.
3. Cadastre os itens com estoque mínimo e lance as entradas com lote e validade.

No modo de teste já existe o usuário `farmacia.caf`.

## Metas propostas (sem linha de base)

| Meta | Alvo | Como superar |
| --- | --- | --- |
| Pedidos respondidos em até 48 horas | 90% | Rotina fixa de separação por rota |
| Pedidos atendidos por completo | 85% | Programar compra pelo consumo médio |
| Itens essenciais sem falta na rede | 95% | Rever o estoque mínimo todo mês |
| Perda por vencimento sobre o recebido | Menos de 2% | Remanejar o que vence em 90 dias |
| Acerto do inventário | 98% | Contagem rotativa semanal |

O sistema ainda **não calcula** esses cinco indicadores: eles precisam ser acompanhados à parte.

## Próximo passo

Fazer a conferência de recebimento pela unidade e a entrada com fornecedor e nota fiscal. Com isso, as funções
prontas passam de 53% para 67%.

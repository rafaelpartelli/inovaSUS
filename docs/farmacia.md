# Farmácia, CAF e relatórios

## Do prontuário à entrega

| Passo | Onde | Quem |
| --- | --- | --- |
| Prescrever | Na APS, ao finalizar o atendimento (sem digitar de novo). No PS e na internação, botão **Prescrever medicamento** | Médico, enfermagem, dentista |
| Entregar | Farmácia, **Dispensação**: fila da unidade ou busca por nome, CPF ou Cartão SUS | Farmácia e enfermagem |
| Repor | **Estoque e consumo**: um botão pede à CAF o que está abaixo do mínimo | Farmácia, enfermagem, gerente |
| Distribuir | Farmácia, **CAF**: responde pedidos ou envia sem pedido | Farmácia com a CAF como local de trabalho |

- A entrega baixa o estoque, saindo primeiro o lote que vence primeiro. Lote vencido não é entregue nem enviado.
- Entrega parcial é permitida. Prazo para retirada: 30 dias, ou 180 para uso contínuo (conferir a norma local).
- O saldo por lote é uma estimativa calculada a partir dos lançamentos.
- A prescrição **não é receita assinada**: não há impressão nem assinatura ICP-Brasil.

Para o código CATMAT sair na prescrição, preencha-o no cadastro do item. O sistema não traz a tabela oficial.

## Preparar a CAF

1. Cadastre um estabelecimento com o tipo **Central de Abastecimento Farmacêutico**.
2. Crie o usuário com o perfil **Farmácia** e local de trabalho **CAF**.
3. Cadastre os itens em **Estoque e consumo** e lance as entradas com lote e validade.

Situação completa do módulo, com o que falta: [Módulo CAF](caf.md).

## Relatórios

Cinco áreas: APS, Urgência, Internação, Farmácia e Vacinação. Cada indicador mostra resultado em percentual,
meta, cálculo, fonte e números, com planilha CSV. As metas são **propostas**, a confirmar pela secretaria, e
não substituem os indicadores oficiais.

A planilha "Movimentação (base BNAFAR)" não tem dado de cidadão. Ela **não é o leiaute oficial** e nada é enviado.

# Atualização 0.2.0

## Roteiro único do servidor

Um bloco por vez. Não use `docker compose down -v`: ele apaga o banco.

1. Faça a [cópia de segurança](instalacao.md#cópia-de-segurança).
2. Baixe a versão:

```sh
cd inovaSUS
git checkout main
git pull
```

3. Suba. As tabelas novas são criadas sozinhas:

```sh
docker compose up -d --build
```

4. Somente no servidor de teste, crie a CAF fictícia e os usuários `farmacia.aps` e `farmacia.caf`
   (o comando também troca a senha dos demais usuários de teste):

```sh
read -rsp 'Senha de teste: ' INOVASUS_SENHA_DEMO; echo; export INOVASUS_SENHA_DEMO
```

```sh
docker compose run --rm -e INOVASUS_DEBUG=1 -e INOVASUS_SENHA_DEMO migrar python manage.py dados_ficticios
unset INOVASUS_SENHA_DEMO
```

## O que entra

Cartão de vacina, estoque e consumo, capacidade e ocupação, painéis de gestão, mapa de leitos, farmácia
ligada à APS, ao PS e à internação, CAF, relatórios por área, perfil sugerido pelo CBO ao criar usuário,
atendimento odontológico com odontograma e os campos que faltavam na ficha individual.

## O que foi pedido ou previsto e ficou de fora

| Item | Situação | O que falta |
| --- | --- | --- |
| gov.br, CadSUS e RNDS | Preparados e desligados | Credencial, acesso e certificado da secretaria; nunca testados no serviço real |
| Envio aos centralizadores, RNDS, Siaps e BNAFAR | Não envia nada | Decisão de ligar e homologação |
| Assistente de IA | Aceita a chave de API | Teste com uma chave real |
| Prontuário igual ao e-SUS PEC | Individual 91% e odontológica 93% dos campos | CATMAT, identificadores do problema, quem finaliza a observação e validação por equipe que usa o PEC |
| Arquivo LEDI para o e-SUS | Não é gerado | Próxima entrega; sem ele o aceite não é testado |
| Credenciamento no e-Gestor | Em aberto | O e-Gestor pede contra-chave que só o PEC gera; confirmar com o Ministério |
| Tabela SIGTAP oficial | Cópia 08/2026 de pacote público | O site oficial recusou o acesso; carregar o arquivo com `scripts/atualizar_sigtap.py` |
| CID-10 e CIAP-2 | Em uso | Conferir a CID-10 no DATASUS e a licença da CIAP-2 |
| Visita domiciliar e atividade coletiva | Não feito | Próximas entregas da APS |
| Receita, atestado e assinatura ICP-Brasil | Não feito | Próxima entrega |
| Funcionamento sem internet | Não feito | Projeto próprio de sincronização |
| Calendário vacinal | Em uso como apoio | Revisão por profissional de imunização |
| Restauração da cópia no Docker | Sem roteiro testado | Testar antes de qualquer dado real |
| Imagem Docker | Não montada nos testes desta versão | Conferir na atualização do servidor |

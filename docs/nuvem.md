# Instalação em nuvem

Vale para qualquer servidor virtual com Linux e Docker, de qualquer empresa. O roteiro ainda **não foi
testado em um provedor**, e o sistema está em teste: **não use dados reais de pacientes**.

## Antes de contratar

| Item | O que exigir |
| --- | --- |
| Local dos dados | Centro de dados no Brasil. Fora do país há transferência internacional (LGPD, art. 33) e é preciso base legal |
| Contrato | Papel do provedor no tratamento dos dados, incidentes, exclusão ao fim e parecer do jurídico |
| Servidor | Ubuntu atualizado, disco cifrado se o provedor oferecer, e endereço IP fixo |
| Tamanho | Sem IA local, comece pequeno e acompanhe o uso (não houve medição de carga). Com IA local, some ao menos 4 GB de memória livre |
| Endereço | Um domínio apontando para o IP do servidor |

## Instalar

1. No painel do provedor, libere só as portas 80 e 443. A porta 22 (acesso remoto) fica restrita ao seu IP,
   com chave SSH e sem senha.
2. Instale o Docker pelo [guia oficial](https://docs.docker.com/engine/install/ubuntu/).
3. Baixe e instale:

```sh
git clone https://github.com/rafaelpartelli/inovaSUS.git
cd inovaSUS
sh scripts/instalar.sh
```

4. No instalador, informe o domínio e mantenha **HTTPS automatico**. Nunca use `desligado` na internet.
5. Não use o modo de teste (senha de 6 caracteres e superusuário) em servidor aberto na internet.

## Cópias e atualização

- Guarde o `.env` fora do servidor. Sem ele os dados cifrados não se recuperam.
- Faça a [cópia de segurança](instalacao.md#cópia-de-segurança) todo dia e leve para outro local.
- Teste a restauração em um servidor separado antes de qualquer dado real.
- Atualize o sistema pelo [roteiro](atualizacao.md) e o Linux pelas correções de segurança.

## Inteligência artificial na nuvem

| Caminho | Quando usar |
| --- | --- |
| Modelo aberto no mesmo servidor | Nada sai; aceita resposta mais lenta sem placa de vídeo |
| Servidor próprio de IA com placa de vídeo | Mais rapidez, com custo maior |
| Serviço com camada gratuita (OpenRouter, Groq) | Só para teste e perguntas sem informação sensível |

Detalhes em [Integrações](integracoes.md#assistente).

## Metas antes de abrir às equipes

| Meta | Alvo |
| --- | --- |
| Acesso por HTTPS | 100% |
| Cópias diárias concluídas | 100% |
| Restauração testada | 1 por mês |
| Usuários com perfil sensível usando autenticador | 100% |

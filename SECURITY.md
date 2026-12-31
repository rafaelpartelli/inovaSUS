# Segurança

## Relatar uma falha

Use o relato privado de vulnerabilidade do GitHub (aba **Security**, "Report a vulnerability"). Se o botão
não aparecer, abra uma issue pedindo um canal privado, **sem** descrever a falha.

Nunca inclua dado real de paciente, senha ou chave em issue, código, teste ou captura de tela.

## Versões

Só o ramo mais recente recebe correção. O sistema está em teste e não deve receber dados reais.

## Antes de usar com dados reais

- [ ] `INOVASUS_SENHA_TESTE` vazio e banco novo, sem contas de teste.
- [ ] `INOVASUS_DEBUG` vazio e HTTPS ligado.
- [ ] Disco e cópias cifrados, com restauração testada.
- [ ] Chaves do `.env` guardadas fora do servidor.
- [ ] Encarregado de dados, relatório de impacto e teste de invasão concluídos.

Os limites conhecidos da proteção estão em [docs/rastreabilidade.md](docs/rastreabilidade.md).

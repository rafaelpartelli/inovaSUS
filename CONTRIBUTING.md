# Como contribuir

Contribuições de profissionais de saúde, gestores e desenvolvedores são bem-vindas. Siga o
[código de conduta](CODE_OF_CONDUCT.md).

## Antes de começar

Abra uma issue dizendo o problema no serviço, a norma ou política que justifica a mudança e o
profissional de saúde que vai validar. Falha de segurança não vai em issue: veja [SECURITY.md](SECURITY.md).

## Enviar a mudança

1. Crie um ramo e prepare o ambiente conforme [docs/desenvolvimento.md](docs/desenvolvimento.md).
2. Escreva o teste junto com o código.
3. Rode `ruff check .` e `python manage.py test --noinput` sem erro.
4. Atualize o manual e o [CHANGELOG](CHANGELOG.md).
5. Abra o pull request. Quem desenvolveu não aprova sozinho.

## Regras

- Prezar pela simplicidade, pela qualidade da informação e pela agilidade do atendimento.
- Somente dados fictícios em código, teste, issue e captura de tela.
- Nenhuma senha, chave, certificado ou arquivo do CNES no repositório.
- Texto de tela em português simples.
- Ao contribuir, você concorda em licenciar a sua parte pela [AGPL-3.0 ou posterior](LICENSE).

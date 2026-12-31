"""Isolamento por município, chaves compostas, sem apagar e registros encerrados imutáveis."""

from django.conf import settings
from django.db import migrations

MUNICIPIO_ATUAL = "NULLIF(current_setting('app.municipio_id', true), '')::bigint"

# tabela: (chaves que precisam ser do mesmo município, pode alterar)
TABELAS = {
    "urgencia_passagem": (
        [
            ("estabelecimento_id", "nucleo_estabelecimento"),
            ("pessoa_id", "nucleo_pessoa"),
            ("enfermeiro_id", "nucleo_profissional"),
            ("medico_id", "nucleo_profissional"),
        ],
        True,
    ),
    "urgencia_leito": ([("estabelecimento_id", "nucleo_estabelecimento")], True),
    "urgencia_internacao": (
        [
            ("estabelecimento_id", "nucleo_estabelecimento"),
            ("pessoa_id", "nucleo_pessoa"),
            ("leito_id", "urgencia_leito"),
            ("passagem_id", "urgencia_passagem"),
            ("medico_id", "nucleo_profissional"),
        ],
        True,
    ),
    "urgencia_evolucao": (
        [("internacao_id", "urgencia_internacao"), ("profissional_id", "nucleo_profissional")],
        False,
    ),
    "urgencia_contato": (
        [
            ("passagem_id", "urgencia_passagem"),
            ("internacao_id", "urgencia_internacao"),
            ("estabelecimento_id", "nucleo_estabelecimento"),
            ("profissional_id", "nucleo_profissional"),
        ],
        False,
    ),
}

REGRAS = []
for tabela in TABELAS:
    REGRAS += [
        f"ALTER TABLE {tabela} ENABLE ROW LEVEL SECURITY;",
        f"CREATE POLICY por_municipio ON {tabela} "
        f"USING (municipio_id = {MUNICIPIO_ATUAL}) WITH CHECK (municipio_id = {MUNICIPIO_ATUAL});",
    ]
# Destinos das chaves compostas que ainda não têm a restrição única.
REGRAS += [
    f"ALTER TABLE {t} ADD CONSTRAINT {t}_municipio_id_unico UNIQUE (municipio_id, id);"
    for t in ("urgencia_leito", "urgencia_passagem", "urgencia_internacao")
]
for tabela, (chaves, _) in TABELAS.items():
    REGRAS += [
        f"ALTER TABLE {tabela} ADD CONSTRAINT {tabela}_{coluna}_municipio "
        f"FOREIGN KEY (municipio_id, {coluna}) REFERENCES {destino} (municipio_id, id) DEFERRABLE INITIALLY DEFERRED;"
        for coluna, destino in chaves
    ]
REGRAS += [
    """
    CREATE FUNCTION urgencia_encerrado() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        RAISE EXCEPTION 'registro encerrado não pode ser alterado';
    END $$;
    """,
    "CREATE TRIGGER passagem_encerrada BEFORE UPDATE ON urgencia_passagem "
    "FOR EACH ROW WHEN (OLD.situacao = 'encerrado') EXECUTE FUNCTION urgencia_encerrado();",
    "CREATE TRIGGER internacao_encerrada BEFORE UPDATE ON urgencia_internacao "
    "FOR EACH ROW WHEN (OLD.alta_em IS NOT NULL) EXECUTE FUNCTION urgencia_encerrado();",
]


def permissoes(apps, schema_editor):
    nome = schema_editor.quote_name(settings.PAPEL_APLICACAO)
    for tabela, (_, altera) in TABELAS.items():
        atos = "SELECT, INSERT, UPDATE" if altera else "SELECT, INSERT"
        schema_editor.execute(f"GRANT {atos} ON {tabela} TO {nome}")
        schema_editor.execute(f"GRANT USAGE, SELECT ON SEQUENCE {tabela}_id_seq TO {nome}")


class Migration(migrations.Migration):
    dependencies = [
        ("urgencia", "0001_initial"),
        ("nucleo", "0003_carga_horaria_opcional"),
    ]
    operations = [migrations.RunSQL(REGRAS), migrations.RunPython(permissoes)]

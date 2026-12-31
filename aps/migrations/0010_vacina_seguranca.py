"""Isolamento por município, chaves compostas, sem apagar."""

from django.conf import settings
from django.db import migrations

MUNICIPIO_ATUAL = "NULLIF(current_setting('app.municipio_id', true), '')::bigint"

# tabela: (chaves que precisam ser do mesmo município, pode alterar)
TABELAS = {
    "aps_vacinacao": (
        [
            ("pessoa_id", "nucleo_pessoa"),
            ("estabelecimento_id", "nucleo_estabelecimento"),
            ("profissional_id", "nucleo_profissional"),
        ],
        True,
    )
}

REGRAS = []
for tabela in TABELAS:
    REGRAS += [
        f"ALTER TABLE {tabela} ENABLE ROW LEVEL SECURITY;",
        f"CREATE POLICY por_municipio ON {tabela} "
        f"USING (municipio_id = {MUNICIPIO_ATUAL}) WITH CHECK (municipio_id = {MUNICIPIO_ATUAL});",
    ]
REGRAS += [f"ALTER TABLE {t} ADD CONSTRAINT {t}_municipio_id_unico UNIQUE (municipio_id, id);" for t in []]
for tabela, (chaves, _) in TABELAS.items():
    REGRAS += [
        f"ALTER TABLE {tabela} ADD CONSTRAINT {tabela}_{coluna}_municipio "
        f"FOREIGN KEY (municipio_id, {coluna}) REFERENCES {destino} (municipio_id, id) DEFERRABLE INITIALLY DEFERRED;"
        for coluna, destino in chaves
    ]
REGRAS += [
    """
    CREATE FUNCTION aps_vacina_so_anula() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        IF OLD.anulada OR NOT NEW.anulada
           OR (to_jsonb(NEW) - 'anulada' - 'motivo_anulacao' - 'atualizado_em')
              IS DISTINCT FROM (to_jsonb(OLD) - 'anulada' - 'motivo_anulacao' - 'atualizado_em') THEN
            RAISE EXCEPTION 'dose registrada não muda, só pode ser anulada';
        END IF;
        RETURN NEW;
    END $$;
    """,
    "CREATE TRIGGER vacina_so_anula BEFORE UPDATE ON aps_vacinacao "
    "FOR EACH ROW EXECUTE FUNCTION aps_vacina_so_anula();",
]


def permissoes(apps, schema_editor):
    nome = schema_editor.quote_name(settings.PAPEL_APLICACAO)
    for tabela, (_, altera) in TABELAS.items():
        atos = "SELECT, INSERT, UPDATE" if altera else "SELECT, INSERT"
        schema_editor.execute(f"GRANT {atos} ON {tabela} TO {nome}")
        schema_editor.execute(f"GRANT USAGE, SELECT ON SEQUENCE {tabela}_id_seq TO {nome}")


class Migration(migrations.Migration):
    dependencies = [("aps", "0009_vacinacao"), ("nucleo", "0004_local_de_trabalho")]
    operations = [migrations.RunSQL(REGRAS), migrations.RunPython(permissoes)]

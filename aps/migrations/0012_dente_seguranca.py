"""Isolamento por município, chaves compostas; o registro do dente não muda."""

from django.conf import settings
from django.db import migrations

MUNICIPIO_ATUAL = "NULLIF(current_setting('app.municipio_id', true), '')::bigint"
TABELA = "aps_registrodental"

REGRAS = [
    f"ALTER TABLE {TABELA} ENABLE ROW LEVEL SECURITY;",
    f"CREATE POLICY por_municipio ON {TABELA} "
    f"USING (municipio_id = {MUNICIPIO_ATUAL}) WITH CHECK (municipio_id = {MUNICIPIO_ATUAL});",
] + [
    f"ALTER TABLE {TABELA} ADD CONSTRAINT {TABELA}_{coluna}_municipio "
    f"FOREIGN KEY (municipio_id, {coluna}) REFERENCES {destino} (municipio_id, id) DEFERRABLE INITIALLY DEFERRED;"
    for coluna, destino in [
        ("pessoa_id", "nucleo_pessoa"),
        ("estabelecimento_id", "nucleo_estabelecimento"),
        ("profissional_id", "nucleo_profissional"),
    ]
]


def permissoes(apps, schema_editor):
    nome = schema_editor.quote_name(settings.PAPEL_APLICACAO)
    schema_editor.execute(f"GRANT SELECT, INSERT ON {TABELA} TO {nome}")
    schema_editor.execute(f"GRANT USAGE, SELECT ON SEQUENCE {TABELA}_id_seq TO {nome}")


class Migration(migrations.Migration):
    dependencies = [("aps", "0011_registrodental"), ("nucleo", "0005_alter_atribuicao_area_alter_estabelecimento_tipo")]
    operations = [migrations.RunSQL(REGRAS), migrations.RunPython(permissoes)]

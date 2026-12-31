"""Isolamento por município, chaves compostas e permissões dos anexos (sem apagar)."""

from django.conf import settings
from django.db import migrations

MUNICIPIO_ATUAL = "NULLIF(current_setting('app.municipio_id', true), '')::bigint"

REGRAS = [
    "ALTER TABLE aps_anexo ENABLE ROW LEVEL SECURITY;",
    "CREATE POLICY por_municipio ON aps_anexo "
    f"USING (municipio_id = {MUNICIPIO_ATUAL}) WITH CHECK (municipio_id = {MUNICIPIO_ATUAL});",
    *[
        f"ALTER TABLE aps_anexo ADD CONSTRAINT anexo_{coluna}_mesmo_municipio "
        f"FOREIGN KEY (municipio_id, {coluna}) REFERENCES {destino} (municipio_id, id) DEFERRABLE INITIALLY DEFERRED;"
        for coluna, destino in [
            ("pessoa_id", "nucleo_pessoa"),
            ("atendimento_id", "aps_atendimento"),
            ("profissional_id", "nucleo_profissional"),
        ]
    ],
]


def permissoes(apps, schema_editor):
    nome = schema_editor.quote_name(settings.PAPEL_APLICACAO)
    schema_editor.execute(f"GRANT SELECT, INSERT ON aps_anexo TO {nome}")
    schema_editor.execute(f"GRANT USAGE, SELECT ON SEQUENCE aps_anexo_id_seq TO {nome}")


class Migration(migrations.Migration):
    dependencies = [("aps", "0007_anexo")]
    operations = [migrations.RunSQL(REGRAS), migrations.RunPython(permissoes)]

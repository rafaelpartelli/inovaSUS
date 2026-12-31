"""Isolamento por município, chaves compostas e permissões dos marcadores de consumo."""

from django.conf import settings
from django.db import migrations

MUNICIPIO_ATUAL = "NULLIF(current_setting('app.municipio_id', true), '')::bigint"

REGRAS = [
    "ALTER TABLE aps_consumoalimentar ENABLE ROW LEVEL SECURITY;",
    "CREATE POLICY por_municipio ON aps_consumoalimentar "
    f"USING (municipio_id = {MUNICIPIO_ATUAL}) WITH CHECK (municipio_id = {MUNICIPIO_ATUAL});",
    *[
        f"ALTER TABLE aps_consumoalimentar ADD CONSTRAINT consumo_{coluna}_mesmo_municipio "
        f"FOREIGN KEY (municipio_id, {coluna}) REFERENCES {destino} (municipio_id, id) DEFERRABLE INITIALLY DEFERRED;"
        for coluna, destino in [("atendimento_id", "aps_atendimento"), ("profissional_id", "nucleo_profissional")]
    ],
]


def permissoes(apps, schema_editor):
    nome = schema_editor.quote_name(settings.PAPEL_APLICACAO)
    schema_editor.execute(f"GRANT SELECT, INSERT, UPDATE ON aps_consumoalimentar TO {nome}")
    schema_editor.execute(f"GRANT USAGE, SELECT ON SEQUENCE aps_consumoalimentar_id_seq TO {nome}")


class Migration(migrations.Migration):
    dependencies = [("aps", "0004_triagem_e_consumo")]
    operations = [migrations.RunSQL(REGRAS), migrations.RunPython(permissoes)]

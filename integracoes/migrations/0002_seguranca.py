"""Isolamento por município e permissões da configuração."""

from django.conf import settings
from django.db import migrations

MUNICIPIO_ATUAL = "NULLIF(current_setting('app.municipio_id', true), '')::bigint"

REGRAS = [
    "ALTER TABLE integracoes_configuracao ENABLE ROW LEVEL SECURITY;",
    "CREATE POLICY por_municipio ON integracoes_configuracao "
    f"USING (municipio_id = {MUNICIPIO_ATUAL}) WITH CHECK (municipio_id = {MUNICIPIO_ATUAL});",
]


def permissoes(apps, schema_editor):
    nome = schema_editor.quote_name(settings.PAPEL_APLICACAO)
    schema_editor.execute(f"GRANT SELECT, INSERT, UPDATE ON integracoes_configuracao TO {nome}")
    schema_editor.execute(f"GRANT USAGE, SELECT ON SEQUENCE integracoes_configuracao_id_seq TO {nome}")


class Migration(migrations.Migration):
    dependencies = [("integracoes", "0001_initial")]
    operations = [migrations.RunSQL(REGRAS), migrations.RunPython(permissoes)]

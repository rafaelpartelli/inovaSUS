"""Isolamento por município, chaves compostas, imutabilidade do registro finalizado e permissões."""

from django.conf import settings
from django.db import migrations

TABELAS = ["agendamento", "atendimento", "escutainicial", "registro", "adendo", "problema", "alergia"]

LIGACOES = [
    ("agendamento", "estabelecimento_id", "nucleo_estabelecimento"),
    ("agendamento", "profissional_id", "nucleo_profissional"),
    ("agendamento", "pessoa_id", "nucleo_pessoa"),
    ("atendimento", "estabelecimento_id", "nucleo_estabelecimento"),
    ("atendimento", "pessoa_id", "nucleo_pessoa"),
    ("atendimento", "profissional_id", "nucleo_profissional"),
    ("atendimento", "agendamento_id", "aps_agendamento"),
    ("escutainicial", "atendimento_id", "aps_atendimento"),
    ("escutainicial", "profissional_id", "nucleo_profissional"),
    ("registro", "atendimento_id", "aps_atendimento"),
    ("registro", "profissional_id", "nucleo_profissional"),
    ("adendo", "registro_id", "aps_registro"),
    ("adendo", "profissional_id", "nucleo_profissional"),
    ("problema", "pessoa_id", "nucleo_pessoa"),
    ("alergia", "pessoa_id", "nucleo_pessoa"),
]

MUNICIPIO_ATUAL = "NULLIF(current_setting('app.municipio_id', true), '')::bigint"

IMUTAVEL = """
CREATE FUNCTION inovasus_registro_finalizado() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_TABLE_NAME = 'aps_adendo' OR OLD.finalizado_em IS NOT NULL THEN
    RAISE EXCEPTION 'Registro clínico finalizado não pode ser alterado. Use adendo.';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER imutavel BEFORE UPDATE OR DELETE ON aps_registro
  FOR EACH ROW EXECUTE FUNCTION inovasus_registro_finalizado();
CREATE TRIGGER imutavel BEFORE UPDATE OR DELETE ON aps_adendo
  FOR EACH ROW EXECUTE FUNCTION inovasus_registro_finalizado();
"""


def regras():
    sql = ["ALTER TABLE nucleo_pessoa ADD CONSTRAINT pessoa_municipio_id_uq UNIQUE (municipio_id, id);"]
    for t in TABELAS:
        sql.append(f"ALTER TABLE aps_{t} ENABLE ROW LEVEL SECURITY;")
        sql.append(
            f"CREATE POLICY por_municipio ON aps_{t} "
            f"USING (municipio_id = {MUNICIPIO_ATUAL}) WITH CHECK (municipio_id = {MUNICIPIO_ATUAL});"
        )
    for destino in ("aps_agendamento", "aps_atendimento", "aps_registro"):
        sql.append(f"ALTER TABLE {destino} ADD CONSTRAINT {destino}_municipio_id_uq UNIQUE (municipio_id, id);")
    for origem, coluna, destino in LIGACOES:
        sql.append(
            f"ALTER TABLE aps_{origem} ADD CONSTRAINT {origem}_{coluna}_mesmo_municipio "
            f"FOREIGN KEY (municipio_id, {coluna}) REFERENCES {destino} (municipio_id, id) "
            "DEFERRABLE INITIALLY DEFERRED;"
        )
    return sql


def permissoes(apps, schema_editor):
    nome = schema_editor.quote_name(settings.PAPEL_APLICACAO)
    tabelas = ", ".join(f"aps_{t}" for t in TABELAS)
    sequencias = ", ".join(f"aps_{t}_id_seq" for t in TABELAS)
    # Nada de DELETE: registro clínico não se apaga.
    schema_editor.execute(f"GRANT SELECT, INSERT, UPDATE ON {tabelas} TO {nome}")
    schema_editor.execute(f"REVOKE UPDATE ON aps_adendo FROM {nome}")
    schema_editor.execute(f"GRANT USAGE, SELECT ON SEQUENCE {sequencias} TO {nome}")


class Migration(migrations.Migration):
    dependencies = [("aps", "0001_initial"), ("nucleo", "0002_seguranca_no_banco")]
    operations = [migrations.RunSQL(regras()), migrations.RunSQL(IMUTAVEL), migrations.RunPython(permissoes)]

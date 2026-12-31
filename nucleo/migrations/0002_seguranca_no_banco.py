"""Regras que valem no próprio PostgreSQL, mesmo se a aplicação tiver um erro.

1. Isolamento entre municípios por segurança em nível de linha (RLS).
2. Chaves estrangeiras compostas: um registro não aponta para outro município.
3. Trilha de auditoria somente de inclusão, com hash encadeado.
4. Permissões mínimas para o papel da aplicação.
"""

from django.conf import settings
from django.db import migrations

TABELAS = [
    "estabelecimento",
    "equipe",
    "profissional",
    "lotacao",
    "microarea",
    "domicilio",
    "pessoa",
    "atribuicao",
    "registroauditoria",
]

LIGACOES = [
    ("equipe", "estabelecimento_id", "estabelecimento"),
    ("lotacao", "profissional_id", "profissional"),
    ("lotacao", "estabelecimento_id", "estabelecimento"),
    ("lotacao", "equipe_id", "equipe"),
    ("microarea", "equipe_id", "equipe"),
    ("microarea", "agente_id", "profissional"),
    ("domicilio", "microarea_id", "microarea"),
    ("pessoa", "domicilio_id", "domicilio"),
    ("atribuicao", "estabelecimento_id", "estabelecimento"),
]

MUNICIPIO_ATUAL = "NULLIF(current_setting('app.municipio_id', true), '')::bigint"


def isolamento():
    sql = []
    for t in TABELAS:
        sql.append(f"ALTER TABLE nucleo_{t} ENABLE ROW LEVEL SECURITY;")
        sql.append(
            f"CREATE POLICY por_municipio ON nucleo_{t} "
            f"USING (municipio_id = {MUNICIPIO_ATUAL}) WITH CHECK (municipio_id = {MUNICIPIO_ATUAL});"
        )
    for t in sorted({destino for _, _, destino in LIGACOES}):
        sql.append(f"ALTER TABLE nucleo_{t} ADD CONSTRAINT {t}_municipio_id_uq UNIQUE (municipio_id, id);")
    for origem, coluna, destino in LIGACOES:
        sql.append(
            f"ALTER TABLE nucleo_{origem} ADD CONSTRAINT {origem}_{destino}_mesmo_municipio "
            f"FOREIGN KEY (municipio_id, {coluna}) REFERENCES nucleo_{destino} (municipio_id, id) "
            "DEFERRABLE INITIALLY DEFERRED;"
        )
    return sql


# O texto que entra no hash é o mesmo na gravação e na conferência.
TRILHA = """
CREATE FUNCTION inovasus_texto_trilha(r nucleo_registroauditoria) RETURNS text
LANGUAGE sql STABLE AS $$
  SELECT jsonb_build_array(
    r.hash_anterior, r.municipio_id, extract(epoch FROM r.quando), r.usuario_id_ref, r.usuario_login,
    r.acao, r.objeto_tipo, r.objeto_id, r.justificativa, host(r.ip), r.detalhe)::text
$$;

CREATE FUNCTION inovasus_encadear_trilha() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  PERFORM pg_advisory_xact_lock(7319, NEW.municipio_id::int);
  -- A ordem é a do id atribuído depois do bloqueio, para gravações simultâneas não bifurcarem.
  NEW.id := nextval(pg_get_serial_sequence('nucleo_registroauditoria', 'id'));
  NEW.hash_anterior := COALESCE((SELECT hash FROM nucleo_registroauditoria
    WHERE municipio_id = NEW.municipio_id ORDER BY id DESC LIMIT 1), '');
  NEW.hash := encode(sha256(convert_to(inovasus_texto_trilha(NEW), 'UTF8')), 'hex');
  RETURN NEW;
END $$;

CREATE TRIGGER encadear BEFORE INSERT ON nucleo_registroauditoria
  FOR EACH ROW EXECUTE FUNCTION inovasus_encadear_trilha();

CREATE FUNCTION inovasus_trilha_imutavel() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'A trilha de auditoria não pode ser alterada nem apagada';
END $$;

CREATE TRIGGER imutavel BEFORE UPDATE OR DELETE OR TRUNCATE ON nucleo_registroauditoria
  FOR EACH STATEMENT EXECUTE FUNCTION inovasus_trilha_imutavel();

CREATE FUNCTION inovasus_verificar_trilha(p_municipio bigint) RETURNS TABLE (id_com_falha bigint)
LANGUAGE sql STABLE AS $$
  SELECT id FROM (
    SELECT r.id,
      r.hash = encode(sha256(convert_to(inovasus_texto_trilha(r), 'UTF8')), 'hex') AS confere,
      r.hash_anterior = COALESCE(lag(r.hash) OVER (ORDER BY r.id), '') AS encadeia
    FROM nucleo_registroauditoria r WHERE r.municipio_id = p_municipio
  ) v WHERE NOT (confere AND encadeia) ORDER BY id
$$;
"""


def permissoes(apps, schema_editor):
    papel = settings.PAPEL_APLICACAO
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [papel])
        if cursor.fetchone() is None:
            raise RuntimeError(f"Crie o papel {papel} antes de migrar. Veja infra/postgres/papeis.sql.")
    nome = schema_editor.quote_name(papel)
    for sql in (
        f"GRANT USAGE ON SCHEMA public TO {nome}",
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {nome}",
        f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {nome}",
        f"REVOKE UPDATE, DELETE ON nucleo_registroauditoria FROM {nome}",
        # Cadastro não é apagado, é encerrado ou inativado.
        "REVOKE DELETE ON " + ", ".join(f"nucleo_{t}" for t in TABELAS[:-1]) + f" FROM {nome}",
        f"REVOKE INSERT, UPDATE, DELETE ON nucleo_municipio, django_migrations FROM {nome}",
    ):
        schema_editor.execute(sql)


class Migration(migrations.Migration):
    # As permissões valem para tabelas já criadas: sessões e autenticação vêm antes.
    dependencies = [
        ("nucleo", "0001_initial"),
        ("sessions", "0001_initial"),
        ("contenttypes", "0002_remove_content_type_name"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]
    operations = [
        migrations.RunSQL(isolamento()),
        migrations.RunSQL(TRILHA),
        migrations.RunPython(permissoes),
    ]

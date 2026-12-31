"""Define para o PostgreSQL qual município a transação atual pode enxergar."""

from contextlib import contextmanager

from django.db import connection, transaction


def definir_municipio(municipio_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT set_config('app.municipio_id', %s, true)", [str(municipio_id or "")])


@contextmanager
def contexto_municipio(municipio_id):
    with transaction.atomic():
        definir_municipio(municipio_id)
        try:
            yield
        finally:
            definir_municipio("")

from django.db import connection


def falhas_na_trilha(municipio_id):
    """Ids de registros que não conferem com o encadeamento de hash."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT * FROM inovasus_verificar_trilha(%s)", [municipio_id])
        return [linha[0] for linha in cursor.fetchall()]

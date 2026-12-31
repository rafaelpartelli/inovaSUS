"""Destinos nacional e estadual preparados. O envio NÃO foi programado, de propósito.

Aqui só se conta o que ficaria pendente e se testa se o endereço responde, sem mandar dado.
"""

import socket
import ssl
from urllib.parse import urlsplit

from django.conf import settings

from aps.models import Registro

ENVIO_LIGADO = False


def destinos(municipio_id):
    pendentes = Registro.objects.filter(municipio_id=municipio_id, finalizado_em__isnull=False).count()
    return [
        {"chave": chave, "nome": nome, "endereco": endereco, "pendentes": pendentes}
        for chave, nome, endereco in [
            ("nacional", "Centralizador nacional", settings.CENTRALIZADOR_NACIONAL),
            ("estadual", "Centralizador estadual", settings.CENTRALIZADOR_ESTADUAL),
        ]
    ]


def testar(endereco):
    """Abre a conexão cifrada e fecha. Nada é transmitido."""
    partes = urlsplit(endereco)
    if partes.scheme != "https" or not partes.hostname:
        return False, "O endereço precisa começar com https://."
    try:
        with socket.create_connection((partes.hostname, partes.port or 443), timeout=8) as conexao:
            with ssl.create_default_context().wrap_socket(conexao, server_hostname=partes.hostname):
                return True, "Endereço respondeu com certificado válido. Nenhum dado foi enviado."
    except (OSError, ValueError):
        return False, "O endereço não respondeu ou o certificado não é válido."

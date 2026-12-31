"""Assistente de texto com modelo que roda no próprio servidor. Nada sai para a internet."""

import ipaddress
import json
import re
import socket
from urllib.parse import urlsplit

from django.conf import settings

from .http import Falha, pedir_json

INSTRUCAO = (
    "Você ajuda equipes e gestores do SUS no uso do sistema, em planejamento e em indicadores. "
    "Responda em português simples e curto. Não faça diagnóstico, não prescreva e não peça dados "
    "de pacientes. Quando não souber, diga que não sabe e indique conferir a norma oficial."
)
# Sequências com tamanho de CPF ou Cartão SUS, com ou sem pontuação.
DOCUMENTO = re.compile(r"(?:\d[\s.\-/]?){11,}")


def endereco_local(url):
    """Só aceita servidor desta máquina ou da rede interna."""
    host = urlsplit(url).hostname
    if not host:
        return False
    try:
        enderecos = {i[4][0] for i in socket.getaddrinfo(host, None)}
    except OSError:
        return False
    return all(ipaddress.ip_address(e.split("%")[0]).is_private for e in enderecos)


def ligado():
    return bool(settings.IA_URL)


def perguntar(pergunta):
    if not endereco_local(settings.IA_URL):
        raise Falha("O assistente só usa modelo instalado neste servidor ou na rede interna.")
    if DOCUMENTO.search(pergunta):
        raise Falha("Retire CPF, Cartão SUS ou outro número de documento da pergunta.")
    resposta = pedir_json(
        f"{settings.IA_URL.rstrip('/')}/api/generate",
        dados=json.dumps(
            {"model": settings.IA_MODELO, "system": INSTRUCAO, "prompt": pergunta, "stream": False}
        ).encode(),
        cabecalhos={"Content-Type": "application/json"},
        prazo=75,
        usar_proxy=False,
    )
    return resposta.get("response", "").strip() or "O modelo não respondeu."

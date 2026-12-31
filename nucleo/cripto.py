"""Cifragem por campo (AES-256-GCM) e índice cego (HMAC-SHA-256).

O valor cifrado muda a cada gravação, então não serve para busca. Para achar um
CPF e impedir duplicidade usamos um índice HMAC com outra chave, que não permite
voltar ao número original sem essa chave.
"""

import base64
import hashlib
import hmac
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models


class FalhaDeDecifragem(Exception):
    pass


def ler_chaves(texto):
    """Lê "2:base64,1:base64". A primeira chave cifra, as demais só decifram."""
    chaves = {}
    for item in filter(None, (texto or "").split(",")):
        versao, _, valor = item.strip().partition(":")
        chave = base64.b64decode(valor)
        if len(chave) != 32 or not versao.isdigit():
            raise ImproperlyConfigured("Cada chave de campo precisa ter versão numérica e 32 bytes.")
        chaves[versao] = chave
    if not chaves:
        raise ImproperlyConfigured("INOVASUS_CHAVES_CAMPO não foi definida.")
    return chaves


def versao_atual():
    return next(iter(settings.CHAVES_CAMPO))


def cifrar(texto, contexto):
    versao = versao_atual()
    nonce = os.urandom(12)
    dado = AESGCM(settings.CHAVES_CAMPO[versao]).encrypt(nonce, texto.encode(), contexto.encode())
    return f"v{versao}:{base64.b64encode(nonce + dado).decode()}"


def decifrar(cifrado, contexto):
    versao, _, corpo = cifrado.partition(":")
    chave = settings.CHAVES_CAMPO.get(versao.removeprefix("v"))
    if chave is None:
        raise FalhaDeDecifragem(f"Chave {versao} ausente do cofre.")
    bruto = base64.b64decode(corpo)
    try:
        return AESGCM(chave).decrypt(bruto[:12], bruto[12:], contexto.encode()).decode()
    except InvalidTag as erro:
        raise FalhaDeDecifragem("Dado cifrado alterado ou chave incorreta.") from erro


def indice(valor, municipio_id, campo):
    """Índice cego. Inclui o município para não permitir cruzar pessoas entre entes."""
    if not valor:
        return None
    mensagem = f"{municipio_id}|{campo}|{valor}".encode()
    return hmac.new(settings.CHAVE_INDICE, mensagem, hashlib.sha256).hexdigest()


class CampoCifrado(models.TextField):
    """Texto cifrado no banco e legível só na aplicação.

    O nome da tabela e do campo entra como contexto autenticado: um valor copiado
    para outra coluna não decifra.
    """

    def _contexto(self):
        return f"{self.model._meta.db_table}.{self.column}"

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        return cifrar(value, self._contexto()) if value else ""

    def from_db_value(self, value, expression, connection):
        return decifrar(value, self._contexto()) if value else ""

    def get_lookup(self, lookup_name):
        if lookup_name in ("isnull",):
            return super().get_lookup(lookup_name)
        raise TypeError("Campo cifrado não aceita busca. Use o índice correspondente.")

"""Login com bloqueio por tentativas e segundo fator (TOTP, RFC 6238)."""

import io
import time
from datetime import timedelta

import pyotp
import segno
from django.conf import settings
from django.utils import timezone


def esta_bloqueado(usuario):
    return bool(usuario.bloqueado_ate and usuario.bloqueado_ate > timezone.now())


def contar_falha(usuario):
    usuario.falhas_de_acesso += 1
    if usuario.falhas_de_acesso >= settings.TENTATIVAS_LOGIN:
        usuario.bloqueado_ate = timezone.now() + timedelta(minutes=settings.BLOQUEIO_MINUTOS)
        usuario.falhas_de_acesso = 0
    usuario.save(update_fields=["falhas_de_acesso", "bloqueado_ate"])


def zerar_falhas(usuario):
    usuario.falhas_de_acesso, usuario.bloqueado_ate = 0, None
    usuario.save(update_fields=["falhas_de_acesso", "bloqueado_ate"])


def novo_segredo():
    return pyotp.random_base32()


def conferir_codigo(usuario, segredo, codigo):
    """Aceita o passo atual e os vizinhos. Cada código vale uma única vez."""
    totp = pyotp.TOTP(segredo)
    agora = int(time.time()) // totp.interval
    for passo in (agora - 1, agora, agora + 1):
        if passo > usuario.totp_ultimo_passo and pyotp.utils.strings_equal(totp.generate_otp(passo), codigo):
            usuario.totp_ultimo_passo = passo
            usuario.save(update_fields=["totp_ultimo_passo"])
            return True
    return False


def qr_code(usuario, segredo):
    uri = pyotp.TOTP(segredo).provisioning_uri(name=usuario.get_username(), issuer_name="inovaSUS")
    saida = io.BytesIO()
    segno.make(uri).save(saida, kind="svg", scale=5, border=2)
    return saida.getvalue()

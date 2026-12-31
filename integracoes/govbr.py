"""Login Único gov.br: OpenID Connect com código de autorização e PKCE.

Roteiro oficial: https://acesso.gov.br/roteiro-tecnico/iniciarintegracao.html
"""

import base64
import hashlib
import json
import secrets
import time
from urllib.parse import urlencode

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from django.conf import settings

from .http import Falha, pedir_json

ESCOPOS = "openid email profile"


def ligado(cfg):
    if not (cfg.GOVBR_CLIENT_ID and cfg.GOVBR_SEGREDO and cfg.GOVBR_RETORNO):
        return False
    # Produção nunca roda em modo sem HTTPS.
    return not (settings.SEM_HTTPS and cfg.GOVBR_AMBIENTE == "producao")


def _b64(dados):
    return base64.urlsafe_b64encode(dados).decode().rstrip("=")


def _de_b64(texto):
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def iniciar(cfg, sessao):
    """Guarda na sessão o que será conferido na volta e devolve o endereço do gov.br."""
    pedido = {
        "state": secrets.token_urlsafe(32),
        "nonce": secrets.token_urlsafe(32),
        "verifier": secrets.token_urlsafe(64),
    }
    sessao["govbr"] = pedido
    return f"{cfg.GOVBR_URL}/authorize?" + urlencode(
        {
            "response_type": "code",
            "client_id": cfg.GOVBR_CLIENT_ID,
            "scope": ESCOPOS,
            "redirect_uri": cfg.GOVBR_RETORNO,
            "state": pedido["state"],
            "nonce": pedido["nonce"],
            "code_challenge": _b64(hashlib.sha256(pedido["verifier"].encode()).digest()),
            "code_challenge_method": "S256",
        }
    )


def endereco_saida(cfg, volta):
    """Encerra também a sessão no gov.br. O endereço de volta precisa estar liberado na credencial."""
    return f"{cfg.GOVBR_URL}/logout?" + urlencode({"post_logout_redirect_uri": volta})


def validar_id_token(cfg, token, chaves, nonce, agora=None):
    """Confere assinatura, emissor, destinatário, validade e nonce. Devolve o CPF."""
    try:
        cabecalho_b64, corpo_b64, assinatura_b64 = token.split(".")
        cabecalho = json.loads(_de_b64(cabecalho_b64))
        corpo = json.loads(_de_b64(corpo_b64))
        if cabecalho["alg"] != "RS256":
            raise ValueError
        jwk = next(k for k in chaves["keys"] if k.get("kid") == cabecalho.get("kid"))
        publica = rsa.RSAPublicNumbers(
            int.from_bytes(_de_b64(jwk["e"]), "big"), int.from_bytes(_de_b64(jwk["n"]), "big")
        ).public_key()
        publica.verify(
            _de_b64(assinatura_b64), f"{cabecalho_b64}.{corpo_b64}".encode(), padding.PKCS1v15(), hashes.SHA256()
        )
        destinatarios = corpo["aud"] if isinstance(corpo["aud"], list) else [corpo["aud"]]
        if (
            corpo["iss"].rstrip("/") != cfg.GOVBR_URL.rstrip("/")
            or cfg.GOVBR_CLIENT_ID not in destinatarios
            or corpo["exp"] < (agora or time.time()) - 30
            or not secrets.compare_digest(str(corpo["nonce"]), nonce)
        ):
            raise ValueError
        return str(corpo["sub"])
    except (ValueError, KeyError, TypeError, StopIteration, InvalidSignature):
        raise Falha("A resposta do gov.br não pôde ser confirmada. Tente de novo.") from None


def concluir(cfg, pedido, codigo):
    basico = base64.b64encode(f"{cfg.GOVBR_CLIENT_ID}:{cfg.GOVBR_SEGREDO}".encode()).decode()
    resposta = pedir_json(
        f"{cfg.GOVBR_URL}/token",
        dados=urlencode(
            {
                "grant_type": "authorization_code",
                "code": codigo,
                "redirect_uri": cfg.GOVBR_RETORNO,
                "code_verifier": pedido["verifier"],
            }
        ).encode(),
        cabecalhos={"Authorization": f"Basic {basico}", "Content-Type": "application/x-www-form-urlencoded"},
    )
    chaves = pedir_json(f"{cfg.GOVBR_URL}/jwk")
    return validar_id_token(cfg, resposta.get("id_token", ""), chaves, pedido["nonce"])

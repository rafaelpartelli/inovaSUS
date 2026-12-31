"""Chave PGP do pedido de credencial do gov.br, sem programa extra no computador do TI.

O formulário pede a chave pública (.asc). O gov.br devolve um anexo .gpg cifrado com ela, com o
Client ID e o segredo. Usa o programa gpg do servidor, sempre em pasta temporária apagada no fim.
"""

import os
import re
import shutil
import subprocess
import tempfile
from contextlib import contextmanager

from .http import Falha

CAMPOS_DO_ANEXO = {
    "GOVBR_CLIENT_ID": re.compile(r"client[ _\-]*id\b[\"' ]*[:=]?\s*[\"']?([\w.\-:/]{4,})", re.I),
    "GOVBR_SEGREDO": re.compile(r"secret\b[\"' ]*[:=]?\s*[\"']?([^\s\"',;]{6,})", re.I),
}


@contextmanager
def _chaveiro():
    base = "/dev/shm" if os.path.isdir("/dev/shm") else None
    pasta = tempfile.mkdtemp(prefix="pgp-", dir=base)
    ambiente = {**os.environ, "GNUPGHOME": pasta}

    def gpg(*argumentos, entrada=b""):
        try:
            r = subprocess.run(
                ["gpg", "--batch", "--quiet", "--pinentry-mode", "loopback", "--passphrase", "", *argumentos],
                input=entrada,
                capture_output=True,
                env=ambiente,
                timeout=60,
            )
        except (OSError, subprocess.TimeoutExpired):
            raise Falha("O programa de cifragem (gpg) não respondeu no servidor.") from None
        if r.returncode:
            raise Falha("Não foi possível abrir o arquivo. Ele precisa ter sido cifrado para a chave gerada aqui.")
        return r.stdout

    try:
        yield gpg
    finally:
        subprocess.run(["gpgconf", "--kill", "all"], env=ambiente, capture_output=True, check=False)
        shutil.rmtree(pasta, ignore_errors=True)


def gerar(nome, email):
    """Devolve (chave pública, chave privada) em texto. A privada só é guardada cifrada no banco."""
    pedido = (
        "%no-protection\nKey-Type: RSA\nKey-Length: 3072\nSubkey-Type: RSA\nSubkey-Length: 3072\n"
        f"Name-Real: {nome}\nName-Email: {email}\nExpire-Date: 2y\n%commit\n"
    )
    with _chaveiro() as gpg:
        gpg("--gen-key", entrada=pedido.encode())
        publica = gpg("--armor", "--export").decode()
        privada = gpg("--armor", "--export-secret-keys").decode()
    return publica, privada


def abrir(privada, cifrado):
    with _chaveiro() as gpg:
        gpg("--import", entrada=privada.encode())
        return gpg("--decrypt", entrada=cifrado).decode("utf-8", "replace")


def credencial(texto):
    """Acha Client ID e segredo no texto do anexo. Só devolve o que encontrou."""
    achados = {campo: padrao.search(texto) for campo, padrao in CAMPOS_DO_ANEXO.items()}
    return {campo: m.group(1) for campo, m in achados.items() if m}

"""Certificado ICP-Brasil A1: o TI envia o arquivo .pfx e a senha; o sistema faz a conversão."""

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.serialization import pkcs12
from django.utils import timezone


def converter(conteudo, senha):
    """(certificado em PEM, chave em PEM). Levanta ValueError com mensagem para a tela."""
    try:
        chave, certificado, cadeia = pkcs12.load_key_and_certificates(conteudo, senha.encode() or None)
    except ValueError:
        raise ValueError(
            "Não foi possível abrir o arquivo. Confira se é .pfx ou .p12 e se a senha está certa."
        ) from None
    if not (chave and certificado):
        raise ValueError("O arquivo não traz o certificado e a chave privada.")
    if certificado.not_valid_after_utc < timezone.now():
        raise ValueError(f"Certificado vencido em {certificado.not_valid_after_utc:%d/%m/%Y}.")
    publicos = [certificado, *(cadeia or [])]
    pem = b"".join(c.public_bytes(serialization.Encoding.PEM) for c in publicos).decode()
    privada = chave.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode()
    return pem, privada


def resumo(pem):
    """Titular e validade, para a tela. None sem certificado."""
    if not pem:
        return None
    certificado = x509.load_pem_x509_certificate(pem.encode())
    nomes = certificado.subject.get_attributes_for_oid(x509.NameOID.COMMON_NAME)
    validade = certificado.not_valid_after_utc
    return {
        "titular": nomes[0].value if nomes else certificado.subject.rfc4514_string(),
        "validade": validade,
        "dias": (validade - timezone.now()).days,
    }

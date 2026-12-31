"""RNDS: autenticação com certificado ICP-Brasil e consulta de cidadão (base do CadSUS).

Guia: https://rnds-guia.saude.gov.br . Somente consulta. Nenhum dado clínico é enviado.
"""

import os
import secrets
import ssl
import tempfile
import time
from urllib.parse import urlencode

from cryptography.hazmat.primitives import serialization
from django.conf import settings

from nucleo.validadores import so_digitos

from .http import Falha, pedir_json

SISTEMA = "http://rnds.saude.gov.br/fhir/r4/NamingSystem/"
_tokens = {}


def pendencias(cfg):
    faltam = []
    da_tela = cfg.RNDS_CERT_PEM and cfg.RNDS_CHAVE_PEM
    if not (da_tela or all(a and os.path.exists(a) for a in (cfg.RNDS_CERTIFICADO, cfg.RNDS_CHAVE))):
        faltam.append("certificado ICP-Brasil A1 da secretaria (arquivo .pfx e senha)")
    if cfg.RNDS_AMBIENTE == "producao":
        if len(cfg.RNDS_UF) != 2 or not cfg.RNDS_UF.isalpha():
            faltam.append("sigla do estado")
        if settings.SEM_HTTPS:
            faltam.append("HTTPS ligado")
    return faltam


def ligado(cfg):
    return not pendencias(cfg)


def enderecos(cfg):
    if cfg.RNDS_AMBIENTE == "producao":
        return "https://ehr-auth.saude.gov.br", f"https://{cfg.RNDS_UF.lower()}-ehr-services.saude.gov.br"
    return "https://ehr-auth-hmg.saude.gov.br", "https://ehr-services.hmg.saude.gov.br"


def _contexto(cfg):
    contexto = ssl.create_default_context()
    try:
        if cfg.RNDS_CERT_PEM and cfg.RNDS_CHAVE_PEM:
            _carregar_da_tela(contexto, cfg)
        else:
            contexto.load_cert_chain(
                cfg.RNDS_CERTIFICADO, cfg.RNDS_CHAVE, password=cfg.RNDS_CHAVE_SENHA or (lambda: "")
            )
    except (OSError, ValueError, ssl.SSLError):
        raise Falha("Não foi possível abrir o certificado. Envie o arquivo de novo.") from None
    return contexto


def _carregar_da_tela(contexto, cfg):
    """O Python só lê certificado de arquivo. A chave vai cifrada com senha de uso único e é apagada em seguida."""
    senha = secrets.token_urlsafe(32)
    chave = serialization.load_pem_private_key(cfg.RNDS_CHAVE_PEM.encode(), None).private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(senha.encode()),
    )
    memoria = "/dev/shm" if os.path.isdir("/dev/shm") else None
    with tempfile.NamedTemporaryFile(dir=memoria) as arquivo:
        arquivo.write(cfg.RNDS_CERT_PEM.encode() + b"\n" + chave)
        arquivo.flush()
        contexto.load_cert_chain(arquivo.name, password=senha)


def token(cfg):
    """O token vale 30 minutos e deve ser reaproveitado. Um por município e certificado."""
    marca = (cfg.municipio_id, cfg.RNDS_AMBIENTE, hash(cfg.RNDS_CERT_PEM or cfg.RNDS_CERTIFICADO))
    guardado = _tokens.get(marca)
    if guardado and time.time() < guardado[1]:
        return guardado[0]
    resposta = pedir_json(f"{enderecos(cfg)[0]}/api/token", contexto=_contexto(cfg))
    if not resposta.get("access_token"):
        raise Falha("A RNDS não devolveu o token.")
    _tokens[marca] = (resposta["access_token"], time.time() + 25 * 60)
    return resposta["access_token"]


def ler_paciente(recurso):
    """Traz para os campos do cadastro só o necessário."""
    nomes = recurso.get("name") or [{}]
    documentos = {
        i.get("system", "").rsplit("/", 1)[-1].lower(): so_digitos(i.get("value", ""))
        for i in recurso.get("identifier", [])
    }
    telefone = next((t.get("value", "") for t in recurso.get("telecom", []) if t.get("system") == "phone"), "")
    return {
        "nome": nomes[0].get("text") or " ".join([*nomes[0].get("given", []), nomes[0].get("family", "")]).strip(),
        "cpf": documentos.get("cpf", ""),
        "cns": documentos.get("cns", ""),
        "nascimento": recurso.get("birthDate", ""),
        "sexo": {"female": "F", "male": "M"}.get(recurso.get("gender"), ""),
        "telefone": telefone[:20],
    }


def consultar_cidadao(cfg, documento, cns_profissional):
    if not ligado(cfg):
        raise Falha("A integração com a RNDS ainda não foi configurada.")
    cns = so_digitos(cns_profissional or cfg.RNDS_CNS)
    if not cns:
        raise Falha("Informe o CNS no cadastro do profissional. A RNDS exige saber quem consultou.")
    tipo = "cpf" if len(documento) == 11 else "cns"
    consulta = urlencode({"identifier": f"{SISTEMA}{tipo}|{documento}"})
    resposta = pedir_json(
        f"{enderecos(cfg)[1]}/api/fhir/r4/Patient?{consulta}",
        cabecalhos={"X-Authorization-Server": f"Bearer {token(cfg)}", "Authorization": cns},
        contexto=_contexto(cfg),
    )
    entradas = resposta.get("entry") or []
    return ler_paciente(entradas[0]["resource"]) if entradas else None

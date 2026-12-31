"""RNDS: autenticação com certificado ICP-Brasil e consulta de cidadão (base do CadSUS).

Guia: https://rnds-guia.saude.gov.br . Somente consulta. Nenhum dado clínico é enviado.
"""

import os
import ssl
import time
from urllib.parse import urlencode

from django.conf import settings

from nucleo.validadores import so_digitos

from .http import Falha, pedir_json

SISTEMA = "http://rnds.saude.gov.br/fhir/r4/NamingSystem/"
_token = {"valor": "", "ate": 0}


def pendencias():
    faltam = []
    if not (settings.RNDS_CERTIFICADO and os.path.exists(settings.RNDS_CERTIFICADO)):
        faltam.append("certificado ICP-Brasil A1 da secretaria (arquivo PEM)")
    if not (settings.RNDS_CHAVE and os.path.exists(settings.RNDS_CHAVE)):
        faltam.append("chave privada do certificado (arquivo PEM)")
    if settings.RNDS_AMBIENTE == "producao":
        if len(settings.RNDS_UF) != 2 or not settings.RNDS_UF.isalpha():
            faltam.append("sigla do estado (INOVASUS_RNDS_UF)")
        if settings.SEM_HTTPS:
            faltam.append("HTTPS ligado")
    return faltam


def ligado():
    return not pendencias()


def enderecos():
    if settings.RNDS_AMBIENTE == "producao":
        return "https://ehr-auth.saude.gov.br", f"https://{settings.RNDS_UF}-ehr-services.saude.gov.br"
    return "https://ehr-auth-hmg.saude.gov.br", "https://ehr-services.hmg.saude.gov.br"


def _contexto():
    contexto = ssl.create_default_context()
    try:
        contexto.load_cert_chain(
            settings.RNDS_CERTIFICADO, settings.RNDS_CHAVE, password=settings.RNDS_CHAVE_SENHA or (lambda: "")
        )
    except (OSError, ssl.SSLError):
        raise Falha("Não foi possível abrir o certificado. Confira os arquivos e a senha.") from None
    return contexto


def token():
    """O token vale 30 minutos e deve ser reaproveitado."""
    if _token["valor"] and time.time() < _token["ate"]:
        return _token["valor"]
    resposta = pedir_json(f"{enderecos()[0]}/api/token", contexto=_contexto())
    if not resposta.get("access_token"):
        raise Falha("A RNDS não devolveu o token.")
    _token.update(valor=resposta["access_token"], ate=time.time() + 25 * 60)
    return _token["valor"]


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


def consultar_cidadao(documento, cns_profissional):
    if not ligado():
        raise Falha("A integração com a RNDS ainda não foi configurada.")
    cns = so_digitos(cns_profissional or settings.RNDS_CNS)
    if not cns:
        raise Falha("Informe o CNS no cadastro do profissional. A RNDS exige saber quem consultou.")
    tipo = "cpf" if len(documento) == 11 else "cns"
    consulta = urlencode({"identifier": f"{SISTEMA}{tipo}|{documento}"})
    resposta = pedir_json(
        f"{enderecos()[1]}/api/fhir/r4/Patient?{consulta}",
        cabecalhos={"X-Authorization-Server": f"Bearer {token()}", "Authorization": cns},
        contexto=_contexto(),
    )
    entradas = resposta.get("entry") or []
    return ler_paciente(entradas[0]["resource"]) if entradas else None

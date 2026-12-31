"""Configuração em vigor: o que o TI salvou na tela vale sobre o arquivo .env."""

import json
from types import SimpleNamespace

from django.conf import settings

from nucleo.models import Municipio
from nucleo.tenant import definir_municipio

from .models import Configuracao

CAMPOS = [
    "GOVBR_AMBIENTE",
    "GOVBR_CLIENT_ID",
    "GOVBR_SEGREDO",
    "GOVBR_RETORNO",
    "GOVBR_URL",
    "GOVBR_PGP_PUBLICA",
    "GOVBR_PGP_PRIVADA",
    "RNDS_AMBIENTE",
    "RNDS_UF",
    "RNDS_CNS",
    "RNDS_SOLICITANTE",
    "RNDS_CERTIFICADO",
    "RNDS_CHAVE",
    "RNDS_CHAVE_SENHA",
    "RNDS_CERT_PEM",
    "RNDS_CHAVE_PEM",
    "CENTRALIZADOR_NACIONAL",
    "CENTRALIZADOR_ESTADUAL",
    "IA_SERVICO",
    "IA_CHAVE",
    "IA_URL",
    "IA_MODELO",
]


def salvos(municipio_id):
    item = Configuracao.objects.filter(municipio_id=municipio_id).first()
    return item.valores if item else {}


def carregar(municipio_id):
    guardados = salvos(municipio_id) if municipio_id else {}
    cfg = SimpleNamespace(**{c: guardados.get(c) or getattr(settings, c, "") for c in CAMPOS})
    cfg.municipio_id = municipio_id
    if not cfg.GOVBR_URL:
        producao = cfg.GOVBR_AMBIENTE == "producao"
        cfg.GOVBR_URL = "https://sso.acesso.gov.br" if producao else "https://sso.staging.acesso.gov.br"
    return cfg


def da_entrada():
    """Antes do login não há município: usa o primeiro com gov.br preenchido. Chamar só sem usuário."""
    for municipio in Municipio.objects.order_by("pk"):
        definir_municipio(municipio.pk)
        cfg = carregar(municipio.pk)
        definir_municipio(None)
        if cfg.GOVBR_CLIENT_ID:
            return cfg
    return carregar(None)


def salvar(municipio_id, novos):
    """Junta ao que já existe. Valor None apaga a chave; texto vazio mantém o anterior."""
    item = Configuracao.objects.filter(municipio_id=municipio_id).first() or Configuracao(municipio_id=municipio_id)
    valores = item.valores
    mudou = []
    for chave, valor in novos.items():
        if valor is None:
            if valores.pop(chave, None) is not None:
                mudou.append(chave)
        elif valor != "" and valores.get(chave) != valor:
            valores[chave] = valor
            mudou.append(chave)
    if mudou:
        item.dados = json.dumps(valores)
        item.save()
    return mudou

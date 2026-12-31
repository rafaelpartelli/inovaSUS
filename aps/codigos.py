"""Busca e conferência de CID-10 e CIAP-2 nas tabelas de aps/dados."""

import unicodedata
from functools import lru_cache
from pathlib import Path

PASTA = Path(__file__).parent / "dados"
ARQUIVOS = {"cid": "cid10.tsv", "ciap": "ciap2.tsv", "sigtap": "sigtap.tsv"}

# Atalhos da caixa de seleção: o que mais se usa na Atenção Primária. Os demais saem pela busca.
COMUNS = {
    "ciap": (
        "K86 K87 T90 T89 R74 R05 R80 A03 D73 D11 D01 L03 L86 N01 N17 P01 P74 P76 P17 T82 T83 T93 W78 U71 A98"
    ).split(),
    "cid": (
        "I10 I11 E11 E119 E10 E66 E78 J00 J06 J069 J11 J45 A09 K30 K21 M545 M54 N390 R51 R05 F41 F32 F17 Z00 Z34"
    ).split(),
    "exame": (
        "0202010503 0202010473 0202010317 0202010600 0202010635 0202010120 0202010295 0202010279 0202010678 "
        "0202020380 0202050017 0202050092 0211020036 0203010086 0204030188 0214010252 0214010279 0202030105"
    ).split(),
    "procedimento": (
        "0301100039 0101040024 0101040083 0101040075 0301040095 0201020033 0301010269 0301010277 0214010015"
    ).split(),
}


def _simples(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")


@lru_cache
def tabela(tipo):
    """{código: descrição}. Vazia quando o arquivo ainda não foi incluído."""
    arquivo = PASTA / ARQUIVOS[tipo]
    if not arquivo.exists():
        return {}
    return dict(linha.split("\t", 1) for linha in arquivo.read_text(encoding="utf-8").splitlines() if linha)


@lru_cache
def _indice(tipo):
    return [(codigo, nome, _simples(nome)) for codigo, nome in tabela(tipo).items()]


def buscar(tipo, texto="", capitulo="", limite=20):
    """Por código (começo) ou por todas as palavras do nome, sem acento.

    "exame" e "procedimento" usam a tabela SIGTAP, com atalhos diferentes.
    """
    atalhos = COMUNS.get(tipo, [])
    if tipo in ("exame", "procedimento", "oci"):
        if tipo == "oci" and not capitulo.startswith("09"):
            capitulo = "09"
        tipo = "sigtap"
    texto = texto.strip()
    if not texto and not capitulo:
        conhecidos = tabela(tipo)
        return [(c, conhecidos[c]) for c in atalhos if c in conhecidos]
    base = [linha for linha in _indice(tipo) if linha[0].startswith(capitulo)]
    if capitulo:
        limite = 300
    elif len(texto) < 2:
        return []
    codigo = texto.upper().replace(".", "")
    palavras = _simples(texto).split()
    por_codigo = [(c, n) for c, n, _ in base if texto and c.startswith(codigo)]
    por_nome = [(c, n) for c, n, s in base if all(p in s for p in palavras) and not (texto and c.startswith(codigo))]
    return (por_codigo + por_nome)[:limite]

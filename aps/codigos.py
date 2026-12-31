"""Busca e conferência de CID-10 e CIAP-2 nas tabelas de aps/dados."""

import unicodedata
from functools import lru_cache
from pathlib import Path

PASTA = Path(__file__).parent / "dados"
ARQUIVOS = {"cid": "cid10.tsv", "ciap": "ciap2.tsv"}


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


def buscar(tipo, texto, limite=20):
    """Por código (começo) ou por todas as palavras do nome, sem acento."""
    texto = texto.strip()
    codigo = texto.upper().replace(".", "")
    palavras = _simples(texto).split()
    if len(texto) < 2:
        return []
    por_codigo = [(c, n) for c, n, _ in _indice(tipo) if c.startswith(codigo)]
    por_nome = [(c, n) for c, n, s in _indice(tipo) if all(p in s for p in palavras) and not c.startswith(codigo)]
    return (por_codigo + por_nome)[:limite]

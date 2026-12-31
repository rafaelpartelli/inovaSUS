"""Cada documento: quem assina, quantas vias e a base consultada em 31/12/2026."""

from dataclasses import dataclass

from . import regras


@dataclass(frozen=True)
class Tipo:
    nome: str
    icone: str
    cbos: tuple
    base: str
    administrativo: bool = False


TIPOS = {
    "atestado": Tipo(
        "Atestado",
        "feito",
        regras.MEDICO + regras.DENTISTA + regras.PSICOLOGO + regras.FISIOTERAPEUTA + regras.TERAPEUTA_OCUPACIONAL,
        "Resolução CFM 2.381/2024; Lei 5.081/1966 (dentista); Resolução CFP 06/2019 (psicólogo); "
        "COFFITO (fisioterapeuta e terapeuta ocupacional)",
    ),
    "comparecimento": Tipo(
        "Declaração de comparecimento",
        "relogio",
        regras.NIVEL_SUPERIOR,
        "Resolução CFM 2.381/2024: não recomenda afastamento",
        administrativo=True,
    ),
    "receita": Tipo(
        "Receita",
        "remedio",
        regras.PRESCRITORES,
        "Lei 5.991/1973; RDC Anvisa 471/2021 (antimicrobiano); Resolução Cofen 801/2026 (enfermeiro, por protocolo)",
    ),
    "controle_especial": Tipo(
        "Receita de controle especial",
        "alerta",
        regras.MEDICO + regras.DENTISTA,
        "Portaria SVS/MS 344/1998, alterada pela RDC Anvisa 1.000/2025",
    ),
    "encaminhamento": Tipo("Encaminhamento", "saiu", regras.NIVEL_SUPERIOR, "Referência e contrarreferência no SUS"),
    "laudo": Tipo(
        "Laudo ou relatório",
        "problema",
        regras.MEDICO
        + regras.DENTISTA
        + regras.ENFERMEIRO
        + regras.PSICOLOGO
        + regras.ASSISTENTE_SOCIAL
        + regras.FISIOTERAPEUTA
        + regras.NUTRICIONISTA
        + regras.FONOAUDIOLOGO
        + regras.TERAPEUTA_OCUPACIONAL,
        "Resolução CFM 2.381/2024; Resolução CFP 06/2019; normas de cada conselho",
    ),
    "orientacoes": Tipo("Orientações", "fala", regras.NIVEL_SUPERIOR, "Cuidado centrado na pessoa"),
}

# Nome que sai no papel quando muda conforme a profissão.
TITULOS = {
    ("atestado", "2515"): "Atestado psicológico",
    ("laudo", "2515"): "Relatório ou laudo psicológico",
    ("laudo", "2516"): "Relatório social",
}


def titulo(tipo, cbo):
    return TITULOS.get((tipo, (cbo or "")[:4]), TIPOS[tipo].nome)

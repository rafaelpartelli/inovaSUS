"""Qual desenho acompanha cada campo, serviço, situação e pergunta."""

from django import template

register = template.Library()

CAMPOS = {
    "queixa": "fala",
    "subjetivo": "fala",
    "motivo_ciap": "fala",
    "ciap": "codigo",
    "cid": "codigo",
    "objetivo": "olho",
    "avaliacao": "problema",
    "plano": "plano",
    "orientacoes": "fala",
    "pa_sistolica": "coracao",
    "pa_diastolica": "coracao",
    "frequencia_cardiaca": "pulso",
    "frequencia_respiratoria": "pulmao",
    "temperatura": "termometro",
    "saturacao": "pulmao",
    "glicemia": "gota",
    "glicemia_momento": "relogio",
    "peso": "balanca",
    "altura": "regua",
    "circunferencia_abdominal": "regua",
    "perimetro_panturrilha": "regua",
    "perimetro_cefalico": "regua",
    "local": "estabelecimento",
    "tipo_atendimento": "atender",
    "participacao": "pessoas",
    "condutas": "bandeira",
    "codigo": "codigo",
    "especialidade": "atender",
    "nome": "remedio",
}
SERVICOS = {
    "consulta": ("atender", "Consulta"),
    "demanda": ("pessoas", "Demanda"),
    "procedimento": ("plano", "Proced."),
    "vacina": ("seringa", "Vacina"),
    "odonto": ("dente", "Odonto"),
}
SITUACOES = {
    "aguardando": ("relogio", "Aguarda"),
    "escutado": ("pulso", "Triado"),
    "em_atendimento": ("atender", "Atendendo"),
    "finalizado": ("feito", "Finalizado"),
    "nao_aguardou": ("saiu", "Saiu"),
    "cancelado": ("cancelar", "Cancelado"),
}
# Perguntas do consumo alimentar, pelo código do LEDI.
ALIMENTOS = {
    "1": "🤱", "3": "🥣", "4": "💧", "5": "🥛", "6": "🍼", "7": "🧃", "8": "🍎", "9": "🍲", "10": "🍽️",
    "11": "📺", "12": "🍽️", "14": "🫘", "15": "🍎", "16": "🥗", "17": "🍔", "18": "🥤", "19": "🍜", "20": "🍪",
    "21": "🤱", "22": "🍌", "23": "🔁", "24": "🍲", "25": "🔁", "26": "🥄", "28": "🥛", "29": "🥣", "30": "🍶",
    "31": "🥕", "32": "🥬", "33": "🥗", "34": "🥩", "35": "🍖", "36": "🫘", "37": "🍚", "38": "🌭", "39": "🥤",
    "40": "🍜", "41": "🍬",
}  # fmt: skip
RISCOS = {"1": "Vermelho", "2": "Amarelo", "3": "Verde", "4": "Azul"}


@register.filter
def icone_campo(nome):
    return CAMPOS.get(nome, "")


@register.filter
def servico(valor):
    return SERVICOS.get(valor, ("pessoas", valor))


@register.filter
def situacao(valor):
    return SITUACOES.get(valor, ("relogio", valor))


@register.filter
def alimento(nome_do_campo):
    return ALIMENTOS.get(nome_do_campo.removeprefix("q"), "")


@register.filter
def cor_do_risco(valor):
    return RISCOS.get(valor, "")

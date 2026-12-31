"""Marcadores de consumo alimentar (SISVAN), com os códigos do leiaute LEDI APS.

Fonte dos grupos, códigos e respostas: dicionário "Marcadores de Consumo Alimentar" do LEDI,
consultado em 31/12/2026. O texto das perguntas segue o formulário do SISVAN e deve ser
conferido pela equipe de nutrição.
"""

from django import forms

SIM_NAO = [("1", "Sim"), ("2", "Não"), ("3", "Não sabe")]
VEZES = [("4", "1 vez"), ("5", "2 vezes"), ("6", "3 vezes ou mais"), ("3", "Não sabe")]
CONSISTENCIA = [
    ("7", "Em pedaços"),
    ("8", "Amassada"),
    ("9", "Passada na peneira"),
    ("10", "Liquidificada"),
    ("11", "Só o caldo"),
    ("3", "Não sabe"),
]
REFEICOES = [
    ("12", "Café da manhã"),
    ("13", "Lanche da manhã"),
    ("14", "Almoço"),
    ("15", "Lanche da tarde"),
    ("16", "Jantar"),
    ("17", "Ceia"),
]

MENOR_6_MESES = [
    ("1", "Ontem a criança tomou leite do peito?"),
    ("3", "Ontem consumiu mingau?"),
    ("4", "Ontem consumiu água ou chá?"),
    ("5", "Ontem consumiu leite de vaca?"),
    ("6", "Ontem consumiu fórmula infantil?"),
    ("7", "Ontem consumiu suco de fruta?"),
    ("8", "Ontem consumiu fruta?"),
    ("9", "Ontem consumiu comida de sal?"),
    ("10", "Ontem consumiu outros alimentos ou bebidas?"),
]
DE_6_A_23_MESES = [
    ("21", "Ontem a criança tomou leite do peito?"),
    ("22", "Ontem comeu fruta inteira, em pedaço ou amassada?"),
    ("23", "Se comeu fruta, quantas vezes?"),
    ("24", "Ontem comeu comida de sal?"),
    ("25", "Se comeu comida de sal, quantas vezes?"),
    ("26", "Se comeu comida de sal, como foi oferecida?"),
    ("28", "Outro leite que não o do peito"),
    ("29", "Mingau com leite"),
    ("30", "Iogurte"),
    ("31", "Legumes"),
    ("32", "Vegetais ou frutas de cor alaranjada ou folhas verdes escuras"),
    ("33", "Verduras de folha"),
    ("34", "Carne"),
    ("35", "Fígado"),
    ("36", "Feijão"),
    ("37", "Arroz, batata, inhame, mandioca, farinha ou macarrão"),
    ("38", "Hambúrguer ou embutidos"),
    ("39", "Bebidas adoçadas"),
    ("40", "Macarrão instantâneo, salgadinhos ou biscoitos salgados"),
    ("41", "Biscoito recheado, doces ou guloseimas"),
]
A_PARTIR_DE_2_ANOS = [
    ("11", "Costuma fazer as refeições assistindo TV ou usando computador ou celular?"),
    ("12", "Quais refeições faz ao longo do dia?"),
    ("14", "Ontem consumiu feijão?"),
    ("15", "Ontem consumiu frutas frescas (não contar suco)?"),
    ("16", "Ontem consumiu verduras ou legumes (não contar batata, mandioca, cará e inhame)?"),
    ("17", "Ontem consumiu hambúrguer ou embutidos?"),
    ("18", "Ontem consumiu bebidas adoçadas?"),
    ("19", "Ontem consumiu macarrão instantâneo, salgadinhos ou biscoitos salgados?"),
    ("20", "Ontem consumiu biscoito recheado, doces ou guloseimas?"),
]
# Pergunta que só se responde quando a anterior é "Sim".
DEPENDE = {"23": "22", "25": "24", "26": "24"}


def idade_em_meses(nascimento, quando):
    meses = (quando.year - nascimento.year) * 12 + quando.month - nascimento.month
    return max(meses - (quando.day < nascimento.day), 0)


def faixa(idade_meses):
    if idade_meses < 6:
        return "Menor de 6 meses", MENOR_6_MESES
    if idade_meses < 24:
        return "De 6 a 23 meses", DE_6_A_23_MESES
    return "2 anos ou mais", A_PARTIR_DE_2_ANOS


class ConsumoForm(forms.Form):
    def __init__(self, *args, idade_meses, **kwargs):
        super().__init__(*args, **kwargs)
        self.faixa, perguntas = faixa(idade_meses)
        for codigo, texto in perguntas:
            if codigo == "12":
                campo = forms.MultipleChoiceField(choices=REFEICOES, widget=forms.CheckboxSelectMultiple)
            else:
                opcoes = VEZES if codigo in ("23", "25") else CONSISTENCIA if codigo == "26" else SIM_NAO
                campo = forms.ChoiceField(choices=opcoes, widget=forms.RadioSelect)
            campo.label, campo.required = texto, False
            self.fields[f"q{codigo}"] = campo

    def clean(self):
        dados = super().clean()
        for codigo, anterior in DEPENDE.items():
            if f"q{codigo}" in self.fields and dados.get(f"q{anterior}") != "1":
                dados[f"q{codigo}"] = ""
        if not any(dados.values()):
            raise forms.ValidationError("Responda ao menos uma pergunta.")
        return dados

    def respostas(self):
        return {nome[1:]: valor for nome, valor in self.cleaned_data.items() if valor}


def resumo(respostas, idade_meses):
    """[(pergunta, resposta por extenso)] para leitura."""
    perguntas = dict(faixa(idade_meses)[1])
    linhas = []
    for codigo, valor in respostas.items():
        if codigo == "12":
            texto = ", ".join(dict(REFEICOES)[v] for v in valor)
        else:
            opcoes = VEZES if codigo in ("23", "25") else CONSISTENCIA if codigo == "26" else SIM_NAO
            texto = dict(opcoes)[valor]
        linhas.append((perguntas.get(codigo, codigo), texto))
    return linhas

"""Calendário Nacional de Vacinação 2026, em versão de apoio ao registro.

Base: Instrução Normativa do Calendário 2026 (Ministério da Saúde), consultada em 31/12/2026.
Não cobre situações especiais, grupos prioritários, intervalos mínimos nem contraindicações.
A conferência por profissional de imunização está pendente: a decisão de aplicar é dele.
"""

from datetime import timedelta

VACINAS = [
    ("BCG", "BCG"),
    ("HB", "Hepatite B"),
    ("PENTA", "Penta (DTP, Hib e hepatite B)"),
    ("VIP", "Poliomielite inativada (VIP)"),
    ("ROTA", "Rotavírus"),
    ("PNEUMO", "Pneumocócica conjugada"),
    ("MENC", "Meningocócica C"),
    ("ACWY", "Meningocócica ACWY"),
    ("DTP", "DTP"),
    ("FA", "Febre amarela"),
    ("SCR", "Tríplice viral"),
    ("VARICELA", "Varicela"),
    ("HA", "Hepatite A"),
    ("HPV", "HPV quadrivalente"),
    ("DENGUE", "Dengue"),
    ("DT", "dT (difteria e tétano)"),
    ("DTPA", "dTpa"),
    ("VSR", "Vírus sincicial respiratório"),
    ("INFLUENZA", "Influenza"),
    ("COVID", "Covid-19"),
]
NOMES = dict(VACINAS)
DOSES = [("1", "1ª dose"), ("2", "2ª dose"), ("3", "3ª dose"), ("R", "Reforço"), ("U", "Dose única"), ("A", "Anual")]

# Vacina, número da dose, idade indicada e idade limite, em meses.
INFANTIL = [
    ("BCG", 1, 0, 59),
    ("HB", 1, 0, 1),
    ("PENTA", 1, 2, 83),
    ("PENTA", 2, 4, 83),
    ("PENTA", 3, 6, 83),
    ("VIP", 1, 2, 59),
    ("VIP", 2, 4, 59),
    ("VIP", 3, 6, 59),
    ("VIP", 4, 15, 59),
    ("VIP", 5, 48, 59),
    ("ROTA", 1, 2, 11),
    ("ROTA", 2, 4, 23),
    ("PNEUMO", 1, 2, 59),
    ("PNEUMO", 2, 4, 59),
    ("PNEUMO", 3, 12, 59),
    ("MENC", 1, 3, 59),
    ("MENC", 2, 5, 59),
    ("ACWY", 1, 12, 59),
    ("FA", 1, 9, 59),
    ("FA", 2, 48, 59),
    ("SCR", 1, 12, 719),
    ("SCR", 2, 15, 359),
    ("DTP", 1, 15, 83),
    ("DTP", 2, 48, 83),
    ("VARICELA", 1, 15, 83),
    ("VARICELA", 2, 48, 83),
    ("HA", 1, 15, 59),
]
ADOLESCENTE = [
    ("HPV", 1, 108, 179),
    ("ACWY", 2, 132, 179),
    ("DENGUE", 1, 120, 179),
    ("DENGUE", 2, 123, 179),
]


def idade_em_meses(nascimento, hoje):
    return (hoje.year - nascimento.year) * 12 + hoje.month - nascimento.month - (hoje.day < nascimento.day)


def calendario(nascimento, doses, hoje, gestante=False):
    """Situação de cada item do calendário para a idade. `doses` são pares (vacina, data)."""
    if not nascimento:
        return []
    meses = idade_em_meses(nascimento, hoje)
    datas = {}
    for vacina, dia in sorted(doses, key=lambda d: d[1]):
        datas.setdefault(vacina, []).append(dia)
    itens = []

    def item(vacina, dose, situacao, quando=""):
        itens.append({"vacina": vacina, "nome": NOMES[vacina], "dose": dose, "situacao": situacao, "quando": quando})

    for vacina, numero, desde, ate in INFANTIL + ADOLESCENTE:
        if len(datas.get(vacina, [])) >= numero:
            item(vacina, numero, "feita", datas[vacina][numero - 1])
        elif meses < desde:
            # Só mostra o que vem nos próximos 12 meses.
            if desde - meses <= 12:
                item(vacina, numero, "prevista", _idade(desde))
        elif meses <= ate:
            # Criança: atrasada um mês depois da idade indicada. Depois dos 7 anos, sem registro.
            atrasada = meses > desde and meses < 84
            item(vacina, numero, "atrasada" if atrasada else "pendente", _idade(desde))

    def periodica(vacina, anos):
        feitas = datas.get(vacina, [])
        if feitas and hoje - feitas[-1] < timedelta(days=365 * anos):
            item(vacina, "", "feita", feitas[-1])
        else:
            item(vacina, "", "pendente", "a cada ano" if anos == 1 else f"a cada {anos} anos")

    if 6 <= meses < 72 or meses >= 720 or gestante:
        periodica("INFLUENZA", 1)
    if meses >= 84:
        hepatite = len(datas.get("HB", [])) + len(datas.get("PENTA", []))
        item("HB", 3, "feita" if hepatite >= 3 else "pendente", "3 doses")
        # Reforço a cada 10 anos, contado da última vacina com componente de difteria e tétano.
        ultimas = [d for v in ("DT", "DTPA", "DTP", "PENTA") for d in datas.get(v, [])]
        em_dia = ultimas and hoje - max(ultimas) < timedelta(days=3650)
        item("DT", "", "feita" if em_dia else "pendente", max(ultimas) if em_dia else "a cada 10 anos")
    if gestante:
        for vacina, quando in (("DTPA", "a partir da 20ª semana"), ("VSR", "a partir da 28ª semana")):
            recente = [d for d in datas.get(vacina, []) if hoje - d < timedelta(days=280)]
            item(vacina, "", "feita" if recente else "pendente", recente[-1] if recente else quando)
    ordem = {"atrasada": 0, "pendente": 1, "prevista": 2, "feita": 3}
    return sorted(itens, key=lambda i: ordem[i["situacao"]])


def _idade(meses):
    if meses == 0:
        return "ao nascer"
    return f"aos {meses} meses" if meses < 24 else f"aos {meses // 12} anos"

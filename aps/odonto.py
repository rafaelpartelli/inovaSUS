"""Odontograma: numeração FDI e situações de cada dente.

As situações são as de uso clínico corrente, não uma tabela do e-SUS APS.
"""

SUPERIORES = [18, 17, 16, 15, 14, 13, 12, 11, 21, 22, 23, 24, 25, 26, 27, 28]
INFERIORES = [48, 47, 46, 45, 44, 43, 42, 41, 31, 32, 33, 34, 35, 36, 37, 38]
DECIDUOS_SUPERIORES = [55, 54, 53, 52, 51, 61, 62, 63, 64, 65]
DECIDUOS_INFERIORES = [85, 84, 83, 82, 81, 71, 72, 73, 74, 75]
DENTES = SUPERIORES + INFERIORES + DECIDUOS_SUPERIORES + DECIDUOS_INFERIORES

SITUACOES = [
    ("higido", "Hígido"),
    ("cariado", "Cariado"),
    ("restaurado", "Restaurado"),
    ("defeito", "Restauração com defeito"),
    ("selante", "Selante"),
    ("canal", "Canal tratado"),
    ("coroa", "Coroa ou prótese fixa"),
    ("fratura", "Fratura"),
    ("extracao", "Extração indicada"),
    ("ausente", "Ausente"),
    ("implante", "Implante"),
]
FACES = [
    ("O", "Oclusal ou incisal"),
    ("V", "Vestibular"),
    ("L", "Lingual ou palatina"),
    ("M", "Mesial"),
    ("D", "Distal"),
]


def arcadas(registros):
    """Monta as quatro fileiras com a situação mais recente de cada dente.

    `registros` vem do mais novo para o mais antigo.
    """
    atual = {}
    for r in registros:
        atual.setdefault(r.dente, r)
    fileiras = [
        ("Permanentes superiores", SUPERIORES),
        ("Permanentes inferiores", INFERIORES),
        ("Decíduos superiores", DECIDUOS_SUPERIORES),
        ("Decíduos inferiores", DECIDUOS_INFERIORES),
    ]
    return [(titulo, [(n, atual.get(n)) for n in dentes]) for titulo, dentes in fileiras], atual


def cpo_d(atual):
    """Índice CPO-D dos permanentes marcados: cariados, perdidos e obturados.

    O registro não informa o motivo da ausência, por isso toda ausência conta como perdida.
    """
    permanentes = set(SUPERIORES + INFERIORES)
    marcados = [r.situacao for n, r in atual.items() if n in permanentes]
    cariados = sum(s in ("cariado", "defeito", "extracao") for s in marcados)
    perdidos = marcados.count("ausente")
    obturados = sum(s in ("restaurado", "coroa") for s in marcados)
    return {
        "cariados": cariados,
        "perdidos": perdidos,
        "obturados": obturados,
        "total": cariados + perdidos + obturados,
    }

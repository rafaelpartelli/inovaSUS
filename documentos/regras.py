"""Quem pode assinar cada documento. Vale o CBO da lotação, não só o perfil de acesso.

Técnicos e auxiliares não entram em nenhuma lista.
"""

MEDICO = ("225", "2231")
DENTISTA = ("2232",)
ENFERMEIRO = ("2235",)
PSICOLOGO = ("2515",)
ASSISTENTE_SOCIAL = ("2516",)
FISIOTERAPEUTA = ("2236",)
NUTRICIONISTA = ("2237",)
FONOAUDIOLOGO = ("2238",)
TERAPEUTA_OCUPACIONAL = ("2239",)
EDUCADOR_FISICO = ("2241",)
FARMACEUTICO = ("2234",)
BIOMEDICO = ("2212",)

NIVEL_SUPERIOR = (
    MEDICO
    + DENTISTA
    + ENFERMEIRO
    + PSICOLOGO
    + ASSISTENTE_SOCIAL
    + FISIOTERAPEUTA
    + NUTRICIONISTA
    + FONOAUDIOLOGO
    + TERAPEUTA_OCUPACIONAL
    + EDUCADOR_FISICO
    + FARMACEUTICO
    + BIOMEDICO
)

# Medicamento: médico, dentista e enfermeiro (este, por protocolo).
PRESCRITORES = MEDICO + DENTISTA + ENFERMEIRO


def pode_classificar_risco(cbo):
    """Classificar risco é ato de nível superior; na enfermagem, só do enfermeiro (Resolução Cofen 661/2021)."""
    return (cbo or "").startswith(NIVEL_SUPERIOR)


def pode_prescrever(cbo):
    return (cbo or "").startswith(PRESCRITORES)

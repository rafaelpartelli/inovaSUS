"""Validação dos identificadores nacionais usados no núcleo.

Fontes:
- CNS: algoritmo publicado pela ANS (SIB, versão de julho de 2026).
- CNPJ: perguntas e respostas da Receita Federal sobre o CNPJ alfanumérico
  (IN RFB 2.229/2024). O CNPJ passou a aceitar letras em julho de 2026.
"""

import re

from django.core.exceptions import ValidationError


def so_digitos(valor):
    return re.sub(r"[^0-9]", "", valor or "")


def cpf_valido(cpf):
    if not re.fullmatch(r"[0-9]{11}", cpf or "") or len(set(cpf)) == 1:
        return False
    for tamanho in (9, 10):
        soma = sum(int(d) * p for d, p in zip(cpf[:tamanho], range(tamanho + 1, 1, -1)))
        if (soma * 10) % 11 % 10 != int(cpf[tamanho]):
            return False
    return True


def cns_valido(cns):
    if not re.fullmatch(r"[0-9]{15}", cns or ""):
        return False
    if cns[0] in "12":
        soma = sum(int(d) * p for d, p in zip(cns[:11], range(15, 4, -1)))
        dv, meio = 11 - soma % 11, "000"
        if dv == 11:
            dv = 0
        elif dv == 10:
            dv, meio = 11 - (soma + 2) % 11, "001"
        return cns == f"{cns[:11]}{meio}{dv}"
    if cns[0] in "789":
        return sum(int(d) * p for d, p in zip(cns, range(15, 0, -1))) % 11 == 0
    return False


def cnpj_dv(base):
    """Dígitos verificadores da base de 12 posições, numérica ou alfanumérica."""
    valores = [ord(c) - 48 for c in base]
    dvs = ""
    for pesos in ([5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]):
        resto = sum(v * p for v, p in zip(valores, pesos)) % 11
        dv = 0 if resto < 2 else 11 - resto
        valores.append(dv)
        dvs += str(dv)
    return dvs


def normalizar_cnpj(valor):
    return re.sub(r"[.\-/\s]", "", valor or "").upper()


def cnpj_valido(cnpj):
    if not re.fullmatch(r"[0-9A-Z]{12}[0-9]{2}", cnpj or "") or len(set(cnpj)) == 1:
        return False
    return cnpj_dv(cnpj[:12]) == cnpj[12:]


def validar_cpf(valor):
    if valor and not cpf_valido(valor):
        raise ValidationError("CPF inválido. Confira os 11 números.")


def validar_cns(valor):
    if valor and not cns_valido(valor):
        raise ValidationError("Cartão SUS (CNS) inválido. Confira os 15 números.")


def validar_cnpj(valor):
    if valor and not cnpj_valido(valor):
        raise ValidationError("CNPJ inválido. Confira as 14 posições.")

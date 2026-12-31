"""Pontos de atenção do atendimento, por regra. Roda no servidor, sem serviço externo.

São lembretes de registro e de sinais fora da faixa. Não sugerem diagnóstico nem conduta.
"""

from django.utils import timezone

from .consumo import idade_em_meses
from .models import ConsumoAlimentar, EscutaInicial


def avisos(atendimento):
    pessoa = atendimento.pessoa
    escuta = EscutaInicial.objects.filter(atendimento=atendimento).first()
    idade = pessoa.idade
    adulto = idade is not None and idade >= 18
    lista = []
    if pessoa.alergias.filter(ativa=True).exists():
        lista.append("Há alergia registrada. Confira antes de prescrever.")

    def valor(campo):
        return getattr(escuta, campo) if escuta else None

    if adulto and ((valor("pa_sistolica") or 0) >= 140 or (valor("pa_diastolica") or 0) >= 90):
        lista.append("Pressão elevada na triagem. Considere repetir a medida.")
    if (valor("temperatura") or 0) >= 37.8:
        lista.append("Temperatura de 37,8 °C ou mais na triagem.")
    if valor("saturacao") is not None and valor("saturacao") < 94:
        lista.append("Saturação abaixo de 94% na triagem.")
    if (valor("glicemia") or 0) >= 200:
        lista.append("Glicemia capilar de 200 mg/dL ou mais na triagem.")

    ativos = list(pessoa.problemas.filter(situacao="ativo"))
    ciap = {p.ciap for p in ativos}
    cid = {p.cid[:3] for p in ativos}
    if (ciap & {"K86", "K87"} or cid & {"I10", "I11", "I12", "I13", "I15"}) and not valor("pa_sistolica"):
        lista.append("Hipertensão na lista de problemas: registre a pressão arterial hoje.")
    if (ciap & {"T89", "T90"} or cid & {"E10", "E11", "E12", "E13", "E14"}) and not valor("peso"):
        lista.append("Diabetes na lista de problemas: registre peso e altura.")
    nascimento = pessoa.nascimento
    if (
        nascimento
        and idade_em_meses(nascimento, timezone.localdate()) < 120
        and not ConsumoAlimentar.objects.filter(atendimento=atendimento).exists()
    ):
        lista.append("Criança sem marcador de consumo alimentar neste atendimento.")
    return lista

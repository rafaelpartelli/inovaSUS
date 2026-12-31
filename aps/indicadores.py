"""Indicadores dos últimos 30 dias. Somente contagens. Metas propostas."""

from datetime import timedelta

from django.db.models import Avg, F
from django.utils import timezone

from nucleo.indicadores import _linha

from .models import Agendamento, Atendimento


def acesso_e_fluxo(municipio_id):
    desde = timezone.now() - timedelta(days=30)
    recentes = Atendimento.objects.filter(municipio_id=municipio_id, chegada__gte=desde).exclude(situacao="cancelado")
    encerrados = recentes.filter(situacao__in=["finalizado", "nao_aguardou"])
    marcados = Agendamento.objects.filter(
        municipio_id=municipio_id, inicio__gte=desde, situacao__in=["presente", "faltou"]
    )
    linhas = [
        _linha(
            "Atendimentos concluídos (quem aguardou)",
            encerrados.filter(situacao="finalizado").count(),
            encerrados.count(),
            95,
        ),
        _linha(
            "Demanda espontânea com classificação de risco",
            recentes.filter(servico="demanda", escuta__isnull=False).count(),
            recentes.filter(servico="demanda").count(),
            90,
        ),
        _linha(
            "Comparecimento às consultas agendadas", marcados.filter(situacao="presente").count(), marcados.count(), 85
        ),
    ]
    espera = recentes.filter(inicio_atendimento__isnull=False).aggregate(
        media=Avg(F("inicio_atendimento") - F("chegada"))
    )["media"]
    return linhas, None if espera is None else round(espera.total_seconds() / 60)

"""Qualidade do cadastro. Metas são propostas, a validar com linha de base local."""

from django.db.models import Q
from django.utils import timezone

from .models import Equipe, Lotacao, Microarea, Pessoa, Profissional


def _linha(nome, numerador, denominador, meta):
    percentual = round(100 * numerador / denominador, 1) if denominador else None
    return {
        "nome": nome,
        "numerador": numerador,
        "denominador": denominador,
        "percentual": percentual,
        "meta": meta,
        "atingiu": percentual is not None and percentual >= meta,
    }


def qualidade_do_cadastro(municipio_id):
    """Somente contagens. Nenhum dado identificado sai daqui."""
    pessoas = Pessoa.objects.filter(municipio_id=municipio_id)
    total = pessoas.count()
    hoje = timezone.localdate()
    vigentes = Lotacao.objects.filter(Q(fim__isnull=True) | Q(fim__gte=hoje), municipio_id=municipio_id)
    profissionais = Profissional.objects.filter(municipio_id=municipio_id, ativo=True)
    equipes = Equipe.objects.filter(municipio_id=municipio_id, ativa=True)
    microareas = Microarea.objects.filter(municipio_id=municipio_id)
    return [
        _linha("Pessoas com CPF", pessoas.filter(cpf_indice__isnull=False).count(), total, 95),
        _linha("Pessoas com Cartão SUS (CNS)", pessoas.filter(cns_indice__isnull=False).count(), total, 90),
        _linha("Raça/cor informada", pessoas.exclude(raca_cor=Pessoa.RacaCor.SEM_INFORMACAO).count(), total, 95),
        _linha("Pessoas vinculadas a um domicílio", pessoas.filter(domicilio__isnull=False).count(), total, 90),
        _linha(
            "Profissionais ativos com lotação",
            profissionais.filter(pk__in=vigentes.values("profissional_id")).count(),
            profissionais.count(),
            100,
        ),
        _linha(
            "Equipes ativas com profissional",
            equipes.filter(pk__in=vigentes.values("equipe_id")).count(),
            equipes.count(),
            100,
        ),
        _linha("Microáreas com agente", microareas.filter(agente__isnull=False).count(), microareas.count(), 100),
    ]

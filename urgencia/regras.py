"""Episódios de urgência e internação vistos pelo restante do sistema (APS)."""

from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from aps.models import Atendimento

from .models import Contato, Internacao, Passagem

PRAZO_CONTATO_DIAS = 7


def tem_episodio_aberto(municipio_id, estabelecimento, pessoa):
    filtro = {"municipio_id": municipio_id, "estabelecimento": estabelecimento, "pessoa": pessoa}
    return (
        Passagem.objects.filter(situacao__in=Passagem.ABERTAS, **filtro).exists()
        or Internacao.objects.filter(alta_em__isnull=True, **filtro).exists()
    )


def episodios(pessoa, limite=20):
    """Passagens encerradas e internações, da mais nova para a mais antiga."""
    filtro = {"municipio_id": pessoa.municipio_id, "pessoa": pessoa}
    lista = [
        {"quando": p.fim, "tipo": "Pronto atendimento", "item": p, "cid": p.cid, "saida": p.get_desfecho_display()}
        for p in Passagem.objects.filter(situacao="encerrado", **filtro)
        .exclude(desfecho="internacao")
        .select_related("estabelecimento")
    ]
    lista += [
        {
            "quando": i.alta_em or i.admissao,
            "tipo": "Internação",
            "item": i,
            "cid": i.cid_alta or i.cid,
            "saida": i.get_saida_display() if i.alta_em else "Internado",
        }
        for i in Internacao.objects.filter(**filtro).select_related("estabelecimento")
    ]
    return sorted(lista, key=lambda e: e["quando"], reverse=True)[:limite]


def altas_para_acompanhar(municipio_id, ubs, dias=30):
    """Quem saiu nos últimos dias e é do território da UBS ou já foi atendido nela."""
    desde = timezone.now() - timedelta(days=dias)
    atendidos = Atendimento.objects.filter(municipio_id=municipio_id, estabelecimento=ubs).values("pessoa_id")
    da_ubs = Q(pessoa__domicilio__microarea__equipe__estabelecimento=ubs) | Q(pessoa_id__in=atendidos)
    comum = Q(municipio_id=municipio_id) & da_ubs
    passagens = Passagem.objects.filter(comum, desfecho="alta", fim__gte=desde)
    internacoes = Internacao.objects.filter(comum, alta_em__gte=desde, saida__in=["melhorado", "pedido", "evasao"])
    feitos = Contato.objects.filter(municipio_id=municipio_id)
    com_contato = {
        "passagem": set(feitos.filter(passagem__in=passagens).values_list("passagem_id", flat=True)),
        "internacao": set(feitos.filter(internacao__in=internacoes).values_list("internacao_id", flat=True)),
    }
    linhas = []
    for tipo, consulta, campo_fim, campo_cid in (
        ("passagem", passagens, "fim", "cid"),
        ("internacao", internacoes, "alta_em", "cid_alta"),
    ):
        for item in consulta.select_related("pessoa", "estabelecimento"):
            fim = getattr(item, campo_fim)
            passados = (timezone.localdate() - timezone.localtime(fim).date()).days
            feito = item.pk in com_contato[tipo]
            linhas.append(
                {
                    "tipo": tipo,
                    "item": item,
                    "fim": fim,
                    "cid": getattr(item, campo_cid),
                    "dias": passados,
                    "feito": feito,
                    "atrasado": not feito and passados > PRAZO_CONTATO_DIAS,
                }
            )
    return sorted(linhas, key=lambda x: (x["feito"], -x["dias"]))

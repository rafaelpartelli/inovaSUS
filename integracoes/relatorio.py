"""Relatórios agregados da APS. Sem nome nem documento; diagnóstico raro aparece como "<5"."""

from django.db.models import Count, Q

from aps import codigos
from aps.models import Agendamento, Atendimento, ConsumoAlimentar, EscutaInicial, Registro

MINIMO = 5


def _percentual(parte, total):
    return round(100 * parte / total) if total else 0


def _quadro(queryset, campo, rotulos):
    linhas = queryset.order_by().values(campo).annotate(n=Count("id")).order_by("-n")
    total = sum(linha["n"] for linha in linhas)
    return [(rotulos.get(x[campo], x[campo]), x["n"], _percentual(x["n"], total)) for x in linhas]


def _diagnosticos(registros, campo):
    total = registros.count()
    linhas = (
        registros.exclude(**{campo: ""}).order_by().values(campo).annotate(n=Count("id")).order_by("-n", campo)[:10]
    )
    nomes = codigos.tabela(campo)
    return [
        (
            f"{x[campo]} {nomes.get(x[campo], '')}".strip(),
            x["n"] if x["n"] >= MINIMO else f"<{MINIMO}",
            _percentual(x["n"], total) if x["n"] >= MINIMO else "",
        )
        for x in linhas
    ]


def _meta(nome, parte, total, meta):
    valor = _percentual(parte, total) if total else None
    return {"nome": nome, "parte": parte, "total": total, "meta": meta, "valor": valor}


def montar(municipio_id, inicio, fim, unidades=None):
    filtro = Q(municipio_id=municipio_id, chegada__date__range=(inicio, fim))
    agenda = Agendamento.objects.filter(
        municipio_id=municipio_id, inicio__date__range=(inicio, fim), situacao__in=["presente", "faltou"]
    )
    if unidades is not None:
        filtro &= Q(estabelecimento_id__in=unidades)
        agenda = agenda.filter(estabelecimento_id__in=unidades)
    todos = Atendimento.objects.filter(filtro)
    validos = todos.exclude(situacao="cancelado")
    encerrados = validos.filter(situacao__in=["finalizado", "nao_aguardou"])
    demanda = validos.filter(servico="demanda")
    registros = Registro.objects.filter(atendimento__in=validos, finalizado_em__isnull=False)
    finalizados = encerrados.filter(situacao="finalizado").count()
    metas = [
        _meta("Atendimentos concluídos (quem aguardou)", finalizados, encerrados.count(), 95),
        _meta(
            "Demanda espontânea com classificação de risco",
            demanda.filter(escuta__isnull=False).count(),
            demanda.count(),
            90,
        ),
        _meta("Comparecimento às consultas agendadas", agenda.filter(situacao="presente").count(), agenda.count(), 85),
        _meta("Consultas com CIAP-2 ou CID-10", registros.exclude(ciap="", cid="").count(), registros.count(), 95),
        _meta(
            "Atendimentos com marcador de consumo alimentar",
            ConsumoAlimentar.objects.filter(atendimento__in=validos).count(),
            validos.count(),
            40,
        ),
    ]
    quadros = [
        ("Situação dos atendimentos", _quadro(todos, "situacao", dict(Atendimento.Situacao.choices))),
        ("Tipo de serviço", _quadro(validos, "servico", dict(Atendimento.Servico.choices))),
        (
            "Classificação de risco",
            _quadro(EscutaInicial.objects.filter(atendimento__in=validos), "risco", dict(EscutaInicial.Risco.choices)),
        ),
        ("Dez problemas mais avaliados (CIAP-2)", _diagnosticos(registros, "ciap")),
        ("Dez diagnósticos mais frequentes (CID-10)", _diagnosticos(registros, "cid")),
    ]
    resumo_metas = [(m["nome"], f"{m['parte']}/{m['total']}", "" if m["valor"] is None else m["valor"]) for m in metas]
    return {
        "metas": metas,
        "quadros": [("Metas (propostas)", resumo_metas), *quadros],
        "tabelas": quadros,
        "total": validos.count(),
        "finalizados": finalizados,
    }

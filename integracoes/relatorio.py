"""Relatórios agregados por área. Sem nome nem documento; diagnóstico raro aparece como "<5"."""

from datetime import datetime, time, timedelta

from django.db.models import Count, Q, Sum
from django.utils import timezone

from aps import codigos
from aps.models import Agendamento, Atendimento, ConsumoAlimentar, EscutaInicial, Registro, Vacinacao
from aps.vacinas import VACINAS
from farmacia.models import ItemPrescrito, Pedido
from farmacia.regras import lotes
from gestao.models import Insumo, Movimento, saldo
from nucleo.models import Pessoa
from urgencia.models import Internacao, Leito, Passagem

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


def _meta(nome, parte, total, meta, formula, fonte, menor=False):
    """Indicador em percentual. `menor` quando o bom é ficar abaixo da meta."""
    valor = _percentual(parte, total) if total else None
    atingiu = None if valor is None else (valor <= meta if menor else valor >= meta)
    return {
        "nome": nome,
        "parte": parte,
        "total": total,
        "meta": meta,
        "valor": valor,
        "formula": formula,
        "fonte": fonte,
        "menor": menor,
        "atingiu": atingiu,
    }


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
        _meta(
            "Atendimentos concluídos (quem aguardou)",
            finalizados,
            encerrados.count(),
            95,
            "finalizados ÷ (finalizados + não aguardaram)",
            "Lista de atendimento",
        ),
        _meta(
            "Demanda espontânea com classificação de risco",
            demanda.filter(escuta__risco__gt="").count(),
            demanda.count(),
            90,
            "demanda com risco classificado ÷ demanda",
            "Escuta inicial",
        ),
        _meta(
            "Comparecimento às consultas agendadas",
            agenda.filter(situacao="presente").count(),
            agenda.count(),
            85,
            "presentes ÷ (presentes + faltas)",
            "Agenda",
        ),
        _meta(
            "Consultas com CIAP-2 ou CID-10",
            registros.exclude(ciap="", cid="").count(),
            registros.count(),
            95,
            "registros com problema codificado ÷ registros finalizados",
            "Prontuário",
        ),
        _meta(
            "Atendimentos com marcador de consumo alimentar",
            ConsumoAlimentar.objects.filter(atendimento__in=validos).count(),
            validos.count(),
            40,
            "atendimentos com marcador ÷ atendimentos",
            "Consumo alimentar (SISVAN)",
        ),
    ]
    quadros = [
        ("Situação dos atendimentos", _quadro(todos, "situacao", dict(Atendimento.Situacao.choices))),
        ("Tipo de serviço", _quadro(validos, "servico", dict(Atendimento.Servico.choices))),
        (
            "Classificação de risco",
            _quadro(
                EscutaInicial.objects.filter(atendimento__in=validos).exclude(risco=""),
                "risco",
                dict(EscutaInicial.Risco.choices),
            ),
        ),
        ("Dez problemas mais avaliados (CIAP-2)", _diagnosticos(registros, "ciap")),
        ("Dez diagnósticos mais frequentes (CID-10)", _diagnosticos(registros, "cid")),
    ]
    return {
        "metas": metas,
        "tabelas": quadros,
        "resumo": [("Atendimentos no período", validos.count()), ("Finalizados", finalizados)],
        "total": validos.count(),
        "finalizados": finalizados,
    }


def _linhas_de_quadro(pares):
    total = sum(n for _, n in pares)
    return [(nome, n, _percentual(n, total)) for nome, n in pares]


def urgencia(municipio_id, inicio, fim, unidades=None):
    todas = Passagem.objects.filter(municipio_id=municipio_id, chegada__date__range=(inicio, fim))
    if unidades is not None:
        todas = todas.filter(estabelecimento_id__in=unidades)
    atendidos = list(
        todas.filter(atendido_em__isnull=False)
        .exclude(classificacao="")
        .values_list("classificacao", "chegada", "atendido_em")
    )
    no_alvo = sum((b - a).total_seconds() / 60 <= Passagem.TEMPO_ALVO[c] for c, a, b in atendidos)
    total = todas.count()
    encerradas = todas.filter(situacao="encerrado")
    metas = [
        _meta(
            "Chegadas com classificação de risco",
            todas.exclude(classificacao="").count(),
            total,
            95,
            "classificados ÷ chegadas",
            "Pronto atendimento",
        ),
        _meta(
            "Atendidos dentro do tempo-alvo do risco",
            no_alvo,
            len(atendidos),
            90,
            "atendidos até o tempo-alvo ÷ classificados e atendidos",
            "Pronto atendimento",
        ),
        _meta(
            "Saíram sem concluir o atendimento",
            encerradas.filter(desfecho="evasao").count(),
            encerradas.count(),
            5,
            "evasões ÷ atendimentos encerrados",
            "Pronto atendimento",
            menor=True,
        ),
    ]
    return {
        "metas": metas,
        "tabelas": [
            ("Classificação de risco", _quadro(todas, "classificacao", dict(Passagem.Classificacao.choices))),
            ("Desfecho", _quadro(encerradas, "desfecho", dict(Passagem.Desfecho.choices))),
        ],
        "resumo": [("Chegadas no período", total)],
    }


def internacao(municipio_id, inicio, fim, unidades=None):
    todas = Internacao.objects.filter(municipio_id=municipio_id)
    leitos = Leito.objects.filter(municipio_id=municipio_id, ativo=True)
    if unidades is not None:
        todas = todas.filter(estabelecimento_id__in=unidades)
        leitos = leitos.filter(estabelecimento_id__in=unidades)
    agora = timezone.now()
    de = timezone.make_aware(datetime.combine(inicio, time.min))
    ate = min(timezone.make_aware(datetime.combine(fim + timedelta(days=1), time.min)), agora)
    dias = max((fim - inicio).days + 1, 1)
    periodo = todas.filter(admissao__lt=ate).exclude(alta_em__lt=de).values_list("admissao", "alta_em")
    paciente_dia = sum(max((min(alta or ate, ate) - max(adm, de)).total_seconds(), 0) for adm, alta in periodo) / 86400
    altas = todas.filter(alta_em__date__range=(inicio, fim))
    tempos = [(b - a).total_seconds() / 86400 for a, b in altas.values_list("admissao", "alta_em")]
    vivos = altas.exclude(saida__in=["obito", "transferencia"])
    voltaram = sum(
        todas.filter(
            pessoa_id=i.pessoa_id, admissao__gt=i.alta_em, admissao__lte=i.alta_em + timedelta(days=30)
        ).exists()
        for i in vivos
    )
    metas = [
        _meta(
            "Taxa de ocupação dos leitos",
            round(paciente_dia),
            leitos.count() * dias,
            85,
            "pacientes-dia ÷ leitos-dia (leitos ativos hoje)",
            "Internação e leitos",
            menor=True,
        ),
        _meta(
            "Altas com contato da APS",
            vivos.filter(contato__isnull=False).distinct().count(),
            vivos.count(),
            80,
            "altas com contato ÷ altas (sem óbito e transferência)",
            "Pós-alta",
        ),
        _meta(
            "Reinternação em até 30 dias",
            voltaram,
            vivos.count(),
            10,
            "altas seguidas de nova internação ÷ altas (sem óbito e transferência)",
            "Internação",
            menor=True,
        ),
    ]
    media = round(sum(tempos) / len(tempos), 1) if tempos else "sem dado"
    return {
        "metas": metas,
        "tabelas": [("Tipo de saída", _quadro(altas, "saida", dict(Internacao.Saida.choices)))],
        "resumo": [("Saídas no período", len(tempos)), ("Permanência média (dias)", media)],
    }


def farmacia(municipio_id, inicio, fim, unidades=None):
    itens = ItemPrescrito.objects.filter(
        municipio_id=municipio_id, criado_em__date__range=(inicio, fim), cancelado=False
    )
    movimentos = Movimento.objects.filter(municipio_id=municipio_id)
    pedidos = Pedido.objects.filter(municipio_id=municipio_id, criado_em__date__range=(inicio, fim))
    if unidades is not None:
        itens = itens.filter(estabelecimento_id__in=unidades)
        movimentos = movimentos.filter(estabelecimento_id__in=unidades)
        pedidos = pedidos.filter(estabelecimento_id__in=unidades)
    completos = sum(
        sum(d.quantidade for d in i.dispensacoes.all()) >= i.quantidade for i in itens.prefetch_related("dispensacoes")
    )
    minimos = dict(Insumo.objects.filter(municipio_id=municipio_id, ativo=True).values_list("id", "estoque_minimo"))
    pares = set(movimentos.values_list("estabelecimento_id", "insumo_id"))
    abaixo = total_estoque = vencido = 0
    for estab_id, insumo_id in pares:
        if insumo_id not in minimos:
            continue
        atual = saldo(movimentos.filter(estabelecimento_id=estab_id, insumo_id=insumo_id))
        abaixo += atual < minimos[insumo_id]
        total_estoque += atual
        vencido += sum(x["saldo"] for x in lotes(estab_id, insumo_id) if x["vencido"])
    entradas = movimentos.filter(tipo="entrada", criado_em__date__range=(inicio, fim))
    respondidos = pedidos.exclude(situacao="pendente")
    metas = [
        _meta(
            "Prescrições entregues por completo",
            completos,
            itens.count(),
            90,
            "itens entregues na quantidade prescrita ÷ itens prescritos",
            "Prescrição e dispensação",
        ),
        _meta(
            "Pedidos à CAF atendidos por completo",
            respondidos.filter(situacao="atendido").count(),
            respondidos.count(),
            90,
            "pedidos atendidos por inteiro ÷ pedidos respondidos",
            "CAF",
        ),
        _meta(
            "Itens abaixo do estoque mínimo (hoje)",
            abaixo,
            len([p for p in pares if p[1] in minimos]),
            10,
            "itens abaixo do mínimo ÷ itens em cada unidade",
            "Estoque",
            menor=True,
        ),
        _meta(
            "Estoque vencido (hoje)",
            vencido,
            total_estoque,
            1,
            "unidades vencidas ÷ unidades em estoque (saldo por lote estimado)",
            "Estoque",
            menor=True,
        ),
        _meta(
            "Entradas com lote e validade",
            entradas.exclude(lote="").filter(validade__isnull=False).count(),
            entradas.count(),
            100,
            "entradas com lote e validade ÷ entradas",
            "Estoque",
        ),
    ]
    consumo = list(
        movimentos.filter(tipo="consumo", criado_em__date__range=(inicio, fim))
        .order_by()
        .values_list("insumo__nome")
        .annotate(n=Sum("quantidade"))
        .order_by("-n")[:10]
    )
    return {
        "metas": metas,
        "tabelas": [("Dez itens mais consumidos", _linhas_de_quadro(consumo))],
        "resumo": [("Itens prescritos no período", itens.count()), ("Pedidos à CAF", pedidos.count())],
    }


def vacinacao(municipio_id, inicio, fim, unidades=None):
    doses = Vacinacao.objects.filter(
        municipio_id=municipio_id, data__range=(inicio, fim), anulada=False, origem="aplicada"
    )
    if unidades is not None:
        doses = doses.filter(estabelecimento_id__in=unidades)
    # Cobertura: crianças cadastradas com 1 ano completo no fim do período. Vale para o município.
    criancas = Pessoa.objects.filter(
        municipio_id=municipio_id, nascimento__gt=_anos_antes(fim, 2), nascimento__lte=_anos_antes(fim, 1)
    )
    metas = []
    for nome, sigla, numero in [("Pentavalente", "PENTA", 3), ("Tríplice viral", "SCR", 1)]:
        feitas = (
            Vacinacao.objects.filter(
                municipio_id=municipio_id, pessoa__in=criancas, vacina=sigla, anulada=False, data__lte=fim
            )
            .order_by()
            .values("pessoa_id")
            .annotate(n=Count("id"))
            .filter(n__gte=numero)
            .count()
        )
        metas.append(
            _meta(
                f"{nome} em crianças de 1 ano cadastradas",
                feitas,
                criancas.count(),
                95,
                f"crianças com {numero} dose(s) ou mais ÷ crianças de 1 ano no cadastro",
                "Cartão de vacina",
            )
        )
    return {
        "metas": metas,
        "tabelas": [("Doses aplicadas por vacina", _quadro(doses, "vacina", dict(VACINAS)))],
        "resumo": [("Doses aplicadas no período", doses.count())],
    }


def _anos_antes(dia, anos):
    try:
        return dia.replace(year=dia.year - anos)
    except ValueError:  # 29 de fevereiro
        return dia.replace(year=dia.year - anos, day=28)


AREAS = {
    "aps": ("APS", "atender", montar),
    "urgencia": ("Urgência", "urg_painel", urgencia),
    "internacao": ("Internação", "urg_internacoes", internacao),
    "farmacia": ("Farmácia", "farmacia", farmacia),
    "vacinacao": ("Vacinação", "seringa", vacinacao),
}

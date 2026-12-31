"""Números de cada unidade nos últimos 30 dias. Só agregados, sem nome de cidadão."""

from datetime import timedelta

from django.db.models import Count, Sum
from django.utils import timezone

from aps.models import Agendamento, Atendimento, Vacinacao
from nucleo.models import Equipe
from urgencia.models import Internacao, Leito, Passagem

from .models import Capacidade, Insumo, Movimento, saldo

DIAS = 30


def percentual(parte, total):
    return round(100 * parte / total) if total else None


def dias_uteis(inicio, fim):
    return sum((inicio + timedelta(days=n)).weekday() < 5 for n in range((fim - inicio).days + 1))


def bloco(icone, valor, rotulo, estado=""):
    return {"icone": icone, "valor": "sem dado" if valor is None else valor, "rotulo": rotulo, "estado": estado}


def taxa(icone, valor, rotulo, meta=None, menor_e_melhor=False):
    """Bloco com percentual e barra; verde ou vermelho quando há meta."""
    estado = ""
    if valor is not None and meta is not None:
        atingiu = valor <= meta if menor_e_melhor else valor >= meta
        estado = "bom" if atingiu else "ruim"
    item = bloco(icone, None if valor is None else f"{valor}%", rotulo, estado)
    item["barra"] = None if valor is None else min(valor, 100)
    return item


def _periodo():
    fim = timezone.localdate()
    return fim - timedelta(days=DIAS - 1), fim


def aps(unidade, capacidade):
    inicio, fim = _periodo()
    atendimentos = Atendimento.objects.filter(estabelecimento=unidade, chegada__date__range=(inicio, fim))
    feitos = atendimentos.filter(situacao="finalizado").count()
    encerrados = atendimentos.filter(situacao__in=["finalizado", "nao_aguardou"]).count()
    agenda = Agendamento.objects.filter(estabelecimento=unidade, inicio__date__range=(inicio, fim))
    presentes = agenda.filter(situacao="presente").count()
    doses = Vacinacao.objects.filter(
        estabelecimento=unidade, data__range=(inicio, fim), anulada=False, origem="aplicada"
    ).count()
    possiveis = capacidade.atendimentos_dia * dias_uteis(inicio, fim)
    return [
        bloco("estabelecimento", capacidade.consultorios, "Consultórios"),
        bloco("equipe", Equipe.objects.filter(estabelecimento=unidade).count(), "Equipes"),
        bloco("atender", feitos, "Atendimentos concluídos"),
        taxa("relatorios", percentual(feitos, possiveis), "Uso da capacidade", 70),
        taxa("feito", percentual(feitos, encerrados), "Quem aguardou foi atendido", 95),
        taxa("aps_agenda", percentual(presentes, presentes + agenda.filter(situacao="faltou").count()), "Presença", 85),
        bloco("seringa", doses, "Doses aplicadas"),
    ]


def hospital(unidade, capacidade):
    inicio, fim = _periodo()
    agora = timezone.now()
    desde = agora - timedelta(days=DIAS)
    leitos = Leito.objects.filter(estabelecimento=unidade, ativo=True).count()
    todas = Internacao.objects.filter(estabelecimento=unidade)
    ocupados = todas.filter(alta_em__isnull=True, leito__ativo=True).count()
    # Paciente-dia: tempo de cada internação dentro da janela.
    periodo = todas.exclude(alta_em__lt=desde).values_list("admissao", "alta_em")
    paciente_dia = sum((min(alta or agora, agora) - max(adm, desde)).total_seconds() / 86400 for adm, alta in periodo)
    altas = list(todas.filter(alta_em__gte=desde).values_list("admissao", "alta_em"))
    media = round(sum((b - a).total_seconds() for a, b in altas) / 86400 / len(altas), 1) if altas else None
    return [
        bloco("urg_leitos", leitos, "Leitos instalados"),
        bloco("pessoas", ocupados, "Leitos ocupados"),
        taxa("relatorios", percentual(ocupados, leitos), "Ocupação agora", 85, menor_e_melhor=True),
        taxa("relogio", percentual(paciente_dia, leitos * DIAS), "Ocupação em 30 dias"),
        bloco("urg_internacoes", todas.filter(admissao__gte=desde).count(), "Internações"),
        bloco("saiu", len(altas), "Saídas"),
        bloco("aps_agenda", media, "Permanência média (dias)"),
    ]


def setores(unidade):
    """Ocupação por setor, para o gestor ver onde falta leito."""
    leitos = Leito.objects.filter(estabelecimento=unidade, ativo=True)
    ocupados = dict(
        Internacao.objects.filter(estabelecimento=unidade, alta_em__isnull=True)
        .order_by()
        .values_list("leito__setor")
        .annotate(n=Count("id"))
    )
    nomes = dict(Leito.Setor.choices)
    return [
        {"nome": nomes[s], "usado": ocupados.get(s, 0), "total": n, "barra": percentual(ocupados.get(s, 0), n)}
        for s, n in leitos.order_by("setor").values_list("setor").annotate(n=Count("id"))
    ]


def ps(unidade, capacidade):
    desde = timezone.now() - timedelta(days=DIAS)
    passagens = Passagem.objects.filter(estabelecimento=unidade, chegada__gte=desde)
    atendidos = list(
        passagens.filter(atendido_em__isnull=False)
        .exclude(classificacao="")
        .values_list("classificacao", "chegada", "atendido_em")
    )
    no_alvo = sum((fim - ini).total_seconds() / 60 <= Passagem.TEMPO_ALVO[c] for c, ini, fim in atendidos)
    observacao = Passagem.objects.filter(estabelecimento=unidade, situacao="observacao").count()
    total = passagens.count()
    return [
        bloco("urg_painel", total, "Chegadas"),
        taxa("relogio", percentual(no_alvo, len(atendidos)), "Dentro do tempo-alvo", 90),
        bloco("urg_leitos", capacidade.leitos_observacao, "Leitos de observação"),
        taxa(
            "pessoas",
            percentual(observacao, capacidade.leitos_observacao),
            "Ocupação da observação",
            85,
            menor_e_melhor=True,
        ),
        taxa("relatorios", percentual(total, capacidade.atendimentos_dia * DIAS), "Uso da capacidade"),
        bloco("urg_internacoes", passagens.filter(desfecho="internacao").count(), "Internados pelo PS"),
        bloco("saiu", passagens.filter(desfecho="evasao").count(), "Saíram sem concluir"),
    ]


def riscos(unidade):
    desde = timezone.now() - timedelta(days=DIAS)
    contagem = dict(
        Passagem.objects.filter(estabelecimento=unidade, chegada__gte=desde)
        .exclude(classificacao="")
        .order_by()
        .values_list("classificacao")
        .annotate(n=Count("id"))
    )
    total = sum(contagem.values())
    return [
        {"nome": nome, "usado": contagem.get(c, 0), "total": total, "barra": percentual(contagem.get(c, 0), total)}
        for c, nome in Passagem.Classificacao.choices
        if total
    ]


def insumos(unidade):
    """Mais consumidos em 30 dias e itens abaixo do mínimo."""
    desde = timezone.now() - timedelta(days=DIAS)
    movimentos = Movimento.objects.filter(estabelecimento=unidade)
    mais = list(
        movimentos.filter(tipo="consumo", criado_em__gte=desde)
        .order_by()
        .values("insumo__nome")
        .annotate(n=Sum("quantidade"))
        .order_by("-n")[:5]
    )
    maior = mais[0]["n"] if mais else 0
    consumo = [{"nome": x["insumo__nome"], "usado": x["n"], "barra": percentual(x["n"], maior)} for x in mais]
    usados = movimentos.order_by().values_list("insumo_id", flat=True).distinct()
    faltando = [
        {"nome": i.nome, "saldo": s, "minimo": i.estoque_minimo}
        for i in Insumo.objects.filter(pk__in=usados, ativo=True, estoque_minimo__gt=0)
        if (s := saldo(movimentos.filter(insumo=i))) < i.estoque_minimo
    ]
    return consumo, faltando


def montar(area, unidade):
    capacidade = Capacidade.objects.filter(estabelecimento=unidade).first() or Capacidade()
    consumo, faltando = insumos(unidade)
    calculo = {"aps": aps, "hospital": hospital, "ps": ps}[area]
    barras = []
    if area == "hospital":
        barras = [("Ocupação por setor", setores(unidade))]
    elif area == "ps":
        barras = [("Classificação de risco", riscos(unidade))]
    barras.append(("Insumos mais usados", consumo))
    return {
        "unidade": unidade,
        "blocos": calculo(unidade, capacidade),
        "barras": [(titulo, linhas) for titulo, linhas in barras if linhas],
        "faltando": faltando,
    }

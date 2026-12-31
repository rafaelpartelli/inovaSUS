"""Saídas de estoque por lote, prescrição e dispensação."""

from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone

from gestao.models import Insumo, Movimento, saldo

from .models import Dispensacao, ItemPrescrito

# Prazo para retirar o medicamento. Conferir a norma local.
VALIDADE_RECEITA_DIAS = 30
VALIDADE_CONTINUO_DIAS = 180
SEM_VALIDADE = date(9999, 12, 31)


class SemSaldo(Exception):
    def __init__(self, disponivel):
        self.disponivel = disponivel
        super().__init__(f"Disponível na unidade: {disponivel}.")


def lotes(estabelecimento_id, insumo_id, hoje=None):
    """Saldo estimado de cada lote: sai primeiro o que vence primeiro.

    Dispensação, consumo e envio não usam lote vencido na data da saída.
    Perda e ajuste podem usar, porque é assim que o vencido sai do estoque.
    """
    hoje = hoje or timezone.localdate()
    abertos = []
    movimentos = Movimento.objects.filter(estabelecimento_id=estabelecimento_id, insumo_id=insumo_id)
    for m in movimentos.order_by("criado_em", "id"):
        if m.tipo in Movimento.SOMAM:
            abertos.append({"lote": m.lote, "validade": m.validade, "saldo": m.quantidade})
            abertos.sort(key=lambda x: x["validade"] or SEM_VALIDADE)
            continue
        falta, quando = m.quantidade, timezone.localdate(m.criado_em)
        para_uso = m.tipo in ("consumo", "envio")
        for lote in abertos:
            if para_uso and lote["validade"] and lote["validade"] < quando:
                continue
            tirado = min(falta, lote["saldo"])
            lote["saldo"] -= tirado
            falta -= tirado
            if not falta:
                break
    return [x | {"vencido": bool(x["validade"] and x["validade"] < hoje)} for x in abertos if x["saldo"]]


def disponivel(estabelecimento_id, insumo_id):
    """Saldo que pode ser usado, sem o que está vencido."""
    total = saldo(Movimento.objects.filter(estabelecimento_id=estabelecimento_id, insumo_id=insumo_id))
    vencido = sum(x["saldo"] for x in lotes(estabelecimento_id, insumo_id) if x["vencido"])
    return max(total - vencido, 0)


@transaction.atomic
def retirar(estabelecimento, insumo, quantidade, tipo, usuario, observacao=""):
    """Grava a saída, um movimento por lote usado, e devolve os movimentos."""
    Insumo.objects.select_for_update().get(pk=insumo.pk)  # evita duas saídas do mesmo saldo
    livre = disponivel(estabelecimento.pk, insumo.pk)
    if quantidade > livre:
        raise SemSaldo(livre)
    partes, falta = [], quantidade
    for lote in lotes(estabelecimento.pk, insumo.pk):
        if lote["vencido"] or not falta:
            continue
        tirado = min(falta, lote["saldo"])
        partes.append((tirado, lote["lote"], lote["validade"]))
        falta -= tirado
    if falta:
        partes.append((falta, "", None))
    return [
        Movimento.objects.create(
            municipio_id=usuario.municipio_id,
            estabelecimento=estabelecimento,
            insumo=insumo,
            tipo=tipo,
            quantidade=n,
            lote=lote,
            validade=validade,
            observacao=observacao,
            usuario_login=usuario.username,
        )
        for n, lote, validade in partes
    ]


def insumo_pelo_nome(municipio_id, nome):
    return Insumo.objects.filter(
        municipio_id=municipio_id, categoria="medicamento", ativo=True, nome__iexact=" ".join(nome.split())
    ).first()


def prescrever_do_registro(registro, atendimento, medicamentos):
    """Os medicamentos do prontuário da APS viram prescrição, sem digitar de novo."""
    for m in medicamentos:
        como = ", ".join(filter(None, [m.get("dose"), m.get("posologia"), m.get("via")]))
        ItemPrescrito.objects.create(
            municipio_id=registro.municipio_id,
            estabelecimento_id=atendimento.estabelecimento_id,
            pessoa_id=atendimento.pessoa_id,
            profissional_id=registro.profissional_id,
            cbo=registro.cbo,
            origem=ItemPrescrito.Origem.APS,
            insumo=insumo_pelo_nome(registro.municipio_id, m["nome"]),
            nome=m["nome"],
            posologia=como,
            quantidade=m["quantidade"],
            uso_continuo=bool(m.get("uso_continuo")),
        )


def a_entregar(consulta, hoje=None):
    """Itens ainda válidos e com saldo a entregar, com o quanto falta em `falta`."""
    hoje = hoje or timezone.localdate()
    agora = timezone.now()
    itens = consulta.filter(cancelado=False, criado_em__gte=agora - timedelta(days=VALIDADE_CONTINUO_DIAS))
    saida = []
    for item in itens.select_related("pessoa", "insumo", "profissional").prefetch_related("dispensacoes"):
        dias = VALIDADE_CONTINUO_DIAS if item.uso_continuo else VALIDADE_RECEITA_DIAS
        if (hoje - timezone.localdate(item.criado_em)).days > dias:
            continue
        item.falta = item.quantidade - sum(d.quantidade for d in item.dispensacoes.all())
        if item.falta > 0:
            saida.append(item)
    return saida


@transaction.atomic
def dispensar(item, unidade, insumo, quantidade, usuario):
    item = ItemPrescrito.objects.select_for_update().get(pk=item.pk)
    ja = sum(item.dispensacoes.values_list("quantidade", flat=True))
    if item.cancelado or quantidade > item.quantidade - ja:
        raise ValueError(f"Falta entregar {max(item.quantidade - ja, 0)} deste item.")
    movimentos = retirar(unidade, insumo, quantidade, Movimento.Tipo.CONSUMO, usuario, "dispensação")
    for m in movimentos:
        Dispensacao.objects.create(
            municipio_id=usuario.municipio_id,
            item=item,
            movimento=m,
            quantidade=m.quantidade,
            usuario_login=usuario.username,
        )

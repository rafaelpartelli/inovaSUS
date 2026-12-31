from datetime import timedelta

from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from aps.regras import minha_lotacao, unidade, ve_prontuario
from documentos.regras import pode_prescrever
from gestao.models import Insumo, Movimento, saldo
from nucleo.acesso import pode
from nucleo.auditoria import registrar
from nucleo.decoradores import com_permissao, negar
from nucleo.forms import BuscaForm
from nucleo.models import Estabelecimento, Pessoa
from nucleo.views import _buscar

from . import forms, regras
from .models import Dispensacao, ItemPrescrito, Pedido

ALERTA_VALIDADE_DIAS = 90


@com_permissao("farmacia.prescrever")
def prescrever(request, pk):
    municipio = request.user.municipio_id
    pessoa = get_object_or_404(Pessoa, pk=pk, municipio_id=municipio)
    lotacao = minha_lotacao(request.user)
    if lotacao is not None and not pode_prescrever(lotacao.cbo):
        return negar(request, "sua categoria não prescreve medicamento")
    if lotacao is None or not ve_prontuario(request, pessoa):
        return negar(request, "sem atendimento aberto deste cidadão")
    local = unidade(request.user)
    origem = request.GET.get("origem")
    if origem not in ItemPrescrito.Origem.values:
        origem = "aps" if local.tipo == "ubs" else "ps"
    form = forms.PrescricaoForm(request.POST or None, municipio_id=municipio)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        item.municipio_id, item.estabelecimento, item.pessoa = municipio, local, pessoa
        item.profissional_id, item.cbo, item.origem = lotacao.profissional_id, lotacao.cbo, origem
        item.save()
        registrar(request, "prescreveu", pessoa, detalhe=f"item {item.pk}")
        messages.success(request, "Prescrito. A farmácia já vê o item.")
        return redirect(f"{request.path}?origem={origem}")
    registrar(request, "leu_prontuario", pessoa, detalhe="prescrição")
    itens = ItemPrescrito.objects.filter(municipio_id=municipio, pessoa=pessoa)
    return render(
        request,
        "farmacia/prescrever.html",
        {
            "p": pessoa,
            "form": form,
            "alergias": pessoa.alergias.all(),
            "itens": itens.select_related("insumo", "profissional").prefetch_related("dispensacoes")[:20],
        },
    )


@com_permissao("farmacia.prescrever")
@require_POST
def cancelar(request, pk):
    """Só quem prescreveu, e só o que ainda não foi entregue."""
    item = get_object_or_404(ItemPrescrito, pk=pk, municipio_id=request.user.municipio_id)
    lotacao = minha_lotacao(request.user)
    if lotacao is None or item.profissional_id != lotacao.profissional_id:
        return negar(request, "item de outro profissional")
    if item.dispensacoes.exists():
        messages.error(request, "Este item já foi entregue e não pode ser cancelado.")
    else:
        item.cancelado = True
        item.save(update_fields=["cancelado", "atualizado_em"])
        registrar(request, "cancelou_prescricao", item.pessoa, detalhe=f"item {item.pk}")
        messages.success(request, "Item cancelado.")
    return redirect("farm_prescrever", pk=item.pessoa_id)


@com_permissao("farmacia.dispensar")
def dispensacao(request):
    """Fila da unidade. A busca por nome, CPF ou CNS acha prescrições de outras unidades."""
    local = unidade(request.user)
    if local is None:
        return negar(request, "escolha uma unidade")
    municipio = request.user.municipio_id
    busca = BuscaForm()
    consulta = ItemPrescrito.objects.filter(municipio_id=municipio, estabelecimento=local)
    achados = None
    if request.method == "POST" and request.POST.get("acao") == "buscar":
        busca = BuscaForm(request.POST)
        if busca.is_valid():
            pessoas = _buscar(Pessoa.objects.filter(municipio_id=municipio), busca.cleaned_data["q"], municipio)[:10]
            achados = [p.pk for p in pessoas]
            consulta = ItemPrescrito.objects.filter(municipio_id=municipio, pessoa_id__in=achados)
            registrar(request, "buscou_prescricao", detalhe=f"resultados={len(achados)}")
    insumos = list(Insumo.objects.filter(municipio_id=municipio, categoria="medicamento", ativo=True))
    estoque = {i.pk: regras.disponivel(local.pk, i.pk) for i in insumos}
    fila = {}
    for item in reversed(regras.a_entregar(consulta)):
        item.estoque = estoque.get(item.insumo_id)
        item.sugerido = min(item.falta, item.estoque) if item.estoque is not None else item.falta
        fila.setdefault(item.pessoa, []).append(item)
    if fila:
        registrar(request, "viu_prescricoes", detalhe=f"cidadaos={len(fila)}")
    hoje = timezone.localdate()
    return render(
        request,
        "farmacia/dispensacao.html",
        {
            "unidade": local,
            "busca": busca,
            "buscou": achados is not None,
            "fila": fila.items(),
            "insumos": [(i, estoque[i.pk]) for i in insumos],
            "esperando": len(fila),
            "entregas": Dispensacao.objects.filter(
                municipio_id=municipio, movimento__estabelecimento=local, criado_em__date=hoje
            ).count(),
            "faltando": sum(estoque[i.pk] < i.estoque_minimo for i in insumos),
        },
    )


@com_permissao("farmacia.dispensar")
@require_POST
def entregar(request, pk):
    local = unidade(request.user)
    if local is None:
        return negar(request, "escolha uma unidade")
    municipio = request.user.municipio_id
    item = get_object_or_404(ItemPrescrito, pk=pk, municipio_id=municipio)
    insumo = item.insumo
    escolhido = request.POST.get("insumo", "")
    if insumo is None and escolhido.isdigit():
        insumo = Insumo.objects.filter(pk=escolhido, municipio_id=municipio, categoria="medicamento").first()
    quantidade = request.POST.get("quantidade", "")
    if insumo is None or not quantidade.isdigit() or int(quantidade) < 1:
        messages.error(request, "Escolha o item do estoque e informe a quantidade.")
        return redirect("farm_dispensacao")
    try:
        regras.dispensar(item, local, insumo, int(quantidade), request.user)
    except (regras.SemSaldo, ValueError) as erro:
        messages.error(request, str(erro))
    else:
        registrar(request, "dispensou", item.pessoa, detalhe=f"item {item.pk} quantidade {quantidade}")
        messages.success(request, "Entrega registrada e estoque atualizado.")
    return redirect("farm_dispensacao")


def _caf(usuario):
    local = unidade(usuario)
    return local if local and local.tipo == "caf" else None


def _rede(municipio):
    """Itens abaixo do mínimo e lotes vencidos ou a vencer, em todas as unidades."""
    baixos, validade = [], []
    limite = timezone.localdate() + timedelta(days=ALERTA_VALIDADE_DIAS)
    pares = (
        Movimento.objects.filter(municipio_id=municipio).order_by().values_list("estabelecimento_id", "insumo_id")
    ).distinct()
    unidades = {u.pk: u for u in Estabelecimento.objects.filter(municipio_id=municipio)}
    insumos = {i.pk: i for i in Insumo.objects.filter(municipio_id=municipio, ativo=True)}
    for estab_id, insumo_id in pares:
        insumo = insumos.get(insumo_id)
        if insumo is None:
            continue
        atual = saldo(Movimento.objects.filter(estabelecimento_id=estab_id, insumo_id=insumo_id))
        if atual < insumo.estoque_minimo:
            baixos.append({"unidade": unidades[estab_id], "insumo": insumo, "saldo": atual})
        for lote in regras.lotes(estab_id, insumo_id):
            if lote["validade"] and lote["validade"] <= limite:
                validade.append(lote | {"unidade": unidades[estab_id], "insumo": insumo})
    baixos.sort(key=lambda x: (x["unidade"].nome, x["insumo"].nome))
    validade.sort(key=lambda x: x["validade"])
    return baixos, validade


@com_permissao("caf.ver")
def caf(request):
    municipio = request.user.municipio_id
    local = _caf(request.user)
    distribui = local is not None and pode(request.user, "caf.distribuir")
    envio = None
    if distribui:
        envio = forms.EnvioForm(request.POST if request.method == "POST" else None, caf=local)
        if request.method == "POST" and envio.is_valid():
            d = envio.cleaned_data
            try:
                _transferir(request, local, d["destino"], d["insumo"], d["quantidade"])
            except regras.SemSaldo as erro:
                envio.add_error("quantidade", str(erro))
            else:
                messages.success(request, "Envio registrado na CAF e na unidade.")
                return redirect("farm_caf")
    pedidos = Pedido.objects.filter(municipio_id=municipio).select_related("estabelecimento", "insumo")
    pendentes = list(pedidos.filter(situacao="pendente").order_by("criado_em"))
    central = Estabelecimento.objects.filter(municipio_id=municipio, tipo="caf", ativo=True).first()
    for p in pendentes:
        p.na_caf = regras.disponivel(central.pk, p.insumo_id) if central else 0
        p.sugerido = min(p.quantidade, p.na_caf)
    baixos, validade = _rede(municipio)
    return render(
        request,
        "farmacia/caf.html",
        {
            "central": central,
            "distribui": distribui,
            "envio": envio,
            "pendentes": pendentes,
            "atendidos": pedidos.exclude(situacao="pendente")[:10],
            "baixos": baixos,
            "validade": validade,
            "vencidos": sum(x["vencido"] for x in validade),
        },
    )


@transaction.atomic
def _transferir(request, origem, destino, insumo, quantidade):
    saidas = regras.retirar(
        origem, insumo, quantidade, Movimento.Tipo.ENVIO, request.user, f"para {destino.nome}"[:200]
    )
    for m in saidas:
        Movimento.objects.create(
            municipio_id=m.municipio_id,
            estabelecimento=destino,
            insumo=insumo,
            tipo=Movimento.Tipo.RECEBIMENTO,
            quantidade=m.quantidade,
            lote=m.lote,
            validade=m.validade,
            observacao=f"enviado por {origem.nome}"[:200],
            usuario_login=request.user.username,
        )
    registrar(request, "distribuiu_item", saidas[0], detalhe=f"{quantidade} para unidade {destino.pk}")


@com_permissao("caf.distribuir")
@require_POST
def atender_pedido(request, pk):
    local = _caf(request.user)
    if local is None:
        return negar(request, "só na CAF")
    with transaction.atomic():
        pedido = get_object_or_404(
            Pedido.objects.select_for_update(), pk=pk, municipio_id=request.user.municipio_id, situacao="pendente"
        )
        quantidade = request.POST.get("quantidade", "")
        if request.POST.get("acao") == "recusar":
            pedido.situacao = "recusado"
        elif not quantidade.isdigit() or not 0 < int(quantidade) <= pedido.quantidade:
            messages.error(request, f"Informe de 1 a {pedido.quantidade}.")
            return redirect("farm_caf")
        else:
            try:
                _transferir(request, local, pedido.estabelecimento, pedido.insumo, int(quantidade))
            except regras.SemSaldo as erro:
                messages.error(request, str(erro))
                return redirect("farm_caf")
            pedido.enviado = int(quantidade)
            pedido.situacao = "atendido" if pedido.enviado == pedido.quantidade else "parcial"
        pedido.atendido_por, pedido.atendido_em = request.user.username, timezone.now()
        pedido.save()
    registrar(request, "respondeu_pedido", pedido, detalhe=pedido.situacao)
    messages.success(request, "Pedido respondido.")
    return redirect("farm_caf")


@com_permissao("farmacia.pedir")
@require_POST
def pedir(request):
    """Um toque: pede o que está abaixo do mínimo até o dobro do mínimo. Ou um item escolhido."""
    local = unidade(request.user)
    if local is None or local.tipo == "caf":
        return negar(request, "pedido é feito pela unidade")
    municipio = request.user.municipio_id
    abertos = set(Pedido.objects.filter(estabelecimento=local, situacao="pendente").values_list("insumo_id", flat=True))
    ativos = Insumo.objects.filter(municipio_id=municipio, ativo=True)
    escolhido, quantidade = request.POST.get("insumo", ""), request.POST.get("quantidade", "")
    if escolhido:
        insumo = ativos.filter(pk=escolhido).first() if escolhido.isdigit() else None
        itens = [(insumo, int(quantidade))] if insumo and quantidade.isdigit() and int(quantidade) else []
    else:
        itens = []
        for insumo in ativos.filter(estoque_minimo__gt=0):
            atual = saldo(Movimento.objects.filter(estabelecimento=local, insumo=insumo))
            if atual < insumo.estoque_minimo:
                itens.append((insumo, insumo.estoque_minimo * 2 - atual))
    criados = 0
    for insumo, n in itens:
        if insumo.pk in abertos:
            continue
        novo = Pedido.objects.create(
            municipio_id=municipio,
            estabelecimento=local,
            insumo=insumo,
            quantidade=n,
            pedido_por=request.user.username,
        )
        registrar(request, "pediu_item", novo)
        criados += 1
    if criados:
        messages.success(request, f"{criados} pedido(s) enviado(s) à CAF.")
    else:
        messages.info(request, "Nada novo a pedir. Confira se já há pedido aguardando.")
    return redirect(f"/estoque/?unidade={local.pk}")

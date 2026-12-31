from datetime import timedelta

from django.contrib import messages
from django.db.models import Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from aps.regras import unidade as local
from farmacia.models import Pedido
from nucleo.acesso import estabelecimentos_permitidos, pode
from nucleo.auditoria import registrar
from nucleo.decoradores import com_permissao, negar
from nucleo.models import Estabelecimento

from . import forms, indicadores, regras
from .models import Capacidade, Insumo, Movimento, saldo


def _unidades(usuario, permissao, tipos=None):
    consulta = Estabelecimento.objects.filter(municipio_id=usuario.municipio_id, ativo=True)
    permitidas = estabelecimentos_permitidos(usuario, permissao)
    if permitidas is not None:
        consulta = consulta.filter(pk__in=permitidas)
    return consulta.filter(tipo__in=tipos) if tipos else consulta


@com_permissao("gestao.ver")
def painel(request, area):
    if area not in regras.areas_visiveis(request.user):
        return negar(request, request.path)
    titulo, tipos = regras.AREAS[area]
    edita = estabelecimentos_permitidos(request.user, "capacidade.editar")
    quadros = []
    for unidade in _unidades(request.user, "gestao.ver", tipos):
        quadro = indicadores.montar(area, unidade)
        quadro["edita"] = pode(request.user, "capacidade.editar") and (edita is None or unidade.pk in edita)
        quadros.append(quadro)
    return render(request, "gestao/painel.html", {"titulo": titulo, "quadros": quadros, "dias": indicadores.DIAS})


@com_permissao("capacidade.editar")
def capacidade(request, pk):
    unidade = get_object_or_404(_unidades(request.user, "capacidade.editar"), pk=pk)
    item = Capacidade.objects.filter(estabelecimento=unidade).first() or Capacidade(
        municipio_id=request.user.municipio_id, estabelecimento=unidade
    )
    form = forms.CapacidadeForm(request.POST or None, instance=item)
    if request.method == "POST" and form.is_valid():
        registrar(request, "editou_capacidade", form.save())
        messages.success(request, "Capacidade salva.")
        area = next((a for a, (_, tipos) in regras.AREAS.items() if unidade.tipo in tipos), None)
        return redirect("gestao_painel", area=area) if area else redirect("inicio")
    return render(request, "nucleo/formulario.html", {"form": form, "titulo": f"Capacidade: {unidade.nome}"})


@com_permissao("insumo.ver")
def estoque(request):
    unidades = list(_unidades(request.user, "insumo.ver"))
    if not unidades:
        raise Http404
    escolhida = request.GET.get("unidade")
    unidade = next((u for u in unidades if str(u.pk) == escolhida), unidades[0])
    movimenta = pode(request.user, "insumo.movimentar")
    if movimenta:
        permitidas = estabelecimentos_permitidos(request.user, "insumo.movimentar")
        movimenta = permitidas is None or unidade.pk in permitidas
    edita = pode(request.user, "insumo.editar")
    acao = request.POST.get("acao") if request.method == "POST" else None
    if (acao == "item" and not edita) or (acao == "movimento" and not movimenta):
        return negar(request, request.path)
    item = forms.InsumoForm(
        request.POST if acao == "item" else None, municipio_id=request.user.municipio_id, prefix="item"
    )
    movimento = forms.MovimentoForm(request.POST if acao == "movimento" else None, unidade=unidade)
    voltar = f"{request.path}?unidade={unidade.pk}"
    if acao == "item" and item.is_valid():
        item.instance.municipio_id = request.user.municipio_id
        registrar(request, "criou_insumo", item.save())
        messages.success(request, "Item cadastrado.")
        return redirect(voltar)
    if acao == "movimento" and movimento.is_valid():
        novo = movimento.save(commit=False)
        novo.municipio_id, novo.estabelecimento = request.user.municipio_id, unidade
        novo.usuario_login = request.user.username
        novo.save()
        registrar(request, "lancou_estoque", novo, detalhe=f"{novo.tipo} {novo.quantidade}")
        messages.success(request, "Lançamento salvo.")
        return redirect(voltar)
    movimentos = Movimento.objects.filter(municipio_id=request.user.municipio_id, estabelecimento=unidade)
    consumo = dict(
        movimentos.filter(tipo="consumo", criado_em__gte=timezone.now() - timedelta(days=30))
        .order_by()
        .values_list("insumo_id")
        .annotate(n=Sum("quantidade"))
    )
    linhas = []
    for insumo in Insumo.objects.filter(municipio_id=request.user.municipio_id, ativo=True):
        atual = saldo(movimentos.filter(insumo=insumo))
        linhas.append(
            {"i": insumo, "saldo": atual, "consumo": consumo.get(insumo.pk, 0), "baixo": atual < insumo.estoque_minimo}
        )
    return render(
        request,
        "gestao/estoque.html",
        {
            "unidades": unidades,
            "unidade": unidade,
            "linhas": linhas,
            "baixos": sum(x["baixo"] for x in linhas),
            "item": item if edita else None,
            "movimento": movimento if movimenta else None,
            "ultimos": movimentos.select_related("insumo")[:20],
            # Pedido à CAF só pela unidade em que a pessoa está trabalhando.
            "pede": pode(request.user, "farmacia.pedir") and unidade == local(request.user) and unidade.tipo != "caf",
            "pedidos": Pedido.objects.filter(estabelecimento=unidade).select_related("insumo")[:10],
        },
    )

import csv
import secrets
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import login
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_GET

from nucleo import models, seguranca
from nucleo.acesso import estabelecimentos_permitidos, exige_segundo_fator
from nucleo.auditoria import registrar
from nucleo.cripto import indice
from nucleo.decoradores import com_permissao, conectado
from nucleo.tenant import definir_municipio
from nucleo.validadores import so_digitos

from . import centralizadores, govbr, ia, relatorio, rnds
from .http import Falha


def _contas_do_cpf(cpf):
    """Contas ligadas a um profissional com este CPF, em qualquer município da instalação."""
    contas = []
    for municipio in models.Municipio.objects.all():
        definir_municipio(municipio.pk)
        profissionais = models.Profissional.objects.filter(
            municipio=municipio, cpf_indice=indice(cpf, municipio.pk, "cpf"), ativo=True
        ).values_list("pk", flat=True)
        contas += models.Usuario.objects.filter(
            municipio=municipio, profissional_id_ref__in=list(profissionais), is_active=True
        )
    return contas


@require_GET
def govbr_entrar(request):
    if not govbr.ligado():
        raise Http404
    return redirect(govbr.iniciar(request.session))


@require_GET
def govbr_retorno(request):
    if not govbr.ligado():
        raise Http404
    pedido = request.session.pop("govbr", None)
    codigo = request.GET.get("code", "")
    estado = request.GET.get("state", "")
    if not (pedido and codigo and secrets.compare_digest(estado.encode(), pedido["state"].encode())):
        messages.error(request, "A entrada pelo gov.br expirou ou foi cancelada. Tente de novo.")
        return redirect("entrar")
    try:
        cpf = so_digitos(govbr.concluir(pedido, codigo))
    except Falha as falha:
        messages.error(request, str(falha))
        return redirect("entrar")
    contas = _contas_do_cpf(cpf) if len(cpf) == 11 else []
    if len(contas) != 1 or seguranca.esta_bloqueado(contas[0]):
        definir_municipio(None)
        messages.error(request, "Não há uma conta liberada para este acesso. Procure a equipe de TI.")
        return redirect("entrar")
    conta = contas[0]
    definir_municipio(conta.municipio_id)
    login(request, conta, backend="django.contrib.auth.backends.ModelBackend")
    registrar(request, "entrou_govbr")
    return redirect("segundo_fator" if exige_segundo_fator(conta) else "inicio")


@com_permissao("pessoa.editar")
def cadsus(request):
    achado, existente = None, None
    if request.method == "POST" and request.POST.get("acao") == "usar":
        dados = request.session.pop("cadsus_achado", None)
        if dados:
            request.session["cadsus"] = dados
            return redirect("pessoa_nova")
    elif request.method == "POST":
        documento = so_digitos(request.POST.get("documento", ""))
        if len(documento) not in (11, 15):
            messages.error(request, "Digite um CPF (11 números) ou Cartão SUS (15 números).")
        else:
            municipio = request.user.municipio_id
            tipo = "cpf" if len(documento) == 11 else "cns"
            existente = models.Pessoa.objects.filter(
                municipio_id=municipio, **{f"{tipo}_indice": indice(documento, municipio, tipo)}
            ).first()
            profissional = models.Profissional.objects.filter(
                municipio_id=municipio, pk=request.user.profissional_id_ref
            ).first()
            if not existente and rnds.ligado():
                try:
                    achado = rnds.consultar_cidadao(documento, profissional.cns if profissional else "")
                    registrar(request, "consultou_cadsus", detalhe=f"achou={bool(achado)}")
                    if achado:
                        request.session["cadsus_achado"] = achado
                    else:
                        messages.error(request, "Ninguém encontrado com este documento.")
                except Falha as falha:
                    registrar(request, "consultou_cadsus", detalhe="falhou")
                    messages.error(request, str(falha))
    contexto = {"achado": achado, "existente": existente, "pendencias": rnds.pendencias()}
    return render(request, "integracoes/cadsus.html", contexto)


@com_permissao("integracao.ver")
def integracoes(request):
    if request.method == "POST":
        alvo = request.POST.get("testar")
        if alvo == "rnds" and rnds.ligado():
            try:
                rnds.token()
                messages.success(request, "A RNDS aceitou o certificado. Nenhum dado foi enviado.")
            except Falha as falha:
                messages.error(request, str(falha))
        else:
            destino = next((d for d in centralizadores.destinos(request.user.municipio_id) if d["chave"] == alvo), None)
            if destino and destino["endereco"]:
                certo, texto = centralizadores.testar(destino["endereco"])
                (messages.success if certo else messages.error)(request, texto)
        registrar(request, "testou_integracao", detalhe=f"alvo: {alvo}"[:100])
        return redirect("integracoes")
    return render(
        request,
        "integracoes/painel.html",
        {
            "govbr": govbr.ligado(),
            "rnds_pendencias": rnds.pendencias(),
            "destinos": centralizadores.destinos(request.user.municipio_id),
            "ia_ligado": ia.ligado(),
        },
    )


def _data(texto, padrao):
    try:
        return parse_date(texto or "") or padrao
    except ValueError:
        return padrao


@com_permissao("painel.ver")
def relatorios(request):
    hoje = timezone.localdate()
    fim = _data(request.GET.get("fim"), hoje)
    inicio = _data(request.GET.get("inicio"), fim - timedelta(days=29))
    unidades = estabelecimentos_permitidos(request.user, "painel.ver")
    dados = relatorio.montar(request.user.municipio_id, inicio, fim, unidades)
    if request.GET.get("formato") == "csv":
        resposta = HttpResponse(content_type="text/csv; charset=utf-8")
        resposta["Content-Disposition"] = f'attachment; filename="relatorio_{inicio}_{fim}.csv"'
        resposta.write("\ufeff")
        escritor = csv.writer(resposta, delimiter=";")
        escritor.writerow(["Quadro", "Item", "Quantidade", "Percentual"])
        for titulo, linhas in dados["quadros"]:
            escritor.writerows([titulo, *linha] for linha in linhas)
        registrar(request, "exportou_relatorio", detalhe=f"{inicio} a {fim}")
        return resposta
    return render(request, "integracoes/relatorios.html", {"inicio": inicio, "fim": fim, **dados})


@conectado
def assistente(request):
    pergunta, resposta = "", ""
    if request.method == "POST" and ia.ligado():
        pergunta = request.POST.get("pergunta", "").strip()[:1000]
        if pergunta:
            try:
                resposta = ia.perguntar(pergunta)
                # A trilha guarda o uso, não o texto.
                registrar(request, "usou_assistente")
            except Falha as falha:
                messages.error(request, str(falha))
    return render(
        request, "integracoes/assistente.html", {"ligado": ia.ligado(), "pergunta": pergunta, "resposta": resposta}
    )

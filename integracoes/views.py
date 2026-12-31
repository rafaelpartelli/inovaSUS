import csv
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_GET

from gestao.models import Movimento
from nucleo import models, seguranca
from nucleo.acesso import estabelecimentos_permitidos, exige_segundo_fator
from nucleo.auditoria import registrar
from nucleo.cripto import indice
from nucleo.decoradores import com_permissao, conectado
from nucleo.tenant import definir_municipio
from nucleo.validadores import so_digitos

from . import centralizadores, certificado, cnes, config, forms, govbr, ia, pgp, relatorio, rnds, verificacao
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
    cfg = config.da_entrada()
    if request.user.is_authenticated or not govbr.ligado(cfg):
        raise Http404
    return redirect(govbr.iniciar(cfg, request.session))


@require_GET
def govbr_retorno(request):
    cfg = config.da_entrada()
    if request.user.is_authenticated or not govbr.ligado(cfg):
        raise Http404
    pedido = request.session.pop("govbr", None)
    codigo = request.GET.get("code", "")
    estado = request.GET.get("state", "")
    if not (pedido and codigo and secrets.compare_digest(estado.encode(), pedido["state"].encode())):
        messages.error(request, "A entrada pelo gov.br expirou ou foi cancelada. Tente de novo.")
        return redirect("entrar")
    try:
        cpf = so_digitos(govbr.concluir(cfg, pedido, codigo))
    except Falha as falha:
        messages.error(request, str(falha))
        return redirect("entrar")
    contas = _contas_do_cpf(cpf) if len(cpf) == 11 else []
    if len(contas) != 1 or seguranca.esta_bloqueado(contas[0]):
        definir_municipio(None)
        messages.error(request, "Não há uma conta liberada para este acesso. Procure o Administrador.")
        return redirect("entrar")
    conta = contas[0]
    definir_municipio(conta.municipio_id)
    login(request, conta, backend="django.contrib.auth.backends.ModelBackend")
    request.session["govbr_saida"] = request.build_absolute_uri("/entrar/")
    registrar(request, "entrou_govbr")
    return redirect("segundo_fator" if exige_segundo_fator(conta) else "inicio")


@com_permissao("pessoa.editar")
def cadsus(request):
    achado, existente = None, None
    cfg = config.carregar(request.user.municipio_id)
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
            if not existente and rnds.ligado(cfg):
                try:
                    achado = rnds.consultar_cidadao(cfg, documento, profissional.cns if profissional else "")
                    registrar(request, "consultou_cadsus", detalhe=f"achou={bool(achado)}")
                    if achado:
                        request.session["cadsus_achado"] = achado
                    else:
                        messages.error(request, "Ninguém encontrado com este documento.")
                except Falha as falha:
                    registrar(request, "consultou_cadsus", detalhe="falhou")
                    messages.error(request, str(falha))
    contexto = {"achado": achado, "existente": existente, "pendencias": rnds.pendencias(cfg)}
    return render(request, "integracoes/cadsus.html", contexto)


def _resumo_ia(cfg):
    servico, _, modelo = ia.destino(cfg)
    if not servico:
        return None
    return {"nome": ia.SERVICOS[servico][0], "modelo": modelo, "saida": ia.saida(cfg), "chave": bool(cfg.IA_CHAVE)}


def _inicial_ia(cfg):
    """O modelo fica em branco: trocar de serviço não pode carregar o modelo do anterior."""
    servico, url, _ = ia.destino(cfg)
    return {"IA_SERVICO": servico, "IA_URL": url if servico in ("ollama", "compativel") else ""}


def _testar(request, cfg, alvo):
    """Só abre conexão ou autentica. Nenhum dado de cidadão é enviado."""
    if alvo == "rnds" and rnds.ligado(cfg):
        try:
            rnds.token(cfg)
            messages.success(request, "A RNDS aceitou o certificado. Nenhum dado foi enviado.")
        except Falha as falha:
            messages.error(request, str(falha))
    elif alvo == "ia" and ia.ligado(cfg):
        try:
            ia.perguntar(cfg, "Responda apenas: pronto.")
            messages.success(request, "O assistente respondeu.")
        except Falha as falha:
            messages.error(request, f"Assistente: {falha}")
    else:
        destino = next((d for d in centralizadores.destinos(cfg) if d["chave"] == alvo), None)
        if destino and destino["endereco"]:
            certo, texto = centralizadores.testar(destino["endereco"])
            (messages.success if certo else messages.error)(request, f"{destino['nome']}: {texto}")


@com_permissao("integracao.ver")
def integracoes(request):
    cfg = config.carregar(request.user.municipio_id)
    if request.method == "POST":
        alvo = request.POST.get("testar", "")
        _testar(request, cfg, alvo)
        registrar(request, "testou_integracao", detalhe=f"alvo: {alvo}"[:100])
        return redirect("integracoes")
    return render(
        request,
        "integracoes/painel.html",
        {
            "govbr": govbr.ligado(cfg),
            "rnds_pendencias": rnds.pendencias(cfg),
            "destinos": centralizadores.destinos(cfg),
            "ia_ligado": ia.ligado(cfg),
        },
    )


@com_permissao("configuracao.editar")
def configuracao(request):
    municipio = models.Municipio.objects.get(pk=request.user.municipio_id)
    cfg = config.carregar(municipio.pk)
    retorno = request.build_absolute_uri("/entrar/govbr/retorno/")
    formularios = {
        "govbr": forms.GovbrForm(prefix="govbr", initial={"GOVBR_AMBIENTE": cfg.GOVBR_AMBIENTE}),
        "rnds": forms.RndsForm(
            prefix="rnds", initial={c: getattr(cfg, c) for c in ("RNDS_AMBIENTE", "RNDS_CNS", "RNDS_SOLICITANTE")}
        ),
        "centralizadores": forms.CentralizadoresForm(
            prefix="centralizadores",
            initial={c: getattr(cfg, c) for c in ("CENTRALIZADOR_NACIONAL", "CENTRALIZADOR_ESTADUAL")},
        ),
        "ia": forms.IaForm(prefix="ia", initial=_inicial_ia(cfg)),
    }
    pgp_form, credencial_form, anexo_aberto = forms.PgpForm(prefix="pgp"), forms.CredencialForm(prefix="cred"), ""
    if request.method == "GET" and request.GET.get("baixar") == "chave" and cfg.GOVBR_PGP_PUBLICA:
        resposta = HttpResponse(cfg.GOVBR_PGP_PUBLICA, content_type="application/pgp-keys")
        resposta["Content-Disposition"] = 'attachment; filename="chave-publica-govbr.asc"'
        return resposta
    if request.method == "POST":
        passo = request.POST.get("passo", "")
        if passo == "pgp":
            pgp_form = forms.PgpForm(request.POST, prefix="pgp")
            if pgp_form.is_valid():
                d = pgp_form.cleaned_data
                if cfg.GOVBR_PGP_PRIVADA and not d["substituir"]:
                    messages.error(request, "Já existe uma chave. Marque a opção de substituir para gerar outra.")
                else:
                    try:
                        publica, privada = pgp.gerar(d["nome"], d["email"])
                        config.salvar(municipio.pk, {"GOVBR_PGP_PUBLICA": publica, "GOVBR_PGP_PRIVADA": privada})
                        registrar(request, "gerou_chave_govbr")
                        messages.success(request, "Chave gerada. Baixe o arquivo .asc e anexe ao pedido.")
                        return redirect("configuracao")
                    except Falha as falha:
                        messages.error(request, str(falha))
        if passo == "credencial":
            credencial_form = forms.CredencialForm(request.POST, request.FILES, prefix="cred")
            if not cfg.GOVBR_PGP_PRIVADA:
                messages.error(request, "Gere primeiro a chave neste sistema.")
            elif credencial_form.is_valid():
                try:
                    texto = pgp.abrir(cfg.GOVBR_PGP_PRIVADA, credencial_form.cleaned_data["anexo"].read())
                    achados = pgp.credencial(texto)
                    if len(achados) == 2:
                        achados["GOVBR_RETORNO"] = retorno
                        mudou = config.salvar(municipio.pk, achados)
                        registrar(request, "alterou_configuracao", detalhe=", ".join(mudou)[:300])
                        messages.success(request, "Client ID e segredo lidos e gravados. Escolha o ambiente e teste.")
                        return redirect("configuracao")
                    # Formato não reconhecido: mostra uma vez ao TI, que copia para o formulário.
                    registrar(request, "abriu_credencial_govbr")
                    anexo_aberto = texto[:2000]
                except Falha as falha:
                    messages.error(request, str(falha))
        if passo == "testar":
            for alvo in ("rnds", "nacional", "estadual", "ia"):
                _testar(request, cfg, alvo)
            registrar(request, "testou_integracao", detalhe="alvo: todos")
            return redirect("configuracao")
        if passo in formularios:
            classe = type(formularios[passo])
            extra = {"atual": cfg} if passo == "ia" else {}
            form = classe(request.POST, request.FILES, prefix=passo, **extra)
            formularios[passo] = form
            if form.is_valid():
                novos = form.valores()
                if passo == "govbr":
                    novos["GOVBR_RETORNO"] = retorno
                if passo == "rnds":
                    # A sigla do estado vem do cadastro do município.
                    novos["RNDS_UF"] = municipio.uf.lower()
                mudou = config.salvar(municipio.pk, novos)
                if mudou:
                    # A trilha guarda o nome do que mudou, nunca o valor.
                    registrar(request, "alterou_configuracao", detalhe=", ".join(mudou)[:300])
                messages.success(request, "Configuração salva.")
                return redirect("configuracao")
    saida_govbr = request.build_absolute_uri("/entrar/")
    passos = verificacao.passos(municipio.pk, cfg)
    feitos = sum(p["feito"] for p in passos)
    return render(
        request,
        "integracoes/configuracao.html",
        {
            "passos": passos,
            "pgp_form": pgp_form,
            "credencial_form": credencial_form,
            "anexo_aberto": anexo_aberto,
            "tem_chave": bool(config.carregar(municipio.pk).GOVBR_PGP_PUBLICA),
            "dominio_oficial": request.get_host().split(":")[0].endswith(".gov.br"),
            "sem_https": settings.SEM_HTTPS,
            "saida_govbr": saida_govbr,
            "ia_atual": _resumo_ia(cfg),
            "percentual": round(100 * feitos / len(passos)),
            "formularios": formularios,
            "retorno": retorno,
            "certificado": certificado.resumo(cfg.RNDS_CERT_PEM),
            "segredo_salvo": bool(cfg.GOVBR_SEGREDO),
        },
    )


class _SoConferir(Exception):
    pass


def _importar(municipio, dados, encerrar, gravar):
    """Na conferência faz a importação inteira e desfaz: os números mostrados são os reais."""
    try:
        with transaction.atomic():
            resultado = cnes.aplicar(municipio, dados, encerrar)
            if not gravar:
                raise _SoConferir
    except _SoConferir:
        pass
    return resultado


@com_permissao("configuracao.editar")
def cnes_importar(request):
    municipio = models.Municipio.objects.get(pk=request.user.municipio_id)
    # Sem HTTPS, CPF de profissionais só pode trafegar dentro da própria máquina.
    local = request.get_host().split(":")[0] in ("localhost", "127.0.0.1", "testserver")
    liberado = not settings.SEM_HTTPS or local
    contexto = {"liberado": liberado, "form": forms.CnesForm()}
    if request.method == "POST" and liberado:
        passo = request.POST.get("passo")
        try:
            if passo == "conferir":
                form = contexto["form"] = forms.CnesForm(request.POST, request.FILES)
                if form.is_valid():
                    dados = cnes.ler(form.cleaned_data["arquivo"].read())
                    encerrar = form.cleaned_data["encerrar"]
                    contexto["previa"] = _importar(municipio, dados, encerrar, gravar=False)
                    contexto["data"] = dados["data"]
                    # Fica cifrado até a confirmação e é apagado em seguida.
                    config.salvar(municipio.pk, {"CNES_PENDENTE": {"dados": dados, "encerrar": encerrar}})
            elif passo in ("gravar", "descartar"):
                pendente = config.salvos(municipio.pk).get("CNES_PENDENTE")
                if passo == "gravar" and pendente:
                    n, _ = _importar(municipio, pendente["dados"], pendente["encerrar"], gravar=True)
                    registrar(request, "importou_cnes", detalhe=", ".join(f"{k}={v}" for k, v in n.items() if v)[:300])
                    messages.success(request, "CNES importado. Agora crie os usuários em Usuários e perfis.")
                config.salvar(municipio.pk, {"CNES_PENDENTE": None})
                return redirect("cnes_importar")
        except ValueError as erro:
            messages.error(request, str(erro))
    return render(request, "integracoes/cnes.html", contexto)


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
    area = request.GET.get("area")
    area = area if area in relatorio.AREAS else "aps"
    municipio = request.user.municipio_id
    dados = relatorio.AREAS[area][2](municipio, inicio, fim, unidades)
    formato = request.GET.get("formato")
    if formato in ("csv", "movimentos"):
        resposta = HttpResponse(content_type="text/csv; charset=utf-8")
        nome = "movimentos" if formato == "movimentos" else f"relatorio_{area}"
        resposta["Content-Disposition"] = f'attachment; filename="{nome}_{inicio}_{fim}.csv"'
        resposta.write("\ufeff")
        escritor = csv.writer(resposta, delimiter=";")
        if formato == "movimentos":
            _planilha_movimentos(escritor, municipio, inicio, fim, unidades)
        else:
            escritor.writerow(["Indicador", "Resultado %", "Parte", "Total", "Meta %", "Situação", "Fórmula", "Fonte"])
            for m in dados["metas"]:
                situacao = {True: "Atingida", False: "Fora da meta", None: "Sem dados"}[m["atingiu"]]
                valor = "" if m["valor"] is None else m["valor"]
                meta = f"{'até ' if m['menor'] else ''}{m['meta']}"
                escritor.writerow([m["nome"], valor, m["parte"], m["total"], meta, situacao, m["formula"], m["fonte"]])
            escritor.writerow([])
            escritor.writerow(["Quadro", "Item", "Quantidade", "Percentual"])
            for titulo, linhas in dados["tabelas"]:
                escritor.writerows([titulo, *linha] for linha in linhas)
        registrar(request, "exportou_relatorio", detalhe=f"{nome} {inicio} a {fim}")
        return resposta
    atingidas = sum(m["atingiu"] is True for m in dados["metas"])
    medidas = sum(m["atingiu"] is not None for m in dados["metas"])
    contexto = {
        "inicio": inicio,
        "fim": fim,
        "area": area,
        "areas": [(chave, rotulo, icone) for chave, (rotulo, icone, _) in relatorio.AREAS.items()],
        "atingidas": atingidas,
        "medidas": medidas,
        "percentual_atingidas": round(100 * atingidas / medidas) if medidas else None,
    }
    return render(request, "integracoes/relatorios.html", contexto | dados)


def _planilha_movimentos(escritor, municipio_id, inicio, fim, unidades):
    """Movimentação por unidade, sem dado de cidadão. Base para o BNAFAR; não é o leiaute oficial."""
    movimentos = Movimento.objects.filter(municipio_id=municipio_id, criado_em__date__range=(inicio, fim))
    if unidades is not None:
        movimentos = movimentos.filter(estabelecimento_id__in=unidades)
    escritor.writerow(["CNES", "Unidade", "Data", "Item", "Tipo", "Quantidade", "Lote", "Validade"])
    for m in movimentos.select_related("estabelecimento", "insumo").order_by("criado_em", "id"):
        escritor.writerow(
            [
                m.estabelecimento.cnes,
                _sem_formula(m.estabelecimento.nome),
                timezone.localdate(m.criado_em).isoformat(),
                _sem_formula(m.insumo.nome),
                m.get_tipo_display(),
                m.quantidade,
                _sem_formula(m.lote),
                m.validade.isoformat() if m.validade else "",
            ]
        )


def _sem_formula(texto):
    """Impede que a planilha execute um texto digitado como fórmula."""
    return f"'{texto}" if texto.startswith(("=", "+", "-", "@")) else texto


@conectado
def assistente(request):
    pergunta, resposta = "", ""
    cfg = config.carregar(request.user.municipio_id)
    if request.method == "POST" and ia.ligado(cfg):
        pergunta = request.POST.get("pergunta", "").strip()[:1000]
        if pergunta:
            try:
                resposta = ia.perguntar(cfg, pergunta)
                # A trilha guarda o uso, não o texto.
                registrar(request, "usou_assistente")
            except Falha as falha:
                messages.error(request, str(falha))
    contexto = {"ligado": ia.ligado(cfg), "externo": ia.saida(cfg), "pergunta": pergunta, "resposta": resposta}
    return render(request, "integracoes/assistente.html", contexto)

import base64
import json
from datetime import date, datetime, time, timedelta

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from documentos.regras import pode_classificar_risco, pode_prescrever
from farmacia.regras import prescrever_do_registro
from gestao.models import Insumo
from gestao.regras import baixar_vacina
from nucleo.acesso import pessoas_visiveis, pode
from nucleo.auditoria import registrar
from nucleo.decoradores import com_permissao, negar
from nucleo.forms import BuscaForm, JustificativaProntuarioForm
from nucleo.models import Pessoa
from nucleo.views import _buscar
from urgencia.regras import episodios

from . import codigos, forms, linhas, models, odonto, tabelas, vacinas
from .assistente import avisos
from .consumo import ConsumoForm, idade_em_meses
from .consumo import resumo as resumo_consumo
from .regras import minha_lotacao, profissionais_da_unidade, unidade, ve_prontuario


def _dia(request):
    try:
        return date.fromisoformat(request.GET.get("dia", ""))
    except ValueError:
        return timezone.localdate()


def _intervalo(dia):
    inicio = timezone.make_aware(datetime.combine(dia, time.min))
    return inicio, inicio + timedelta(days=1)


def na_unidade(permissao):
    """Exige a permissão e uma lotação com estabelecimento."""

    def decorar(view):
        @com_permissao(permissao)
        def dentro(request, *args, **kwargs):
            local = unidade(request.user)
            if local is None:
                return negar(request, "sem unidade")
            return view(request, local, *args, **kwargs)

        return dentro

    return decorar


def _da_unidade(modelo, request, local, pk):
    return get_object_or_404(
        modelo.objects.select_for_update(), pk=pk, municipio_id=request.user.municipio_id, estabelecimento=local
    )


def _colocar_na_lista(request, local, pessoa, **dados):
    try:
        with transaction.atomic():
            atendimento = models.Atendimento.objects.create(
                municipio_id=request.user.municipio_id, estabelecimento=local, pessoa=pessoa, **dados
            )
    except IntegrityError:
        messages.error(request, "Este cidadão já está na lista de atendimento.")
        return None
    registrar(request, "entrou_na_lista", atendimento)
    return atendimento


# Lista de atendimento


def _por_prioridade(linhas):
    """Em atendimento, depois quem aguarda por risco e chegada, depois os encerrados."""
    agora = timezone.now()
    for a in linhas:
        a.risco = a.escuta.risco if hasattr(a, "escuta") else ""
        a.espera = int((agora - a.chegada).total_seconds() // 60) if a.situacao in ("aguardando", "escutado") else None
    ordem = {"em_atendimento": 0, "aguardando": 1, "escutado": 1}
    return sorted(linhas, key=lambda a: (ordem.get(a.situacao, 2), a.risco or "5", a.chegada))


def _contagem(linhas):
    esperando = [a for a in linhas if a.espera is not None]
    return [
        ("Aguardando", len(esperando), "", "relogio"),
        ("Sem classificação", sum(1 for a in esperando if not a.risco), "", "triagem"),
        ("Risco alto", sum(1 for a in esperando if a.risco in ("1", "2")), "urgente", "alerta"),
        ("Finalizados", sum(1 for a in linhas if a.situacao == "finalizado"), "", "feito"),
    ]


@na_unidade("lista.ver")
def lista(request, local):
    dia = _dia(request)
    inicio, fim = _intervalo(dia)
    linhas = (
        models.Atendimento.objects.filter(
            municipio_id=request.user.municipio_id, estabelecimento=local, chegada__gte=inicio, chegada__lt=fim
        )
        .select_related("pessoa", "profissional", "escuta")
        .order_by("chegada")
    )
    linhas = _por_prioridade(list(linhas))
    busca, encontrados = BuscaForm(), None
    if request.method == "POST" and pode(request.user, "lista.editar"):
        busca = BuscaForm(request.POST)
        if busca.is_valid():
            visiveis = pessoas_visiveis(request.user)
            encontrados = list(_buscar(visiveis, busca.cleaned_data["q"], request.user.municipio_id)[:10])
            registrar(request, "buscou_cidadao", detalhe=f"resultados={len(encontrados)}")
    registrar(request, "leu_lista", detalhe=f"dia={dia.isoformat()}")
    return render(
        request,
        "aps/lista.html",
        {
            "linhas": linhas,
            "resumo": _contagem(linhas),
            "dia": dia,
            "busca": busca,
            "encontrados": encontrados,
            "servicos": models.Atendimento.Servico.choices,
            "pode_editar": pode(request.user, "lista.editar"),
            "pode_escutar": pode(request.user, "escuta.registrar"),
            "pode_atender": pode(request.user, "prontuario.registrar"),
            "pode_documento": pode(request.user, "documento.emitir"),
        },
    )


@na_unidade("lista.editar")
@require_POST
def adicionar(request, local):
    pessoa = get_object_or_404(pessoas_visiveis(request.user), pk=request.POST.get("pessoa") or 0)
    servico = request.POST.get("servico")
    if servico not in models.Atendimento.Servico.values:
        servico = models.Atendimento.Servico.DEMANDA
    _colocar_na_lista(request, local, pessoa, servico=servico)
    return redirect("aps_lista")


@na_unidade("lista.editar")
@require_POST
def retirar(request, local, pk, motivo):
    atendimento = _da_unidade(models.Atendimento, request, local, pk)
    if motivo not in ("nao_aguardou", "cancelado") or atendimento.situacao not in ("aguardando", "escutado"):
        messages.error(request, "Este atendimento não pode mais ser retirado da lista.")
    else:
        atendimento.situacao, atendimento.fim = motivo, timezone.now()
        atendimento.save(update_fields=["situacao", "fim", "atualizado_em"])
        registrar(request, motivo, atendimento)
    return redirect("aps_lista")


# Agenda


@na_unidade("agenda.ver")
def agenda(request, local):
    dia = _dia(request)
    inicio, fim = _intervalo(dia)
    linhas = models.Agendamento.objects.filter(
        municipio_id=request.user.municipio_id, estabelecimento=local, inicio__gte=inicio, inicio__lt=fim
    ).select_related("pessoa", "profissional")
    return render(
        request,
        "aps/agenda.html",
        {
            "linhas": linhas,
            "dia": dia,
            "hoje": timezone.localdate(),
            "pode_editar": pode(request.user, "agenda.editar"),
        },
    )


@na_unidade("agenda.editar")
def agendar(request, local, pessoa_pk):
    pessoa = get_object_or_404(pessoas_visiveis(request.user), pk=pessoa_pk)
    municipio = request.user.municipio_id
    form = forms.AgendarForm(request.POST or None, profissionais=profissionais_da_unidade(municipio, local))
    if request.method == "POST" and form.is_valid():
        marcado = models.Agendamento(municipio_id=municipio, estabelecimento=local, pessoa=pessoa, **form.cleaned_data)
        try:
            if marcado.inicio < timezone.now():
                raise ValidationError("Escolha um horário futuro.")
            marcado.validate_constraints()
            with transaction.atomic():
                marcado.save()
        except (ValidationError, IntegrityError) as erro:
            form.add_error(None, getattr(erro, "messages", ["Este horário acabou de ser ocupado."]))
        else:
            registrar(request, "agendou", marcado)
            messages.success(request, "Consulta agendada.")
            dia = timezone.localtime(marcado.inicio).date().isoformat()
            return redirect(f"/aps/agenda/?dia={dia}")
    return render(request, "nucleo/formulario.html", {"form": form, "titulo": f"Agendar {pessoa}"})


@na_unidade("agenda.editar")
@require_POST
def marcar(request, local, pk, acao):
    marcado = _da_unidade(models.Agendamento, request, local, pk)
    hoje = timezone.localtime(marcado.inicio).date() == timezone.localdate()
    if marcado.situacao != "agendado":
        messages.error(request, "Este agendamento já foi tratado.")
    elif acao == "chegou" and hoje and pode(request.user, "lista.editar"):
        if _colocar_na_lista(
            request,
            local,
            marcado.pessoa,
            profissional=marcado.profissional,
            agendamento=marcado,
            servico=models.Atendimento.Servico.CONSULTA,
        ):
            marcado.situacao = "presente"
    elif acao in ("faltou", "cancelado") and (acao == "cancelado" or marcado.inicio <= timezone.now()):
        marcado.situacao = acao
    else:
        messages.error(request, "Ação não permitida para este horário.")
    if marcado.situacao != "agendado":
        marcado.save(update_fields=["situacao", "atualizado_em"])
        registrar(request, f"agenda_{marcado.situacao}", marcado)
    return redirect(f"/aps/agenda/?dia={timezone.localtime(marcado.inicio).date().isoformat()}")


# Escuta inicial e atendimento


@na_unidade("escuta.registrar")
def escuta(request, local, pk):
    atendimento = _da_unidade(models.Atendimento, request, local, pk)
    lotacao = minha_lotacao(request.user)
    if lotacao is None:
        return negar(request, "sem vínculo profissional")
    if atendimento.situacao not in ("aguardando", "escutado"):
        messages.error(request, "A escuta inicial só é feita enquanto o cidadão aguarda.")
        return redirect("aps_lista")
    anterior = models.EscutaInicial.objects.filter(atendimento=atendimento).first()
    classifica = pode_classificar_risco(lotacao.cbo)
    if anterior and anterior.desfecho == "liberado" and not classifica:
        return negar(request, "só quem classifica risco altera esta triagem")
    form = forms.EscutaForm(
        request.POST or None, instance=anterior, municipio_id=request.user.municipio_id, classifica=classifica
    )
    if request.method == "POST" and form.is_valid():
        feita = form.save(commit=False)
        feita.atendimento, feita.profissional_id = atendimento, lotacao.profissional_id
        feita.save()
        if feita.desfecho == "liberado":
            atendimento.situacao, atendimento.fim = "finalizado", timezone.now()
            atendimento.profissional_id = lotacao.profissional_id
            atendimento.inicio_atendimento = atendimento.inicio_atendimento or atendimento.fim
        else:
            atendimento.situacao = "escutado"
        atendimento.save()
        registrar(request, "escuta_inicial", atendimento, detalhe=f"desfecho={feita.desfecho}")
        messages.success(request, "Triagem registrada.")
        if "consumo" in request.POST and atendimento.aberto:
            return redirect("aps_consumo", pk=pk)
        return redirect("aps_lista")
    registrar(request, "leu_escuta", atendimento)
    contexto = {"form": form, "a": atendimento, "alergias": atendimento.pessoa.alergias.filter(ativa=True)}
    contexto["grupos"] = [
        ("Motivo", "fala", [form["queixa"], form["ciap"]]),
        ("Sinais vitais", "coracao", [form[n] for n in forms.MEDIDAS[2:10]]),
        ("Antropometria", "balanca", [form[n] for n in [*forms.MEDIDAS[:2], *forms.MEDIDAS[10:]]]),
    ]
    return render(request, "aps/escuta.html", contexto)


@na_unidade("escuta.registrar")
def consumo_alimentar(request, local, pk):
    atendimento = _da_unidade(models.Atendimento, request, local, pk)
    lotacao = minha_lotacao(request.user)
    if lotacao is None:
        return negar(request, "sem vínculo profissional")
    if not atendimento.aberto:
        messages.error(request, "Este atendimento já foi encerrado.")
        return redirect("aps_lista")
    if not atendimento.pessoa.nascimento:
        messages.error(request, "Informe a data de nascimento no cadastro para abrir os marcadores.")
        return redirect("pessoa", pk=atendimento.pessoa_id)
    anterior = models.ConsumoAlimentar.objects.filter(atendimento=atendimento).first()
    meses = idade_em_meses(atendimento.pessoa.nascimento, timezone.localtime(atendimento.chegada).date())
    iniciais = {f"q{k}": v for k, v in json.loads(anterior.respostas).items()} if anterior else None
    form = ConsumoForm(request.POST if request.method == "POST" else None, idade_meses=meses, initial=iniciais)
    if request.method == "POST" and form.is_valid():
        item = anterior or models.ConsumoAlimentar(municipio_id=request.user.municipio_id, atendimento=atendimento)
        item.profissional_id, item.idade_meses = lotacao.profissional_id, meses
        item.respostas = json.dumps(form.respostas())
        item.save()
        registrar(request, "registrou_consumo_alimentar", atendimento)
        messages.success(request, "Marcadores de consumo alimentar gravados.")
        return redirect("aps_lista")
    registrar(request, "leu_consumo_alimentar", atendimento)
    return render(request, "aps/consumo.html", {"form": form, "a": atendimento})


@com_permissao("prontuario.ver", "escuta.registrar")
def buscar_codigos(request):
    tipo = request.GET.get("t")
    itens = []
    if tipo in (*codigos.ARQUIVOS, "exame", "procedimento", "oci"):
        itens = codigos.buscar(tipo, request.GET.get("q", "")[:60], request.GET.get("c", "")[:4])
    return JsonResponse({"itens": itens})


def _historico(pessoa, menos=None, limite=20):
    registros = (
        models.Registro.objects.filter(
            municipio_id=pessoa.municipio_id, atendimento__pessoa=pessoa, finalizado_em__isnull=False
        )
        .select_related("atendimento__estabelecimento", "profissional")
        .prefetch_related("adendos__profissional")
        .order_by("-finalizado_em")
    )
    return registros.exclude(atendimento_id=menos)[:limite]


def _sumario(pessoa, menos=None, limite=20):
    """Folha de rosto: problemas, alergias e últimos contatos."""
    return {
        "p": pessoa,
        "problemas": pessoa.problemas.all(),
        "alergias": pessoa.alergias.filter(ativa=True),
        "historico": _historico(pessoa, menos, limite),
        "episodios": episodios(pessoa),
    }


def _consumo_do_atendimento(atendimento):
    item = models.ConsumoAlimentar.objects.filter(atendimento=atendimento).first()
    return resumo_consumo(json.loads(item.respostas), item.idade_meses) if item else []


def _iniciais(registro, pessoa, escuta_feita, atendimento):
    """Primeira abertura: aproveita a escuta e o tipo do atendimento."""
    if registro:
        dados = registro.dados
        nomes = {"condutas", *forms.RegistroForm.EXTRAS, *forms.RegistroOdontoForm.EXTRAS}
        return {nome: dados[nome] for nome in nomes if nome in dados}
    iniciais = {"local": "1", "participacao": "2", "tipo_atendimento": "2" if atendimento.agendamento_id else "5"}
    if escuta_feita:
        iniciais["motivo_ciap"] = escuta_feita.ciap
        iniciais |= {nome: getattr(escuta_feita, nome) for nome in forms.MEDIDAS}
    return iniciais


def _problemas_em_aberto(pessoa):
    """Lista de problemas do cidadão, para marcar o que foi avaliado hoje."""
    situacoes = {"ativo": "0", "latente": "1"}
    return [
        {
            "descricao": p.descricao,
            "ciap": p.ciap,
            "cid": p.cid,
            "situacao": situacoes[p.situacao],
            "data_inicio": p.data_inicio,
        }
        for p in pessoa.problemas.filter(situacao__in=situacoes)
    ]


def _montar_listas(dados_post, registro, pessoa, odontologia=False):
    salvos = registro.dados if registro else {}
    listas = {}
    for nome, classe in (forms.LISTAS_ODONTO if odontologia else forms.LISTAS).items():
        iniciais = salvos.get(nome, [])
        if nome == "problemas":
            ja = {(i.get("ciap"), i.get("cid")) for i in iniciais}
            iniciais = iniciais + [p for p in _problemas_em_aberto(pessoa) if (p["ciap"], p["cid"]) not in ja]
        listas[nome] = classe(dados_post, initial=iniciais, prefix=nome)
    return listas


def _linhas(formset, chave):
    """Linhas preenchidas e não removidas, prontas para virar JSON."""
    linhas = []
    for form in formset.forms:
        d = form.cleaned_data
        if not d or not d.get(chave) or d.get("DELETE"):
            continue
        linhas.append({k: v.isoformat() if isinstance(v, date) else v for k, v in d.items() if k != "DELETE"})
    return linhas


def _itens(listas, ivcf, form):
    condutas = list(form.cleaned_data["condutas"])
    dados = {nome: _linhas(listas[nome], "codigo") for nome in ("exames", "procedimentos", "oci")}
    dados["resultados"] = _linhas(listas["resultados"], "exame")
    dados |= {nome: form.cleaned_data.get(nome) for nome in form.EXTRAS if form.cleaned_data.get(nome)}
    dados["medicamentos"] = _linhas(listas["medicamentos"], "nome")
    dados["encaminhamentos"] = _linhas(listas["encaminhamentos"], "especialidade")
    dados["problemas"] = [linha for linha in _linhas(listas["problemas"], "situacao") if linha["avaliado"]]
    if form.odonto:
        dados["ficha"] = "odonto"
        # O leiaute exige a conduta correspondente a cada encaminhamento.
        for linha in dados["encaminhamentos"]:
            conduta = tabelas.CONDUTA_DA_ESPECIALIDADE[linha["especialidade"]]
            if conduta not in condutas:
                condutas.append(conduta)
    dados["condutas"] = condutas
    if ivcf is not None and ivcf.cleaned_data.get("resultado") is not None:
        d = ivcf.cleaned_data
        dados["ivcf"] = {"resultado": d["resultado"], "data": d["data"].isoformat(), "sinais": d["sinais"]}
    return dados


def _completar_catmat(medicamentos, municipio):
    """O CATMAT sai do cadastro do item, para ninguém digitar código na consulta."""
    codigos_da_rede = {
        i.nome.casefold(): i.catmat
        for i in Insumo.objects.filter(municipio_id=municipio, categoria="medicamento").exclude(catmat="")
    }
    for linha in medicamentos:
        linha["catmat"] = linha.get("catmat") or codigos_da_rede.get(linha["nome"].strip().casefold(), "")


def _atualizar_lista_de_problemas(pessoa, avaliados):
    """O que foi avaliado entra na lista de problemas do cidadão ou a atualiza."""
    situacoes = {"0": "ativo", "1": "latente", "2": "resolvido"}
    existentes = {(p.ciap, p.cid): p for p in pessoa.problemas.all()}
    for linha in avaliados:
        chave = (linha["ciap"], linha["cid"])
        problema = existentes.get(chave) or models.Problema(
            municipio_id=pessoa.municipio_id, pessoa=pessoa, ciap=linha["ciap"], cid=linha["cid"]
        )
        problema.descricao = linha["descricao"] or problema.descricao or " ".join(filter(None, chave))
        problema.situacao = situacoes[linha["situacao"]]
        problema.data_inicio = linha["data_inicio"] or problema.data_inicio
        problema.data_fim = linha["data_fim"]
        problema.save()


@na_unidade("prontuario.registrar")
def atender(request, local, pk):
    atendimento = _da_unidade(models.Atendimento, request, local, pk)
    lotacao = minha_lotacao(request.user)
    if lotacao is None:
        return negar(request, "sem vínculo profissional")
    municipio = request.user.municipio_id
    atual = models.Registro.objects.filter(atendimento=atendimento).first()
    if not atendimento.aberto:
        messages.error(request, "Este atendimento já foi encerrado.")
        return redirect("aps_lista")
    if atual and atual.profissional_id != lotacao.profissional_id:
        messages.error(request, "Outro profissional está atendendo este cidadão.")
        return redirect("aps_lista")

    pessoa = atendimento.pessoa
    escuta_feita = models.EscutaInicial.objects.filter(atendimento=atendimento).first()
    idoso = pessoa.idade is not None and pessoa.idade >= 60
    enviado = request.POST if request.method == "POST" else None
    acao = request.POST.get("acao")
    opcoes = {"instance": atual, "municipio_id": municipio, "pessoa": pessoa}
    odontologia = lotacao.cbo.startswith(tabelas.CBO_ODONTO)
    classe_do_form = forms.RegistroOdontoForm if odontologia else forms.RegistroForm

    form = classe_do_form(
        enviado if acao in ("salvar", "finalizar") else None,
        initial=_iniciais(atual, pessoa, escuta_feita, atendimento),
        **opcoes,
    )
    listas = _montar_listas(enviado if acao in ("salvar", "finalizar") else None, atual, pessoa, odontologia)
    ivcf = None
    if idoso:
        salvo = atual.dados.get("ivcf") if atual else None
        ivcf = forms.IvcfForm(enviado if acao in ("salvar", "finalizar") else None, initial=salvo, prefix="ivcf")
    alergia = forms.AlergiaForm(municipio_id=municipio, prefix="alergia")

    if acao == "alergia":
        alergia = forms.AlergiaForm(request.POST, municipio_id=municipio, prefix="alergia")
        if alergia.is_valid():
            item = alergia.save(commit=False)
            item.pessoa = pessoa
            item.save()
            registrar(request, "incluiu_alergia", item)
            return redirect("aps_atender", pk=pk)
    elif acao in ("salvar", "finalizar"):
        partes = [form, *listas.values(), *([ivcf] if ivcf else [])]
        if all([parte.is_valid() for parte in partes]):
            itens = _itens(listas, ivcf, form)
            _completar_catmat(itens["medicamentos"], municipio)
            if itens["medicamentos"] and not pode_prescrever(lotacao.cbo):
                form.add_error(None, "Sua categoria não prescreve medicamento. Retire as linhas de medicamento.")
            if itens["encaminhamentos"] and lotacao.cbo in tabelas.CBO_SEM_ENCAMINHAMENTO:
                form.add_error(None, "Encaminhamento é registrado pelo cirurgião-dentista.")
            if acao == "finalizar":
                if not itens["problemas"]:
                    form.add_error(None, "Para finalizar, avalie ao menos um problema ou condição (CIAP-2 ou CID-10).")
                for campo in ("tipo_atendimento", "local"):
                    if not form.cleaned_data[campo]:
                        form.add_error(campo, "Obrigatório para finalizar.")
                if not itens["condutas"]:
                    form.add_error("condutas", "Marque ao menos uma conduta.")
                for linha in itens["medicamentos"]:
                    if faltam := forms.faltas_do_medicamento(linha):
                        form.add_error(None, f"Medicamento {linha['nome']}: informe {', '.join(faltam)}.")
                if odontologia:
                    form.faltas()
            if not form.errors:
                return _gravar(request, form, itens, atendimento, lotacao, acao)
    elif atendimento.situacao != "em_atendimento":
        atendimento.situacao, atendimento.inicio_atendimento = "em_atendimento", timezone.now()
        atendimento.profissional_id = lotacao.profissional_id
        atendimento.save()
        registrar(request, "iniciou_atendimento", atendimento)

    registrar(request, "leu_prontuario", pessoa)
    contexto = {
        "a": atendimento,
        "cuidado": linhas.montar(pessoa),
        "anexo": forms.AnexoForm(),
        "anexos": pessoa.anexos.defer("conteudo"),
        "escuta": escuta_feita,
        "avisos": avisos(atendimento),
        "consumo": _consumo_do_atendimento(atendimento),
        "form": form,
        "listas": listas,
        "ivcf": ivcf,
        "alergia": alergia,
        "prescreve": pode_prescrever(lotacao.cbo),
        "medicamentos_da_rede": Insumo.objects.filter(municipio_id=municipio, categoria="medicamento", ativo=True),
        "identificacao": [form[n] for n in forms.IDENTIFICACAO if n in form.fields],
        "objetivo": [form[n] for n in forms.OBJETIVO if n != "objetivo" and n in form.fields],
    }
    return render(request, "aps/atender.html", contexto | _sumario(pessoa, atendimento.pk))


def _gravar(request, form, itens, atendimento, lotacao, acao):
    registro = form.save(commit=False)
    registro.atendimento = atendimento
    registro.profissional_id, registro.cbo = lotacao.profissional_id, lotacao.cbo
    registro.itens = json.dumps(itens, ensure_ascii=False)
    primeiro = itens["problemas"][0] if itens["problemas"] else {}
    registro.ciap, registro.cid = primeiro.get("ciap", ""), primeiro.get("cid", "")
    agora = timezone.now()
    atendimento.profissional_id = lotacao.profissional_id
    atendimento.inicio_atendimento = atendimento.inicio_atendimento or agora
    atendimento.situacao = "em_atendimento"
    if acao == "finalizar":
        registro.finalizado_em = atendimento.fim = agora
        atendimento.situacao = "finalizado"
        _atualizar_lista_de_problemas(atendimento.pessoa, itens["problemas"])
    registro.save()
    atendimento.save()
    if acao == "finalizar":
        prescrever_do_registro(registro, atendimento, itens["medicamentos"])
    registrar(request, "finalizou_atendimento" if acao == "finalizar" else "salvou_rascunho", atendimento)
    if acao == "finalizar":
        messages.success(request, "Atendimento finalizado.")
        return redirect("aps_lista")
    messages.success(request, "Rascunho salvo.")
    return redirect("aps_atender", pk=atendimento.pk)


@com_permissao("prontuario.ver")
def prontuario(request, pk):
    pessoa = get_object_or_404(Pessoa, pk=pk, municipio_id=request.user.municipio_id)
    if not ve_prontuario(request, pessoa):
        form = JustificativaProntuarioForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            motivo = form.cleaned_data["justificativa"]
            registrar(request, "acesso_excepcional", pessoa, justificativa=motivo, detalhe="prontuário")
            request.session["excecoes_prontuario"] = [*request.session.get("excecoes_prontuario", []), pk]
            return redirect("aps_prontuario", pk=pk)
        aviso = "Não há atendimento aberto deste cidadão na sua unidade."
        contexto = {"form": form, "titulo": "Prontuário fora do atendimento", "aviso": aviso}
        return render(request, "nucleo/justificar.html", contexto)
    registrar(request, "leu_prontuario", pessoa)
    resumo = _sumario(pessoa, limite=None)
    return render(
        request,
        "aps/prontuario.html",
        resumo
        | _quadro_geral(pessoa, resumo["historico"])
        | {
            "cuidado": linhas.montar(pessoa),
            "anexos": pessoa.anexos.defer("conteudo"),
            "pode_adendo": minha_lotacao(request.user) is not None,
            "adendo": forms.AdendoForm(municipio_id=request.user.municipio_id),
        },
    )


@na_unidade("prontuario.registrar")
@require_POST
def adendo(request, local, pk):
    """Só o autor complementa o próprio registro finalizado."""
    registro = get_object_or_404(
        models.Registro, pk=pk, municipio_id=request.user.municipio_id, finalizado_em__isnull=False
    )
    lotacao = minha_lotacao(request.user)
    if lotacao is None or registro.profissional_id != lotacao.profissional_id:
        raise Http404
    form = forms.AdendoForm(request.POST, municipio_id=request.user.municipio_id)
    pessoa = registro.atendimento.pessoa
    if form.is_valid():
        novo = form.save(commit=False)
        novo.registro, novo.profissional_id = registro, lotacao.profissional_id
        novo.save()
        registrar(request, "incluiu_adendo", pessoa, detalhe=f"registro {registro.pk}")
        messages.success(request, "Adendo incluído.")
    else:
        messages.error(request, "Escreva o texto do adendo.")
    return redirect("aps_prontuario", pk=pessoa.pk)


def _quadro_geral(pessoa, historico):
    """Últimas medidas, medicamentos de uso contínuo e encaminhamentos, do atendimento mais novo ao mais antigo."""
    medidas, medicamentos, encaminhamentos = {}, {}, []
    escutas = models.EscutaInicial.objects.filter(municipio_id=pessoa.municipio_id, atendimento__pessoa=pessoa)
    momentos = [(r, r.finalizado_em) for r in historico] + [(e, e.criado_em) for e in escutas]
    for r, quando in sorted(momentos, key=lambda x: x[1], reverse=True):
        if r.pa_sistolica:
            medidas.setdefault("Pressão arterial", (f"{r.pa_sistolica}/{r.pa_diastolica} mmHg", quando))
        if r.peso:
            medidas.setdefault("Peso", (f"{r.peso.normalize():f} kg", quando))
        if r.altura:
            medidas.setdefault("Altura", (f"{r.altura} cm", quando))
        if r.peso and r.altura:
            medidas.setdefault("IMC", (f"{r.peso / (r.altura / 100) ** 2:.1f}", quando))
        if r.glicemia:
            medidas.setdefault("Glicemia capilar", (f"{r.glicemia} mg/dL", quando))
    for r in historico:
        dados = r.resumo
        for m in dados.get("medicamentos", []):
            if m.get("uso_continuo"):
                medicamentos.setdefault(m["nome"].strip().lower(), m)
        encaminhamentos += [(r.finalizado_em, e) for e in dados.get("encaminhamentos", [])]
    return {
        "medidas": medidas,
        "em_uso": medicamentos.values(),
        "encaminhamentos": encaminhamentos,
    }


@na_unidade("prontuario.registrar")
@require_POST
def anexar(request, local, pk):
    atendimento = _da_unidade(models.Atendimento, request, local, pk)
    lotacao = minha_lotacao(request.user)
    if lotacao is None:
        return negar(request, "sem vínculo profissional")
    form = forms.AnexoForm(request.POST, request.FILES)
    if not atendimento.aberto:
        messages.error(request, "Este atendimento já foi encerrado.")
        return redirect("aps_lista")
    if form.is_valid():
        conteudo, tipo = form.cleaned_data["arquivo"]
        anexo = models.Anexo.objects.create(
            municipio_id=request.user.municipio_id,
            pessoa=atendimento.pessoa,
            atendimento=atendimento,
            profissional_id=lotacao.profissional_id,
            descricao=form.cleaned_data["descricao"],
            tipo=tipo,
            tamanho=len(conteudo),
            conteudo=base64.b64encode(conteudo).decode(),
        )
        registrar(request, "anexou_arquivo", anexo)
        messages.success(request, "Arquivo anexado.")
    else:
        for erros in form.errors.values():
            messages.error(request, " ".join(erros))
    return redirect("aps_atender", pk=pk)


@com_permissao("prontuario.ver")
def anexo(request, pk):
    item = get_object_or_404(models.Anexo, pk=pk, municipio_id=request.user.municipio_id)
    if not ve_prontuario(request, item.pessoa):
        return redirect("aps_prontuario", pk=item.pessoa_id)
    registrar(request, "baixou_anexo", item)
    extensao = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png"}[item.tipo]
    resposta = HttpResponse(base64.b64decode(item.conteudo), content_type=item.tipo)
    # Sempre como download: o arquivo nunca é interpretado dentro do sistema.
    resposta["Content-Disposition"] = f'attachment; filename="anexo_{item.pk}.{extensao}"'
    resposta["X-Content-Type-Options"] = "nosniff"
    return resposta


def _gestante(pessoa):
    """Gravidez em aberto na lista de problemas."""
    codigos_ciap = ("W03", "W78", "W79", "W81", "W84", "W85")
    abertos = pessoa.problemas.filter(situacao="ativo")
    return abertos.filter(Q(ciap__in=codigos_ciap) | Q(cid__regex=r"^(Z3[2-6]|O)")).exists()


@com_permissao("vacina.registrar", "prontuario.ver")
def cartao_vacina(request, pk):
    """Só o cartão de vacina: a sala de vacina não precisa de atendimento aberto."""
    pessoa = get_object_or_404(pessoas_visiveis(request.user), pk=pk)
    lotacao = minha_lotacao(request.user)
    registra = bool(lotacao) and pode(request.user, "vacina.registrar")
    form = None
    if registra:
        form = forms.VacinacaoForm(request.POST or None, pessoa=pessoa)
        if request.method == "POST" and form.is_valid():
            dose = form.save(commit=False)
            dose.municipio_id, dose.pessoa = request.user.municipio_id, pessoa
            if dose.origem == "aplicada":
                dose.estabelecimento = unidade(request.user)
                dose.profissional_id = lotacao.profissional_id
            dose.save()
            registrar(request, "registrou_vacina", dose)
            if dose.origem == "aplicada" and not baixar_vacina(
                request.user, dose.estabelecimento, dose.vacina, dose.lote
            ):
                messages.warning(request, "Dose registrada. Não há estoque desta vacina lançado na unidade.")
            else:
                messages.success(request, "Dose registrada.")
            return redirect("aps_vacinas", pk=pk)
    elif request.method == "POST":
        return negar(request, request.path)
    registrar(request, "leu_cartao_vacina", pessoa)
    doses = list(pessoa.vacinacoes.select_related("estabelecimento"))
    validas = [(d.vacina, d.data) for d in doses if not d.anulada]
    itens = vacinas.calendario(pessoa.nascimento, validas, timezone.localdate(), _gestante(pessoa))
    contagem = {s: sum(i["situacao"] == s for i in itens) for s in ("feita", "atrasada", "pendente")}
    devidas = sum(contagem.values())
    return render(
        request,
        "aps/vacinas.html",
        {
            "p": pessoa,
            "itens": itens,
            "doses": doses,
            "form": form,
            "contagem": contagem,
            "cobertura": round(100 * contagem["feita"] / devidas) if devidas else None,
        },
    )


@com_permissao("vacina.registrar")
@require_POST
def anular_vacina(request, pk):
    dose = get_object_or_404(models.Vacinacao, pk=pk, municipio_id=request.user.municipio_id, anulada=False)
    get_object_or_404(pessoas_visiveis(request.user), pk=dose.pessoa_id)
    motivo = request.POST.get("motivo", "").strip()
    if len(motivo) < 10:
        messages.error(request, "Explique o motivo da anulação, com pelo menos 10 letras.")
    else:
        dose.anulada, dose.motivo_anulacao = True, motivo[:200]
        dose.save(update_fields=["anulada", "motivo_anulacao", "atualizado_em"])
        registrar(request, "anulou_vacina", dose, justificativa=motivo[:200])
        messages.success(request, "Registro anulado. Se houve baixa de estoque, faça o ajuste.")
    return redirect("aps_vacinas", pk=dose.pessoa_id)


@com_permissao("prontuario.ver")
def odontograma(request, pk):
    municipio = request.user.municipio_id
    pessoa = get_object_or_404(models.Pessoa, pk=pk, municipio_id=municipio)
    if not ve_prontuario(request, pessoa):
        return negar(request, "sem atendimento aberto deste cidadão")
    lotacao = minha_lotacao(request.user)
    registra = bool(lotacao) and pode(request.user, "odontologia.registrar")
    form = forms.DenteForm(request.POST or None) if registra else None
    if request.method == "POST":
        if not registra:
            return negar(request, request.path)
        if form.is_valid():
            d = form.cleaned_data
            for dente in d["dentes"]:
                models.RegistroDental.objects.create(
                    municipio_id=municipio,
                    pessoa=pessoa,
                    estabelecimento=unidade(request.user),
                    profissional_id=lotacao.profissional_id,
                    dente=dente,
                    situacao=d["situacao"],
                    faces="".join(d["faces"]),
                    observacao=d["observacao"],
                )
            registrar(request, "registrou_odontograma", pessoa, detalhe=f"{len(d['dentes'])} dente(s)")
            messages.success(request, "Odontograma atualizado.")
            return redirect("aps_odontograma", pk=pk)
    registrar(request, "leu_prontuario", pessoa, detalhe="odontograma")
    historico = list(pessoa.dentes.select_related("profissional"))
    fileiras, atual = odonto.arcadas(historico)
    contexto = {
        "p": pessoa,
        "form": form,
        "fileiras": fileiras,
        "historico": historico[:30],
        "cpo": odonto.cpo_d(atual),
    }
    return render(request, "aps/odontograma.html", contexto)

from datetime import date, datetime, time, timedelta

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from nucleo.acesso import pessoas_visiveis, pode
from nucleo.auditoria import registrar
from nucleo.decoradores import com_permissao, negar
from nucleo.forms import BuscaForm, JustificativaForm
from nucleo.models import Pessoa
from nucleo.views import _buscar

from . import forms, models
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
            "dia": dia,
            "busca": busca,
            "encontrados": encontrados,
            "servicos": models.Atendimento.Servico.choices,
            "pode_editar": pode(request.user, "lista.editar"),
            "pode_escutar": pode(request.user, "escuta.registrar"),
            "pode_atender": pode(request.user, "prontuario.registrar"),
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
    form = forms.EscutaForm(request.POST or None, instance=anterior, municipio_id=request.user.municipio_id)
    if request.method == "POST" and form.is_valid():
        feita = form.save(commit=False)
        feita.atendimento, feita.profissional_id = atendimento, lotacao.profissional_id
        feita.save()
        atendimento.situacao = "escutado"
        atendimento.save(update_fields=["situacao", "atualizado_em"])
        registrar(request, "escuta_inicial", atendimento)
        messages.success(request, "Escuta inicial registrada.")
        return redirect("aps_lista")
    registrar(request, "leu_escuta", atendimento)
    return render(request, "aps/escuta.html", {"form": form, "a": atendimento})


def _historico(pessoa, menos=None):
    registros = (
        models.Registro.objects.filter(
            municipio_id=pessoa.municipio_id, atendimento__pessoa=pessoa, finalizado_em__isnull=False
        )
        .select_related("atendimento__estabelecimento", "profissional")
        .prefetch_related("adendos__profissional")
        .order_by("-finalizado_em")
    )
    return registros.exclude(atendimento_id=menos)[:20]


def _sumario(pessoa, menos=None):
    """Folha de rosto: problemas, alergias e últimos contatos."""
    return {
        "p": pessoa,
        "problemas": pessoa.problemas.all(),
        "alergias": pessoa.alergias.filter(ativa=True),
        "historico": _historico(pessoa, menos),
    }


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
    acao = request.POST.get("acao")
    extras = {"problema": forms.ProblemaForm, "alergia": forms.AlergiaForm}
    form = forms.RegistroForm(instance=atual, municipio_id=municipio)
    novos = {nome: classe(municipio_id=municipio, prefix=nome) for nome, classe in extras.items()}

    if request.method == "POST" and acao in extras:
        novos[acao] = extras[acao](request.POST, municipio_id=municipio, prefix=acao)
        if novos[acao].is_valid():
            item = novos[acao].save(commit=False)
            item.pessoa = pessoa
            item.save()
            registrar(request, f"incluiu_{acao}", item)
            return redirect("aps_atender", pk=pk)
    elif request.method == "POST" and acao in ("salvar", "finalizar"):
        form = forms.RegistroForm(request.POST, instance=atual, municipio_id=municipio)
        if form.is_valid():
            d = form.cleaned_data
            if acao == "finalizar" and not (d["avaliacao"] or d["ciap"] or d["cid"]):
                form.add_error("avaliacao", "Para finalizar, registre a avaliação ou um código CIAP-2 ou CID-10.")
            if acao == "finalizar" and not d["conduta"]:
                form.add_error("conduta", "Para finalizar, informe a conduta.")
        if form.is_valid():
            registro = form.save(commit=False)
            registro.atendimento = atendimento
            registro.profissional_id, registro.cbo = lotacao.profissional_id, lotacao.cbo
            agora = timezone.now()
            atendimento.profissional_id = lotacao.profissional_id
            atendimento.inicio_atendimento = atendimento.inicio_atendimento or agora
            atendimento.situacao = "em_atendimento"
            if acao == "finalizar":
                registro.finalizado_em = atendimento.fim = agora
                atendimento.situacao = "finalizado"
            registro.save()
            atendimento.save()
            registrar(request, "finalizou_atendimento" if acao == "finalizar" else "salvou_rascunho", atendimento)
            if acao == "finalizar":
                messages.success(request, "Atendimento finalizado.")
                return redirect("aps_lista")
            messages.success(request, "Rascunho salvo.")
            return redirect("aps_atender", pk=pk)
    elif atendimento.situacao != "em_atendimento":
        atendimento.situacao, atendimento.inicio_atendimento = "em_atendimento", timezone.now()
        atendimento.profissional_id = lotacao.profissional_id
        atendimento.save()
        registrar(request, "iniciou_atendimento", atendimento)

    registrar(request, "leu_prontuario", pessoa)
    escuta_feita = models.EscutaInicial.objects.filter(atendimento=atendimento).first()
    contexto = {"a": atendimento, "escuta": escuta_feita, "form": form, "novos": novos}
    return render(request, "aps/atender.html", contexto | _sumario(pessoa, atendimento.pk))


@com_permissao("prontuario.ver")
def prontuario(request, pk):
    pessoa = get_object_or_404(Pessoa, pk=pk, municipio_id=request.user.municipio_id)
    if not ve_prontuario(request, pessoa):
        form = JustificativaForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            motivo = form.cleaned_data["justificativa"]
            registrar(request, "acesso_excepcional", pessoa, justificativa=motivo, detalhe="prontuário")
            request.session["excecoes_prontuario"] = [*request.session.get("excecoes_prontuario", []), pk]
            return redirect("aps_prontuario", pk=pk)
        return render(request, "nucleo/justificar.html", {"form": form})
    registrar(request, "leu_prontuario", pessoa)
    return render(
        request,
        "aps/prontuario.html",
        _sumario(pessoa)
        | {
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

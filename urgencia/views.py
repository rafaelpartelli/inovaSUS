from django.contrib import messages
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from aps.regras import minha_lotacao, unidade
from aps.views import _sumario
from documentos.regras import pode_classificar_risco
from nucleo.acesso import pessoas_visiveis, pode
from nucleo.auditoria import registrar
from nucleo.decoradores import com_permissao, negar
from nucleo.forms import BuscaForm
from nucleo.views import _buscar

from . import forms, models, regras


def no_servico(permissao, *tipos):
    """Exige a permissão e uma lotação numa unidade do tipo certo."""

    def decorar(view):
        @com_permissao(permissao)
        def dentro(request, *args, **kwargs):
            local = unidade(request.user)
            if local is None or local.tipo not in tipos:
                return negar(request, "unidade sem este serviço")
            return view(request, local, *args, **kwargs)

        return dentro

    return decorar


PA = ("urgencia", "hospital")


def _meu(modelo, request, local, pk):
    return get_object_or_404(
        modelo.objects.select_for_update(), pk=pk, municipio_id=request.user.municipio_id, estabelecimento=local
    )


def _leitos_livres(municipio_id, local):
    ocupados = models.Internacao.objects.filter(municipio_id=municipio_id, alta_em__isnull=True)
    return models.Leito.objects.filter(municipio_id=municipio_id, estabelecimento=local, ativo=True).exclude(
        pk__in=ocupados.values("leito_id")
    )


def _buscar_cidadao(request):
    """Busca do cadastro, igual à da lista da APS."""
    if request.method != "POST":
        return BuscaForm(), None
    busca = BuscaForm(request.POST)
    if not busca.is_valid():
        return busca, None
    visiveis = pessoas_visiveis(request.user)
    achados = list(_buscar(visiveis, busca.cleaned_data["q"], request.user.municipio_id)[:10])
    registrar(request, "buscou_cidadao", detalhe=f"resultados={len(achados)}")
    return busca, achados


def _minutos(inicio, fim):
    return int((fim - inicio).total_seconds() // 60)


@no_servico("urgencia.ver", *PA)
def painel(request, local):
    municipio = request.user.municipio_id
    busca, encontrados = _buscar_cidadao(request)
    agora = timezone.now()
    abertas = list(
        models.Passagem.objects.filter(
            municipio_id=municipio, estabelecimento=local, situacao__in=models.Passagem.ABERTAS
        ).select_related("pessoa")
    )
    for p in abertas:
        p.espera = _minutos(p.chegada, agora) if p.situacao in ("classificar", "aguardando") else None
        alvo = models.Passagem.TEMPO_ALVO.get(p.classificacao)
        p.atrasado = p.espera is not None and alvo is not None and p.espera > alvo
    abertas.sort(key=lambda p: (p.classificacao or "0", p.chegada))
    # Quem chegou nas últimas 24 horas, já visto por médico, para medir o tempo-alvo.
    vistos = models.Passagem.objects.filter(
        municipio_id=municipio,
        estabelecimento=local,
        chegada__gte=agora - timezone.timedelta(hours=24),
        atendido_em__isnull=False,
    ).exclude(classificacao="")
    total = no_prazo = 0
    for p in vistos:
        total += 1
        # Emergência é imediata: aceita até 5 minutos entre a chegada e o registro.
        no_prazo += _minutos(p.chegada, p.atendido_em) <= max(models.Passagem.TEMPO_ALVO[p.classificacao], 5)
    registrar(request, "leu_lista_urgencia")
    return render(
        request,
        "urgencia/painel.html",
        {
            "linhas": abertas,
            "busca": busca,
            "encontrados": encontrados,
            "meios": models.Passagem.Meio.choices,
            "no_prazo": round(100 * no_prazo / total) if total else None,
            "total": total,
            "pode_chegada": pode(request.user, "urgencia.chegada"),
            "pode_classificar": pode(request.user, "urgencia.classificar"),
            "pode_atender": pode(request.user, "urgencia.atender"),
        },
    )


@no_servico("urgencia.chegada", *PA)
@require_POST
def chegada(request, local):
    pessoa = get_object_or_404(pessoas_visiveis(request.user), pk=request.POST.get("pessoa") or 0)
    form = forms.ChegadaForm(request.POST)
    if form.is_valid():
        try:
            with transaction.atomic():
                p = models.Passagem.objects.create(
                    municipio_id=request.user.municipio_id,
                    estabelecimento=local,
                    pessoa=pessoa,
                    meio=form.cleaned_data["meio"],
                )
            registrar(request, "chegou_urgencia", p)
        except IntegrityError:
            messages.error(request, "Este cidadão já está no pronto atendimento.")
    return redirect("urg_painel")


@no_servico("urgencia.classificar", *PA)
def classificar(request, local, pk):
    p = _meu(models.Passagem, request, local, pk)
    lotacao = minha_lotacao(request.user)
    if lotacao is None:
        return negar(request, "sem vínculo profissional")
    if not pode_classificar_risco(lotacao.cbo):
        return negar(request, "a classificação de risco é do enfermeiro ou do médico")
    if p.situacao not in ("classificar", "aguardando"):
        messages.error(request, "A classificação só é feita enquanto o cidadão aguarda.")
        return redirect("urg_painel")
    form = forms.ClassificacaoForm(request.POST or None, instance=p, municipio_id=request.user.municipio_id)
    if request.method == "POST" and form.is_valid():
        feita = form.save(commit=False)
        feita.enfermeiro_id, feita.classificado_em = lotacao.profissional_id, timezone.now()
        feita.situacao = "aguardando"
        feita.save()
        registrar(request, "classificou_risco", feita, detalhe=f"nivel={feita.classificacao}")
        messages.success(request, "Classificação registrada.")
        return redirect("urg_painel")
    registrar(request, "leu_urgencia", p)
    alergias = p.pessoa.alergias.filter(ativa=True)
    return render(request, "urgencia/classificar.html", {"form": form, "p": p.pessoa, "alergias": alergias})


@no_servico("urgencia.atender", *PA)
def atender(request, local, pk):
    p = _meu(models.Passagem, request, local, pk)
    lotacao = minha_lotacao(request.user)
    if lotacao is None:
        return negar(request, "sem vínculo profissional")
    if p.situacao not in models.Passagem.ABERTAS:
        messages.error(request, "Este atendimento já foi encerrado.")
        return redirect("urg_painel")
    municipio = request.user.municipio_id
    leitos = _leitos_livres(municipio, local) if local.tipo == "hospital" else models.Leito.objects.none()
    form = forms.AtendimentoForm(request.POST or None, instance=p, municipio_id=municipio, leitos=leitos)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            with transaction.atomic():
                return _gravar_atendimento(request, local, form, d, lotacao)
        except IntegrityError:
            messages.error(request, "O leito foi ocupado ou o cidadão já está internado. Confira e tente de novo.")
    elif request.method != "POST" and p.situacao != "observacao":
        p.situacao, p.medico_id = "atendimento", lotacao.profissional_id
        p.atendido_em = p.atendido_em or timezone.now()
        p.save(update_fields=["situacao", "medico", "atendido_em", "atualizado_em"])
        registrar(request, "iniciou_atendimento_urgencia", p)
    registrar(request, "leu_prontuario", p.pessoa)
    return render(request, "urgencia/atender.html", {"form": form, "passagem": p} | _sumario(p.pessoa))


def _gravar_atendimento(request, local, form, d, lotacao):
    p = form.save(commit=False)
    acao = d["acao"]
    agora = timezone.now()
    p.medico_id, p.atendido_em = lotacao.profissional_id, p.atendido_em or agora
    if acao in models.Passagem.Desfecho.values:
        p.situacao, p.desfecho, p.fim = "encerrado", acao, agora
    else:
        p.situacao = "observacao" if acao == "observacao" or p.situacao == "observacao" else "atendimento"
    # A internação é criada antes de encerrar a passagem, na mesma transação.
    if acao == "internacao":
        internacao = models.Internacao.objects.create(
            municipio_id=p.municipio_id,
            estabelecimento=local,
            pessoa=p.pessoa,
            leito=d["leito"],
            passagem=p,
            medico_id=lotacao.profissional_id,
            motivo=p.avaliacao,
            cid=p.cid,
        )
        registrar(request, "internou", internacao)
    p.save()
    registrar(request, "registrou_urgencia", p, detalhe=f"acao={acao}")
    messages.success(request, "Atendimento registrado.")
    if p.situacao == "encerrado":
        return redirect("urg_painel")
    return redirect("urg_atender", pk=p.pk)


# Internação


@no_servico("internacao.ver", "hospital")
def internacoes(request, local):
    municipio = request.user.municipio_id
    admite = pode(request.user, "internacao.admitir")
    busca, encontrados = _buscar_cidadao(request) if admite else (None, None)
    abertas = list(
        models.Internacao.objects.filter(municipio_id=municipio, estabelecimento=local, alta_em__isnull=True)
        .select_related("pessoa", "leito")
        .order_by("leito__setor", "leito__nome")
    )
    for i in abertas:
        i.dias = (timezone.localdate() - timezone.localtime(i.admissao).date()).days
    instalados = list(models.Leito.objects.filter(municipio_id=municipio, estabelecimento=local, ativo=True))
    ativos = len(instalados)
    por_leito = {i.leito_id: i for i in abertas}
    altas = models.Internacao.objects.filter(
        municipio_id=municipio, estabelecimento=local, alta_em__gte=timezone.now() - timezone.timedelta(days=30)
    )
    permanencias = [(i.alta_em - i.admissao).total_seconds() / 86400 for i in altas]
    registrar(request, "leu_lista_internacao")
    return render(
        request,
        "urgencia/internacoes.html",
        {
            "linhas": abertas,
            "busca": busca,
            "encontrados": encontrados,
            "leitos": ativos,
            "mapa": [{"leito": x, "internacao": por_leito.get(x.pk)} for x in instalados],
            "ocupacao": round(100 * len(abertas) / ativos) if ativos else None,
            "permanencia": round(sum(permanencias) / len(permanencias), 1) if permanencias else None,
        },
    )


@no_servico("internacao.admitir", "hospital")
def internar(request, local, pessoa_pk):
    pessoa = get_object_or_404(pessoas_visiveis(request.user), pk=pessoa_pk)
    lotacao = minha_lotacao(request.user)
    if lotacao is None:
        return negar(request, "sem vínculo profissional")
    municipio = request.user.municipio_id
    form = forms.InternarForm(request.POST or None, municipio_id=municipio, leitos=_leitos_livres(municipio, local))
    if request.method == "POST" and form.is_valid():
        nova = form.save(commit=False)
        nova.estabelecimento, nova.pessoa, nova.medico_id = local, pessoa, lotacao.profissional_id
        nova.leito, nova.cid = form.cleaned_data["leito"], form.cleaned_data["cid"]
        try:
            with transaction.atomic():
                nova.save()
        except IntegrityError:
            messages.error(request, "O leito foi ocupado ou o cidadão já está internado.")
        else:
            registrar(request, "internou", nova)
            return redirect("urg_internacao", pk=nova.pk)
    return render(request, "nucleo/formulario.html", {"form": form, "titulo": f"Internar {pessoa}"})


@no_servico("internacao.ver", "hospital")
def internacao(request, local, pk):
    item = _meu(models.Internacao, request, local, pk)
    municipio = request.user.municipio_id
    lotacao = minha_lotacao(request.user)
    aberta = item.alta_em is None
    acao = request.POST.get("acao")
    evolui = aberta and lotacao and pode(request.user, "internacao.evoluir")
    alta = aberta and lotacao and pode(request.user, "internacao.admitir")
    evolucao = forms.EvolucaoForm(request.POST if acao == "evoluir" else None, municipio_id=municipio, prefix="ev")
    form_alta = forms.AltaForm(
        request.POST if acao == "alta" else None, instance=item, municipio_id=municipio, prefix="alta"
    )
    if acao == "evoluir" and evolui and evolucao.is_valid():
        nova = evolucao.save(commit=False)
        nova.internacao, nova.profissional_id, nova.cbo = item, lotacao.profissional_id, lotacao.cbo
        nova.save()
        registrar(request, "evoluiu_internacao", item)
        messages.success(request, "Evolução registrada.")
        return redirect("urg_internacao", pk=pk)
    if acao == "alta" and alta and form_alta.is_valid():
        feita = form_alta.save(commit=False)
        feita.alta_em, feita.cid_alta = timezone.now(), form_alta.cleaned_data["cid_alta"]
        feita.save()
        registrar(request, "deu_alta", feita, detalhe=f"saida={feita.saida}")
        messages.success(request, "Alta registrada. A UBS do cidadão já vê o acompanhamento.")
        return redirect("urg_internacoes")
    registrar(request, "leu_prontuario", item.pessoa)
    contexto = {
        "i": item,
        "evolucao": evolucao if evolui else None,
        "alta": form_alta if alta else None,
        "evolucoes": item.evolucoes.select_related("profissional"),
    }
    return render(request, "urgencia/internacao.html", contexto | _sumario(item.pessoa))


# Leitos


@com_permissao("leito.editar")
def leitos(request):
    municipio = request.user.municipio_id
    do_municipio = models.Leito.objects.filter(municipio_id=municipio).select_related("estabelecimento")
    local = unidade(request.user)
    # Gerente cuida só da própria unidade.
    if local is not None:
        do_municipio = do_municipio.filter(estabelecimento=local)
    editando = do_municipio.filter(pk=request.GET.get("leito") or 0).first()
    form = forms.LeitoForm(request.POST or None, instance=editando, municipio_id=municipio)
    if local is not None:
        form.fields["estabelecimento"].queryset = form.fields["estabelecimento"].queryset.filter(pk=local.pk)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                salvo = form.save()
        except IntegrityError:
            form.add_error("nome", "Já existe leito com este nome nesta unidade.")
        else:
            registrar(request, "salvou_leito", salvo)
            return redirect("urg_leitos")
    return render(request, "urgencia/leitos.html", {"form": form, "linhas": do_municipio, "editando": editando})


# Integração com a APS


@no_servico("posalta.ver", "ubs")
def pos_alta(request, local):
    linhas = regras.altas_para_acompanhar(request.user.municipio_id, local)
    acompanhadas = sum(x["feito"] for x in linhas)
    registrar(request, "leu_lista_pos_alta")
    return render(
        request,
        "urgencia/pos_alta.html",
        {
            "linhas": linhas,
            "percentual": round(100 * acompanhadas / len(linhas)) if linhas else None,
            "atrasados": sum(x["atrasado"] for x in linhas),
        },
    )


@no_servico("posalta.ver", "ubs")
def contato(request, local, tipo, pk):
    municipio = request.user.municipio_id
    lotacao = minha_lotacao(request.user)
    if lotacao is None:
        return negar(request, "sem vínculo profissional")
    # Só entra quem está na lista desta UBS.
    linha = next(
        (x for x in regras.altas_para_acompanhar(municipio, local) if x["tipo"] == tipo and x["item"].pk == pk), None
    )
    if linha is None:
        return negar(request, "fora da lista pós-alta")
    form = forms.ContatoForm(request.POST or None, municipio_id=municipio)
    if request.method == "POST" and form.is_valid():
        novo = form.save(commit=False)
        novo.estabelecimento, novo.profissional_id = local, lotacao.profissional_id
        setattr(novo, tipo, linha["item"])
        novo.save()
        registrar(request, "contato_pos_alta", linha["item"].pessoa)
        return redirect("urg_posalta")
    registrar(request, "leu_prontuario", linha["item"].pessoa)
    return render(request, "urgencia/contato.html", {"form": form, "x": linha, "p": linha["item"].pessoa})

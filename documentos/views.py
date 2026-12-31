import json
from datetime import date, time

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from aps.models import Atendimento
from aps.regras import minha_lotacao, unidade, ve_prontuario
from farmacia.models import ItemPrescrito
from nucleo.acesso import pode
from nucleo.auditoria import registrar
from nucleo.decoradores import com_permissao, negar
from nucleo.models import Pessoa

from . import forms, models, regras
from .tipos import TIPOS, titulo

PERMISSAO = "documento.emitir"


def _pessoa(request, pk):
    return get_object_or_404(Pessoa, pk=pk, municipio_id=request.user.municipio_id)


def _compareceu_hoje(request, pessoa):
    return Atendimento.objects.filter(
        municipio_id=request.user.municipio_id,
        estabelecimento=unidade(request.user),
        pessoa=pessoa,
        chegada__date=timezone.localdate(),
    ).exists()


def _pode_emitir(request, pessoa, tipo):
    """Quem assina precisa do CBO certo e de estar atendendo; a declaração também sai na recepção."""
    if unidade(request.user) is None:
        return False
    lotacao = minha_lotacao(request.user)
    clinico = pode(request.user, "prontuario.ver")
    if clinico and lotacao and lotacao.cbo.startswith(TIPOS[tipo].cbos):
        return ve_prontuario(request, pessoa)
    return TIPOS[tipo].administrativo and not clinico and _compareceu_hoje(request, pessoa)


@com_permissao(PERMISSAO)
def lista(request, pk):
    pessoa = _pessoa(request, pk)
    clinico = pode(request.user, "prontuario.ver") and ve_prontuario(request, pessoa)
    if not (clinico or _compareceu_hoje(request, pessoa)):
        return negar(request, "sem atendimento deste cidadão")
    emitidos = models.Documento.objects.filter(municipio_id=request.user.municipio_id, pessoa=pessoa)
    if not clinico:
        emitidos = emitidos.filter(tipo="comparecimento")
    registrar(request, "leu_prontuario" if clinico else "leu_declaracoes", pessoa, detalhe="documentos")
    contexto = {
        "p": pessoa,
        "tipos": [(c, t) for c, t in TIPOS.items() if _pode_emitir(request, pessoa, c)],
        "emitidos": emitidos[:50],
    }
    return render(request, "documentos/lista.html", contexto)


def _retrato(request, pessoa, lotacao, dados):
    """Tudo o que vai no papel, como era no momento da emissão."""
    local = unidade(request.user)
    profissional = lotacao.profissional if lotacao else None
    return {
        "paciente": {
            "nome": pessoa.nome_social or pessoa.nome,
            "nome_civil": pessoa.nome if pessoa.nome_social else "",
            "cpf": pessoa.cpf,
            "cns": pessoa.cns,
            "nascimento": pessoa.nascimento.strftime("%d/%m/%Y") if pessoa.nascimento else "",
            "idade": pessoa.idade,
            "sexo": forms.SEXO.get(pessoa.sexo, ""),
        },
        "emitente": {
            "nome": profissional.nome if profissional else request.user.first_name or request.user.username,
            "conselho": profissional.conselho if profissional else "",
            "unidade": local.nome,
            "cnes": local.cnes,
            "cnpj": local.cnpj,
            "endereco": local.endereco,
            "telefone": local.telefone,
            "cidade": f"{request.user.municipio.nome}/{request.user.municipio.uf}",
        },
        "campos": {
            k: v.strftime("%H:%M") if isinstance(v, time) else v.strftime("%d/%m/%Y") if isinstance(v, date) else v
            for k, v in dados.items()
        },
        "data": timezone.localdate().strftime("%d/%m/%Y"),
    }


def _receita_de_hoje(request, pessoa):
    """O que foi prescrito hoje para o cidadão já vem escrito: ninguém digita duas vezes."""
    itens = ItemPrescrito.objects.filter(
        municipio_id=request.user.municipio_id,
        pessoa=pessoa,
        estabelecimento=unidade(request.user),
        criado_em__date=timezone.localdate(),
    ).exclude(situacao="cancelada")
    return "\n".join(f"{i.nome} ({i.quantidade}): {i.posologia}" for i in itens)


def _faltas(tipo, emitente, pessoa, dados, itens):
    """Dados que a norma exige no papel. Sem eles o documento não sai."""
    if tipo != "comparecimento" and not emitente["conselho"]:
        yield "Preencha o registro no conselho no cadastro do profissional."
    if tipo != "controle_especial":
        return
    if not (emitente["endereco"] and emitente["telefone"]):
        yield "Preencha endereço e telefone no cadastro do estabelecimento."
    if not (pessoa.cpf or dados.get("passaporte")):
        yield "A receita de controle especial exige CPF do paciente, ou passaporte se for estrangeiro."
    if not itens:
        yield "Informe ao menos uma substância."


@com_permissao(PERMISSAO)
def novo(request, pk, tipo):
    pessoa = _pessoa(request, pk)
    if tipo not in TIPOS or not _pode_emitir(request, pessoa, tipo):
        return negar(request, "documento não permitido para este profissional ou sem atendimento aberto")
    lotacao = minha_lotacao(request.user) if pode(request.user, "prontuario.ver") else None
    cbo = lotacao.cbo if lotacao else ""
    opcoes, iniciais = {}, {}
    if tipo == "receita":
        opcoes["enfermeiro"] = cbo.startswith(regras.ENFERMEIRO)
        iniciais["itens"] = _receita_de_hoje(request, pessoa)
    elif tipo == "controle_especial" and pessoa.domicilio:
        iniciais["endereco"] = str(pessoa.domicilio)
    enviado = request.POST or None
    form = forms.FORMULARIOS[tipo](enviado, initial=iniciais, **opcoes)
    itens = forms.ItensControlados(enviado, prefix="itens") if tipo == "controle_especial" else None
    validos = enviado and all([form.is_valid(), itens is None or itens.is_valid()])
    if validos:
        linhas = [f for f in itens.forms if f.cleaned_data] if itens else []
        dados = dict(form.cleaned_data)
        if itens:
            dados["itens"] = [f.cleaned_data for f in linhas]
            if any(f.acima_do_limite() for f in linhas) and not dados.get("justificativa"):
                form.add_error("justificativa", "Acima de 60 dias (180 para anticonvulsivante) é preciso justificar.")
        retrato = _retrato(request, pessoa, lotacao, dados)
        for falta in _faltas(tipo, retrato["emitente"], pessoa, dados, linhas):
            form.add_error(None, falta)
        if not form.errors:
            documento = models.Documento.objects.create(
                municipio_id=request.user.municipio_id,
                pessoa=pessoa,
                estabelecimento=unidade(request.user),
                profissional=lotacao.profissional if lotacao else None,
                cbo=cbo,
                tipo=tipo,
                titulo=titulo(tipo, cbo),
                conteudo=json.dumps(retrato, ensure_ascii=False),
                autor_login=request.user.username,
            )
            registrar(request, "emitiu_documento", pessoa, detalhe=f"{tipo} {documento.pk}")
            return redirect("doc_imprimir", pk=documento.pk)
    registrar(request, "abriu_documento", pessoa, detalhe=tipo)
    contexto = {"p": pessoa, "tipo": TIPOS[tipo], "nome": titulo(tipo, cbo), "form": form, "itens": itens}
    return render(request, "documentos/novo.html", contexto)


def _documento(request, pk):
    documento = get_object_or_404(models.Documento, pk=pk, municipio_id=request.user.municipio_id)
    clinico = pode(request.user, "prontuario.ver") and ve_prontuario(request, documento.pessoa)
    da_recepcao = documento.tipo == "comparecimento" and _compareceu_hoje(request, documento.pessoa)
    meu = documento.autor_login == request.user.username
    return (documento, meu) if (clinico or da_recepcao) else (None, False)


@com_permissao(PERMISSAO)
def imprimir(request, pk):
    documento, meu = _documento(request, pk)
    if documento is None:
        return negar(request, "sem atendimento aberto deste cidadão")
    d = documento.dados
    antimicrobiano = d["campos"].get("antimicrobiano")
    vias = [""]
    if documento.tipo == "controle_especial":
        vias = ["1ª via: retenção da farmácia ou drogaria", "2ª via: orientação ao paciente"]
    elif antimicrobiano:
        vias = ["1ª via: retenção da farmácia", "2ª via: paciente"]
    registrar(request, "imprimiu_documento", documento.pessoa, detalhe=f"{documento.tipo} {documento.pk}")
    contexto = {"doc": documento, "d": d, "vias": vias, "meu": meu, "cancelar": forms.CancelarForm()}
    return render(request, "documentos/imprimir.html", contexto)


@require_POST
@com_permissao(PERMISSAO)
def cancelar(request, pk):
    documento, meu = _documento(request, pk)
    if documento is None or not meu:
        return negar(request, "só quem emitiu cancela o documento")
    form = forms.CancelarForm(request.POST)
    if form.is_valid() and not documento.cancelado_em:
        documento.cancelado_em, documento.cancelado_motivo = timezone.now(), form.cleaned_data["motivo"]
        documento.save(update_fields=["cancelado_em", "cancelado_motivo"])
        registrar(request, "cancelou_documento", documento.pessoa, detalhe=f"{documento.tipo} {documento.pk}")
    else:
        messages.error(request, "Informe o motivo com pelo menos 10 caracteres.")
    return redirect("doc_imprimir", pk=documento.pk)

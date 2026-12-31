from django import forms

from aps.forms import MEDIDAS, Codigo, conferir_medicoes
from aps.forms import _formulario as formulario
from aps.models import cid as formato_cid
from nucleo.forms import DoMunicipioForm
from nucleo.models import Estabelecimento

from . import models

UNIDADES_COM_LEITO = ["hospital", "urgencia"]


def campo_cid(rotulo="CID-10", obrigatorio=False):
    return Codigo(label=rotulo, tabela="cid", max_length=5, required=obrigatorio, validators=[formato_cid])


class ChegadaForm(forms.Form):
    meio = forms.ChoiceField(label="Como chegou", choices=models.Passagem.Meio.choices)


class ClassificacaoForm(formulario(models.Passagem, ["meio", "queixa", *MEDIDAS, "classificacao"])):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["queixa"].required = True
        self.fields["classificacao"].required = True
        self.fields["classificacao"].widget = forms.RadioSelect()
        self.fields["classificacao"].choices = models.Passagem.Classificacao.choices

    def clean(self):
        dados = super().clean()
        conferir_medicoes(self, dados)
        return dados


class AtendimentoForm(formulario(models.Passagem, ["avaliacao", "conduta", "orientacoes"])):
    cid = campo_cid()
    acao = forms.ChoiceField(
        label="O que fazer agora",
        choices=[
            ("salvar", "Só salvar"),
            ("observacao", "Manter em observação"),
            *models.Passagem.Desfecho.choices,
        ],
    )
    leito = forms.ModelChoiceField(models.Leito.objects.none(), required=False, label="Leito (se internar)")

    def __init__(self, *args, leitos, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["leito"].queryset = leitos
        self.fields["cid"].initial = self.instance.cid

    def clean(self):
        d = super().clean()
        acao = d.get("acao")
        if acao in ("alta", "internacao", "transferencia", "obito"):
            for campo in ("avaliacao", "cid"):
                if not d.get(campo) and campo not in self.errors:
                    self.add_error(campo, "Obrigatório para este desfecho.")
        if acao == "internacao" and not d.get("leito"):
            self.add_error("leito", "Escolha um leito livre.")
        self.instance.cid = d.get("cid") or ""
        return d


class InternarForm(formulario(models.Internacao, ["motivo"])):
    cid = campo_cid("CID-10 da internação", True)
    leito = forms.ModelChoiceField(models.Leito.objects.none())

    def __init__(self, *args, leitos, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["leito"].queryset = leitos


EvolucaoForm = formulario(models.Evolucao, ["texto", "prescricao", *MEDIDAS])


class _Evolucao(EvolucaoForm):
    def clean(self):
        dados = super().clean()
        conferir_medicoes(self, dados)
        return dados


EvolucaoForm = _Evolucao


class AltaForm(formulario(models.Internacao, ["saida", "resumo", "orientacoes"])):
    cid_alta = campo_cid("CID-10 principal da alta", True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["saida"].required = True
        self.fields["resumo"].required = True


class LeitoForm(DoMunicipioForm):
    class Meta:
        model = models.Leito
        fields = ["estabelecimento", "nome", "setor", "ativo"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["estabelecimento"].queryset = Estabelecimento.objects.filter(
            municipio_id=self.instance.municipio_id, tipo__in=UNIDADES_COM_LEITO, ativo=True
        )


ContatoForm = formulario(models.Contato, ["texto"])

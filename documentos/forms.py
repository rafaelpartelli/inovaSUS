from django import forms
from django.utils import timezone

from nucleo import models as nm
from nucleo.forms import Data

UNIDADES = ["", "um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez", "onze", "doze",
            "treze", "quatorze", "quinze", "dezesseis", "dezessete", "dezoito", "dezenove"]  # fmt: skip
DEZENAS = ["", "", "vinte", "trinta", "quarenta", "cinquenta", "sessenta", "setenta", "oitenta", "noventa"]
CENTENAS = ["", "cento", "duzentos", "trezentos", "quatrocentos", "quinhentos", "seiscentos", "setecentos",
            "oitocentos", "novecentos"]  # fmt: skip


def por_extenso(n):
    """De 1 a 999, para a quantidade da receita."""
    if n == 100:
        return "cem"
    centena, resto = divmod(n, 100)
    partes = [CENTENAS[centena]]
    if resto < 20:
        partes.append(UNIDADES[resto])
    else:
        dezena, unidade = divmod(resto, 10)
        partes += [DEZENAS[dezena], UNIDADES[unidade]]
    return " e ".join(p for p in partes if p)


def _texto(rotulo, linhas=4, obrigatorio=True, limite=3000, **extra):
    return forms.CharField(
        label=rotulo, max_length=limite, required=obrigatorio, widget=forms.Textarea(attrs={"rows": linhas}), **extra
    )


class _ComCid(forms.Form):
    cid = forms.RegexField(
        r"^[A-Za-z][0-9]{2}\.?[0-9A-Za-z]?$",
        label="CID-10 (opcional)",
        required=False,
        widget=forms.TextInput(attrs={"data-codigos": "cid"}),
    )
    cid_autorizado = forms.BooleanField(label="O paciente autorizou escrever o CID", required=False)

    def clean(self):
        d = super().clean()
        if d.get("cid"):
            d["cid"] = d["cid"].upper()
            if not d.get("cid_autorizado"):
                self.add_error("cid_autorizado", "Sem a autorização, o CID não pode sair no documento.")
        return d


class AtestadoForm(_ComCid):
    finalidade = forms.CharField(label="Finalidade", max_length=200, initial="Afastamento das atividades")
    inicio = forms.DateField(label="A partir de", widget=Data, initial=timezone.localdate)
    dias = forms.IntegerField(label="Dias de afastamento", min_value=1, max_value=365, required=False)
    texto = _texto("Observações", obrigatorio=False, limite=1500)


class ComparecimentoForm(forms.Form):
    data = forms.DateField(label="Data", widget=Data, initial=timezone.localdate)
    chegada = forms.TimeField(label="Das", widget=forms.TimeInput(attrs={"type": "time"}, format="%H:%M"))
    saida = forms.TimeField(label="Até", widget=forms.TimeInput(attrs={"type": "time"}, format="%H:%M"))
    acompanhante = forms.CharField(label="Acompanhante (se houver)", max_length=160, required=False)

    def clean(self):
        d = super().clean()
        if d.get("chegada") and d.get("saida") and d["saida"] <= d["chegada"]:
            self.add_error("saida", "A saída precisa ser depois da chegada.")
        if d.get("data") and d["data"] > timezone.localdate():
            self.add_error("data", "A declaração não pode ser de data futura.")
        return d


class ReceitaForm(forms.Form):
    itens = _texto("Medicamentos: um por linha, com nome, dose, quantidade e como usar", linhas=7)
    antimicrobiano = forms.BooleanField(label="Tem antimicrobiano (sai em 2 vias, vale 10 dias)", required=False)
    protocolo = forms.CharField(
        label="Protocolo que autoriza a prescrição (enfermeiro)", max_length=200, required=False
    )
    orientacoes = _texto("Orientações", linhas=2, obrigatorio=False, limite=800)

    def __init__(self, *args, enfermeiro=False, **kwargs):
        super().__init__(*args, **kwargs)
        if enfermeiro:
            self.fields["protocolo"].required = True
        else:
            del self.fields["protocolo"]


class ItemControladoForm(forms.Form):
    substancia = forms.CharField(label="Substância (nome genérico) e concentração", max_length=160)
    forma = forms.CharField(label="Forma farmacêutica", max_length=60)
    quantidade = forms.IntegerField(label="Quantidade", min_value=1, max_value=999)
    posologia = forms.CharField(label="Como usar", max_length=200)
    dias = forms.IntegerField(label="Dias de tratamento", min_value=1, max_value=180)
    anticonvulsivante = forms.BooleanField(label="Anticonvulsivante ou antiparkinsoniano", required=False)

    def clean(self):
        d = super().clean()
        if d.get("quantidade"):
            d["extenso"] = por_extenso(d["quantidade"])
        return d

    def acima_do_limite(self):
        d = self.cleaned_data
        return d.get("dias", 0) > (180 if d.get("anticonvulsivante") else 60)


# No máximo três substâncias por receita (Portaria 344/1998, art. 57).
ItensControlados = forms.formset_factory(ItemControladoForm, extra=3, max_num=3, validate_max=True)


class ControleForm(forms.Form):
    endereco = forms.CharField(label="Endereço completo do paciente", max_length=200)
    passaporte = forms.CharField(label="Passaporte (estrangeiro sem CPF)", max_length=20, required=False)
    justificativa = _texto(
        "Justificativa com CID ou diagnóstico (se passar do limite)", linhas=2, obrigatorio=False, limite=500
    )


class EncaminhamentoForm(_ComCid):
    destino = forms.CharField(label="Encaminhar para", max_length=120)
    prioridade = forms.ChoiceField(
        choices=[("Eletiva", "Eletiva"), ("Prioritária", "Prioritária"), ("Urgente", "Urgente")]
    )
    motivo = _texto("Motivo", linhas=3)
    resumo = _texto("Resumo clínico, exames e conduta já feita", linhas=5, obrigatorio=False)


class LaudoForm(_ComCid):
    finalidade = forms.CharField(label="Finalidade e a quem se destina", max_length=200)
    historico = _texto("Histórico e procedimentos realizados", linhas=5)
    analise = _texto("Análise e evolução", linhas=5, obrigatorio=False)
    conclusao = _texto("Conclusão", linhas=4)


class OrientacoesForm(forms.Form):
    assunto = forms.CharField(label="Assunto", max_length=120)
    texto = _texto("Orientações, em linguagem simples", linhas=8)
    alerta = _texto("Procure o serviço se", linhas=3, obrigatorio=False, limite=800)
    retorno = forms.CharField(label="Retorno", max_length=120, required=False)


FORMULARIOS = {
    "atestado": AtestadoForm,
    "comparecimento": ComparecimentoForm,
    "receita": ReceitaForm,
    "controle_especial": ControleForm,
    "encaminhamento": EncaminhamentoForm,
    "laudo": LaudoForm,
    "orientacoes": OrientacoesForm,
}


class CancelarForm(forms.Form):
    motivo = forms.CharField(label="Motivo do cancelamento", min_length=10, max_length=200)


SEXO = dict(nm.Pessoa.Sexo.choices)

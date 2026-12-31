from django import forms
from django.utils import timezone
from django.utils.text import capfirst

from nucleo.forms import Data, DoMunicipioForm
from nucleo.models import Profissional

from . import codigos, models, odonto, tabelas


class Codigo(forms.CharField):
    """Aceita o código digitado em minúsculas."""

    def __init__(self, *args, tabela="", **kwargs):
        self.tabela = tabela
        super().__init__(*args, **kwargs)
        if tabela:
            self.widget.attrs["data-codigos"] = tabela

    def to_python(self, value):
        return super().to_python(value).upper().replace(".", "")

    def validate(self, value):
        super().validate(value)
        # Só confere a existência quando a tabela oficial está carregada.
        conhecidos = codigos.tabela(self.tabela) if self.tabela else {}
        if value and conhecidos and value not in conhecidos:
            raise forms.ValidationError("Código não encontrado na tabela.")


def _formulario(modelo, campos):
    def campo_texto(campo, **kwargs):
        if campo.name in ("ciap", "motivo_ciap", "cid"):
            tabela = "cid" if campo.name == "cid" else "ciap"
            return Codigo(
                label=capfirst(campo.verbose_name),
                tabela=tabela,
                max_length=campo.max_length + 1,
                required=not campo.blank,
            )
        if isinstance(campo, models.CampoCifrado):
            linhas = 4 if campo.max_length > 500 else 1
            widget = forms.Textarea(attrs={"rows": linhas}) if linhas > 1 else forms.TextInput
            kwargs.update(widget=widget, max_length=campo.max_length)
        return campo.formfield(**kwargs)

    return forms.modelform_factory(modelo, form=DoMunicipioForm, fields=campos, formfield_callback=campo_texto)


MEDIDAS = [
    "peso",
    "altura",
    "pa_sistolica",
    "pa_diastolica",
    "frequencia_cardiaca",
    "frequencia_respiratoria",
    "temperatura",
    "saturacao",
    "glicemia",
    "glicemia_momento",
    "circunferencia_abdominal",
    "perimetro_panturrilha",
    "perimetro_cefalico",
]
IDENTIFICACAO = ["tipo_atendimento", "local", "participacao", "modalidade_ad"]
GESTACAO = ["dum", "idade_gestacional", "gravidez_planejada", "gestas_previas", "partos"]
OBJETIVO = ["objetivo", "vacina_em_dia", "aleitamento", *GESTACAO, *MEDIDAS]


def conferir_medicoes(form, dados):
    if bool(dados.get("pa_sistolica")) != bool(dados.get("pa_diastolica")):
        form.add_error("pa_diastolica", "Informe a pressão sistólica e a diastólica.")
    if dados.get("glicemia") and not dados.get("glicemia_momento"):
        form.add_error("glicemia_momento", "Informe o momento da coleta.")


CAMPOS_ESCUTA = ["queixa", "ciap", *MEDIDAS, "risco", "orientacoes", "desfecho"]


class _Escuta(_formulario(models.EscutaInicial, CAMPOS_ESCUTA)):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["risco"].widget = forms.RadioSelect()
        self.fields["risco"].choices = models.EscutaInicial.Risco.choices
        self.fields["desfecho"].widget = forms.RadioSelect()
        self.fields["desfecho"].choices = models.EscutaInicial.Desfecho.choices

    def clean(self):
        dados = super().clean()
        conferir_medicoes(self, dados)
        if dados.get("desfecho") == "liberado":
            if dados.get("risco") in ("1", "2"):
                self.add_error("desfecho", "Risco alto ou intermediário precisa de atendimento.")
            if not dados.get("orientacoes"):
                self.add_error("orientacoes", "Registre a orientação dada antes de liberar.")
        return dados


EscutaForm = _Escuta

_RegistroBase = _formulario(
    models.Registro,
    [*IDENTIFICACAO, "motivo_ciap", "subjetivo", *OBJETIVO, "avaliacao", "plano", "ficou_em_observacao"],
)


class RegistroForm(_RegistroBase):
    condutas = forms.MultipleChoiceField(
        label="Conduta / desfecho", choices=tabelas.CONDUTA, widget=forms.CheckboxSelectMultiple, required=False
    )

    def __init__(self, *args, pessoa, **kwargs):
        super().__init__(*args, **kwargs)
        # Campos que o leiaute não aceita para este cidadão não aparecem.
        if pessoa.sexo == "M" or (pessoa.idade is not None and pessoa.idade < 9):
            for nome in GESTACAO:
                del self.fields[nome]
        if pessoa.idade is not None and pessoa.idade > 5:
            del self.fields["aleitamento"]

    def clean(self):
        dados = super().clean()
        conferir_medicoes(self, dados)
        if dados.get("dum") and dados["dum"] > timezone.localdate():
            self.add_error("dum", "A data não pode ser futura.")
        return dados


def conferir_sigtap(codigo):
    if codigo.isdigit() and codigo not in codigos.tabela("sigtap"):
        raise forms.ValidationError("Procedimento não encontrado na tabela SIGTAP.")
    return codigo


class ProblemaAvaliadoForm(forms.Form):
    avaliado = forms.BooleanField(label="Avaliado hoje", required=False)
    descricao = forms.CharField(label="Problema ou condição", max_length=300, required=False)
    ciap = Codigo(label="CIAP-2", tabela="ciap", max_length=3, required=False, validators=[models.ciap])
    cid = Codigo(label="CID-10", tabela="cid", max_length=5, required=False, validators=[models.cid])
    situacao = forms.ChoiceField(label="Situação", choices=tabelas.SITUACAO_PROBLEMA, initial="0", required=False)
    data_inicio = forms.DateField(label="Início", required=False, widget=Data)
    data_fim = forms.DateField(label="Fim", required=False, widget=Data)

    def clean(self):
        d = super().clean()
        if d.get("avaliado") and not (d.get("ciap") or d.get("cid") or "ciap" in self.errors or "cid" in self.errors):
            raise forms.ValidationError("Problema avaliado precisa de CIAP-2 ou CID-10.")
        # Linha nova escrita e não marcada seria descartada em silêncio.
        escrito = any(d.get(n) for n in ("descricao", "ciap", "cid", "data_inicio", "data_fim"))
        if self.empty_permitted and escrito and not d.get("avaliado"):
            self.add_error("avaliado", "Marque para gravar este problema.")
        d["situacao"] = d.get("situacao") or "0"
        if d["situacao"] == "2" and not d.get("data_fim"):
            self.add_error("data_fim", "Informe quando o problema foi resolvido.")
        return d


class _Problemas(forms.BaseFormSet):
    def clean(self):
        for chave in ("ciap", "cid"):
            codigos = [f.cleaned_data.get(chave) for f in self.forms if f.cleaned_data.get("avaliado")]
            codigos = [c for c in codigos if c]
            if len(codigos) != len(set(codigos)):
                raise forms.ValidationError("O mesmo código foi avaliado duas vezes.")


class ExameForm(forms.Form):
    codigo = forms.RegexField(
        r"^([0-9]{10}|ABEX[0-9]{3})$",
        label="Exame (SIGTAP ou código AB)",
        widget=forms.TextInput(attrs={"data-codigos": "exame"}),
        error_messages={"invalid": "Use os 10 números do SIGTAP ou um código ABEX."},
    )
    solicitado = forms.BooleanField(label="Solicitado", required=False)
    avaliado = forms.BooleanField(label="Avaliado", required=False)
    resultado = forms.CharField(label="Resultado", max_length=200, required=False)

    def clean_codigo(self):
        return conferir_sigtap(self.cleaned_data["codigo"])

    def clean(self):
        d = super().clean()
        if not (d.get("solicitado") or d.get("avaliado")):
            raise forms.ValidationError("Marque se o exame foi solicitado, avaliado ou os dois.")
        return d


class ProcedimentoForm(forms.Form):
    codigo = forms.RegexField(
        r"^[0-9]{10}$",
        label="Procedimento (SIGTAP)",
        widget=forms.TextInput(attrs={"data-codigos": "procedimento"}),
        error_messages={"invalid": "Use os 10 números do SIGTAP, sem pontos."},
    )

    def clean_codigo(self):
        return conferir_sigtap(self.cleaned_data["codigo"])


class MedicamentoForm(forms.Form):
    nome = forms.CharField(
        label="Medicamento", max_length=200, widget=forms.TextInput(attrs={"list": "medicamentos-da-rede"})
    )
    catmat = forms.CharField(label="Código CATMAT", max_length=20, required=False)
    via = forms.CharField(label="Via", max_length=60, required=False)
    dose = forms.CharField(label="Dose", max_length=100)
    posologia = forms.CharField(label="Posologia", max_length=200, required=False)
    uso_continuo = forms.BooleanField(label="Uso contínuo", required=False)
    dose_unica = forms.BooleanField(label="Dose única", required=False)
    inicio = forms.DateField(label="Início", required=False, widget=Data)
    duracao_dias = forms.IntegerField(label="Duração (dias)", min_value=1, max_value=999, required=False)
    quantidade = forms.IntegerField(label="Quantidade", min_value=1, max_value=999)

    def clean(self):
        d = super().clean()
        if d.get("uso_continuo") and d.get("dose_unica"):
            raise forms.ValidationError("Uso contínuo e dose única não combinam.")
        return d


class EncaminhamentoForm(forms.Form):
    especialidade = forms.ChoiceField(label="Especialidade", choices=[("", "---------"), *tabelas.ESPECIALIDADE])
    ciap = Codigo(label="Hipótese CIAP-2", tabela="ciap", max_length=3, required=False, validators=[models.ciap])
    cid = Codigo(label="Hipótese CID-10", tabela="cid", max_length=5, required=False, validators=[models.cid])
    risco = forms.ChoiceField(label="Classificação de risco", choices=tabelas.RISCO_ENCAMINHAMENTO, initial="eletiva")

    def clean(self):
        d = super().clean()
        if bool(d.get("ciap")) == bool(d.get("cid")):
            raise forms.ValidationError("Informe a hipótese em CIAP-2 ou em CID-10, só uma das duas.")
        return d


class IvcfForm(forms.Form):
    resultado = forms.IntegerField(label="Pontuação (0 a 40)", min_value=0, max_value=40, required=False)
    data = forms.DateField(label="Data do resultado", required=False, widget=Data)
    sinais = forms.MultipleChoiceField(
        label="Dimensões alteradas", choices=tabelas.SINAIS_IVCF, widget=forms.CheckboxSelectMultiple, required=False
    )

    def clean(self):
        d = super().clean()
        if d.get("sinais") and d.get("resultado") is None:
            self.add_error("resultado", "Informe a pontuação.")
        if d.get("resultado") is not None and not d.get("data"):
            d["data"] = timezone.localdate()
        return d


class _Lista(forms.BaseFormSet):
    def add_fields(self, form, index):
        super().add_fields(form, index)
        if "DELETE" in form.fields:
            form.fields["DELETE"].label = "Remover esta linha"


def _lista(classe, linhas, remover=True, formset=_Lista):
    return forms.formset_factory(
        classe, formset=formset, extra=linhas, max_num=30, validate_max=True, can_delete=remover
    )


# Nome do bloco: (formulário repetido, linhas em branco)
LISTAS = {
    "problemas": _lista(ProblemaAvaliadoForm, 2, remover=False, formset=_Problemas),
    "exames": _lista(ExameForm, 3),
    "procedimentos": _lista(ProcedimentoForm, 2),
    "medicamentos": _lista(MedicamentoForm, 2),
    "encaminhamentos": _lista(EncaminhamentoForm, 1),
}

AdendoForm = _formulario(models.Adendo, ["texto"])
AlergiaForm = _formulario(models.Alergia, ["substancia", "reacao"])


class DenteForm(forms.Form):
    dentes = forms.TypedMultipleChoiceField(
        choices=[(n, n) for n in odonto.DENTES], coerce=int, error_messages={"required": "Marque ao menos um dente."}
    )
    situacao = forms.ChoiceField(label="Situação", choices=odonto.SITUACOES)
    faces = forms.MultipleChoiceField(choices=odonto.FACES, required=False, widget=forms.CheckboxSelectMultiple)
    observacao = forms.CharField(label="Observação", max_length=500, required=False)


class AgendarForm(forms.Form):
    profissional = forms.ModelChoiceField(Profissional.objects.none())
    inicio = forms.DateTimeField(
        label="Data e hora", widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")
    )

    def __init__(self, *args, profissionais, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["profissional"].queryset = profissionais


TAMANHO_MAXIMO = 5 * 1024 * 1024
# Começo do arquivo: o tipo é conferido pelo conteúdo, não pelo nome.
ASSINATURAS = {b"%PDF-": "application/pdf", b"\xff\xd8\xff": "image/jpeg", b"\x89PNG\r\n\x1a\n": "image/png"}


class AnexoForm(forms.Form):
    descricao = forms.CharField(label="Descrição do arquivo", max_length=200)
    arquivo = forms.FileField(
        label="PDF, JPG ou PNG, até 5 MB", widget=forms.FileInput(attrs={"accept": ".pdf,.jpg,.jpeg,.png"})
    )

    def clean_arquivo(self):
        arquivo = self.cleaned_data["arquivo"]
        if arquivo.size > TAMANHO_MAXIMO:
            raise forms.ValidationError("Arquivo maior que 5 MB.")
        conteudo = arquivo.read()
        tipo = next((t for inicio, t in ASSINATURAS.items() if conteudo.startswith(inicio)), None)
        if not tipo:
            raise forms.ValidationError("Envie um arquivo PDF, JPG ou PNG.")
        return conteudo, tipo


class VacinacaoForm(forms.ModelForm):
    class Meta:
        model = models.Vacinacao
        fields = ["vacina", "dose", "data", "origem", "lote", "fabricante"]
        widgets = {"data": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def __init__(self, *args, pessoa, **kwargs):
        super().__init__(*args, **kwargs)
        self.pessoa = pessoa

    def clean(self):
        dados = super().clean()
        dia, vacina, dose = dados.get("data"), dados.get("vacina"), dados.get("dose")
        if dia and dia > timezone.localdate():
            self.add_error("data", "A data não pode ser no futuro.")
        if dia and self.pessoa.nascimento and dia < self.pessoa.nascimento:
            self.add_error("data", "A data é anterior ao nascimento.")
        if dados.get("origem") == "aplicada":
            if dia and dia != timezone.localdate():
                self.add_error("data", "Dose aplicada agora leva a data de hoje.")
            if not dados.get("lote"):
                self.add_error("lote", "Informe o lote.")
        repetida = self.pessoa.vacinacoes.filter(vacina=vacina, dose=dose, anulada=False)
        if dose not in ("A", "R") and repetida.exists():
            self.add_error("dose", "Esta dose já está no cartão.")
        elif dia and repetida.filter(data=dia).exists():
            self.add_error("dose", "Esta dose já foi registrada nesta data.")
        return dados

from django import forms
from django.utils import timezone
from django.utils.text import capfirst

from nucleo.forms import Data, DoMunicipioForm
from nucleo.models import Profissional

from . import codigos, models, odonto, tabelas


def _opcoes(tabela):
    return [("", "---------"), *tabela]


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
    def __init__(self, *args, classifica=True, **kwargs):
        super().__init__(*args, **kwargs)
        if not classifica:
            # Técnico registra queixa e medidas; não classifica nem libera.
            del self.fields["risco"], self.fields["desfecho"]
            return
        self.fields["risco"].required = True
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
    odonto = False
    condutas = forms.MultipleChoiceField(
        label="Conduta / desfecho", choices=tabelas.CONDUTA, widget=forms.CheckboxSelectMultiple, required=False
    )

    numero_prontuario = forms.RegexField(
        r"^[A-Za-z0-9]*$",
        label="Número do prontuário",
        max_length=30,
        required=False,
        error_messages={"invalid": "Use só letras e números."},
    )
    participacao_convidado = forms.ChoiceField(
        label="Participação de profissional convidado", choices=_opcoes(tabelas.PARTICIPACAO), required=False
    )
    emultis = forms.MultipleChoiceField(
        label="Atuação da eMulti", choices=tabelas.EMULTI, widget=forms.CheckboxSelectMultiple, required=False
    )
    racionalidade = forms.ChoiceField(
        label="Racionalidade em saúde", choices=_opcoes(tabelas.RACIONALIDADE), required=False
    )

    EXTRAS = ["numero_prontuario", "participacao_convidado", "emultis", "racionalidade"]

    def __init__(self, *args, pessoa, **kwargs):
        super().__init__(*args, **kwargs)
        self.pessoa = pessoa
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


class RegistroOdontoForm(RegistroForm):
    """Mesmo prontuário, com os campos da ficha de atendimento odontológico."""

    odonto = True
    condutas = forms.MultipleChoiceField(
        label="Conduta / encaminhamento", choices=tabelas.CONDUTA_ODONTO, widget=forms.CheckboxSelectMultiple,
        required=False,
    )  # fmt: skip
    consulta_odonto = forms.ChoiceField(
        label="Tipo de consulta odontológica", choices=_opcoes(tabelas.CONSULTA_ODONTO), required=False
    )
    vigilancia = forms.MultipleChoiceField(
        label="Vigilância em saúde bucal", choices=tabelas.VIGILANCIA_BUCAL, widget=forms.CheckboxSelectMultiple,
        required=False,
    )  # fmt: skip
    fornecimento = forms.MultipleChoiceField(
        label="Material fornecido", choices=tabelas.FORNECIMENTO_ODONTO, widget=forms.CheckboxSelectMultiple,
        required=False,
    )  # fmt: skip
    gestante = forms.BooleanField(label="Gestante", required=False)
    necessidades_especiais = forms.BooleanField(label="Pessoa com necessidades especiais", required=False)

    EXTRAS = [
        "numero_prontuario",
        "participacao_convidado",
        "consulta_odonto",
        "vigilancia",
        "fornecimento",
        "gestante",
        "necessidades_especiais",
    ]
    FORA_DA_FICHA = ["vacina_em_dia", "aleitamento", *GESTACAO, "modalidade_ad", "ficou_em_observacao"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nome in [*self.FORA_DA_FICHA, "emultis", "racionalidade"]:
            self.fields.pop(nome, None)
        self.fields["tipo_atendimento"].choices = _opcoes(tabelas.TIPO_ATENDIMENTO_ODONTO)
        if self.pessoa.sexo == "M":
            del self.fields["gestante"]
        elif not self.is_bound and "gestante" not in (self.initial or {}):
            self.initial["gestante"] = False

    def clean(self):
        d = super().clean()
        tipo, consulta = d.get("tipo_atendimento"), d.get("consulta_odonto")
        if tipo == "4" and consulta:
            self.add_error("consulta_odonto", "Escuta inicial não tem tipo de consulta.")
        if tipo == "6" and consulta == "2":
            self.add_error("consulta_odonto", "Urgência não é consulta de retorno.")
        condutas = d.get("condutas") or []
        if "15" in condutas and consulta not in ("1", "2"):
            self.add_error("condutas", "Tratamento concluído só vale em primeira consulta ou retorno.")
        if "17" in condutas and consulta in ("1", "2"):
            self.add_error("condutas", "Alta do episódio não vale em primeira consulta ou retorno.")
        return d

    def faltas(self):
        """Exigências do leiaute para finalizar."""
        d = self.cleaned_data
        if d.get("tipo_atendimento") == "2" and not d.get("consulta_odonto"):
            self.add_error("consulta_odonto", "Obrigatório em consulta agendada.")
        if not d.get("vigilancia"):
            self.add_error("vigilancia", "Marque ao menos um item, ou Não identificado.")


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
    quantidade = forms.IntegerField(label="Quantidade", min_value=1, max_value=32, required=False)

    def clean_codigo(self):
        return conferir_sigtap(self.cleaned_data["codigo"])

    def clean(self):
        d = super().clean()
        codigo = d.get("codigo")
        d["quantidade"] = d.get("quantidade") or 1
        if codigo and d["quantidade"] > (maximo := tabelas.MAXIMO_PROCEDIMENTO.get(codigo, 1)):
            self.add_error("quantidade", f"O máximo para este procedimento é {maximo}.")
        return d


class ProcedimentoOdontoForm(ProcedimentoForm):
    def clean_codigo(self):
        codigo = super().clean_codigo()
        aceito = codigo[:2] in ("01", "02", "03", "04") or codigo.startswith("0804")
        if codigo == tabelas.ESCUTA_SIGTAP:
            raise forms.ValidationError("Escuta inicial é informada no tipo de atendimento.")
        if not (aceito or codigo in tabelas.PROCEDIMENTOS_ORTESE):
            raise forms.ValidationError("Este grupo de procedimento não entra na ficha odontológica.")
        return codigo


class MedicamentoForm(forms.Form):
    nome = forms.CharField(
        label="Medicamento", max_length=200, widget=forms.TextInput(attrs={"list": "medicamentos-da-rede"})
    )
    catmat = forms.CharField(label="Código CATMAT", max_length=20, required=False)
    via = forms.ChoiceField(label="Via", choices=_opcoes(tabelas.VIA), required=False)
    dose = forms.CharField(label="Dose", max_length=100)
    dose_unica = forms.BooleanField(label="Dose única", required=False)
    uso_continuo = forms.BooleanField(label="Uso contínuo", required=False)
    frequencia_tipo = forms.ChoiceField(
        label="Tipo de frequência", choices=_opcoes(tabelas.FREQUENCIA_TIPO), required=False
    )
    frequencia = forms.IntegerField(
        label="Frequência (turno, vezes ou horas)", min_value=1, max_value=99, required=False
    )
    frequencia_quantidade = forms.IntegerField(label="A cada", min_value=1, max_value=999, required=False)
    frequencia_unidade = forms.ChoiceField(label="Unidade", choices=_opcoes(tabelas.UNIDADE_TEMPO), required=False)
    dose_manha = forms.CharField(label="Dose pela manhã", max_length=25, required=False)
    dose_tarde = forms.CharField(label="Dose à tarde", max_length=25, required=False)
    dose_noite = forms.CharField(label="Dose à noite", max_length=25, required=False)
    posologia = forms.CharField(label="Orientação", max_length=200, required=False)
    inicio = forms.DateField(label="Início", required=False, widget=Data)
    duracao_dias = forms.IntegerField(label="Duração", min_value=1, max_value=999, required=False)
    duracao_medida = forms.ChoiceField(label="Medida", choices=_opcoes(tabelas.DURACAO_MEDIDA), required=False)
    quantidade = forms.IntegerField(label="Quantidade", min_value=1, max_value=999)

    TURNOS = ("dose_manha", "dose_tarde", "dose_noite")

    def clean(self):
        d = super().clean()
        if d.get("uso_continuo") and d.get("dose_unica"):
            raise forms.ValidationError("Uso contínuo e dose única não combinam.")
        tipo = d.get("frequencia_tipo")
        if d.get("dose_unica"):
            for nome in ("frequencia_tipo", "frequencia_unidade", "duracao_medida", *self.TURNOS):
                d[nome] = ""
            d["frequencia"] = d["frequencia_quantidade"] = d["duracao_dias"] = None
            return d
        if tipo == "3" and (d.get("frequencia_quantidade") or d.get("frequencia_unidade")):
            self.add_error("frequencia_quantidade", "No intervalo em horas, informe só as horas.")
        if tipo == "4" and sum(bool(d.get(n)) for n in self.TURNOS) < 2:
            self.add_error("dose_manha", "Informe a dose em pelo menos dois turnos.")
        if d.get("duracao_medida") == "4":
            d["duracao_dias"] = None
        elif d.get("duracao_dias") and not d.get("duracao_medida"):
            d["duracao_medida"] = "1"
        if d.get("inicio") and d["inicio"] < timezone.localdate():
            self.add_error("inicio", "O início não pode ser anterior ao atendimento.")
        d["inicio"] = d.get("inicio") or timezone.localdate()
        return d


def faltas_do_medicamento(linha):
    """O que o leiaute exige para finalizar e não precisa estar no rascunho."""
    if linha.get("dose_unica"):
        return []
    tipo = linha.get("frequencia_tipo")
    if not tipo:
        return ["tipo de frequência"]
    if tipo in ("1", "2"):
        nomes = {"frequencia": "frequência", "frequencia_quantidade": "a cada", "frequencia_unidade": "unidade"}
    else:
        nomes = {"frequencia": "frequência"} if tipo == "3" else {}
    return [rotulo for campo, rotulo in nomes.items() if not linha.get(campo)]


class EncaminhamentoForm(forms.Form):
    especialidade = forms.ChoiceField(label="Especialidade", choices=_opcoes(tabelas.ESPECIALIDADE))
    ciap = Codigo(label="Hipótese CIAP-2", tabela="ciap", max_length=3, required=False, validators=[models.ciap])
    cid = Codigo(label="Hipótese CID-10", tabela="cid", max_length=5, required=False, validators=[models.cid])
    risco = forms.ChoiceField(label="Classificação de risco", choices=tabelas.RISCO_ENCAMINHAMENTO, initial="eletiva")

    def clean(self):
        d = super().clean()
        if bool(d.get("ciap")) == bool(d.get("cid")):
            raise forms.ValidationError("Informe a hipótese em CIAP-2 ou em CID-10, só uma das duas.")
        return d


class EncaminhamentoOdontoForm(forms.Form):
    especialidade = forms.ChoiceField(label="Especialidade", choices=_opcoes(tabelas.ESPECIALIDADE_ODONTO))
    cid = Codigo(label="Hipótese CID-10", tabela="cid", max_length=5, required=False, validators=[models.cid])
    risco = forms.ChoiceField(label="Classificação de risco", choices=tabelas.RISCO_ENCAMINHAMENTO, initial="eletiva")


class ResultadoExameForm(forms.Form):
    exame = forms.ChoiceField(
        label="Exame com resultado",
        choices=_opcoes([(c, nome) for c, (nome, _) in tabelas.EXAMES_RESULTADO.items()]),
    )
    solicitado_em = forms.DateField(label="Solicitado em", required=False, widget=Data)
    realizado_em = forms.DateField(label="Realizado em", widget=Data)
    resultado_em = forms.DateField(label="Resultado em", required=False, widget=Data)
    valor = forms.CharField(label="Resultado (número ou opção)", max_length=40, required=False)
    semanas = forms.IntegerField(label="Semanas", min_value=0, max_value=42, required=False)
    dias = forms.IntegerField(label="Dias", min_value=0, max_value=6, required=False)
    parto_provavel = forms.DateField(label="Data provável do parto", required=False, widget=Data)

    def clean(self):
        d = super().clean()
        datas = [d.get(n) for n in ("solicitado_em", "realizado_em", "resultado_em")]
        presentes = [x for x in datas if x]
        if presentes != sorted(presentes) or any(x > timezone.localdate() for x in presentes):
            raise forms.ValidationError("Confira as datas: solicitação, realização e resultado, nesta ordem.")
        if d.get("exame"):
            self._conferir_valor(d)
        return d

    def _conferir_valor(self, d):
        aceito = tabelas.EXAMES_RESULTADO[d["exame"]][1]
        valor = (d.get("valor") or "").strip()
        if aceito == "obstetrico":
            if d.get("semanas") is None and not d.get("parto_provavel"):
                self.add_error("semanas", "Informe as semanas ou a data provável do parto.")
            d["valor"] = ""
        elif isinstance(aceito, tuple):
            try:
                numero = float(valor.replace(",", "."))
            except ValueError:
                numero = None
            if numero is None or not aceito[0] <= numero <= aceito[1]:
                self.add_error("valor", f"Informe um número de {aceito[0]} a {aceito[1]}.")
            else:
                d["valor"] = str(numero)
        else:
            opcoes = {nome.lower(): codigo for codigo, nome in aceito}
            codigo = opcoes.get(valor.lower(), valor)
            if codigo not in dict(aceito):
                self.add_error("valor", "Use: " + ", ".join(nome for _, nome in aceito) + ".")
            d["valor"] = codigo


class OciForm(forms.Form):
    codigo = forms.RegexField(
        r"^09[0-9]{8}$",
        label="OCI solicitada (SIGTAP do grupo 09)",
        widget=forms.TextInput(attrs={"data-codigos": "oci"}),
        error_messages={"invalid": "A OCI é um procedimento do grupo 09 do SIGTAP."},
    )

    def clean_codigo(self):
        return conferir_sigtap(self.cleaned_data["codigo"])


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


class _SemRepeticao(_Lista):
    """O leiaute não aceita o mesmo procedimento duas vezes: a quantidade é que muda."""

    def clean(self):
        codigos = [
            f.cleaned_data.get("codigo")
            for f in self.forms
            if f.cleaned_data.get("codigo") and not f.cleaned_data.get("DELETE")
        ]
        if len(codigos) != len(set(codigos)):
            raise forms.ValidationError("Código repetido. Informe uma vez e ajuste a quantidade.")


def _lista(classe, linhas, remover=True, formset=_Lista, maximo=30):
    return forms.formset_factory(
        classe, formset=formset, extra=linhas, max_num=maximo, validate_max=True, can_delete=remover
    )


# Nome do bloco: (formulário repetido, linhas em branco). Os máximos são os do leiaute.
LISTAS = {
    "problemas": _lista(ProblemaAvaliadoForm, 2, remover=False, formset=_Problemas),
    "exames": _lista(ExameForm, 3, maximo=100),
    "resultados": _lista(ResultadoExameForm, 1, maximo=10),
    "procedimentos": _lista(ProcedimentoForm, 2, maximo=20, formset=_SemRepeticao),
    "medicamentos": _lista(MedicamentoForm, 2, maximo=15),
    "encaminhamentos": _lista(EncaminhamentoForm, 1, maximo=10),
    "oci": _lista(OciForm, 1, formset=_SemRepeticao),
}
LISTAS_ODONTO = LISTAS | {
    "procedimentos": _lista(ProcedimentoOdontoForm, 2, maximo=20, formset=_SemRepeticao),
    "encaminhamentos": _lista(EncaminhamentoOdontoForm, 1, maximo=10),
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

from django import forms
from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.db import models as db

from . import models
from .acesso import ESCOLHAS_PERFIL


class Data(forms.DateInput):
    input_type = "date"

    def __init__(self, **kwargs):
        super().__init__(format="%Y-%m-%d", **kwargs)


class DoMunicipioForm(forms.ModelForm):
    """Preenche o município antes de validar e só oferece opções dele."""

    def __init__(self, *args, municipio_id, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.municipio_id = municipio_id
        for nome, campo in self.fields.items():
            if isinstance(campo, forms.ModelChoiceField):
                campo.queryset = campo.queryset.filter(municipio_id=municipio_id)
            if isinstance(campo, forms.DateField):
                campo.widget = Data()
            if nome in ("cpf", "cns"):
                campo.widget.attrs.update(inputmode="numeric", autocomplete="off")
                campo.widget = forms.TextInput(attrs=campo.widget.attrs)


def formulario(modelo, campos):
    def campo_texto(campo, **kwargs):
        if isinstance(campo, db.TextField):
            kwargs["widget"] = forms.TextInput
        return campo.formfield(**kwargs)

    return forms.modelform_factory(modelo, form=DoMunicipioForm, fields=campos, formfield_callback=campo_texto)


CAMPOS_PESSOA = [
    "nome",
    "nome_social",
    "cpf",
    "cns",
    "sem_documento_motivo",
    "nascimento",
    "sexo",
    "raca_cor",
    "etnia",
    "nome_mae",
    "telefone",
    "domicilio",
    "pessoa_com_deficiencia",
    "situacao_de_rua",
]


class PessoaForm(formulario(models.Pessoa, CAMPOS_PESSOA)):
    outra_pessoa = forms.BooleanField(label="Conferi e é outra pessoa", required=False)

    def clean(self):
        dados = super().clean()
        novo = self.instance.pk is None
        self.instance.nome = dados.get("nome") or ""
        self.instance.nascimento = dados.get("nascimento")
        if novo and not dados.get("outra_pessoa") and self.instance.possiveis_duplicados().exists():
            raise forms.ValidationError(
                "Já há cadastro com este nome e nascimento. Busque e confira. "
                'Se for outra pessoa, marque "Conferi e é outra pessoa".'
            )
        return dados


class BuscaForm(forms.Form):
    q = forms.CharField(label="CPF, Cartão SUS ou nome", min_length=3, max_length=160)


class JustificativaForm(forms.Form):
    justificativa = forms.CharField(label="Por que precisa abrir este cadastro?", min_length=15, max_length=300)


class JustificativaProntuarioForm(forms.Form):
    """Consulta ao prontuário fora do atendimento: pelo menos 50 caracteres, sem contar espaços."""

    MINIMO = 50
    justificativa = forms.CharField(
        label="Por que precisa consultar este prontuário? (mínimo de 50 caracteres, sem contar espaços)",
        max_length=500,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def clean_justificativa(self):
        texto = self.cleaned_data["justificativa"]
        escritos = len("".join(texto.split()))
        if escritos < self.MINIMO:
            raise forms.ValidationError(f"Faltam {self.MINIMO - escritos} caracteres (espaços não contam).")
        return texto


class EntrarForm(forms.Form):
    usuario = forms.CharField(label="Usuário", max_length=150)
    senha = forms.CharField(label="Senha", widget=forms.PasswordInput, max_length=200)


class CodigoForm(forms.Form):
    codigo = forms.RegexField(
        r"^[0-9]{6}$",
        label="Código de 6 números",
        widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "one-time-code", "autofocus": True}),
    )


class UsuarioForm(forms.Form):
    usuario = forms.RegexField(r"^[\w.@+-]{3,150}$", label="Usuário")
    nome = forms.CharField(label="Nome completo", max_length=150)
    senha = forms.CharField(label="Senha inicial", widget=forms.PasswordInput)
    perfil = forms.ChoiceField(choices=ESCOLHAS_PERFIL)
    estabelecimento = forms.ModelChoiceField(models.Estabelecimento.objects.none(), required=False)
    area = forms.ChoiceField(
        label="Local de trabalho, se não houver unidade fixa",
        choices=[("", "---------"), ("aps", "APS"), ("hospital", "PS/Hospital")],
        required=False,
    )
    profissional = forms.ModelChoiceField(models.Profissional.objects.none(), required=False)
    cbo = forms.RegexField(r"^\d{6}$", label="CBO, para profissional sem unidade fixa", required=False)

    def __init__(self, *args, municipio_id, **kwargs):
        super().__init__(*args, **kwargs)
        self.municipio_id = municipio_id
        self.fields["senha"].label = f"Senha inicial ({settings.SENHA_MINIMA} caracteres ou mais)"
        for nome in ("estabelecimento", "profissional"):
            modelo = self.fields[nome].queryset.model
            self.fields[nome].queryset = modelo.objects.filter(municipio_id=municipio_id)

    def clean(self):
        dados = super().clean()
        if models.Usuario.objects.filter(username__iexact=dados.get("usuario", "")).exists():
            self.add_error("usuario", "Este usuário já existe.")
        if dados.get("senha"):
            try:
                validate_password(dados["senha"])
            except forms.ValidationError as erro:
                self.add_error("senha", erro)
        atribuicao = models.Atribuicao(
            municipio_id=self.municipio_id,
            perfil=dados.get("perfil", ""),
            estabelecimento=dados.get("estabelecimento"),
            area=dados.get("area", ""),
        )
        try:
            atribuicao.clean()
        except forms.ValidationError as erro:
            self.add_error(None, erro.messages)
        if dados.get("perfil") in ("acs", "medico", "enfermagem", "odontologia", "multiprofissional") and not dados.get(
            "profissional"
        ):
            self.add_error("profissional", "Este perfil precisa estar ligado ao cadastro de profissional.")
        if dados.get("perfil") in ("medico", "enfermagem", "odontologia", "multiprofissional"):
            if not dados.get("estabelecimento") and dados.get("area") and not dados.get("cbo"):
                self.add_error("cbo", "Informe o CBO para assinar os atendimentos.")
        return dados

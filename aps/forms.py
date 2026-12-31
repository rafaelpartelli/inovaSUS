from django import forms

from nucleo.forms import DoMunicipioForm
from nucleo.models import Profissional

from . import models


def _formulario(modelo, campos):
    def campo_texto(campo, **kwargs):
        if isinstance(campo, models.CampoCifrado):
            linhas = 4 if campo.max_length > 500 else 1
            widget = forms.Textarea(attrs={"rows": linhas}) if linhas > 1 else forms.TextInput
            kwargs.update(widget=widget, max_length=campo.max_length)
        return campo.formfield(**kwargs)

    return forms.modelform_factory(modelo, form=DoMunicipioForm, fields=campos, formfield_callback=campo_texto)


MEDIDAS = [
    "pa_sistolica",
    "pa_diastolica",
    "frequencia_cardiaca",
    "frequencia_respiratoria",
    "temperatura",
    "saturacao",
    "glicemia",
    "peso",
    "altura",
]
EscutaForm = _formulario(models.EscutaInicial, ["queixa", "ciap", "risco", *MEDIDAS])
RegistroForm = _formulario(models.Registro, ["subjetivo", "objetivo", "avaliacao", "ciap", "cid", "plano", "conduta"])
AdendoForm = _formulario(models.Adendo, ["texto"])
ProblemaForm = _formulario(models.Problema, ["descricao", "ciap", "cid", "situacao"])
AlergiaForm = _formulario(models.Alergia, ["substancia", "reacao"])


class AgendarForm(forms.Form):
    profissional = forms.ModelChoiceField(Profissional.objects.none())
    inicio = forms.DateTimeField(
        label="Data e hora", widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")
    )

    def __init__(self, *args, profissionais, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["profissional"].queryset = profissionais

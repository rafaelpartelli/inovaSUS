from django import forms

from gestao.models import Insumo
from nucleo.models import Estabelecimento

from .models import ItemPrescrito


class PrescricaoForm(forms.ModelForm):
    nome = forms.CharField(label="Ou escreva o medicamento", max_length=200, required=False)

    class Meta:
        model = ItemPrescrito
        fields = ["insumo", "nome", "posologia", "quantidade", "uso_continuo"]
        labels = {"insumo": "Medicamento da lista"}

    def __init__(self, *args, municipio_id, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["insumo"].queryset = Insumo.objects.filter(
            municipio_id=municipio_id, categoria="medicamento", ativo=True
        )
        self.fields["quantidade"].min_value = 1

    def clean(self):
        d = super().clean()
        if d.get("insumo"):
            d["nome"] = d["insumo"].nome
        elif not d.get("nome"):
            raise forms.ValidationError("Escolha um medicamento da lista ou escreva o nome.")
        if d.get("quantidade") == 0:
            self.add_error("quantidade", "Informe uma quantidade maior que zero.")
        return d


class EnvioForm(forms.Form):
    """Distribuição da CAF para uma unidade, sem pedido."""

    destino = forms.ModelChoiceField(Estabelecimento.objects.none(), label="Unidade de destino")
    insumo = forms.ModelChoiceField(Insumo.objects.none(), label="Item")
    quantidade = forms.IntegerField(min_value=1)

    def __init__(self, *args, caf, **kwargs):
        super().__init__(*args, **kwargs)
        municipio = caf.municipio_id
        self.fields["destino"].queryset = Estabelecimento.objects.filter(municipio_id=municipio, ativo=True).exclude(
            pk=caf.pk
        )
        self.fields["insumo"].queryset = Insumo.objects.filter(municipio_id=municipio, ativo=True)

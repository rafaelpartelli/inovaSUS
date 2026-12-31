from django import forms

from aps.vacinas import VACINAS
from farmacia import regras

from .models import Capacidade, Insumo, Movimento, saldo


class InsumoForm(forms.ModelForm):
    vacina = forms.ChoiceField(label="Imunobiológico", choices=[("", "não é vacina"), *VACINAS], required=False)

    class Meta:
        model = Insumo
        fields = ["nome", "categoria", "apresentacao", "vacina", "catmat", "estoque_minimo"]

    def __init__(self, *args, municipio_id, **kwargs):
        super().__init__(*args, **kwargs)
        self.municipio_id = municipio_id

    def clean_nome(self):
        nome = self.cleaned_data["nome"].strip()
        if Insumo.objects.filter(municipio_id=self.municipio_id, nome__iexact=nome).exists():
            raise forms.ValidationError("Este item já está cadastrado.")
        return nome


class MovimentoForm(forms.ModelForm):
    class Meta:
        model = Movimento
        fields = ["insumo", "tipo", "quantidade", "lote", "validade", "observacao"]
        widgets = {"validade": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, unidade, **kwargs):
        super().__init__(*args, **kwargs)
        self.unidade = unidade
        self.fields["insumo"].queryset = Insumo.objects.filter(municipio_id=unidade.municipio_id, ativo=True)
        self.fields["tipo"].choices = [c for c in Movimento.Tipo.choices if c[0] in Movimento.MANUAIS]

    def clean(self):
        dados = super().clean()
        insumo, tipo, quantidade = dados.get("insumo"), dados.get("tipo"), dados.get("quantidade")
        if quantidade == 0:
            self.add_error("quantidade", "Informe uma quantidade maior que zero.")
        if insumo and tipo and quantidade and tipo not in Movimento.SOMAM:
            disponivel = saldo(Movimento.objects.filter(estabelecimento=self.unidade, insumo=insumo))
            if tipo == "consumo":
                disponivel = regras.disponivel(self.unidade.pk, insumo.pk)
            if quantidade > disponivel:
                self.add_error(
                    "quantidade",
                    f"A unidade tem {disponivel} em estoque dentro da validade."
                    if tipo == "consumo"
                    else f"A unidade tem {disponivel} em estoque.",
                )
        return dados


class CapacidadeForm(forms.ModelForm):
    class Meta:
        model = Capacidade
        fields = ["consultorios", "salas_vacina", "leitos_observacao", "atendimentos_dia"]

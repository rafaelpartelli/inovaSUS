"""Formulários da configuração guiada. Segredo nunca volta para a tela."""

from django import forms

from nucleo.validadores import so_digitos, validar_cns

from . import certificado

AMBIENTES = [("homologacao", "Teste (homologação)"), ("producao", "Produção")]
IA_DO_SERVIDOR = "http://ia:11434"


class GovbrForm(forms.Form):
    GOVBR_AMBIENTE = forms.ChoiceField(label="Ambiente", choices=AMBIENTES)
    GOVBR_CLIENT_ID = forms.CharField(label="Client ID recebido do gov.br", max_length=200, required=False)
    GOVBR_SEGREDO = forms.CharField(
        label="Segredo (deixe em branco para manter)", max_length=500, required=False, widget=forms.PasswordInput
    )

    def valores(self):
        return dict(self.cleaned_data)


class RndsForm(forms.Form):
    RNDS_AMBIENTE = forms.ChoiceField(label="Ambiente", choices=AMBIENTES)
    arquivo = forms.FileField(
        label="Certificado A1 (.pfx ou .p12)", required=False, widget=forms.FileInput(attrs={"accept": ".pfx,.p12"})
    )
    senha = forms.CharField(label="Senha do certificado", max_length=200, required=False, widget=forms.PasswordInput)
    RNDS_CNS = forms.CharField(label="CNS do responsável (opcional)", max_length=20, required=False)

    def clean_RNDS_CNS(self):
        cns = so_digitos(self.cleaned_data["RNDS_CNS"])
        if cns:
            validar_cns(cns)
        return cns

    def clean(self):
        dados = super().clean()
        self.pem = {}
        arquivo = dados.get("arquivo")
        if arquivo:
            if arquivo.size > 100_000:
                self.add_error("arquivo", "Arquivo grande demais para um certificado.")
            else:
                try:
                    cert, chave = certificado.converter(arquivo.read(), dados.get("senha", ""))
                    self.pem = {"RNDS_CERT_PEM": cert, "RNDS_CHAVE_PEM": chave}
                except ValueError as erro:
                    self.add_error("arquivo", str(erro))
        return dados

    def valores(self):
        d = self.cleaned_data
        return {"RNDS_AMBIENTE": d["RNDS_AMBIENTE"], "RNDS_CNS": d["RNDS_CNS"], **self.pem}


class CentralizadoresForm(forms.Form):
    CENTRALIZADOR_NACIONAL = forms.CharField(label="Endereço nacional (https://)", max_length=300, required=False)
    CENTRALIZADOR_ESTADUAL = forms.CharField(label="Endereço estadual (https://)", max_length=300, required=False)

    def clean(self):
        dados = super().clean()
        for campo, valor in dados.items():
            if valor and not valor.startswith("https://"):
                self.add_error(campo, "O endereço precisa começar com https://.")
        return dados

    def valores(self):
        # Campo apagado na tela remove o endereço.
        return {c: v or None for c, v in self.cleaned_data.items()}


class IaForm(forms.Form):
    usar = forms.BooleanField(label="Usar o modelo instalado neste servidor", required=False)
    IA_MODELO = forms.RegexField(r"^[A-Za-z0-9._:\-]*$", label="Modelo", max_length=60, required=False)

    def valores(self):
        return {
            "IA_URL": IA_DO_SERVIDOR if self.cleaned_data["usar"] else None,
            "IA_MODELO": self.cleaned_data["IA_MODELO"],
        }


class CnesForm(forms.Form):
    arquivo = forms.FileField(label="XML do CNES (.xml ou .zip)", widget=forms.FileInput(attrs={"accept": ".xml,.zip"}))
    encerrar = forms.BooleanField(label="Encerrar lotações que não constam no arquivo", required=False)

    def clean_arquivo(self):
        arquivo = self.cleaned_data["arquivo"]
        if arquivo.size > 30 * 1024 * 1024:
            raise forms.ValidationError("Arquivo maior que 30 MB. Envie compactado em .zip.")
        return arquivo

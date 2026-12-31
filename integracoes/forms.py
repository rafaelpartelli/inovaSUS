"""Formulários da configuração guiada. Segredo nunca volta para a tela."""

from django import forms

from nucleo.validadores import so_digitos, validar_cns

from . import certificado, ia

AMBIENTES = [("homologacao", "Teste (homologação)"), ("producao", "Produção")]


class GovbrForm(forms.Form):
    GOVBR_AMBIENTE = forms.ChoiceField(label="Ambiente", choices=AMBIENTES)
    GOVBR_CLIENT_ID = forms.CharField(label="Client ID recebido do gov.br", max_length=200, required=False)
    GOVBR_SEGREDO = forms.CharField(
        label="Segredo (deixe em branco para manter)", max_length=500, required=False, widget=forms.PasswordInput
    )

    def valores(self):
        return dict(self.cleaned_data)


class PgpForm(forms.Form):
    nome = forms.RegexField(r"^[\w .'\-]+$", label="Nome do responsável técnico", max_length=80)
    email = forms.EmailField(label="E-mail institucional", max_length=120)
    substituir = forms.BooleanField(
        label="Substituir a chave já gerada (o pedido em andamento terá de usar a nova)", required=False
    )


class CredencialForm(forms.Form):
    anexo = forms.FileField(
        label="Arquivo .gpg recebido do gov.br", widget=forms.FileInput(attrs={"accept": ".gpg,.asc,.pgp"})
    )

    def clean_anexo(self):
        anexo = self.cleaned_data["anexo"]
        if anexo.size > 100_000:
            raise forms.ValidationError("Arquivo grande demais para uma credencial.")
        return anexo


class RndsForm(forms.Form):
    RNDS_AMBIENTE = forms.ChoiceField(label="Ambiente", choices=AMBIENTES)
    arquivo = forms.FileField(
        label="Certificado do e-Gestor ou A1 (.pfx ou .p12)",
        required=False,
        widget=forms.FileInput(attrs={"accept": ".pfx,.p12"}),
    )
    senha = forms.CharField(label="Senha do certificado", max_length=200, required=False, widget=forms.PasswordInput)
    RNDS_CNS = forms.CharField(label="CNS do responsável (opcional)", max_length=20, required=False)
    RNDS_SOLICITANTE = forms.RegexField(
        r"^[\w.\-]*$", label="Identificador do solicitante, do e-Gestor (opcional)", max_length=60, required=False
    )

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
        campos = ("RNDS_AMBIENTE", "RNDS_CNS", "RNDS_SOLICITANTE")
        return {**{c: d[c] for c in campos}, **self.pem}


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
    IA_CHAVE = forms.CharField(
        label="Chave de API (deixe em branco para manter)",
        max_length=300,
        required=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    remover = forms.BooleanField(label="Remover a chave gravada", required=False)

    def clean_IA_CHAVE(self):
        chave = self.cleaned_data["IA_CHAVE"].strip()
        if chave and not ia.provedor(chave):
            raise forms.ValidationError("Chave não reconhecida. Use uma chave da Anthropic, OpenAI ou Google.")
        return chave

    def valores(self):
        return {"IA_CHAVE": None if self.cleaned_data["remover"] else self.cleaned_data["IA_CHAVE"]}


class CnesForm(forms.Form):
    arquivo = forms.FileField(label="XML do CNES (.xml ou .zip)", widget=forms.FileInput(attrs={"accept": ".xml,.zip"}))
    encerrar = forms.BooleanField(label="Encerrar lotações que não constam no arquivo", required=False)

    def clean_arquivo(self):
        arquivo = self.cleaned_data["arquivo"]
        if arquivo.size > 30 * 1024 * 1024:
            raise forms.ValidationError("Arquivo maior que 30 MB. Envie compactado em .zip.")
        return arquivo

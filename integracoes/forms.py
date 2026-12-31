"""Formulários da configuração guiada. Segredo nunca volta para a tela."""

from urllib.parse import urlsplit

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
    IA_SERVICO = forms.ChoiceField(
        label="Serviço",
        required=False,
        choices=[("", "Reconhecer pela chave"), *[(c, d[0]) for c, d in ia.SERVICOS.items()]],
    )
    IA_MODELO = forms.RegexField(
        r"^[\w.:/@+-]+$", label="Modelo (em branco usa o padrão do serviço)", max_length=120, required=False
    )
    IA_URL = forms.CharField(label="Endereço (só para Ollama ou outro servidor)", max_length=300, required=False)
    IA_CHAVE = forms.CharField(
        label="Chave de API (deixe em branco para manter)",
        max_length=300,
        required=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    remover = forms.BooleanField(label="Desligar o assistente e apagar a chave", required=False)

    def __init__(self, *args, atual=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.atual = atual

    def clean(self):
        d = super().clean()
        if d.get("remover") or self.errors:
            return d
        antes = self.atual
        antiga = antes.IA_CHAVE if antes else ""
        chave = d["IA_CHAVE"].strip()
        servico = d["IA_SERVICO"] or ia.provedor(chave or antiga)
        if not servico:
            self.add_error("IA_SERVICO", "Chave não reconhecida. Escolha o serviço ou cole outra chave.")
            return d
        _, url, padrao = ia.SERVICOS[servico]
        if servico in ("ollama", "compativel"):
            url = d["IA_URL"].strip().rstrip("/") or (ia.OLLAMA if servico == "ollama" else "")
            partes = urlsplit(url)
            if partes.scheme not in ("http", "https") or not partes.hostname or partes.username:
                self.add_error("IA_URL", "Informe o endereço, começando com http:// ou https://.")
                return d
        local = servico in ("ollama", "compativel") and ia.endereco_local(url)
        if servico == "ollama" and not local:
            self.add_error("IA_URL", "O Ollama só pode ficar neste servidor ou na rede interna.")
        elif not local and not url.startswith("https://"):
            self.add_error("IA_URL", "Fora da rede interna o endereço precisa começar com https://.")
        # A chave e o modelo gravados só valem para o mesmo destino: nunca seguem para outro servidor.
        anterior = ia.destino(antes) if antes else ("", "", "")
        mesmo = anterior[:2] == (servico, url.rstrip("/"))
        manter = bool(antiga and mesmo and not chave)
        if not local and not (chave or manter):
            self.add_error("IA_CHAVE", "Informe a chave de API deste serviço.")
        modelo = d["IA_MODELO"] or (anterior[2] if mesmo else "") or padrao
        if not modelo:
            self.add_error("IA_MODELO", "Informe o nome do modelo.")
        d.update(IA_SERVICO=servico, IA_MODELO=modelo, IA_CHAVE=chave if chave or manter else None)
        d["IA_URL"] = url if servico in ("ollama", "compativel") else None
        return d

    def valores(self):
        campos = ("IA_SERVICO", "IA_MODELO", "IA_URL", "IA_CHAVE")
        if self.cleaned_data["remover"]:
            return dict.fromkeys(campos)
        return {c: self.cleaned_data[c] for c in campos}


class CnesForm(forms.Form):
    arquivo = forms.FileField(label="XML do CNES (.xml ou .zip)", widget=forms.FileInput(attrs={"accept": ".xml,.zip"}))
    encerrar = forms.BooleanField(label="Encerrar lotações que não constam no arquivo", required=False)

    def clean_arquivo(self):
        arquivo = self.cleaned_data["arquivo"]
        if arquivo.size > 30 * 1024 * 1024:
            raise forms.ValidationError("Arquivo maior que 30 MB. Envie compactado em .zip.")
        return arquivo

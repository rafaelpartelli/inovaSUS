"""Fase 1, APS: agenda, lista de atendimento, escuta inicial e prontuário SOAP.

Texto clínico é cifrado no banco. Códigos CIAP-2 e CID-10 ficam abertos para os
indicadores. Registro finalizado não muda: correção entra como adendo.
"""

import json
from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from nucleo.cripto import CampoCifrado
from nucleo.models import DoMunicipio, Estabelecimento, Pessoa, Profissional

from . import codigos, odonto, tabelas, vacinas

# Formato aqui. A existência do código é conferida no formulário, contra as tabelas de aps/dados.
ciap = RegexValidator(r"^[A-Z][0-9]{2}$", "CIAP-2 tem uma letra e dois números, como K86.")
cid = RegexValidator(r"^[A-Z][0-9]{2}[0-9]?$", "CID-10 tem uma letra e dois ou três números, como I10.")


class Agendamento(DoMunicipio):
    class Situacao(models.TextChoices):
        AGENDADO = "agendado", "Agendado"
        PRESENTE = "presente", "Presente"
        FALTOU = "faltou", "Faltou"
        CANCELADO = "cancelado", "Cancelado"

    estabelecimento = models.ForeignKey(Estabelecimento, on_delete=models.PROTECT)
    profissional = models.ForeignKey(Profissional, on_delete=models.PROTECT)
    pessoa = models.ForeignKey(Pessoa, on_delete=models.PROTECT, verbose_name="cidadão")
    inicio = models.DateTimeField("data e hora")
    situacao = models.CharField("situação", max_length=10, choices=Situacao, default=Situacao.AGENDADO)

    class Meta:
        ordering = ["inicio"]
        constraints = [
            models.UniqueConstraint(
                fields=["profissional", "inicio"],
                condition=~Q(situacao="cancelado"),
                name="agenda_horario_livre",
                violation_error_message="Este profissional já tem alguém neste horário.",
            )
        ]


class Atendimento(DoMunicipio):
    """Uma passagem do cidadão pela unidade, da chegada à finalização."""

    class Servico(models.TextChoices):
        CONSULTA = "consulta", "Consulta"
        DEMANDA = "demanda", "Demanda espontânea"
        PROCEDIMENTO = "procedimento", "Procedimento"
        VACINA = "vacina", "Vacina"
        ODONTO = "odonto", "Odontologia"

    class Situacao(models.TextChoices):
        AGUARDANDO = "aguardando", "Aguardando"
        ESCUTADO = "escutado", "Triagem feita, aguardando"
        EM_ATENDIMENTO = "em_atendimento", "Em atendimento"
        FINALIZADO = "finalizado", "Finalizado"
        NAO_AGUARDOU = "nao_aguardou", "Não aguardou"
        CANCELADO = "cancelado", "Cancelado"

    ABERTOS = ["aguardando", "escutado", "em_atendimento"]

    estabelecimento = models.ForeignKey(Estabelecimento, on_delete=models.PROTECT)
    pessoa = models.ForeignKey(Pessoa, on_delete=models.PROTECT, verbose_name="cidadão")
    profissional = models.ForeignKey(Profissional, on_delete=models.PROTECT, null=True, blank=True)
    agendamento = models.OneToOneField(Agendamento, on_delete=models.PROTECT, null=True, blank=True, editable=False)
    servico = models.CharField("tipo de serviço", max_length=15, choices=Servico, default=Servico.DEMANDA)
    situacao = models.CharField("situação", max_length=15, choices=Situacao, default=Situacao.AGUARDANDO)
    chegada = models.DateTimeField(default=timezone.now)
    inicio_atendimento = models.DateTimeField(null=True, editable=False)
    fim = models.DateTimeField(null=True, editable=False)

    class Meta:
        ordering = ["chegada"]
        constraints = [
            models.UniqueConstraint(
                fields=["estabelecimento", "pessoa"],
                condition=Q(situacao__in=["aguardando", "escutado", "em_atendimento"]),
                name="um_atendimento_aberto",
            )
        ]

    @property
    def aberto(self):
        return self.situacao in self.ABERTOS


def medida(rotulo, minimo, maximo, **opcoes):
    tipo = models.DecimalField if "decimal_places" in opcoes else models.PositiveSmallIntegerField
    return tipo(
        rotulo, null=True, blank=True, validators=[MinValueValidator(minimo), MaxValueValidator(maximo)], **opcoes
    )


def decimal(rotulo, minimo, maximo, digitos, casas):
    return models.DecimalField(
        rotulo,
        max_digits=digitos,
        decimal_places=casas,
        null=True,
        blank=True,
        validators=[MinValueValidator(minimo), MaxValueValidator(maximo)],
    )


class Medicoes(models.Model):
    """Antropometria e sinais vitais, com os limites do leiaute LEDI."""

    pa_sistolica = medida("pressão sistólica (mmHg)", 1, 999)
    pa_diastolica = medida("pressão diastólica (mmHg)", 1, 999)
    frequencia_cardiaca = medida("frequência cardíaca (bpm)", 1, 999)
    frequencia_respiratoria = medida("frequência respiratória (irpm)", 1, 200)
    temperatura = decimal("temperatura (°C)", 20, 45, 3, 1)
    saturacao = medida("saturação de O₂ (%)", 1, 100)
    glicemia = medida("glicemia capilar (mg/dL)", 1, 800)
    glicemia_momento = models.CharField(
        "momento da glicemia", max_length=16, blank=True, choices=tabelas.GLICEMIA_MOMENTO
    )
    peso = decimal("peso (kg)", Decimal("0.5"), 500, 6, 3)
    altura = decimal("altura (cm)", 20, 250, 4, 1)
    circunferencia_abdominal = decimal("circunferência abdominal (cm)", 1, 999, 4, 1)
    perimetro_panturrilha = decimal("perímetro da panturrilha (cm)", 10, 99, 3, 1)
    perimetro_cefalico = decimal("perímetro cefálico (cm)", 10, 200, 4, 1)

    class Meta:
        abstract = True


class EscutaInicial(Medicoes, DoMunicipio):
    """Acolhimento com classificação de risco."""

    class Risco(models.TextChoices):
        ALTO = "1", "Alto (vermelho)"
        INTERMEDIARIO = "2", "Intermediário (amarelo)"
        BAIXO = "3", "Baixo (verde)"
        NAO_AGUDO = "4", "Não agudo (azul)"

    atendimento = models.OneToOneField(Atendimento, on_delete=models.PROTECT, editable=False, related_name="escuta")
    profissional = models.ForeignKey(Profissional, on_delete=models.PROTECT, editable=False)
    queixa = CampoCifrado("queixa principal", max_length=2000)
    ciap = models.CharField("CIAP-2", max_length=3, blank=True, validators=[ciap])
    # Fica em branco na triagem feita por técnico, até o enfermeiro classificar.
    risco = models.CharField("classificação de risco", max_length=1, choices=Risco, blank=True)
    orientacoes = CampoCifrado("orientações dadas", blank=True, max_length=2000)

    class Desfecho(models.TextChoices):
        AGUARDAR = "aguardar", "Manter na lista para atendimento"
        LIBERADO = "liberado", "Orientado e liberado pela enfermagem"

    desfecho = models.CharField("desfecho da triagem", max_length=8, choices=Desfecho, default=Desfecho.AGUARDAR)


def sim_nao(rotulo):
    return models.BooleanField(rotulo, null=True, blank=True, choices=[(True, "Sim"), (False, "Não")])


class Registro(Medicoes, DoMunicipio):
    """Atendimento individual orientado a problemas (SOAP), com os campos da ficha do e-SUS APS."""

    atendimento = models.OneToOneField(Atendimento, on_delete=models.PROTECT, editable=False, related_name="registro")
    profissional = models.ForeignKey(Profissional, on_delete=models.PROTECT, editable=False)
    cbo = models.CharField("CBO", max_length=6, editable=False)

    tipo_atendimento = models.CharField(
        "tipo de atendimento", max_length=2, blank=True, choices=tabelas.TIPO_ATENDIMENTO
    )
    local = models.CharField("local de atendimento", max_length=2, blank=True, choices=tabelas.LOCAL)
    participacao = models.CharField("participação do cidadão", max_length=1, blank=True, choices=tabelas.PARTICIPACAO)
    modalidade_ad = models.CharField(
        "modalidade de atenção domiciliar", max_length=1, blank=True, choices=tabelas.MODALIDADE_AD
    )

    motivo_ciap = models.CharField("motivo da consulta (CIAP-2)", max_length=3, blank=True, validators=[ciap])
    subjetivo = CampoCifrado("subjetivo", blank=True, max_length=8000)

    objetivo = CampoCifrado("objetivo", blank=True, max_length=8000)
    vacina_em_dia = sim_nao("vacinação em dia")
    aleitamento = models.CharField("aleitamento materno", max_length=1, blank=True, choices=tabelas.ALEITAMENTO)
    dum = models.DateField("data da última menstruação", null=True, blank=True)
    idade_gestacional = medida("idade gestacional (semanas)", 1, 42)
    gravidez_planejada = sim_nao("gravidez planejada")
    gestas_previas = medida("gestações prévias", 0, 99)
    partos = medida("partos", 0, 99)

    avaliacao = CampoCifrado("avaliação", blank=True, max_length=8000)
    # Primeiro problema avaliado, para busca e indicador. A lista completa fica em "itens".
    ciap = models.CharField("CIAP-2", max_length=3, blank=True, editable=False)
    cid = models.CharField("CID-10", max_length=4, blank=True, editable=False)

    plano = CampoCifrado("plano", blank=True, max_length=8000)
    ficou_em_observacao = models.BooleanField("ficou em observação", default=False)
    # Problemas avaliados, exames, procedimentos, medicamentos, encaminhamentos, IVCF-20 e condutas (JSON).
    itens = CampoCifrado(blank=True, editable=False)
    conduta = models.CharField(max_length=15, blank=True, editable=False)  # versão anterior do prontuário
    finalizado_em = models.DateTimeField(null=True, editable=False)

    @property
    def dados(self):
        return json.loads(self.itens) if self.itens else {}

    @property
    def resumo(self):
        """Itens com os códigos trocados pelo nome, para leitura."""
        d = self.dados
        nomes = {chave: dict(tabela) for chave, tabela in _TABELAS_DOS_ITENS.items()}
        odontologia = d.get("ficha") == "odonto"
        if odontologia:
            nomes["especialidade"] = dict(tabelas.ESPECIALIDADE_ODONTO)
        for item in d.get("medicamentos", []):
            item["como_usar"] = como_usar(item)
        for item in d.get("resultados", []):
            nome, aceito = tabelas.EXAMES_RESULTADO[item["exame"]]
            item["nome"] = nome
            item["valor"] = (
                dict(aceito).get(item["valor"], item["valor"]) if isinstance(aceito, list) else item["valor"]
            )
        for chave, tabela in (
            ("emultis", tabelas.EMULTI),
            ("vigilancia", tabelas.VIGILANCIA_BUCAL),
            ("fornecimento", tabelas.FORNECIMENTO_ODONTO),
        ):
            d[chave] = [dict(tabela).get(c, c) for c in d.get(chave, [])]
        for chave, tabela in (
            ("consulta_odonto", tabelas.CONSULTA_ODONTO),
            ("racionalidade", tabelas.RACIONALIDADE),
            ("participacao_convidado", tabelas.PARTICIPACAO),
        ):
            d[chave] = dict(tabela).get(d.get(chave), "")
        for lista in ("problemas", "exames", "procedimentos", "medicamentos", "encaminhamentos"):
            for item in d.get(lista, []):
                for chave, tabela in nomes.items():
                    if chave in item:
                        item[chave] = tabela.get(item[chave], item[chave])
        for item in d.get("problemas", []):
            item["nome_cid"] = codigos.tabela("cid").get(item.get("cid"), "")
        condutas = tabelas.CONDUTA_ODONTO if odontologia else tabelas.CONDUTA
        d["condutas"] = [dict(condutas).get(c, c) for c in d.get("condutas", [])]
        if d.get("ivcf"):
            d["ivcf"]["sinais"] = [dict(tabelas.SINAIS_IVCF)[s] for s in d["ivcf"]["sinais"]]
        return d


def como_usar(m):
    """Dose e frequência em uma frase, para leitura e para a farmácia."""
    unidade = dict(tabelas.UNIDADE_TEMPO).get(m.get("frequencia_unidade"), "").lower()
    tipo, n = m.get("frequencia_tipo"), m.get("frequencia")
    frequencia = {
        "1": f"turno {dict(tabelas.TURNO).get(str(n), n)}",
        "2": f"{n} vez(es) a cada {m.get('frequencia_quantidade')} {unidade}",
        "3": f"a cada {n} horas",
        "4": " / ".join(filter(None, [m.get("dose_manha"), m.get("dose_tarde"), m.get("dose_noite")])),
    }.get(tipo, "")
    via = dict(tabelas.VIA).get(m.get("via"), m.get("via") or "")
    duracao = ""
    if m.get("duracao_medida") == "4":
        duracao = "por tempo indeterminado"
    elif m.get("duracao_dias"):
        medida = dict(tabelas.DURACAO_MEDIDA).get(m.get("duracao_medida"), "Dia(s)").lower()
        duracao = f"por {m['duracao_dias']} {medida}"
    partes = [m.get("dose"), "dose única" if m.get("dose_unica") else frequencia, via, duracao, m.get("posologia")]
    return ", ".join(filter(None, partes))


_TABELAS_DOS_ITENS = {
    "situacao": tabelas.SITUACAO_PROBLEMA,
    "especialidade": tabelas.ESPECIALIDADE,
    "risco": tabelas.RISCO_ENCAMINHAMENTO,
}


class Adendo(DoMunicipio):
    registro = models.ForeignKey(Registro, on_delete=models.PROTECT, editable=False, related_name="adendos")
    profissional = models.ForeignKey(Profissional, on_delete=models.PROTECT, editable=False)
    texto = CampoCifrado("adendo", max_length=8000)

    class Meta:
        ordering = ["criado_em"]


class Problema(DoMunicipio):
    class Situacao(models.TextChoices):
        ATIVO = "ativo", "Ativo"
        LATENTE = "latente", "Latente"
        RESOLVIDO = "resolvido", "Resolvido"

    pessoa = models.ForeignKey(Pessoa, on_delete=models.PROTECT, editable=False, related_name="problemas")
    descricao = CampoCifrado("problema ou condição", max_length=300)
    ciap = models.CharField("CIAP-2", max_length=3, blank=True, validators=[ciap])
    cid = models.CharField("CID-10", max_length=4, blank=True, validators=[cid])
    situacao = models.CharField("situação", max_length=10, choices=Situacao, default=Situacao.ATIVO)
    data_inicio = models.DateField("início", null=True, blank=True)
    data_fim = models.DateField("fim", null=True, blank=True)

    class Meta:
        ordering = ["situacao", "-criado_em"]


class Alergia(DoMunicipio):
    pessoa = models.ForeignKey(Pessoa, on_delete=models.PROTECT, editable=False, related_name="alergias")
    substancia = CampoCifrado("substância, medicamento ou alimento", max_length=200)
    reacao = CampoCifrado("reação", blank=True, max_length=300)
    ativa = models.BooleanField(default=True)

    class Meta:
        ordering = ["-ativa", "-criado_em"]


class ConsumoAlimentar(DoMunicipio):
    """Marcadores de consumo alimentar de um atendimento (SISVAN)."""

    atendimento = models.OneToOneField(Atendimento, on_delete=models.PROTECT, related_name="consumo")
    profissional = models.ForeignKey(Profissional, on_delete=models.PROTECT)
    idade_meses = models.PositiveSmallIntegerField()
    respostas = CampoCifrado()  # JSON {código LEDI: resposta}


class Anexo(DoMunicipio):
    """Arquivo do atendimento (laudo, foto, documento). Cifrado no banco e nunca apagado."""

    pessoa = models.ForeignKey(Pessoa, on_delete=models.PROTECT, editable=False, related_name="anexos")
    atendimento = models.ForeignKey(Atendimento, on_delete=models.PROTECT, editable=False, related_name="anexos")
    profissional = models.ForeignKey(Profissional, on_delete=models.PROTECT, editable=False)
    descricao = CampoCifrado("descrição", max_length=200)
    tipo = models.CharField(max_length=20, editable=False)
    tamanho = models.PositiveIntegerField(editable=False)
    conteudo = CampoCifrado(editable=False)  # base64 do arquivo, cifrado como os demais textos

    class Meta:
        ordering = ["-criado_em"]


class Vacinacao(DoMunicipio):
    """Uma dose no cartão de vacina. Não muda; registro errado é anulado, com o motivo."""

    class Origem(models.TextChoices):
        APLICADA = "aplicada", "Aplicada agora nesta unidade"
        TRANSCRITA = "transcrita", "Copiada do cartão de papel"

    pessoa = models.ForeignKey(Pessoa, on_delete=models.PROTECT, editable=False, related_name="vacinacoes")
    vacina = models.CharField("vacina", max_length=12, choices=vacinas.VACINAS)
    dose = models.CharField(max_length=2, choices=vacinas.DOSES)
    data = models.DateField("data da aplicação", default=timezone.localdate)
    origem = models.CharField("tipo de registro", max_length=10, choices=Origem, default=Origem.APLICADA)
    lote = models.CharField(max_length=40, blank=True)
    fabricante = models.CharField(max_length=60, blank=True)
    estabelecimento = models.ForeignKey(Estabelecimento, on_delete=models.PROTECT, null=True, editable=False)
    profissional = models.ForeignKey(Profissional, on_delete=models.PROTECT, null=True, editable=False)
    anulada = models.BooleanField(default=False, editable=False)
    motivo_anulacao = models.CharField("motivo da anulação", max_length=200, blank=True, editable=False)

    class Meta:
        ordering = ["-data", "-id"]


class RegistroDental(DoMunicipio):
    """Situação de um dente em uma data. Só recebe inclusão; o mais novo vale."""

    pessoa = models.ForeignKey(Pessoa, on_delete=models.PROTECT, editable=False, related_name="dentes")
    estabelecimento = models.ForeignKey(Estabelecimento, on_delete=models.PROTECT, editable=False)
    profissional = models.ForeignKey(Profissional, on_delete=models.PROTECT, editable=False)
    dente = models.PositiveSmallIntegerField()
    situacao = models.CharField("situação", max_length=12, choices=odonto.SITUACOES)
    faces = models.CharField(max_length=5, blank=True)
    observacao = CampoCifrado("observação", blank=True, max_length=500)

    class Meta:
        ordering = ["-criado_em", "-id"]

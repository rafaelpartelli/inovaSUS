"""Fase 1, APS: agenda, lista de atendimento, escuta inicial e prontuário SOAP.

Texto clínico é cifrado no banco. Códigos CIAP-2 e CID-10 ficam abertos para os
indicadores. Registro finalizado não muda: correção entra como adendo.
"""

from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from nucleo.cripto import CampoCifrado
from nucleo.models import DoMunicipio, Estabelecimento, Pessoa, Profissional

# Somente o formato é conferido. A carga das tabelas oficiais está no roteiro.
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
        ESCUTADO = "escutado", "Escuta feita, aguardando"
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


class EscutaInicial(DoMunicipio):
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
    risco = models.CharField("classificação de risco", max_length=1, choices=Risco)
    pa_sistolica = medida("pressão sistólica (mmHg)", 40, 300)
    pa_diastolica = medida("pressão diastólica (mmHg)", 20, 200)
    frequencia_cardiaca = medida("frequência cardíaca (bpm)", 20, 300)
    frequencia_respiratoria = medida("frequência respiratória (irpm)", 5, 100)
    temperatura = medida("temperatura (°C)", 30, 45, max_digits=3, decimal_places=1)
    saturacao = medida("saturação de O₂ (%)", 30, 100)
    glicemia = medida("glicemia capilar (mg/dL)", 10, 900)
    peso = medida("peso (kg)", 0.3, 400, max_digits=5, decimal_places=2)
    altura = medida("altura (cm)", 20, 260)


class Registro(DoMunicipio):
    """Consulta no formato SOAP."""

    class Conduta(models.TextChoices):
        RETORNO = "retorno", "Retorno para consulta agendada"
        CUIDADO = "cuidado", "Retorno para cuidado continuado ou programado"
        ENCAMINHAMENTO = "encaminhamento", "Encaminhamento à atenção especializada"
        URGENCIA = "urgencia", "Encaminhamento à urgência"
        ALTA = "alta", "Alta do episódio"

    atendimento = models.OneToOneField(Atendimento, on_delete=models.PROTECT, editable=False, related_name="registro")
    profissional = models.ForeignKey(Profissional, on_delete=models.PROTECT, editable=False)
    cbo = models.CharField("CBO", max_length=6, editable=False)
    subjetivo = CampoCifrado("S · subjetivo", blank=True, max_length=8000)
    objetivo = CampoCifrado("O · objetivo", blank=True, max_length=8000)
    avaliacao = CampoCifrado("A · avaliação", blank=True, max_length=8000)
    ciap = models.CharField("CIAP-2", max_length=3, blank=True, validators=[ciap])
    cid = models.CharField("CID-10", max_length=4, blank=True, validators=[cid])
    plano = CampoCifrado("P · plano", blank=True, max_length=8000)
    conduta = models.CharField("conduta", max_length=15, choices=Conduta, blank=True)
    finalizado_em = models.DateTimeField(null=True, editable=False)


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

    class Meta:
        ordering = ["situacao", "-criado_em"]


class Alergia(DoMunicipio):
    pessoa = models.ForeignKey(Pessoa, on_delete=models.PROTECT, editable=False, related_name="alergias")
    substancia = CampoCifrado("substância, medicamento ou alimento", max_length=200)
    reacao = CampoCifrado("reação", blank=True, max_length=300)
    ativa = models.BooleanField(default=True)

    class Meta:
        ordering = ["-ativa", "-criado_em"]

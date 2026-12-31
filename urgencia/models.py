"""Pronto atendimento e internação, no mesmo cadastro e prontuário da APS.

Texto clínico é cifrado. Passagem encerrada e internação com alta não mudam mais (o banco impede).
Evolução e contato pós-alta só recebem inclusão.
"""

from django.db import models
from django.db.models import Q
from django.utils import timezone

from aps.models import Medicoes
from aps.models import cid as formato_cid
from nucleo.cripto import CampoCifrado
from nucleo.models import DoMunicipio, Estabelecimento, Pessoa, Profissional


class Passagem(Medicoes, DoMunicipio):
    """Uma ida do cidadão ao pronto atendimento, da chegada ao desfecho."""

    class Meio(models.TextChoices):
        PROPRIOS = "proprios", "Meios próprios"
        SAMU = "samu", "SAMU"
        BOMBEIROS = "bombeiros", "Bombeiros"
        POLICIA = "policia", "Polícia"
        TRANSFERENCIA = "transferencia", "Transferido de outro serviço"

    class Situacao(models.TextChoices):
        CLASSIFICAR = "classificar", "Aguardando classificação"
        AGUARDANDO = "aguardando", "Aguardando médico"
        ATENDIMENTO = "atendimento", "Em atendimento"
        OBSERVACAO = "observacao", "Em observação"
        ENCERRADO = "encerrado", "Encerrado"

    class Classificacao(models.TextChoices):
        VERMELHO = "1", "Emergência (vermelho)"
        LARANJA = "2", "Muito urgente (laranja)"
        AMARELO = "3", "Urgente (amarelo)"
        VERDE = "4", "Pouco urgente (verde)"
        AZUL = "5", "Não urgente (azul)"

    class Desfecho(models.TextChoices):
        ALTA = "alta", "Alta"
        INTERNACAO = "internacao", "Internação"
        TRANSFERENCIA = "transferencia", "Transferência"
        EVASAO = "evasao", "Saiu sem concluir"
        OBITO = "obito", "Óbito"

    ABERTAS = ["classificar", "aguardando", "atendimento", "observacao"]
    # Minutos até o médico. Valores de referência: ajustar ao protocolo adotado pelo serviço.
    TEMPO_ALVO = {"1": 0, "2": 10, "3": 60, "4": 120, "5": 240}

    estabelecimento = models.ForeignKey(Estabelecimento, on_delete=models.PROTECT, editable=False)
    pessoa = models.ForeignKey(Pessoa, on_delete=models.PROTECT, editable=False, related_name="passagens")
    meio = models.CharField("como chegou", max_length=15, choices=Meio, default=Meio.PROPRIOS)
    chegada = models.DateTimeField(default=timezone.now, editable=False)
    situacao = models.CharField(max_length=12, choices=Situacao, default=Situacao.CLASSIFICAR, editable=False)

    queixa = CampoCifrado("queixa principal", max_length=2000, blank=True)
    classificacao = models.CharField("classificação de risco", max_length=1, choices=Classificacao, blank=True)
    classificado_em = models.DateTimeField(null=True, editable=False)
    enfermeiro = models.ForeignKey(Profissional, on_delete=models.PROTECT, null=True, editable=False, related_name="+")

    medico = models.ForeignKey(Profissional, on_delete=models.PROTECT, null=True, editable=False, related_name="+")
    atendido_em = models.DateTimeField(null=True, editable=False)
    avaliacao = CampoCifrado("história, exame e hipótese", blank=True, max_length=8000)
    conduta = CampoCifrado("conduta e prescrição", blank=True, max_length=8000)
    cid = models.CharField("CID-10", max_length=4, blank=True, validators=[formato_cid])
    desfecho = models.CharField(max_length=15, choices=Desfecho, blank=True, editable=False)
    orientacoes = CampoCifrado("orientações de alta e para a APS", blank=True, max_length=4000)
    fim = models.DateTimeField(null=True, editable=False)

    class Meta:
        ordering = ["chegada"]
        constraints = [
            models.UniqueConstraint(
                fields=["estabelecimento", "pessoa"],
                condition=Q(situacao__in=["classificar", "aguardando", "atendimento", "observacao"]),
                name="uma_passagem_aberta",
            )
        ]


class Leito(DoMunicipio):
    class Setor(models.TextChoices):
        CLINICA = "clinica", "Clínica médica"
        CIRURGICA = "cirurgica", "Cirúrgica"
        OBSTETRICA = "obstetrica", "Obstétrica"
        PEDIATRICA = "pediatrica", "Pediátrica"
        UTI = "uti", "Terapia intensiva"
        ISOLAMENTO = "isolamento", "Isolamento"

    estabelecimento = models.ForeignKey(Estabelecimento, on_delete=models.PROTECT)
    nome = models.CharField("identificação do leito", max_length=20)
    setor = models.CharField(max_length=12, choices=Setor)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ["setor", "nome"]
        constraints = [models.UniqueConstraint(fields=["estabelecimento", "nome"], name="leito_unico")]

    def __str__(self):
        return f"{self.nome} ({self.get_setor_display()})"


class Internacao(DoMunicipio):
    class Saida(models.TextChoices):
        MELHORADO = "melhorado", "Alta melhorada"
        PEDIDO = "pedido", "Alta a pedido"
        TRANSFERENCIA = "transferencia", "Transferência"
        EVASAO = "evasao", "Evasão"
        OBITO = "obito", "Óbito"

    estabelecimento = models.ForeignKey(Estabelecimento, on_delete=models.PROTECT, editable=False)
    pessoa = models.ForeignKey(Pessoa, on_delete=models.PROTECT, editable=False, related_name="internacoes")
    leito = models.ForeignKey(Leito, on_delete=models.PROTECT)
    passagem = models.OneToOneField(Passagem, on_delete=models.PROTECT, null=True, editable=False)
    medico = models.ForeignKey(Profissional, on_delete=models.PROTECT, editable=False, related_name="+")
    admissao = models.DateTimeField(default=timezone.now, editable=False)
    motivo = CampoCifrado("motivo e história da internação", max_length=8000)
    cid = models.CharField("CID-10 da internação", max_length=4, validators=[formato_cid])

    alta_em = models.DateTimeField(null=True, editable=False)
    saida = models.CharField("tipo de saída", max_length=15, choices=Saida, blank=True)
    cid_alta = models.CharField("CID-10 principal da alta", max_length=4, blank=True, validators=[formato_cid])
    resumo = CampoCifrado("sumário de alta", blank=True, max_length=8000)
    orientacoes = CampoCifrado("orientações para a APS", blank=True, max_length=4000)

    class Meta:
        ordering = ["-admissao"]
        constraints = [
            models.UniqueConstraint(fields=["leito"], condition=Q(alta_em__isnull=True), name="leito_ocupado"),
            models.UniqueConstraint(
                fields=["municipio", "pessoa"], condition=Q(alta_em__isnull=True), name="uma_internacao_aberta"
            ),
        ]


class Evolucao(Medicoes, DoMunicipio):
    internacao = models.ForeignKey(Internacao, on_delete=models.PROTECT, editable=False, related_name="evolucoes")
    profissional = models.ForeignKey(Profissional, on_delete=models.PROTECT, editable=False)
    cbo = models.CharField("CBO", max_length=6, editable=False)
    texto = CampoCifrado("evolução", max_length=8000)
    prescricao = CampoCifrado("prescrição e cuidados", blank=True, max_length=8000)

    class Meta:
        ordering = ["-criado_em"]


class Contato(DoMunicipio):
    """Retorno da APS a quem saiu do pronto atendimento ou da internação."""

    passagem = models.ForeignKey(Passagem, on_delete=models.PROTECT, null=True, editable=False)
    internacao = models.ForeignKey(Internacao, on_delete=models.PROTECT, null=True, editable=False)
    estabelecimento = models.ForeignKey(Estabelecimento, on_delete=models.PROTECT, editable=False)
    profissional = models.ForeignKey(Profissional, on_delete=models.PROTECT, editable=False)
    texto = CampoCifrado("como foi o contato e o que ficou combinado", max_length=2000)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(passagem__isnull=False) ^ Q(internacao__isnull=False), name="contato_de_um_episodio"
            )
        ]

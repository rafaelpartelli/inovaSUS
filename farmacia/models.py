"""Prescrição, dispensação e pedidos das unidades à Central de Abastecimento Farmacêutico (CAF)."""

from django.db import models

from gestao.models import Insumo, Movimento
from nucleo.cripto import CampoCifrado
from nucleo.models import DoMunicipio, Estabelecimento, Pessoa, Profissional


class ItemPrescrito(DoMunicipio):
    """Um medicamento prescrito na APS, no pronto atendimento ou na internação."""

    class Origem(models.TextChoices):
        APS = "aps", "APS"
        PS = "ps", "Pronto atendimento"
        INTERNACAO = "internacao", "Internação"

    estabelecimento = models.ForeignKey(Estabelecimento, on_delete=models.PROTECT, editable=False)
    pessoa = models.ForeignKey(Pessoa, on_delete=models.PROTECT, editable=False, related_name="prescricoes")
    profissional = models.ForeignKey(Profissional, on_delete=models.PROTECT, editable=False)
    cbo = models.CharField("CBO", max_length=6, editable=False)
    origem = models.CharField(max_length=10, choices=Origem, editable=False)
    insumo = models.ForeignKey(Insumo, on_delete=models.PROTECT, null=True, blank=True)
    nome = CampoCifrado("medicamento", max_length=200)
    posologia = CampoCifrado("como usar", blank=True, max_length=500)
    quantidade = models.PositiveIntegerField()
    uso_continuo = models.BooleanField("uso contínuo", default=False)
    cancelado = models.BooleanField(default=False, editable=False)

    class Meta:
        ordering = ["-criado_em", "-id"]


class Dispensacao(DoMunicipio):
    """Entrega ao cidadão, ligada à baixa no estoque. Só recebe inclusão."""

    item = models.ForeignKey(ItemPrescrito, on_delete=models.PROTECT, related_name="dispensacoes")
    movimento = models.OneToOneField(Movimento, on_delete=models.PROTECT)
    quantidade = models.PositiveIntegerField()
    usuario_login = models.CharField(max_length=150)


class Pedido(DoMunicipio):
    """Pedido de um item feito por uma unidade à CAF."""

    class Situacao(models.TextChoices):
        PENDENTE = "pendente", "Aguardando a CAF"
        ATENDIDO = "atendido", "Atendido"
        PARCIAL = "parcial", "Atendido em parte"
        RECUSADO = "recusado", "Recusado"

    estabelecimento = models.ForeignKey(Estabelecimento, on_delete=models.PROTECT)
    insumo = models.ForeignKey(Insumo, on_delete=models.PROTECT)
    quantidade = models.PositiveIntegerField("quantidade pedida")
    enviado = models.PositiveIntegerField("quantidade enviada", default=0)
    situacao = models.CharField("situação", max_length=10, choices=Situacao, default=Situacao.PENDENTE)
    pedido_por = models.CharField(max_length=150)
    atendido_por = models.CharField(max_length=150, blank=True)
    atendido_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-criado_em", "-id"]

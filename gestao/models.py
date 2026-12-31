"""Insumos (estoque e consumo) e capacidade instalada de cada unidade."""

from django.db import models
from django.db.models import Case, F, IntegerField, Sum, When

from nucleo.models import DoMunicipio, Estabelecimento


class Insumo(DoMunicipio):
    class Categoria(models.TextChoices):
        MEDICAMENTO = "medicamento", "Medicamento"
        MATERIAL = "material", "Material"
        VACINA = "vacina", "Vacina"
        OUTRO = "outro", "Outro"

    nome = models.CharField(max_length=120)
    categoria = models.CharField(max_length=12, choices=Categoria)
    apresentacao = models.CharField("unidade de medida", max_length=30, default="unidade")
    # Liga o item ao imunobiológico, para a dose aplicada baixar o estoque.
    vacina = models.CharField("imunobiológico (se for vacina)", max_length=12, blank=True)
    catmat = models.CharField("código CATMAT (se for medicamento)", max_length=20, blank=True)
    estoque_minimo = models.PositiveIntegerField("estoque mínimo por unidade", default=0)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nome"]
        constraints = [models.UniqueConstraint(fields=["municipio", "nome"], name="insumo_nome_unico")]

    def __str__(self):
        return f"{self.nome} ({self.apresentacao})"


class Movimento(DoMunicipio):
    """Só recebe inclusão. Erro se corrige com um ajuste."""

    class Tipo(models.TextChoices):
        ENTRADA = "entrada", "Entrada"
        CONSUMO = "consumo", "Consumo"
        PERDA = "perda", "Perda ou vencimento"
        AJUSTE_MAIS = "ajuste_mais", "Ajuste para mais"
        AJUSTE_MENOS = "ajuste_menos", "Ajuste para menos"
        ENVIO = "envio", "Envio a outra unidade"
        RECEBIMENTO = "recebimento", "Recebido da CAF"

    SOMAM = ["entrada", "ajuste_mais", "recebimento"]
    # Envio e recebimento só nascem da distribuição, sempre em par.
    MANUAIS = ["entrada", "consumo", "perda", "ajuste_mais", "ajuste_menos"]

    estabelecimento = models.ForeignKey(Estabelecimento, on_delete=models.PROTECT)
    insumo = models.ForeignKey(Insumo, on_delete=models.PROTECT, related_name="movimentos")
    tipo = models.CharField(max_length=12, choices=Tipo)
    quantidade = models.PositiveIntegerField()
    lote = models.CharField(max_length=40, blank=True)
    validade = models.DateField(null=True, blank=True)
    observacao = models.CharField("observação", max_length=200, blank=True)
    usuario_login = models.CharField(max_length=150, editable=False)

    class Meta:
        ordering = ["-criado_em", "-id"]
        constraints = [models.CheckConstraint(condition=models.Q(quantidade__gt=0), name="movimento_positivo")]


def saldo(consulta):
    """Soma as entradas e subtrai as saídas de um conjunto de movimentos."""
    sinal = Case(
        When(tipo__in=Movimento.SOMAM, then=F("quantidade")), default=-F("quantidade"), output_field=IntegerField()
    )
    return consulta.aggregate(s=Sum(sinal))["s"] or 0


class Capacidade(DoMunicipio):
    """O que a unidade tem instalado. Os leitos de internação vêm do cadastro de leitos."""

    estabelecimento = models.OneToOneField(Estabelecimento, on_delete=models.PROTECT)
    consultorios = models.PositiveSmallIntegerField("consultórios", default=0)
    salas_vacina = models.PositiveSmallIntegerField("salas de vacina", default=0)
    leitos_observacao = models.PositiveSmallIntegerField("leitos de observação", default=0)
    atendimentos_dia = models.PositiveIntegerField("atendimentos possíveis por dia", default=0)

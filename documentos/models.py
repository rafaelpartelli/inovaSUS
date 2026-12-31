import json

from django.db import models

from nucleo.cripto import CampoCifrado
from nucleo.models import DoMunicipio

from .tipos import TIPOS


class Documento(DoMunicipio):
    """Documento emitido. O texto não muda: para corrigir, cancele e emita outro."""

    pessoa = models.ForeignKey("nucleo.Pessoa", on_delete=models.PROTECT, related_name="documentos")
    estabelecimento = models.ForeignKey("nucleo.Estabelecimento", on_delete=models.PROTECT)
    # Vazio na declaração emitida pela recepção.
    profissional = models.ForeignKey("nucleo.Profissional", on_delete=models.PROTECT, null=True, blank=True)
    cbo = models.CharField("CBO", max_length=6, blank=True)
    tipo = models.CharField(max_length=20, choices=[(c, t.nome) for c, t in TIPOS.items()])
    titulo = models.CharField(max_length=60)
    # Retrato do que foi impresso, para a segunda impressão sair igual.
    conteudo = CampoCifrado(max_length=20000)
    autor_login = models.CharField(max_length=150)
    cancelado_em = models.DateTimeField(null=True, blank=True)
    cancelado_motivo = models.CharField("motivo do cancelamento", max_length=200, blank=True)

    class Meta:
        ordering = ["-criado_em"]

    @property
    def dados(self):
        return json.loads(self.conteudo)

import json

from django.db import models

from nucleo.cripto import CampoCifrado
from nucleo.models import DoMunicipio


class Configuracao(DoMunicipio):
    """O que o perfil TI preenche na tela. Todo o conteúdo é cifrado, inclusive o certificado."""

    dados = CampoCifrado(blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["municipio"], name="configuracao_por_municipio")]

    @property
    def valores(self):
        return json.loads(self.dados) if self.dados else {}

"""XML sintético, com a estrutura do arquivo do CNES. Nenhum dado real."""

from django.core.files.uploadedfile import SimpleUploadedFile

from integracoes import cnes
from nucleo import models
from nucleo.management.commands.dados_ficticios import cns_ficticio, cpf_ficticio
from nucleo.tenant import definir_municipio
from nucleo.tests.base import Base


def xml(ibge, *, cpf=None):
    cpf = cpf or cpf_ficticio(950)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<ImportarXMLCNES><IDENTIFICACAO DATA="2026-12-01" CO_IBGE_MUN="{ibge}" VERSAO_XSD="3.1">
<ESTABELECIMENTOS><DADOS_GERAIS_ESTABELECIMENTOS CNES="7654321" NM_FANTA="UBS SINTETICA" TP_UNID_ID="02" CNPJ="">
<EQUIPES><DADOS_EQUIPES TP_EQUIPE="70" NM_REFERENCIA="EQUIPE AZUL" CO_INE="0000999999" DT_DESATIVACAO=""/></EQUIPES>
</DADOS_GERAIS_ESTABELECIMENTOS></ESTABELECIMENTOS>
<PROFISSIONAIS>
<DADOS_PROFISSIONAIS NM_PROF="PESSOA SINTETICA" CPF_PROF="{cpf}" CO_CNS="{cns_ficticio(950)}" NU_REGISTRO="1">
<LOTACOES><DADOS_LOTACOES CNES="7654321" CO_INE="0000999999" CO_CBO="515105" MICROAREA="03"/>
<DADOS_LOTACOES CNES="7654321" CO_INE="0000999999" CO_CBO="515105" MICROAREA="03"/></LOTACOES></DADOS_PROFISSIONAIS>
<DADOS_PROFISSIONAIS NM_PROF="SEM DOCUMENTO" CPF_PROF="123" CO_CNS=""><LOTACOES/></DADOS_PROFISSIONAIS>
</PROFISSIONAIS></IDENTIFICACAO></ImportarXMLCNES>""".encode()


class CnesTest(Base):
    def enviar(self, conteudo):
        arquivo = SimpleUploadedFile("cnes.xml", conteudo)
        return self.client.post("/configuracao/cnes/", {"passo": "conferir", "arquivo": arquivo})

    def lotacoes(self):
        definir_municipio(self.a["municipio"].pk)
        return models.Lotacao.objects.filter(estabelecimento__cnes="7654321")

    def test_confere_antes_de_gravar_e_nao_duplica(self):
        self.entrar(self.a["ti"])
        r = self.enviar(xml(self.a["municipio"].ibge))
        self.assertContains(r, "Conferência")
        self.assertEqual(self.lotacoes().count(), 0, "conferir não grava")
        definir_municipio(None)
        self.client.post("/configuracao/cnes/", {"passo": "gravar"})
        self.assertEqual(self.lotacoes().count(), 1)
        area = models.Microarea.objects.get(equipe__ine="0000999999", codigo="03")
        self.assertEqual(area.agente.nome, "PESSOA SINTETICA")
        definir_municipio(None)
        self.enviar(xml(self.a["municipio"].ibge))
        self.client.post("/configuracao/cnes/", {"passo": "gravar"})
        self.assertEqual(self.lotacoes().count(), 1)
        trilha = " ".join(x.detalhe for x in self.trilha(self.a["municipio"]))
        self.assertIn("profissionais_novos=1", trilha)
        self.assertNotIn("SINTETICA", trilha)

    def test_recusa_outro_municipio_entidades_e_outros_perfis(self):
        self.entrar(self.a["ti"])
        self.assertContains(self.enviar(xml("9999999")), "este sistema é de")
        bomba = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "a">]><ImportarXMLCNES/>'
        self.assertContains(self.enviar(bomba), "recusado")
        with self.assertRaises(ValueError):
            cnes.ler(b"nao e xml")
        self.entrar(self.a["secretario"])
        self.assertEqual(self.client.get("/configuracao/cnes/").status_code, 403)

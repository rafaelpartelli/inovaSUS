"""Campos da ficha odontológica e os que completam a ficha individual."""

from aps import models
from aps.forms import faltas_do_medicamento
from aps.tests import test_odonto
from aps.tests.test_aps import formulario
from gestao.models import Insumo
from nucleo.tenant import definir_municipio
from nucleo.tests.base import Base


def ficha_odonto(**extra):
    dados = formulario(
        condutas=["16"],
        consulta_odonto="1",
        vigilancia=["3"],
        fornecimento=["1", "3"],
        necessidades_especiais="on",
        numero_prontuario="A123",
        **{
            "encaminhamentos-0-especialidade": "63",
            "encaminhamentos-0-cid": "K040",
            "procedimentos-0-codigo": "0101020058",
            "procedimentos-0-quantidade": "4",
        },
    )
    return dados | extra


class FichaTest(Base):
    dentista = test_odonto.OdontogramaTest.dentista

    def abrir(self):
        self.entrar(self.dentista())
        definir_municipio(self.a["municipio"].pk)
        return f"/aps/atendimentos/{models.Atendimento.objects.get().pk}/atender/"

    def test_dentista_finaliza_com_os_campos_odontologicos(self):
        url = self.abrir()
        r = self.client.get(url)
        self.assertContains(r, "Vigilância em saúde bucal")
        self.assertNotContains(r, "Racionalidade em saúde")
        acao = {"acao": "finalizar"}
        r = self.client.post(url, ficha_odonto(vigilancia=[], **acao))
        self.assertContains(r, "ou Não identificado")
        r = self.client.post(url, ficha_odonto(condutas=["17"], **acao))
        self.assertContains(r, "Alta do episódio não vale")
        r = self.client.post(
            url, ficha_odonto(**{"procedimentos-0-codigo": "0101040024", "procedimentos-0-quantidade": "2"}, **acao)
        )
        self.assertContains(r, "O máximo para este procedimento é 1")
        r = self.client.post(url, ficha_odonto(**acao))
        self.assertEqual(r.status_code, 302)
        definir_municipio(self.a["municipio"].pk)
        registro = models.Registro.objects.get()
        self.assertEqual(registro.dados["ficha"], "odonto")
        # O encaminhamento para endodontia leva a conduta correspondente.
        self.assertEqual(registro.dados["condutas"], ["16", "3"])
        self.assertEqual(registro.dados["procedimentos"][0]["quantidade"], 4)
        self.assertIn("Encaminhamento: endodontia", registro.resumo["condutas"])

    def test_medicamento_e_resultado_de_exame(self):
        self.assertEqual(faltas_do_medicamento({"frequencia_tipo": "2", "frequencia": 3}), ["a cada", "unidade"])
        self.assertEqual(faltas_do_medicamento({"dose_unica": True}), [])
        url = self.abrir()
        definir_municipio(self.a["municipio"].pk)
        Insumo.objects.create(
            municipio=self.a["municipio"], nome="Losartana 50 mg", categoria="medicamento", catmat="BR1"
        )
        resultado = {"resultados-0-exame": "0202010503", "resultados-0-realizado_em": "2026-01-10"}
        r = self.client.post(url, ficha_odonto(**resultado, **{"resultados-0-valor": "150", "acao": "finalizar"}))
        self.assertContains(r, "Informe um número de 0 a 100")
        r = self.client.post(url, ficha_odonto(**resultado, **{"resultados-0-valor": "7,2", "acao": "finalizar"}))
        self.assertEqual(r.status_code, 302)
        definir_municipio(self.a["municipio"].pk)
        dados = models.Registro.objects.get().resumo
        self.assertEqual(dados["resultados"][0]["valor"], "7.2")
        self.assertEqual(dados["medicamentos"][0]["catmat"], "BR1")
        self.assertEqual(dados["medicamentos"][0]["como_usar"], "1 comprimido, a cada 12 horas")

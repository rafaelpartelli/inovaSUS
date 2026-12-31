from datetime import date

from django.db import DatabaseError, transaction
from django.utils import timezone

from aps import vacinas
from aps.models import Vacinacao
from gestao.models import Insumo, Movimento, saldo
from nucleo import models
from nucleo.tenant import definir_municipio
from nucleo.tests.base import SENHA, Base


class GestaoTest(Base):
    def enfermeiro(self):
        definir_municipio(self.a["municipio"].pk)
        m, ubs = self.a["municipio"], self.a["ubs"]
        profissional = models.Profissional.objects.create(nome="Enf", cpf="", municipio=m)
        models.Lotacao.objects.create(profissional=profissional, estabelecimento=ubs, cbo="223565", municipio=m)
        usuario = models.Usuario.objects.create_user(
            username="enf.a", password=SENHA, municipio=m, profissional_id_ref=profissional.pk
        )
        models.Atribuicao.objects.create(usuario=usuario, perfil="enfermagem", estabelecimento=ubs, municipio=m)
        return usuario

    def lancar(self, insumo, **dados):
        return self.client.post("/estoque/", {"acao": "movimento", "insumo": insumo.pk, **dados})

    def test_dose_aplicada_baixa_o_estoque_e_nao_muda(self):
        usuario = self.enfermeiro()
        insumo = Insumo.objects.create(
            municipio=self.a["municipio"], nome="Penta", categoria="vacina", vacina="PENTA", estoque_minimo=5
        )
        self.entrar(usuario)
        self.lancar(insumo, tipo="entrada", quantidade=3, lote="L1")
        self.assertContains(self.lancar(insumo, tipo="consumo", quantidade=9), "em estoque")
        pessoa = self.a["pessoa"]
        pessoa.nascimento = date(timezone.localdate().year - 1, 1, 1)
        definir_municipio(self.a["municipio"].pk)
        pessoa.save()
        url = f"/aps/cidadao/{pessoa.pk}/vacinas/"
        dados = {"vacina": "PENTA", "dose": "1", "data": timezone.localdate(), "origem": "aplicada", "lote": "L1"}
        self.assertRedirects(self.client.post(url, dados), url, fetch_redirect_response=False)
        self.assertContains(self.client.post(url, dados), "já está no cartão")
        definir_municipio(self.a["municipio"].pk)
        self.assertEqual(saldo(Movimento.objects.filter(insumo=insumo)), 2)
        dose = Vacinacao.objects.get()
        with self.assertRaises(DatabaseError), transaction.atomic():
            Vacinacao.objects.filter(pk=dose.pk).update(lote="outro")
        with self.assertRaises(DatabaseError), transaction.atomic():
            Movimento.objects.filter(insumo=insumo).update(quantidade=50)
        self.client.post(f"/aps/vacina/{dose.pk}/anular/", {"motivo": "registrado na pessoa errada"})
        definir_municipio(self.a["municipio"].pk)
        self.assertTrue(Vacinacao.objects.get().anulada)
        painel = self.client.get("/estoque/")
        self.assertContains(painel, "Abaixo do mínimo")

    def test_paineis_por_perfil(self):
        self.entrar(self.a["gerente"])
        self.assertContains(self.client.get("/gestao/aps/"), "Uso da capacidade")
        self.assertEqual(self.client.get("/gestao/hospitalar/").status_code, 403)
        self.assertEqual(self.client.get("/gestao/hospital/").status_code, 403)
        self.entrar(self.a["secretario"])
        for area in ("aps", "hospital", "ps"):
            self.assertEqual(self.client.get(f"/gestao/{area}/").status_code, 200)
        self.entrar(self.a["recepcao"])
        self.assertEqual(self.client.get("/gestao/aps/").status_code, 403)
        self.assertEqual(self.client.get("/estoque/").status_code, 403)

    def test_outro_municipio_nao_entra_na_capacidade(self):
        self.entrar(self.a["ti"])
        self.assertEqual(self.client.get(f"/gestao/capacidade/{self.b['ubs'].pk}/").status_code, 404)

    def test_calendario(self):
        hoje = date(2026, 12, 31)
        itens = vacinas.calendario(date(2026, 6, 1), [("PENTA", date(2026, 8, 1))], hoje)
        situacao = {(i["vacina"], i["dose"]): i["situacao"] for i in itens}
        self.assertEqual(situacao[("PENTA", 1)], "feita")
        self.assertEqual(situacao[("PENTA", 2)], "atrasada")
        self.assertEqual(situacao[("SCR", 1)], "prevista")
        idoso = vacinas.calendario(date(1950, 1, 1), [], hoje)
        self.assertNotIn("BCG", [i["vacina"] for i in idoso])
        self.assertIn("INFLUENZA", [i["vacina"] for i in idoso])

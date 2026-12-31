from datetime import timedelta

from django.db import connection, transaction
from django.db.utils import DatabaseError
from django.utils import timezone

from aps import models
from nucleo import models as nm
from nucleo.management.commands.dados_ficticios import cpf_ficticio
from nucleo.tenant import definir_municipio
from nucleo.tests.base import Base

SOAP = {
    "subjetivo": "dor de cabeça há três dias",
    "objetivo": "PA alta",
    "avaliacao": "hipertensão",
    "ciap": "K86",
    "cid": "I10",
    "plano": "orientação",
    "conduta": "retorno",
}


class AtendimentoTest(Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        for m, base in ((cls.a, 800), (cls.b, 900)):
            definir_municipio(m["municipio"].pk)
            prof = nm.Profissional.objects.create(nome="Dra. Teste", cpf=cpf_ficticio(base), municipio=m["municipio"])
            nm.Lotacao.objects.create(
                profissional=prof, estabelecimento=m["ubs"], cbo="225142", carga_horaria=40, municipio=m["municipio"]
            )
            m["medico"].profissional_id_ref = prof.pk
            m["medico"].save()
            m["dra"] = prof
        definir_municipio(None)

    def na_lista(self):
        self.entrar(self.a["recepcao"])
        self.client.post("/aps/atendimentos/adicionar/", {"pessoa": self.a["pessoa"].pk, "servico": "demanda"})
        definir_municipio(self.a["municipio"].pk)
        return models.Atendimento.objects.get()

    def atual(self, atendimento):
        definir_municipio(self.a["municipio"].pk)
        atendimento.refresh_from_db()
        return atendimento

    def test_fluxo_da_chegada_ao_prontuario(self):
        a = self.na_lista()
        r = self.client.post(f"/aps/atendimentos/{a.pk}/escuta/", {"queixa": "dor", "risco": "2"})
        self.assertEqual(r.status_code, 403, "recepção não faz escuta")

        self.entrar(self.a["medico"])
        r = self.client.post(f"/aps/atendimentos/{a.pk}/escuta/", {"queixa": "dor forte", "risco": "2"})
        self.assertRedirects(r, "/aps/atendimentos/", fetch_redirect_response=False)
        self.assertEqual(self.atual(a).situacao, "escutado")

        url = f"/aps/atendimentos/{a.pk}/atender/"
        self.assertContains(self.client.get(url), "dor forte")
        r = self.client.post(url, {"acao": "finalizar", "subjetivo": "x"})
        self.assertContains(r, "Para finalizar")
        r = self.client.post(url, {"acao": "alergia", "alergia-substancia": "dipirona"})
        self.assertEqual(r.status_code, 302)
        r = self.client.post(url, SOAP | {"acao": "finalizar"})
        self.assertRedirects(r, "/aps/atendimentos/", fetch_redirect_response=False)
        self.assertEqual(self.atual(a).situacao, "finalizado")

        # Sem atendimento aberto, o prontuário passa a exigir justificativa.
        url = f"/aps/cidadao/{self.a['pessoa'].pk}/prontuario/"
        self.assertNotContains(self.client.get(url), "dor de cabeça")
        self.client.post(url, {"justificativa": "Revisão do caso em reunião de equipe"})
        r = self.client.get(url)
        self.assertContains(r, "dor de cabeça")
        self.assertContains(r, "dipirona")
        registro = self.atual(a).registro
        r = self.client.post(f"/aps/registro/{registro.pk}/adendo/", {"texto": "Resultado conferido"})
        self.assertEqual(r.status_code, 302)
        self.assertContains(self.client.get(url), "Resultado conferido")

        acoes = [t.acao for t in self.trilha(self.a["municipio"])]
        for acao in (
            "escuta_inicial",
            "finalizou_atendimento",
            "acesso_excepcional",
            "leu_prontuario",
            "incluiu_adendo",
        ):
            self.assertIn(acao, acoes)

    def test_texto_cifrado_e_registro_finalizado_imutavel(self):
        a = self.na_lista()
        self.entrar(self.a["medico"])
        self.client.post(f"/aps/atendimentos/{a.pk}/atender/", SOAP | {"acao": "finalizar"})
        definir_municipio(self.a["municipio"].pk)
        with connection.cursor() as cursor:
            cursor.execute("SELECT subjetivo FROM aps_registro")
            self.assertNotIn("cabeça", str(cursor.fetchone()[0]))
        for sql in ("UPDATE aps_registro SET cid = 'J00'", "DELETE FROM aps_registro", "DELETE FROM aps_atendimento"):
            with self.assertRaises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
                cursor.execute(sql)

    def test_quem_nao_ve_dado_clinico(self):
        a = self.na_lista()
        ficha = f"/aps/cidadao/{self.a['pessoa'].pk}/prontuario/"
        for perfil in ("recepcao", "acs", "secretario", "ti", "gerente", "auditoria"):
            self.entrar(self.a[perfil])
            self.assertEqual(self.client.get(ficha).status_code, 403, perfil)
            self.assertEqual(self.client.get(f"/aps/atendimentos/{a.pk}/atender/").status_code, 403, perfil)

    def test_outro_municipio_nao_alcanca(self):
        a = self.na_lista()
        self.entrar(self.b["medico"])
        self.assertEqual(self.client.get(f"/aps/atendimentos/{a.pk}/atender/").status_code, 404)
        self.assertEqual(self.client.get(f"/aps/cidadao/{self.a['pessoa'].pk}/prontuario/").status_code, 404)
        self.assertNotContains(self.client.get("/aps/atendimentos/"), "Maria Exemplo")

    def test_sem_duas_entradas_abertas_e_nao_aguardou(self):
        a = self.na_lista()
        self.client.post("/aps/atendimentos/adicionar/", {"pessoa": self.a["pessoa"].pk})
        definir_municipio(self.a["municipio"].pk)
        self.assertEqual(models.Atendimento.objects.count(), 1)
        self.client.post(f"/aps/atendimentos/{a.pk}/retirar/nao_aguardou/")
        self.assertEqual(self.atual(a).situacao, "nao_aguardou")
        self.assertContains(self.client.get("/aps/atendimentos/"), "Não aguardou")

    def test_agenda_ate_a_lista(self):
        self.entrar(self.a["recepcao"])
        url = f"/aps/agenda/novo/{self.a['pessoa'].pk}/"
        quando = timezone.localtime() + timedelta(days=1)
        dados = {"profissional": self.a["dra"].pk, "inicio": quando.strftime("%Y-%m-%dT%H:%M")}
        self.assertEqual(self.client.post(url, dados).status_code, 302)
        self.assertContains(self.client.post(url, dados), "já tem alguém neste horário")
        definir_municipio(self.a["municipio"].pk)
        marcado = models.Agendamento.objects.get()
        # "Chegou" só vale no dia: traz o horário para hoje.
        models.Agendamento.objects.filter(pk=marcado.pk).update(inicio=timezone.now())
        self.client.post(f"/aps/agenda/{marcado.pk}/chegou/")
        definir_municipio(self.a["municipio"].pk)
        self.assertEqual(models.Atendimento.objects.get().agendamento_id, marcado.pk)
        self.assertContains(self.client.get("/aps/agenda/"), "Presente")

    def test_painel_mostra_indicadores_da_aps(self):
        self.na_lista()
        self.entrar(self.a["secretario"])
        r = self.client.get("/")
        self.assertContains(r, "Demanda espontânea com classificação de risco")
        self.assertNotContains(r, "Maria Exemplo")

from django.db import connection, transaction
from django.db.utils import DatabaseError

from aps import models as aps
from aps.tests.test_aps import BaseAtendimento
from nucleo import models as nm
from nucleo.tenant import definir_municipio
from urgencia import models, regras


class UrgenciaTest(BaseAtendimento):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        m = cls.a
        definir_municipio(m["municipio"].pk)
        comum = {"municipio": m["municipio"]}
        m["hospital"] = h = nm.Estabelecimento.objects.create(
            cnes="0000009", nome="Hospital Fictício", tipo="hospital", **comum
        )
        nm.Lotacao.objects.create(profissional=m["dra"], estabelecimento=h, cbo="225125", **comum)
        usuario = nm.Usuario.objects.create_user(
            username="plantao", password="senha-de-teste-123", profissional_id_ref=m["dra"].pk, **comum
        )
        nm.Atribuicao.objects.create(usuario=usuario, perfil="medico", estabelecimento=h, **comum)
        m["plantao"] = usuario
        m["leito"] = models.Leito.objects.create(estabelecimento=h, nome="101", setor="clinica", **comum)
        definir_municipio(None)

    def definir(self):
        definir_municipio(self.a["municipio"].pk)

    def chegar(self):
        self.entrar(self.a["plantao"])
        self.client.post("/urgencia/chegada/", {"pessoa": self.a["pessoa"].pk, "meio": "samu"})
        self.definir()
        return models.Passagem.objects.get()

    def test_da_porta_a_alta_hospitalar_e_contato_da_ubs(self):
        p = self.chegar()
        r = self.client.post(
            f"/urgencia/{p.pk}/classificar/",
            {"meio": "samu", "queixa": "dor no peito (fictício)", "classificacao": "2"},
        )
        self.assertRedirects(r, "/urgencia/", fetch_redirect_response=False)
        self.assertContains(self.client.get("/urgencia/"), "Muito urgente")
        self.assertContains(self.client.get(f"/urgencia/{p.pk}/atender/"), "dor no peito")

        r = self.client.post(
            f"/urgencia/{p.pk}/atender/",
            {"acao": "internacao", "avaliacao": "quadro fictício", "cid": "i10", "leito": self.a["leito"].pk},
        )
        self.assertRedirects(r, "/urgencia/", fetch_redirect_response=False)
        self.definir()
        i = models.Internacao.objects.get()
        self.assertEqual((i.cid, i.passagem_id), ("I10", p.pk))

        url = f"/internacao/{i.pk}/"
        self.client.post(url, {"acao": "evoluir", "ev-texto": "estável"})
        r = self.client.post(
            url,
            {
                "acao": "alta",
                "alta-saida": "melhorado",
                "alta-resumo": "boa evolução",
                "alta-orientacoes": "rever pressão na UBS",
                "alta-cid_alta": "i10",
            },
        )
        self.assertRedirects(r, "/internacao/", fetch_redirect_response=False)

        # A UBS do território vê a alta, registra o contato e o resumo do cidadão mostra o episódio.
        self.entrar(self.a["medico"])
        self.assertContains(self.client.get("/pos-alta/"), "Maria Exemplo")
        self.client.post(f"/pos-alta/internacao/{i.pk}/", {"texto": "ligação feita, consulta marcada"})
        self.definir()
        self.assertEqual(models.Contato.objects.count(), 1)
        self.assertEqual(
            [x["feito"] for x in regras.altas_para_acompanhar(self.a["municipio"].pk, self.a["ubs"])], [True]
        )
        self.assertEqual(regras.episodios(self.a["pessoa"])[0]["tipo"], "Internação")

        # Depois da alta o banco não deixa mudar.
        self.definir()
        i.refresh_from_db()
        i.saida = "obito"
        with self.assertRaises(DatabaseError), transaction.atomic():
            i.save()

    def test_prontuario_abre_para_quem_esta_atendendo_no_hospital(self):
        url = f"/aps/cidadao/{self.a['pessoa'].pk}/prontuario/"
        self.entrar(self.a["plantao"])
        self.assertContains(self.client.get(url), "justificativa")
        self.chegar()
        self.assertContains(self.client.get(url), "Resumo do cidadão")

    def test_servico_so_na_unidade_certa_e_sem_outro_municipio(self):
        self.entrar(self.a["medico"])
        self.assertEqual(self.client.get("/urgencia/").status_code, 403)
        self.entrar(self.a["ti"])
        self.assertEqual(self.client.get("/urgencia/").status_code, 403)
        self.assertEqual(self.client.get("/leitos/").status_code, 200)
        self.chegar()
        with connection.cursor() as c:
            definir_municipio(self.b["municipio"].pk)
            c.execute("SELECT count(*) FROM urgencia_passagem")
            self.assertEqual(c.fetchone()[0], 0)
        self.assertFalse(aps.Atendimento.objects.exists())

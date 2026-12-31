from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection, transaction
from django.db.utils import DatabaseError

from aps import codigos, linhas, models
from aps.tests.test_aps import BaseAtendimento, formulario
from nucleo.tenant import definir_municipio


class CuidadoTest(BaseAtendimento):
    def test_caixa_de_selecao(self):
        self.assertIn("K86", [c for c, _ in codigos.buscar("ciap")])
        self.assertTrue(all(c.startswith("K") for c, _ in codigos.buscar("ciap", capitulo="K")))
        self.assertIn("0202010503", [c for c, _ in codigos.buscar("exame", "hemoglobina glicosilada")])
        self.entrar(self.a["medico"])
        r = self.client.get("/aps/codigos/", {"t": "procedimento", "q": ""})
        self.assertTrue(r.json()["itens"])

    def test_procedimento_fora_da_tabela_e_recusado(self):
        a = self.na_lista()
        self.entrar(self.a["medico"])
        r = self.client.post(
            f"/aps/atendimentos/{a.pk}/atender/",
            formulario(acao="salvar", **{"exames-0-codigo": "9999999999"}),
        )
        self.assertContains(r, "não encontrado na tabela SIGTAP")

    def test_linhas_exames_resumo_e_anexo(self):
        a = self.na_lista()
        self.entrar(self.a["medico"])
        url = f"/aps/atendimentos/{a.pk}/atender/"
        ruim = SimpleUploadedFile("laudo.pdf", b"<script>alert(1)</script>")
        self.client.post(f"/aps/atendimentos/{a.pk}/anexar/", {"descricao": "laudo", "arquivo": ruim})
        definir_municipio(self.a["municipio"].pk)
        self.assertFalse(models.Anexo.objects.exists())
        definir_municipio(None)
        pdf = b"%PDF-1.4 conteudo ficticio"
        self.client.post(
            f"/aps/atendimentos/{a.pk}/anexar/",
            {"descricao": "laudo de exame", "arquivo": SimpleUploadedFile("l.pdf", pdf)},
        )
        definir_municipio(self.a["municipio"].pk)
        anexo = models.Anexo.objects.get()
        with connection.cursor() as cursor:
            cursor.execute("SELECT conteudo, descricao FROM aps_anexo")
            self.assertTrue(all(v.startswith("v1:") for v in cursor.fetchone()))
        with self.assertRaises(DatabaseError), transaction.atomic():
            anexo.delete()
        definir_municipio(None)
        r = self.client.get(f"/aps/anexo/{anexo.pk}/")
        self.assertEqual(r.content, pdf)
        self.assertIn("attachment", r["Content-Disposition"])

        self.assertEqual(self.client.post(url, formulario(acao="finalizar")).status_code, 302)
        definir_municipio(self.a["municipio"].pk)
        quadro = linhas.montar(a.pessoa)
        hipertensao = next(x for x in quadro["linhas"] if x.nome.startswith("Hipertensão"))
        self.assertEqual(hipertensao.itens[0]["estado"], "ok")
        self.assertIn("0202010600", [e["codigo"] for e in quadro["exames_sugeridos"]])
        definir_municipio(None)
        resumo = self.client.get(f"/aps/cidadao/{a.pessoa_id}/prontuario/")
        # Fora do atendimento pede justificativa; o anexo segue a mesma regra.
        self.assertContains(resumo, "justific")
        self.assertEqual(self.client.get(f"/aps/anexo/{anexo.pk}/").status_code, 302)
        r = self.client.post(f"/aps/cidadao/{a.pessoa_id}/prontuario/", {"justificativa": "x" * 60})
        resumo = self.client.get(f"/aps/cidadao/{a.pessoa_id}/prontuario/")
        for texto in ("Linhas de cuidado", "losartana 50 mg", "laudo de exame", "Encaminhamentos"):
            self.assertContains(resumo, texto)

        self.entrar(self.a["recepcao"])
        self.assertEqual(self.client.get(f"/aps/anexo/{anexo.pk}/").status_code, 403)

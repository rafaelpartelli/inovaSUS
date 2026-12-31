from nucleo import models
from nucleo.tenant import definir_municipio

from .base import SENHA, Base


class LocalDeTrabalhoTest(Base):
    def criar(self):
        definir_municipio(self.a["municipio"].pk)
        m = self.a["municipio"]
        hospital = models.Estabelecimento.objects.create(cnes="0000009", nome="Hospital", tipo="hospital", municipio=m)
        usuario = models.Usuario.objects.create_user(
            username="medico.sem.cnes", password=SENHA, municipio=m, profissional_id_ref=self.a["agente"].pk
        )
        acesso = models.Atribuicao.objects.create(
            usuario=usuario, perfil="medico", area="hospital", cbo="225125", municipio=m
        )
        return usuario, acesso, hospital

    def test_escolhe_o_local_depois_do_segundo_fator(self):
        usuario, acesso, hospital = self.criar()
        self.entrar(usuario, segundo_fator=False)
        self.assertRedirects(self.client.get("/"), "/segundo-fator/", fetch_redirect_response=False)
        self.entrar(usuario)
        self.assertRedirects(self.client.get("/"), "/acesso/", fetch_redirect_response=False)
        pagina = self.client.get("/acesso/")
        self.assertContains(pagina, "Médico - PS/Hospital")
        self.assertNotContains(pagina, self.a["ubs"].nome)

        # Unidade fora do local de trabalho não é aceita.
        self.client.post("/acesso/", {"acesso": f"{acesso.pk}:{self.a['ubs'].pk}"})
        self.assertNotIn("acesso", self.client.session)

        self.client.post("/acesso/", {"acesso": f"{acesso.pk}:{hospital.pk}"})
        self.assertContains(self.client.get("/urgencia/"), "Hospital")
        definir_municipio(self.a["municipio"].pk)
        lotacao = models.Lotacao.objects.get(estabelecimento=hospital)
        self.assertEqual((lotacao.profissional_id, lotacao.cbo), (self.a["agente"].pk, "225125"))
        self.assertIn("lotacao_provisoria", [r.acao for r in self.trilha(self.a["municipio"])])

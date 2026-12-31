from django.db import DatabaseError, transaction

from aps import models, odonto
from nucleo import models as nm
from nucleo.management.commands.dados_ficticios import cpf_ficticio
from nucleo.tenant import definir_municipio
from nucleo.tests.base import SENHA, Base


class OdontogramaTest(Base):
    def dentista(self):
        definir_municipio(self.a["municipio"].pk)
        m, ubs = self.a["municipio"], self.a["ubs"]
        profissional = nm.Profissional.objects.create(nome="Dentista", cpf=cpf_ficticio(700), municipio=m)
        nm.Lotacao.objects.create(profissional=profissional, estabelecimento=ubs, cbo="223293", municipio=m)
        usuario = nm.Usuario.objects.create_user(
            username="odonto.a", password=SENHA, municipio=m, profissional_id_ref=profissional.pk
        )
        nm.Atribuicao.objects.create(usuario=usuario, perfil="odontologia", estabelecimento=ubs, municipio=m)
        models.Atendimento.objects.create(municipio=m, estabelecimento=ubs, pessoa=self.a["pessoa"])
        return usuario

    def test_marca_dentes_calcula_cpod_e_nao_muda(self):
        self.entrar(self.dentista())
        url = f"/aps/cidadao/{self.a['pessoa'].pk}/odontograma/"
        self.client.post(url, {"dentes": ["16", "26"], "situacao": "cariado", "faces": ["O", "M"]})
        self.client.post(url, {"dentes": ["16"], "situacao": "restaurado"})
        r = self.client.get(url)
        self.assertEqual(r.context["cpo"], {"cariados": 1, "perdidos": 0, "obturados": 1, "total": 2})
        self.assertContains(self.client.post(url, {"situacao": "cariado"}), "Marque ao menos um dente")
        definir_municipio(self.a["municipio"].pk)
        with self.assertRaises(DatabaseError), transaction.atomic():
            models.RegistroDental.objects.update(situacao="higido")

    def test_quem_nao_e_dentista_nao_registra(self):
        self.dentista()
        self.entrar(self.a["recepcao"])
        url = f"/aps/cidadao/{self.a['pessoa'].pk}/odontograma/"
        self.assertEqual(self.client.post(url, {"dentes": ["16"], "situacao": "higido"}).status_code, 403)
        self.assertEqual(len(odonto.DENTES), 52)

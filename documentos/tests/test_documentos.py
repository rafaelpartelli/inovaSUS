from django.db import DatabaseError, transaction

from aps.models import Atendimento, EscutaInicial
from documentos.forms import por_extenso
from documentos.models import Documento
from documentos.regras import pode_prescrever
from nucleo import models as nm
from nucleo.forms import UsuarioForm
from nucleo.management.commands.dados_ficticios import cpf_ficticio
from nucleo.tenant import definir_municipio
from nucleo.tests.base import SENHA, Base


class DocumentoTest(Base):
    def profissional(self, cbo, perfil, login, conselho="CONSELHO-ZZ 1", base=700):
        definir_municipio(self.a["municipio"].pk)
        m, ubs = self.a["municipio"], self.a["ubs"]
        p = nm.Profissional.objects.create(nome=login, cpf=cpf_ficticio(base), municipio=m, conselho=conselho)
        nm.Lotacao.objects.create(profissional=p, estabelecimento=ubs, cbo=cbo, municipio=m)
        u = nm.Usuario.objects.create_user(username=login, password=SENHA, municipio=m, profissional_id_ref=p.pk)
        nm.Atribuicao.objects.create(usuario=u, perfil=perfil, estabelecimento=ubs, municipio=m)
        return u

    def chegou(self):
        definir_municipio(self.a["municipio"].pk)
        Atendimento.objects.get_or_create(
            municipio=self.a["municipio"], estabelecimento=self.a["ubs"], pessoa=self.a["pessoa"]
        )

    def url(self, tipo):
        return f"/documentos/cidadao/{self.a['pessoa'].pk}/{tipo}/"

    def controlado(self, **extra):
        dados = {
            "endereco": "Rua A, 1",
            "itens-TOTAL_FORMS": "3",
            "itens-INITIAL_FORMS": "0",
            "itens-0-substancia": "Substância fictícia 10 mg",
            "itens-0-forma": "comprimido",
            "itens-0-quantidade": "90",
            "itens-0-posologia": "1 ao dia.",
            "itens-0-dias": "90",
        }
        return dados | extra

    def test_receita_de_controle_exige_o_que_a_norma_pede(self):
        usuario = self.profissional("225142", "medico", "med.doc")
        self.chegou()
        self.entrar(usuario)
        url = self.url("controle_especial")
        r = self.client.post(url, self.controlado())
        self.assertContains(r, "é preciso justificar")
        self.assertContains(r, "endereço e telefone")
        definir_municipio(self.a["municipio"].pk)
        nm.Estabelecimento.objects.filter(pk=self.a["ubs"].pk).update(endereco="Rua B, 2", telefone="0000")
        r = self.client.post(url, self.controlado(justificativa="CID fictício, uso contínuo"))
        self.assertEqual(r.status_code, 302)
        r = self.client.get(r.url)
        for trecho in ("1ª via", "2ª via", "noventa", "Identificação do comprador", "30 dias"):
            self.assertContains(r, trecho)

    def test_cada_categoria_emite_so_o_que_pode(self):
        psicologa = self.profissional("251510", "multiprofissional", "psi.doc")
        tecnico = self.profissional("322405", "multiprofissional", "tsb.doc", base=701)
        self.chegou()
        self.entrar(psicologa)
        self.assertEqual(self.client.get(self.url("receita")).status_code, 403)
        self.assertEqual(self.client.get(self.url("controle_especial")).status_code, 403)
        r = self.client.post(self.url("atestado"), {"finalidade": "apoio", "inicio": "2026-01-02", "cid": "F41"})
        self.assertContains(r, "Sem a autorização")
        r = self.client.post(self.url("atestado"), {"finalidade": "apoio", "inicio": "2026-01-02"})
        self.assertContains(self.client.get(r.url), "Atestado psicológico")
        self.entrar(tecnico)
        for tipo in ("atestado", "receita", "orientacoes", "comparecimento", "laudo"):
            self.assertEqual(self.client.get(self.url(tipo)).status_code, 403, tipo)

    def test_recepcao_so_declara_e_documento_nao_muda(self):
        self.chegou()
        self.entrar(self.a["recepcao"])
        self.assertEqual(self.client.get(self.url("atestado")).status_code, 403)
        r = self.client.post(self.url("comparecimento"), {"data": "2026-01-02", "chegada": "08:00", "saida": "09:00"})
        destino = r.url
        self.assertContains(self.client.get(destino), "Não é atestado")
        self.client.post(destino + "cancelar/", {"motivo": "horário digitado errado"})
        self.assertContains(self.client.get(destino), "Não entregue")
        definir_municipio(self.a["municipio"].pk)
        documento = Documento.objects.get()
        documento.titulo = "Outro"
        with self.assertRaises(DatabaseError), transaction.atomic():
            documento.save()
        definir_municipio(self.b["municipio"].pk)
        self.assertEqual(Documento.objects.count(), 0)

    def test_quantidade_por_extenso(self):
        self.assertEqual([por_extenso(n) for n in (1, 30, 100, 121)], ["um", "trinta", "cem", "cento e vinte e um"])

    def test_tecnico_de_saude_bucal_nao_recebe_perfil_de_dentista_nem_prescreve(self):
        definir_municipio(self.a["municipio"].pk)
        tecnico = self.profissional("322405", "multiprofissional", "tsb.perfil", base=702)
        profissional = nm.Profissional.objects.get(pk=tecnico.profissional_id_ref)
        form = UsuarioForm(
            {
                "usuario": "tsb.novo",
                "nome": "Teste",
                "senha": SENHA,
                "perfil": "odontologia",
                "estabelecimento": self.a["ubs"].pk,
                "profissional": profissional.pk,
            },
            municipio_id=self.a["municipio"].pk,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("só para cirurgião-dentista", str(form.errors["perfil"]))
        self.assertFalse(pode_prescrever("322405"))
        self.assertFalse(pode_prescrever("251510"))
        self.assertTrue(pode_prescrever("223208"))

    def test_tecnico_de_enfermagem_faz_triagem_sem_classificar_risco(self):
        tecnico = self.profissional("322205", "enfermagem", "tec.enf", base=703)
        self.chegou()
        definir_municipio(self.a["municipio"].pk)
        atendimento = Atendimento.objects.get()
        self.entrar(tecnico)
        url = f"/aps/atendimentos/{atendimento.pk}/escuta/"
        r = self.client.get(url)
        self.assertContains(r, "A classificação de risco é do enfermeiro")
        self.assertNotContains(r, 'name="risco"')
        r = self.client.post(url, {"queixa": "dor fictícia", "risco": "4", "desfecho": "liberado"})
        self.assertEqual(r.status_code, 302)
        definir_municipio(self.a["municipio"].pk)
        escuta = EscutaInicial.objects.get()
        self.assertEqual((escuta.risco, escuta.desfecho), ("", "aguardar"))
        self.assertContains(self.client.get("/aps/atendimentos/"), "Sem classificação")

from datetime import timedelta

from django.db import DatabaseError, transaction
from django.utils import timezone

from aps.models import Atendimento, Registro
from farmacia import regras
from farmacia.models import Dispensacao, ItemPrescrito, Pedido
from gestao.models import Insumo, Movimento, saldo
from nucleo import models
from nucleo.forms import UsuarioForm
from nucleo.tenant import definir_municipio
from nucleo.tests.base import SENHA, Base


class FarmaciaTest(Base):
    def setUp(self):
        super().setUp()
        definir_municipio(self.a["municipio"].pk)
        m = self.a["municipio"]
        self.ubs = self.a["ubs"]
        self.caf = models.Estabelecimento.objects.create(municipio=m, cnes="0000009", nome="CAF", tipo="caf")
        self.insumo = Insumo.objects.create(
            municipio=m, nome="Dipirona 500 mg", categoria="medicamento", estoque_minimo=10
        )

    def farmaceutico(self, login, **lotacao):
        definir_municipio(self.a["municipio"].pk)
        m = self.a["municipio"]
        usuario = models.Usuario.objects.create_user(username=login, password=SENHA, municipio=m)
        models.Atribuicao.objects.create(usuario=usuario, perfil="farmaceutico", municipio=m, **lotacao)
        return usuario

    def entrada(self, unidade, quantidade, lote, dias):
        definir_municipio(self.a["municipio"].pk)
        Movimento.objects.create(
            municipio=self.a["municipio"],
            estabelecimento=unidade,
            insumo=self.insumo,
            tipo="entrada",
            quantidade=quantidade,
            lote=lote,
            validade=timezone.localdate() + timedelta(days=dias),
            usuario_login="teste",
        )

    def em_estoque(self, unidade):
        definir_municipio(self.a["municipio"].pk)
        return saldo(Movimento.objects.filter(estabelecimento=unidade, insumo=self.insumo))

    def prescrito(self, quantidade):
        definir_municipio(self.a["municipio"].pk)
        profissional = models.Profissional.objects.create(nome="Med", cpf="", municipio=self.a["municipio"])
        return ItemPrescrito.objects.create(
            municipio=self.a["municipio"],
            estabelecimento=self.ubs,
            pessoa=self.a["pessoa"],
            profissional=profissional,
            cbo="225142",
            origem="aps",
            insumo=self.insumo,
            nome=self.insumo.nome,
            quantidade=quantidade,
        )

    def test_entrega_baixa_o_lote_que_vence_primeiro_e_bloqueia_vencido(self):
        self.entrada(self.ubs, 5, "VENCIDO", -1)
        self.entrada(self.ubs, 4, "NOVO", 300)
        self.entrada(self.ubs, 3, "CURTO", 30)
        item = self.prescrito(20)
        self.entrar(self.farmaceutico("farm.ubs", estabelecimento=self.ubs))
        self.assertContains(self.client.get("/farmacia/"), "Dipirona")
        self.client.post(f"/farmacia/entregar/{item.pk}/", {"quantidade": "8"})
        self.assertEqual(self.em_estoque(self.ubs), 12)  # há só 7 dentro da validade
        self.client.post(f"/farmacia/entregar/{item.pk}/", {"quantidade": "5"})
        self.assertEqual(self.em_estoque(self.ubs), 7)
        lotes = [(d.movimento.lote, d.quantidade) for d in Dispensacao.objects.order_by("pk")]
        self.assertEqual(lotes, [("CURTO", 3), ("NOVO", 2)])
        self.assertEqual(regras.disponivel(self.ubs.pk, self.insumo.pk), 2)
        with self.assertRaises(DatabaseError), transaction.atomic():
            Dispensacao.objects.update(quantidade=1)

    def test_pedido_da_unidade_e_envio_da_caf(self):
        self.entrada(self.caf, 100, "C1", 200)
        self.entrar(self.farmaceutico("farm.ubs", estabelecimento=self.ubs))
        self.client.post("/farmacia/pedir/")
        definir_municipio(self.a["municipio"].pk)
        pedido = Pedido.objects.get()
        self.assertEqual(pedido.quantidade, 20)
        self.assertEqual(self.client.post(f"/farmacia/caf/pedido/{pedido.pk}/", {"quantidade": "20"}).status_code, 403)
        self.entrar(self.farmaceutico("farm.caf", estabelecimento=self.caf))
        self.assertContains(self.client.get("/farmacia/caf/"), "Dipirona")
        self.client.post(f"/farmacia/caf/pedido/{pedido.pk}/", {"quantidade": "15", "acao": "enviar"})
        self.assertEqual((self.em_estoque(self.caf), self.em_estoque(self.ubs)), (85, 15))
        definir_municipio(self.a["municipio"].pk)
        self.assertEqual(Pedido.objects.get().situacao, "parcial")
        self.assertEqual(Movimento.objects.get(tipo="recebimento").lote, "C1")

    def test_quem_nao_e_da_farmacia_nao_entrega(self):
        item = self.prescrito(1)
        self.entrar(self.a["gerente"])
        self.assertEqual(self.client.get("/farmacia/").status_code, 403)
        self.assertEqual(self.client.post(f"/farmacia/entregar/{item.pk}/").status_code, 403)
        self.entrar(self.a["recepcao"])
        self.assertEqual(self.client.get("/farmacia/caf/").status_code, 403)

    def test_prontuario_vira_prescricao_e_relatorios_abrem(self):
        definir_municipio(self.a["municipio"].pk)
        profissional = models.Profissional.objects.create(nome="Med", cpf="", municipio=self.a["municipio"])
        atendimento = Atendimento.objects.create(
            municipio=self.a["municipio"], estabelecimento=self.ubs, pessoa=self.a["pessoa"], servico="demanda"
        )
        registro = Registro(municipio=self.a["municipio"], profissional=profissional, cbo="225142")
        regras.prescrever_do_registro(
            registro, atendimento, [{"nome": "dipirona 500 MG", "dose": "1 comprimido", "quantidade": 10}]
        )
        item = ItemPrescrito.objects.get()
        self.assertEqual((item.insumo, item.posologia), (self.insumo, "1 comprimido"))
        self.entrar(self.a["secretario"])
        for area in ("aps", "urgencia", "internacao", "farmacia", "vacinacao"):
            self.assertContains(self.client.get(f"/relatorios/?area={area}"), "Como cada indicador")
            self.assertEqual(self.client.get(f"/relatorios/?area={area}&formato=csv").status_code, 200)
        self.assertContains(self.client.get("/relatorios/?area=farmacia&formato=movimentos"), "CNES")

    def test_perfil_automatico_pelo_cbo(self):
        definir_municipio(self.a["municipio"].pk)
        m = self.a["municipio"]
        profissional = models.Profissional.objects.create(nome="Farm", cpf="", municipio=m)
        models.Lotacao.objects.create(profissional=profissional, estabelecimento=self.ubs, cbo="223405", municipio=m)
        form = UsuarioForm(
            {"usuario": "novo", "nome": "Farm", "senha": SENHA, "profissional": profissional.pk}, municipio_id=m.pk
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(
            (form.cleaned_data["perfil"], form.cleaned_data["estabelecimento"]), ("farmaceutico", self.ubs)
        )

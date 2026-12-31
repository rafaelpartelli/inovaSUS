from django.db import DatabaseError, connection, transaction

from nucleo import models
from nucleo.integridade import falhas_na_trilha
from nucleo.tenant import definir_municipio

from .base import Base


class Isolamento(Base):
    def test_sem_municipio_nada_aparece(self):
        definir_municipio(None)
        self.assertEqual(models.Pessoa.objects.count(), 0)

    def test_um_municipio_nao_ve_o_outro(self):
        definir_municipio(self.a["municipio"].pk)
        self.assertEqual(models.Pessoa.objects.count(), 2)
        self.assertFalse(models.Pessoa.objects.filter(pk=self.b["pessoa"].pk).exists())

    def test_nao_grava_em_outro_municipio(self):
        definir_municipio(self.a["municipio"].pk)
        with self.assertRaises(DatabaseError), transaction.atomic():
            models.Estabelecimento.objects.create(cnes="1234567", nome="x", tipo="ubs", municipio=self.b["municipio"])

    def test_nao_aponta_para_registro_de_outro_municipio(self):
        definir_municipio(self.a["municipio"].pk)
        with self.assertRaises(DatabaseError), transaction.atomic():
            models.Equipe.objects.create(
                estabelecimento_id=self.b["ubs"].pk,
                ine="9999999999",
                nome="x",
                tipo="esf",
                municipio=self.a["municipio"],
            )
            with connection.cursor() as cursor:
                cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")

    def test_aplicacao_nao_apaga_cadastro(self):
        definir_municipio(self.a["municipio"].pk)
        with self.assertRaises(DatabaseError), transaction.atomic():
            models.Pessoa.objects.filter(pk=self.a["pessoa"].pk).delete()

    def test_documento_vai_cifrado_para_o_banco(self):
        definir_municipio(self.a["municipio"].pk)
        with connection.cursor() as cursor:
            cursor.execute("SELECT cpf, cns FROM nucleo_pessoa WHERE id = %s", [self.a["pessoa"].pk])
            cpf, cns = cursor.fetchone()
        self.assertTrue(cpf.startswith("v1:"))
        self.assertNotIn(self.a["pessoa"].cpf, cpf)
        self.assertNotIn(self.a["pessoa"].cns, cns)


class Trilha(Base):
    def gravar(self, n=3):
        definir_municipio(self.a["municipio"].pk)
        for i in range(n):
            models.RegistroAuditoria.objects.create(
                municipio=self.a["municipio"], usuario_id_ref=1, usuario_login="t", acao=f"a{i}", ip="10.0.0.1"
            )

    def test_encadeada_e_integra(self):
        self.gravar()
        r = self.trilha(self.a["municipio"])
        self.assertEqual([x.hash_anterior for x in r[1:]], [x.hash for x in r[:-1]])
        self.assertEqual(falhas_na_trilha(self.a["municipio"].pk), [])

    def test_aplicacao_nao_altera_nem_apaga(self):
        self.gravar()
        for operacao in (lambda q: q.update(acao="outra"), lambda q: q.delete()):
            with self.assertRaises(DatabaseError), transaction.atomic():
                operacao(models.RegistroAuditoria.objects.all())

    def test_nem_o_dono_altera_e_adulteracao_aparece(self):
        self.gravar()
        with connection.cursor() as cursor:
            cursor.execute("RESET ROLE")
        with self.assertRaises(DatabaseError), transaction.atomic():
            models.RegistroAuditoria.objects.update(acao="outra")
        # Alguém com poder no banco desliga a proteção: a conferência acusa.
        with connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
            cursor.execute("ALTER TABLE nucleo_registroauditoria DISABLE TRIGGER imutavel")
            cursor.execute(
                "UPDATE nucleo_registroauditoria SET acao = 'x' WHERE id = "
                "(SELECT min(id) FROM nucleo_registroauditoria WHERE municipio_id = %s)",
                [self.a["municipio"].pk],
            )
        self.assertEqual(len(falhas_na_trilha(self.a["municipio"].pk)), 1)

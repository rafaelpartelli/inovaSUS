import base64

from django.conf import settings
from django.test import SimpleTestCase, override_settings

from nucleo import cripto
from nucleo import validadores as v
from nucleo.management.commands.dados_ficticios import cns_ficticio, cpf_ficticio


class Documentos(SimpleTestCase):
    def test_cpf(self):
        self.assertTrue(v.cpf_valido(cpf_ficticio(7)))
        self.assertFalse(v.cpf_valido("11111111111"))
        self.assertFalse(v.cpf_valido(cpf_ficticio(7)[:-1] + "x"))

    def test_cns_provisorio_e_definitivo(self):
        self.assertTrue(v.cns_valido(cns_ficticio(3)))
        base = "10000000001"
        soma = sum(int(d) * p for d, p in zip(base, range(15, 4, -1)))
        dv, meio = 11 - soma % 11, "000"
        if dv == 11:
            dv = 0
        elif dv == 10:
            dv, meio = 11 - (soma + 2) % 11, "001"
        self.assertTrue(v.cns_valido(f"{base}{meio}{dv}"))
        self.assertFalse(v.cns_valido("000000000000000"))

    def test_cnpj_com_letras_exemplo_da_receita(self):
        self.assertEqual(v.cnpj_dv("12ABC34501DE"), "35")
        self.assertTrue(v.cnpj_valido(v.normalizar_cnpj("12.abc.345/01de-35")))
        self.assertFalse(v.cnpj_valido("12ABC34501DE36"))


class Cifragem(SimpleTestCase):
    def test_ida_volta_e_contexto(self):
        cifrado = cripto.cifrar("segredo", "t.a")
        self.assertNotIn("segredo", cifrado)
        self.assertNotEqual(cifrado, cripto.cifrar("segredo", "t.a"))
        self.assertEqual(cripto.decifrar(cifrado, "t.a"), "segredo")
        with self.assertRaises(cripto.FalhaDeDecifragem):
            cripto.decifrar(cifrado, "t.b")

    def test_rotacao_de_chave(self):
        antigo = cripto.cifrar("x", "c")
        nova = {"2": b"n" * 32, **settings.CHAVES_CAMPO}
        with override_settings(CHAVES_CAMPO=nova):
            self.assertEqual(cripto.decifrar(antigo, "c"), "x")
            self.assertTrue(cripto.cifrar("x", "c").startswith("v2:"))

    def test_ler_chaves(self):
        texto = "1:" + base64.b64encode(b"k" * 32).decode()
        self.assertEqual(list(cripto.ler_chaves(texto)), ["1"])

    def test_indice_separa_municipios(self):
        self.assertNotEqual(cripto.indice("1", 1, "cpf"), cripto.indice("1", 2, "cpf"))

import base64
import json
import time
from unittest import mock

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from django.test import override_settings

from aps import models as aps
from integracoes import govbr, ia, rnds
from integracoes.http import Falha
from nucleo import models as nm
from nucleo.management.commands.dados_ficticios import cpf_ficticio
from nucleo.tenant import definir_municipio
from nucleo.tests.base import Base

GOVBR = {
    "GOVBR_CLIENT_ID": "cliente",
    "GOVBR_SEGREDO": "segredo",
    "GOVBR_RETORNO": "https://exemplo/entrar/govbr/retorno/",
    "GOVBR_URL": "https://sso.staging.acesso.gov.br",
}


def b64(dados):
    return base64.urlsafe_b64encode(dados).decode().rstrip("=")


def assinar(chave, **corpo):
    partes = f"{b64(json.dumps({'alg': 'RS256', 'kid': 'k1'}).encode())}.{b64(json.dumps(corpo).encode())}"
    return f"{partes}.{b64(chave.sign(partes.encode(), padding.PKCS1v15(), hashes.SHA256()))}"


class IntegracoesTest(Base):
    def test_nada_ligado_sem_configuracao(self):
        self.assertFalse(govbr.ligado())
        self.assertFalse(rnds.ligado())
        self.assertEqual(self.client.get("/entrar/govbr/").status_code, 404)
        self.entrar(self.a["secretario"])
        r = self.client.get("/integracoes/")
        self.assertContains(r, "Envio desligado")
        self.assertContains(r, "certificado ICP-Brasil")

    def test_perfis(self):
        self.entrar(self.a["recepcao"])
        self.assertEqual(self.client.get("/integracoes/").status_code, 403)
        self.assertEqual(self.client.get("/relatorios/").status_code, 403)
        self.assertEqual(self.client.get("/cadsus/").status_code, 200)
        self.entrar(self.a["secretario"])
        self.assertEqual(self.client.get("/cadsus/").status_code, 403)

    @override_settings(**GOVBR)
    def test_entrada_govbr_so_com_assinatura_e_conta_conhecida(self):
        definir_municipio(self.a["municipio"].pk)
        cpf = cpf_ficticio(700)
        prof = nm.Profissional.objects.create(nome="Dr. Gov", cpf=cpf, municipio=self.a["municipio"])
        self.a["medico"].profissional_id_ref = prof.pk
        self.a["medico"].save()
        definir_municipio(None)
        chave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        n = chave.public_key().public_numbers()
        jwks = {"keys": [{"kid": "k1", "e": b64(n.e.to_bytes(3, "big")), "n": b64(n.n.to_bytes(256, "big"))}]}

        def voltar(sub, nonce_errado=False):
            self.client.logout()
            ida = self.client.get("/entrar/govbr/")
            self.assertIn("code_challenge_method=S256", ida["Location"])
            pedido = self.client.session["govbr"]
            token = assinar(
                chave,
                sub=sub,
                aud="cliente",
                iss="https://sso.staging.acesso.gov.br/",
                exp=time.time() + 60,
                nonce="outro" if nonce_errado else pedido["nonce"],
            )
            with mock.patch("integracoes.govbr.pedir_json", side_effect=[{"id_token": token}, jwks]):
                return self.client.get("/entrar/govbr/retorno/", {"code": "c", "state": pedido["state"]})

        # Médico continua obrigado ao segundo fator.
        self.assertRedirects(voltar(cpf), "/segundo-fator/", fetch_redirect_response=False)
        for resposta in (voltar(cpf_ficticio(701)), voltar(cpf, nonce_errado=True)):
            self.assertRedirects(resposta, "/entrar/", fetch_redirect_response=False)
            self.assertNotIn("_auth_user_id", self.client.session)

    def test_cadsus_preenche_o_cadastro_sem_dado_no_endereco(self):
        achado = rnds.ler_paciente(
            {
                "name": [{"text": "Ana Teste"}],
                "birthDate": "1990-02-01",
                "gender": "female",
                "identifier": [{"system": f"{rnds.SISTEMA}cpf", "value": cpf_ficticio(800)}],
            }
        )
        self.entrar(self.a["recepcao"])
        with (
            mock.patch("integracoes.rnds.ligado", return_value=True),
            mock.patch("integracoes.rnds.consultar_cidadao", return_value=achado),
        ):
            self.assertContains(self.client.post("/cadsus/", {"documento": cpf_ficticio(800)}), "Ana Teste")
        r = self.client.post("/cadsus/", {"acao": "usar"})
        self.assertRedirects(r, "/cidadaos/novo/", fetch_redirect_response=False)
        self.assertContains(self.client.get("/cidadaos/novo/"), "Ana Teste")
        self.assertIn("consultou_cadsus", [x.acao for x in self.trilha(self.a["municipio"])])

    @override_settings(IA_URL="http://127.0.0.1:11434")
    def test_assistente_nao_leva_documento_nem_sai_da_rede(self):
        with mock.patch("integracoes.ia.pedir_json", return_value={"response": "ok"}) as chamada:
            self.assertEqual(ia.perguntar("Como melhorar o pré-natal?"), "ok")
            with self.assertRaises(Falha):
                ia.perguntar("CPF 123.456.789-09 do paciente")
            with override_settings(IA_URL="http://8.8.8.8"), self.assertRaises(Falha):
                ia.perguntar("oi")
        self.assertEqual(chamada.call_count, 1)

    def test_relatorio_conta_so_o_proprio_municipio_e_esconde_numero_pequeno(self):
        for m in (self.a, self.b):
            definir_municipio(m["municipio"].pk)
            aps.Atendimento.objects.create(municipio=m["municipio"], estabelecimento=m["ubs"], pessoa=m["pessoa"])
        definir_municipio(None)
        self.entrar(self.a["secretario"])
        r = self.client.get("/relatorios/")
        self.assertEqual(r.context["total"], 1)
        self.assertNotContains(r, "Maria Exemplo")
        csv = self.client.get("/relatorios/", {"formato": "csv"})
        self.assertIn("Tipo de serviço;Demanda espontânea;1;100", csv.content.decode("utf-8-sig"))
        # Datas inválidas não quebram a página.
        self.assertEqual(self.client.get("/relatorios/", {"inicio": "2026-13-40"}).status_code, 200)

    @override_settings(SEM_HTTPS=True)
    def test_modo_sem_https_avisa_e_nao_usa_producao(self):
        self.assertContains(self.client.get("/entrar/"), "somente dados fictícios")
        with override_settings(**GOVBR, GOVBR_AMBIENTE="producao"):
            self.assertFalse(govbr.ligado())
        with override_settings(RNDS_AMBIENTE="producao"):
            self.assertIn("HTTPS ligado", rnds.pendencias())

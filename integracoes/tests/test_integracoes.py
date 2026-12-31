import base64
import json
import os
import subprocess
import tempfile
import time
from datetime import UTC, datetime, timedelta
from unittest import mock

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import override_settings

from aps import models as aps
from integracoes import config, govbr, ia, rnds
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
        self.assertFalse(govbr.ligado(config.carregar(None)))
        self.assertFalse(rnds.ligado(config.carregar(None)))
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
            self.assertEqual(ia.perguntar(config.carregar(None), "Como melhorar o pré-natal?"), "ok")
            with self.assertRaises(Falha):
                ia.perguntar(config.carregar(None), "CPF 123.456.789-09 do paciente")
            with override_settings(IA_URL="http://8.8.8.8"), self.assertRaises(Falha):
                ia.perguntar(config.carregar(None), "oi")
        self.assertEqual(chamada.call_count, 1)

    def test_assistente_com_chave_reconhece_o_provedor(self):
        casos = {
            "sk-ant-teste": ("api.anthropic.com", {"content": [{"type": "text", "text": "ok"}]}),
            "sk-teste": ("api.openai.com", {"choices": [{"message": {"content": "ok"}}]}),
            "AIzaTeste": ("generativelanguage.googleapis.com", {"choices": [{"message": {"content": "ok"}}]}),
        }
        for chave, (host, resposta) in casos.items():
            cfg = config.carregar(None)
            cfg.IA_CHAVE = chave
            with mock.patch("integracoes.ia.pedir_json", return_value=resposta) as chamada:
                self.assertEqual(ia.perguntar(cfg, "oi"), "ok")
                self.assertIn(host, chamada.call_args.args[0])
                with self.assertRaises(Falha):
                    ia.perguntar(cfg, "CPF 123.456.789-09")
            self.assertEqual(chamada.call_count, 1)

    def test_ti_grava_so_a_chave_e_ela_nao_volta_para_a_tela(self):
        self.entrar(self.a["ti"])
        r = self.client.post("/configuracao/", {"passo": "ia", "ia-IA_CHAVE": "sk-ant-segredo123"}, follow=True)
        self.assertContains(r, "Anthropic (Claude)")
        self.assertNotContains(r, "segredo123")
        definir_municipio(self.a["municipio"].pk)
        self.assertEqual(config.carregar(self.a["municipio"].pk).IA_CHAVE, "sk-ant-segredo123")
        self.client.post("/configuracao/", {"passo": "ia", "ia-remover": "on"})
        definir_municipio(self.a["municipio"].pk)
        self.assertEqual(config.carregar(self.a["municipio"].pk).IA_CHAVE, "")

    def salvar_ia(self, **dados):
        return self.client.post("/configuracao/", {"passo": "ia", **{f"ia-{c}": v for c, v in dados.items()}})

    def em_uso(self):
        definir_municipio(self.a["municipio"].pk)
        return config.carregar(self.a["municipio"].pk)

    def test_qualquer_modelo_e_a_chave_nao_muda_de_destino(self):
        self.entrar(self.a["ti"])
        self.salvar_ia(IA_CHAVE="sk-or-segredo")
        self.assertEqual(ia.destino(self.em_uso())[::2], ("openrouter", "openrouter/free"))
        # Trocar de servidor sem digitar a chave não leva a chave antiga junto.
        r = self.salvar_ia(IA_SERVICO="compativel", IA_URL="https://8.8.8.8/v1", IA_MODELO="modelo-x")
        self.assertContains(r, "Informe a chave de API")
        r = self.salvar_ia(IA_SERVICO="compativel", IA_URL="http://8.8.8.8/v1", IA_MODELO="m", IA_CHAVE="k")
        self.assertContains(r, "precisa começar com https")
        r = self.salvar_ia(IA_SERVICO="compativel", IA_URL="http://169.254.169.254/v1", IA_MODELO="m")
        self.assertContains(r, "precisa começar com https")
        self.salvar_ia(IA_SERVICO="compativel", IA_URL="http://127.0.0.1:1234/v1", IA_MODELO="modelo-x")
        cfg = self.em_uso()
        self.assertEqual((cfg.IA_CHAVE, ia.saida(cfg)), ("", ""))
        resposta = {"choices": [{"message": {"content": "<think>x</think> ok"}}]}
        with mock.patch("integracoes.ia.pedir_json", return_value=resposta) as chamada:
            self.assertEqual(ia.perguntar(cfg, "oi"), "ok")
        self.assertEqual(chamada.call_args.args[0], "http://127.0.0.1:1234/v1/chat/completions")
        self.assertNotIn("Authorization", chamada.call_args.kwargs["cabecalhos"])
        self.salvar_ia(remover="on")
        self.assertFalse(ia.ligado(self.em_uso()))

    def test_ti_gera_chave_e_le_a_resposta_cifrada_do_govbr(self):
        self.entrar(self.a["ti"])
        dados = {"passo": "pgp", "pgp-nome": "Ti Ficticio", "pgp-email": "ti@exemplo.test"}
        self.client.post("/configuracao/", dados)
        publica = self.client.get("/configuracao/?baixar=chave").content
        self.assertIn(b"BEGIN PGP PUBLIC KEY", publica)
        texto = b"Client ID: cliente-ficticio-1\nSecret: segredo-ficticio-123\n"
        with tempfile.TemporaryDirectory() as pasta:
            ambiente = {**os.environ, "GNUPGHOME": pasta}
            gpg = ["gpg", "--batch", "--quiet", "--trust-model", "always"]
            subprocess.run([*gpg, "--import"], input=publica, env=ambiente, check=True, capture_output=True)
            cifrado = subprocess.run(
                [*gpg, "--encrypt", "--recipient", "ti@exemplo.test"],
                input=texto,
                env=ambiente,
                check=True,
                capture_output=True,
            ).stdout
            subprocess.run(["gpgconf", "--kill", "all"], env=ambiente, capture_output=True, check=False)
        anexo = SimpleUploadedFile("credencial.gpg", cifrado)
        r = self.client.post("/configuracao/", {"passo": "credencial", "cred-anexo": anexo}, follow=True)
        self.assertNotContains(r, "segredo-ficticio-123")
        definir_municipio(self.a["municipio"].pk)
        cfg = config.carregar(self.a["municipio"].pk)
        self.assertEqual((cfg.GOVBR_CLIENT_ID, cfg.GOVBR_SEGREDO), ("cliente-ficticio-1", "segredo-ficticio-123"))

    def test_sair_tambem_encerra_a_sessao_do_govbr(self):
        self.entrar(self.a["ti"])
        sessao = self.client.session
        sessao["govbr_saida"] = "https://exemplo.gov.br/entrar/"
        sessao.save()
        r = self.client.post("/sair/")
        self.assertContains(r, "sso.staging.acesso.gov.br/logout?post_logout_redirect_uri=")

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
            self.assertFalse(govbr.ligado(config.carregar(None)))
        with override_settings(RNDS_AMBIENTE="producao"):
            self.assertIn("HTTPS ligado", rnds.pendencias(config.carregar(None)))

    def test_ti_configura_pela_tela_sem_segredo_voltar(self):
        definir_municipio(self.a["municipio"].pk)
        chave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        nome = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "SECRETARIA FICTICIA")])
        agora = datetime.now(UTC)
        cert = (
            x509.CertificateBuilder()
            .subject_name(nome)
            .issuer_name(nome)
            .public_key(chave.public_key())
            .serial_number(1)
            .not_valid_before(agora - timedelta(days=1))
            .not_valid_after(agora + timedelta(days=200))
            .sign(chave, hashes.SHA256())
        )
        pfx = pkcs12.serialize_key_and_certificates(
            b"a1", chave, cert, None, serialization.BestAvailableEncryption(b"senha-do-pfx")
        )
        definir_municipio(None)

        self.entrar(self.a["secretario"])
        self.assertEqual(self.client.get("/configuracao/").status_code, 403)
        self.entrar(self.a["ti"])
        dados = {"passo": "rnds", "rnds-RNDS_AMBIENTE": "homologacao", "rnds-senha": "errada"}
        errada = {**dados, "rnds-arquivo": SimpleUploadedFile("c.pfx", pfx)}
        self.assertContains(self.client.post("/configuracao/", errada), "senha está certa")
        certa = {**dados, "rnds-senha": "senha-do-pfx", "rnds-arquivo": SimpleUploadedFile("c.pfx", pfx)}
        self.assertEqual(self.client.post("/configuracao/", certa).status_code, 302)
        self.client.post(
            "/configuracao/",
            {
                "passo": "govbr",
                "govbr-GOVBR_AMBIENTE": "homologacao",
                "govbr-GOVBR_CLIENT_ID": "abc",
                "govbr-GOVBR_SEGREDO": "segredo-muito-secreto",
            },
        )
        pagina = self.client.get("/configuracao/")
        self.assertContains(pagina, "SECRETARIA FICTICIA")
        self.assertNotContains(pagina, "segredo-muito-secreto")
        self.assertNotContains(pagina, "PRIVATE KEY")

        definir_municipio(self.a["municipio"].pk)
        cfg = config.carregar(self.a["municipio"].pk)
        self.assertTrue(rnds.ligado(cfg))
        self.assertTrue(govbr.ligado(cfg))
        rnds._contexto(cfg)  # o certificado convertido carrega de verdade
        with connection.cursor() as cursor:
            cursor.execute("SELECT dados FROM integracoes_configuracao")
            self.assertNotIn("segredo", cursor.fetchone()[0])
        definir_municipio(self.b["municipio"].pk)
        self.assertFalse(rnds.ligado(config.carregar(self.b["municipio"].pk)))
        trilha = " ".join(x.detalhe for x in self.trilha(self.a["municipio"]))
        self.assertIn("GOVBR_SEGREDO", trilha)
        self.assertNotIn("segredo-muito-secreto", trilha)

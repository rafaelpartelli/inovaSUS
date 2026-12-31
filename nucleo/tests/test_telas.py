import pyotp
from django.test import override_settings

from nucleo import models
from nucleo.management.commands.dados_ficticios import cpf_ficticio
from nucleo.tenant import definir_municipio

from .base import SENHA, Base


class Login(Base):
    def test_bloqueia_apos_cinco_erros(self):
        for _ in range(5):
            self.client.post("/entrar/", {"usuario": "recepcao.1", "senha": "errada"})
        r = self.client.post("/entrar/", {"usuario": "recepcao.1", "senha": SENHA})
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_perfil_sensivel_exige_segundo_fator(self):
        r = self.client.post("/entrar/", {"usuario": "ti.1", "senha": SENHA})
        self.assertRedirects(r, "/segundo-fator/", fetch_redirect_response=False)
        self.assertRedirects(self.client.get("/auditoria/"), "/segundo-fator/", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/api/v1/equipes").status_code, 401)
        self.client.get("/segundo-fator/")
        segredo = self.client.session["totp_novo"]
        self.assertEqual(self.client.get("/segundo-fator/qr.svg")["Content-Type"], "image/svg+xml")
        codigo = pyotp.TOTP(segredo).now()
        r = self.client.post("/segundo-fator/", {"codigo": codigo})
        self.assertRedirects(r, "/", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/auditoria/").status_code, 200)
        # O mesmo código não serve duas vezes.
        self.client.logout()
        self.client.post("/entrar/", {"usuario": "ti.1", "senha": SENHA})
        r = self.client.post("/segundo-fator/", {"codigo": codigo})
        self.assertEqual(r.status_code, 200)

    def test_nao_redireciona_para_fora(self):
        r = self.client.post("/entrar/?next=https://exemplo.invalid/", {"usuario": "recepcao.1", "senha": SENHA})
        self.assertEqual(r.headers["Location"], "/")


class Acesso(Base):
    @override_settings(ATRAS_DE_PROXY=True)
    def test_trilha_guarda_o_ip_informado_pelo_proxy(self):
        self.entrar(self.a["recepcao"])
        self.client.get(f"/cidadaos/{self.a['pessoa'].pk}/", HTTP_X_FORWARDED_FOR="1.2.3.4, 10.9.8.7")
        self.assertEqual(self.trilha(self.a["municipio"])[-1].ip, "10.9.8.7")

    def test_direcao_e_ti_nao_abrem_cadastro(self):
        for perfil in ("ti", "secretario"):
            self.entrar(self.a[perfil])
            r = self.client.get(f"/cidadaos/{self.a['pessoa'].pk}/")
            self.assertEqual(r.status_code, 403)
        self.assertIn("acesso_negado", [x.acao for x in self.trilha(self.a["municipio"])])

    def test_recepcao_abre_e_fica_registrado(self):
        self.entrar(self.a["recepcao"])
        r = self.client.get(f"/cidadaos/{self.a['pessoa'].pk}/")
        self.assertContains(r, "Maria Exemplo")
        self.assertEqual(self.trilha(self.a["municipio"])[-1].acao, "leu")

    def test_outro_municipio_nao_existe(self):
        self.entrar(self.a["recepcao"])
        self.assertEqual(self.client.get(f"/cidadaos/{self.b['pessoa'].pk}/").status_code, 404)

    def test_agente_so_ve_a_microarea_e_justifica_o_resto(self):
        self.entrar(self.a["acs"])
        r = self.client.post("/cidadaos/", {"q": "o"})
        r = self.client.post("/cidadaos/", {"q": "joana"})
        self.assertNotContains(r, "Joana Modelo")
        url = f"/cidadaos/{self.a['fora'].pk}/"
        self.assertContains(self.client.get(url), "fora da sua área")
        self.assertContains(self.client.post(url, {"justificativa": "curta"}), "fora da sua área")
        r = self.client.post(url, {"justificativa": "Visita solicitada pela enfermeira da equipe"})
        self.assertRedirects(r, url, fetch_redirect_response=False)
        self.assertContains(self.client.get(url), "Joana Modelo")
        self.assertIn("acesso_excepcional", [x.acao for x in self.trilha(self.a["municipio"])])

    def test_agente_nao_altera_territorio_de_outro(self):
        self.entrar(self.a["acs"])
        fora = self.a["fora"].domicilio_id
        self.assertEqual(self.client.get(f"/domicilios/{fora}/").status_code, 404)
        url = f"/cidadaos/{self.a['fora'].pk}/"
        self.client.post(url, {"justificativa": "Visita solicitada pela enfermeira da equipe"})
        self.assertNotContains(self.client.get(url + "editar/"), 'name="domicilio"')

    def test_busca_por_cpf(self):
        self.entrar(self.a["recepcao"])
        r = self.client.post("/cidadaos/", {"q": self.a["pessoa"].cpf})
        self.assertContains(r, "Maria Exemplo")
        self.assertNotIn(self.a["pessoa"].cpf, self.trilha(self.a["municipio"])[-1].detalhe)

    def test_encerrar_acesso_vale_na_hora(self):
        definir_municipio(self.a["municipio"].pk)
        atribuicao = models.Atribuicao.objects.get(usuario=self.a["recepcao"])
        self.entrar(self.a["ti"])
        self.client.post(f"/usuarios/{atribuicao.pk}/encerrar/")
        self.entrar(self.a["recepcao"])
        self.assertEqual(self.client.get(f"/cidadaos/{self.a['pessoa'].pk}/").status_code, 403)

    def test_duas_lotacoes_exigem_escolha_e_so_uma_vale(self):
        definir_municipio(self.a["municipio"].pk)
        extra = models.Atribuicao.objects.create(
            usuario=self.a["recepcao"], perfil="gerente", estabelecimento=self.a["ubs"], municipio=self.a["municipio"]
        )
        self.entrar(self.a["recepcao"])
        self.assertRedirects(self.client.get("/"), "/acesso/", fetch_redirect_response=False)
        self.client.post("/acesso/", {"acesso": extra.pk})
        self.assertEqual(self.client.get(f"/cidadaos/{self.a['pessoa'].pk}/").status_code, 403)


class Cadastros(Base):
    def dados(self, **extra):
        return {"nome": "Pedro Ensaio", "sexo": "M", "raca_cor": "branca", "nascimento": "1990-05-01", **extra}

    def test_sem_documento_e_atendido_com_prazo(self):
        self.entrar(self.a["recepcao"])
        r = self.client.post("/cidadaos/novo/", self.dados(sem_documento_motivo="urgencia"))
        self.assertEqual(r.status_code, 302)
        definir_municipio(self.a["municipio"].pk)
        self.assertIsNotNone(models.Pessoa.objects.get(nome="Pedro Ensaio").regularizar_ate)

    def test_sem_cpf_e_sem_motivo_explica(self):
        self.entrar(self.a["recepcao"])
        self.assertContains(self.client.post("/cidadaos/novo/", self.dados()), "informe o motivo")

    def test_nao_duplica(self):
        self.entrar(self.a["recepcao"])
        r = self.client.post("/cidadaos/novo/", self.dados(cpf=self.a["pessoa"].cpf))
        self.assertContains(r, "Já existe cadastro com este CPF")
        self.client.post("/cidadaos/novo/", self.dados(cpf=cpf_ficticio(900)))
        r = self.client.post("/cidadaos/novo/", self.dados(cpf=cpf_ficticio(901)))
        self.assertContains(r, "Já há cadastro com este nome")

    def test_gerente_nao_usa_dado_de_outro_municipio(self):
        self.entrar(self.a["gerente"])
        r = self.client.post("/microareas/novo/", {"equipe": self.b["equipe"].pk, "codigo": "09"})
        self.assertEqual(r.status_code, 200)

    def test_listas_e_formularios_abrem(self):
        self.entrar(self.a["ti"])
        for url in (
            "/",
            "/estabelecimentos/",
            "/equipes/",
            "/profissionais/",
            "/lotacoes/",
            "/microareas/",
            "/domicilios/",
            "/usuarios/",
            "/usuarios/novo/",
            "/auditoria/",
            "/estabelecimentos/novo/",
            f"/equipes/{self.a['equipe'].pk}/",
            "/profissionais/novo/",
            "/lotacoes/novo/",
        ):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertNotContains(self.client.get("/profissionais/"), self.a["agente"].cpf)

    def test_cria_usuario(self):
        self.entrar(self.a["ti"])
        r = self.client.post(
            "/usuarios/novo/",
            {
                "usuario": "novo.medico",
                "nome": "Novo",
                "senha": SENHA,
                "perfil": "medico",
                "estabelecimento": self.a["ubs"].pk,
                "profissional": self.a["agente"].pk,
            },
        )
        self.assertEqual(r.status_code, 302)


class Conta(Base):
    def test_troca_a_propria_senha_e_continua_conectado(self):
        self.entrar(self.a["recepcao"])
        nova = "outra-senha-bem-comprida"
        r = self.client.post("/senha/", {"old_password": SENHA, "new_password1": nova, "new_password2": nova})
        self.assertRedirects(r, "/", fetch_redirect_response=False)
        self.assertContains(self.client.get("/sobre/"), "inovaSUS")
        self.assertIn("alterou_senha", [x.acao for x in self.trilha(self.a["municipio"])])

    def test_menu_rapido_segue_o_perfil(self):
        self.entrar(self.a["recepcao"])
        r = self.client.get("/")
        self.assertContains(r, "Novo cidadão")
        self.assertNotContains(r, "Auditoria")


class Api(Base):
    def test_cria_e_busca(self):
        self.entrar(self.a["recepcao"])
        r = self.client.post(
            "/api/v1/pessoas",
            {"nome": "Api Teste", "sexo": "F", "raca_cor": "preta", "cpf": cpf_ficticio(950)},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 201, r.content)
        r = self.client.post("/api/v1/pessoas/busca", {"cpf": cpf_ficticio(950)}, content_type="application/json")
        self.assertEqual([p["nome"] for p in r.json()], ["Api Teste"])
        self.assertNotIn("cpf", r.json()[0])

    def test_sem_permissao_e_sem_login(self):
        self.assertEqual(self.client.get("/api/v1/equipes").status_code, 401)
        self.entrar(self.a["secretario"])
        r = self.client.post("/api/v1/pessoas/busca", {"cpf": "1"}, content_type="application/json")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.client.get("/api/v1/openapi.json").status_code, 200)

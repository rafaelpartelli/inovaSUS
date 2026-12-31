from django.db import connection
from django.test import TestCase

from nucleo import models
from nucleo.management.commands.dados_ficticios import cns_ficticio, cpf_ficticio
from nucleo.tenant import definir_municipio

SENHA = "senha-de-teste-bem-longa"


class Base(TestCase):
    """Cria dois municípios fictícios e passa a usar o papel restrito da aplicação,
    para o RLS valer nos testes como vale em produção."""

    @classmethod
    def setUpTestData(cls):
        cls.a = cls.montar("0000001", "Vila A", "0000001", 1)
        cls.b = cls.montar("0000002", "Vila B", "0000002", 500)
        definir_municipio(None)

    @staticmethod
    def montar(ibge, nome, cnes, base):
        m = models.Municipio.objects.create(ibge=ibge, nome=nome, uf="ZZ")
        definir_municipio(m.pk)
        d = {"municipio": m}
        d["ubs"] = ubs = models.Estabelecimento.objects.create(cnes=cnes, nome=f"UBS {nome}", tipo="ubs", municipio=m)
        equipe = models.Equipe.objects.create(
            estabelecimento=ubs, ine=f"00000{ibge[2:]}", nome="Verde", tipo="esf", municipio=m
        )
        d["equipe"] = equipe
        d["agente"] = models.Profissional.objects.create(nome="Agente", cpf=cpf_ficticio(base), municipio=m)
        area = models.Microarea.objects.create(equipe=equipe, codigo="01", agente=d["agente"], municipio=m)
        outra = models.Microarea.objects.create(equipe=equipe, codigo="02", municipio=m)
        d["casa"] = models.Domicilio.objects.create(microarea=area, logradouro="Rua A", municipio=m)
        casa_fora = models.Domicilio.objects.create(microarea=outra, logradouro="Rua B", municipio=m)
        comum = {"sexo": "F", "raca_cor": "parda", "municipio": m}
        d["pessoa"] = models.Pessoa.objects.create(
            nome="Maria Exemplo", cpf=cpf_ficticio(base + 1), cns=cns_ficticio(base), domicilio=d["casa"], **comum
        )
        d["fora"] = models.Pessoa.objects.create(
            nome="Joana Modelo", cpf=cpf_ficticio(base + 2), domicilio=casa_fora, **comum
        )
        for perfil in ("ti", "secretario", "recepcao", "acs", "medico", "auditoria", "gerente"):
            u = models.Usuario.objects.create_user(
                username=f"{perfil}.{ibge[-1]}",
                password=SENHA,
                municipio=m,
                profissional_id_ref=d["agente"].pk if perfil == "acs" else None,
            )
            unidade = ubs if perfil in ("recepcao", "acs", "medico", "gerente") else None
            models.Atribuicao.objects.create(usuario=u, perfil=perfil, estabelecimento=unidade, municipio=m)
            d[perfil] = u
        return d

    def setUp(self):
        with connection.cursor() as cursor:
            cursor.execute("SET ROLE inovasus_app")

    def tearDown(self):
        with connection.cursor() as cursor:
            cursor.execute("RESET ROLE")

    def entrar(self, usuario, segundo_fator=True):
        self.client.force_login(usuario)
        if segundo_fator:
            s = self.client.session
            s["segundo_fator"] = True
            s.save()

    def trilha(self, municipio):
        definir_municipio(municipio.pk)
        return list(models.RegistroAuditoria.objects.filter(municipio=municipio).order_by("id"))

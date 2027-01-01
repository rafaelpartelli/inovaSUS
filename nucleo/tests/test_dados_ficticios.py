import os
from unittest import mock

from django.core.management import call_command
from django.test import TestCase, override_settings

from nucleo import models
from nucleo.acesso import ESCOLHAS_PERFIL, PERFIS, atribuicoes_vigentes
from nucleo.tenant import definir_municipio

SENHA = "senha-ficticia-bem-longa"


@override_settings(DEBUG=True)
class UsuariosDeTesteTest(TestCase):
    def rodar(self, senha=SENHA):
        with mock.patch.dict(os.environ, {"INOVASUS_SENHA_DEMO": senha}):
            call_command("dados_ficticios", stdout=mock.MagicMock())

    def test_nomes_sem_demo_e_usuario_alheio_intocado(self):
        real = models.Municipio.objects.create(ibge="0000009", nome="Outra", uf="ZZ")
        alheio = models.Usuario.objects.create_user(username="admin", password=SENHA, municipio=real)
        self.rodar()
        self.rodar("outra-senha-ficticia-longa")
        alheio.refresh_from_db()
        self.assertTrue(alheio.check_password(SENHA) and alheio.is_active)
        medico = models.Usuario.objects.get(username="medico.ps")
        self.assertTrue(medico.check_password("outra-senha-ficticia-longa"))
        self.assertTrue(models.Usuario.objects.filter(username="acs").exists())
        self.assertFalse(models.Usuario.objects.filter(username__startswith="demo.").exists())

    def test_superusuario_so_no_modo_de_teste(self):
        with override_settings(SENHA_TESTE=False):
            self.rodar()
        self.assertFalse(models.Usuario.objects.filter(username="superusuario").exists())
        with override_settings(SENHA_TESTE=True):
            self.rodar()
            usuario = models.Usuario.objects.get(username="superusuario")
            opcoes = atribuicoes_vigentes(usuario)
            self.assertEqual({a.estabelecimento.tipo for a in opcoes}, {"ubs", "hospital", "caf"})
            for permissao in ("configuracao.editar", "urgencia.atender", "prontuario.registrar", "trilha.ver"):
                self.assertIn(permissao, PERFIS["superusuario"].permissoes)
        with override_settings(SENHA_TESTE=False):
            self.assertEqual(atribuicoes_vigentes(usuario), [])
        self.assertNotIn("superusuario", dict(ESCOLHAS_PERFIL))

    def test_roda_de_novo_quando_a_lista_de_usuarios_mudou(self):
        self.rodar()
        # Como numa base antiga: o CPF daquela posição da lista já é de outro profissional.
        usuario = models.Usuario.objects.get(username="social.aps")
        definir_municipio(usuario.municipio_id)
        models.Profissional.objects.filter(pk=usuario.profissional_id_ref).update(nome="Outro Profissional Exemplo")
        usuario.username = "antigo.exemplo"
        usuario.save(update_fields=["username"])
        self.rodar()
        self.assertTrue(models.Usuario.objects.filter(username="social.aps").exists())

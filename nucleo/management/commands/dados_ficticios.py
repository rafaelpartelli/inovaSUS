"""Carrega um município inventado para treinamento e demonstração. Nunca use dado real."""

import os
import random
from datetime import date, timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from nucleo import models
from nucleo.tenant import contexto_municipio
from urgencia.models import Leito


def cpf_ficticio(semente):
    base = f"{900000000 + semente:09d}"
    for _ in range(2):
        soma = sum(int(d) * p for d, p in zip(base, range(len(base) + 1, 1, -1)))
        base += str((soma * 10) % 11 % 10)
    return base


def cns_ficticio(semente):
    n = semente
    while True:
        base = f"7{n:013d}"
        soma = sum(int(d) * p for d, p in zip(base, range(15, 1, -1)))
        dv = (11 - soma % 11) % 11
        if dv < 10:
            return f"{base}{dv}"
        n += 100000


NOMES = ["Ana", "Bruno", "Carla", "Davi", "Elisa", "Fábio", "Gilda", "Heitor", "Iara", "João"]
SOBRENOMES = ["Exemplo", "Modelo", "Teste", "Amostra", "Ensaio"]


# Login, nome, perfil, local de trabalho e CBO. Unidade em branco: a pessoa escolhe ao entrar.
USUARIOS_DEMO = [
    ("demo.admin", "Administrador Exemplo", "ti", "", ""),
    ("demo.gestor", "Gestor Exemplo", "secretario", "", ""),
    ("demo.medico.aps", "Médico da APS Exemplo", "medico", "aps", "225142"),
    ("demo.medico.ps", "Médico Plantonista Exemplo", "medico", "hospital", "225125"),
    ("demo.enfermeiro.aps", "Enfermeiro da APS Exemplo", "enfermagem", "aps", "223565"),
    ("demo.enfermeiro.ps", "Enfermeiro do Hospital Exemplo", "enfermagem", "hospital", "223505"),
    ("demo.dentista.aps", "Dentista Exemplo", "odontologia", "aps", "223293"),
    ("demo.multi.aps", "Psicólogo da APS Exemplo", "multiprofissional", "aps", "251510"),
    ("demo.multi.ps", "Psicólogo do Hospital Exemplo", "multiprofissional", "hospital", "251510"),
    ("demo.recepcao.aps", "Recepção da APS Exemplo", "recepcao", "aps", ""),
    ("demo.recepcao.ps", "Recepção do Hospital Exemplo", "recepcao", "hospital", ""),
    ("demo.gerente.aps", "Gerente da APS Exemplo", "gerente", "aps", ""),
    ("demo.gerente.ps", "Gerente do Hospital Exemplo", "gerente", "hospital", ""),
]
CLINICOS = ("medico", "enfermagem", "odontologia", "multiprofissional")
ANTIGOS = (
    "demo.ti",
    "demo.secretario",
    "demo.recepcao",
    "demo.medico",
    "demo.enfermagem",
    "demo.plantao",
    "demo.triagem",
)


def trocar_senha(usuario, senha):
    """Só para logins de demonstração: assume a senha informada agora e tira o bloqueio."""
    usuario.set_password(senha)
    usuario.falhas_de_acesso, usuario.bloqueado_ate = 0, None
    usuario.save(update_fields=["password", "falhas_de_acesso", "bloqueado_ate"])


def usuarios_demo(municipio, senha):
    """Desativa os logins antigos de demonstração (a trilha os cita) e cria os atuais."""
    ontem = timezone.localdate() - timedelta(days=1)
    antigos = models.Usuario.objects.filter(municipio=municipio, username__in=ANTIGOS, is_active=True)
    desativados = [u.username for u in antigos]
    for usuario in antigos:
        usuario.atribuicoes.update(inicio=ontem, fim=ontem)
        usuario.is_active = False
        usuario.save(update_fields=["is_active"])
    criados = []
    for n, (login, nome, perfil, area, cbo) in enumerate(USUARIOS_DEMO, start=20):
        existente = models.Usuario.objects.filter(username=login, municipio=municipio).first()
        if existente:
            trocar_senha(existente, senha)
            continue
        profissional = None
        if perfil in CLINICOS:
            profissional = models.Profissional.objects.create(nome=nome, cpf=cpf_ficticio(n), municipio=municipio)
        usuario = models.Usuario.objects.create_user(
            username=login,
            password=senha,
            first_name=nome,
            municipio=municipio,
            profissional_id_ref=profissional.pk if profissional else None,
        )
        models.Atribuicao.objects.create(usuario=usuario, perfil=perfil, area=area, cbo=cbo, municipio=municipio)
        criados.append(login)
    acs = models.Usuario.objects.filter(username="demo.acs", municipio=municipio).first()
    if acs:
        trocar_senha(acs, senha)
    agente = models.Profissional.objects.filter(municipio=municipio, nome="Agente Exemplo").first()
    if agente and not models.Usuario.objects.filter(username="demo.acs").exists():
        usuario = models.Usuario.objects.create_user(
            username="demo.acs", password=senha, municipio=municipio, profissional_id_ref=agente.pk
        )
        models.Atribuicao.objects.create(usuario=usuario, perfil="acs", area="aps", municipio=municipio)
        criados.append("demo.acs")
    return criados, desativados


def hospital(municipio):
    """Hospital fictício com leitos."""
    unidade, _ = models.Estabelecimento.objects.get_or_create(
        municipio=municipio, cnes="0000002", defaults={"nome": "Hospital Municipal Fictício", "tipo": "hospital"}
    )
    for nome, setor in [("101", "clinica"), ("102", "clinica"), ("201", "pediatrica"), ("301", "obstetrica")]:
        Leito.objects.get_or_create(municipio=municipio, estabelecimento=unidade, nome=nome, defaults={"setor": setor})


class Command(BaseCommand):
    help = "Cria dados fictícios (somente com INOVASUS_DEBUG=1)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Dados fictícios só com INOVASUS_DEBUG=1.")
        senha = os.environ.get("INOVASUS_SENHA_DEMO")
        if not senha or len(senha) < settings.SENHA_MINIMA:
            raise CommandError(f"Defina INOVASUS_SENHA_DEMO com {settings.SENHA_MINIMA} caracteres ou mais.")
        sorteio = random.Random(42)
        municipio, novo = models.Municipio.objects.get_or_create(
            ibge="0000001", defaults={"nome": "Vila Fictícia", "uf": "ZZ"}
        )
        if not novo:
            # Instalação anterior: troca os usuários de demonstração sem mexer no resto.
            with contexto_municipio(municipio.pk):
                hospital(municipio)
                self.relatar(*usuarios_demo(municipio, senha))
            return
        with contexto_municipio(municipio.pk):
            comum = {"municipio": municipio}
            ubs = models.Estabelecimento.objects.create(cnes="0000001", nome="UBS Centro Fictícia", tipo="ubs", **comum)
            equipe = models.Equipe.objects.create(
                estabelecimento=ubs, ine="0000000001", nome="Equipe Verde", tipo="esf", **comum
            )
            agente = models.Profissional.objects.create(nome="Agente Exemplo", cpf=cpf_ficticio(1), **comum)
            models.Lotacao.objects.create(
                profissional=agente, estabelecimento=ubs, equipe=equipe, cbo="515105", carga_horaria=40, **comum
            )
            microarea = models.Microarea.objects.create(equipe=equipe, codigo="01", agente=agente, **comum)
            casas = [
                models.Domicilio.objects.create(microarea=microarea, logradouro="Rua Inventada", numero=str(n), **comum)
                for n in range(1, 9)
            ]
            for n in range(40):
                tem_cpf = n % 10 != 0
                models.Pessoa.objects.create(
                    nome=f"{sorteio.choice(NOMES)} {sorteio.choice(SOBRENOMES)} {n + 1}",
                    cpf=cpf_ficticio(100 + n) if tem_cpf else "",
                    cns=cns_ficticio(n) if n % 6 else "",
                    sem_documento_motivo="" if tem_cpf else "nao_trouxe",
                    nascimento=date(1940 + sorteio.randrange(84), 1 + sorteio.randrange(12), 1 + sorteio.randrange(28)),
                    sexo=sorteio.choice("FM"),
                    raca_cor=sorteio.choice(["branca", "preta", "parda", "parda", "amarela"]),
                    domicilio=sorteio.choice(casas) if n % 8 else None,
                    **comum,
                )
            hospital(municipio)
            self.relatar(*usuarios_demo(municipio, senha))

    def relatar(self, criados, desativados):
        self.stdout.write(f"Usuários criados: {', '.join(criados) or 'nenhum, já existiam'}")
        if desativados:
            self.stdout.write(f"Logins antigos desativados: {', '.join(desativados)}")

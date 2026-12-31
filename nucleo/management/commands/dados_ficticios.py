"""Carrega um município inventado para treinamento e demonstração. Nunca use dado real."""

import os
import random
from datetime import date

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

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


def equipe_clinica(municipio, senha):
    """Médico e enfermeira fictícios, com lotação na UBS, para a APS."""
    ubs = models.Estabelecimento.objects.get(municipio=municipio, cnes="0000001")
    equipe = models.Equipe.objects.filter(municipio=municipio, estabelecimento=ubs).first()
    criados = []
    for n, (login, nome, perfil, cbo) in enumerate(
        [
            ("demo.medico", "Médico Exemplo", "medico", "225142"),
            ("demo.enfermagem", "Enfermeira Exemplo", "enfermagem", "223565"),
        ],
        start=2,
    ):
        if models.Usuario.objects.filter(username=login).exists():
            continue
        profissional = models.Profissional.objects.create(nome=nome, cpf=cpf_ficticio(n), municipio=municipio)
        models.Lotacao.objects.create(
            profissional=profissional,
            estabelecimento=ubs,
            equipe=equipe,
            cbo=cbo,
            carga_horaria=40,
            municipio=municipio,
        )
        usuario = models.Usuario.objects.create_user(
            username=login, password=senha, municipio=municipio, profissional_id_ref=profissional.pk
        )
        models.Atribuicao.objects.create(usuario=usuario, perfil=perfil, estabelecimento=ubs, municipio=municipio)
        criados.append(login)
    return criados


def hospital(municipio, senha):
    """Hospital fictício com leitos, médico e enfermeira de plantão."""
    unidade, _ = models.Estabelecimento.objects.get_or_create(
        municipio=municipio, cnes="0000002", defaults={"nome": "Hospital Municipal Fictício", "tipo": "hospital"}
    )
    for nome, setor in [("101", "clinica"), ("102", "clinica"), ("201", "pediatrica"), ("301", "obstetrica")]:
        Leito.objects.get_or_create(municipio=municipio, estabelecimento=unidade, nome=nome, defaults={"setor": setor})
    criados = []
    for n, (login, nome, perfil, cbo) in enumerate(
        [
            ("demo.plantao", "Plantonista Exemplo", "medico", "225125"),
            ("demo.triagem", "Enfermeiro de Triagem Exemplo", "enfermagem", "223505"),
        ],
        start=4,
    ):
        if models.Usuario.objects.filter(username=login).exists():
            continue
        profissional = models.Profissional.objects.create(nome=nome, cpf=cpf_ficticio(n), municipio=municipio)
        models.Lotacao.objects.create(
            profissional=profissional, estabelecimento=unidade, cbo=cbo, carga_horaria=24, municipio=municipio
        )
        usuario = models.Usuario.objects.create_user(
            username=login, password=senha, municipio=municipio, profissional_id_ref=profissional.pk
        )
        models.Atribuicao.objects.create(usuario=usuario, perfil=perfil, estabelecimento=unidade, municipio=municipio)
        criados.append(login)
    return criados


class Command(BaseCommand):
    help = "Cria dados fictícios (somente com INOVASUS_DEBUG=1)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Dados fictícios só com INOVASUS_DEBUG=1.")
        senha = os.environ.get("INOVASUS_SENHA_DEMO")
        if not senha or len(senha) < 12:
            raise CommandError("Defina INOVASUS_SENHA_DEMO com 12 caracteres ou mais.")
        sorteio = random.Random(42)
        municipio, novo = models.Municipio.objects.get_or_create(
            ibge="0000001", defaults={"nome": "Vila Fictícia", "uf": "ZZ"}
        )
        if not novo:
            # Instalação anterior: acrescenta só o que a APS precisa, sem mexer no resto.
            with contexto_municipio(municipio.pk):
                criados = equipe_clinica(municipio, senha) + hospital(municipio, senha)
            self.stdout.write(f"Usuários clínicos criados: {', '.join(criados) or 'nenhum, já existiam'}")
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
            perfis = [
                ("demo.ti", "ti"),
                ("demo.secretario", "secretario"),
                ("demo.recepcao", "recepcao"),
                ("demo.acs", "acs"),
            ]
            for login, perfil in perfis:
                usuario = models.Usuario.objects.create_user(
                    username=login,
                    password=senha,
                    municipio=municipio,
                    profissional_id_ref=agente.pk if perfil == "acs" else None,
                )
                models.Atribuicao.objects.create(
                    usuario=usuario,
                    perfil=perfil,
                    estabelecimento=ubs if perfil in ("recepcao", "acs") else None,
                    **comum,
                )
            equipe_clinica(municipio, senha)
            hospital(municipio, senha)
        self.stdout.write(
            "Dados fictícios criados. Usuários: demo.ti, demo.secretario, demo.recepcao, "
            "demo.acs, demo.medico, demo.enfermagem, demo.plantao, demo.triagem"
        )

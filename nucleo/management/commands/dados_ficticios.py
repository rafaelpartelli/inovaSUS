"""Carrega um município inventado para treinamento e demonstração. Nunca use dado real."""

import os
import random
from datetime import date, timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from gestao.models import Capacidade, Insumo, Movimento
from nucleo import models
from nucleo.cripto import indice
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


def cpf_livre(municipio, semente):
    """A posição de um login na lista muda entre versões: o CPF dela pode já ser de outro profissional de teste."""
    while True:
        cpf = cpf_ficticio(semente)
        chave = indice(cpf, municipio.pk, "cpf")
        if not models.Profissional.objects.filter(municipio=municipio, cpf_indice=chave).exists():
            return cpf
        semente += 1000


NOMES = ["Ana", "Bruno", "Carla", "Davi", "Elisa", "Fábio", "Gilda", "Heitor", "Iara", "João"]
SOBRENOMES = ["Exemplo", "Modelo", "Teste", "Amostra", "Ensaio"]


# Login, nome, perfil, local de trabalho e CBO. Unidade em branco: a pessoa escolhe ao entrar.
USUARIOS_DEMO = [
    ("admin", "Administrador Exemplo", "ti", "", ""),
    ("gestor", "Gestor Exemplo", "secretario", "", ""),
    ("medico.aps", "Médico da APS Exemplo", "medico", "aps", "225142"),
    ("medico.ps", "Médico Plantonista Exemplo", "medico", "hospital", "225125"),
    ("enfermeiro.aps", "Enfermeiro da APS Exemplo", "enfermagem", "aps", "223565"),
    ("enfermeiro.ps", "Enfermeiro do Hospital Exemplo", "enfermagem", "hospital", "223505"),
    ("dentista.aps", "Dentista Exemplo", "odontologia", "aps", "223293"),
    ("multi.aps", "Psicólogo da APS Exemplo", "multiprofissional", "aps", "251510"),
    ("social.aps", "Assistente Social Exemplo", "multiprofissional", "aps", "251605"),
    ("fisio.aps", "Fisioterapeuta Exemplo", "multiprofissional", "aps", "223605"),
    ("multi.ps", "Psicólogo do Hospital Exemplo", "multiprofissional", "hospital", "251510"),
    ("recepcao.aps", "Recepção da APS Exemplo", "recepcao", "aps", ""),
    ("recepcao.ps", "Recepção do Hospital Exemplo", "recepcao", "hospital", ""),
    ("gerente.aps", "Gerente da APS Exemplo", "gerente", "aps", ""),
    ("gerente.ps", "Gerente do Hospital Exemplo", "gerente", "hospital", ""),
    ("farmacia.aps", "Farmacêutico da APS Exemplo", "farmaceutico", "aps", ""),
    ("farmacia.caf", "Farmacêutico da CAF Exemplo", "farmaceutico", "caf", ""),
]
CLINICOS = ("medico", "enfermagem", "odontologia", "multiprofissional", "superusuario")


def trocar_senha(usuario, senha):
    """Só para logins de demonstração: assume a senha informada agora e tira o bloqueio."""
    usuario.set_password(senha)
    usuario.falhas_de_acesso, usuario.bloqueado_ate = 0, None
    usuario.save(update_fields=["password", "falhas_de_acesso", "bloqueado_ate"])


CONSELHOS = {"225": "CRM", "2232": "CRO", "2235": "COREN", "2234": "CRF", "2236": "CREFITO", "2515": "CRP",
             "2516": "CRESS"}  # fmt: skip


def completar_conselho(municipio, nome, cbo):
    """Registro inventado, para os documentos de teste saírem. Não altera quem já tem."""
    sigla = next((s for inicio, s in CONSELHOS.items() if cbo and cbo.startswith(inicio)), "")
    if sigla:
        models.Profissional.objects.filter(municipio=municipio, nome=nome, conselho="").update(
            conselho=f"{sigla}-ZZ 00000 (fictício)"
        )


def enderecos(municipio):
    models.Estabelecimento.objects.filter(municipio=municipio, endereco="").update(
        endereco="Rua Inventada, 100, Centro", telefone="(00) 0000-0000"
    )


def usuarios_demo(municipio, senha):
    """Cria os usuários de teste do município fictício e desativa os antigos "demo.".

    Um login que já existe só tem a senha trocada se for o usuário de teste deste município
    (mesmo nome de exemplo). Qualquer outro fica como está e é informado.
    """
    ontem = timezone.localdate() - timedelta(days=1)
    antigos = models.Usuario.objects.filter(municipio=municipio, username__startswith="demo.", is_active=True)
    desativados = [u.username for u in antigos]
    for usuario in antigos:
        usuario.atribuicoes.update(inicio=ontem, fim=ontem)
        usuario.is_active = False
        usuario.save(update_fields=["is_active"])
    agente = models.Profissional.objects.filter(municipio=municipio, nome="Agente Exemplo").first()
    criados, preservados = [], []
    lista = USUARIOS_DEMO + ([("acs", "Agente Comunitário Exemplo", "acs", "aps", "")] if agente else [])
    if settings.SENHA_TESTE:
        lista = [*lista, ("superusuario", "Superusuário de Teste", "superusuario", "", "225142")]
    for n, (login, nome, perfil, area, cbo) in enumerate(lista, start=20):
        existente = models.Usuario.objects.filter(username__iexact=login).first()
        if existente:
            if existente.municipio_id == municipio.pk and existente.first_name == nome:
                trocar_senha(existente, senha)
                completar_conselho(municipio, nome, cbo)
            else:
                preservados.append(login)
            continue
        profissional = agente if perfil == "acs" else None
        if perfil in CLINICOS:
            profissional = models.Profissional.objects.filter(municipio=municipio, nome=nome).first()
            profissional = profissional or models.Profissional.objects.create(
                nome=nome, cpf=cpf_livre(municipio, n), municipio=municipio
            )
        completar_conselho(municipio, nome, cbo)
        usuario = models.Usuario.objects.create_user(
            username=login,
            password=senha,
            first_name=nome,
            municipio=municipio,
            profissional_id_ref=profissional.pk if profissional else None,
        )
        models.Atribuicao.objects.create(usuario=usuario, perfil=perfil, area=area, cbo=cbo, municipio=municipio)
        criados.append(login)
    return criados, desativados, preservados


def estoque_e_capacidade(municipio):
    """Itens, saldo inicial, consumo e capacidade inventados. Só cria o que ainda não existe."""
    if Insumo.objects.filter(municipio=municipio).exists():
        return
    itens = [
        ("Dipirona 500 mg", "medicamento", "comprimido", "", 200),
        ("Soro fisiológico 500 ml", "material", "frasco", "", 40),
        ("Luva de procedimento", "material", "par", "", 100),
        ("Vacina pentavalente", "vacina", "dose", "PENTA", 20),
        ("Vacina influenza", "vacina", "dose", "INFLUENZA", 30),
    ]
    insumos = [
        Insumo.objects.create(municipio=municipio, nome=n, categoria=c, apresentacao=a, vacina=v, estoque_minimo=minimo)
        for n, c, a, v, minimo in itens
    ]
    capacidades = {"0000001": (4, 1, 0, 60), "0000002": (6, 0, 6, 80)}
    for unidade in models.Estabelecimento.objects.filter(municipio=municipio, cnes__in=capacidades):
        consultorios, salas, observacao, dia = capacidades[unidade.cnes]
        Capacidade.objects.get_or_create(
            municipio=municipio,
            estabelecimento=unidade,
            defaults={
                "consultorios": consultorios,
                "salas_vacina": salas,
                "leitos_observacao": observacao,
                "atendimentos_dia": dia,
            },
        )
        for n, insumo in enumerate(insumos):
            base = {"municipio": municipio, "estabelecimento": unidade, "insumo": insumo, "usuario_login": "exemplo"}
            entrada = insumo.estoque_minimo * 2
            Movimento.objects.create(tipo="entrada", quantidade=entrada, lote="FICTICIO-1", **base)
            consumo = entrada * (3 if n == 1 else 1 + n % 2) // 4
            Movimento.objects.create(tipo="consumo", quantidade=consumo, **base)


def central(municipio):
    """CAF fictícia com saldo, para testar pedidos e distribuição."""
    unidade, nova = models.Estabelecimento.objects.get_or_create(
        municipio=municipio, cnes="0000003", defaults={"nome": "CAF Fictícia", "tipo": "caf"}
    )
    if not nova:
        return
    validade = timezone.localdate() + timedelta(days=365)
    for insumo in Insumo.objects.filter(municipio=municipio):
        Movimento.objects.create(
            municipio=municipio,
            estabelecimento=unidade,
            insumo=insumo,
            tipo="entrada",
            quantidade=max(insumo.estoque_minimo * 10, 100),
            lote="FICTICIO-CAF",
            validade=validade,
            usuario_login="exemplo",
        )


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
                estoque_e_capacidade(municipio)
                central(municipio)
                enderecos(municipio)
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
            estoque_e_capacidade(municipio)
            central(municipio)
            enderecos(municipio)
            self.relatar(*usuarios_demo(municipio, senha))

    def relatar(self, criados, desativados, preservados):
        self.stdout.write(f"Usuários criados: {', '.join(criados) or 'nenhum, já existiam'}")
        if desativados:
            self.stdout.write(f"Logins antigos desativados: {', '.join(desativados)}")
        if preservados:
            self.stdout.write(f"Já eram de outro usuário e não foram alterados: {', '.join(preservados)}")

"""Cria o município e a primeira conta de TI. Rode com o dono do banco."""

import os
from getpass import getpass

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from nucleo.models import Atribuicao, Municipio, Usuario
from nucleo.tenant import contexto_municipio


class Command(BaseCommand):
    help = "Cadastra o município e o primeiro usuário de TI e proteção de dados."

    def add_arguments(self, parser):
        parser.add_argument("--ibge", required=True)
        parser.add_argument("--nome", required=True)
        parser.add_argument("--uf", required=True)
        parser.add_argument("--usuario", required=True)

    def handle(self, *args, **o):
        senha = os.environ.get("INOVASUS_SENHA_INICIAL") or getpass("Senha inicial: ")
        try:
            validate_password(senha)
            municipio = Municipio(ibge=o["ibge"], nome=o["nome"], uf=o["uf"].upper())
            municipio.full_clean()
        except ValidationError as erro:
            raise CommandError("; ".join(erro.messages)) from erro
        municipio.save()
        with contexto_municipio(municipio.pk):
            usuario = Usuario.objects.create_user(username=o["usuario"], password=senha, municipio=municipio)
            Atribuicao.objects.create(municipio=municipio, usuario=usuario, perfil="ti")
        self.stdout.write(self.style.SUCCESS(f"Município {municipio} e usuário {usuario} criados."))

from django.conf import settings

from . import config, govbr


def ambiente(request):
    contexto = {"sem_https": settings.SEM_HTTPS, "senha_teste": settings.SENHA_TESTE}
    # O botão do gov.br só aparece na tela de entrada.
    if request.path == "/entrar/" and not request.user.is_authenticated:
        contexto["govbr_ligado"] = govbr.ligado(config.da_entrada())
    return contexto

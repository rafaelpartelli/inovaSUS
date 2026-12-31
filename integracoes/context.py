from django.conf import settings

from . import govbr


def ambiente(request):
    return {"sem_https": settings.SEM_HTTPS, "govbr_ligado": govbr.ligado()}

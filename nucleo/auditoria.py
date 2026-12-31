from django.conf import settings

from .models import RegistroAuditoria


def endereco_do_cliente(request):
    """Atrás do proxy, vale o último endereço que ele acrescentou. Sem proxy, o cabeçalho é ignorado."""
    if request is None:
        return None
    if settings.ATRAS_DE_PROXY:
        encaminhado = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[-1].strip()
        if encaminhado:
            return encaminhado
    return request.META.get("REMOTE_ADDR")


def registrar(request, acao, objeto=None, justificativa="", detalhe="", usuario=None):
    """Grava na trilha. Nunca recebe valor de dado pessoal, só nomes de campo e ids."""
    usuario = usuario or request.user
    RegistroAuditoria.objects.create(
        municipio_id=usuario.municipio_id,
        usuario_id_ref=usuario.pk,
        usuario_login=usuario.get_username(),
        acao=acao,
        objeto_tipo=objeto._meta.model_name if objeto is not None else "",
        objeto_id=objeto.pk if objeto is not None else None,
        justificativa=justificativa[:300],
        ip=endereco_do_cliente(request),
        detalhe=detalhe[:300],
    )

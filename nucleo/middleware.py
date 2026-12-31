from django.db import transaction

from .tenant import definir_municipio


class ContextoMunicipioMiddleware:
    """Abre uma transação por requisição presa ao município do usuário."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        with transaction.atomic():
            usuario = request.user
            definir_municipio(usuario.municipio_id if usuario.is_authenticated else None)
            if usuario.is_authenticated:
                usuario.acesso_escolhido = request.session.get("acesso")
            response = self.get_response(request)
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; form-action 'self'",
        )
        if request.user.is_authenticated:
            response.headers.setdefault("Cache-Control", "no-store")
        return response

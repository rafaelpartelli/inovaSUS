from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect, render

from .acesso import atribuicoes, atribuicoes_vigentes, exige_segundo_fator, permissoes
from .auditoria import registrar


def negar(request, detalhe):
    """Responde 403 sem levantar exceção, para o registro da tentativa não ser desfeito."""
    registrar(request, "acesso_negado", detalhe=detalhe)
    return render(request, "nucleo/negado.html", status=403)


def conectado(view):
    """Exige login e, para perfis sensíveis, o segundo fator concluído."""

    @wraps(view)
    def dentro(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if len(atribuicoes_vigentes(request.user)) > 1 and not atribuicoes(request.user):
            return redirect("escolher_acesso")
        if exige_segundo_fator(request.user) and not request.session.get("segundo_fator"):
            return redirect("segundo_fator")
        return view(request, *args, **kwargs)

    return dentro


def com_permissao(*alguma):
    def decorar(view):
        @wraps(view)
        @conectado
        def dentro(request, *args, **kwargs):
            if not permissoes(request.user).intersection(alguma):
                return negar(request, request.path)
            return view(request, *args, **kwargs)

        return dentro

    return decorar

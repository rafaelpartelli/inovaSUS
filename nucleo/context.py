from .acesso import PERFIS, atribuicoes, atribuicoes_vigentes


def menu(request):
    usuario = getattr(request, "user", None)
    if not usuario or not usuario.is_authenticated:
        return {}
    ativas = atribuicoes(usuario)
    concedidas = set().union(*(PERFIS[a.perfil].permissoes for a in ativas))
    itens = [
        ("inicio", "Início", True),
        ("pessoas", "Cidadãos", concedidas & {"pessoa.ver", "pessoa.ver_microarea", "pessoa.excecao"}),
        ("estabelecimento", "Estabelecimentos", "estabelecimento.ver" in concedidas),
        ("equipe", "Equipes", "equipe.ver" in concedidas),
        ("profissional", "Profissionais", "profissional.ver" in concedidas),
        ("lotacao", "Lotações", "lotacao.ver" in concedidas),
        ("microarea", "Microáreas", "microarea.ver" in concedidas),
        ("domicilio", "Domicílios", "domicilio.ver" in concedidas),
        ("usuarios", "Usuários e perfis", "usuario.ver" in concedidas),
        ("trilha", "Auditoria", "trilha.ver" in concedidas),
    ]
    return {
        "menu": [(rota, rotulo) for rota, rotulo, visivel in itens if visivel],
        "perfis_do_usuario": ", ".join(sorted({PERFIS[a.perfil].nome for a in ativas})),
        "lotacao_atual": ativas[0].estabelecimento if len(ativas) == 1 else None,
        "troca_lotacao": len(atribuicoes_vigentes(usuario)) > 1,
        "busca_rapida": bool(concedidas & {"pessoa.ver", "pessoa.ver_microarea", "pessoa.excecao"}),
    }

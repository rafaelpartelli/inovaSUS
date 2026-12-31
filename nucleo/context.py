from django.urls import reverse

from gestao.regras import areas_visiveis

from .acesso import PERFIS, atribuicoes, atribuicoes_vigentes
from .acesso import rotulo as rotulo_do_acesso

CADASTROS_NO_MENU = [
    ("estabelecimento", "Estabelecimentos"),
    ("equipe", "Equipes"),
    ("profissional", "Profissionais"),
    ("lotacao", "Lotações"),
    ("microarea", "Microáreas"),
    ("domicilio", "Domicílios"),
]


def menu(request):
    usuario = getattr(request, "user", None)
    if not usuario or not usuario.is_authenticated:
        return {}
    ativas = atribuicoes(usuario)
    concedidas = set().union(*(PERFIS[a.perfil].permissoes for a in ativas))
    pessoa = concedidas & {"pessoa.ver", "pessoa.ver_microarea", "pessoa.excecao"}
    local = ativas[0].estabelecimento if len(ativas) == 1 else None
    tipo = local.tipo if local else ""
    paineis = areas_visiveis(usuario)
    grupos = [
        (
            "Atendimento",
            [
                ("inicio", "Início", True),
                ("aps_lista", "Lista de atendimento", "lista.ver" in concedidas),
                ("aps_agenda", "Agenda", "agenda.ver" in concedidas),
                ("pessoas", "Cidadão", pessoa),
                ("cadsus", "CadSUS", "pessoa.editar" in concedidas),
                ("assistente", "Assistente", True),
            ],
        ),
        (
            "Urgência e internação",
            [
                ("urg_painel", "Pronto atendimento", "urgencia.ver" in concedidas and tipo in ("urgencia", "hospital")),
                ("urg_internacoes", "Internação", "internacao.ver" in concedidas and tipo == "hospital"),
                ("urg_posalta", "Pós-alta", "posalta.ver" in concedidas and tipo == "ubs"),
                ("urg_leitos", "Leitos", "leito.editar" in concedidas),
            ],
        ),
        (
            "Farmácia",
            [
                ("farm_dispensacao", "Dispensação", "farmacia.dispensar" in concedidas and bool(local)),
                ("estoque", "Estoque e consumo", "insumo.ver" in concedidas),
                ("farm_caf", "CAF", "caf.ver" in concedidas),
            ],
        ),
        (
            "Gestão",
            [
                ("gestao_aps", "Gestão da APS", "aps" in paineis),
                ("gestao_hospitalar", "Gestão Hospitalar", "hospital" in paineis),
                ("gestao_ps", "Gestão do PS", "ps" in paineis),
                ("relatorios", "Relatórios", "painel.ver" in concedidas),
                ("configuracao", "Configuração", "configuracao.editar" in concedidas),
                ("integracoes", "Integrações", "integracao.ver" in concedidas),
            ],
        ),
        (
            "Território e rede",
            [(rota, rotulo, f"{rota}.ver" in concedidas) for rota, rotulo in CADASTROS_NO_MENU],
        ),
        (
            "Administração",
            [
                ("usuarios", "Usuários e perfis", "usuario.ver" in concedidas),
                ("trilha", "Auditoria", "trilha.ver" in concedidas),
            ],
        ),
    ]
    menu, secao = [], None
    for grupo, itens in grupos:
        visiveis = []
        for rota, rotulo, visivel in itens:
            if not visivel:
                continue
            paginas = {"gestao_aps": "aps", "gestao_hospitalar": "hospital", "gestao_ps": "ps"}
            endereco = reverse("gestao_painel", args=[paginas[rota]]) if rota in paginas else reverse(rota)
            exata = rota in ("inicio", "farm_dispensacao")
            atual = request.path == endereco if exata else request.path.startswith(endereco)
            if atual:
                secao = (endereco, rotulo)
            visiveis.append({"rota": rota, "rotulo": rotulo, "endereco": endereco, "atual": atual})
        if visiveis:
            menu.append((grupo, visiveis))
    return {
        "menu": menu,
        "secao": secao,
        "pode_prontuario": "prontuario.ver" in concedidas,
        "pode_vacina": "vacina.registrar" in concedidas,
        "pode_prescrever": "farmacia.prescrever" in concedidas,
        "pode_odontograma": "odontologia.registrar" in concedidas,
        "pode_listar": "lista.editar" in concedidas,
        "pode_agendar": "agenda.editar" in concedidas,
        "pode_criar_cidadao": "pessoa.editar" in concedidas,
        "perfis_do_usuario": ", ".join(sorted({rotulo_do_acesso(a) for a in ativas})),
        "lotacao_atual": ativas[0].estabelecimento if len(ativas) == 1 else None,
        "troca_lotacao": len(atribuicoes_vigentes(usuario)) > 1,
        "busca_rapida": bool(pessoa),
    }

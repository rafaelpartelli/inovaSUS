"""Perfis e permissões. Regra: menor privilégio.

Direção e TI não abrem cadastro identificado de cidadão. Agente comunitário vê
a própria microárea. Exceções exigem justificativa e ficam na trilha.
"""

from copy import copy
from dataclasses import dataclass

from django.conf import settings
from django.db.models import Q
from django.utils import timezone


@dataclass(frozen=True)
class Perfil:
    nome: str
    permissoes: frozenset
    exige_segundo_fator: bool = False
    exige_estabelecimento: bool = False


def _perfil(nome, *permissoes, **opcoes):
    return Perfil(nome, frozenset(permissoes), **opcoes)


CADASTROS = ("estabelecimento", "equipe", "profissional", "lotacao", "microarea", "domicilio")
VER_CADASTROS = tuple(f"{c}.ver" for c in CADASTROS)

# Recepção organiza o fluxo e não vê dado clínico.
FLUXO = ("lista.ver", "lista.editar", "agenda.ver", "agenda.editar")
CLINICO = (*FLUXO, "escuta.registrar", "prontuario.ver", "prontuario.registrar")

# Gestão das unidades: números agregados, sem nome de cidadão.
GESTAO = ("gestao.ver", "insumo.ver")

# Farmácia: quem prescreve, quem entrega e quem abastece a rede.
ENTREGA = ("farmacia.dispensar", "farmacia.pedir", "insumo.ver", "insumo.movimentar")

# Pronto atendimento e internação. Só valem em unidade do tipo certo (conferido em cada tela).
PORTA = ("urgencia.ver", "urgencia.chegada")
LEITO_A_LEITO = ("internacao.ver", "internacao.evoluir", "posalta.ver")

PERFIS = {
    "secretario": _perfil(
        "Gestor SUS", "painel.ver", "integracao.ver", "caf.ver", *GESTAO, *VER_CADASTROS, exige_segundo_fator=True
    ),
    "planejamento": _perfil("Planejamento", "painel.ver", "caf.ver", *GESTAO, *VER_CADASTROS),
    "coordenacao_aps": _perfil(
        "Coordenação da APS",
        "painel.ver",
        *GESTAO,
        *VER_CADASTROS,
        "equipe.editar",
        "microarea.editar",
        "domicilio.editar",
    ),
    "ti": _perfil(
        "Administrador",
        "painel.ver",
        *VER_CADASTROS,
        *(f"{c}.editar" for c in ("estabelecimento", "equipe", "profissional", "lotacao")),
        "usuario.ver",
        "usuario.editar",
        "trilha.ver",
        "integracao.ver",
        "configuracao.editar",
        "leito.editar",
        "microarea.editar",
        *GESTAO,
        "insumo.editar",
        "capacidade.editar",
        "caf.ver",
        exige_segundo_fator=True,
    ),
    "auditoria": _perfil(
        "Auditoria e controle",
        "painel.ver",
        *VER_CADASTROS,
        "trilha.ver",
        "pessoa.excecao",
        exige_segundo_fator=True,
    ),
    "gerente": _perfil(
        "Gerente de UBS ou serviço",
        "painel.ver",
        *VER_CADASTROS,
        "lotacao.editar",
        "microarea.editar",
        "domicilio.editar",
        "agenda.ver",
        "leito.editar",
        *GESTAO,
        "insumo.movimentar",
        "insumo.editar",
        "capacidade.editar",
        "caf.ver",
        "farmacia.pedir",
        exige_estabelecimento=True,
    ),
    "medico": _perfil(
        "Médico",
        "documento.emitir",
        "pessoa.ver",
        "pessoa.editar",
        "domicilio.ver",
        *CLINICO,
        *PORTA,
        "urgencia.classificar",
        "urgencia.atender",
        "vacina.registrar",
        "farmacia.prescrever",
        "insumo.ver",
        *LEITO_A_LEITO,
        "internacao.admitir",
        exige_segundo_fator=True,
        exige_estabelecimento=True,
    ),
    "enfermagem": _perfil(
        "Enfermagem",
        "documento.emitir",
        "pessoa.ver",
        "pessoa.editar",
        "domicilio.ver",
        *CLINICO,
        *PORTA,
        "urgencia.classificar",
        "vacina.registrar",
        "farmacia.prescrever",
        *ENTREGA,
        *LEITO_A_LEITO,
        exige_segundo_fator=True,
        exige_estabelecimento=True,
    ),
    "odontologia": _perfil(
        "Cirurgia-dentista",
        "documento.emitir",
        "pessoa.ver",
        "pessoa.editar",
        "domicilio.ver",
        *CLINICO,
        "farmacia.prescrever",
        "odontologia.registrar",
        exige_segundo_fator=True,
        exige_estabelecimento=True,
    ),
    "multiprofissional": _perfil(
        "Profissional da eMulti",
        "documento.emitir",
        "pessoa.ver",
        "pessoa.editar",
        "domicilio.ver",
        *CLINICO,
        *LEITO_A_LEITO,
        exige_segundo_fator=True,
        exige_estabelecimento=True,
    ),
    "farmaceutico": _perfil(
        "Farmácia",
        *ENTREGA,
        "insumo.editar",
        "caf.ver",
        "caf.distribuir",
        exige_segundo_fator=True,
        exige_estabelecimento=True,
    ),
    "recepcao": _perfil(
        "Recepção", "documento.emitir", "pessoa.ver", "pessoa.editar", *FLUXO, *PORTA, exige_estabelecimento=True
    ),
    "acs": _perfil(
        "Agente comunitário de saúde",
        "pessoa.ver_microarea",
        "pessoa.editar",
        "pessoa.excecao",
        "domicilio.ver",
        "domicilio.editar",
        exige_estabelecimento=True,
    ),
}

# Só para testar telas e configurações: vale apenas no modo de teste e no município fictício.
SUPERUSUARIO = "superusuario"
MUNICIPIO_FICTICIO = "0000001"
PERFIS[SUPERUSUARIO] = Perfil(
    "Superusuário (teste)",
    frozenset().union(*(p.permissoes for p in PERFIS.values())),
    exige_segundo_fator=True,
)

# Começo do CBO e o perfil correspondente. Cargos de gestão são escolhidos pelo Administrador.
CBO_PERFIL = (
    ("225", "medico"),
    ("2231", "medico"),
    ("2235", "enfermagem"),
    ("3222", "enfermagem"),
    ("2232", "odontologia"),
    ("2234", "farmaceutico"),
    ("2236", "multiprofissional"),
    ("2237", "multiprofissional"),
    ("2238", "multiprofissional"),
    ("2239", "multiprofissional"),
    ("2241", "multiprofissional"),
    ("2212", "multiprofissional"),
    ("2515", "multiprofissional"),
    ("2516", "multiprofissional"),
    ("515105", "acs"),
    ("4221", "recepcao"),
)


def perfil_do_cbo(cbo):
    return next((perfil for inicio, perfil in CBO_PERFIL if (cbo or "").startswith(inicio)), "")


# Local de trabalho de quem ainda não tem unidade fixa (sem vínculo do CNES).
AREAS = {
    "aps": ("APS", ("ubs",)),
    "hospital": ("PS/Hospital", ("urgencia", "hospital")),
    "caf": ("CAF", ("caf",)),
}

ESCOLHAS_PERFIL = [(chave, p.nome) for chave, p in PERFIS.items() if chave != SUPERUSUARIO]


def atribuicoes_vigentes(usuario):
    """Acessos válidos hoje, consultados a cada uso para o bloqueio valer na hora.

    Uma atribuição sem unidade fixa vira uma opção para cada unidade do local de trabalho.
    """
    from .models import Atribuicao, Estabelecimento

    if not usuario.is_authenticated:
        return []
    hoje = timezone.localdate()
    ativas = Atribuicao.objects.filter(
        Q(fim__isnull=True) | Q(fim__gte=hoje), usuario=usuario, municipio_id=usuario.municipio_id, inicio__lte=hoje
    )
    opcoes = []
    for a in ativas.select_related("estabelecimento").order_by("pk"):
        if a.perfil not in PERFIS:
            continue
        superusuario = a.perfil == SUPERUSUARIO
        if superusuario and not (settings.SENHA_TESTE and a.municipio.ibge == MUNICIPIO_FICTICIO):
            continue
        # O superusuário vale para o município todo e escolhe qualquer unidade para ver as telas dela.
        a.livre = superusuario or (bool(a.area) and not a.estabelecimento_id and PERFIS[a.perfil].exige_estabelecimento)
        if not a.livre:
            a.chave = str(a.pk)
            opcoes.append(a)
            continue
        unidades = Estabelecimento.objects.filter(municipio_id=usuario.municipio_id, ativo=True).order_by("nome")
        if not superusuario:
            unidades = unidades.filter(tipo__in=AREAS[a.area][1])
        for unidade in unidades:
            opcao = copy(a)
            opcao._state = copy(a._state)
            opcao._state.fields_cache = {}
            opcao.estabelecimento, opcao.chave = unidade, f"{a.pk}:{unidade.pk}"
            opcoes.append(opcao)
    return opcoes


def atribuicoes(usuario):
    """O acesso em uso. Como no PEC, a pessoa escolhe a lotação e só ela vale."""
    ativas = atribuicoes_vigentes(usuario)
    if len(ativas) == 1 and not ativas[0].livre:
        return ativas
    escolhida = getattr(usuario, "acesso_escolhido", None)
    return [a for a in ativas if a.chave == escolhida]


def permissoes(usuario):
    return frozenset().union(*(PERFIS[a.perfil].permissoes for a in atribuicoes(usuario)))


def pode(usuario, permissao):
    return permissao in permissoes(usuario)


def exige_segundo_fator(usuario):
    return any(PERFIS[a.perfil].exige_segundo_fator for a in atribuicoes_vigentes(usuario))


def estabelecimentos_permitidos(usuario, permissao):
    """None quando vale para o município inteiro, ou o conjunto de unidades."""
    unidades = set()
    for a in atribuicoes(usuario):
        if permissao in PERFIS[a.perfil].permissoes:
            if not PERFIS[a.perfil].exige_estabelecimento:
                return None
            unidades.add(a.estabelecimento_id)
    return unidades


def so_a_propria_microarea(usuario):
    concedidas = permissoes(usuario)
    return "pessoa.ver_microarea" in concedidas and "pessoa.ver" not in concedidas


def rotulo(atribuicao):
    """Perfil com o local de trabalho, como "Médico - APS"."""
    nome = PERFIS[atribuicao.perfil].nome
    if not PERFIS[atribuicao.perfil].exige_estabelecimento:
        return nome
    area = atribuicao.area
    if atribuicao.estabelecimento_id:
        tipo = atribuicao.estabelecimento.tipo
        area = next((chave for chave, (_, tipos) in AREAS.items() if tipo in tipos), "")
    return f"{nome} - {AREAS[area][0]}" if area else nome


def pessoas_visiveis(usuario):
    """Cadastros que o usuário abre sem justificar."""
    from .models import Pessoa

    todas = Pessoa.objects.filter(municipio_id=usuario.municipio_id)
    concedidas = permissoes(usuario)
    if "pessoa.ver" in concedidas:
        return todas
    if "pessoa.ver_microarea" in concedidas and usuario.profissional_id_ref:
        return todas.filter(domicilio__microarea__agente_id=usuario.profissional_id_ref)
    return todas.none()

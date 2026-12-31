"""Perfis e permissões. Regra: menor privilégio.

Direção e TI não abrem cadastro identificado de cidadão. Agente comunitário vê
a própria microárea. Exceções exigem justificativa e ficam na trilha.
"""

from dataclasses import dataclass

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

# Pronto atendimento e internação. Só valem em unidade do tipo certo (conferido em cada tela).
PORTA = ("urgencia.ver", "urgencia.chegada")
LEITO_A_LEITO = ("internacao.ver", "internacao.evoluir", "posalta.ver")

PERFIS = {
    "secretario": _perfil(
        "Secretário de Saúde", "painel.ver", "integracao.ver", *VER_CADASTROS, exige_segundo_fator=True
    ),
    "planejamento": _perfil("Planejamento", "painel.ver", *VER_CADASTROS),
    "coordenacao_aps": _perfil(
        "Coordenação da APS",
        "painel.ver",
        *VER_CADASTROS,
        "equipe.editar",
        "microarea.editar",
        "domicilio.editar",
    ),
    "ti": _perfil(
        "TI e proteção de dados",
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
        exige_estabelecimento=True,
    ),
    "medico": _perfil(
        "Médico",
        "pessoa.ver",
        "pessoa.editar",
        "domicilio.ver",
        *CLINICO,
        *PORTA,
        "urgencia.classificar",
        "urgencia.atender",
        *LEITO_A_LEITO,
        "internacao.admitir",
        exige_segundo_fator=True,
        exige_estabelecimento=True,
    ),
    "enfermagem": _perfil(
        "Enfermagem",
        "pessoa.ver",
        "pessoa.editar",
        "domicilio.ver",
        *CLINICO,
        *PORTA,
        "urgencia.classificar",
        *LEITO_A_LEITO,
        exige_segundo_fator=True,
        exige_estabelecimento=True,
    ),
    "odontologia": _perfil(
        "Cirurgia-dentista",
        "pessoa.ver",
        "pessoa.editar",
        "domicilio.ver",
        *CLINICO,
        exige_segundo_fator=True,
        exige_estabelecimento=True,
    ),
    "multiprofissional": _perfil(
        "Profissional da eMulti",
        "pessoa.ver",
        "pessoa.editar",
        "domicilio.ver",
        *CLINICO,
        *LEITO_A_LEITO,
        exige_segundo_fator=True,
        exige_estabelecimento=True,
    ),
    "recepcao": _perfil("Recepção", "pessoa.ver", "pessoa.editar", *FLUXO, *PORTA, exige_estabelecimento=True),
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

ESCOLHAS_PERFIL = [(chave, p.nome) for chave, p in PERFIS.items()]


def atribuicoes_vigentes(usuario):
    """Atribuições válidas hoje. Consultadas a cada uso para o bloqueio valer na hora."""
    from .models import Atribuicao

    if not usuario.is_authenticated:
        return []
    hoje = timezone.localdate()
    ativas = Atribuicao.objects.filter(
        Q(fim__isnull=True) | Q(fim__gte=hoje), usuario=usuario, municipio_id=usuario.municipio_id, inicio__lte=hoje
    )
    return [a for a in ativas.select_related("estabelecimento").order_by("pk") if a.perfil in PERFIS]


def atribuicoes(usuario):
    """O acesso em uso. Como no PEC, a pessoa escolhe a lotação e só ela vale."""
    ativas = atribuicoes_vigentes(usuario)
    if len(ativas) <= 1:
        return ativas
    escolhida = getattr(usuario, "acesso_escolhido", None)
    return [a for a in ativas if a.pk == escolhida]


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

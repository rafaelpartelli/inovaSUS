"""Quem pode ver o quê na APS, sempre dentro da lotação em uso."""

from django.db.models import Q
from django.utils import timezone

from nucleo.acesso import atribuicoes, pode
from nucleo.models import Lotacao, Profissional
from urgencia.regras import tem_episodio_aberto

from .models import Atendimento


def unidade(usuario):
    """Estabelecimento da lotação em uso, ou None."""
    ativas = atribuicoes(usuario)
    return ativas[0].estabelecimento if len(ativas) == 1 else None


def lotacoes_vigentes(municipio_id, estabelecimento):
    hoje = timezone.localdate()
    return Lotacao.objects.filter(
        Q(fim__isnull=True) | Q(fim__gte=hoje),
        municipio_id=municipio_id,
        estabelecimento=estabelecimento,
        inicio__lte=hoje,
    )


def profissionais_da_unidade(municipio_id, estabelecimento):
    ids = lotacoes_vigentes(municipio_id, estabelecimento).values("profissional_id")
    return Profissional.objects.filter(municipio_id=municipio_id, ativo=True, pk__in=ids)


def minha_lotacao(usuario):
    """Profissional e CBO que assinam o registro clínico. None se não houver vínculo."""
    local = unidade(usuario)
    if not (local and usuario.profissional_id_ref):
        return None
    return lotacoes_vigentes(usuario.municipio_id, local).filter(profissional_id=usuario.profissional_id_ref).first()


def ve_prontuario(request, pessoa):
    """Sem justificar, só quem está atendendo: há atendimento aberto na unidade."""
    if pessoa.pk in request.session.get("excecoes_prontuario", []):
        return True
    local = unidade(request.user)
    if not (local and pode(request.user, "prontuario.ver")):
        return False
    return Atendimento.objects.filter(
        municipio_id=request.user.municipio_id,
        estabelecimento=local,
        pessoa=pessoa,
        situacao__in=Atendimento.ABERTOS,
    ).exists() or tem_episodio_aberto(request.user.municipio_id, local, pessoa)

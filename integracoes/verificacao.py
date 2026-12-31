"""Conferência automática da instalação: o que já está pronto e o que falta, em linguagem simples."""

from django.conf import settings

from nucleo.models import Atribuicao, Equipe, Estabelecimento, Lotacao

from . import certificado, govbr, rnds


def passos(municipio_id, cfg):
    filtro = {"municipio_id": municipio_id}
    cert = certificado.resumo(cfg.RNDS_CERT_PEM)
    lista = [
        ("Unidade de saúde cadastrada (CNES)", Estabelecimento.objects.filter(**filtro).exists(), "estabelecimento"),
        ("Equipe cadastrada (INE)", Equipe.objects.filter(**filtro).exists(), "equipe"),
        ("Profissional lotado", Lotacao.objects.filter(**filtro).exists(), "lotacao"),
        (
            "Usuários da assistência criados",
            Atribuicao.objects.filter(perfil__in=["medico", "enfermagem"], **filtro).exists(),
            "usuarios",
        ),
        ("Acesso cifrado (HTTPS) ligado", not settings.SEM_HTTPS, None),
        ("Entrada com gov.br", govbr.ligado(cfg), None),
        ("RNDS e CadSUS", rnds.ligado(cfg) and not (cert and cert["dias"] < 30), None),
        (
            "Endereços dos centralizadores",
            bool(cfg.CENTRALIZADOR_NACIONAL or cfg.CENTRALIZADOR_ESTADUAL),
            None,
        ),
    ]
    return [{"nome": nome, "feito": bool(feito), "rota": rota} for nome, feito, rota in lista]

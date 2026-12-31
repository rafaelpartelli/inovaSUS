from nucleo.acesso import atribuicoes, estabelecimentos_permitidos, pode
from nucleo.models import Estabelecimento

from .models import Movimento, saldo

AREAS = {
    "aps": ("Gestão da APS", ("ubs",)),
    "hospital": ("Gestão Hospitalar", ("hospital",)),
    "ps": ("Gestão do PS", ("urgencia", "hospital")),
}


def baixar_vacina(usuario, estabelecimento, vacina, lote):
    """Dá baixa de uma dose no estoque da unidade. Devolve False se não houver saldo registrado."""
    movimentos = Movimento.objects.filter(
        municipio_id=usuario.municipio_id, estabelecimento=estabelecimento, insumo__vacina=vacina
    )
    for insumo_id in movimentos.order_by().values_list("insumo_id", flat=True).distinct():
        if saldo(movimentos.filter(insumo_id=insumo_id)) > 0:
            Movimento.objects.create(
                municipio_id=usuario.municipio_id,
                estabelecimento=estabelecimento,
                insumo_id=insumo_id,
                tipo=Movimento.Tipo.CONSUMO,
                quantidade=1,
                lote=lote,
                observacao="dose aplicada",
                usuario_login=usuario.username,
            )
            return True
    return False


def areas_visiveis(usuario):
    """Quais painéis de gestão o usuário abre: "aps", "hospital", "ps"."""
    if not pode(usuario, "gestao.ver"):
        return []
    unidades = estabelecimentos_permitidos(usuario, "gestao.ver")
    if unidades is None:
        if {a.perfil for a in atribuicoes(usuario)} == {"coordenacao_aps"}:
            return ["aps"]
        return list(AREAS)
    tipos = set(Estabelecimento.objects.filter(pk__in=unidades).values_list("tipo", flat=True))
    return [area for area, (_, permitidos) in AREAS.items() if tipos & set(permitidos)]

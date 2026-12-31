"""Chamadas de saída: sem seguir redirecionamento, com prazo curto e erro em português."""

import json
import urllib.error
import urllib.request


class Falha(Exception):
    """Mensagem pronta para mostrar a quem usa. Nunca leva dado de cidadão nem segredo."""


class _SemRedirecionar(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def pedir_json(url, *, dados=None, cabecalhos=None, contexto=None, prazo=15, usar_proxy=True):
    manipuladores = [_SemRedirecionar()]
    if contexto:
        manipuladores.append(urllib.request.HTTPSHandler(context=contexto))
    if not usar_proxy:
        manipuladores.append(urllib.request.ProxyHandler({}))
    pedido = urllib.request.Request(url, data=dados, headers={"Accept": "application/json", **(cabecalhos or {})})
    try:
        with urllib.request.build_opener(*manipuladores).open(pedido, timeout=prazo) as resposta:
            return json.loads(resposta.read(2_000_000))
    except urllib.error.HTTPError as erro:
        raise Falha(f"O serviço respondeu com erro {erro.code}.") from None
    except (OSError, ValueError):
        raise Falha("Não foi possível falar com o serviço. Confira a rede e a configuração.") from None

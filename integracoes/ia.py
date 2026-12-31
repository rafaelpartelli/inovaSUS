"""Assistente de texto.

Com chave de API, a pergunta vai para o provedor dono da chave. Sem chave, só é usado um modelo
local (INOVASUS_IA_URL), na própria máquina ou na rede interna.
"""

import ipaddress
import json
import re
import socket
from urllib.parse import urlsplit

from .http import Falha, pedir_json

INSTRUCAO = (
    "Você ajuda equipes e gestores do SUS no uso do sistema, em planejamento e em indicadores. "
    "Responda em português simples e curto. Não faça diagnóstico, não prescreva e não peça dados "
    "de pacientes. Quando não souber, diga que não sabe e indique conferir a norma oficial."
)
# Sequências com tamanho de CPF ou Cartão SUS, com ou sem pontuação.
DOCUMENTO = re.compile(r"(?:\d[\s.\-/]?){11,}")


def endereco_local(url):
    """Só aceita servidor desta máquina ou da rede interna."""
    host = urlsplit(url).hostname
    if not host:
        return False
    try:
        enderecos = {i[4][0] for i in socket.getaddrinfo(host, None)}
    except OSError:
        return False
    return all(ipaddress.ip_address(e.split("%")[0]).is_private for e in enderecos)


# Modelo usado em cada provedor. Atualize aqui quando o provedor trocar de versão.
PROVEDORES = {
    "anthropic": ("Anthropic (Claude)", "claude-opus-5-6"),
    "openai": ("OpenAI", "gpt-6-luna"),
    "google": ("Google (Gemini)", "gemini-3.8-flash"),
}
ENDERECOS = {
    "openai": "https://api.openai.com/v1/chat/completions",
    "google": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
}


def provedor(chave):
    """Descobre o provedor pelo começo da chave. A ordem importa: sk-ant- também começa com sk-."""
    for inicio, nome in (("sk-ant-", "anthropic"), ("sk-", "openai"), ("AIza", "google"), ("AQ.", "google")):
        if chave.startswith(inicio):
            return nome
    return ""


def ligado(cfg):
    return bool(cfg.IA_CHAVE or cfg.IA_URL)


def _enviar(url, corpo, cabecalhos):
    return pedir_json(
        url,
        dados=json.dumps(corpo).encode(),
        cabecalhos={"Content-Type": "application/json", **cabecalhos},
        prazo=75,
    )


def _externo(chave, pergunta):
    nome = provedor(chave)
    if not nome:
        raise Falha("Chave de API não reconhecida. Cole de novo na tela Configuração.")
    modelo = PROVEDORES[nome][1]
    mensagem = {"role": "user", "content": pergunta}
    if nome == "anthropic":
        r = _enviar(
            "https://api.anthropic.com/v1/messages",
            {
                "model": modelo,
                "max_tokens": 4000,
                "system": INSTRUCAO,
                "messages": [mensagem],
                "output_config": {"effort": "low"},
                "fallbacks": "default",
            },
            {
                "x-api-key": chave,
                "anthropic-version": "2026-10-21",
                "anthropic-beta": "server-side-fallback-2026-07-01",
            },
        )
        if r.get("stop_reason") == "refusal":
            raise Falha("O assistente não pode responder a essa pergunta.")
        return "".join(b.get("text", "") for b in r.get("content", []) if b.get("type") == "text")
    r = _enviar(
        ENDERECOS[nome],
        {"model": modelo, "messages": [{"role": "system", "content": INSTRUCAO}, mensagem]},
        {"Authorization": f"Bearer {chave}"},
    )
    escolhas = r.get("choices") or [{}]
    return (escolhas[0].get("message") or {}).get("content") or ""


def perguntar(cfg, pergunta):
    if not cfg.IA_CHAVE and not endereco_local(cfg.IA_URL):
        raise Falha("Sem chave de API, o assistente só usa modelo neste servidor ou na rede interna.")
    if DOCUMENTO.search(pergunta):
        raise Falha("Retire CPF, Cartão SUS ou outro número de documento da pergunta.")
    if cfg.IA_CHAVE:
        texto = _externo(cfg.IA_CHAVE, pergunta)
    else:
        resposta = pedir_json(
            f"{cfg.IA_URL.rstrip('/')}/api/generate",
            dados=json.dumps(
                {"model": cfg.IA_MODELO or "llama3.2", "system": INSTRUCAO, "prompt": pergunta, "stream": False}
            ).encode(),
            cabecalhos={"Content-Type": "application/json"},
            prazo=75,
            usar_proxy=False,
        )
        texto = resposta.get("response", "")
    return texto.strip() or "O modelo não respondeu."

"""Assistente de texto, com qualquer modelo.

Serviço conhecido, qualquer servidor compatível com a API da OpenAI ou modelo local com Ollama.
Fora da rede interna só com HTTPS e chave, e a tela avisa para onde a pergunta vai.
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
    """Verdadeiro para servidor desta máquina ou da rede interna."""
    host = urlsplit(url).hostname
    if not host:
        return False
    try:
        enderecos = {ipaddress.ip_address(i[4][0].split("%")[0]) for i in socket.getaddrinfo(host, None)}
    except OSError:
        return False
    # Endereço de enlace (169.254) é onde a nuvem publica credenciais da máquina.
    return all(e.is_private and not e.is_link_local for e in enderecos)


OLLAMA = "http://ia:11434"
# nome na tela, endereço, modelo padrão. Atualize o modelo quando o provedor trocar de versão.
SERVICOS = {
    "anthropic": ("Anthropic (Claude)", "https://api.anthropic.com/v1", "claude-opus-5-6"),
    "openai": ("OpenAI", "https://api.openai.com/v1", "gpt-6-luna"),
    "google": ("Google (Gemini)", "https://generativelanguage.googleapis.com/v1beta/openai", "gemini-3.8-flash"),
    "openrouter": ("OpenRouter (tem modelos gratuitos)", "https://openrouter.ai/api/v1", "openrouter/free"),
    "groq": ("Groq (modelos abertos)", "https://api.groq.com/openai/v1", ""),
    "ollama": ("Modelo aberto no próprio servidor (Ollama)", "", "qwen3:4b"),
    "compativel": ("Outro servidor compatível com a API da OpenAI", "", ""),
}


def provedor(chave):
    """Descobre o provedor pelo começo da chave. A ordem importa: sk-ant- e sk-or- também começam com sk-."""
    inicios = (
        ("sk-ant-", "anthropic"),
        ("sk-or-", "openrouter"),
        ("gsk_", "groq"),
        ("sk-", "openai"),
        ("AIza", "google"),
        ("AQ.", "google"),
    )
    return next((nome for inicio, nome in inicios if chave.startswith(inicio)), "")


def destino(cfg):
    """Serviço, endereço e modelo em uso. Serviço vazio quer dizer assistente desligado."""
    servico = cfg.IA_SERVICO or (provedor(cfg.IA_CHAVE) if cfg.IA_CHAVE else "") or ("ollama" if cfg.IA_URL else "")
    if servico not in SERVICOS:
        return "", "", ""
    _, url, padrao = SERVICOS[servico]
    if servico == "ollama":
        url = cfg.IA_URL or OLLAMA
    elif servico == "compativel":
        url = cfg.IA_URL
    # INOVASUS_IA_MODELO do .env é do modelo local: não vale para chave gravada sem serviço escolhido.
    escolhido = cfg.IA_MODELO if cfg.IA_SERVICO or servico == "ollama" else ""
    return servico, url.rstrip("/"), escolhido or padrao


def ligado(cfg):
    return bool(cfg.IA_CHAVE or cfg.IA_SERVICO or cfg.IA_URL)


def saida(cfg):
    """Para onde a pergunta sai. Vazio quando ela fica no servidor ou na rede interna."""
    servico, url, _ = destino(cfg)
    if not servico or (servico in ("ollama", "compativel") and endereco_local(url)):
        return ""
    return urlsplit(url).hostname if servico == "compativel" else SERVICOS[servico][0]


def _enviar(url, corpo, cabecalhos, usar_proxy=True):
    return pedir_json(
        url,
        dados=json.dumps(corpo).encode(),
        cabecalhos={"Content-Type": "application/json", **cabecalhos},
        prazo=75,
        usar_proxy=usar_proxy,
    )


def perguntar(cfg, pergunta):
    servico, url, modelo = destino(cfg)
    if not servico:
        raise Falha("Assistente desligado ou chave não reconhecida. Confira a tela Configuração.")
    local = servico in ("ollama", "compativel") and endereco_local(url)
    if servico == "ollama" and not local:
        raise Falha("O Ollama só é usado neste servidor ou na rede interna.")
    if not local and not (url.startswith("https://") and cfg.IA_CHAVE):
        raise Falha("Fora da rede interna o assistente exige endereço https e chave de API.")
    if not modelo:
        raise Falha("Informe o nome do modelo na tela Configuração.")
    if DOCUMENTO.search(pergunta):
        raise Falha("Retire CPF, Cartão SUS ou outro número de documento da pergunta.")
    mensagem = {"role": "user", "content": pergunta}
    sistema = {"role": "system", "content": INSTRUCAO}
    if servico == "ollama":
        corpo = {"model": modelo, "system": INSTRUCAO, "prompt": pergunta, "stream": False}
        texto = _enviar(f"{url}/api/generate", corpo, {}, usar_proxy=False).get("response", "")
    elif servico == "anthropic":
        r = _enviar(
            f"{url}/messages",
            {
                "model": modelo,
                "max_tokens": 4000,
                "system": INSTRUCAO,
                "messages": [mensagem],
                "output_config": {"effort": "low"},
                "fallbacks": "default",
            },
            {
                "x-api-key": cfg.IA_CHAVE,
                "anthropic-version": "2026-10-21",
                "anthropic-beta": "server-side-fallback-2026-07-01",
            },
        )
        if r.get("stop_reason") == "refusal":
            raise Falha("O assistente não pode responder a essa pergunta.")
        texto = "".join(b.get("text", "") for b in r.get("content", []) if b.get("type") == "text")
    else:
        completa = url if url.endswith("/chat/completions") else f"{url}/chat/completions"
        r = _enviar(
            completa,
            {"model": modelo, "messages": [sistema, mensagem]},
            {"Authorization": f"Bearer {cfg.IA_CHAVE}"} if cfg.IA_CHAVE else {},
            usar_proxy=not local,
        )
        escolhas = r.get("choices") or [{}]
        texto = (escolhas[0].get("message") or {}).get("content") or ""
    # Alguns modelos abertos devolvem o raciocínio junto da resposta.
    texto = re.sub(r"<think>.*?</think>", "", texto, flags=re.S)
    return texto.strip() or "O modelo não respondeu."

"""Integrações HTTP públicas, com limites e validação de entrada."""

from __future__ import annotations

import ipaddress
import http.client
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Any
from urllib.parse import urlsplit


class ReachError(RuntimeError):
    def __init__(self, code: str, message: str, hint: str | None = None):
        super().__init__(message)
        self.code = code
        self.hint = hint


_USER_AGENT = "AgentReachPTBR/0.1 (+https://github.com/pereande/Agent-Reach-PT-br)"
_MAX_BODY = 5 * 1024 * 1024
_MCP_URL = "https://mcp.exa.ai/mcp"


def public_url(value: str) -> str:
    try:
        parsed = urlsplit(value.strip())
        parsed.port
    except ValueError:
        raise ReachError(
            "ENTRADA_INVALIDA", "A URL informada está malformada."
        ) from None
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ReachError("ENTRADA_INVALIDA", "Informe uma URL pública http ou https.")
    if parsed.username or parsed.password:
        raise ReachError(
            "ENTRADA_INVALIDA", "URLs com usuário ou senha não são aceitas."
        )

    host = parsed.hostname.lower().rstrip(".")
    if host in {"localhost", "localhost.localdomain"} or host.endswith(
        (".localhost", ".local", ".internal")
    ):
        raise ReachError("URL_PRIVADA", "Endereços locais ou internos não são aceitos.")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None and not address.is_global:
        raise ReachError("URL_PRIVADA", "Endereços IP não públicos não são aceitos.")
    return urllib.parse.urlunsplit(parsed)


def _request(
    url: str,
    *,
    data: bytes | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 20,
) -> bytes:
    request_headers = {
        "User-Agent": _USER_AGENT,
        "Accept": "application/json, text/plain, */*",
    }
    request_headers.update(headers or {})
    request = urllib.request.Request(url, data=data, headers=request_headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read(_MAX_BODY + 1)
            if len(body) > _MAX_BODY:
                raise ReachError(
                    "RESPOSTA_GRANDE", "A resposta excede o limite de 5 MB."
                )
            return body
    except urllib.error.HTTPError as error:
        if error.code == 429:
            raise ReachError(
                "LIMITE_DE_REQUISICOES",
                "O serviço limitou as consultas; tente mais tarde.",
            ) from None
        if error.code in {401, 403}:
            raise ReachError(
                "ACESSO_RESTRITO",
                "O serviço não liberou acesso público a este conteúdo.",
            ) from None
        if error.code == 404:
            raise ReachError(
                "NAO_ENCONTRADO", "O conteúdo solicitado não foi encontrado."
            ) from None
        raise ReachError(
            "SERVICO_INDISPONIVEL", f"O serviço respondeu com HTTP {error.code}."
        ) from None
    except (TimeoutError, urllib.error.URLError, http.client.HTTPException) as error:
        reason = getattr(error, "reason", error)
        raise ReachError(
            "FALHA_DE_REDE", f"Não foi possível consultar o serviço: {reason}"
        ) from None


def get_json(
    url: str, *, headers: dict[str, str] | None = None, timeout: float = 20
) -> Any:
    body = _request(url, headers=headers, timeout=timeout)
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        raise ReachError(
            "RESPOSTA_INVALIDA", "O serviço retornou JSON inválido."
        ) from None


def get_bytes(
    url: str, *, headers: dict[str, str] | None = None, timeout: float = 20
) -> bytes:
    return _request(url, headers=headers, timeout=timeout)


def _exa_payload(raw: bytes) -> dict[str, Any]:
    text = raw.decode("utf-8", errors="replace")
    data_lines = [
        line[5:].strip() for line in text.splitlines() if line.startswith("data:")
    ]
    candidate = data_lines[-1] if data_lines else text
    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError:
        raise ReachError(
            "RESPOSTA_INVALIDA", "O serviço de busca retornou uma resposta inválida."
        ) from None
    if not isinstance(payload, dict):
        raise ReachError(
            "RESPOSTA_INVALIDA", "O serviço de busca retornou um formato inesperado."
        )
    return payload


def _parse_search_text(text: str, limit: int) -> list[dict[str, Any]]:
    blocks = re.split(r"\n(?=Title:\s*)", text.strip())
    results: list[dict[str, Any]] = []
    for block in blocks:
        title = re.search(r"^Title:\s*(.+)$", block, re.MULTILINE)
        url = re.search(r"^URL:\s*(https?://\S+)$", block, re.MULTILINE)
        if not title or not url:
            continue
        content = re.sub(
            r"^(Title|URL|Published|Author):.*(?:\n|$)", "", block, flags=re.MULTILINE
        )
        results.append(
            {
                "titulo": title.group(1).strip(),
                "url": url.group(1).strip(),
                "texto": content.strip(),
            }
        )
        if len(results) >= limit:
            break
    if results:
        return results
    if text.strip():
        return [{"titulo": None, "url": None, "texto": text.strip()}]
    return []


def search_web(query: str, limit: int = 5) -> list[dict[str, Any]]:
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "web_search_exa",
            "arguments": {"query": query, "numResults": limit},
        },
    }
    raw = _request(
        _MCP_URL,
        data=json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
    )
    response = _exa_payload(raw)
    if "error" in response:
        raise ReachError("BUSCA_INDISPONIVEL", "O serviço de busca recusou a consulta.")
    result = response.get("result") or {}
    if not isinstance(result, dict):
        raise ReachError(
            "RESPOSTA_INVALIDA", "O serviço de busca retornou um resultado inesperado."
        )
    if result.get("isError"):
        raise ReachError(
            "BUSCA_INDISPONIVEL",
            "O serviço de busca não conseguiu concluir a consulta.",
        )
    content = result.get("content", [])
    if not isinstance(content, list):
        raise ReachError(
            "RESPOSTA_INVALIDA", "O serviço de busca retornou conteúdo inesperado."
        )
    text = "\n".join(
        item.get("text", "")
        for item in content
        if isinstance(item, dict) and item.get("type") == "text"
    )
    return _parse_search_text(text, limit)


def read_web(target: str) -> dict[str, Any]:
    url = public_url(target)
    raw = _request(
        f"https://r.jina.ai/{url}",
        headers={"Accept": "text/plain"},
        timeout=30,
    )
    text = raw.decode("utf-8", errors="replace")
    title = re.search(r"^Title:\s*(.*)$", text, re.MULTILINE)
    content = text.split("Markdown Content:", 1)
    return {
        "titulo": title.group(1).strip() if title else None,
        "url": url,
        "texto": content[-1].strip(),
    }

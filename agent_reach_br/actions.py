"""Ações públicas oferecidas pela CLI."""

from __future__ import annotations

import re
import tempfile
import urllib.parse
from pathlib import Path

from .catalog import CHANNELS, Channel, channel_for_host, get_channel
from .providers import ReachError, get_bytes, get_json, public_url, read_web, search_web


def _ok(channel: str, action: str, items: list[dict]) -> dict:
    return {"ok": True, "canal": channel, "acao": action, "resultados": items}


def _query_for_channel(channel: Channel, query: str) -> str:
    if channel.name == "web":
        return query
    domain = channel.domains[0] if channel.domains else ""
    return f"site:{domain} {query}" if domain else query


def _github_search(query: str, limit: int) -> list[dict]:
    url = "https://api.github.com/search/repositories?" + urllib.parse.urlencode(
        {"q": query, "per_page": limit}
    )
    payload = get_json(url, headers={"Accept": "application/vnd.github+json"})
    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        raise ReachError(
            "RESPOSTA_INVALIDA", "A API do GitHub retornou uma resposta inesperada."
        )
    return [
        {
            "titulo": repo.get("full_name"),
            "url": repo.get("html_url"),
            "texto": repo.get("description"),
            "metadados": {
                "estrelas": repo.get("stargazers_count"),
                "linguagem": repo.get("language"),
                "licenca": (repo.get("license") or {}).get("spdx_id"),
            },
        }
        for repo in payload.get("items", [])[:limit]
    ]


def _github_read(target: str) -> list[dict]:
    match = re.fullmatch(
        r"(?:https?://(?:www\.)?github\.com/)?([\w.-]+)/([\w.-]+?)(?:\.git)?"
        r"(?:/(?:issues|pull)/(\d+))?/?",
        target.strip(),
    )
    if not match:
        raise ReachError(
            "ENTRADA_INVALIDA",
            "Use owner/repo ou uma URL pública de repositório, issue ou PR.",
        )
    owner, repo, number = match.groups()
    if number:
        endpoint = f"https://api.github.com/repos/{owner}/{repo}/issues/{number}"
        issue = get_json(endpoint, headers={"Accept": "application/vnd.github+json"})
        if not isinstance(issue, dict):
            raise ReachError(
                "RESPOSTA_INVALIDA", "A API do GitHub retornou uma issue inválida."
            )
        comments = get_json(
            endpoint + "/comments?per_page=50",
            headers={"Accept": "application/vnd.github+json"},
        )
        if not isinstance(comments, list) or any(
            not isinstance(comment, dict) for comment in comments
        ):
            raise ReachError(
                "RESPOSTA_INVALIDA", "A API do GitHub retornou comentários inválidos."
            )
        text = [issue.get("body") or ""]
        text.extend(
            f"\n@{comment.get('user', {}).get('login', '')}: {comment.get('body') or ''}"
            for comment in comments
        )
        return [
            {
                "titulo": issue.get("title"),
                "url": issue.get("html_url"),
                "texto": "\n".join(text).strip(),
                "metadados": {
                    "estado": issue.get("state"),
                    "comentarios": issue.get("comments"),
                },
            }
        ]
    endpoint = f"https://api.github.com/repos/{owner}/{repo}"
    repository = get_json(endpoint, headers={"Accept": "application/vnd.github+json"})
    if not isinstance(repository, dict):
        raise ReachError(
            "RESPOSTA_INVALIDA", "A API do GitHub retornou um repositório inválido."
        )
    readme = None
    try:
        readme = get_bytes(
            f"https://api.github.com/repos/{owner}/{repo}/readme",
            headers={"Accept": "application/vnd.github.raw"},
        ).decode("utf-8", errors="replace")
    except ReachError as error:
        if error.code != "NAO_ENCONTRADO":
            raise
    return [
        {
            "titulo": repository.get("full_name"),
            "url": repository.get("html_url"),
            "texto": readme or repository.get("description"),
            "metadados": {
                "estrelas": repository.get("stargazers_count"),
                "linguagem": repository.get("language"),
                "licenca": (repository.get("license") or {}).get("spdx_id"),
            },
        }
    ]


def _v2ex(action: str, params: dict) -> list[dict]:
    base = "https://www.v2ex.com/api"
    if action == "em-alta":
        url = f"{base}/topics/hot.json"
    elif action == "no":
        node = urllib.parse.urlencode({"name": params["nome"].strip()})
        url = f"{base}/topics/show.json?{node}"
    elif action == "usuario":
        user = urllib.parse.urlencode({"username": params["nome"].strip()})
        url = f"{base}/members/show.json?{user}"
        data = get_json(url)
        if not isinstance(data, dict) or not data.get("username"):
            raise ReachError("NAO_ENCONTRADO", "O usuário não foi encontrado no V2EX.")
        return [
            {
                "titulo": data.get("username"),
                "url": f"https://www.v2ex.com/member/{data.get('username')}",
                "texto": data.get("bio"),
                "metadados": data,
            }
        ]
    else:
        topic_id = re.search(r"/t/(\d+)", params["alvo"])
        identifier = topic_id.group(1) if topic_id else params["alvo"].strip()
        if not identifier.isdigit():
            raise ReachError(
                "ENTRADA_INVALIDA", "Informe o ID ou a URL pública de um tópico V2EX."
            )
        url = f"{base}/topics/show.json?id={identifier}"
    data = get_json(url)
    if not isinstance(data, list):
        raise ReachError(
            "RESPOSTA_INVALIDA", "A API do V2EX retornou uma resposta inesperada."
        )
    if any(not isinstance(item, dict) for item in data):
        raise ReachError(
            "RESPOSTA_INVALIDA", "A API do V2EX retornou tópicos em formato inválido."
        )
    return [
        {
            "titulo": item.get("title"),
            "url": item.get("url"),
            "texto": item.get("content"),
            "autor": (item.get("member") or {}).get("username"),
            "metadados": {
                "respostas": item.get("replies"),
                "no": (item.get("node") or {}).get("name"),
            },
        }
        for item in data[: params.get("limite", 10)]
    ]


def _bilibili_data(url: str) -> dict:
    payload = get_json(url)
    if not isinstance(payload, dict):
        raise ReachError(
            "RESPOSTA_INVALIDA", "A API do Bilibili retornou uma resposta inesperada."
        )
    if payload.get("code") != 0:
        raise ReachError(
            "BILIBILI_INDISPONIVEL", payload.get("message", "Falha na API do Bilibili.")
        )
    data = payload.get("data")
    if not isinstance(data, dict):
        raise ReachError(
            "RESPOSTA_INVALIDA", "A API do Bilibili não retornou os dados esperados."
        )
    return data


def _bilibili(action: str, params: dict) -> list[dict]:
    if action == "em-alta":
        url = (
            "https://api.bilibili.com/x/web-interface/popular?"
            + urllib.parse.urlencode({"ps": params.get("limite", 10), "pn": 1})
        )
        videos = _bilibili_data(url).get("list", [])
    elif action == "buscar":
        url = (
            "https://api.bilibili.com/x/web-interface/search/type?"
            + urllib.parse.urlencode(
                {"search_type": "video", "keyword": params["consulta"], "page": 1}
            )
        )
        videos = _bilibili_data(url).get("result", [])
    else:
        target = params["alvo"].strip()
        bvid = re.search(r"BV[\w]+", target)
        if not bvid:
            raise ReachError(
                "ENTRADA_INVALIDA",
                "Informe um ID BV ou uma URL pública de vídeo Bilibili.",
            )
        url = "https://api.bilibili.com/x/web-interface/view?" + urllib.parse.urlencode(
            {"bvid": bvid.group(0)}
        )
        video = _bilibili_data(url)
        videos = [video] if video else []
    if not isinstance(videos, list) or any(
        not isinstance(video, dict) for video in videos
    ):
        raise ReachError(
            "RESPOSTA_INVALIDA", "A API do Bilibili retornou uma lista inválida."
        )
    return [
        {
            "titulo": video.get("title"),
            "url": video.get("arcurl")
            or (
                f"https://www.bilibili.com/video/{video['bvid']}"
                if video.get("bvid")
                else None
            ),
            "texto": video.get("description") or video.get("desc"),
            "autor": video.get("author") or video.get("owner", {}).get("name"),
            "metadados": {
                "visualizacoes": video.get("play"),
                "duracao": video.get("duration"),
            },
        }
        for video in videos[: params.get("limite", 10)]
    ]


def _reddit(action: str, params: dict) -> list[dict]:
    if action == "comunidade":
        name = params["nome"].strip().removeprefix("r/")
        if not re.fullmatch(r"[A-Za-z0-9_]{1,21}", name):
            raise ReachError(
                "ENTRADA_INVALIDA", "Informe um nome válido de comunidade Reddit."
            )
        path = f"/r/{urllib.parse.quote(name)}/new.json"
        query = urllib.parse.urlencode({"limit": params.get("limite", 5)})
    elif action == "buscar":
        path = "/search.json"
        query = urllib.parse.urlencode(
            {
                "q": params["consulta"],
                "limit": params.get("limite", 5),
                "sort": "relevance",
            }
        )
    else:
        parsed = urllib.parse.urlsplit(public_url(params["alvo"]))
        if channel_for_host(parsed.hostname or "").name != "reddit":
            raise ReachError("ENTRADA_INVALIDA", "A URL precisa pertencer ao Reddit.")
        post_id = re.search(r"/comments/([a-z0-9]+)/", parsed.path, re.IGNORECASE)
        if parsed.hostname and parsed.hostname.lower() == "redd.it":
            short_id = parsed.path.strip("/")
            if not re.fullmatch(r"[a-z0-9]+", short_id, re.IGNORECASE):
                raise ReachError(
                    "ENTRADA_INVALIDA", "A URL curta do Reddit não contém um ID válido."
                )
            path = f"/comments/{short_id}.json"
        elif post_id:
            path = parsed.path.rstrip("/") + ".json"
        else:
            raise ReachError(
                "ENTRADA_INVALIDA", "Informe a URL pública de um post do Reddit."
            )
        query = urllib.parse.urlencode({"limit": params.get("limite", 5)})
    payload = get_json(
        f"https://www.reddit.com{path}?{query}",
        headers={"Accept": "application/json"},
    )
    listings = payload if isinstance(payload, list) else [payload]
    items = []
    for listing in listings:
        if not isinstance(listing, dict) or not isinstance(listing.get("data"), dict):
            raise ReachError(
                "RESPOSTA_INVALIDA", "A API do Reddit retornou uma resposta inesperada."
            )
        for child in listing["data"].get("children", []):
            if not isinstance(child, dict):
                continue
            post = child.get("data") or {}
            if not isinstance(post, dict):
                raise ReachError(
                    "RESPOSTA_INVALIDA", "A API do Reddit retornou um post inválido."
                )
            items.append(
                {
                    "titulo": post.get("title"),
                    "url": "https://www.reddit.com" + post.get("permalink", ""),
                    "texto": post.get("selftext") or post.get("body"),
                    "autor": post.get("author"),
                    "metadados": {
                        "subreddit": post.get("subreddit"),
                        "pontuacao": post.get("score"),
                    },
                }
            )
    return items[: params.get("limite", 5)]


def _youtube(action: str, params: dict) -> list[dict]:
    try:
        import yt_dlp
    except ImportError:
        raise ReachError(
            "DEPENDENCIA_AUSENTE",
            "Recursos do YouTube precisam do extra opcional de mídia.",
            "Instale com: pip install 'agent-reach-ptbr[media]'",
        ) from None

    options = {"quiet": True, "no_warnings": True, "skip_download": True}
    if action == "buscar":
        target = f"ytsearch{params.get('limite', 5)}:{params['consulta']}"
        options["extract_flat"] = "in_playlist"
    else:
        target = _youtube_target(params["alvo"])
    temp_dir: tempfile.TemporaryDirectory[str] | None = None
    if action == "legendas":
        temp_dir = tempfile.TemporaryDirectory(prefix="agent-reach-br-")
        options.update(
            {
                "writesubtitles": True,
                "writeautomaticsub": True,
                "subtitleslangs": ["pt", "pt-BR", "en", "en-US"],
                "subtitlesformat": "vtt",
                "outtmpl": str(Path(temp_dir.name) / "%(id)s.%(ext)s"),
            }
        )
    try:
        with yt_dlp.YoutubeDL(options) as client:
            info = client.extract_info(target, download=action == "legendas")
    except yt_dlp.utils.DownloadError as error:
        if temp_dir:
            temp_dir.cleanup()
        raise ReachError(
            "YOUTUBE_INDISPONIVEL", f"Não foi possível consultar o vídeo: {error}"
        ) from None
    except OSError as error:
        if temp_dir:
            temp_dir.cleanup()
        raise ReachError(
            "YOUTUBE_INDISPONIVEL",
            f"Não foi possível acessar os dados do vídeo: {error}",
        ) from None
    if not isinstance(info, dict):
        if temp_dir:
            temp_dir.cleanup()
        raise ReachError(
            "RESPOSTA_INVALIDA", "O YouTube retornou dados em formato inesperado."
        )
    try:
        if action == "legendas":
            subtitle_files = list(Path(temp_dir.name).glob("*.vtt"))
            if not subtitle_files:
                raise ReachError(
                    "LEGENDAS_INDISPONIVEIS",
                    "Não há legendas públicas disponíveis para este vídeo.",
                )
            lines = (
                subtitle_files[0]
                .read_text(encoding="utf-8", errors="replace")
                .splitlines()
            )
            transcript = []
            for line in lines:
                cleaned = re.sub(r"<[^>]+>", "", line).strip()
                if (
                    not cleaned
                    or cleaned == "WEBVTT"
                    or "-->" in cleaned
                    or cleaned.isdigit()
                ):
                    continue
                if not transcript or transcript[-1] != cleaned:
                    transcript.append(cleaned)
            return [
                {
                    "titulo": info.get("title"),
                    "url": target,
                    "texto": "\n".join(transcript),
                }
            ]
    except OSError as error:
        raise ReachError(
            "YOUTUBE_INDISPONIVEL", f"Não foi possível ler as legendas: {error}"
        ) from None
    finally:
        if temp_dir:
            temp_dir.cleanup()

    entries = info.get("entries") or [info]
    return [
        {
            "titulo": video.get("title"),
            "url": video.get("webpage_url") or video.get("url"),
            "texto": video.get("description"),
            "autor": video.get("channel") or video.get("uploader"),
            "metadados": {
                "duracao_segundos": video.get("duration"),
                "data": video.get("upload_date"),
            },
        }
        for video in entries[: params.get("limite", 5)]
        if video
    ]


def _youtube_target(value: str) -> str:
    target = value.strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", target):
        return f"https://www.youtube.com/watch?v={target}"
    normalized = public_url(target)
    if (
        channel_for_host(urllib.parse.urlsplit(normalized).hostname or "").name
        != "youtube"
    ):
        raise ReachError("ENTRADA_INVALIDA", "A URL precisa pertencer ao YouTube.")
    return normalized


def _quote_xueqiu(symbol: str) -> list[dict]:
    clean = symbol.strip().upper()
    if clean.isdigit() and len(clean) == 6:
        clean = ("sh" if clean.startswith(("5", "6", "9")) else "sz") + clean
    elif clean.isdigit() and len(clean) == 5:
        clean = "hk" + clean
    elif re.fullmatch(r"[A-Z]{1,6}", clean):
        clean = "us" + clean
    else:
        clean = clean.lower()
    text = get_bytes(
        f"https://qt.gtimg.cn/q={urllib.parse.quote(clean)}",
        headers={"User-Agent": "AgentReachPTBR/0.1"},
        timeout=15,
    ).decode("gbk", errors="replace")
    match = re.search(r'="([^"]*)"', text)
    if not match or not match.group(1):
        raise ReachError(
            "NAO_ENCONTRADO", "Não foi encontrada cotação para esse código."
        )
    fields = match.group(1).split("~")
    if len(fields) < 6:
        raise ReachError(
            "RESPOSTA_INVALIDA", "O serviço de cotações retornou dados incompletos."
        )
    return [
        {
            "titulo": f"{fields[1]} ({fields[2]})",
            "url": f"https://xueqiu.com/S/{urllib.parse.quote(fields[2])}",
            "texto": f"Preço: {fields[3]}; variação: {fields[4]} ({fields[5]}%).",
            "metadados": {
                "simbolo": fields[2],
                "preco": fields[3],
                "variacao_percentual": fields[5],
            },
        }
    ]


def _generic_search(channel: Channel, query: str, limit: int) -> list[dict]:
    return search_web(_query_for_channel(channel, query), limit)


def run_action(channel_name: str, action: str, params: dict) -> dict:
    channel = get_channel(channel_name)
    action = action.strip().lower()
    limit = params.get("limite", 5)
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 20:
        raise ReachError(
            "ENTRADA_INVALIDA", "O limite deve ser um inteiro entre 1 e 20."
        )

    if action in {"buscar", "search", "buscar-vagas"}:
        query = params.get("consulta")
        if not isinstance(query, str) or not query.strip():
            raise ReachError("ENTRADA_INVALIDA", "Informe o texto da busca.")
        if channel.name == "github":
            items = _github_search(query, limit)
        elif channel.name == "bilibili":
            items = _bilibili("buscar", {"consulta": query, "limite": limit})
        elif channel.name == "youtube":
            items = _youtube("buscar", {"consulta": query, "limite": limit})
        elif channel.name == "reddit":
            items = _reddit("buscar", {"consulta": query, "limite": limit})
        else:
            items = _generic_search(channel, query, limit)
        return _ok(channel.name, action, items)

    if action in {"ler", "read"}:
        target = params.get("alvo")
        if not isinstance(target, str) or not target.strip():
            raise ReachError(
                "ENTRADA_INVALIDA", "Informe a URL ou identificador a ler."
            )
        if channel.name == "github":
            items = _github_read(target)
        elif channel.name == "bilibili":
            try:
                items = _bilibili("ler", {"alvo": target})
            except ReachError as error:
                if error.code != "ENTRADA_INVALIDA":
                    raise
                host = urllib.parse.urlsplit(public_url(target)).hostname or ""
                if channel_for_host(host).name != "bilibili" or not host.endswith(
                    "b23.tv"
                ):
                    raise
                items = [read_web(target)]
        elif channel.name == "youtube":
            items = _youtube("ler", {"alvo": target})
        elif channel.name == "reddit":
            items = _reddit("ler", {"alvo": target, "limite": limit})
        elif channel.name == "v2ex":
            items = _v2ex("ler", {"alvo": target, "limite": limit})
        else:
            items = [read_web(target)]
        return _ok(channel.name, action, items)

    if channel.name == "v2ex" and action in {"em-alta", "no", "usuario"}:
        if action in {"no", "usuario"} and (
            not isinstance(params.get("nome"), str) or not params["nome"].strip()
        ):
            raise ReachError("ENTRADA_INVALIDA", "Informe o nome do nó ou usuário.")
        return _ok(channel.name, action, _v2ex(action, {**params, "limite": limit}))

    if channel.name == "bilibili" and action == "em-alta":
        return _ok(channel.name, action, _bilibili(action, {"limite": limit}))

    if channel.name == "xueqiu" and action == "cotacao":
        symbol = params.get("simbolo")
        if not isinstance(symbol, str) or not symbol.strip():
            raise ReachError("ENTRADA_INVALIDA", "Informe o símbolo da ação.")
        return _ok(channel.name, action, _quote_xueqiu(symbol))

    if channel.name == "reddit" and action == "comunidade":
        if not isinstance(params.get("nome"), str) or not params["nome"].strip():
            raise ReachError("ENTRADA_INVALIDA", "Informe o nome da comunidade.")
        return _ok(channel.name, action, _reddit(action, {**params, "limite": limit}))

    if channel.name in {"facebook", "instagram"} and action in {
        "perfil",
        "publicacoes",
    }:
        username = params.get("usuario")
        if not isinstance(username, str) or not re.fullmatch(
            r"[A-Za-z0-9._-]{1,80}", username
        ):
            raise ReachError(
                "ENTRADA_INVALIDA", "Informe um nome de usuário público válido."
            )
        domain = "facebook.com" if channel.name == "facebook" else "instagram.com"
        suffix = "/" if channel.name == "instagram" else ""
        item = read_web(f"https://www.{domain}/{urllib.parse.quote(username)}{suffix}")
        return _ok(channel.name, action, [item])

    if channel.name == "youtube" and action == "legendas":
        target = params.get("alvo")
        if not isinstance(target, str) or not target.strip():
            raise ReachError("ENTRADA_INVALIDA", "Informe a URL ou ID do vídeo.")
        return _ok(channel.name, action, _youtube(action, {"alvo": target}))

    restrictions = {
        (
            "youtube",
            "transcrever",
        ): "Transcrição de áudio ainda não está disponível nesta versão.",
        (
            "bilibili",
            "legendas",
        ): "Legendas podem exigir sessão da plataforma e ainda não estão habilitadas.",
        (
            "xiaohongshu",
            "comentarios",
        ): "Comentários dependem de sessão autenticada; não são consultados.",
        (
            "xueqiu",
            "posts-em-alta",
        ): "A plataforma exige sessão autenticada para posts da comunidade.",
        (
            "xueqiu",
            "acoes-em-alta",
        ): "A plataforma exige sessão autenticada para esta lista.",
        (
            "xiaoyuzhou",
            "transcrever",
        ): "A transcrição exige um serviço de fala configurado e ainda não está habilitada.",
        ("twitter", "perfil"): "Perfis exigem sessão autenticada nesta implementação.",
        (
            "twitter",
            "publicacoes",
        ): "Publicações exigem sessão autenticada nesta implementação.",
        ("twitter", "thread"): "Threads exigem sessão autenticada nesta implementação.",
        (
            "facebook",
            "perfil",
        ): "Perfis podem exigir sessão autenticada e não são acessados.",
        (
            "instagram",
            "perfil",
        ): "Perfis podem exigir sessão autenticada e não são acessados.",
        (
            "instagram",
            "publicacoes",
        ): "Publicações podem exigir sessão autenticada e não são acessadas.",
    }
    reason = restrictions.get((channel.name, action))
    if reason:
        raise ReachError("ACAO_INDISPONIVEL", reason)
    raise ReachError(
        "ACAO_DESCONHECIDA",
        f"A ação '{action}' não está disponível no canal '{channel.name}'.",
        "Consulte `agent-reach-br canais` para ver ações e limitações.",
    )


def channel_listing() -> dict:
    return {
        "ok": True,
        "canais": [
            {
                "nome": channel.name,
                "nome_exibicao": channel.title,
                "descricao": channel.description,
                "dominios": list(channel.domains),
                "acoes_publicas": list(channel.available_actions),
                "acoes_indisponiveis": list(channel.restricted_actions),
            }
            for channel in CHANNELS
        ],
    }


def read_target(target: str) -> dict:
    from urllib.parse import urlsplit

    normalized = public_url(target)
    channel = channel_for_host(urlsplit(normalized).hostname or "")
    return run_action(channel.name, "ler", {"alvo": normalized})

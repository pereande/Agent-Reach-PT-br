"""Catálogo público de canais e ações do Agent Reach PT-BR."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Channel:
    name: str
    title: str
    domains: tuple[str, ...]
    description: str
    available_actions: tuple[str, ...] = ("buscar", "ler")
    restricted_actions: tuple[str, ...] = ()


CHANNELS = (
    Channel("web", "Web", (), "Busca geral e leitura de páginas públicas."),
    Channel(
        "youtube",
        "YouTube",
        ("youtube.com", "youtu.be"),
        "Busca, metadados e legendas públicas; yt-dlp é opcional.",
        ("buscar", "ler", "legendas"),
        ("transcrever",),
    ),
    Channel(
        "github",
        "GitHub",
        ("github.com",),
        "Busca e leitura pública de repositórios, issues e pull requests.",
    ),
    Channel(
        "bilibili",
        "Bilibili",
        ("bilibili.com", "b23.tv"),
        "Busca, vídeos em alta e metadados de vídeos públicos.",
        ("buscar", "ler", "em-alta"),
        ("legendas",),
    ),
    Channel(
        "v2ex",
        "V2EX",
        ("v2ex.com",),
        "Tópicos em alta, nós, tópicos e perfis públicos.",
        ("buscar", "em-alta", "no", "ler", "usuario"),
    ),
    Channel(
        "xiaohongshu",
        "Xiaohongshu",
        ("xiaohongshu.com", "xhslink.com"),
        "Busca e leitura de páginas públicas, sujeitas à disponibilidade do site.",
        ("buscar", "ler"),
        ("comentarios",),
    ),
    Channel(
        "xueqiu",
        "Xueqiu",
        ("xueqiu.com",),
        "Cotações públicas; recursos da comunidade podem exigir sessão.",
        ("buscar", "cotacao"),
        ("posts-em-alta", "acoes-em-alta"),
    ),
    Channel(
        "boss",
        "BOSS Zhipin",
        ("zhipin.com",),
        "Busca e leitura pública de vagas, quando indexadas.",
        ("buscar-vagas", "ler"),
    ),
    Channel(
        "xiaoyuzhou",
        "Xiaoyuzhou",
        ("xiaoyuzhoufm.com",),
        "Leitura de páginas públicas de episódios.",
        ("ler",),
        ("transcrever",),
    ),
    Channel(
        "linkedin",
        "LinkedIn",
        ("linkedin.com",),
        "Busca e leitura pública de vagas indexadas.",
        ("buscar-vagas", "ler"),
    ),
    Channel(
        "reddit",
        "Reddit",
        ("reddit.com", "redd.it"),
        "Busca, comunidades e posts públicos.",
        ("buscar", "ler", "comunidade"),
    ),
    Channel(
        "twitter",
        "X / Twitter",
        ("x.com", "twitter.com"),
        "Busca pública na web; recursos de perfil podem exigir autenticação.",
        ("buscar",),
        ("perfil", "publicacoes", "thread"),
    ),
    Channel(
        "facebook",
        "Facebook",
        ("facebook.com",),
        "Busca e leitura de páginas públicas, sujeitas à disponibilidade do site.",
        ("buscar", "ler", "perfil"),
    ),
    Channel(
        "instagram",
        "Instagram",
        ("instagram.com",),
        "Busca e leitura de páginas públicas, sujeitas à disponibilidade do site.",
        ("buscar", "ler", "perfil", "publicacoes"),
    ),
)


def channel_for_host(hostname: str) -> Channel:
    host = hostname.lower().removeprefix("www.")
    for channel in CHANNELS:
        if any(
            host == domain or host.endswith(f".{domain}") for domain in channel.domains
        ):
            return channel
    return CHANNELS[0]


def get_channel(name: str) -> Channel:
    normalized = name.strip().lower()
    for channel in CHANNELS:
        if normalized == channel.name:
            return channel
    raise ValueError(f"Canal desconhecido: {name}")

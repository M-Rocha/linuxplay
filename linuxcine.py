import os
import sys

# Força backend FFmpeg nativo do Qt6 e reduz avisos irrelevantes do Wayland
os.environ["QT_MEDIA_BACKEND"] = "ffmpeg"
os.environ.setdefault("QT_LOGGING_RULES", "qt.qpa.wayland.textinput=false")

import io
import re
import ssl
import json
import html
import copy
import socket
import shutil
import uuid
import zipfile
import unicodedata
import hashlib
import threading
import urllib.parse
import urllib.request
import urllib.error
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

from PySide6.QtCore import Qt, QUrl, QObject, Signal, QTimer, QRectF, QSize
from PySide6.QtGui import (
    QFont, QAction, QKeySequence, QPixmap, QPainter, QColor,
    QLinearGradient, QPainterPath, QPen, QIcon, QPalette
)
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QGridLayout, QListWidget, QListWidgetItem, QLabel, QPushButton,
    QSlider, QLineEdit, QInputDialog, QFileDialog, QMessageBox,
    QFrame, QStackedWidget, QComboBox, QFormLayout, QCheckBox,
    QProgressBar, QScrollArea, QSizePolicy, QSplitter, QSpinBox,
    QDialog, QDialogButtonBox
)
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtMultimediaWidgets import QVideoWidget

APP_VERSION = "1.0.0"
APP_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(APP_DIR, "config.json")
HISTORY_FILE = os.path.join(APP_DIR, "history.json")
FAVORITES_FILE = os.path.join(APP_DIR, "favorites.json")
PLAYLIST_CACHE_FILE = os.path.join(APP_DIR, "playlist_cache.json")
CLOUDS_FILE = os.path.join(APP_DIR, "clouds.json")
UNICINE_CATALOG_FILE = os.path.join(APP_DIR, "unicine_catalog.json")
CACHE_DIR = os.path.join(APP_DIR, "thumb_cache")
META_DIR = os.path.join(APP_DIR, "meta_cache")
os.makedirs(CACHE_DIR, exist_ok=True)
os.makedirs(META_DIR, exist_ok=True)

CONFIG_VERSION = 3
CLOUD_CONFIG_VERSION = 1

# Nuvens de filmes/séries (estilo UniCine): o aplicativo não fornece conteúdo,
# apenas organiza as listas que o usuário adiciona. Esta já vem cadastrada.
DEFAULT_CLOUDS = [
    {
        "id": "nuvem-novaro-rebrandly",
        "name": "Nuvem Novaro (rebrand.ly)",
        "url": "https://rebrand.ly/e9jyuq4",
        "catalog": "unicine_catalog.json",
        "enabled": True,
    },
]

# Fontes públicas e gratuitas oficiais/comunitárias (FAST e TV aberta pública)
# O usuário pode adicionar qualquer lista .m3u / .m3u8 própria nos Ajustes.
BUILTIN_SOURCES = [
    {
        "id": "iptv_org_br",
        "name": "IPTV-Org Brasil (TV Aberta Pública & Regionais)",
        "url": "https://iptv-org.github.io/iptv/countries/br.m3u",
        "enabled": True,
    },
    {
        "id": "pluto_br",
        "name": "Pluto TV Brasil (Filmes, Séries, Kids, Anime, Esportes)",
        "url": "https://i.mjh.nz/PlutoTV/br.m3u8",
        "enabled": True,
    },
    {
        "id": "samsung_br",
        "name": "Samsung TV Plus Brasil (Notícias, Filmes, Esportes, Variedades)",
        "url": "https://i.mjh.nz/SamsungTVPlus/br.m3u8",
        "enabled": True,
    },
    {
        "id": "iptv_org_sports",
        "name": "IPTV-Org Esportes (Canais Esportivos Públicos)",
        "url": "https://iptv-org.github.io/iptv/categories/sports.m3u",
        "enabled": False,
    },
    {
        "id": "iptv_org_movies",
        "name": "IPTV-Org Filmes (Canais Públicos de Cinema)",
        "url": "https://iptv-org.github.io/iptv/categories/movies.m3u",
        "enabled": False,
    },
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "*/*",
    "Connection": "keep-alive",
}

PRIORITY_CATEGORIES = [
    "TV Aberta",
    "Esportes",
    "Notícias",
    "Filmes",
    "Séries",
    "Infantil & Kids",
    "Animes",
    "Entretenimento",
    "Documentários",
    "Novelas & Drama",
    "Comédia",
    "Ação & Aventura",
    "Terror & Suspense",
    "Música",
    "Variedades & Estilo de Vida",
    "Cultura & Educação",
    "Ciência & Tecnologia",
    "Economia & Negócios",
    "Clássicos",
    "Regionais",
    "Públicos & Legislativos",
    "Religioso",
    "Geral",
]

CATEGORY_RULES = [
    (("tv aberta", "abertos", "aberta", "fta", "canais abertos"), "TV Aberta"),
    (("sport", "esporte", "futebol", "soccer", "football", "nba", "ufc", "luta", "corrida", "auto", "motor", "combate"), "Esportes"),
    (("news", "notícia", "noticia", "jornal", "atualidade", "informação", "informacao"), "Notícias"),
    (("anime", "otaku", "mangá", "manga", "crunchy"), "Animes"),
    (("kids", "child", "infantil", "desenho", "cartoon", "family", "família", "familia", "animation", "animação", "animacao", "baby"), "Infantil & Kids"),
    (("série", "serie", "series", "tv show", "temporada", "sitcom"), "Séries"),
    (("movie", "filme", "cinema", "cine", "vod", "lançamento", "lancamento", "estreia", "blockbuster"), "Filmes"),
    (("terror", "horror", "suspense", "thriller", "crime", "mistério", "misterio", "investigação"), "Terror & Suspense"),
    (("ação", "acao", "action", "aventura", "adventure", "sci-fi", "ficção", "ficcao", "fantasia", "fantasy"), "Ação & Aventura"),
    (("comédia", "comedia", "comedy", "humor"), "Comédia"),
    (("novela", "drama", "romance", "romântico", "romantico"), "Novelas & Drama"),
    (("document", "história", "historia", "history", "nature", "natureza", "animal", "wildlife", "curiosidade"), "Documentários"),
    (("music", "música", "musica", "show", "clipe", "rádio", "radio"), "Música"),
    (("entertain", "entretenimento", "reality", "variedade", "variety", "lifestyle", "estilo", "cook", "culinária", "culinaria", "food", "travel", "viagem", "casa", "home", "outdoor", "gaming", "game"), "Variedades & Estilo de Vida"),
    (("cultur", "educa", "universit", "escola", "arte", "art"), "Cultura & Educação"),
    (("ciência", "ciencia", "science", "tech", "tecnologia"), "Ciência & Tecnologia"),
    (("business", "econom", "finanç", "financ", "agro", "mercado"), "Economia & Negócios"),
    (("classic", "clássic", "retro", "retrô", "nostalgia"), "Clássicos"),
    (("legislat", "públic", "public", "governo", "senado", "câmara", "camara", "justiça", "justica"), "Públicos & Legislativos"),
    (("relig", "gospel", "católic", "catolic", "evangélic", "evangelic", "faith", "igreja"), "Religioso"),
    (("region", "local", "estadual", "interior", "bahia", "nordeste", "sul", "sudeste", "norte", "centro-oeste"), "Regionais"),
]

# Regex pré-compiladas para parsing rápido
RE_GROUP = re.compile(r'group-title=["\']([^"\']*)["\']', re.IGNORECASE)
RE_LOGO = re.compile(r'(?:tvg-logo|tvg-poster|poster|logo)=["\']([^"\']+)["\']', re.IGNORECASE)
RE_SE = re.compile(r'\bS(\d{1,2})\s*E(\d{1,2})\b|\bT(\d{1,2})\s*E(\d{1,2})\b', re.IGNORECASE)
RE_YEAR = re.compile(r'\b(19\d{2}|20\d{2})\b')
RE_PREFIX = re.compile(r'^[\|\-\s]*(canais|br|pt|brasil|brazil|pluto\s*tv|samsung\s*tv\s*plus)[\|\-\s:]*', re.IGNORECASE)
RE_NEWS = re.compile(r'\b(globo\s*news|globonews|band\s*news|bandnews|record\s*news|cnn\s*brasil|jovem\s*pan\s*news|euronews|bbc)\b')
RE_SPORTS = re.compile(r'\b(bandsports|band\s*sports|espn|caz[eé]\s*tv|fox\s*sports|dazn|nosso\s*futebol|tnt\s*sports|sportv|premiere|fifa|nba|ufc|combat|luta|futebol|esporte)\b')
RE_ABERTA = re.compile(
    r'\b(globo|rede\s*globo|tv\s*bahia|tv\s*subae|tv\s*aratu|tv\s*itapoan|sbt|band|bandeirantes|record|record\s*tv|redetv|rede\s*tv|tv\s*cultura|tv\s*brasil|tv\s*gazeta|cnt|rede\s*vida|tv\s*aparecida|canal\s*futura|tv\s*escola)\b'
)
RE_CLEAN_BRACKETS = re.compile(r'\[[^\]]*\]|\([^)]*\)')
RE_CLEAN_TAGS = re.compile(r'\b(S\d{1,2}\s*E\d{1,2}|T\d{1,2}\s*E\d{1,2}|4K|UHD|FHD|HD|SD|1080P|720P|DUBLADO|LEGENDADO|DUB|LEG|DUAL)\b', re.IGNORECASE)
RE_CLEAN_SEP = re.compile(r'[\|\-–_:]+')
RE_SPACES = re.compile(r'\s+')


def make_ssl_context():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


class SignalBridge(QObject):
    """Ponte segura entre threads daemon Python e a thread principal do Qt."""
    source_loaded = Signal(int, str, list, int, int)
    source_failed = Signal(int, str, str, int, int)
    all_sources_done = Signal(int, int, int, list)
    channel_checked = Signal(int, str, bool)
    check_progress = Signal(int, int, int)
    check_finished = Signal(int, int, int)
    image_loaded = Signal(str, bytes)
    metadata_loaded = Signal(str, dict)
    network_status = Signal(bool)


def is_vod_item(name: str, raw_group: str, url: str) -> bool:
    u_low = url.lower()
    g_low = raw_group.lower()
    if any(ext in u_low for ext in (".mp4", ".mkv", ".avi", ".mov", "/movie/", "/series/", "/vod/")):
        return True
    if RE_SE.search(name):
        return True
    if any(k in g_low for k in ("filmes", "filme", "movies", "movie", "vod", "séries", "series", "lançamentos", "lancamentos")):
        return True
    return False


def translate_and_normalize_category(raw_group: str, name: str, is_vod: bool) -> str:
    n_low = name.lower()
    g_clean = RE_PREFIX.sub('', raw_group.strip())
    g_first = g_clean.split(";")[0].strip().lower()

    if not is_vod:
        if RE_NEWS.search(n_low):
            return "Notícias"
        if RE_SPORTS.search(n_low):
            return "Esportes"
        if RE_ABERTA.search(n_low):
            return "TV Aberta"

    for keywords, pt_name in CATEGORY_RULES:
        if any(k in g_first for k in keywords):
            if is_vod and pt_name == "TV Aberta":
                return "Filmes"
            return pt_name

    for keywords, pt_name in CATEGORY_RULES:
        if any(k in n_low for k in keywords):
            if is_vod and pt_name == "TV Aberta":
                return "Filmes"
            return pt_name

    return "Filmes" if is_vod else "Geral"


def channel_priority_score(item: dict) -> tuple:
    n = item["name"].lower()
    cat = item["group"]
    fav_rank = 99
    priority_names = (
        "globo", "tv bahia", "sbt", "band", "record", "redetv", "tv cultura", "tv brasil",
        "cnn brasil", "record news", "bandnews", "jovem pan", "esportes", "futebol"
    )
    for idx, kw in enumerate(priority_names):
        if kw in n:
            fav_rank = idx
            break
    cat_rank = PRIORITY_CATEGORIES.index(cat) if cat in PRIORITY_CATEGORIES else 50
    online_rank = 0 if item["status"] == "online" else (1 if item["status"] == "unknown" else 2)
    return (online_rank, cat_rank, fav_rank, n)


def extract_local_metadata(name: str, group: str, url: str) -> dict:
    year_m = RE_YEAR.search(name)
    year = year_m.group(1) if year_m else ""

    se_m = RE_SE.search(name)
    season_ep = ""
    if se_m:
        s = se_m.group(1) or se_m.group(3)
        e = se_m.group(2) or se_m.group(4)
        season_ep = f"T{int(s):02d} • Ep {int(e):02d}"

    up = name.upper()
    quality = "HD"
    for q in ("4K", "UHD", "2160P", "FHD", "1080P", "720P", "HD", "SD"):
        if q in up:
            quality = "4K UHD" if q in ("4K", "UHD", "2160P") else ("Full HD" if q in ("FHD", "1080P") else q)
            break

    audio = "Português / Padrão"
    if any(k in up for k in ("DUBLADO", "[DUB]", "(DUB)", " DUB")):
        audio = "Dublado (PT-BR)"
    elif any(k in up for k in ("LEGENDADO", "[LEG]", "(LEG)", " LEG")):
        audio = "Legendado"
    elif "DUAL" in up:
        audio = "Dual Áudio"

    clean = RE_CLEAN_BRACKETS.sub(' ', name)
    clean = RE_CLEAN_TAGS.sub(' ', clean)
    clean = RE_YEAR.sub(' ', clean)
    clean = RE_CLEAN_SEP.sub(' ', clean)
    clean = RE_SPACES.sub(' ', clean).strip() or name

    return {
        "clean_title": clean,
        "year": year,
        "quality": quality,
        "audio": audio,
        "season_ep": season_ep,
        "genre": group or "Geral",
        "duration": "",
        "rating": "",
        "director": "",
        "synopsis": "",
        "poster": "",
    }


def title_match_key(value: str) -> str:
    """Chave estável para comparar títulos do catálogo com títulos de playlists."""
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = text.encode("ascii", "ignore").decode("ascii").lower()
    text = RE_CLEAN_BRACKETS.sub(" ", text)
    text = RE_CLEAN_TAGS.sub(" ", text)
    text = RE_YEAR.sub(" ", text)
    text = re.sub(r"\b(temporada|season|episodio|episode|temp|ep)\s*\d+\b", " ", text)
    text = re.sub(
        r"\b(movie|filme|series|serie|full|complete|completo|dublado|legendado|dual|"
        r"4k|uhd|fhd|hd|sd|1080p|720p|original|official)\b",
        " ", text,
    )
    text = RE_CLEAN_SEP.sub(" ", text)
    return RE_SPACES.sub(" ", text).strip()


def classify_section(name: str, pt_group: str, url: str, is_vod: bool) -> str:
    low = f"{name} {pt_group}".lower()
    if pt_group == "Esportes" or RE_SPORTS.search(low):
        return "esportes"
    if pt_group == "Animes" or any(k in low for k in ("anime", "otaku", "crunchy", "naruto", "dragon ball", "one piece")):
        return "anime"
    if pt_group == "Infantil & Kids" or any(k in low for k in ("kids", "infantil", "cartoon", "disney", "nick", "gloob", "desenho")):
        return "kids"
    if pt_group == "Séries" or RE_SE.search(name) or "/series/" in url.lower():
        return "series"
    if pt_group in ("Filmes", "Ação & Aventura", "Terror & Suspense", "Comédia", "Clássicos") or is_vod:
        return "filmes"
    return "tv"


def parse_m3u(text: str, source_name: str = "", max_items: int = 3500) -> list:
    items = []
    current = None

    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("#EXTINF:"):
            group_m = RE_GROUP.search(line)
            logo_m = RE_LOGO.search(line)
            raw_group = group_m.group(1).strip() if group_m else ""
            logo = logo_m.group(1).strip() if logo_m else ""
            name = line.split(",")[-1].strip() or "Sem Nome"
            current = (name, raw_group, logo)
        elif not line.startswith("#") and current:
            if line.startswith(("http://", "https://")):
                name, raw_group, logo = current
                vod = is_vod_item(name, raw_group, line)
                pt_group = translate_and_normalize_category(raw_group, name, vod)
                section = classify_section(name, pt_group, line, vod)
                items.append({
                    "name": name,
                    "group": pt_group,
                    "logo": logo,
                    "url": line,
                    "section": section,
                    "is_vod": vod or section in ("filmes", "series"),
                    "source": source_name,
                    "status": "unknown",
                    "meta": extract_local_metadata(name, pt_group, line),
                })
                if len(items) >= max_items:
                    break
            current = None
    return items


# --- NUVENS DE FILMES E SÉRIES (ESTILO UNICINE) ---
# O aplicativo apenas organiza listas que o próprio usuário adiciona.
# Formatos aceitos: M3U/M3U8, JSON de catálogo, TXT/CSV (Nome, URL) e
# ZIP contendo qualquer um desses formatos. Arquivos .dat proprietários
# de terceiros não são decodificados (formato criptografado/privado).

def make_cloud_item(name: str, url: str, group: str, logo: str, source_name: str,
                    meta_overrides: dict = None, section_hint: str = None) -> dict | None:
    name = re.sub(r"\s+", " ", (name or "").strip()) or "Sem Nome"
    url = (url or "").strip()
    if not url.startswith(("http://", "https://")):
        return None
    group = translate_and_normalize_category(group or "", name, True)
    section = section_hint or classify_section(name, group, url, True)
    meta = extract_local_metadata(name, group, url)
    for key, value in (meta_overrides or {}).items():
        if value:
            meta[key] = value
    if meta.get("poster") and not logo:
        logo = meta["poster"]
    return {
        "name": name,
        "group": group,
        "logo": logo or "",
        "url": url,
        "section": section,
        "is_vod": section in ("filmes", "series", "anime", "kids"),
        "source": source_name,
        "source_type": "cloud",
        "status": "unknown",
        "meta": meta,
    }


def parse_cloud_json(text: str, source_name: str) -> list:
    """Lê catálogos JSON: lista direta, {items:[...]}, {filmes:[...], series:[...]} etc."""
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return []

    if isinstance(data, dict):
        entries = None
        for key in ("items", "videos", "titles", "catalog", "filmes", "series", "movies", "channels"):
            if isinstance(data.get(key), list):
                entries = data[key]
                break
        if entries is None:
            entries = []
            for value in data.values():
                if isinstance(value, list):
                    entries.extend(value)
        data = entries
    if not isinstance(data, list):
        return []

    def pick(entry, keys):
        for key in keys:
            value = entry.get(key)
            if isinstance(value, dict):
                value = value.get("url") or value.get("link") or value.get("stream")
            if isinstance(value, str) and value.strip():
                return value.strip()
        return ""

    items = []

    def walk(entry, parent_title="", parent_group=""):
        if not isinstance(entry, dict):
            return
        title = pick(entry, ("title", "name", "nome", "titulo"))
        stream = pick(entry, ("url", "link", "stream", "file", "src", "source", "endereco"))
        group = pick(entry, ("group", "group-title", "category", "genero", "genre", "categoria")) or parent_group
        poster = pick(entry, ("logo", "poster", "image", "thumbnail", "capa", "cover"))
        kind = pick(entry, ("type", "tipo", "kind")).lower()
        overrides = {
            "year": pick(entry, ("year", "ano", "release_year")),
            "duration": pick(entry, ("duration", "duracao", "runtime")),
            "rating": pick(entry, ("rating", "nota", "imdb")),
            "director": pick(entry, ("director", "direcao", "diretor")),
            "synopsis": pick(entry, ("synopsis", "overview", "descricao", "description", "sinopse")),
            "poster": poster,
        }

        if stream:
            season = pick(entry, ("season", "temporada"))
            episode = pick(entry, ("episode", "episodio", "ep"))
            display = title or parent_title or "Sem Nome"
            if episode:
                suffix = f"T{int(season):02d} • Ep {int(episode):02d}" if season.isdigit() else f"Ep {episode}"
                display = f"{display} — {suffix}"
                overrides["season_ep"] = suffix
            is_live = any(k in kind or k in group.lower() for k in ("live", "tv", "channel", "ao vivo", "canal"))
            item = make_cloud_item(
                display, stream, group or ("Nuvem" if is_live else "Filmes"), poster,
                source_name, overrides, "tv" if is_live else None
            )
            if item:
                items.append(item)

        for child_key in ("episodes", "episodios", "items", "streams", "sources"):
            children = entry.get(child_key)
            if isinstance(children, list):
                for child in children:
                    walk(child, title or parent_title, group or parent_group)

    for entry in data:
        walk(entry)
    return items


def parse_cloud_txt(text: str, source_name: str) -> list:
    """Lê listas simples: 'Nome, URL', 'Nome | URL', 'Nome; URL' ou só a URL por linha."""
    items = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.lower().startswith("#extm3u"):
            continue
        parts = re.split(r"\s*(?:\||;|,|\t|\s{2,}|\s-\s)\s*", line, maxsplit=1)
        if len(parts) == 2 and parts[1].startswith(("http://", "https://")):
            name, url = parts
        elif parts[0].startswith(("http://", "https://")):
            url = parts[0]
            name = os.path.basename(urllib.parse.urlparse(url).path) or "Vídeo"
        else:
            continue
        item = make_cloud_item(name, url, "Nuvem", "", source_name)
        if item:
            items.append(item)
    return items


def parse_cloud_content(raw, cloud: dict, source_name: str) -> list:
    """Detecta o formato da nuvem e devolve itens no mesmo modelo do app."""
    if isinstance(raw, bytes) and raw[:2] == b"PK":
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                members = [
                    info for info in archive.infolist()
                    if not info.is_dir()
                    and info.file_size <= 16 * 1024 * 1024
                    and info.filename.lower().endswith((".m3u", ".m3u8", ".json", ".txt", ".csv"))
                ]
        except zipfile.BadZipFile as exc:
            raise ValueError(f"ZIP inválido: {exc}")
        if not members:
            raise ValueError(
                "ZIP sem playlist legível (.m3u/.m3u8/.json/.txt). "
                "Arquivos .dat de provedores são proprietários/criptografados e não são suportados."
            )
        items = []
        for info in members:
            payload = archive.read(info)
            label = f"{source_name} • {os.path.basename(info.filename)}"
            items.extend(parse_cloud_content(payload, cloud, label))
        return items

    text = raw.decode("utf-8", errors="ignore") if isinstance(raw, bytes) else raw
    stripped = text.lstrip()
    if stripped.startswith("#EXTM3U") or "#EXTINF:" in text[:8192]:
        items = parse_m3u(text, source_name, max_items=5000)
    elif stripped.startswith(("{", "[")):
        items = parse_cloud_json(text, source_name)
    else:
        items = parse_cloud_txt(text, source_name)

    if not items:
        raise ValueError("nuvem vazia ou formato não reconhecido — use M3U, M3U8, JSON ou TXT/CSV")

    for item in items:
        item["cloud_id"] = cloud.get("id", "")
        item["cloud"] = cloud.get("name", source_name)
        item["source"] = source_name
        item["source_type"] = "cloud"
    return items


def parse_unicine_catalog(cloud: dict, source_name: str) -> list:
    """Carrega o catálogo UniCine embutido, gerado a partir do pacote Novaro.

    O arquivo contém apenas metadados (título, nuvem de origem, poster, nota e
    tipo). Não há token de sessão, credencial ou URL de stream no pacote: o
    LinuxCine mostra os títulos como catálogo e deixa a reprodução para listas
    M3U/JSON que o próprio usuário adicionar.
    """
    catalog_ref = cloud.get("catalog") or UNICINE_CATALOG_FILE
    path = catalog_ref if os.path.isabs(catalog_ref) else os.path.join(APP_DIR, catalog_ref)
    if not os.path.isfile(path):
        raise ValueError(f"catálogo embutido não encontrado: {path}")

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as exc:
        raise ValueError(f"catálogo embutido inválido: {exc}")

    if not isinstance(data, dict) or not isinstance(data.get("clouds"), list):
        raise ValueError("catálogo embutido sem a chave 'clouds'")

    proxy = str(data.get("image_proxy") or "")
    if proxy and "imagePath=" not in proxy:
        proxy = proxy.rstrip("?&/") + "?imagePath=" if "?" not in proxy else proxy + "&imagePath="

    def full_image(value) -> str:
        path_value = str(value or "").strip()
        if not path_value or not proxy:
            return ""
        return proxy + urllib.parse.quote(path_value, safe="/")

    items = []
    seen_urls = set()
    for subcloud in data["clouds"]:
        if not isinstance(subcloud, dict):
            continue
        sub_name = str(subcloud.get("name") or "Nuvem").strip()
        sub_id = str(subcloud.get("id") or "")
        slug = re.sub(r"[^a-z0-9]+", "-", sub_name.lower()).strip("-") or "nuvem"
        sub_source = f"{source_name} • {sub_name}"

        for index, entry in enumerate(subcloud.get("items") or []):
            if not isinstance(entry, dict):
                continue
            title = re.sub(r"\s+", " ", str(entry.get("title") or "").strip())
            if not title:
                continue
            meta_id = str(entry.get("metaId") or index + 1)
            pseudo_url = f"unicine://catalog/{slug}/{meta_id}"
            if pseudo_url in seen_urls:
                pseudo_url = f"{pseudo_url}-{index}"
            seen_urls.add(pseudo_url)

            kind = str(entry.get("metaType") or "").upper()
            section = "series" if kind == "SERIES" else "filmes"
            group = "Séries" if section == "series" else "Filmes"
            poster = full_image(entry.get("poster") or entry.get("backdrop"))
            backdrop = full_image(entry.get("backdrop") or entry.get("poster"))
            rating = str(entry.get("rating") or "").strip()
            year = str(entry.get("year") or "").strip()
            if rating in ("0.0", "0", "None", "null"):
                rating = ""
            if year in ("None", "null"):
                year = ""

            meta = extract_local_metadata(title, group, pseudo_url)
            meta.update({
                "clean_title": title,
                "year": year,
                "rating": rating,
                "poster": poster,
                "backdrop": backdrop,
                "genre": group,
                "synopsis": (
                    "Título do catálogo importado da nuvem "
                    f"{sub_name}. Para reproduzir, adicione uma playlist "
                    "M3U/M3U8/JSON com a URL de mídia em ☁ NUVENS."
                ),
            })

            items.append({
                "name": title,
                "group": group,
                "logo": poster,
                "url": pseudo_url,
                "section": section,
                "is_vod": True,
                "source": sub_source,
                "source_type": "cloud",
                "status": "unknown",
                "cloud_id": cloud.get("id", ""),
                "cloud": sub_name,
                "unicine_cloud_id": sub_id,
                "unicine_meta_id": meta_id,
                "catalog_only": True,
                "meta": meta,
            })

    if not items:
        raise ValueError("catálogo embutido vazio")
    return items


class ImageManager:
    """Gerenciador persistente de thumbnails com cache em disco."""
    def __init__(self, bridge: SignalBridge):
        self.bridge = bridge
        self.executor = ThreadPoolExecutor(max_workers=10, thread_name_prefix="thumb")
        self.in_flight = set()
        self.lock = threading.Lock()
        self.closed = False

    def _cache_path(self, url: str) -> str:
        digest = hashlib.md5(url.encode("utf-8", errors="ignore")).hexdigest()
        return os.path.join(CACHE_DIR, f"{digest}.img")

    def request(self, url: str):
        if self.closed or not url or not url.startswith(("http://", "https://")):
            return
        with self.lock:
            if url in self.in_flight:
                return
            self.in_flight.add(url)
        try:
            self.executor.submit(self._fetch, url)
        except RuntimeError:
            pass

    def _fetch(self, url: str):
        if self.closed:
            return
        cache_file = self._cache_path(url)
        try:
            if os.path.isfile(cache_file) and os.path.getsize(cache_file) > 100:
                with open(cache_file, "rb") as f:
                    data = f.read()
                if data and not self.closed:
                    self.bridge.image_loaded.emit(url, data)
                return

            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=6, context=make_ssl_context()) as resp:
                if 200 <= resp.status < 300:
                    data = resp.read(3 * 1024 * 1024)
                    if data and len(data) > 100:
                        try:
                            with open(cache_file, "wb") as f:
                                f.write(data)
                        except OSError:
                            pass
                        if not self.closed:
                            self.bridge.image_loaded.emit(url, data)
        except Exception:
            pass
        finally:
            with self.lock:
                self.in_flight.discard(url)

    def shutdown(self):
        self.closed = True
        self.executor.shutdown(wait=False, cancel_futures=True)


class MetadataManager:
    """Busca sinopse, ano, gênero, nota e capa em alta resolução com cache local."""
    def __init__(self, bridge: SignalBridge, get_tmdb_key_fn):
        self.bridge = bridge
        self.get_tmdb_key = get_tmdb_key_fn
        self.executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="meta")
        self.in_flight = set()
        self.lock = threading.Lock()
        self.closed = False

    def _cache_path(self, clean_title: str, section: str) -> str:
        key = f"{section}:{clean_title.lower().strip()}"
        digest = hashlib.md5(key.encode("utf-8", errors="ignore")).hexdigest()
        return os.path.join(META_DIR, f"{digest}.json")

    def request(self, item: dict):
        if self.closed or not item:
            return
        url = item["url"]
        with self.lock:
            if url in self.in_flight:
                return
            self.in_flight.add(url)
        try:
            self.executor.submit(self._fetch, item)
        except RuntimeError:
            pass

    def _http_json(self, url: str, timeout: int = 6):
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=timeout, context=make_ssl_context()) as resp:
            if 200 <= resp.status < 300:
                return json.loads(resp.read().decode("utf-8", errors="ignore"))
        return None

    def _fetch(self, item: dict):
        if self.closed:
            return
        url = item["url"]
        base_meta = dict(item.get("meta") or extract_local_metadata(item["name"], item["group"], url))
        clean_title = base_meta["clean_title"]
        section = item.get("section", "filmes")
        cache_file = self._cache_path(clean_title, section)

        try:
            if os.path.isfile(cache_file):
                with open(cache_file, "r", encoding="utf-8") as f:
                    cached = json.load(f)
                merged = dict(base_meta)
                merged.update({k: v for k, v in cached.items() if v})
                if not self.closed:
                    self.bridge.metadata_loaded.emit(url, merged)
                return

            found = {}
            tmdb_key = (self.get_tmdb_key() or "").strip()
            if tmdb_key:
                found = self._query_tmdb(clean_title, section, tmdb_key)

            if not found:
                if section in ("series", "anime"):
                    found = self._query_tvmaze(clean_title) or self._query_itunes(clean_title)
                else:
                    found = self._query_itunes(clean_title) or self._query_tvmaze(clean_title)

            if found:
                try:
                    with open(cache_file, "w", encoding="utf-8") as f:
                        json.dump(found, f, ensure_ascii=False, indent=2)
                except OSError:
                    pass

            merged = dict(base_meta)
            merged.update({k: v for k, v in found.items() if v})
            if not merged.get("synopsis"):
                merged["synopsis"] = (
                    f"{merged['clean_title']} — disponível na categoria {item.get('group', 'Geral')}. "
                    f"Qualidade detectada: {merged['quality']} ({merged['audio']})."
                )

            if not self.closed:
                self.bridge.metadata_loaded.emit(url, merged)
        except Exception:
            if not self.closed:
                self.bridge.metadata_loaded.emit(url, base_meta)
        finally:
            with self.lock:
                self.in_flight.discard(url)

    def _query_tmdb(self, title: str, section: str, api_key: str) -> dict:
        kind = "tv" if section in ("series", "anime") else "movie"
        q = urllib.parse.quote(title)
        data = self._http_json(
            f"https://api.themoviedb.org/3/search/{kind}?api_key={api_key}&language=pt-BR&query={q}"
        )
        if not data or not data.get("results"):
            return {}
        r = data["results"][0]
        date_str = r.get("release_date") or r.get("first_air_date") or ""
        poster = f"https://image.tmdb.org/t/p/w500{r['poster_path']}" if r.get("poster_path") else ""
        vote = r.get("vote_average")
        return {
            "year": date_str[:4] if date_str else "",
            "rating": f"★ {vote:.1f}/10" if vote else "",
            "synopsis": r.get("overview") or "",
            "poster": poster,
        }

    def _query_itunes(self, title: str) -> dict:
        q = urllib.parse.quote(title)
        data = self._http_json(
            f"https://itunes.apple.com/search?term={q}&media=movie&country=br&lang=pt_br&limit=1"
        )
        if not data or not data.get("results"):
            return {}
        r = data["results"][0]
        rel = r.get("releaseDate", "")
        ms = r.get("trackTimeMillis")
        duration = f"{int(ms // 60000)} min" if ms else ""
        art = r.get("artworkUrl100", "").replace("100x100bb", "600x600bb")
        return {
            "year": rel[:4] if rel else "",
            "genre": r.get("primaryGenreName") or "",
            "duration": duration,
            "director": r.get("artistName") or "",
            "synopsis": r.get("longDescription") or r.get("shortDescription") or "",
            "poster": art,
            "rating": r.get("contentAdvisoryRating") or "",
        }

    def _query_tvmaze(self, title: str) -> dict:
        q = urllib.parse.quote(title)
        data = self._http_json(f"https://api.tvmaze.com/singlesearch/shows?q={q}")
        if not data:
            return {}
        summary = html.unescape(re.sub(r"<[^>]+>", "", data.get("summary") or "")).strip()
        genres = ", ".join(data.get("genres") or [])
        premiered = data.get("premiered") or ""
        avg = (data.get("rating") or {}).get("average")
        runtime = data.get("averageRuntime") or data.get("runtime")
        img = (data.get("image") or {}).get("original") or (data.get("image") or {}).get("medium") or ""
        return {
            "year": premiered[:4] if premiered else "",
            "genre": genres,
            "duration": f"{runtime} min/ep" if runtime else "",
            "rating": f"★ {avg:.1f}/10" if avg else "",
            "synopsis": summary,
            "poster": img,
        }

    def shutdown(self):
        self.closed = True
        self.executor.shutdown(wait=False, cancel_futures=True)


class KidsNavButton(QPushButton):
    def __init__(self, parent=None):
        super().__init__("KIDS", parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(36)
        self.setMinimumWidth(78)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)

        if self.isChecked():
            painter.setBrush(QColor(255, 255, 255, 32))
            painter.setPen(QPen(QColor("#e2c086"), 1.8))
            painter.drawRoundedRect(rect, 17, 17)
        elif self.underMouse():
            painter.setBrush(QColor(255, 255, 255, 18))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(rect, 17, 17)

        font = QFont("Ubuntu", 13, QFont.Weight.Black)
        painter.setFont(font)
        letters = [("K", "#ff66b2"), ("I", "#4dc3ff"), ("D", "#ffe047"), ("S", "#4ce67d")]
        fm = painter.fontMetrics()
        total_w = sum(fm.horizontalAdvance(ch) + 1 for ch, _ in letters)
        x = (self.width() - total_w) / 2
        y = (self.height() + fm.ascent() - fm.descent()) / 2

        for ch, color in letters:
            painter.setPen(QColor(color))
            painter.drawText(int(x), int(y), ch)
            x += fm.horizontalAdvance(ch) + 1


class PosterCard(QWidget):
    clicked = Signal(object)

    PALETTES = [
        ("#1f3a60", "#0c1322"),
        ("#5e1726", "#1a070b"),
        ("#163d3b", "#091819"),
        ("#4c2359", "#160a1c"),
        ("#593315", "#1c1006"),
    ]

    def __init__(self, title: str, subtitle: str = "", badge: str = "", payload=None,
                 palette_idx: int = 0, centered_title: bool = False, poster_mode: bool = True, parent=None):
        super().__init__(parent)
        self.title = title
        self.subtitle = subtitle
        self.badge = badge
        self.payload = payload
        self.palette_idx = palette_idx % len(self.PALETTES)
        self.centered_title = centered_title
        self.poster_mode = poster_mode
        self.pixmap = None
        self.hovered = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_pixmap(self, pixmap: QPixmap):
        if pixmap and not pixmap.isNull():
            self.pixmap = pixmap
            self.update()

    def enterEvent(self, event):
        self.hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.hovered = False
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.payload)
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        rect = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        path = QPainterPath()
        path.addRoundedRect(rect, 10, 10)
        painter.setClipPath(path)

        c1, c2 = self.PALETTES[self.palette_idx]
        grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        grad.setColorAt(0.0, QColor(c1))
        grad.setColorAt(1.0, QColor(c2))
        painter.fillRect(rect, grad)

        if self.pixmap and not self.pixmap.isNull():
            is_cover = self.poster_mode and (
                not self.pixmap.hasAlphaChannel() or self.pixmap.height() >= self.pixmap.width() * 0.85
            )
            if is_cover:
                scaled = self.pixmap.scaled(
                    int(rect.width()), int(rect.height()),
                    Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                    Qt.TransformationMode.SmoothTransformation
                )
                px = rect.x() + (rect.width() - scaled.width()) / 2
                py = rect.y() + (rect.height() - scaled.height()) / 2
                painter.drawPixmap(int(px), int(py), scaled)
            else:
                pad_w = max(20, int(rect.width() - 32))
                pad_h = max(20, int(rect.height() - 84))
                scaled = self.pixmap.scaled(
                    pad_w, pad_h,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
                px = rect.x() + (rect.width() - scaled.width()) / 2
                py = rect.y() + (rect.height() - 54 - scaled.height()) / 2
                painter.drawPixmap(int(px), int(py), scaled)
        else:
            painter.setFont(QFont("Ubuntu", 26, QFont.Weight.Bold))
            painter.setPen(QColor(255, 255, 255, 42))
            painter.drawText(rect.adjusted(0, 0, 0, -40), Qt.AlignmentFlag.AlignCenter, "▶")

        overlay = QLinearGradient(rect.left(), rect.top() + rect.height() * 0.48, rect.left(), rect.bottom())
        overlay.setColorAt(0.0, QColor(0, 0, 0, 0))
        overlay.setColorAt(0.68, QColor(8, 8, 12, 175))
        overlay.setColorAt(1.0, QColor(5, 5, 8, 242))
        painter.fillRect(rect, overlay)

        if self.badge:
            painter.setFont(QFont("Ubuntu", 9, QFont.Weight.Bold))
            bw = painter.fontMetrics().horizontalAdvance(self.badge) + 16
            badge_rect = QRectF(rect.x() + 10, rect.y() + 10, bw, 22)
            painter.setBrush(QColor(0, 0, 0, 170))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(badge_rect, 11, 11)
            painter.setPen(QColor("#f6e0b5"))
            painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, self.badge)

        if self.centered_title:
            painter.setFont(QFont("Ubuntu", 14, QFont.Weight.Bold))
            painter.setPen(QColor("#ffffff"))
            t_rect = QRectF(rect.x() + 12, rect.bottom() - 44, rect.width() - 24, 30)
            painter.drawText(t_rect, Qt.AlignmentFlag.AlignCenter, self.title)
        else:
            painter.setFont(QFont("Ubuntu", 11, QFont.Weight.Bold))
            painter.setPen(QColor("#ffffff"))
            t_rect = QRectF(rect.x() + 10, rect.bottom() - 48, rect.width() - 20, 22)
            elided = painter.fontMetrics().elidedText(self.title, Qt.TextElideMode.ElideRight, int(t_rect.width()))
            painter.drawText(t_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, elided)

            if self.subtitle:
                painter.setFont(QFont("Ubuntu", 9))
                painter.setPen(QColor("#d0c3c5"))
                s_rect = QRectF(rect.x() + 10, rect.bottom() - 25, rect.width() - 20, 18)
                elided_s = painter.fontMetrics().elidedText(self.subtitle, Qt.TextElideMode.ElideRight, int(s_rect.width()))
                painter.drawText(s_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, elided_s)

        painter.setClipping(False)
        if self.hovered:
            painter.setPen(QPen(QColor("#f0c97a"), 2.4))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rect, 10, 10)
        else:
            painter.setPen(QPen(QColor(255, 255, 255, 28), 1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rect, 10, 10)


class VideoDisplay(QVideoWidget):
    toggle_fullscreen_requested = Signal()
    exit_fullscreen_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        pal = self.palette()
        pal.setColor(QPalette.ColorRole.Window, QColor("#000000"))
        pal.setColor(QPalette.ColorRole.Base, QColor("#000000"))
        pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#000000"))
        self.setPalette(pal)
        self.setAutoFillBackground(True)
        self.setStyleSheet("background-color: #000000;")

    def mouseDoubleClickEvent(self, event):
        self.toggle_fullscreen_requested.emit()
        super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_F:
            self.toggle_fullscreen_requested.emit()
        elif event.key() == Qt.Key.Key_Escape:
            self.exit_fullscreen_requested.emit()
        super().keyPressEvent(event)


class CloudDialog(QDialog):
    """Cadastro/edição de uma nuvem de filmes e séries (estilo UniCine)."""
    def __init__(self, parent=None, cloud: dict = None):
        super().__init__(parent)
        self.setWindowTitle("Editar Nuvem" if cloud else "Adicionar Nuvem de Filmes e Séries")
        self.setMinimumWidth(520)

        layout = QVBoxLayout(self)
        info = QLabel(
            "Cole a URL da sua nuvem (M3U, M3U8, JSON, TXT/CSV ou ZIP com playlist).\n"
            "Títulos iguais aos do catálogo embutido têm a URL de mídia associada "
            "automaticamente. O LinuxCine é apenas o player: o conteúdo vem da sua lista."
        )
        info.setWordWrap(True)
        info.setStyleSheet("color: #d7c7c9; font-size: 12px;")
        layout.addWidget(info)

        form = QFormLayout()
        self.name_input = QLineEdit((cloud or {}).get("name", ""))
        self.name_input.setObjectName("SearchBox")
        self.name_input.setPlaceholderText("Ex.: Minha Nuvem de Filmes 4K")
        self.url_input = QLineEdit((cloud or {}).get("url", ""))
        self.url_input.setObjectName("SearchBox")
        self.url_input.setPlaceholderText("https://exemplo.com/nuvem.m3u8  ou  /caminho/lista.m3u")
        self.enabled_check = QCheckBox("Nuvem ativa")
        self.enabled_check.setChecked((cloud or {}).get("enabled", True))
        form.addRow("Nome:", self.name_input)
        form.addRow("URL / arquivo:", self.url_input)
        form.addRow("Status:", self.enabled_check)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self) -> tuple:
        return (
            self.name_input.text().strip(),
            self.url_input.text().strip(),
            self.enabled_check.isChecked(),
        )


class LinuxCineApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"LinuxCine Brasil v{APP_VERSION}")
        self.resize(1360, 790)

        default_enabled = {s["id"]: s["enabled"] for s in BUILTIN_SOURCES}
        self.config = self.load_json(CONFIG_FILE, {
            "config_version": CONFIG_VERSION,
            "enabled_sources": default_enabled,
            "custom_playlist_url": "",
            "volume": 80,
            "aspect_ratio": "KeepAspectRatio",
            "hide_offline": True,
            "connect_timeout_sec": 12,
            "max_retries": 2,
            "tmdb_api_key": "",
            "guide_seen": False,
        })

        if self.config.get("config_version", 1) < CONFIG_VERSION:
            self.config["config_version"] = CONFIG_VERSION
            self.config["enabled_sources"] = dict(default_enabled)
            self.save_json(CONFIG_FILE, self.config)
        else:
            if not isinstance(self.config.get("enabled_sources"), dict):
                self.config["enabled_sources"] = dict(default_enabled)
            for sid, en in default_enabled.items():
                self.config["enabled_sources"].setdefault(sid, en)

        self.history = self.load_json(HISTORY_FILE, [])
        self.favorites = set(self.load_json(FAVORITES_FILE, []))

        cloud_data = self.load_json(
            CLOUDS_FILE,
            {"config_version": CLOUD_CONFIG_VERSION, "clouds": DEFAULT_CLOUDS},
        )
        if isinstance(cloud_data, dict):
            self.clouds = cloud_data.get("clouds", [])
        elif isinstance(cloud_data, list):
            self.clouds = cloud_data
        else:
            self.clouds = []
        if not isinstance(self.clouds, list):
            self.clouds = []
        if not os.path.isfile(CLOUDS_FILE):
            self.save_clouds()

        self.selected_cloud_id = None
        self._cloud_settings_rebuilding = False

        self.all_items = []
        self.seen_urls = set()
        self.pixmap_cache = {}
        self.cards_by_logo = {}
        self.list_items_by_logo = {}

        self.current_tv_category = "Todos"
        self.current_vod_filter = "all"
        self.current_sports_filter = "all"
        self.current_menu_key = "tv"
        self.previous_menu_key = "vod"
        self.current_vod_item = None

        self.current_channel = None
        self.current_queue = []
        self.current_queue_idx = -1
        self.retry_count = 0
        self.is_video_fullscreen = False
        self.network_online = True
        self.last_check_summary = "Carregando fontes..."

        self.load_gen = 0
        self.check_gen = 0
        self.check_cancel = threading.Event()
        self.closing = False

        self.bridge = SignalBridge()
        self.bridge.source_loaded.connect(self.on_source_loaded, Qt.ConnectionType.QueuedConnection)
        self.bridge.source_failed.connect(self.on_source_failed, Qt.ConnectionType.QueuedConnection)
        self.bridge.all_sources_done.connect(self.on_all_sources_done, Qt.ConnectionType.QueuedConnection)
        self.bridge.channel_checked.connect(self.on_channel_checked, Qt.ConnectionType.QueuedConnection)
        self.bridge.check_progress.connect(self.on_check_progress, Qt.ConnectionType.QueuedConnection)
        self.bridge.check_finished.connect(self.on_check_finished, Qt.ConnectionType.QueuedConnection)
        self.bridge.image_loaded.connect(self.on_image_loaded, Qt.ConnectionType.QueuedConnection)
        self.bridge.metadata_loaded.connect(self.on_metadata_loaded, Qt.ConnectionType.QueuedConnection)
        self.bridge.network_status.connect(self.on_network_status_changed, Qt.ConnectionType.QueuedConnection)

        self.refresh_timer = QTimer(self)
        self.refresh_timer.setSingleShot(True)
        self.refresh_timer.timeout.connect(self.refresh_all_views)

        self.img_manager = ImageManager(self.bridge)
        self.meta_manager = MetadataManager(self.bridge, lambda: self.config.get("tmdb_api_key", ""))

        self.setup_player()
        self.setup_ui()
        self.rebuild_cloud_settings_list()
        self.rebuild_cloud_ui()
        self.apply_theme()
        self.apply_player_settings()
        self.start_clock()
        self.start_network_monitor()
        self.refresh_history_ui()
        self.refresh_user_center_stats()

        self.load_cached_playlist()
        self.load_all_sources()

    def load_json(self, path, default):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(default, dict):
                    merged = dict(default)
                    merged.update(data)
                    return merged
                return data
        except Exception:
            return default

    def save_json(self, path, data):
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def setup_player(self):
        self.player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.player.setAudioOutput(self.audio_output)

        self.player.errorOccurred.connect(self.on_player_error)
        self.player.playbackStateChanged.connect(self.on_state_changed)
        self.player.mediaStatusChanged.connect(self.on_media_status_changed)

        self.watchdog = QTimer(self)
        self.watchdog.setSingleShot(True)
        self.watchdog.timeout.connect(self.on_connection_timeout)

    def setup_ui(self):
        self.home_shell = QWidget()
        self.home_shell.setObjectName("HomeShell")
        self.setCentralWidget(self.home_shell)

        self.shell_layout = QVBoxLayout(self.home_shell)
        self.shell_layout.setContentsMargins(22, 12, 22, 16)
        self.shell_layout.setSpacing(10)

        # --- TOPO ---
        self.top_container = QWidget()
        top_v = QVBoxLayout(self.top_container)
        top_v.setContentsMargins(0, 0, 0, 0)
        top_v.setSpacing(9)

        header_row = QHBoxLayout()
        header_row.setSpacing(9)

        brand_icon = QLabel("▶")
        brand_icon.setObjectName("BrandIcon")
        brand_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_icon.setFixedSize(34, 34)

        brand_name = QLabel("LinuxCine Brasil")
        brand_name.setObjectName("BrandName")
        brand_name.setFont(QFont("Ubuntu", 13, QFont.Weight.DemiBold))

        self.net_badge = QLabel("● Rede OK")
        self.net_badge.setObjectName("NetOkBadge")

        header_row.addWidget(brand_icon)
        header_row.addWidget(brand_name)
        header_row.addSpacing(8)
        header_row.addWidget(self.net_badge)
        header_row.addStretch()

        self.btn_toggle_mini = QPushButton("📺 Janela do Player")
        self.btn_toggle_mini.setObjectName("ActionBtn")
        self.btn_toggle_mini.setCheckable(True)
        self.btn_toggle_mini.setChecked(True)
        self.btn_toggle_mini.clicked.connect(self.toggle_mini_player)
        header_row.addWidget(self.btn_toggle_mini)

        self.btn_util_search = self.make_circle_btn("🔍", "Buscar canais, filmes, séries e jogos", lambda: self.open_utility_page("search"))
        self.btn_util_clouds = self.make_circle_btn("☁", "Nuvens de filmes e séries (estilo UniCine)", lambda: self.switch_menu("nuvens"))
        self.btn_util_filter = self.make_circle_btn("⛛", "Adicionar lista M3U própria", self.open_filter_menu)
        self.btn_util_history = self.make_circle_btn("🕒", "Histórico assistido", lambda: self.open_utility_page("history"))
        self.btn_util_user = self.make_circle_btn("👤", "Central do Usuário, Fontes e Ajustes", lambda: self.open_utility_page("settings"))
        self.btn_util_guide = self.make_circle_btn("?", "Guia de Atalhos (Modo TV)", self.show_guide_dialog)
        self.btn_util_notify = self.make_circle_btn("🔔", "Status de fontes e sinais", self.show_signal_notification)

        for b in (self.btn_util_search, self.btn_util_clouds, self.btn_util_filter, self.btn_util_history,
                  self.btn_util_user, self.btn_util_guide, self.btn_util_notify):
            header_row.addWidget(b)

        header_row.addSpacing(4)
        self.clock_label = QLabel("00:00")
        self.clock_label.setObjectName("ClockLabel")
        self.clock_label.setFont(QFont("Ubuntu", 14, QFont.Weight.Medium))
        header_row.addWidget(self.clock_label)
        top_v.addLayout(header_row)

        # Menu Principal (replicando abas da TV + Esportes/Jogos + VOD)
        nav_row = QHBoxLayout()
        nav_row.setSpacing(8)

        self.nav_buttons = {}
        nav_items = [
            ("tv", "TV"),
            ("destaques", "DESTAQUES"),
            ("vod", "VOD"),
            ("nuvens", "☁ NUVENS"),
            ("filmes", "FILMES"),
            ("series", "SÉRIES"),
            ("esportes", "ESPORTES"),
            ("kids", "KIDS"),
            ("anime", "ANIME"),
            ("explorar", "EXPLORAR"),
        ]
        for key, label in nav_items:
            if key == "kids":
                btn = KidsNavButton()
            else:
                btn = QPushButton(label)
                btn.setObjectName("NavTabBtn")
                btn.setCheckable(True)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.setFixedHeight(36)
            btn.clicked.connect(lambda checked, k=key: self.switch_menu(k))
            self.nav_buttons[key] = btn
            nav_row.addWidget(btn)

        nav_row.addStretch()

        self.status_pill = QLabel("Iniciando...")
        self.status_pill.setObjectName("StatusPill")
        nav_row.addWidget(self.status_pill)
        top_v.addLayout(nav_row)

        self.check_progress = QProgressBar()
        self.check_progress.setFixedHeight(3)
        self.check_progress.setTextVisible(False)
        self.check_progress.setVisible(False)
        top_v.addWidget(self.check_progress)

        self.shell_layout.addWidget(self.top_container)

        # --- ÁREA CENTRAL: ABAS + JANELA MENOR DO PLAYER ---
        self.main_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.main_splitter.setHandleWidth(6)

        self.content_stack = QStackedWidget()
        self.pages = {}

        # 1. DESTAQUES
        self.destaques_page = QWidget()
        self.destaques_layout = QHBoxLayout(self.destaques_page)
        self.destaques_layout.setContentsMargins(0, 4, 4, 0)
        self.destaques_layout.setSpacing(10)
        self.pages["destaques"] = self.content_stack.addWidget(self.destaques_page)

        # 2. TV AO VIVO
        tv_page = QWidget()
        tv_layout = QHBoxLayout(tv_page)
        tv_layout.setContentsMargins(0, 4, 4, 0)
        tv_layout.setSpacing(10)

        self.tv_category_list = QListWidget()
        self.tv_category_list.setObjectName("GlassList")
        self.tv_category_list.setFixedWidth(210)
        self.tv_category_list.currentTextChanged.connect(self.on_tv_category_selected)

        tv_right = QVBoxLayout()
        tv_right.setSpacing(8)
        self.tv_quick_search = QLineEdit()
        self.tv_quick_search.setObjectName("SearchBox")
        self.tv_quick_search.setPlaceholderText("Filtrar canais de TV por nome ou categoria...")
        self.tv_quick_search.textChanged.connect(self.refresh_tv_list)

        self.tv_channel_list = QListWidget()
        self.tv_channel_list.setObjectName("ChannelGlassList")
        self.tv_channel_list.setIconSize(QSize(40, 28))
        self.tv_channel_list.itemClicked.connect(self.play_list_item)
        self.tv_channel_list.itemDoubleClicked.connect(self.play_list_item_fullscreen)
        self.tv_channel_list.itemActivated.connect(self.play_list_item)

        tv_right.addWidget(self.tv_quick_search)
        tv_right.addWidget(self.tv_channel_list, stretch=1)

        tv_layout.addWidget(self.tv_category_list)
        tv_layout.addLayout(tv_right, stretch=1)
        self.pages["tv"] = self.content_stack.addWidget(tv_page)

        # 3. VOD (ON DEMAND)
        vod_page = QWidget()
        vod_layout = QVBoxLayout(vod_page)
        vod_layout.setContentsMargins(0, 4, 4, 0)
        vod_layout.setSpacing(10)

        vod_bar = QHBoxLayout()
        vod_bar.setSpacing(8)
        self.vod_filter_btns = {}
        for fkey, flabel in [
            ("all", "Todos VOD"), ("filmes", "🎬 Filmes"), ("series", "📺 Séries"),
            ("clouds", "☁ Nuvens"), ("fav", "★ Favoritos"),
        ]:
            b = QPushButton(flabel)
            b.setObjectName("PillFilterBtn")
            b.setCheckable(True)
            b.clicked.connect(lambda checked, fk=fkey: self.set_vod_filter(fk))
            self.vod_filter_btns[fkey] = b
            vod_bar.addWidget(b)
        self.vod_filter_btns["all"].setChecked(True)

        vod_bar.addStretch()
        self.vod_search_input = QLineEdit()
        self.vod_search_input.setObjectName("SearchBox")
        self.vod_search_input.setPlaceholderText("Filtrar filmes e séries...")
        self.vod_search_input.setFixedWidth(220)
        self.vod_search_input.textChanged.connect(self.rebuild_vod_catalog)
        vod_bar.addWidget(self.vod_search_input)
        vod_layout.addLayout(vod_bar)

        vod_scroll = QScrollArea()
        vod_scroll.setWidgetResizable(True)
        vod_scroll.setFrameShape(QFrame.Shape.NoFrame)
        vod_scroll.setObjectName("CardScroll")
        self.vod_grid_container = QWidget()
        self.vod_grid_container.setObjectName("CardContainer")
        self.vod_grid = QGridLayout(self.vod_grid_container)
        self.vod_grid.setContentsMargins(0, 4, 4, 4)
        self.vod_grid.setSpacing(12)
        vod_scroll.setWidget(self.vod_grid_container)
        vod_layout.addWidget(vod_scroll, stretch=1)
        self.pages["vod"] = self.content_stack.addWidget(vod_page)

        # 4. DETALHES VOD
        self.vod_detail_page = self.build_vod_detail_page()
        self.pages["vod_detail"] = self.content_stack.addWidget(self.vod_detail_page)

        # 5. NUVENS DE FILMES E SÉRIES (estilo UniCine)
        nuvens_page = QWidget()
        n_layout = QHBoxLayout(nuvens_page)
        n_layout.setContentsMargins(0, 4, 4, 0)
        n_layout.setSpacing(10)

        self.clouds_list = QListWidget()
        self.clouds_list.setObjectName("GlassList")
        self.clouds_list.setFixedWidth(240)
        self.clouds_list.currentItemChanged.connect(self.on_cloud_selected)
        n_layout.addWidget(self.clouds_list)

        n_right = QVBoxLayout()
        n_right.setSpacing(8)

        cloud_bar = QHBoxLayout()
        cloud_bar.setSpacing(8)
        btn_add_cloud = QPushButton("＋ Adicionar Nuvem")
        btn_add_cloud.setObjectName("GoldBtn")
        btn_add_cloud.clicked.connect(self.add_cloud)
        btn_edit_cloud = QPushButton("✎ Editar")
        btn_edit_cloud.setObjectName("ActionBtn")
        btn_edit_cloud.clicked.connect(self.edit_cloud)
        btn_remove_cloud = QPushButton("🗑 Remover")
        btn_remove_cloud.setObjectName("ActionBtn")
        btn_remove_cloud.clicked.connect(self.remove_cloud)
        btn_reload_clouds = QPushButton("🔄 Recarregar")
        btn_reload_clouds.setObjectName("ActionBtn")
        btn_reload_clouds.clicked.connect(self.load_all_sources)
        for b in (btn_add_cloud, btn_edit_cloud, btn_remove_cloud, btn_reload_clouds):
            cloud_bar.addWidget(b)
        cloud_bar.addStretch()
        n_right.addLayout(cloud_bar)

        self.cloud_search = QLineEdit()
        self.cloud_search.setObjectName("SearchBox")
        self.cloud_search.setPlaceholderText("Buscar filmes e séries nas nuvens...")
        self.cloud_search.textChanged.connect(self.rebuild_cloud_catalog)
        n_right.addWidget(self.cloud_search)

        cloud_scroll = QScrollArea()
        cloud_scroll.setWidgetResizable(True)
        cloud_scroll.setFrameShape(QFrame.Shape.NoFrame)
        cloud_scroll.setObjectName("CardScroll")
        self.cloud_grid_container = QWidget()
        self.cloud_grid_container.setObjectName("CardContainer")
        self.cloud_grid = QGridLayout(self.cloud_grid_container)
        self.cloud_grid.setContentsMargins(0, 4, 4, 4)
        self.cloud_grid.setSpacing(12)
        cloud_scroll.setWidget(self.cloud_grid_container)
        n_right.addWidget(cloud_scroll, stretch=1)

        n_layout.addLayout(n_right, stretch=1)
        self.pages["nuvens"] = self.content_stack.addWidget(nuvens_page)

        # 6. ESPORTES & AGENDA (inspirado em MatchSchedule / MatchCategory / MatchDetail)
        sports_page = QWidget()
        sp_layout = QVBoxLayout(sports_page)
        sp_layout.setContentsMargins(0, 4, 4, 0)
        sp_layout.setSpacing(10)

        sp_bar = QHBoxLayout()
        sp_bar.setSpacing(8)
        self.sports_filter_btns = {}
        for skey, slabel in [
            ("all", "🏆 Todos Esportes"),
            ("futebol", "⚽ Futebol"),
            ("lutas", "🥊 Lutas / UFC"),
            ("motor", "🏎 Motor / Corridas"),
            ("outros", "🏀 Outras Modalidades"),
        ]:
            b = QPushButton(slabel)
            b.setObjectName("PillFilterBtn")
            b.setCheckable(True)
            b.clicked.connect(lambda checked, sk=skey: self.set_sports_filter(sk))
            self.sports_filter_btns[skey] = b
            sp_bar.addWidget(b)
        self.sports_filter_btns["all"].setChecked(True)
        sp_bar.addStretch()
        sp_layout.addLayout(sp_bar)

        self.sports_list = QListWidget()
        self.sports_list.setObjectName("ChannelGlassList")
        self.sports_list.setIconSize(QSize(40, 28))
        self.sports_list.itemClicked.connect(self.play_list_item)
        self.sports_list.itemDoubleClicked.connect(self.play_list_item_fullscreen)
        self.sports_list.itemActivated.connect(self.play_list_item)
        sp_layout.addWidget(self.sports_list, stretch=1)
        self.pages["esportes"] = self.content_stack.addWidget(sports_page)

        # 6. GRADES DE PÔSTERES (FILMES, SÉRIES, KIDS, ANIME, EXPLORAR)
        self.grid_containers = {}
        for sec in ("filmes", "series", "kids", "anime", "explorar"):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setObjectName("CardScroll")
            container = QWidget()
            container.setObjectName("CardContainer")
            grid = QGridLayout(container)
            grid.setContentsMargins(0, 4, 4, 4)
            grid.setSpacing(12)
            scroll.setWidget(container)
            self.grid_containers[sec] = (container, grid)
            self.pages[sec] = self.content_stack.addWidget(scroll)

        # 7. BUSCA GLOBAL
        search_page = QWidget()
        s_layout = QVBoxLayout(search_page)
        s_layout.setContentsMargins(0, 4, 4, 0)
        s_layout.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("SearchBox")
        self.search_input.setPlaceholderText("Buscar canais ao vivo, filmes, séries, esportes ou categorias...")
        self.search_input.setFixedHeight(42)
        self.search_input.textChanged.connect(self.refresh_search_results)

        self.search_results_list = QListWidget()
        self.search_results_list.setObjectName("ChannelGlassList")
        self.search_results_list.setIconSize(QSize(40, 28))
        self.search_results_list.itemClicked.connect(self.on_search_item_clicked)
        self.search_results_list.itemDoubleClicked.connect(self.play_list_item_fullscreen)
        self.search_results_list.itemActivated.connect(self.on_search_item_clicked)

        s_layout.addWidget(self.search_input)
        s_layout.addWidget(self.search_results_list, stretch=1)
        self.pages["search"] = self.content_stack.addWidget(search_page)

        # 8. HISTÓRICO
        hist_page = QWidget()
        h_layout = QVBoxLayout(hist_page)
        h_layout.setContentsMargins(0, 4, 4, 0)
        h_header = QHBoxLayout()
        h_title = QLabel("🕒 Histórico de Reprodução")
        h_title.setFont(QFont("Ubuntu", 14, QFont.Weight.Bold))
        btn_clear_h = QPushButton("Limpar Histórico")
        btn_clear_h.setObjectName("ActionBtn")
        btn_clear_h.clicked.connect(self.clear_history)
        h_header.addWidget(h_title)
        h_header.addStretch()
        h_header.addWidget(btn_clear_h)

        self.history_list = QListWidget()
        self.history_list.setObjectName("ChannelGlassList")
        self.history_list.setIconSize(QSize(40, 28))
        self.history_list.itemClicked.connect(self.play_list_item)
        self.history_list.itemDoubleClicked.connect(self.play_list_item_fullscreen)
        self.history_list.itemActivated.connect(self.play_list_item)

        h_layout.addLayout(h_header)
        h_layout.addWidget(self.history_list, stretch=1)
        self.pages["history"] = self.content_stack.addWidget(hist_page)

        # 9. CENTRAL DO USUÁRIO & AJUSTES DO PLAYER (UserCenter + PlaySetting + RegardUs)
        settings_scroll = QScrollArea()
        settings_scroll.setWidgetResizable(True)
        settings_scroll.setFrameShape(QFrame.Shape.NoFrame)
        settings_scroll.setObjectName("CardScroll")

        settings_card = QFrame()
        settings_card.setObjectName("SettingsCard")
        form = QFormLayout(settings_card)
        form.setContentsMargins(22, 20, 22, 20)
        form.setSpacing(12)

        self.user_stats_lbl = QLabel("")
        self.user_stats_lbl.setStyleSheet("color: #f0d7aa; font-weight: 600;")
        form.addRow("Central do Usuário:", self.user_stats_lbl)

        self.chk_hide_offline = QCheckBox("Ocultar automaticamente canais sem sinal (Offline)")
        self.chk_hide_offline.setChecked(self.config.get("hide_offline", True))
        self.chk_hide_offline.toggled.connect(self.on_toggle_hide_offline)

        self.aspect_combo = QComboBox()
        self.aspect_combo.addItems(["Manter Proporção (16:9)", "Preencher Tela (Expandir)", "Esticar (Ignorar Proporção)"])
        aspect_map = {"KeepAspectRatio": 0, "KeepAspectRatioByExpanding": 1, "IgnoreAspectRatio": 2}
        self.aspect_combo.setCurrentIndex(aspect_map.get(self.config.get("aspect_ratio"), 0))
        self.aspect_combo.currentIndexChanged.connect(self.save_settings)

        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(5, 30)
        self.timeout_spin.setSuffix(" segundos")
        self.timeout_spin.setValue(int(self.config.get("connect_timeout_sec", 12)))
        self.timeout_spin.valueChanged.connect(self.save_settings)

        sources_box = QWidget()
        sources_v = QVBoxLayout(sources_box)
        sources_v.setContentsMargins(0, 0, 0, 0)
        sources_v.setSpacing(6)
        self.source_checkboxes = {}
        for src in BUILTIN_SOURCES:
            cb = QCheckBox(src["name"])
            cb.setChecked(self.config["enabled_sources"].get(src["id"], src["enabled"]))
            self.source_checkboxes[src["id"]] = cb
            sources_v.addWidget(cb)

        self.playlist_input = QLineEdit(self.config.get("custom_playlist_url", ""))
        self.playlist_input.setObjectName("SearchBox")
        self.playlist_input.setPlaceholderText("Cole aqui a URL ou caminho de um arquivo .m3u / .m3u8 próprio")

        self.tmdb_input = QLineEdit(self.config.get("tmdb_api_key", ""))
        self.tmdb_input.setObjectName("SearchBox")
        self.tmdb_input.setPlaceholderText("Opcional — sem chave o app usa busca gratuita automática")

        cloud_settings_box = QWidget()
        cloud_settings_v = QVBoxLayout(cloud_settings_box)
        cloud_settings_v.setContentsMargins(0, 0, 0, 0)
        cloud_settings_v.setSpacing(6)
        self.cloud_settings_list = QListWidget()
        self.cloud_settings_list.setObjectName("GlassList")
        self.cloud_settings_list.setMaximumHeight(150)
        self.cloud_settings_list.itemChanged.connect(self.on_cloud_item_changed)
        cloud_settings_v.addWidget(self.cloud_settings_list)

        cloud_settings_btn_row = QHBoxLayout()
        btn_c_add = QPushButton("＋ Adicionar")
        btn_c_add.setObjectName("GoldBtn")
        btn_c_add.clicked.connect(self.add_cloud)
        btn_c_edit = QPushButton("✎ Editar")
        btn_c_edit.setObjectName("ActionBtn")
        btn_c_edit.clicked.connect(self.edit_cloud)
        btn_c_remove = QPushButton("🗑 Remover")
        btn_c_remove.setObjectName("ActionBtn")
        btn_c_remove.clicked.connect(self.remove_cloud)
        for b in (btn_c_add, btn_c_edit, btn_c_remove):
            cloud_settings_btn_row.addWidget(b)
        cloud_settings_btn_row.addStretch()
        cloud_settings_v.addLayout(cloud_settings_btn_row)

        btn_row = QHBoxLayout()
        btn_open_file = QPushButton("📂 Abrir .M3U Local")
        btn_open_file.setObjectName("ActionBtn")
        btn_open_file.clicked.connect(self.prompt_m3u_file)

        btn_save_list = QPushButton("💾 Salvar e Recarregar Fontes")
        btn_save_list.setObjectName("GoldBtn")
        btn_save_list.clicked.connect(self.save_and_reload_sources)

        btn_recheck = QPushButton("🔄 Testar Sinais")
        btn_recheck.setObjectName("ActionBtn")
        btn_recheck.clicked.connect(self.start_signal_check)

        btn_clear_cache = QPushButton("🧹 Limpar Cache")
        btn_clear_cache.setObjectName("ActionBtn")
        btn_clear_cache.clicked.connect(self.clear_disk_cache)

        btn_about = QPushButton("ℹ Sobre")
        btn_about.setObjectName("ActionBtn")
        btn_about.clicked.connect(self.show_about_dialog)

        for b in (btn_open_file, btn_save_list, btn_recheck, btn_clear_cache, btn_about):
            btn_row.addWidget(b)
        btn_row.addStretch()

        form.addRow("Filtro de Conexão:", self.chk_hide_offline)
        form.addRow("Proporção do Vídeo:", self.aspect_combo)
        form.addRow("Timeout de Conexão:", self.timeout_spin)
        form.addRow("Fontes Públicas Ativas:", sources_box)
        form.addRow("Sua Lista M3U Extra:", self.playlist_input)
        form.addRow("Chave API TMDB:", self.tmdb_input)
        form.addRow("Nuvens de Filmes e Séries:", cloud_settings_box)
        form.addRow("", btn_row)

        settings_scroll.setWidget(settings_card)
        self.pages["settings"] = self.content_stack.addWidget(settings_scroll)

        # --- PAINEL DO PLAYER (JANELA MENOR EM TODAS AS ABAS + TELA CHEIA) ---
        self.mini_player_panel = QFrame()
        self.mini_player_panel.setObjectName("MiniPlayerPanel")
        self.mini_player_panel.setMinimumWidth(340)
        mp_layout = QVBoxLayout(self.mini_player_panel)
        mp_layout.setContentsMargins(10, 10, 10, 10)
        mp_layout.setSpacing(8)

        mp_top = QHBoxLayout()
        self.now_playing = QLabel("Selecione um canal, filme ou série")
        self.now_playing.setObjectName("NowPlaying")

        self.btn_drawer = QPushButton("☰")
        self.btn_drawer.setObjectName("SmallBtn")
        self.btn_drawer.setToolTip("Lista rápida de canais")
        self.btn_drawer.setFixedSize(34, 30)
        self.btn_drawer.clicked.connect(self.toggle_player_drawer)

        self.btn_fs_top = QPushButton("⛶ Tela Cheia")
        self.btn_fs_top.setObjectName("GoldBtn")
        self.btn_fs_top.clicked.connect(self.toggle_fullscreen)

        mp_top.addWidget(self.now_playing, stretch=1)
        mp_top.addWidget(self.btn_drawer)
        mp_top.addWidget(self.btn_fs_top)
        mp_layout.addLayout(mp_top)

        video_row = QHBoxLayout()
        video_row.setContentsMargins(0, 0, 0, 0)
        video_row.setSpacing(6)

        self.video_frame = QFrame()
        self.video_frame.setObjectName("VideoFrame")
        vf_layout = QVBoxLayout(self.video_frame)
        vf_layout.setContentsMargins(0, 0, 0, 0)

        self.video_stack = QStackedWidget()

        self.video_idle_screen = QWidget()
        self.video_idle_screen.setObjectName("VideoIdleScreen")
        idle_v = QVBoxLayout(self.video_idle_screen)
        idle_v.setAlignment(Qt.AlignmentFlag.AlignCenter)
        idle_v.setSpacing(10)
        idle_icon = QLabel("▶")
        idle_icon.setObjectName("IdlePlayIcon")
        idle_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        idle_icon.setFixedSize(64, 64)
        idle_title = QLabel("LinuxCine Brasil")
        idle_title.setFont(QFont("Ubuntu", 15, QFont.Weight.Bold))
        idle_title.setStyleSheet("color: #f0d7aa;")
        idle_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        idle_sub = QLabel("Clique em qualquer canal, filme ou série\npara iniciar a transmissão aqui")
        idle_sub.setStyleSheet("color: #bba9ab; font-size: 12px;")
        idle_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        idle_v.addWidget(idle_icon, alignment=Qt.AlignmentFlag.AlignCenter)
        idle_v.addWidget(idle_title)
        idle_v.addWidget(idle_sub)

        self.video_widget = VideoDisplay()
        self.video_widget.setMinimumHeight(210)
        self.video_widget.toggle_fullscreen_requested.connect(self.toggle_fullscreen)
        self.video_widget.exit_fullscreen_requested.connect(self.exit_fullscreen)
        self.player.setVideoOutput(self.video_widget)

        self.video_stack.addWidget(self.video_idle_screen)
        self.video_stack.addWidget(self.video_widget)
        self.video_stack.setCurrentIndex(0)
        vf_layout.addWidget(self.video_stack)

        self.player_drawer = QListWidget()
        self.player_drawer.setObjectName("PlayerDrawer")
        self.player_drawer.setFixedWidth(240)
        self.player_drawer.setVisible(False)
        self.player_drawer.itemClicked.connect(self.play_list_item)
        self.player_drawer.itemActivated.connect(self.play_list_item)

        video_row.addWidget(self.video_frame, stretch=1)
        video_row.addWidget(self.player_drawer)
        mp_layout.addLayout(video_row, stretch=1)

        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(6)

        btn_prev = QPushButton("⏮")
        btn_prev.setObjectName("SmallBtn")
        btn_prev.setToolTip("Canal anterior (PageDown)")
        btn_prev.clicked.connect(lambda: self.step_channel(-1))

        self.btn_play = QPushButton("▶")
        self.btn_play.setObjectName("SmallBtn")
        self.btn_play.setToolTip("Pausar / Reproduzir (Espaço)")
        self.btn_play.clicked.connect(self.toggle_play)

        btn_next = QPushButton("⏭")
        btn_next.setObjectName("SmallBtn")
        btn_next.setToolTip("Próximo canal (PageUp)")
        btn_next.clicked.connect(lambda: self.step_channel(1))

        btn_rec = QPushButton("↻")
        btn_rec.setObjectName("SmallBtn")
        btn_rec.setToolTip("Reconectar sinal (R)")
        btn_rec.clicked.connect(self.manual_reconnect)

        self.btn_mute = QPushButton("🔊")
        self.btn_mute.setObjectName("SmallBtn")
        self.btn_mute.setToolTip("Mudo (M)")
        self.btn_mute.clicked.connect(self.toggle_mute)

        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(self.config.get("volume", 80))
        self.volume_slider.valueChanged.connect(self.on_volume_changed)

        self.btn_fs_bottom = QPushButton("⛶")
        self.btn_fs_bottom.setObjectName("SmallBtn")
        self.btn_fs_bottom.setToolTip("Tela Cheia (F)")
        self.btn_fs_bottom.clicked.connect(self.toggle_fullscreen)

        for w in (btn_prev, self.btn_play, btn_next, btn_rec, self.btn_mute):
            w.setFixedSize(36, 32)
            ctrl_row.addWidget(w)
        ctrl_row.addWidget(self.volume_slider, stretch=1)
        self.btn_fs_bottom.setFixedSize(36, 32)
        ctrl_row.addWidget(self.btn_fs_bottom)
        mp_layout.addLayout(ctrl_row)

        self.mini_hint_label = QLabel("F: Tela Cheia • ESC: Voltar • PgUp/PgDn: Zapping • R: Reconectar • M: Mudo")
        self.mini_hint_label.setObjectName("HintLabel")
        self.mini_hint_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mp_layout.addWidget(self.mini_hint_label)

        self.main_splitter.addWidget(self.content_stack)
        self.main_splitter.addWidget(self.mini_player_panel)
        self.main_splitter.setStretchFactor(0, 3)
        self.main_splitter.setStretchFactor(1, 1)
        self.main_splitter.setSizes([900, 410])

        self.shell_layout.addWidget(self.main_splitter, stretch=1)

        # Atalhos estilo TV / Leanback
        for key, slot in [
            ("F", self.toggle_fullscreen),
            ("M", self.toggle_mute),
            ("R", self.manual_reconnect),
            ("Escape", self.exit_fullscreen),
            ("PgUp", lambda: self.step_channel(1)),
            ("PgDown", lambda: self.step_channel(-1)),
        ]:
            act = QAction(self)
            act.setShortcut(QKeySequence(key))
            act.triggered.connect(slot)
            self.addAction(act)

        self.switch_menu("tv")

    def build_vod_detail_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setObjectName("CardScroll")

        container = QWidget()
        container.setObjectName("VodDetailCard")
        root = QVBoxLayout(container)
        root.setContentsMargins(18, 16, 18, 18)
        root.setSpacing(14)

        top_bar = QHBoxLayout()
        btn_back = QPushButton("← Voltar ao Catálogo")
        btn_back.setObjectName("ActionBtn")
        btn_back.clicked.connect(self.close_vod_detail)
        top_bar.addWidget(btn_back)
        top_bar.addStretch()
        self.vod_detail_status = QLabel("")
        self.vod_detail_status.setObjectName("StatusPill")
        top_bar.addWidget(self.vod_detail_status)
        root.addLayout(top_bar)

        body = QHBoxLayout()
        body.setSpacing(20)

        self.vod_poster_label = QLabel("▶")
        self.vod_poster_label.setObjectName("VodPosterBox")
        self.vod_poster_label.setFixedSize(210, 305)
        self.vod_poster_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body.addWidget(self.vod_poster_label, alignment=Qt.AlignmentFlag.AlignTop)

        info_col = QVBoxLayout()
        info_col.setSpacing(10)

        self.vod_title_lbl = QLabel("Título")
        self.vod_title_lbl.setFont(QFont("Ubuntu", 20, QFont.Weight.Bold))
        self.vod_title_lbl.setWordWrap(True)
        info_col.addWidget(self.vod_title_lbl)

        self.vod_badges_lbl = QLabel("")
        self.vod_badges_lbl.setObjectName("VodBadges")
        self.vod_badges_lbl.setWordWrap(True)
        info_col.addWidget(self.vod_badges_lbl)

        self.vod_extra_lbl = QLabel("")
        self.vod_extra_lbl.setStyleSheet("color: #d7c7c9; font-size: 13px;")
        self.vod_extra_lbl.setWordWrap(True)
        info_col.addWidget(self.vod_extra_lbl)

        sin_header = QLabel("Sinopse")
        sin_header.setFont(QFont("Ubuntu", 12, QFont.Weight.Bold))
        sin_header.setStyleSheet("color: #f0d7aa; margin-top: 4px;")
        info_col.addWidget(sin_header)

        self.vod_synopsis_lbl = QLabel("Carregando informações...")
        self.vod_synopsis_lbl.setWordWrap(True)
        self.vod_synopsis_lbl.setStyleSheet("color: #f3ecec; font-size: 14px;")
        info_col.addWidget(self.vod_synopsis_lbl)

        act_row = QHBoxLayout()
        act_row.setSpacing(10)

        self.btn_vod_play_fs = QPushButton("▶ Assistir em Tela Cheia")
        self.btn_vod_play_fs.setObjectName("GoldBtn")
        self.btn_vod_play_fs.setFixedHeight(40)
        self.btn_vod_play_fs.clicked.connect(lambda: self.play_current_vod(fullscreen=True))

        self.btn_vod_play_mini = QPushButton("📺 Assistir na Janela Menor")
        self.btn_vod_play_mini.setObjectName("ActionBtn")
        self.btn_vod_play_mini.setFixedHeight(40)
        self.btn_vod_play_mini.clicked.connect(lambda: self.play_current_vod(fullscreen=False))

        self.btn_vod_fav = QPushButton("☆ Favoritar")
        self.btn_vod_fav.setObjectName("ActionBtn")
        self.btn_vod_fav.setFixedHeight(40)
        self.btn_vod_fav.clicked.connect(self.toggle_current_vod_favorite)

        act_row.addWidget(self.btn_vod_play_fs)
        act_row.addWidget(self.btn_vod_play_mini)
        act_row.addWidget(self.btn_vod_fav)
        act_row.addStretch()
        info_col.addLayout(act_row)
        info_col.addStretch()

        body.addLayout(info_col, stretch=1)
        root.addLayout(body)

        self.vod_episodes_title = QLabel("Episódios / Relacionados")
        self.vod_episodes_title.setFont(QFont("Ubuntu", 13, QFont.Weight.Bold))
        self.vod_episodes_title.setStyleSheet("color: #f0d7aa;")
        root.addWidget(self.vod_episodes_title)

        self.vod_episodes_list = QListWidget()
        self.vod_episodes_list.setObjectName("ChannelGlassList")
        self.vod_episodes_list.setMinimumHeight(170)
        self.vod_episodes_list.itemClicked.connect(self.on_episode_clicked)
        self.vod_episodes_list.itemDoubleClicked.connect(self.play_list_item_fullscreen)
        root.addWidget(self.vod_episodes_list)

        scroll.setWidget(container)
        return scroll

    def make_circle_btn(self, text: str, tooltip: str, callback) -> QPushButton:
        btn = QPushButton(text)
        btn.setObjectName("CircleUtilBtn")
        btn.setToolTip(tooltip)
        btn.setFixedSize(34, 34)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(callback)
        return btn

    def apply_theme(self):
        self.setStyleSheet("""
            QMainWindow, #HomeShell {
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:1,
                    stop:0 #4d1219, stop:0.45 #6e1c25, stop:1 #3b0d13
                );
                color: #f5eff0;
                font-family: 'Ubuntu', 'Noto Sans', sans-serif;
                font-size: 13px;
            }
            QSplitter::handle { background-color: rgba(255, 255, 255, 0.08); border-radius: 2px; }
            #BrandIcon {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #f5f5f5, stop:1 #dcdcdc);
                color: #7c1824;
                border-radius: 9px;
                font-size: 16px;
                font-weight: bold;
            }
            #BrandName { color: #f4ecec; letter-spacing: 0.4px; }
            #NetOkBadge {
                color: #9ff0b8;
                background-color: rgba(25, 110, 55, 0.35);
                border: 1px solid rgba(159, 240, 184, 0.35);
                border-radius: 10px;
                padding: 2px 10px;
                font-size: 11px;
                font-weight: 600;
            }
            #NetOffBadge {
                color: #ffb3b3;
                background-color: rgba(160, 20, 20, 0.55);
                border: 1px solid rgba(255, 140, 140, 0.5);
                border-radius: 10px;
                padding: 2px 10px;
                font-size: 11px;
                font-weight: 600;
            }
            #ClockLabel { color: #f4ecec; padding-left: 4px; }
            #CircleUtilBtn {
                background-color: rgba(255, 255, 255, 0.14);
                border: 1px solid rgba(255, 255, 255, 0.18);
                border-radius: 17px;
                color: #ffffff;
                font-size: 13px;
            }
            #CircleUtilBtn:hover { background-color: rgba(255, 255, 255, 0.25); border-color: #e2c086; }
            #NavTabBtn {
                background: transparent;
                border: 1.8px solid transparent;
                border-radius: 18px;
                padding: 4px 12px;
                color: rgba(255, 240, 240, 0.85);
                font-size: 13px;
                font-weight: 600;
                letter-spacing: 0.4px;
            }
            #NavTabBtn:hover { color: #ffffff; background-color: rgba(255, 255, 255, 0.10); }
            #NavTabBtn:checked {
                color: #ffffff;
                background-color: rgba(255, 255, 255, 0.13);
                border: 1.8px solid #e2c086;
                font-weight: 700;
            }
            #PillFilterBtn {
                background-color: rgba(0, 0, 0, 0.28);
                border: 1px solid rgba(255, 255, 255, 0.16);
                border-radius: 15px;
                padding: 5px 13px;
                color: #ebdada;
                font-weight: 600;
            }
            #PillFilterBtn:checked { background-color: #e2c086; color: #2b0a0e; border-color: #f2d8a7; }
            #StatusPill {
                color: #f0d7aa;
                background-color: rgba(0, 0, 0, 0.24);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 12px;
                padding: 4px 12px;
                font-size: 12px;
            }
            QProgressBar { background-color: rgba(0, 0, 0, 0.25); border: none; border-radius: 1px; }
            QProgressBar::chunk { background-color: #e2c086; }
            #CardScroll, #CardContainer { background: transparent; }
            #GlassList, #ChannelGlassList, #SettingsCard, #VodDetailCard {
                background-color: rgba(18, 6, 9, 0.56);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 12px;
                padding: 8px;
            }
            #MiniPlayerPanel {
                background-color: rgba(14, 5, 7, 0.90);
                border: 1px solid rgba(226, 192, 134, 0.28);
                border-radius: 12px;
            }
            #VideoFrame { background-color: #050203; border-radius: 8px; border: 1px solid rgba(255, 255, 255, 0.10); }
            #VideoIdleScreen {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #18070a, stop:1 #090305);
                border-radius: 8px;
            }
            #IdlePlayIcon {
                background-color: rgba(226, 192, 134, 0.16);
                border: 2px solid #e2c086;
                border-radius: 32px;
                color: #e2c086;
                font-size: 26px;
                padding-left: 4px;
            }
            #VodPosterBox {
                background-color: rgba(0, 0, 0, 0.45);
                border: 1.5px solid rgba(226, 192, 134, 0.45);
                border-radius: 10px;
                font-size: 32px;
                color: rgba(255, 255, 255, 0.35);
            }
            #VodBadges { color: #f3d499; font-weight: 700; font-size: 13px; }
            #GlassList::item { padding: 9px 12px; border-radius: 8px; margin-bottom: 3px; color: #e4d4d6; font-weight: 600; }
            #GlassList::item:selected { background-color: rgba(226, 192, 134, 0.25); border: 1px solid #e2c086; color: #ffffff; }
            #ChannelGlassList::item {
                background-color: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
                padding: 9px 12px;
                margin-bottom: 5px;
                color: #ffffff;
                font-size: 13px;
            }
            #ChannelGlassList::item:hover { background-color: rgba(255, 255, 255, 0.14); border-color: rgba(226, 192, 134, 0.6); }
            #ChannelGlassList::item:selected { background-color: rgba(226, 192, 134, 0.22); border: 1.5px solid #e2c086; }
            #PlayerDrawer { background-color: #12080a; border: 1px solid rgba(255, 255, 255, 0.12); border-radius: 8px; padding: 4px; }
            #PlayerDrawer::item { padding: 8px; border-radius: 6px; margin-bottom: 3px; color: #eeeeee; }
            #PlayerDrawer::item:selected { background-color: rgba(226, 192, 134, 0.28); border: 1px solid #e2c086; }
            #SearchBox, QComboBox, QSpinBox {
                background-color: rgba(15, 5, 8, 0.65);
                border: 1px solid rgba(255, 255, 255, 0.22);
                border-radius: 10px;
                padding: 7px 12px;
                color: #ffffff;
                font-size: 13px;
            }
            #SearchBox:focus { border: 1.5px solid #e2c086; }
            #ActionBtn, #SmallBtn {
                background-color: rgba(255, 255, 255, 0.13);
                border: 1px solid rgba(255, 255, 255, 0.2);
                border-radius: 8px;
                padding: 6px 12px;
                color: #ffffff;
                font-weight: 600;
            }
            #SmallBtn { padding: 2px; font-size: 14px; }
            #ActionBtn:hover, #SmallBtn:hover { background-color: rgba(255, 255, 255, 0.24); border-color: #e2c086; }
            #ActionBtn:checked { background-color: rgba(226, 192, 134, 0.25); border-color: #e2c086; color: #f6e0b5; }
            #GoldBtn {
                background-color: #e2c086;
                border: 1px solid #f2d8a7;
                border-radius: 8px;
                padding: 6px 14px;
                color: #2b0a0e;
                font-weight: 700;
            }
            #GoldBtn:hover { background-color: #f0d29c; }
            #NowPlaying { color: #ffffff; font-weight: 700; font-size: 13px; }
            #HintLabel { color: rgba(240, 215, 170, 0.72); font-size: 11px; }
            QCheckBox { color: #f5eff0; font-size: 13px; spacing: 8px; }
        """)

    # --- RELÓGIO E MONITOR DE REDE (NetworkConnection) ---
    def start_clock(self):
        self.update_clock()
        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self.update_clock)
        self.clock_timer.start(1000)

    def update_clock(self):
        self.clock_label.setText(datetime.now().strftime("%H:%M"))

    def start_network_monitor(self):
        self.net_timer = QTimer(self)
        self.net_timer.timeout.connect(self.probe_network_async)
        self.net_timer.start(15000)
        self.probe_network_async()

    def probe_network_async(self):
        def check():
            ok = False
            for host in (("1.1.1.1", 53), ("8.8.8.8", 53)):
                try:
                    with socket.create_connection(host, timeout=2.5):
                        ok = True
                        break
                except OSError:
                    pass
            if not self.closing:
                self.bridge.network_status.emit(ok)

        threading.Thread(target=check, daemon=True, name="net-probe").start()

    def on_network_status_changed(self, is_online: bool):
        was_offline = not self.network_online
        self.network_online = is_online
        if is_online:
            self.net_badge.setText("● Rede OK")
            self.net_badge.setObjectName("NetOkBadge")
            if was_offline and self.current_channel:
                self.manual_reconnect()
        else:
            self.net_badge.setText("● Sem Rede")
            self.net_badge.setObjectName("NetOffBadge")
        self.net_badge.style().unpolish(self.net_badge)
        self.net_badge.style().polish(self.net_badge)

    # --- NAVEGAÇÃO ---
    def switch_menu(self, key: str):
        if self.is_video_fullscreen:
            self.exit_fullscreen()
        self.current_menu_key = key
        for k, btn in self.nav_buttons.items():
            btn.setChecked(k == key)
        if key in self.pages:
            self.content_stack.setCurrentIndex(self.pages[key])
        if key == "tv" and not self.mini_player_panel.isVisible():
            self.mini_player_panel.setVisible(True)
            self.btn_toggle_mini.setChecked(True)

    def open_utility_page(self, page_key: str):
        if self.is_video_fullscreen:
            self.exit_fullscreen()
        self.current_menu_key = page_key
        for btn in self.nav_buttons.values():
            btn.setChecked(False)
        self.content_stack.setCurrentIndex(self.pages[page_key])
        if page_key == "search":
            self.search_input.setFocus()
            self.refresh_search_results()
        elif page_key == "settings":
            self.refresh_user_center_stats()

    def toggle_mini_player(self):
        if self.is_video_fullscreen:
            self.exit_fullscreen()
            return
        vis = not self.mini_player_panel.isVisible()
        self.mini_player_panel.setVisible(vis)
        self.btn_toggle_mini.setChecked(vis)

    def open_filter_menu(self):
        url, ok = QInputDialog.getText(
            self,
            "Adicionar Lista M3U Própria",
            "Cole a URL ou caminho local de uma lista .m3u / .m3u8 (será somada às fontes ativas):",
            text=self.config.get("custom_playlist_url", "")
        )
        if ok:
            self.playlist_input.setText(url.strip())
            self.save_and_reload_sources()

    def show_signal_notification(self):
        msg = QMessageBox(self)
        msg.setWindowTitle("Status de Fontes e Sinais")
        msg.setText(self.last_check_summary)
        retest_btn = msg.addButton("Testar Sinais Agora", QMessageBox.ButtonRole.ActionRole)
        reload_btn = msg.addButton("Recarregar Fontes", QMessageBox.ButtonRole.ActionRole)
        msg.addButton("Fechar", QMessageBox.ButtonRole.AcceptRole)
        msg.exec()
        if msg.clickedButton() == retest_btn:
            self.start_signal_check()
        elif msg.clickedButton() == reload_btn:
            self.load_all_sources()

    def show_guide_dialog(self):
        QMessageBox.information(
            self,
            "Guia Rápido — LinuxCine",
            "Atalhos e Recursos do LinuxCine Brasil:\n\n"
            "• Clique simples em um canal: abre na janela menor lateral\n"
            "• Duplo clique no canal ou no vídeo: abre em Tela Cheia\n"
            "• Tecla F: alterna Tela Cheia em qualquer aba\n"
            "• Tecla ESC: sai da Tela Cheia\n"
            "• PageUp / PageDown: zapping (próximo / anterior)\n"
            "• Tecla R: reconecta o sinal atual\n"
            "• Tecla M: ativa ou desativa mudo\n"
            "• Ícone ⛛ ou 👤: adicione sua própria lista .m3u / .m3u8\n"
            "• Ícone ☁ ou aba ☁ NUVENS: gerencie nuvens de filmes e séries"
        )

    def show_about_dialog(self):
        QMessageBox.information(
            self,
            "Sobre o LinuxCine Brasil",
            f"LinuxCine Brasil v{APP_VERSION}\n\n"
            "Player nativo para Linux (Wayland e X11) em Python + PySide6 + FFmpeg.\n"
            "Mesmos recursos do LinuxTV, com nuvens de filmes e séries estilo UniCine.\n\n"
            "Recursos: TV Ao Vivo, VOD com Sinopses, Nuvens de Filmes e Séries,\n"
            "Esportes, Mini-Player, Tela Cheia, Histórico, Favoritos,\n"
            "Monitor de Rede e suporte a listas M3U/M3U8/JSON/TXT."
        )

    def refresh_user_center_stats(self):
        cache_bytes = 0
        for d in (CACHE_DIR, META_DIR):
            for root_dir, _, files in os.walk(d):
                for fn in files:
                    try:
                        cache_bytes += os.path.getsize(os.path.join(root_dir, fn))
                    except OSError:
                        pass
        cache_mb = cache_bytes / (1024 * 1024)
        cloud_total = sum(1 for i in self.all_items if i.get("cloud_id"))
        self.user_stats_lbl.setText(
            f"Itens carregados: {len(self.all_items)}  •  Nuvens: {len(self.clouds)} "
            f"({cloud_total} títulos)  •  Favoritos: {len(self.favorites)}  •  "
            f"Histórico: {len(self.history)}  •  Cache local: {cache_mb:.1f} MB"
        )

    def clear_disk_cache(self):
        for d in (CACHE_DIR, META_DIR):
            shutil.rmtree(d, ignore_errors=True)
            os.makedirs(d, exist_ok=True)
        if os.path.isfile(PLAYLIST_CACHE_FILE):
            try:
                os.remove(PLAYLIST_CACHE_FILE)
            except OSError:
                pass
        self.pixmap_cache.clear()
        self.refresh_user_center_stats()
        QMessageBox.information(self, "Cache Limpo", "Cache de capas, sinopses e listas removido com sucesso.")

    # --- CACHE LOCAL + CARREGAMENTO PROGRESSIVO DE FONTES ---
    def load_cached_playlist(self):
        cached = self.load_json(PLAYLIST_CACHE_FILE, [])
        if isinstance(cached, list) and cached:
            self.all_items = cached
            self.seen_urls = {i["url"] for i in cached if "url" in i}
            self.update_tv_categories()
            self.refresh_all_views()

    def load_all_sources(self):
        self.check_cancel.set()
        self.load_gen += 1
        gen = self.load_gen

        sources = []
        enabled_map = self.config.get("enabled_sources", {})
        for src in BUILTIN_SOURCES:
            if enabled_map.get(src["id"], src["enabled"]):
                sources.append((src["name"], src["url"], False, None))

        for cloud in self.clouds:
            if not cloud.get("enabled", True):
                continue
            cloud_url = (cloud.get("url") or "").strip()
            if not cloud_url:
                continue
            label = f"☁ {cloud.get('name', 'Nuvem')}"
            sources.append((label, cloud_url, os.path.isfile(cloud_url), cloud))

        custom_url = (self.config.get("custom_playlist_url") or "").strip()
        if custom_url:
            sources.append(("Lista Personalizada", custom_url, os.path.isfile(custom_url), None))

        if not sources:
            self.status_pill.setText("Nenhuma fonte ativa")
            return

        self._first_fresh_received = False
        total_src = len(sources)
        self.status_pill.setText(f"Carregando 0/{total_src} fontes...")
        self.check_progress.setRange(0, total_src)
        self.check_progress.setValue(0)
        self.check_progress.setVisible(True)

        def fetch_source(src_tuple):
            sname, url, is_file, cloud = src_tuple
            limit = 16 * 1024 * 1024 if cloud else 6 * 1024 * 1024
            try:
                if cloud and (cloud.get("catalog") or "rebrand.ly/e9jyuq4" in url):
                    return sname, parse_unicine_catalog(cloud, sname), None

                if is_file:
                    with open(url, "rb") as f:
                        raw = f.read(limit)
                else:
                    req = urllib.request.Request(url, headers=HEADERS)
                    with urllib.request.urlopen(req, timeout=12, context=make_ssl_context()) as resp:
                        chunks = []
                        total_bytes = 0
                        while total_bytes < limit:
                            chunk = resp.read(65536)
                            if not chunk:
                                break
                            chunks.append(chunk)
                            total_bytes += len(chunk)
                        raw = b"".join(chunks)

                if cloud:
                    items = parse_cloud_content(raw, cloud, sname)
                else:
                    items = parse_m3u(raw.decode("utf-8", errors="ignore"), sname)
                if not items:
                    return sname, [], "lista vazia"
                return sname, items, None
            except Exception as e:
                return sname, [], str(e)

        def worker():
            done_count = 0
            ok_count = 0
            failed_details = []
            pool = ThreadPoolExecutor(max_workers=min(6, total_src), thread_name_prefix="src")
            try:
                futures = [pool.submit(fetch_source, s) for s in sources]
                for f in as_completed(futures):
                    if self.closing or gen != self.load_gen:
                        break
                    sname, items, err = f.result()
                    done_count += 1
                    if items:
                        ok_count += 1
                        self.bridge.source_loaded.emit(gen, sname, items, done_count, total_src)
                    else:
                        failed_details.append(f"• {sname}: {err or 'indisponível'}")
                        self.bridge.source_failed.emit(gen, sname, err or "indisponível", done_count, total_src)
            finally:
                pool.shutdown(wait=False, cancel_futures=True)

            if not self.closing and gen == self.load_gen:
                self.bridge.all_sources_done.emit(gen, ok_count, total_src, failed_details)

        threading.Thread(target=worker, daemon=True, name="multi-m3u-loader").start()

    def on_source_loaded(self, gen: int, sname: str, items: list, done_count: int, total_src: int):
        if gen != self.load_gen or self.closing:
            return
        if not self._first_fresh_received:
            self._first_fresh_received = True
            self.all_items = []
            self.seen_urls = set()

        for it in items:
            if it["url"] not in self.seen_urls:
                self.seen_urls.add(it["url"])
                self.all_items.append(it)

        self.all_items.sort(key=channel_priority_score)
        self.check_progress.setValue(done_count)
        self.status_pill.setText(f"Fontes {done_count}/{total_src} • {len(self.all_items)} itens")
        self.update_tv_categories()
        self.refresh_all_views()

    def on_source_failed(self, gen: int, sname: str, err: str, done_count: int, total_src: int):
        if gen != self.load_gen or self.closing:
            return
        self.check_progress.setValue(done_count)
        self.status_pill.setText(f"Fontes {done_count}/{total_src} • {len(self.all_items)} itens")

    def associate_catalog_streams(self) -> tuple:
        """Liga títulos do catálogo a streams reais vindos de nuvens/playlists do usuário.

        A correspondência é feita pelo título normalizado. Streams sem episódio
        substituem a URL do catálogo; streams com S/E geram um item de episódio
        à parte, mantendo o cartão da série intacto.
        """
        catalog_items = [i for i in self.all_items if i.get("catalog_only")]
        if not catalog_items:
            return 0, 0

        by_key = {}
        for item in catalog_items:
            meta = item.get("meta") or {}
            key = title_match_key(meta.get("clean_title") or item["name"])
            if key:
                by_key.setdefault(key, item)

        builtin_names = {src["name"] for src in BUILTIN_SOURCES}
        stream_items = [
            i for i in self.all_items
            if not i.get("catalog_only")
            and i.get("is_vod")
            and i.get("source") not in builtin_names
            and (i.get("url") or "").startswith(("http://", "https://"))
        ]
        if not stream_items:
            return 0, 0

        linked = 0
        removed_ids = set()
        merged_keys = set()
        episode_keys = set()
        favorites_changed = False
        history_changed = False

        for stream in stream_items:
            stream_meta = stream.get("meta") or {}
            key = title_match_key(stream_meta.get("clean_title") or stream["name"])
            catalog = by_key.get(key)
            if not catalog:
                continue

            season_ep = stream_meta.get("season_ep") or ""
            stream_url = stream["url"]
            stream_source = stream.get("source") or ""

            if season_ep:
                ep_key = (catalog.get("unicine_meta_id") or catalog["url"], season_ep.lower())
                if ep_key in episode_keys:
                    removed_ids.add(id(stream))
                    continue
                episode_keys.add(ep_key)
                linked_item = copy.deepcopy(catalog)
                linked_item["name"] = f"{catalog['name']} — {season_ep}"
                linked_item["url"] = stream_url
                linked_item["catalog_only"] = False
                linked_item["stream_source"] = stream_source
                linked_item["status"] = stream.get("status", "unknown")
                linked_item["section"] = "series"
                linked_item["is_vod"] = True
                linked_item["source_type"] = "cloud" if catalog.get("cloud_id") else "stream"
                linked_meta = linked_item.setdefault("meta", {})
                linked_meta["season_ep"] = season_ep
                if stream.get("logo") and not linked_item.get("logo"):
                    linked_item["logo"] = stream["logo"]
                for field in ("quality", "audio", "duration"):
                    if not linked_meta.get(field) and stream_meta.get(field):
                        linked_meta[field] = stream_meta[field]
                self.all_items.append(linked_item)
            else:
                if key in merged_keys:
                    continue
                merged_keys.add(key)
                old_url = catalog["url"]
                catalog["url"] = stream_url
                catalog["catalog_only"] = False
                catalog["stream_source"] = stream_source
                catalog["status"] = stream.get("status", "unknown")
                catalog["source_type"] = "cloud" if catalog.get("cloud_id") else "stream"
                if stream.get("logo") and not catalog.get("logo"):
                    catalog["logo"] = stream["logo"]
                for field in ("quality", "audio", "duration"):
                    if not catalog["meta"].get(field) and stream_meta.get(field):
                        catalog["meta"][field] = stream_meta[field]

                if old_url in self.favorites:
                    self.favorites.discard(old_url)
                    self.favorites.add(stream_url)
                    favorites_changed = True
                for entry in self.history:
                    if entry.get("url") == old_url:
                        entry["url"] = stream_url
                        history_changed = True

            linked += 1
            removed_ids.add(id(stream))

        if removed_ids:
            self.all_items = [i for i in self.all_items if id(i) not in removed_ids]
            self.seen_urls = {i["url"] for i in self.all_items}
        if favorites_changed:
            self.save_json(FAVORITES_FILE, list(self.favorites))
        if history_changed:
            self.save_json(HISTORY_FILE, self.history)
        return linked, len(removed_ids)

    def on_all_sources_done(self, gen: int, ok_count: int, total_src: int, failed_details: list):
        if gen != self.load_gen or self.closing:
            return
        self.check_progress.setVisible(False)

        if not self.all_items:
            self.status_pill.setText("Sem conexão")
            QMessageBox.warning(
                self,
                "Fontes Indisponíveis",
                "Nenhuma fonte respondeu no momento.\nVerifique sua internet, adicione um arquivo .m3u ou uma nuvem nos Ajustes (👤)."
            )
            return

        linked_streams, _ = self.associate_catalog_streams()

        self.save_json(PLAYLIST_CACHE_FILE, self.all_items[:5000])
        fail_text = ("\n\nFontes que não responderam:\n" + "\n".join(failed_details)) if failed_details else ""
        cloud_total = sum(1 for i in self.all_items if i.get("cloud_id"))
        self.last_check_summary = (
            f"Fontes carregadas: {ok_count}/{total_src}\n"
            f"Total de itens (TV + VOD): {len(self.all_items)}\n"
            f"Títulos em nuvens: {cloud_total}\n"
            f"Streams associados ao catálogo: {linked_streams}{fail_text}"
        )
        self.update_tv_categories()
        self.refresh_all_views()
        self.refresh_user_center_stats()
        self.start_signal_check()

    def update_tv_categories(self):
        live_cats = {i["group"] for i in self.all_items if not i["is_vod"]} or {i["group"] for i in self.all_items}
        ordered_cats = [c for c in PRIORITY_CATEGORIES if c in live_cats]
        remaining_cats = sorted(c for c in live_cats if c not in ordered_cats)
        all_cats = ["Todos"] + ordered_cats + remaining_cats

        prev = self.current_tv_category if self.current_tv_category in all_cats else "Todos"
        self.tv_category_list.blockSignals(True)
        self.tv_category_list.clear()
        for c in all_cats:
            self.tv_category_list.addItem(c)
        self.tv_category_list.setCurrentRow(all_cats.index(prev))
        self.tv_category_list.blockSignals(False)
        self.current_tv_category = prev

    # --- VERIFICAÇÃO PRIORIZADA DE SINAIS ---
    def start_signal_check(self):
        if not self.all_items:
            return
        self.check_cancel.set()
        self.check_gen += 1
        gen = self.check_gen
        cancel_ev = threading.Event()
        self.check_cancel = cancel_ev

        live_items = [i for i in self.all_items if not i["is_vod"]]
        live_items.sort(key=channel_priority_score)
        targets = live_items[:220] if live_items else self.all_items[:120]
        total = len(targets)

        self.check_progress.setRange(0, total)
        self.check_progress.setValue(0)
        self.check_progress.setVisible(True)
        self.status_pill.setText(f"Testando {total} canais...")

        def test_url(url: str) -> bool:
            if cancel_ev.is_set() or self.closing:
                return False
            ctx = make_ssl_context()
            for method in ("HEAD", "GET"):
                try:
                    req = urllib.request.Request(url, headers=HEADERS, method=method)
                    with urllib.request.urlopen(req, timeout=3.5, context=ctx) as resp:
                        if 200 <= resp.status < 400:
                            if method == "GET":
                                return len(resp.read(512)) > 0
                            return True
                except urllib.error.HTTPError as e:
                    if method == "HEAD" and e.code in (403, 405, 501):
                        continue
                    return False
                except Exception:
                    return False
            return False

        def worker():
            done = 0
            online_count = 0
            pool = ThreadPoolExecutor(max_workers=20, thread_name_prefix="sig")
            try:
                future_map = {pool.submit(test_url, ch["url"]): ch["url"] for ch in targets}
                for future in as_completed(future_map):
                    if cancel_ev.is_set() or self.closing:
                        break
                    url = future_map[future]
                    try:
                        ok = future.result()
                    except Exception:
                        ok = False
                    done += 1
                    if ok:
                        online_count += 1
                    self.bridge.channel_checked.emit(gen, url, ok)
                    self.bridge.check_progress.emit(gen, done, total)
            finally:
                pool.shutdown(wait=False, cancel_futures=True)

            if not cancel_ev.is_set() and not self.closing:
                self.bridge.check_finished.emit(gen, online_count, total)

        threading.Thread(target=worker, daemon=True, name="signal-checker").start()

    def on_channel_checked(self, gen: int, url: str, is_online: bool):
        if gen != self.check_gen or self.closing:
            return
        for ch in self.all_items:
            if ch["url"] == url:
                ch["status"] = "online" if is_online else "offline"
                break

    def on_check_progress(self, gen: int, done: int, total: int):
        if gen != self.check_gen or self.closing:
            return
        self.check_progress.setValue(done)
        self.status_pill.setText(f"Testando {done}/{total}...")
        if not self.refresh_timer.isActive():
            self.refresh_timer.start(1600)

    def on_check_finished(self, gen: int, online_count: int, total: int):
        if gen != self.check_gen or self.closing:
            return
        self.check_progress.setVisible(False)
        vod_total = sum(1 for i in self.all_items if i["is_vod"])
        self.status_pill.setText(f"🟢 {online_count} TV online • {vod_total} VOD")
        self.last_check_summary = (
            f"Verificação concluída:\n"
            f"• Canais de TV com sinal ativo: {online_count} (de {total} prioritários testados)\n"
            f"• Fora do ar filtrados: {total - online_count}\n"
            f"• Títulos VOD disponíveis: {vod_total}\n"
            f"• Total carregado: {len(self.all_items)}"
        )
        self.refresh_all_views()

    # --- VIEWS E THUMBNAILS ---
    def visible_items(self) -> list:
        hide_off = self.chk_hide_offline.isChecked()
        return [i for i in self.all_items if not (hide_off and i["status"] == "offline")]

    def refresh_all_views(self):
        self.cards_by_logo = {}
        self.list_items_by_logo = {}
        self.rebuild_destaques()
        self.refresh_tv_list()
        self.rebuild_vod_catalog()
        self.rebuild_cloud_ui()
        self.refresh_sports_list()
        self.rebuild_section_grids()
        self.refresh_search_results()
        self.refresh_history_ui()

    def clear_layout(self, layout):
        while layout.count():
            child = layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
            elif child.layout():
                self.clear_layout(child.layout())

    def attach_card_thumb(self, card: PosterCard, logo_url: str):
        if not logo_url:
            return
        if logo_url in self.pixmap_cache:
            card.set_pixmap(self.pixmap_cache[logo_url])
        else:
            self.cards_by_logo.setdefault(logo_url, []).append(card)
            self.img_manager.request(logo_url)

    def attach_list_thumb(self, list_item: QListWidgetItem, logo_url: str):
        if not logo_url:
            return
        if logo_url in self.pixmap_cache:
            list_item.setIcon(QIcon(self.pixmap_cache[logo_url]))
        else:
            self.list_items_by_logo.setdefault(logo_url, []).append(list_item)
            self.img_manager.request(logo_url)

    def on_image_loaded(self, url: str, data: bytes):
        if self.closing:
            return
        pix = QPixmap()
        if not pix.loadFromData(data):
            return
        self.pixmap_cache[url] = pix

        for card in self.cards_by_logo.get(url, []):
            try:
                card.set_pixmap(pix)
            except RuntimeError:
                pass

        icon = QIcon(pix)
        for item in self.list_items_by_logo.get(url, []):
            try:
                item.setIcon(icon)
            except RuntimeError:
                pass

        if self.current_vod_item:
            active_logo = self.current_vod_item.get("meta", {}).get("poster") or self.current_vod_item.get("logo", "")
            if active_logo == url:
                self.set_vod_detail_poster(pix)

    def on_metadata_loaded(self, item_url: str, meta: dict):
        if self.closing:
            return
        for ch in self.all_items:
            if ch["url"] == item_url:
                ch["meta"] = meta
                if not ch.get("logo") and meta.get("poster"):
                    ch["logo"] = meta["poster"]
                    self.img_manager.request(ch["logo"])
                break

        if self.current_vod_item and self.current_vod_item["url"] == item_url:
            self.current_vod_item["meta"] = meta
            self.render_vod_detail_fields(self.current_vod_item)

    def rebuild_destaques(self):
        self.clear_layout(self.destaques_layout)
        items = self.visible_items()
        featured = sorted(
            items,
            key=lambda x: (
                not bool(x.get("logo")),
                not x["is_vod"],
                x["status"] == "offline",
            )
        )

        for idx in range(3):
            if idx < len(featured):
                ch = featured[idx]
                badge = "● AO VIVO" if not ch["is_vod"] else ch["group"].upper()
                card = PosterCard(ch["name"], ch["group"], badge=badge, payload=ch, palette_idx=idx, poster_mode=True)
                if ch["is_vod"]:
                    card.clicked.connect(lambda item: self.open_vod_detail(item))
                else:
                    card.clicked.connect(lambda item: self.play_channel(item, featured, fullscreen=False))
                self.attach_card_thumb(card, ch.get("logo", ""))
            else:
                card = PosterCard(f"Destaque {idx + 1}", "Carregando...", palette_idx=idx)
            self.destaques_layout.addWidget(card, stretch=1)

        right_col = QVBoxLayout()
        right_col.setSpacing(10)

        estreia_logo = featured[3].get("logo", "") if len(featured) > 3 else ""
        special_logo = featured[4].get("logo", "") if len(featured) > 4 else ""

        card_estreias = PosterCard("Estreias • VOD", "", payload="vod", palette_idx=3, centered_title=True, poster_mode=True)
        card_estreias.clicked.connect(lambda _: self.switch_menu("vod"))
        self.attach_card_thumb(card_estreias, estreia_logo)

        card_special = PosterCard("Esportes & TV", "", payload="esportes", palette_idx=4, centered_title=True, poster_mode=True)
        card_special.clicked.connect(lambda _: self.switch_menu("esportes"))
        self.attach_card_thumb(card_special, special_logo)

        right_col.addWidget(card_estreias, stretch=1)
        right_col.addWidget(card_special, stretch=1)
        self.destaques_layout.addLayout(right_col, stretch=1)

    # --- ESPORTES ---
    def set_sports_filter(self, skey: str):
        self.current_sports_filter = skey
        for k, b in self.sports_filter_btns.items():
            b.setChecked(k == skey)
        self.refresh_sports_list()

    def refresh_sports_list(self):
        self.sports_list.clear()
        sp_items = [i for i in self.visible_items() if i["group"] == "Esportes" or i["section"] == "esportes"]
        sp_items.sort(key=channel_priority_score)

        for idx, ch in enumerate(sp_items, start=1):
            low = ch["name"].lower()
            if self.current_sports_filter == "futebol" and not any(k in low for k in ("futebol", "soccer", "football", "fifa", "gol", "copa", "bola")):
                continue
            if self.current_sports_filter == "lutas" and not any(k in low for k in ("ufc", "luta", "fight", "box", "mma", "combate", "wwe", "bellator")):
                continue
            if self.current_sports_filter == "motor" and not any(k in low for k in ("motor", "f1", "racing", "corrida", "auto", "nascar", "speed", "rally")):
                continue
            if self.current_sports_filter == "outros" and any(k in low for k in ("futebol", "soccer", "ufc", "luta", "fight", "motor", "racing")):
                continue

            badge = "🟢" if ch["status"] == "online" else ("🔴" if ch["status"] == "offline" else "⏳")
            item = QListWidgetItem(f"{badge}  {idx:03d}  |  {ch['name']}   [{ch['group']} • {ch.get('source', '')}]")
            item.setData(Qt.ItemDataRole.UserRole, ch)
            self.attach_list_thumb(item, ch.get("logo", ""))
            self.sports_list.addItem(item)

        if self.sports_list.count() == 0:
            empty = QListWidgetItem("Nenhum canal esportivo neste filtro. Ative 'IPTV-Org Esportes' ou adicione sua lista M3U nos Ajustes (👤).")
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self.sports_list.addItem(empty)

    # --- CATÁLOGO VOD ---
    def set_vod_filter(self, fkey: str):
        self.current_vod_filter = fkey
        for k, b in self.vod_filter_btns.items():
            b.setChecked(k == fkey)
        self.rebuild_vod_catalog()

    def rebuild_vod_catalog(self):
        self.clear_layout(self.vod_grid)
        q = self.vod_search_input.text().strip().lower()
        items = self.visible_items()

        vod_items = [i for i in items if i["is_vod"]]
        if not vod_items:
            vod_items = list(items)

        if self.current_vod_filter == "filmes":
            vod_items = [i for i in vod_items if i["section"] == "filmes"]
        elif self.current_vod_filter == "series":
            vod_items = [i for i in vod_items if i["section"] in ("series", "anime")]
        elif self.current_vod_filter == "clouds":
            vod_items = [i for i in items if i.get("cloud_id")]
        elif self.current_vod_filter == "fav":
            vod_items = [i for i in items if i["url"] in self.favorites]

        if q:
            vod_items = [i for i in vod_items if q in i["name"].lower() or q in i["group"].lower()]

        vod_items = sorted(vod_items, key=lambda x: (not bool(x.get("logo")), x["status"] == "offline"))[:60]

        if not vod_items:
            empty = QLabel("Nenhum filme ou série encontrado neste filtro.")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet("color: #f0d7aa; font-size: 14px; padding: 36px;")
            self.vod_grid.addWidget(empty, 0, 0)
            return

        cols = 4
        for idx, ch in enumerate(vod_items):
            meta = ch.get("meta", {})
            sub = " • ".join([p for p in (meta.get("year"), meta.get("quality"), ch["group"]) if p])
            badge = f"{meta.get('quality', 'HD')}"
            if ch["url"] in self.favorites:
                badge += " ★"
            elif ch.get("stream_source") and not ch.get("catalog_only"):
                badge = "▶ " + badge
            card = PosterCard(meta.get("clean_title") or ch["name"], sub, badge=badge, payload=ch, palette_idx=idx, poster_mode=True)
            card.setMinimumSize(155, 235)
            card.clicked.connect(lambda item: self.open_vod_detail(item))
            self.attach_card_thumb(card, meta.get("poster") or ch.get("logo", ""))
            self.vod_grid.addWidget(card, idx // cols, idx % cols)

    # --- NUVENS DE FILMES E SÉRIES (ESTILO UNICINE) ---
    def save_clouds(self):
        self.save_json(CLOUDS_FILE, {
            "config_version": CLOUD_CONFIG_VERSION,
            "clouds": self.clouds,
        })

    def rebuild_cloud_settings_list(self):
        if not hasattr(self, "cloud_settings_list"):
            return
        self._cloud_settings_rebuilding = True
        self.cloud_settings_list.clear()
        for cloud in self.clouds:
            item = QListWidgetItem(f"{cloud.get('name', 'Nuvem')} — {cloud.get('url', '')}")
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked if cloud.get("enabled", True) else Qt.CheckState.Unchecked
            )
            item.setData(Qt.ItemDataRole.UserRole, cloud.get("id"))
            self.cloud_settings_list.addItem(item)
        if not self.clouds:
            empty = QListWidgetItem("Nenhuma nuvem cadastrada — clique em 'Adicionar'.")
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self.cloud_settings_list.addItem(empty)
        self._cloud_settings_rebuilding = False

    def on_cloud_item_changed(self, item: QListWidgetItem):
        if self._cloud_settings_rebuilding:
            return
        cloud_id = item.data(Qt.ItemDataRole.UserRole)
        enabled = item.checkState() == Qt.CheckState.Checked
        for cloud in self.clouds:
            if cloud.get("id") == cloud_id:
                cloud["enabled"] = enabled
                break
        self.save_clouds()
        self.rebuild_cloud_ui()
        self.load_all_sources()

    def _current_cloud(self) -> dict | None:
        cloud_id = self.selected_cloud_id
        if hasattr(self, "cloud_settings_list"):
            current = self.cloud_settings_list.currentItem()
            if current:
                selected_id = current.data(Qt.ItemDataRole.UserRole)
                if selected_id:
                    cloud_id = selected_id
        for cloud in self.clouds:
            if cloud.get("id") == cloud_id:
                return cloud
        return None

    def add_cloud(self):
        dialog = CloudDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        name, url, enabled = dialog.values()
        if not name or not url:
            QMessageBox.warning(self, "Nuvem inválida", "Informe o nome e a URL ou o arquivo da nuvem.")
            return
        if not url.startswith(("http://", "https://", "/")) and not re.match(r"^[A-Za-z]:[\\/]", url):
            QMessageBox.warning(
                self, "Nuvem inválida",
                "Use uma URL http(s) ou um caminho local de playlist. "
                "A nuvem deve apontar para M3U, M3U8, JSON, TXT/CSV ou ZIP com playlist."
            )
            return
        cloud = {
            "id": uuid.uuid4().hex,
            "name": name,
            "url": url,
            "enabled": enabled,
        }
        self.clouds.append(cloud)
        self.selected_cloud_id = cloud["id"]
        self.save_clouds()
        self.rebuild_cloud_settings_list()
        self.rebuild_cloud_ui()
        self.load_all_sources()

    def edit_cloud(self):
        cloud = self._current_cloud()
        if not cloud:
            QMessageBox.information(self, "Nuvens", "Selecione uma nuvem na lista antes de editar.")
            return
        dialog = CloudDialog(self, cloud)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        name, url, enabled = dialog.values()
        if not name or not url:
            QMessageBox.warning(self, "Nuvem inválida", "Informe o nome e a URL ou o arquivo da nuvem.")
            return
        cloud["name"] = name
        cloud["url"] = url
        cloud["enabled"] = enabled
        self.selected_cloud_id = cloud["id"]
        self.save_clouds()
        self.rebuild_cloud_settings_list()
        self.rebuild_cloud_ui()
        self.load_all_sources()

    def remove_cloud(self):
        cloud = self._current_cloud()
        if not cloud:
            QMessageBox.information(self, "Nuvens", "Selecione uma nuvem na lista antes de remover.")
            return
        answer = QMessageBox.question(
            self, "Remover nuvem",
            f"Remover a nuvem '{cloud.get('name', 'Nuvem')}' do LinuxCine?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.clouds = [c for c in self.clouds if c.get("id") != cloud.get("id")]
        if self.selected_cloud_id == cloud.get("id"):
            self.selected_cloud_id = None
        self.save_clouds()
        self.rebuild_cloud_settings_list()
        self.rebuild_cloud_ui()
        self.load_all_sources()

    def rebuild_cloud_ui(self):
        if not hasattr(self, "clouds_list"):
            return
        previous = self.selected_cloud_id
        self.clouds_list.blockSignals(True)
        self.clouds_list.clear()

        all_item = QListWidgetItem("☁ Todas as Nuvens")
        all_item.setData(Qt.ItemDataRole.UserRole, None)
        self.clouds_list.addItem(all_item)

        for cloud in self.clouds:
            cloud_id = cloud.get("id")
            count = sum(1 for i in self.all_items if i.get("cloud_id") == cloud_id)
            status_icon = "🟢" if cloud.get("enabled", True) else "⚪"
            label = f"{status_icon} ☁ {cloud.get('name', 'Nuvem')}\n    {count} títulos"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, cloud)
            self.clouds_list.addItem(item)

        row = 0
        if previous:
            for idx in range(1, self.clouds_list.count()):
                data = self.clouds_list.item(idx).data(Qt.ItemDataRole.UserRole)
                if data and data.get("id") == previous:
                    row = idx
                    break
        self.clouds_list.setCurrentRow(row)
        self.clouds_list.blockSignals(False)
        self.rebuild_cloud_catalog()

    def on_cloud_selected(self, current: QListWidgetItem, previous: QListWidgetItem = None):
        if not current:
            return
        cloud = current.data(Qt.ItemDataRole.UserRole)
        self.selected_cloud_id = cloud.get("id") if cloud else None
        if hasattr(self, "cloud_settings_list"):
            self.cloud_settings_list.blockSignals(True)
            for idx in range(self.cloud_settings_list.count()):
                item = self.cloud_settings_list.item(idx)
                item.setSelected(bool(cloud) and item.data(Qt.ItemDataRole.UserRole) == self.selected_cloud_id)
            self.cloud_settings_list.blockSignals(False)
        self.rebuild_cloud_catalog()

    def rebuild_cloud_catalog(self):
        if not hasattr(self, "cloud_grid"):
            return
        self.clear_layout(self.cloud_grid)
        query = (self.cloud_search.text() if hasattr(self, "cloud_search") else "").strip().lower()
        cloud = next((c for c in self.clouds if c.get("id") == self.selected_cloud_id), None)

        cloud_items = [i for i in self.all_items if i.get("cloud_id")]
        if cloud:
            cloud_items = [i for i in cloud_items if i.get("cloud_id") == cloud.get("id")]
        if query:
            cloud_items = [
                i for i in cloud_items
                if query in i["name"].lower()
                or query in i["group"].lower()
                or query in (i.get("cloud") or "").lower()
            ]

        cloud_items = sorted(cloud_items, key=lambda x: x["name"].lower())[:120]
        if not cloud_items:
            empty = QLabel(
                "Nenhum título encontrado nesta nuvem.\n\n"
                "Use 'Adicionar Nuvem' com uma URL M3U/M3U8, JSON, TXT/CSV ou ZIP contendo playlist.\n"
                "Nuvens em formato .dat proprietário/criptografado não são suportadas."
            )
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setWordWrap(True)
            empty.setStyleSheet("color: #f0d7aa; font-size: 14px; padding: 36px;")
            self.cloud_grid.addWidget(empty, 0, 0)
            return

        cols = 4
        for idx, ch in enumerate(cloud_items):
            meta = ch.get("meta") or {}
            sub_parts = [p for p in (meta.get("year"), meta.get("quality"), ch.get("group")) if p]
            if ch["url"] in self.favorites:
                badge = "★"
            elif ch.get("stream_source") and not ch.get("catalog_only"):
                badge = "▶"
            else:
                badge = meta.get("quality", "HD")
            card = PosterCard(
                meta.get("clean_title") or ch["name"],
                " • ".join(sub_parts),
                badge=badge,
                payload=ch,
                palette_idx=idx,
                poster_mode=True,
            )
            card.setMinimumSize(155, 235)
            card.clicked.connect(lambda item: self._open_cloud_item(item))
            self.attach_card_thumb(card, meta.get("poster") or ch.get("logo", ""))
            self.cloud_grid.addWidget(card, idx // cols, idx % cols)

    def _open_cloud_item(self, item: dict):
        if not item:
            return
        if item.get("is_vod"):
            self.open_vod_detail(item)
        else:
            self.play_channel(item, [i for i in self.all_items if i.get("cloud_id")], fullscreen=False)

    # --- DETALHES VOD ---
    def open_vod_detail(self, item: dict):
        if not item:
            return
        if self.current_menu_key != "vod_detail":
            self.previous_menu_key = self.current_menu_key
        self.current_vod_item = item
        self.render_vod_detail_fields(item)
        self.populate_vod_episodes(item)
        self.content_stack.setCurrentIndex(self.pages["vod_detail"])
        self.current_menu_key = "vod_detail"
        self.meta_manager.request(item)

    def close_vod_detail(self):
        target = self.previous_menu_key if self.previous_menu_key in self.pages else "vod"
        if target in self.nav_buttons:
            self.switch_menu(target)
        else:
            self.open_utility_page(target)

    def set_vod_detail_poster(self, pix: QPixmap):
        if pix and not pix.isNull():
            scaled = pix.scaled(
                self.vod_poster_label.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation
            )
            self.vod_poster_label.setPixmap(scaled)

    def render_vod_detail_fields(self, item: dict):
        meta = item.get("meta") or extract_local_metadata(item["name"], item["group"], item["url"])
        self.vod_title_lbl.setText(meta.get("clean_title") or item["name"])

        badges = []
        if meta.get("year"):
            badges.append(f"📅 {meta['year']}")
        if meta.get("genre"):
            badges.append(f"🎭 {meta['genre']}")
        if meta.get("duration"):
            badges.append(f"⏱ {meta['duration']}")
        if meta.get("rating"):
            badges.append(meta["rating"])
        if meta.get("quality"):
            badges.append(f"🎞 {meta['quality']}")
        if meta.get("season_ep"):
            badges.append(meta["season_ep"])
        self.vod_badges_lbl.setText("   •   ".join(badges))

        extra_parts = [f"Áudio: {meta.get('audio', 'Padrão')}", f"Categoria: {item.get('group', 'Geral')}"]
        if meta.get("director"):
            extra_parts.append(f"Direção/Estúdio: {meta['director']}")
        self.vod_extra_lbl.setText("   |   ".join(extra_parts))

        self.vod_synopsis_lbl.setText(meta.get("synopsis") or "Buscando sinopse e detalhes do título...")

        if (item.get("url") or "").startswith("unicine://") or item.get("catalog_only"):
            self.vod_detail_status.setText("📄 Catálogo UniCine • sem stream incluído")
        else:
            st = item.get("status", "unknown")
            self.vod_detail_status.setText("🟢 Sinal Verificado" if st == "online" else ("🔴 Sem Sinal" if st == "offline" else "▶ Pronto para Reproduzir"))

        is_fav = item["url"] in self.favorites
        self.btn_vod_fav.setText("★ Nos Favoritos" if is_fav else "☆ Favoritar")

        poster_url = meta.get("poster") or item.get("logo", "")
        if poster_url and poster_url in self.pixmap_cache:
            self.set_vod_detail_poster(self.pixmap_cache[poster_url])
        else:
            self.vod_poster_label.clear()
            self.vod_poster_label.setText("▶")
            if poster_url:
                self.img_manager.request(poster_url)

    def populate_vod_episodes(self, item: dict):
        self.vod_episodes_list.clear()
        clean = (item.get("meta") or {}).get("clean_title", item["name"]).lower()
        related = [
            ch for ch in self.visible_items()
            if ch["url"] != item["url"] and (clean in ch["name"].lower() or ch["group"] == item["group"])
        ][:25]

        related.sort(key=lambda x: clean not in x["name"].lower())
        has_episodes = any(clean in x["name"].lower() for x in related)
        self.vod_episodes_title.setText("Episódios da Série" if has_episodes else "Títulos Relacionados na Categoria")

        for ch in related:
            badge = "🟢" if ch["status"] == "online" else "▶"
            ep_tag = (ch.get("meta") or {}).get("season_ep")
            label = f"{badge}  {ep_tag + ' — ' if ep_tag else ''}{ch['name']}   [{ch['group']}]"
            li = QListWidgetItem(label)
            li.setData(Qt.ItemDataRole.UserRole, ch)
            self.attach_list_thumb(li, ch.get("logo", ""))
            self.vod_episodes_list.addItem(li)

    def on_episode_clicked(self, item: QListWidgetItem):
        ch = item.data(Qt.ItemDataRole.UserRole)
        if ch:
            self.current_vod_item = ch
            self.render_vod_detail_fields(ch)
            self.play_channel(ch, self.visible_items(), fullscreen=False)

    def play_current_vod(self, fullscreen: bool = False):
        if self.current_vod_item:
            self.play_channel(self.current_vod_item, self.visible_items(), fullscreen=fullscreen)

    def toggle_current_vod_favorite(self):
        if not self.current_vod_item:
            return
        url = self.current_vod_item["url"]
        if url in self.favorites:
            self.favorites.remove(url)
        else:
            self.favorites.add(url)
        self.save_json(FAVORITES_FILE, list(self.favorites))
        self.render_vod_detail_fields(self.current_vod_item)
        self.rebuild_vod_catalog()
        self.refresh_user_center_stats()

    # --- OUTRAS GRADES ---
    def rebuild_section_grids(self):
        items = self.visible_items()
        for sec, (container, grid) in self.grid_containers.items():
            self.clear_layout(grid)
            if sec == "explorar":
                sec_items = sorted(items, key=lambda x: (not bool(x.get("logo")), x["status"] != "online"))[:60]
            else:
                sec_items = sorted(
                    [i for i in items if i["section"] == sec],
                    key=lambda x: (not bool(x.get("logo")), x["status"] != "online")
                )[:60]

            if not sec_items:
                empty = QLabel(
                    f"Nenhum item encontrado em '{sec.upper()}' nas fontes ativas.\n"
                    f"Ative mais fontes ou adicione sua lista M3U nos Ajustes (👤)."
                )
                empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
                empty.setStyleSheet("color: #f0d7aa; font-size: 14px; padding: 36px;")
                grid.addWidget(empty, 0, 0)
                continue

            cols = 4
            for idx, ch in enumerate(sec_items):
                badge = "🟢" if ch["status"] == "online" else ch["group"]
                card = PosterCard(ch["name"], ch["group"], badge=badge, payload=ch, palette_idx=idx, poster_mode=True)
                card.setMinimumSize(155, 235)
                if sec in ("filmes", "series", "kids", "anime") or ch["is_vod"]:
                    card.clicked.connect(lambda item: self.open_vod_detail(item))
                else:
                    card.clicked.connect(lambda item, q=sec_items: self.play_channel(item, q, fullscreen=False))
                self.attach_card_thumb(card, ch.get("logo", ""))
                grid.addWidget(card, idx // cols, idx % cols)

    # --- TV E BUSCA ---
    def on_tv_category_selected(self, cat: str):
        if cat:
            self.current_tv_category = cat
            self.refresh_tv_list()

    def refresh_tv_list(self):
        self.tv_channel_list.clear()
        self.player_drawer.clear()
        q = self.tv_quick_search.text().strip().lower()

        live_items = [i for i in self.visible_items() if not i["is_vod"]]
        live_items.sort(key=channel_priority_score)

        for ch in live_items[:150]:
            badge = "🟢" if ch["status"] == "online" else ("🔴" if ch["status"] == "offline" else "⏳")
            drawer_item = QListWidgetItem(f"{badge}  {ch['name']}")
            drawer_item.setData(Qt.ItemDataRole.UserRole, ch)
            self.player_drawer.addItem(drawer_item)

        shown = 0
        for idx, ch in enumerate(live_items, start=1):
            if self.current_tv_category != "Todos" and ch["group"] != self.current_tv_category:
                continue
            if q and q not in ch["name"].lower() and q not in ch["group"].lower():
                continue

            badge = "🟢" if ch["status"] == "online" else ("🔴" if ch["status"] == "offline" else "⏳")
            item = QListWidgetItem(f"{badge}  {idx:03d}  |  {ch['name']}   [{ch['group']}]")
            item.setData(Qt.ItemDataRole.UserRole, ch)
            self.attach_list_thumb(item, ch.get("logo", ""))
            self.tv_channel_list.addItem(item)
            shown += 1
            if shown >= 400:
                break

    def refresh_search_results(self):
        q = self.search_input.text().strip().lower()
        self.search_results_list.clear()
        count = 0
        for ch in self.visible_items():
            if q and q not in ch["name"].lower() and q not in ch["group"].lower():
                continue
            badge = "🟢" if ch["status"] == "online" else "▶"
            tipo = "VOD" if ch["is_vod"] else "TV"
            item = QListWidgetItem(f"{badge}  {ch['name']}   [{ch['group']} • {tipo}]")
            item.setData(Qt.ItemDataRole.UserRole, ch)
            self.attach_list_thumb(item, ch.get("logo", ""))
            self.search_results_list.addItem(item)
            count += 1
            if count >= 250:
                break

    def on_search_item_clicked(self, item: QListWidgetItem):
        ch = item.data(Qt.ItemDataRole.UserRole)
        if not ch:
            return
        if ch.get("is_vod"):
            self.open_vod_detail(ch)
        else:
            self.play_channel(ch, self.visible_items(), fullscreen=False)

    # --- PLAYER ---
    def play_list_item(self, item: QListWidgetItem):
        ch = item.data(Qt.ItemDataRole.UserRole)
        if ch:
            self.play_channel(ch, self.visible_items(), fullscreen=False)

    def play_list_item_fullscreen(self, item: QListWidgetItem):
        ch = item.data(Qt.ItemDataRole.UserRole)
        if ch:
            self.play_channel(ch, self.visible_items(), fullscreen=True)

    def play_channel(self, ch: dict, queue: list = None, fullscreen: bool = False):
        if not ch:
            return
        if (ch.get("url") or "").startswith("unicine://") or ch.get("catalog_only"):
            QMessageBox.information(
                self,
                "Catálogo UniCine",
                "Este título veio do catálogo embutido da nuvem e não inclui uma URL de mídia.\n\n"
                "Para reproduzir, adicione em ☁ NUVENS uma playlist M3U/M3U8/JSON "
                "com o link do vídeo. Os títulos do catálogo continuam disponíveis "
                "na busca, no VOD e na aba de nuvens.",
            )
            return
        self.current_channel = ch
        self.current_queue = queue or [i for i in self.visible_items() if not i["is_vod"]]
        try:
            self.current_queue_idx = next(i for i, x in enumerate(self.current_queue) if x["url"] == ch["url"])
        except StopIteration:
            self.current_queue_idx = 0

        if not self.mini_player_panel.isVisible():
            self.mini_player_panel.setVisible(True)
            self.btn_toggle_mini.setChecked(True)

        self.retry_count = 0
        self.start_stream(ch)
        self.add_to_history(ch)

        if fullscreen and not self.is_video_fullscreen:
            self.enter_fullscreen()

    def enter_fullscreen(self):
        if self.is_video_fullscreen:
            return
        self.is_video_fullscreen = True
        self.mini_player_panel.setVisible(True)
        self.top_container.setVisible(False)
        self.content_stack.setVisible(False)
        self.mini_hint_label.setVisible(False)
        self.shell_layout.setContentsMargins(0, 0, 0, 0)
        self.main_splitter.setHandleWidth(0)
        self.btn_fs_top.setText("✕ Sair da Tela Cheia (ESC)")
        self.showFullScreen()

    def exit_fullscreen(self):
        if not self.is_video_fullscreen:
            return
        self.is_video_fullscreen = False
        self.showNormal()
        self.shell_layout.setContentsMargins(22, 12, 22, 16)
        self.main_splitter.setHandleWidth(6)
        self.top_container.setVisible(True)
        self.content_stack.setVisible(True)
        self.mini_hint_label.setVisible(True)
        self.btn_fs_top.setText("⛶ Tela Cheia")
        self.main_splitter.setSizes([900, 410])

    def toggle_fullscreen(self):
        if self.is_video_fullscreen:
            self.exit_fullscreen()
        else:
            self.enter_fullscreen()

    def toggle_player_drawer(self):
        self.player_drawer.setVisible(not self.player_drawer.isVisible())

    def step_channel(self, delta: int):
        if not self.current_queue:
            return
        self.current_queue_idx = (self.current_queue_idx + delta) % len(self.current_queue)
        self.play_channel(self.current_queue[self.current_queue_idx], self.current_queue, fullscreen=self.is_video_fullscreen)

    def start_stream(self, ch: dict):
        self.watchdog.stop()
        self.player.stop()
        self.video_stack.setCurrentIndex(1)
        self.now_playing.setText(f"⏳ Conectando: {ch['name']}...")
        self.player.setSource(QUrl(ch["url"]))
        self.player.play()
        timeout_ms = int(self.config.get("connect_timeout_sec", 12)) * 1000
        self.watchdog.start(timeout_ms)

    def manual_reconnect(self):
        if self.current_channel:
            self.retry_count = 0
            self.start_stream(self.current_channel)

    def attempt_retry(self, reason: str):
        if not self.current_channel:
            return
        max_ret = int(self.config.get("max_retries", 2))
        if self.retry_count < max_ret:
            self.retry_count += 1
            self.now_playing.setText(
                f"↻ Reconectando ({self.retry_count}/{max_ret}): {self.current_channel['name']}..."
            )
            QTimer.singleShot(1500, lambda: self.start_stream(self.current_channel))
        else:
            self.current_channel["status"] = "offline"
            self.now_playing.setText(f"🔴 Sem sinal: {self.current_channel['name']} ({reason})")
            self.video_stack.setCurrentIndex(0)
            if not self.refresh_timer.isActive():
                self.refresh_timer.start(800)

    def on_connection_timeout(self):
        self.attempt_retry("tempo esgotado")

    def on_media_status_changed(self, status):
        if status in (QMediaPlayer.MediaStatus.BufferedMedia, QMediaPlayer.MediaStatus.LoadedMedia):
            self.watchdog.stop()
            if self.current_channel:
                self.current_channel["status"] = "online"
                self.now_playing.setText(f"● {self.current_channel['name']} ({self.current_channel['group']})")
        elif status == QMediaPlayer.MediaStatus.StalledMedia:
            if not self.watchdog.isActive():
                self.watchdog.start(10000)

    def on_player_error(self, error, error_string):
        self.watchdog.stop()
        self.attempt_retry(error_string or "erro de stream")

    def toggle_play(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            if self.current_channel:
                self.video_stack.setCurrentIndex(1)
                self.player.play()

    def on_state_changed(self, state):
        self.btn_play.setText("⏸" if state == QMediaPlayer.PlaybackState.PlayingState else "▶")

    def toggle_mute(self):
        muted = not self.audio_output.isMuted()
        self.audio_output.setMuted(muted)
        self.btn_mute.setText("🔇" if muted else "🔊")

    # --- HISTÓRICO E CONFIGURAÇÕES ---
    def add_to_history(self, ch: dict):
        entry = {
            "name": ch["name"],
            "group": ch["group"],
            "url": ch["url"],
            "logo": ch.get("logo", ""),
            "section": ch.get("section", "tv"),
            "is_vod": ch.get("is_vod", False),
            "status": ch.get("status", "unknown"),
            "meta": ch.get("meta", {}),
            "time": datetime.now().strftime("%d/%m %H:%M")
        }
        self.history = [h for h in self.history if h["url"] != ch["url"]]
        self.history.insert(0, entry)
        self.history = self.history[:40]
        self.save_json(HISTORY_FILE, self.history)
        self.refresh_history_ui()
        self.refresh_user_center_stats()

    def refresh_history_ui(self):
        self.history_list.clear()
        for h in self.history:
            item = QListWidgetItem(f"🕒 {h.get('time', '')}  |  {h['name']}   [{h['group']}]")
            item.setData(Qt.ItemDataRole.UserRole, h)
            self.attach_list_thumb(item, h.get("logo", ""))
            self.history_list.addItem(item)

    def clear_history(self):
        self.history = []
        self.save_json(HISTORY_FILE, self.history)
        self.refresh_history_ui()
        self.refresh_user_center_stats()

    def on_toggle_hide_offline(self, checked: bool):
        self.config["hide_offline"] = checked
        self.save_json(CONFIG_FILE, self.config)
        self.refresh_all_views()

    def apply_player_settings(self):
        self.audio_output.setVolume(self.config.get("volume", 80) / 100.0)
        mode_map = {
            "KeepAspectRatio": Qt.AspectRatioMode.KeepAspectRatio,
            "KeepAspectRatioByExpanding": Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            "IgnoreAspectRatio": Qt.AspectRatioMode.IgnoreAspectRatio,
        }
        self.video_widget.setAspectRatioMode(mode_map.get(self.config.get("aspect_ratio"), Qt.AspectRatioMode.KeepAspectRatio))

    def save_settings(self):
        modes = ["KeepAspectRatio", "KeepAspectRatioByExpanding", "IgnoreAspectRatio"]
        self.config["aspect_ratio"] = modes[self.aspect_combo.currentIndex()]
        self.config["connect_timeout_sec"] = int(self.timeout_spin.value())
        self.save_json(CONFIG_FILE, self.config)
        self.apply_player_settings()

    def save_and_reload_sources(self):
        self.config["enabled_sources"] = {
            sid: cb.isChecked() for sid, cb in self.source_checkboxes.items()
        }
        self.config["custom_playlist_url"] = self.playlist_input.text().strip()
        self.config["tmdb_api_key"] = self.tmdb_input.text().strip()
        self.save_json(CONFIG_FILE, self.config)
        self.load_all_sources()
        self.switch_menu("tv")

    def on_volume_changed(self, value: int):
        self.audio_output.setVolume(value / 100.0)
        self.config["volume"] = value
        self.save_json(CONFIG_FILE, self.config)

    def prompt_m3u_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Abrir arquivo M3U", "", "Playlists (*.m3u *.m3u8);;Todos (*)")
        if path:
            self.playlist_input.setText(path)
            self.save_and_reload_sources()

    def closeEvent(self, event):
        self.closing = True
        self.check_cancel.set()
        self.watchdog.stop()
        self.refresh_timer.stop()
        if hasattr(self, "net_timer"):
            self.net_timer.stop()
        self.img_manager.shutdown()
        self.meta_manager.shutdown()
        self.player.stop()
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = LinuxCineApp()
    window.show()
    sys.exit(app.exec())

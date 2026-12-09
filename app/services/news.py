"""Gaceta diaria: lectura de feeds RSS/Atom reales con caché y respaldo local."""
from __future__ import annotations

import asyncio
import html
import re
import time
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime

import httpx
from defusedxml import ElementTree as SafeET

from ..data.news_fallback import ARCHIVE_SOURCE, FALLBACK
from ..schemas import NewsEdition, NewsItem

CATEGORIES: dict[str, dict] = {
    "ciberseguridad": {
        "label": "Informática y Ciberseguridad",
        "feeds": [
            "https://www.welivesecurity.com/es/rss/feed/",
            "https://feeds.feedburner.com/TheHackersNews",
            "https://www.bleepingcomputer.com/feed/",
        ],
    },
    "ciencia": {
        "label": "Ciencia",
        "feeds": [
            "https://www.sciencedaily.com/rss/top/science.xml",
            "https://www.nasa.gov/news-release/feed/",
        ],
    },
    "actualidad": {
        "label": "Actualidad y Política",
        "feeds": [
            "https://feeds.bbci.co.uk/mundo/rss.xml",
            "https://www.france24.com/es/rss",
        ],
    },
}

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
CACHE_TTL = 20 * 60
USER_AGENT = "CampamentoBase-Gaceta/1.0 (+lector RSS personal)"


def clean_text(raw: str | None, limit: int = 320) -> str:
    if not raw:
        return ""
    text = html.unescape(_TAG_RE.sub(" ", raw))
    text = _WS_RE.sub(" ", text).strip()
    if len(text) > limit:
        text = text[: limit - 1].rsplit(" ", 1)[0] + "…"
    return text


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _child_text(node, *names: str) -> str:
    for child in node:
        if _local(child.tag) in names:
            return (child.text or "").strip()
    return ""


def _atom_link(node) -> str:
    for child in node:
        if _local(child.tag) == "link":
            rel = child.attrib.get("rel", "alternate")
            if rel == "alternate" and child.attrib.get("href"):
                return child.attrib["href"]
    return _child_text(node, "link")


_IMG_RE = re.compile(r"""<img\s[^>]*?\bsrc\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
_IMG_EXT = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif")
_MEDIA_NS = "search.yahoo.com/mrss"


def _http(url: str | None) -> str:
    url = html.unescape((url or "").strip())
    if url.startswith("//"):
        url = "https:" + url
    return url if url.startswith(("http://", "https://")) and len(url) <= 1000 else ""


def _is_image(el) -> bool:
    medium = el.attrib.get("medium", "").lower()
    kind = el.attrib.get("type", "").lower()
    url = el.attrib.get("url", "").lower().split("?", 1)[0]
    return medium == "image" or kind.startswith("image/") or (not medium and not kind and url.endswith(_IMG_EXT))


def find_image(node) -> str:
    """Primera imagen de la noticia: media:content, media:thumbnail, enclosure o <img> en el HTML."""
    candidates: dict[str, str] = {}
    for el in node.iter():
        if el is node:
            continue
        name = _local(el.tag)
        is_media = _MEDIA_NS in el.tag
        if name == "content" and is_media and _is_image(el):
            candidates.setdefault("media", _http(el.attrib.get("url")))
        elif name == "thumbnail" and is_media:
            candidates.setdefault("thumb", _http(el.attrib.get("url")))
        elif name == "enclosure" and _is_image(el):
            candidates.setdefault("enclosure", _http(el.attrib.get("url") or el.attrib.get("href")))
        elif name == "link" and el.attrib.get("rel") == "enclosure" and _is_image(el):
            candidates.setdefault("enclosure", _http(el.attrib.get("href")))
        elif name in {"description", "encoded", "summary", "content"} and el.text:
            match = _IMG_RE.search(el.text)
            if match:
                candidates.setdefault("html", _http(match.group(1)))
    for key in ("media", "thumb", "enclosure", "html"):
        if candidates.get(key):
            return candidates[key]
    return ""


def _pretty_date(raw: str) -> str:
    if not raw:
        return ""
    try:
        return parsedate_to_datetime(raw).date().isoformat()
    except (TypeError, ValueError, IndexError):
        return raw[:10]


def parse_feed(content: bytes, fallback_source: str = "") -> list[NewsItem]:
    """Convierte RSS 2.0, RDF o Atom en noticias. Ignora enlaces no http(s)."""
    root = SafeET.fromstring(content)
    source = ""
    for node in root.iter():
        if _local(node.tag) in {"channel", "feed"}:
            source = _child_text(node, "title")
            break
    source = clean_text(source, 60) or fallback_source
    items: list[NewsItem] = []
    for node in root.iter():
        name = _local(node.tag)
        if name not in {"item", "entry"}:
            continue
        title = clean_text(_child_text(node, "title"), 180)
        link = _atom_link(node) if name == "entry" else _child_text(node, "link")
        if not title or not link.startswith(("http://", "https://")):
            continue
        summary = clean_text(_child_text(node, "description", "summary", "content"))
        published = _pretty_date(_child_text(node, "pubdate", "published", "updated", "date"))
        items.append(NewsItem(title=title, link=link, summary=summary, source=source, published=published,
                              image=find_image(node)))
    return items


@dataclass
class NewsService:
    offline: bool = False
    timeout: float = 4.0
    transport: httpx.AsyncBaseTransport | None = None  # inyectable en pruebas
    _cache: dict[str, tuple[float, NewsEdition]] = field(default_factory=dict)

    def fallback(self, category: str, limit: int) -> NewsEdition:
        items = [NewsItem(source=ARCHIVE_SOURCE, published="", **item) for item in FALLBACK[category]][:limit]
        return NewsEdition(category=category, label=CATEGORIES[category]["label"], live=False, items=items)

    async def _fetch(self, client: httpx.AsyncClient, url: str) -> list[NewsItem]:
        try:
            resp = await client.get(url)
            resp.raise_for_status()
            return parse_feed(resp.content, fallback_source=httpx.URL(url).host)
        except Exception:  # feed caído, XML roto, timeout...: seguimos con los demás
            return []

    async def edition(self, category: str, limit: int = 9) -> NewsEdition:
        if self.offline:
            return self.fallback(category, limit)
        cached = self._cache.get(category)
        if cached and time.monotonic() - cached[0] < CACHE_TTL:
            return cached[1].model_copy(update={"items": cached[1].items[:limit]})
        async with httpx.AsyncClient(
            timeout=self.timeout, follow_redirects=True, headers={"User-Agent": USER_AGENT}, transport=self.transport
        ) as client:
            batches = await asyncio.gather(*(self._fetch(client, u) for u in CATEGORIES[category]["feeds"]))
        # Intercala fuentes para que la portada sea variada.
        mixed: list[NewsItem] = []
        seen: set[str] = set()
        for row in range(max((len(b) for b in batches), default=0)):
            for batch in batches:
                if row < len(batch) and batch[row].link not in seen:
                    seen.add(batch[row].link)
                    mixed.append(batch[row])
        if not mixed:
            return self.fallback(category, limit)
        edition = NewsEdition(category=category, label=CATEGORIES[category]["label"], live=True, items=mixed[:30])
        self._cache[category] = (time.monotonic(), edition)
        return edition.model_copy(update={"items": mixed[:limit]})

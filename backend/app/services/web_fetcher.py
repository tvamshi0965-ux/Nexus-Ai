import ipaddress
import re
import socket
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from ..config import settings

BLOCKED_HOSTS = {"localhost", "localhost.localdomain", "127.0.0.1", "::1", "0.0.0.0"}
DATE_META_NAMES = [
    "article:published_time",
    "og:published_time",
    "date",
    "pubdate",
    "publish_date",
    "dc.date",
    "dcterms.created",
]


def _is_safe_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
    except Exception:
        return False
    if parsed.scheme not in {"http", "https"}:
        return False
    host = parsed.hostname or ""
    if not host or host.lower() in BLOCKED_HOSTS or host.lower().endswith((".local", ".internal", ".localhost")):
        return False
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
    except Exception:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
            return False
    return True


def _extract_published_date(soup: BeautifulSoup) -> str | None:
    for meta in soup.find_all("meta"):
        key = (meta.get("property") or meta.get("name") or meta.get("itemprop") or "").lower()
        if key in DATE_META_NAMES:
            value = meta.get("content")
            if value:
                return value.strip()
    match = re.search(r'"datePublished"\s*:\s*"([^"]+)"', str(soup))
    if match:
        return match.group(1)
    return None


def _extract_text(soup: BeautifulSoup, limit: int) -> str:
    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "header", "aside", "form", "iframe"]):
        tag.decompose()
    for tag in soup.find_all(["h1", "h2", "h3", "h4", "p", "li", "blockquote", "td", "th"]):
        pass
    text = soup.get_text("\n", strip=True)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    cleaned = "\n".join(lines)
    return cleaned[:limit]


def fetch_page(url: str) -> dict:
    if not _is_safe_url(url):
        return {"url": url, "ok": False, "error": "URL blocked or unsafe", "title": "", "text": "", "published_date": None}

    try:
        with httpx.Client(
            timeout=settings.web_search_timeout,
            headers={"User-Agent": settings.web_user_agent, "Accept": "text/html,application/xhtml+xml"},
            follow_redirects=True,
        ) as client:
            response = client.get(url)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "")
            if "html" not in content_type and "text" not in content_type:
                return {"url": url, "ok": False, "error": "Not an HTML page", "title": "", "text": "", "published_date": None}
            html = response.text[:2_000_000]
    except Exception as exc:
        return {"url": url, "ok": False, "error": str(exc)[:200], "title": "", "text": "", "published_date": None}

    try:
        soup = BeautifulSoup(html, "html.parser")
        title = (soup.title.get_text(" ", strip=True) if soup.title else "") or urlparse(url).netloc
        text = _extract_text(soup, settings.web_page_chars)
        published_date = _extract_published_date(soup)
        if not text:
            return {"url": url, "ok": False, "error": "No readable content", "title": title, "text": "", "published_date": published_date}
        return {"url": url, "ok": True, "title": title, "text": text, "published_date": published_date}
    except Exception as exc:
        return {"url": url, "ok": False, "error": str(exc)[:200], "title": "", "text": "", "published_date": None}


def fetch_sources(results: list[dict], max_pages: int | None = None) -> list[dict]:
    limit = max_pages or settings.web_max_pages
    fetched = []
    for result in results[:limit]:
        page = fetch_page(result["url"])
        merged = {**result, **page}
        fetched.append(merged)
    return fetched

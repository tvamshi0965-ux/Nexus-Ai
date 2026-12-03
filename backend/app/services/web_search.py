from urllib.parse import parse_qs, quote_plus, unquote, urlparse

import httpx
from bs4 import BeautifulSoup

from ..config import settings

DDG_HTML_URL = "https://html.duckduckgo.com/html/"


def _decode_ddg_url(href: str) -> str:
    href = href.strip()
    if href.startswith("//duckduckgo.com/l/") or href.startswith("/l/"):
        parsed = urlparse("https:" + href if href.startswith("//") else "https://duckduckgo.com" + href)
        target = parse_qs(parsed.query).get("uddg", [""])[0]
        if target:
            return unquote(target)
    return href


def _extract_date(text: str) -> str | None:
    # Lightweight heuristic for common date snippets; metadata extraction happens in the fetcher.
    return None


def search_web(query: str, max_results: int | None = None) -> list[dict]:
    limit = max_results or settings.web_max_results
    if not settings.web_search_enabled:
        return []

    try:
        with httpx.Client(
            timeout=settings.web_search_timeout,
            headers={"User-Agent": settings.web_user_agent, "Accept-Language": "en-US,en;q=0.9"},
            follow_redirects=True,
        ) as client:
            response = client.get(DDG_HTML_URL, params={"q": query})
            response.raise_for_status()
    except Exception:
        return []

    soup = BeautifulSoup(response.text, "html.parser")
    results = []
    seen = set()

    for anchor in soup.select("a.result__a"):
        title = anchor.get_text(" ", strip=True)
        href = _decode_ddg_url(anchor.get("href", ""))
        if not title or not href or href in seen:
            continue
        parsed = urlparse(href)
        if parsed.scheme not in {"http", "https"}:
            continue

        snippet = ""
        result_node = anchor.find_parent(class_="result") or anchor.parent
        snippet_node = result_node.select_one(".result__snippet") if result_node else None
        if snippet_node:
            snippet = snippet_node.get_text(" ", strip=True)

        seen.add(href)
        results.append({
            "url": href,
            "title": title,
            "snippet": snippet,
            "published_date": None,
            "query": query,
        })
        if len(results) >= limit:
            break

    return results

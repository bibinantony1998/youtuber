"""Stage 4 Module 2: Multi-source factual research with source URL tracking."""

from __future__ import annotations

import argparse
import re
from datetime import datetime
from typing import Any
from urllib.parse import unquote, urlparse

import requests
from bs4 import BeautifulSoup

from core.config import load_config, resolve_path, write_json
from core.llm import LLMClient
from core.logging_utils import setup_logger
from core.quota import QuotaTracker

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)
WIKI_USER_AGENT = "ShortsResearchBot/1.0 (https://github.com/local/shorts-pipeline; research)"

BLOCKED_DOMAINS = {
    "youtube.com",
    "youtu.be",
    "tiktok.com",
    "instagram.com",
    "facebook.com",
    "x.com",
    "twitter.com",
    "reddit.com",
    "pinterest.com",
    "quora.com",
    "linkedin.com",
    "msn.com",
    "brave.com",
    "ustream.tv",
    "hackerone.com",
}

SKIP_WIKI_TITLE_WORDS = {"scandal", "controversy", "disambiguation"}


def _domain_of(url: str) -> str:
    return urlparse(url).netloc.lower().removeprefix("www.")


def _canonical_url_key(url: str) -> str:
    # Unwrap Wayback Machine URLs so archived mirrors of an already-fetched URL deduplicate cleanly
    m = re.match(r"^https?://web\.archive\.org/web/\d+/(https?://.+)$", url)
    inner = m.group(1) if m else url
    return re.sub(r"^https?://(www\.)?", "", inner).rstrip("/")


def _is_blocked_domain(url: str) -> bool:
    dom = _domain_of(url)
    return not dom or any(dom == b or dom.endswith("." + b) for b in BLOCKED_DOMAINS)


def _simplify_query(topic: str) -> str:
    stop = {
        "and", "the", "rise", "fall", "of", "how", "why", "what", "story", "history",
        "journey", "life", "behind", "from", "to", "in", "a", "an", "tech", "industry",
        "world", "modern", "secret", "truth", "empire", "inside",
    }
    tokens = [t for t in re.findall(r"[A-Za-z0-9'-]+", topic) if t.lower() not in stop]
    return " ".join(tokens) or topic


def _search_wikipedia(topic: str, limit: int = 4, anchor_query: str | None = None, logger=None) -> list[dict[str, str]]:
    """Search Wikipedia API (opensearch + relevance search) and return matching encyclopedic articles."""
    results: list[dict[str, str]] = []
    seen_titles: set[str] = set()
    simplified = _simplify_query(topic)
    simplified_anchor = _simplify_query(anchor_query) if anchor_query else None
    queries = list(dict.fromkeys(q for q in [simplified_anchor, simplified, anchor_query, topic] if q))
    key_terms = {t.lower() for t in re.findall(r"[A-Za-z0-9]{3,}", simplified_anchor or simplified)}

    # 1. Try Wikipedia opensearch (matches article titles cleanly!)
    for q in queries:
        try:
            r = requests.get(
                "https://en.wikipedia.org/w/api.php",
                params={"action": "opensearch", "search": q, "limit": 5, "format": "json"},
                headers={"User-Agent": WIKI_USER_AGENT},
                timeout=10,
            )
            r.raise_for_status()
            payload = r.json()
            titles = payload[1] if len(payload) > 1 else []
            urls = payload[3] if len(payload) > 3 else []
            for title, url in zip(titles, urls):
                low_words = set(re.findall(r"[a-z]+", title.lower()))
                if low_words & SKIP_WIKI_TITLE_WORDS or title in seen_titles:
                    continue
                seen_titles.add(title)
                results.append({"title": title, "url": url})
                if len(results) >= limit:
                    return results
        except Exception as exc:
            if logger:
                logger.warning("Wikipedia opensearch error for '%s': %s", q, exc)
            continue

    # 2. Fallback to fulltext search, verifying title/snippet relevance to key_terms
    for q in queries:
        try:
            r = requests.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "list": "search",
                    "srsearch": q,
                    "srlimit": 8,
                    "format": "json",
                },
                headers={"User-Agent": WIKI_USER_AGENT},
                timeout=12,
            )
            r.raise_for_status()
            for item in r.json().get("query", {}).get("search", []):
                title = item["title"]
                low_words = set(re.findall(r"[a-z]+", title.lower()))
                if low_words & SKIP_WIKI_TITLE_WORDS or title in seen_titles:
                    continue
                hay = f"{title} {item.get('snippet', '')}".lower()
                if key_terms and not any(kt in hay for kt in key_terms):
                    continue
                seen_titles.add(title)
                slug = title.replace(" ", "_")
                results.append({"title": title, "url": f"https://en.wikipedia.org/wiki/{slug}"})
                if len(results) >= limit:
                    return results
        except Exception as exc:
            if logger:
                logger.warning("Wikipedia search error for '%s': %s", q, exc)
            continue
    return results


def _search_wikipedia_extlinks(wiki_title: str, limit: int = 12) -> list[dict[str, str]]:
    """Pull reputable cited external reference URLs from a Wikipedia article."""
    results: list[dict[str, str]] = []
    try:
        r = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "prop": "extlinks",
                "titles": wiki_title,
                "ellimit": 50,
                "format": "json",
            },
            headers={"User-Agent": WIKI_USER_AGENT},
            timeout=12,
        )
        r.raise_for_status()
        pages = r.json().get("query", {}).get("pages", {})
        for page in pages.values():
            for link_obj in page.get("extlinks", []):
                url = link_obj.get("*", "")
                if not url.startswith("http") or _is_blocked_domain(url):
                    continue
                # Skip raw PDFs or image/video assets
                if url.lower().endswith((".pdf", ".jpg", ".png", ".mp4")):
                    continue
                results.append({"title": f"Reference ({_domain_of(url)})", "url": url})
                if len(results) >= limit:
                    return results
    except Exception:
        pass
    return results


def _search_brave_html(query: str, limit: int = 12) -> list[dict[str, str]]:
    """Query Brave Search HTML for live, reputable publisher URLs (free, no API key)."""
    results: list[dict[str, str]] = []
    try:
        r = requests.get(
            "https://search.brave.com/search",
            params={"q": query},
            headers={"User-Agent": USER_AGENT},
            timeout=15,
        )
        if r.status_code != 200:
            return results
        soup = BeautifulSoup(r.text, "html.parser")
        seen: set[str] = set()
        for a in soup.select('a[href^="http"]'):
            href = (a.get("href") or "").split("#")[0]
            if not href.startswith("http") or "&gsessionid=" in href or _is_blocked_domain(href) or href in seen:
                continue
            txt = a.get_text(" ", strip=True)
            if len(txt) < 12:
                continue
            seen.add(href)
            results.append({"title": txt[:140], "url": href})
            if len(results) >= limit:
                break
    except Exception:
        pass
    return results


def _search_openalex(query: str, limit: int = 4) -> list[dict[str, Any]]:
    """Fetch scholarly paper abstracts from OpenAlex API as reputable academic fallback."""
    results: list[dict[str, Any]] = []
    try:
        r = requests.get(
            "https://api.openalex.org/works",
            params={"search": query, "per-page": limit},
            headers={"User-Agent": USER_AGENT},
            timeout=12,
        )
        if r.status_code != 200:
            return results
        for wk in r.json().get("results", []):
            inv = wk.get("abstract_inverted_index") or {}
            if not inv:
                continue
            words_pos = [(pos, word) for word, positions in inv.items() for pos in positions]
            abstract = " ".join(w for _, w in sorted(words_pos))
            if len(abstract) < 180:
                continue
            url = wk.get("doi") or wk.get("id") or ""
            if not url:
                continue
            results.append(
                {
                    "title": wk.get("title") or "OpenAlex Paper",
                    "url": url,
                    "preloaded_text": abstract,
                }
            )
    except Exception:
        pass
    return results


def _fetch_article_text(url: str, timeout_sec: int = 15, max_chars: int = 6000) -> str:
    """Fetch page and extract clean readable paragraph text."""
    if "en.wikipedia.org/wiki/" in url:
        title = url.split("/wiki/", 1)[1]
        api_r = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "prop": "extracts",
                "explaintext": 1,
                "titles": unquote(title).replace("_", " "),
                "format": "json",
            },
            headers={"User-Agent": WIKI_USER_AGENT},
            timeout=timeout_sec,
        )
        api_r.raise_for_status()
        pages = api_r.json().get("query", {}).get("pages", {})
        for page in pages.values():
            ext = page.get("extract", "")
            if ext:
                return re.sub(r"\s+", " ", ext)[:max_chars]

    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout_sec, allow_redirects=True)
    resp.raise_for_status()
    ctype = resp.headers.get("content-type", "").lower()
    if "html" not in ctype and "text" not in ctype:
        raise ValueError(f"Unsupported content type: {ctype}")

    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript"]):
        tag.decompose()
    paragraphs = [p.get_text(" ", strip=True) for p in soup.find_all("p")]
    text = " ".join(p for p in paragraphs if len(p) > 40)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) < 250:
        raise ValueError("Extracted article text too short.")
    return text[:max_chars]


def gather_research(
    topic: str,
    run_id: str,
    cfg: dict[str, Any],
    anchor_query: str | None = None,
    logger=None,
) -> dict[str, Any]:
    """Gather 3+ reputable sources, extract facts with URLs, and save research/<run_id>.json."""
    log = logger or setup_logger("research")
    rcfg = cfg["research"]
    min_sources = int(rcfg.get("min_sources", 3))
    max_sources = int(rcfg.get("max_sources", 6))
    timeout_sec = int(rcfg.get("fetch_timeout_sec", 15))
    max_chars = int(rcfg.get("max_chars_per_source", 6000))

    search_q = _simplify_query(anchor_query or topic)
    wiki_hits = _search_wikipedia(topic, limit=3, anchor_query=anchor_query, logger=log)
    candidates: list[dict[str, Any]] = list(wiki_hits)

    # Add Brave live search results and Wikipedia's vetted external citations
    candidates.extend(_search_brave_html(search_q, limit=12))
    for wh in wiki_hits[:2]:
        candidates.extend(_search_wikipedia_extlinks(wh["title"], limit=10))
    candidates.extend(_search_openalex(search_q, limit=4))

    # Deduplicate by canonical URL, allowing max 3 Wikipedia/DOI sources & max 1 per non-wiki domain
    unique: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    domain_counts: dict[str, int] = {}
    for c in candidates:
        u = c["url"]
        canon = _canonical_url_key(u)
        dom = _domain_of(u)
        cap = 3 if dom in ("en.wikipedia.org", "doi.org") else 1
        if canon in seen_urls or domain_counts.get(dom, 0) >= cap:
            continue
        seen_urls.add(canon)
        domain_counts[dom] = domain_counts.get(dom, 0) + 1
        unique.append(c)

    sources: list[dict[str, Any]] = []
    for c in unique:
        if len(sources) >= max_sources:
            break
        try:
            text = c.get("preloaded_text") or _fetch_article_text(c["url"], timeout_sec=timeout_sec, max_chars=max_chars)
            sources.append(
                {
                    "id": len(sources) + 1,
                    "title": c["title"],
                    "url": c["url"],
                    "domain": _domain_of(c["url"]),
                    "text": text[:max_chars],
                    "fetched_at": datetime.now().isoformat(),
                }
            )
            log.info("Fetched source #%d (%s): %s", len(sources), _domain_of(c["url"]), c["url"])
        except Exception as exc:
            log.warning("Skipped source %s: %s", c["url"], exc)

    if len(sources) < min_sources:
        raise RuntimeError(
            f"Research failed: only {len(sources)} reputable sources fetched (minimum {min_sources} required)."
        )

    quota = QuotaTracker(cfg)
    llm = LLMClient(cfg, quota=quota)
    corpus = "\n\n".join(
        f"[SOURCE {s['id']}] {s['title']} ({s['url']})\n{s['text']}"
        for s in sources
    )
    prompt = f"""Extract 12 to 20 atomic, verifiable factual statements about "{topic}" strictly from the sources below.
RULES:
- Include ONLY facts explicitly supported by the source text.
- Every number, year, dollar/rupee figure, percentage, or quote MUST appear verbatim or directly in the cited source.
- Never invent or extrapolate facts.

{corpus}

Return ONLY valid JSON:
{{
  "summary": "<2-3 sentence factual overview>",
  "facts": [
    {{
      "fact": "<concise factual statement>",
      "source_ids": [1],
      "numbers_or_dates": ["1991", "50%"],
      "evidence_snippet": "<short exact phrase from the source>"
    }}
  ]
}}"""

    distilled = llm.generate_json(prompt)
    facts = distilled.get("facts", [])
    if len(facts) < 5:
        raise RuntimeError("Research distillation yielded too few verifiable facts.")

    url_map = {s["id"]: s["url"] for s in sources}
    for f in facts:
        sids = [int(sid) for sid in f.get("source_ids", []) if int(sid) in url_map]
        f["source_ids"] = sids
        f["source_urls"] = [url_map[sid] for sid in sids]

    payload = {
        "run_id": run_id,
        "topic": topic,
        "created_at": datetime.now().isoformat(),
        "summary": distilled.get("summary", ""),
        "sources": sources,
        "facts": facts,
    }
    out_path = resolve_path(rcfg.get("output_dir", "research")) / f"{run_id}.json"
    write_json(out_path, payload)
    log.info("Research saved: %s (%d sources, %d facts)", out_path, len(sources), len(facts))
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Research a topic from 3+ reputable sources.")
    parser.add_argument("--topic", type=str, required=True, help="Topic to research")
    parser.add_argument("--run-id", type=str, default="manual_test", help="Run identifier")
    args = parser.parse_args()

    cfg = load_config()
    data = gather_research(args.topic, args.run_id, cfg)
    print(f"Research OK: {len(data['sources'])} sources, {len(data['facts'])} facts.")


if __name__ == "__main__":
    main()

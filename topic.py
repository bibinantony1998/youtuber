"""Stage 4 Module 1: Trending topic discovery with safety filtering and deduplication."""

from __future__ import annotations

import argparse
import random
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests

from core.config import get_secret, load_config, read_json, resolve_path, write_json
from core.llm import LLMClient
from core.logging_utils import setup_logger
from core.quota import QuotaTracker

USER_AGENT = "ShortsResearchBot/1.0 (+https://example.org; local-automation)"


STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "how", "why", "what", "who",
    "into", "about", "after", "before", "over", "under", "history", "story", "rise",
    "fall", "india", "world", "modern", "new", "top", "best", "explained",
    # Generic LLM framing words that cause false-positive repeat collisions across unrelated topics
    "journey", "career", "cultural", "impact", "legacy", "evolution", "development",
    "production", "purpose", "technical", "digital", "infrastructure", "architecture",
    "global", "musical", "film", "filmography", "cinematic", "action", "franchise",
    "adaptation", "traditions", "tradition", "astronomical", "astronomy", "significance",
    "structure", "notable", "memorable", "athletic", "achievements", "achievement",
    "industrial", "innovation", "operations", "media", "professional", "competitive",
    "origin", "meaning", "term", "entertainment", "discovery", "applications", "level",
    "domain", "system", "science", "technology", "business", "economics", "company",
    "behind", "secret", "untold", "complete", "brief", "true", "inside", "fact", "facts",
    "built", "changed", "shaped", "transformed", "reshaped", "created", "became", "made",
}


def _normalize_topic(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _sig_tokens(text: str) -> set[str]:
    return {t for t in _normalize_topic(text).split() if len(t) >= 3 and t not in STOPWORDS}


def _is_too_similar(candidate: str, history: list[dict[str, Any]]) -> bool:
    norm_c = _normalize_topic(candidate)
    toks_c = _sig_tokens(candidate)
    for h in history:
        for past in (h.get("topic", ""), h.get("source_trend", "")):
            if not past:
                continue
            if _normalize_topic(past) == norm_c:
                return True
            toks_p = _sig_tokens(past)
            if toks_c and toks_p:
                overlap = len(toks_c & toks_p)
                if overlap >= 2 or (len(toks_c) == 1 and overlap == 1) or (len(toks_p) == 1 and overlap == 1):
                    return True
    return False


def record_topic_history(cfg: dict[str, Any], chosen: dict[str, Any]) -> None:
    """Persist a completed topic in history.json so it is never repeated."""
    history_file = cfg["topic"].get("history_file", "data/history.json")
    history: list[dict[str, Any]] = read_json(history_file, default=[]) or []
    norm_new = _normalize_topic(chosen.get("topic", ""))
    if any(_normalize_topic(h.get("topic", "")) == norm_new for h in history):
        return
    history.append(
        {
            "topic": chosen.get("topic", ""),
            "source_trend": chosen.get("source_trend", ""),
            "source": chosen.get("source", ""),
            "at": datetime.now().isoformat(),
        }
    )
    write_json(history_file, history)


def _is_blocked(text: str, blocked_keywords: list[str]) -> bool:
    low = text.lower()
    for kw in blocked_keywords:
        if re.search(rf"\b{re.escape(kw.lower())}\b", low):
            return True
    return False


def fetch_google_trends_rss(region_code: str = "IN") -> list[dict[str, Any]]:
    """Fetch trending searches from Google Trends RSS (no API key needed)."""
    urls = [
        f"https://trends.google.com/trending/rss?geo={region_code}",
        f"https://trends.google.com/trends/trendingsearches/daily/rss?geo={region_code}",
    ]
    items: list[dict[str, Any]] = []
    for url in urls:
        try:
            resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=12)
            if resp.status_code != 200:
                continue
            root = ET.fromstring(resp.text)
            for item in root.findall(".//item"):
                title = (item.findtext("title") or "").strip()
                desc = (item.findtext("description") or "").strip()
                if title:
                    items.append({"title": title, "context": desc, "source": "google_trends_rss"})
            if items:
                break
        except Exception:
            continue
    return items


def fetch_wikipedia_top(days_ago: int = 2) -> list[dict[str, Any]]:
    """Fetch top English Wikipedia pageviews (excluding Main_Page and Special pages)."""
    dt = datetime.now(timezone.utc) - timedelta(days=days_ago)
    url = (
        "https://wikimedia.org/api/rest_v1/metrics/pageviews/top/"
        f"en.wikipedia/all-access/{dt.strftime('%Y/%m/%d')}"
    )
    items: list[dict[str, Any]] = []
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=12)
        if resp.status_code != 200:
            return items
        data = resp.json()
        articles = data.get("items", [{}])[0].get("articles", [])
        for art in articles[:60]:
            title = str(art.get("article", "")).replace("_", " ").strip()
            if not title or title.startswith(("Main Page", "Special:", "Wikipedia:", "Portal:", "File:")):
                continue
            items.append(
                {
                    "title": title,
                    "context": f"Wikipedia top views ({art.get('views', 0)} views)",
                    "source": "wikipedia_top",
                }
            )
    except Exception:
        pass
    return items


def fetch_youtube_trending(cfg: dict[str, Any], quota: QuotaTracker, region_code: str = "IN") -> list[dict[str, Any]]:
    """Fetch YouTube mostPopular video titles if YOUTUBE_API_KEY is configured."""
    api_key = get_secret("YOUTUBE_API_KEY")
    if not api_key:
        return []

    quota.check_youtube(1)
    url = "https://www.googleapis.com/youtube/v3/videos"
    params = {
        "part": "snippet",
        "chart": "mostPopular",
        "regionCode": region_code,
        "maxResults": 25,
        "key": api_key,
    }
    items: list[dict[str, Any]] = []
    try:
        resp = requests.get(url, params=params, timeout=12)
        quota.record_youtube(1)
        if resp.status_code != 200:
            return items
        for vid in resp.json().get("items", []):
            snip = vid.get("snippet", {})
            title = (snip.get("title") or "").strip()
            if title:
                items.append(
                    {
                        "title": title,
                        "context": (snip.get("description") or "")[:200],
                        "source": "youtube_trending",
                    }
                )
    except Exception:
        pass
    return items


def list_queued_topics(cfg: dict[str, Any]) -> list[str]:
    """Return active (uncommented) queued topics from topics.txt."""
    qpath = resolve_path(cfg["topic"].get("queue_file", "topics.txt"))
    if not qpath.exists():
        return []
    items: list[str] = []
    for raw in qpath.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        items.append(line)
    return items


def add_queued_topic(cfg: dict[str, Any], topic_text: str) -> Path:
    """Append a new topic to topics.txt if valid and not already queued."""
    clean = " ".join(topic_text.split()).strip()
    if not clean:
        raise ValueError("Topic cannot be empty.")
    blocked = list(cfg["topic"].get("blocked_keywords", []))
    if _is_blocked(clean, blocked):
        raise ValueError(f"Topic violates safety rules: {clean}")
    qpath = resolve_path(cfg["topic"].get("queue_file", "topics.txt"))
    qpath.parent.mkdir(parents=True, exist_ok=True)
    if not qpath.exists():
        qpath.write_text("# Add one topic per line below.\n", encoding="utf-8")
    existing = {_normalize_topic(t) for t in list_queued_topics(cfg)}
    if _normalize_topic(clean) not in existing:
        content = qpath.read_text(encoding="utf-8")
        if content and not content.endswith("\n"):
            content += "\n"
        qpath.write_text(content + clean + "\n", encoding="utf-8")
    return qpath


def mark_queued_topic_done(cfg: dict[str, Any], topic_text: str) -> None:
    """Comment out a completed queued topic in topics.txt so it will not repeat."""
    qpath = resolve_path(cfg["topic"].get("queue_file", "topics.txt"))
    if not qpath.exists():
        return
    target = _normalize_topic(topic_text)
    today = datetime.now().strftime("%Y-%m-%d")
    out_lines: list[str] = []
    marked = False
    for raw in qpath.read_text(encoding="utf-8").splitlines():
        stripped = raw.strip()
        if not marked and stripped and not stripped.startswith("#") and _normalize_topic(stripped) == target:
            out_lines.append(f"# [done {today}] {stripped}")
            marked = True
        else:
            out_lines.append(raw)
    if marked:
        qpath.write_text("\n".join(out_lines) + "\n", encoding="utf-8")


def select_topic(
    cfg: dict[str, Any],
    override_topic: str | None = None,
    record_history: bool = True,
    logger=None,
) -> dict[str, Any]:
    """Select one safe, non-repeated topic: manual override > topics.txt queue > trending wildcard."""
    log = logger or setup_logger("topic")
    tcfg = cfg["topic"]
    history_file = tcfg.get("history_file", "data/history.json")
    history: list[dict[str, Any]] = read_json(history_file, default=[]) or []
    seen_norm = {_normalize_topic(h.get("topic", "")) for h in history}
    seen_norm.update({_normalize_topic(h.get("source_trend", "")) for h in history if h.get("source_trend")})

    blocked = list(tcfg.get("blocked_keywords", []))

    if override_topic:
        if _is_blocked(override_topic, blocked):
            raise ValueError(f"Override topic violates safety rules: {override_topic}")
        chosen = {
            "topic": override_topic.strip(),
            "source_trend": override_topic.strip(),
            "source": "manual_override",
            "category": "custom",
            "angle": override_topic.strip(),
        }
        if record_history:
            history.append({"topic": chosen["topic"], "source_trend": chosen["source_trend"], "at": datetime.now().isoformat()})
            write_json(history_file, history)
        return chosen

    # Check user's topic queue (topics.txt) before falling back to trending wildcard
    for queued in list_queued_topics(cfg):
        if _is_blocked(queued, blocked):
            log.warning("Skipping blocked queued topic: %s", queued)
            continue
        if _normalize_topic(queued) in seen_norm:
            log.info("Skipping already-used queued topic: %s", queued)
            continue
        chosen = {
            "topic": queued,
            "source_trend": queued,
            "source": "topic_queue",
            "category": "queued",
            "reason": "Picked from topics.txt queue.",
        }
        if record_history:
            history.append(
                {
                    "topic": chosen["topic"],
                    "source_trend": chosen["source_trend"],
                    "source": chosen["source"],
                    "at": datetime.now().isoformat(),
                }
            )
            write_json(history_file, history)
        log.info("Selected topic from queue (topics.txt): %s", chosen["topic"])
        return chosen

    region = str(tcfg.get("region_code", cfg["channel"].get("region_code", "IN")))
    quota = QuotaTracker(cfg)
    raw_candidates: list[dict[str, Any]] = []
    sources_enabled = set(tcfg.get("sources", []))

    if "google_trends_rss" in sources_enabled:
        raw_candidates.extend(fetch_google_trends_rss(region))
    if "wikipedia_top" in sources_enabled:
        raw_candidates.extend(fetch_wikipedia_top(2))
    if "youtube_trending" in sources_enabled:
        raw_candidates.extend(fetch_youtube_trending(cfg, quota, region))

    filtered: list[dict[str, Any]] = []
    local_seen: set[str] = set()
    for c in raw_candidates:
        title = c["title"].strip()
        norm = _normalize_topic(title)
        if not norm or norm in seen_norm or norm in local_seen:
            continue
        if _is_too_similar(title, history):
            continue
        if _is_blocked(f"{title} {c.get('context', '')}", blocked):
            continue
        local_seen.add(norm)
        filtered.append(c)

    if not filtered:
        raise RuntimeError("No safe, non-repeated trending candidates found from free sources.")

    # Shuffle so wildcard picks varied fresh topics across runs instead of defaulting to rank #1
    random.shuffle(filtered)
    sample_pool = filtered[:35]
    log.info("Collected %d filtered candidates (from %d raw); shuffled pool=%d.", len(filtered), len(raw_candidates), len(sample_pool))

    recent_history = [h.get("topic", "") for h in history[-20:] if h.get("topic")]
    avoid_block = ""
    if recent_history:
        avoid_block = "\nALREADY CREATED (DO NOT repeat or pick closely related subjects):\n- " + "\n- ".join(recent_history)

    # Ask LLM to pick a fresh, varied business/history/science story topic
    llm = LLMClient(cfg, quota=quota)
    cand_lines = "\n".join(
        f"{i + 1}. [{c['source']}] {c['title']} — {c.get('context', '')[:120]}"
        for i, c in enumerate(sample_pool)
    )
    prompt = f"""You are selecting ONE fresh topic for a 50-second calm animated business/history/science explainer Short.
Candidates (shuffled trending in {region} / Wikipedia):
{cand_lines}
{avoid_block}

STRICT RULES:
1. Prefer business, history, science, technology, inventions, economics, or notable public journeys.
2. NEVER pick breaking tragedies, deaths, crime, politics/elections, medical claims, adult content, private individuals, or minors.
3. NEVER pick anything already created above or overly similar to recent runs—aim for variety across domains.
4. Frame the chosen candidate as a clear, encyclopedic, factual story topic suitable for researching reputable public sources.

Return ONLY valid JSON:
{{
  "index": <1-based integer from candidate list>,
  "topic": "<clean researchable topic title, e.g. 'How ISRO built the Mangalyaan Mars mission'>",
  "category": "<business|history|science|technology|people>",
  "reason": "<1 sentence why this fits and is safe>"
}}"""

    choice = llm.generate_json(prompt)
    idx = max(1, min(len(sample_pool), int(choice.get("index", 1)))) - 1
    picked_raw = sample_pool[idx]
    topic_text = str(choice.get("topic") or picked_raw["title"]).strip()

    if _is_blocked(topic_text, blocked) or _normalize_topic(topic_text) in seen_norm or _is_too_similar(topic_text, history):
        raise RuntimeError(f"Selected topic failed safety or repeat check: {topic_text}")

    chosen = {
        "topic": topic_text,
        "source_trend": picked_raw["title"],
        "source": picked_raw["source"],
        "category": choice.get("category", "history"),
        "reason": choice.get("reason", ""),
    }

    if record_history:
        history.append(
            {
                "topic": chosen["topic"],
                "source_trend": chosen["source_trend"],
                "source": chosen["source"],
                "at": datetime.now().isoformat(),
            }
        )
        write_json(history_file, history)

    log.info("Selected topic: %s (from %s)", chosen["topic"], chosen["source"])
    return chosen


def main() -> None:
    parser = argparse.ArgumentParser(description="Pick a safe, non-repeated topic (queue or trending wildcard).")
    parser.add_argument("--topic", type=str, default=None, help="Manual override topic")
    parser.add_argument("--add", type=str, default=None, help="Add a topic to topics.txt queue")
    parser.add_argument("--list", action="store_true", help="List queued topics in topics.txt")
    parser.add_argument("--no-history", action="store_true", help="Do not write to history.json")
    args = parser.parse_args()

    cfg = load_config()
    if args.add:
        qpath = add_queued_topic(cfg, args.add)
        print(f"Added to {qpath}: {args.add}")
        return
    if args.list:
        queued = list_queued_topics(cfg)
        if not queued:
            print("Queue is empty (next run will pick a trending wildcard topic).")
        else:
            for i, t in enumerate(queued, start=1):
                print(f"{i}. {t}")
        return

    result = select_topic(cfg, override_topic=args.topic, record_history=not args.no_history)
    print(result)


if __name__ == "__main__":
    main()

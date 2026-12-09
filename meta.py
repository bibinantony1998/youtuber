"""Stage 5 Module 8: YouTube metadata generator (title <70 chars + #Shorts, cited description, AI disclosure, tags)."""

from __future__ import annotations

import argparse
from typing import Any

from core.config import load_config, read_json, write_json
from core.llm import LLMClient
from core.logging_utils import setup_logger
from core.quota import QuotaTracker


def _fit_short_title(raw_title: str, max_len: int = 70) -> str:
    clean = " ".join(raw_title.replace("#Shorts", "").replace("#shorts", "").split()).strip(" -:|")
    suffix = " #Shorts"
    if len(clean) + len(suffix) <= max_len:
        return f"{clean}{suffix}"
    trimmed = clean[: max_len - len(suffix) - 1].rsplit(" ", 1)[0].rstrip(" -:,")
    if not trimmed:
        trimmed = clean[: max_len - len(suffix)]
    return f"{trimmed}{suffix}"


def generate_metadata(
    script_data: dict[str, Any],
    research_data: dict[str, Any],
    out_path: str,
    cfg: dict[str, Any],
    logger=None,
) -> dict[str, Any]:
    """Build title, source-cited description with AI disclosure, and tags JSON."""
    log = logger or setup_logger("meta")
    topic = script_data.get("topic") or research_data.get("topic", "History Story")
    hook = script_data.get("hook_summary") or script_data["scenes"][0]["narration"]

    llm = LLMClient(cfg, quota=QuotaTracker(cfg))
    prompt = f"""Generate YouTube Shorts metadata for this factual business/history/science explainer video.
Topic: {topic}
Hook: {hook}

Requirements:
- Title MUST be punchy, accurate, and under 58 characters (we will append " #Shorts" to keep total under 70 chars).
- Summary: 2 calm, informative sentences for the YouTube description.
- Tags: 8 to 12 relevant search tags (no # symbols in tags).

Return ONLY valid JSON:
{{
  "title": "<under 58 chars>",
  "summary": "<2 sentences>",
  "tags": ["tag1", "tag2"]
}}"""

    gen = llm.generate_json(prompt)
    title = _fit_short_title(str(gen.get("title") or topic), max_len=70)

    sources = research_data.get("sources", [])
    source_lines = "\n".join(f"- {s.get('title', 'Source')}: {s['url']}" for s in sources)
    disclosure = cfg["channel"].get(
        "ai_disclosure_line",
        "Narration and visuals in this Short were generated with automated AI-assisted tools based on cited public sources.",
    )
    summary = str(gen.get("summary") or f"The true story behind {topic}.").strip()

    description = (
        f"{summary}\n\n"
        f"Sources:\n{source_lines}\n\n"
        f"Disclosure: {disclosure}\n\n"
        f"#Shorts #Explainer #History"
    )

    tags = [str(t).lstrip("#").strip() for t in gen.get("tags", []) if str(t).strip()]
    for base_tag in ("Shorts", "YouTubeShorts", "Explainer", "Storytelling"):
        if base_tag not in tags:
            tags.append(base_tag)

    meta = {
        "title": title,
        "description": description,
        "tags": tags[:15],
        "category_id": "27",  # Education
        "default_language": cfg["channel"].get("language", "en"),
        "altered_or_synthetic_content": bool(cfg["channel"].get("altered_or_synthetic_content", True)),
    }
    saved = write_json(out_path, meta)
    log.info("Metadata saved: '%s' (%d chars) -> %s", title, len(title), saved)
    return meta


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate YouTube Shorts metadata JSON.")
    parser.add_argument("--script", type=str, required=True, help="Path to script.json")
    parser.add_argument("--research", type=str, required=True, help="Path to research.json")
    parser.add_argument("--out", type=str, default="output/meta.json", help="Output meta.json path")
    args = parser.parse_args()

    cfg = load_config()
    meta = generate_metadata(read_json(args.script), read_json(args.research), args.out, cfg)
    print(f"Meta ready: {meta['title']}")


if __name__ == "__main__":
    main()

"""Stage 4 Module 3: Scene-by-scene factual script generator grounded strictly in research."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from core.assets import (
    BACKGROUNDS,
    CHARACTER_ACTIONS,
    CHARACTERS,
    EXPRESSIONS,
    PROPS,
    ensure_asset_kit,
)
from core.config import load_config, read_json, resolve_path, write_json
from core.llm import LLMClient
from core.logging_utils import setup_logger
from core.quota import QuotaTracker

VALID_BGS = [b["id"] for b in BACKGROUNDS]
VALID_CHARS = [c.id for c in CHARACTERS]
VALID_EXPRS = list(EXPRESSIONS)
VALID_PROPS = list(PROPS)
VALID_ACTIONS = list(CHARACTER_ACTIONS)


def _sanitize_two_lines(text: str, max_chars: int = 26) -> str:
    words = " ".join((text or "").replace("\n", " ").split()).split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip() if cur else w
        if len(cand) <= max_chars:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w[:max_chars]
            if len(lines) == 2:
                break
    if cur and len(lines) < 2:
        lines.append(cur)
    return "\n".join(lines[:2])


def generate_script(
    research_data: dict[str, Any],
    out_path: str | Path,
    cfg: dict[str, Any],
    feedback: str | None = None,
    prior_script: dict[str, Any] | None = None,
    logger=None,
) -> dict[str, Any]:
    """Generate an 8-12 scene JSON script strictly from verified research facts."""
    log = logger or setup_logger("script")
    scfg = cfg["script"]
    ensure_asset_kit(cfg["paths"]["assets_dir"])

    topic = research_data["topic"]
    facts = research_data.get("facts", [])
    sources = research_data.get("sources", [])
    valid_source_ids = {int(s["id"]) for s in sources}

    facts_block = "\n".join(
        f"- [sources={f.get('source_ids', [])}] {f['fact']} (evidence: {f.get('evidence_snippet', '')})"
        for f in facts
    )

    feedback_block = ""
    if feedback and prior_script:
        feedback_block = f"""
PREVIOUS DRAFT FAILED FACT VERIFICATION WITH THESE ISSUES:
{feedback}

PRIOR SCRIPT TO FIX (keep valid scenes, fix ONLY the flagged factual issues and any awkward grammar):
{__import__('json').dumps(prior_script, ensure_ascii=False)}
"""

    prompt = f"""Write a 45 to 55 second YouTube Shorts cartoon explainer script about: "{topic}".
{feedback_block}
USE ONLY THE VERIFIED FACTS BELOW. If a claim, number, or date is NOT in these facts, DO NOT include it.
NEVER invent quotes or put words into a real person's mouth.
NEVER merge later achievements into an earlier founding purpose (keep chronology accurate).
Use standard digits for years/numbers (e.g., 1991, 50%) so they match the research sources.

VERIFIED FACTS:
{facts_block}

AVAILABLE ASSETS (use ONLY these exact IDs):
- background_id: {VALID_BGS}
- character id: {VALID_CHARS}
- expression: {VALID_EXPRS}
- action (character movement animation): {VALID_ACTIONS}
- prop: {VALID_PROPS} (or null)

STRUCTURE RULES:
- Between {scfg.get('min_scenes', 8)} and {scfg.get('max_scenes', 12)} scenes (aim for 10 scenes).
- Scene 1 MUST be an ultra-short hook playable in under 2 seconds: STRICTLY 5 to 8 words MAX (example length: "One diner meeting sparked a five-trillion-dollar giant.").
- Scenes 2 through end: STRICTLY 10 to 14 words per scene.
- Total narration across all scenes: STRICTLY 105 to 122 words total (so speech finishes in 45-54 seconds, well under 60s).
- Keep Scene 1-N visually varied: switch characters (1, 2, or up to 3 characters for lively scenes), expressions, movement actions, props, and backgrounds naturally across scenes.
- Vary `action` across scenes (walk_in_left, walk_in_right, bounce, jump_celebrate, talk_nod, pace, lean_in, shake_head, slide_swap, wave_sway, entrance_pop, float_bob) so characters move dynamically!
- Each scene's on_screen_text: <= 2 short lines, <= 26 characters per line.
- Each scene must include `claims` listing every factual claim/number/date in that scene and its exact `source_ids` from the facts above. Drop any claim that lacks a source_id.
- Output STRICT, VALID JSON with double-quoted keys and NO trailing commas.

Return ONLY valid JSON:
{{
  "topic": "{topic}",
  "hook_summary": "<1-line hook>",
  "scenes": [
    {{
      "id": 1,
      "date_label": "<short upper label or year, max 20 chars>",
      "background_id": "<valid background_id>",
      "characters": [
        {{"id": "<valid char id>", "expression": "<valid expression>", "action": "<valid action>", "position": "center"}}
      ],
      "prop": "<valid prop or null>",
      "on_screen_text": "<max 2 lines, <=26 chars each>",
      "narration": "<calm storytelling sentence>",
      "claims": [
        {{"claim": "<fact stated>", "source_ids": [1], "numbers_or_dates": []}}
      ]
    }}
  ]
}}"""

    llm = LLMClient(cfg, quota=QuotaTracker(cfg))
    data = llm.generate_json(prompt)
    scenes = data.get("scenes", [])

    # Auto-tighten once if hook > 10 words or total narration > 110 words (keeps spoken duration ~45-55s)
    if scenes:
        hook_wc = len(str(scenes[0].get("narration", "")).split())
        total_wc = sum(len(str(s.get("narration", "")).split()) for s in scenes)
        if hook_wc > 10 or total_wc > 110:
            log.info("Tightening script length (hook=%d words, total=%d words)...", hook_wc, total_wc)
            tighten_prompt = f"""Tighten ONLY the `narration` and `on_screen_text` in this JSON script while keeping EVERY sentence natural, grammatical, and 100% factually faithful to the `claims`:
- Scene 1 `narration`: MUST be 5 to 8 complete, grammatical words (under 2 seconds).
- Scenes 2-N `narration`: 8 to 11 words each.
- Total narration words across ALL scenes: 85 to 105 words MAX.
- NEVER invent numbers/facts, NEVER merge distinct eras or founding purposes, and NEVER remove `claims`.

INPUT JSON:
{__import__('json').dumps(data, ensure_ascii=False)}

Return ONLY valid JSON with the exact same schema."""
            data = llm.generate_json(tighten_prompt)
            scenes = data.get("scenes", [])

    min_s = int(scfg.get("min_scenes", 8))
    max_s = int(scfg.get("max_scenes", 12))
    if not (min_s <= len(scenes) <= max_s):
        raise ValueError(f"Script scene count {len(scenes)} outside required range [{min_s}, {max_s}].")

    cleaned_scenes: list[dict[str, Any]] = []
    for idx, sc in enumerate(scenes, start=1):
        bg = sc.get("background_id")
        if bg not in VALID_BGS:
            bg = "abstract_timeline"

        chars_out = []
        for ch in (sc.get("characters") or [{"id": "maya", "expression": "neutral", "position": "center"}])[:3]:
            cid = ch.get("id") if ch.get("id") in VALID_CHARS else "maya"
            expr = ch.get("expression") if ch.get("expression") in VALID_EXPRS else "neutral"
            pos = ch.get("position") if ch.get("position") in ("left", "center", "right") else "center"
            action = ch.get("action") if ch.get("action") in VALID_ACTIONS else "float_bob"
            chars_out.append({"id": cid, "expression": expr, "action": action, "position": pos})

        prop = sc.get("prop")
        if prop not in VALID_PROPS:
            prop = None

        claims_out = []
        for cl in sc.get("claims", []):
            sids = [int(x) for x in cl.get("source_ids", []) if int(x) in valid_source_ids]
            if sids:
                claims_out.append(
                    {
                        "claim": str(cl.get("claim", "")).strip(),
                        "source_ids": sids,
                        "numbers_or_dates": [str(n) for n in cl.get("numbers_or_dates", [])],
                    }
                )

        cleaned_scenes.append(
            {
                "id": idx,
                "date_label": str(sc.get("date_label", "")).strip()[:24],
                "background_id": bg,
                "characters": chars_out,
                "prop": prop,
                "on_screen_text": _sanitize_two_lines(str(sc.get("on_screen_text", "")), int(scfg.get("max_chars_per_line", 26))),
                "narration": " ".join(str(sc.get("narration", "")).split()),
                "claims": claims_out,
            }
        )

    result = {
        "run_id": research_data.get("run_id", ""),
        "topic": topic,
        "hook_summary": data.get("hook_summary", ""),
        "scenes": cleaned_scenes,
    }
    written = write_json(out_path, result)
    word_count = sum(len(s["narration"].split()) for s in cleaned_scenes)
    log.info("Script generated: %d scenes, %d words -> %s", len(cleaned_scenes), word_count, written)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate scene-by-scene JSON script from research JSON.")
    parser.add_argument("--research", type=str, required=True, help="Path to research/<run_id>.json")
    parser.add_argument("--out", type=str, default="output/test_script.json", help="Output script JSON")
    args = parser.parse_args()

    cfg = load_config()
    research_data = read_json(args.research)
    if not research_data:
        raise FileNotFoundError(f"Research file not found: {args.research}")
    res = generate_script(research_data, args.out, cfg)
    print(f"Script ready: {len(res['scenes'])} scenes.")


if __name__ == "__main__":
    main()

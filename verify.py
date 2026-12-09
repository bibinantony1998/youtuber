"""Stage 4 Module 4: Second-pass factual verification against research sources."""

from __future__ import annotations

import argparse
import re
from typing import Any

from core.config import load_config, read_json, write_json
from core.llm import LLMClient
from core.logging_utils import setup_logger
from core.quota import QuotaTracker


class VerificationError(RuntimeError):
    """Raised when script contains unsupported claims, unverified numbers, or invented quotes."""


def _extract_numbers(text: str) -> list[str]:
    cleaned = text.replace(",", "")
    return re.findall(r"\b\d+(?:\.\d+)?\b", cleaned)


def verify_script(
    script_data: dict[str, Any],
    research_data: dict[str, Any],
    cfg: dict[str, Any],
    out_report: str | None = None,
    logger=None,
) -> dict[str, Any]:
    """Verify every claim, number, date, and quote in script_data against research_data."""
    log = logger or setup_logger("verify")
    scfg = cfg["script"]
    scenes = script_data.get("scenes", [])
    sources = research_data.get("sources", [])
    facts = research_data.get("facts", [])

    if not (int(scfg.get("min_scenes", 8)) <= len(scenes) <= int(scfg.get("max_scenes", 12))):
        raise VerificationError(f"Scene count {len(scenes)} outside valid range.")

    # Build searchable normalized research corpus
    source_texts = {int(s["id"]): (s.get("text", "") + " " + s.get("title", "")).replace(",", "") for s in sources}
    all_research_blob = (" ".join(source_texts.values()) + " " + " ".join(f.get("fact", "") for f in facts)).replace(",", "")

    issues: list[str] = []

    # 1. Deterministic structural, citation, numeric, and quote checks
    first_words = len((scenes[0].get("narration") or "").split())
    if first_words > 12:
        issues.append(f"Scene 1 hook is too long ({first_words} words; keep <= 12 words for first 2 seconds).")

    for sc in scenes:
        sid = sc.get("id")
        on_screen = sc.get("on_screen_text", "")
        if len(on_screen.splitlines()) > int(scfg.get("max_on_screen_lines", 2)):
            issues.append(f"Scene {sid} on_screen_text exceeds 2 lines.")

        claims = sc.get("claims", [])
        if not claims:
            issues.append(f"Scene {sid} has no cited claims.")
            continue

        cited_ids = {int(c_id) for cl in claims for c_id in cl.get("source_ids", []) if int(c_id) in source_texts}
        if not cited_ids:
            issues.append(f"Scene {sid} claims lack valid source_ids.")

        # Every number/date in narration or on-screen text must exist in the research corpus
        combined_text = f"{sc.get('narration', '')} {sc.get('date_label', '')} {on_screen}"
        for num in _extract_numbers(combined_text):
            if num not in all_research_blob:
                issues.append(f"Scene {sid} mentions number '{num}' not found in research sources.")

        # Detect any multi-word quoted speech not present verbatim in research sources
        for quote in re.findall(r'"([^"]{10,})"', sc.get("narration", "")):
            if quote.lower() not in all_research_blob.lower():
                issues.append(f"Scene {sid} contains unverified quoted speech: \"{quote}\"")

    if issues:
        report = {
            "passed": False,
            "issue_count": len(issues),
            "issues": issues,
            "audit_notes": "Failed deterministic factual verification.",
        }
        if out_report:
            write_json(out_report, report)
        log.error("Verification FAILED deterministically with %d issue(s): %s", len(issues), issues)
        raise VerificationError("Script verification failed:\n- " + "\n- ".join(issues))

    # 2. LLM second-pass semantic verification
    sources_digest = "\n\n".join(
        f"[SOURCE {s['id']}] {s['url']}\n{s.get('text', '')}" for s in sources
    )
    script_digest = "\n".join(
        f"Scene {s['id']}: date_label='{s.get('date_label', '')}' | screen='{s.get('on_screen_text', '')}' | "
        f"narration='{s.get('narration', '')}' | claims={s.get('claims', [])}"
        for s in scenes
    )

    audit_prompt = f"""You are a strict fact-checking auditor. Compare EVERY statement, number, date, entity, and cause-effect claim in the SCRIPT against the RESEARCH SOURCES.

RESEARCH SOURCES:
{sources_digest}

SCRIPT TO AUDIT:
{script_digest}

Flag ANY statement that:
1. Adds numbers, dates, or statistics not in the sources.
2. Attributes a spoken quote to someone when not verbatim in sources.
3. Exaggerates or introduces unverified facts beyond the sources.

Return ONLY valid JSON:
{{
  "passed": true or false,
  "unsupported_claims": [
    {{"scene_id": 1, "issue": "<specific unsupported claim>"}}
  ],
  "notes": "<brief summary>"
}}"""

    llm = LLMClient(cfg, quota=QuotaTracker(cfg))
    audit = llm.generate_json(audit_prompt)
    if not audit.get("passed", False):
        for u in audit.get("unsupported_claims", []):
            issues.append(f"Audit Scene {u.get('scene_id')}: {u.get('issue')}")
        if not audit.get("unsupported_claims"):
            issues.append(f"Audit failed: {audit.get('notes', 'unspecified reason')}")

    report = {
        "passed": len(issues) == 0,
        "issue_count": len(issues),
        "issues": issues,
        "audit_notes": audit.get("notes", ""),
    }
    if out_report:
        write_json(out_report, report)

    if issues:
        log.error("Verification FAILED with %d issue(s): %s", len(issues), issues)
        raise VerificationError("Script verification failed:\n- " + "\n- ".join(issues))

    log.info("Verification PASSED (%d scenes verified against %d sources).", len(scenes), len(sources))
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify script JSON against research JSON.")
    parser.add_argument("--script", type=str, required=True, help="Path to script JSON")
    parser.add_argument("--research", type=str, required=True, help="Path to research JSON")
    parser.add_argument("--out", type=str, default=None, help="Optional verification report JSON")
    args = parser.parse_args()

    cfg = load_config()
    script_data = read_json(args.script)
    research_data = read_json(args.research)
    if not script_data or not research_data:
        raise FileNotFoundError("Missing script or research JSON file.")
    report = verify_script(script_data, research_data, cfg, out_report=args.out)
    print(f"Verification PASSED: {report['audit_notes']}")


if __name__ == "__main__":
    main()

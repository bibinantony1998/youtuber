"""Unit tests for safety rules, quota enforcement, asset kit, verification, and metadata."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.assets import ensure_asset_kit
from core.config import load_config
from core.quota import QuotaExceededError, QuotaTracker
from core.settings_helper import save_credentials
from meta import _fit_short_title
from run import _already_ran_today, _classify_quota_pause, _mark_ran_today, _safe_video_stem, _unique_dest_path, pipeline_lock
from topic import _is_blocked, _is_too_similar, _normalize_topic, add_queued_topic, list_queued_topics, mark_queued_topic_done, record_topic_history, select_topic
from upload import get_effective_privacy
from verify import VerificationError, verify_script


def test_asset_kit_counts() -> None:
    manifest = ensure_asset_kit("assets")
    assert len(manifest["characters"]) == 8
    assert len(manifest["expressions"]) == 6
    assert len(manifest["backgrounds"]) == 18
    assert len(manifest["props"]) == 12


def test_quota_enforcement(tmp_path: Path) -> None:
    cfg = load_config()
    cfg["quota"]["state_file"] = str(tmp_path / "quota.json")
    cfg["quota"]["daily_llm_requests_limit"] = 2
    cfg["quota"]["daily_youtube_units_limit"] = 2000

    qt = QuotaTracker(cfg)
    qt.check_llm(1)
    qt.record_llm(2)
    with pytest.raises(QuotaExceededError):
        qt.check_llm(1)

    qt.check_youtube(1600)
    qt.record_youtube(1600)
    with pytest.raises(QuotaExceededError):
        qt.check_youtube(500)


def test_topic_safety_and_normalization() -> None:
    cfg = load_config()
    blocked = cfg["topic"]["blocked_keywords"]
    assert _is_blocked("Local election results announced", blocked)
    assert _is_blocked("Celebrity death shocks fans", blocked)
    assert not _is_blocked("How UPI reshaped digital payments in India", blocked)
    assert _normalize_topic("ISRO's Chandrayaan-3!") == "isro s chandrayaan 3"


def test_title_length_and_shorts_tag() -> None:
    long_title = "A Very Long Historical Business Story About Container Shipping And Global Trade Economics"
    fitted = _fit_short_title(long_title, max_len=70)
    assert len(fitted) <= 70
    assert fitted.endswith("#Shorts")


def test_force_private_first_20_runs(tmp_path: Path) -> None:
    cfg = load_config()
    counter = tmp_path / "counter.json"
    cfg["paths"]["run_counter_file"] = str(counter)
    cfg["channel"]["publish_mode"] = "public"
    cfg["channel"]["force_private_until_run"] = 20

    counter.write_text(json.dumps({"completed_uploads": 0}), encoding="utf-8")
    privacy, run_num = get_effective_privacy(cfg)
    assert privacy == "private"
    assert run_num == 1

    counter.write_text(json.dumps({"completed_uploads": 19}), encoding="utf-8")
    privacy, run_num = get_effective_privacy(cfg)
    assert privacy == "private"
    assert run_num == 20

    counter.write_text(json.dumps({"completed_uploads": 20}), encoding="utf-8")
    privacy, run_num = get_effective_privacy(cfg)
    assert privacy == "public"
    assert run_num == 21

    cfg["channel"]["force_private_until_run"] = 0
    counter.write_text(json.dumps({"completed_uploads": 0}), encoding="utf-8")
    privacy, run_num = get_effective_privacy(cfg)
    assert privacy == "public"
    assert run_num == 1

    privacy_ov, _ = get_effective_privacy(cfg, privacy_override="private")
    assert privacy_ov == "private"


def test_verify_rejects_unverified_number() -> None:
    cfg = load_config()
    research = {
        "sources": [{"id": 1, "title": "Test", "url": "https://example.org", "text": "Founded in 1956 with 58 containers."}],
        "facts": [{"fact": "Founded in 1956 with 58 containers.", "source_ids": [1]}],
    }
    scenes = [
        {
            "id": i,
            "date_label": "1956",
            "on_screen_text": "58 boxes",
            "narration": "In 1956, 58 boxes sailed." if i != 3 else "In 1999, 999 boxes sailed.",
            "claims": [{"claim": "test", "source_ids": [1]}],
        }
        for i in range(1, 9)
    ]
    with pytest.raises(VerificationError, match="1999"):
        verify_script({"scenes": scenes}, research, cfg)


def test_pipeline_lock_prevents_overlap(tmp_path: Path) -> None:
    lock_file = tmp_path / "pipeline.lock"
    with pipeline_lock(lock_file):
        with pytest.raises(RuntimeError, match="already active"):
            with pipeline_lock(lock_file):
                pass


def test_daily_once_state_prevents_duplicate_same_day(tmp_path: Path) -> None:
    state_file = tmp_path / "daily_state.json"
    assert not _already_ran_today(state_file)
    _mark_ran_today(state_file, "run_123")
    assert _already_ran_today(state_file)


def test_topic_queue_priority_and_completion(tmp_path: Path) -> None:
    cfg = load_config()
    qfile = tmp_path / "topics.txt"
    hfile = tmp_path / "history.json"
    cfg["topic"]["queue_file"] = str(qfile)
    cfg["topic"]["history_file"] = str(hfile)

    assert list_queued_topics(cfg) == []
    add_queued_topic(cfg, "How UPI works in India")
    add_queued_topic(cfg, "History of ISRO")
    assert list_queued_topics(cfg) == ["How UPI works in India", "History of ISRO"]

    picked = select_topic(cfg, record_history=False)
    assert picked["topic"] == "How UPI works in India"
    assert picked["source"] == "topic_queue"

    mark_queued_topic_done(cfg, picked["topic"])
    assert list_queued_topics(cfg) == ["History of ISRO"]

    picked2 = select_topic(cfg, record_history=False)
    assert picked2["topic"] == "History of ISRO"


def test_safe_video_filename_from_title(tmp_path: Path) -> None:
    stem = _safe_video_stem("How UPI/QR: Built India's Future? #Shorts", fallback="short_1")
    assert stem == "How UPI QR Built India's Future"
    p1 = _unique_dest_path(tmp_path, stem)
    assert p1.name == "How UPI QR Built India's Future.mp4"
    p1.write_bytes(b"x")
    p2 = _unique_dest_path(tmp_path, stem)
    assert p2.name == "How UPI QR Built India's Future (2).mp4"


def test_settings_helper_rejects_invalid_oauth_json(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text('{"foo": "bar"}', encoding="utf-8")
    with pytest.raises(ValueError, match="installed"):
        save_credentials(client_secret_src=str(bad))


def test_wildcard_duplicate_detection_and_history(tmp_path: Path) -> None:
    cfg = load_config()
    cfg["topic"]["history_file"] = str(tmp_path / "history.json")
    record_topic_history(
        cfg,
        {"topic": "Meet the Nancy Grace Roman Space Telescope", "source_trend": "Nancy Grace Roman", "source": "wikipedia_top"},
    )
    from core.config import read_json
    hist = read_json(cfg["topic"]["history_file"])
    assert len(hist) == 1
    assert _is_too_similar("Nancy Grace Roman Space Telescope mission", hist)
    assert not _is_too_similar("How container shipping changed global trade", hist)


def test_auto_loop_quota_pause_classification() -> None:
    is_q, wait_s, _ = _classify_quota_pause("Daily LLM request limit reached (120/120). Stopping for today.")
    assert is_q and wait_s >= 60
    is_q2, wait_s2, _ = _classify_quota_pause("429 RESOURCE_EXHAUSTED: rate limit")
    assert is_q2 and wait_s2 == 180
    is_q3, _, _ = _classify_quota_pause("Research failed: only 1 source")
    assert not is_q3

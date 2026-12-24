"""Unit tests for safety rules, quota enforcement, asset kit, verification, and metadata."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.assets import CHARACTER_ACTIONS, EXPRESSIONS, ensure_asset_kit
from core.config import load_config
from core.quota import QuotaExceededError, QuotaTracker
from core.settings_helper import get_status, save_credentials
from meta import _fit_short_title
from render import _compute_character_motion, _default_action_for_expression
from run import _already_ran_today, _classify_quota_pause, _mark_ran_today, _safe_video_stem, _unique_dest_path, pipeline_lock
from topic import _is_blocked, _is_too_similar, _normalize_topic, add_queued_topic, list_queued_topics, mark_queued_topic_done, record_topic_history, select_topic
from upload import get_effective_privacy
from upload_instagram import format_instagram_caption, resolve_instagram_account, upload_reel
from verify import VerificationError, verify_script


def test_asset_kit_counts() -> None:
    manifest = ensure_asset_kit("assets")
    assert len(manifest["characters"]) == 24
    assert len(manifest["expressions"]) == 18
    assert len(manifest["backgrounds"]) == 36
    assert len(manifest["props"]) == 24
    assert manifest["actions"] == CHARACTER_ACTIONS
    assert len(manifest["actions"]) == 12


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

    # Generic LLM framing words ("cultural impact", "career journey", "digital infrastructure") must NOT falsely block unrelated topics
    record_topic_history(
        cfg,
        {"topic": "The Child Star Journey and Cultural Impact of Macaulay Culkin", "source_trend": "Macaulay Culkin", "source": "wikipedia_top"},
    )
    record_topic_history(
        cfg,
        {"topic": "The Evolution and Digital Infrastructure History of YouTube", "source_trend": "YouTube", "source": "wikipedia_top"},
    )
    hist = read_json(cfg["topic"]["history_file"])
    assert not _is_too_similar("The History, Cultural Impact, and Development of The Legend of Zelda Franchise", hist)
    assert not _is_too_similar("The Career Journey and Notable Filmography of Sam Neill", hist)
    assert not _is_too_similar("The History, Purpose, and Technical Evolution of the .xyz Top-Level Domain", hist)
    assert _is_too_similar("The Legacy and Career Journey of Macaulay Culkin", hist)


def test_auto_loop_quota_pause_classification() -> None:
    is_q, wait_s, _ = _classify_quota_pause("Daily LLM request limit reached (120/120). Stopping for today.")
    assert is_q and wait_s >= 60
    is_q2, wait_s2, _ = _classify_quota_pause("429 RESOURCE_EXHAUSTED: rate limit")
    assert is_q2 and wait_s2 == 180
    is_q3, _, _ = _classify_quota_pause("Research failed: only 1 source")
    assert not is_q3


def test_character_motion_and_default_actions() -> None:
    for expr in EXPRESSIONS:
        action = _default_action_for_expression(expr, char_idx=0, scene_idx=1)
        assert action in CHARACTER_ACTIONS

    # walk_in_left starts off-screen and arrives at target_x
    cx_start, *_ = _compute_character_motion("walk_in_left", 0.0, 0.0, 0.0, 0, 540, 1080, False)
    cx_end, *_ = _compute_character_motion("walk_in_left", 1.0, 1.0, 0.5, 0, 540, 1080, False)
    assert cx_start < 0
    assert abs(cx_end - 540.0) < 1.0

    # jump_celebrate lifts upward and shrinks shadow when airborne
    _, oy, _, _, _, _, _, sh_scale = _compute_character_motion("jump_celebrate", 0.14, 0.14, 0.1, 0, 540, 1080, True)
    assert oy < 0
    assert sh_scale < 1.0


def test_instagram_quota_and_caption_formatting(tmp_path: Path) -> None:
    cfg = load_config()
    cfg["quota"]["state_file"] = str(tmp_path / "quota.json")
    cfg["quota"]["daily_instagram_uploads_limit"] = 1
    qt = QuotaTracker(cfg)
    qt.check_instagram(1)
    qt.record_instagram(1)
    with pytest.raises(QuotaExceededError):
        qt.check_instagram(1)

    meta = {
        "title": "How UPI Changed Payments #Shorts",
        "description": "A short factual story.\n\n#Shorts #Explainer",
        "tags": ["UPI", "FinTech", "Shorts", "IndiaPayments"],
    }
    cap = format_instagram_caption(meta)
    assert len(cap) <= 2200
    assert "#Shorts" not in cap
    assert "#Reels" in cap
    assert "#UPI" in cap


def test_instagram_resumable_upload_flow(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import upload_instagram as ig_mod

    class FakeResp:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload
            self.text = json.dumps(payload)

        def json(self):
            return self._payload

    calls: list[tuple[str, str]] = []

    def fake_post(url: str, **kwargs):
        calls.append(("POST", url))
        if url.endswith("/media"):
            return FakeResp(200, {"id": "cont_1", "uri": "https://rupload.facebook.com/ig-api-upload/v21.0/cont_1"})
        if "rupload.facebook.com" in url:
            assert kwargs["headers"]["Authorization"] == "OAuth fake_tok"
            assert int(kwargs["headers"]["file_size"]) > 0
            return FakeResp(200, {"success": True})
        if url.endswith("/media_publish"):
            return FakeResp(200, {"id": "media_99"})
        raise AssertionError(f"Unexpected POST {url}")

    def fake_get(url: str, **kwargs):
        calls.append(("GET", url))
        if "cont_1" in url:
            return FakeResp(200, {"status_code": "FINISHED"})
        if "media_99" in url:
            return FakeResp(200, {"id": "media_99", "permalink": "https://www.instagram.com/reel/ABC123/"})
        if url.endswith("/me/accounts"):
            return FakeResp(200, {"data": [{"id": "p1", "instagram_business_account": {"id": "ig_42", "username": "demo_acct"}}]})
        raise AssertionError(f"Unexpected GET {url}")

    monkeypatch.setattr(ig_mod.requests, "post", fake_post)
    monkeypatch.setattr(ig_mod.requests, "get", fake_get)
    monkeypatch.setenv("INSTAGRAM_ACCESS_TOKEN", "fake_tok")
    monkeypatch.setenv("INSTAGRAM_USER_ID", "ig_42")

    acct = resolve_instagram_account("fake_tok", graph_host="graph.facebook.com")
    assert acct["user_id"] == "ig_42"
    assert acct["username"] == "demo_acct"

    video = tmp_path / "reel.mp4"
    video.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"0" * 1024)
    cfg = load_config()
    cfg["quota"]["state_file"] = str(tmp_path / "quota.json")
    out_json = tmp_path / "ig_res.json"

    res = upload_reel(video, {"title": "Test Reel #Shorts", "description": "Hello world", "tags": ["History"]}, cfg, out_result_path=out_json, poll_interval_sec=0.01)
    assert res["media_id"] == "media_99"
    assert res["url"] == "https://www.instagram.com/reel/ABC123/"
    assert out_json.exists()
    assert any("rupload.facebook.com" in u for m, u in calls if m == "POST")

    status = get_status()
    assert "instagram_connected" in status
    assert "fake_tok" not in json.dumps(status)

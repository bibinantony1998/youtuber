"""Stage 5 Module 10: End-to-end automated YouTube Shorts pipeline orchestrator."""

from __future__ import annotations

import argparse
import fcntl
import re
import shutil
import signal
import socket
import sys
import time
import traceback
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable

from google.auth.exceptions import RefreshError

from captions import generate_captions
from core.config import generate_run_id, load_config, read_json, resolve_path, write_json
from core.logging_utils import send_notification, setup_logger
from core.quota import QuotaExceededError, QuotaTracker
from meta import generate_metadata
from render import render_video
from research import gather_research
from script import generate_script
from topic import mark_queued_topic_done, record_topic_history, select_topic
from upload import upload_short
from upload_instagram import upload_reel
from verify import VerificationError, verify_script
from voice import generate_narration


@contextmanager
def pipeline_lock(lock_path: Path):
    """Prevent two pipeline runs from overlapping via an OS advisory flock."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fh = lock_path.open("w", encoding="utf-8")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        fh.close()
        raise RuntimeError(f"Another pipeline run is already active (lock held: {lock_path}).")
    try:
        fh.write(f"pid={__import__('os').getpid()}\n")
        fh.flush()
        yield
    finally:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        finally:
            fh.close()


def _retry_transient(fn: Callable[[], Any], label: str, logger, attempts: int = 2, delay_sec: float = 4.0) -> Any:
    """Retry transient network/API errors without retrying validation or quota failures."""
    last_exc: Exception | None = None
    for i in range(1, attempts + 1):
        try:
            return fn()
        except (VerificationError, QuotaExceededError, RefreshError, ValueError, FileNotFoundError):
            raise
        except Exception as exc:
            last_exc = exc
            if i < attempts:
                logger.warning("%s failed (attempt %d/%d): %s — retrying in %.1fs...", label, i, attempts, exc, delay_sec)
                time.sleep(delay_sec)
    assert last_exc is not None
    raise last_exc


def _wait_for_network(max_wait_sec: int = 45) -> bool:
    """Wait briefly after laptop boot/wake for network connectivity."""
    deadline = time.monotonic() + max_wait_sec
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("www.googleapis.com", 443), timeout=3):
                return True
        except OSError:
            time.sleep(3)
    return False


def _already_ran_today(state_file: str | Path) -> bool:
    state = read_json(state_file, default={}) or {}
    return state.get("last_success_date") == date.today().isoformat()


def _mark_ran_today(state_file: str | Path, run_id: str) -> None:
    write_json(state_file, {"last_success_date": date.today().isoformat(), "run_id": run_id})


def _safe_video_stem(title: str, fallback: str) -> str:
    """Turn a Short title into a clean, filesystem-safe filename stem."""
    cleaned = re.sub(r"#shorts\b", "", title, flags=re.IGNORECASE)
    cleaned = re.sub(r'[\\/:*?"<>|]+', " ", cleaned)
    cleaned = " ".join(cleaned.split()).strip(" .-_")
    return (cleaned[:80].rstrip(" .-_") or fallback)


def _unique_dest_path(dest_dir: Path, stem: str, ext: str = ".mp4") -> Path:
    candidate = dest_dir / f"{stem}{ext}"
    if not candidate.exists():
        return candidate
    idx = 2
    while (dest_dir / f"{stem} ({idx}){ext}").exists():
        idx += 1
    return dest_dir / f"{stem} ({idx}){ext}"


def run_pipeline(
    dry_run: bool = False,
    override_topic: str | None = None,
    daily_once: bool = False,
    copy_to: str | None = None,
    privacy_override: str | None = None,
    upload_instagram: bool = False,
) -> int:
    code, _ = _run_pipeline_with_reason(
        dry_run=dry_run,
        override_topic=override_topic,
        daily_once=daily_once,
        copy_to=copy_to,
        privacy_override=privacy_override,
        upload_instagram=upload_instagram,
    )
    return code


def _run_pipeline_with_reason(
    dry_run: bool = False,
    override_topic: str | None = None,
    daily_once: bool = False,
    copy_to: str | None = None,
    privacy_override: str | None = None,
    upload_instagram: bool = False,
) -> tuple[int, str]:
    """Execute stages 1-9 in order, logging everything and failing safely before upload."""
    cfg = load_config()
    daily_state_file = cfg["paths"].get("daily_state_file", "data/daily_schedule_state.json")

    if daily_once and _already_ran_today(daily_state_file):
        print(f"Daily run already completed for {date.today().isoformat()}; skipping.")
        return 0, ""

    run_id = generate_run_id()
    log_path = resolve_path(cfg["paths"]["logs_dir"]) / f"{run_id}.log"
    logger = setup_logger(f"run.{run_id}", log_file=log_path)

    out_dir = resolve_path(cfg["paths"]["output_dir"]) / run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    lock_file = resolve_path(cfg["paths"].get("lock_file", "data/pipeline.lock"))

    logger.info("=== Pipeline run started: run_id=%s dry_run=%s daily_once=%s ===", run_id, dry_run, daily_once)
    if daily_once:
        if not _wait_for_network(45):
            logger.warning("Network check timed out after boot wait; attempting pipeline anyway.")

    quota = QuotaTracker(cfg)
    logger.info("Quota status at start: %s", quota.status())

    try:
        with pipeline_lock(lock_file):
            # 1. Topic (defer recording history until render succeeds so failed runs don't lock out a topic)
            topic_info = _retry_transient(
                lambda: select_topic(
                    cfg,
                    override_topic=override_topic,
                    record_history=False,
                    logger=logger,
                ),
                "topic",
                logger,
            )
            topic = topic_info["topic"]
            write_json(out_dir / "topic.json", topic_info)

            # 2. Research (3+ sources)
            anchor = topic_info.get("source_trend")
            research_data = _retry_transient(
                lambda: gather_research(topic, run_id, cfg, anchor_query=anchor, logger=logger),
                "research",
                logger,
            )

            # 3-4. Script + Verify (allow 1 targeted factual revision if verification flags an issue)
            script_path = out_dir / "script.json"
            feedback: str | None = None
            prior_script: dict[str, Any] | None = None
            for attempt in range(2):
                script_data = _retry_transient(
                    lambda fb=feedback, ps=prior_script: generate_script(
                        research_data, script_path, cfg, feedback=fb, prior_script=ps, logger=logger
                    ),
                    "script",
                    logger,
                )
                try:
                    verify_script(
                        script_data,
                        research_data,
                        cfg,
                        out_report=str(out_dir / "verify_report.json"),
                        logger=logger,
                    )
                    break
                except VerificationError as verr:
                    if attempt == 0:
                        logger.warning("Verification failed on draft 1; attempting 1 targeted factual revision...")
                        feedback = str(verr)
                        prior_script = script_data
                    else:
                        raise

            # 5. Voice (Kokoro local TTS)
            voice_res = generate_narration(script_data, out_dir, cfg, logger=logger)

            # 6. Captions (local faster-whisper word timestamps)
            captions_path = out_dir / "captions.json"
            captions_data = generate_captions(voice_res["audio_wav"], captions_path, cfg, logger=logger)

            # 7. Render (1080x1920 MP4 < 60s)
            video_path = out_dir / "video.mp4"
            render_video(
                script_data=script_data,
                output_mp4=video_path,
                cfg=cfg,
                audio_wav=voice_res["audio_wav"],
                scene_timings=voice_res["timings"],
                captions_data=captions_data,
                logger=logger,
            )

            # 8. Metadata
            meta_data = generate_metadata(
                script_data=script_data,
                research_data=research_data,
                out_path=str(out_dir / "meta.json"),
                cfg=cfg,
                logger=logger,
            )

            if copy_to:
                dest_dir = Path(copy_to).expanduser().resolve()
                dest_dir.mkdir(parents=True, exist_ok=True)
                stem = _safe_video_stem(meta_data.get("title", ""), fallback=f"short_{run_id}")
                dest_file = _unique_dest_path(dest_dir, stem, ".mp4")
                shutil.copy2(video_path, dest_file)
                logger.info("Copied rendered Short to %s", dest_file)

            # Record completed topic in history.json for deduplication across both dry-run and upload runs
            record_topic_history(cfg, topic_info)

            if topic_info.get("source") == "topic_queue":
                mark_queued_topic_done(cfg, topic)
                logger.info("Marked queued topic complete in topics.txt: %s", topic)

            # 9. Upload (YouTube Shorts and/or Instagram Reels)
            upload_errors: list[str] = []
            did_upload = False

            if dry_run:
                logger.info("Dry-run enabled: skipping YouTube upload. Output ready at %s", video_path)
            else:
                try:
                    upload_res = _retry_transient(
                        lambda: upload_short(
                            video_path=video_path,
                            meta_data=meta_data,
                            cfg=cfg,
                            out_result_path=out_dir / "upload_result.json",
                            privacy_override=privacy_override,
                            logger=logger,
                        ),
                        "upload",
                        logger,
                    )
                    did_upload = True
                    send_notification(
                        cfg,
                        f"UPLOAD SUCCESS [{run_id}] topic='{topic}' url={upload_res['url']} privacy={upload_res['privacy_status']}",
                    )
                except Exception as exc:
                    upload_errors.append(f"YouTube upload failed: {exc}")
                    logger.error("YouTube upload failed: %s", exc)

            if upload_instagram:
                try:
                    share_to_feed = bool(cfg.get("instagram", {}).get("share_to_feed", True))
                    ig_res = _retry_transient(
                        lambda: upload_reel(
                            video_path=video_path,
                            meta_data=meta_data,
                            cfg=cfg,
                            out_result_path=out_dir / "instagram_result.json",
                            script_data=script_data,
                            share_to_feed=share_to_feed,
                            logger=logger,
                        ),
                        "instagram_upload",
                        logger,
                    )
                    did_upload = True
                    send_notification(
                        cfg,
                        f"INSTAGRAM SUCCESS [{run_id}] topic='{topic}' url={ig_res['url'] or ig_res['media_id']}",
                    )
                except Exception as exc:
                    upload_errors.append(f"Instagram upload failed: {exc}")
                    logger.error("Instagram upload failed: %s", exc)

            if dry_run and not upload_instagram:
                send_notification(
                    cfg,
                    f"DRY-RUN SUCCESS [{run_id}] topic='{topic}' video={video_path}",
                )
                if daily_once:
                    _mark_ran_today(daily_state_file, run_id)
            elif did_upload and not upload_errors:
                _mark_ran_today(daily_state_file, run_id)
            elif upload_errors:
                raise RuntimeError(" | ".join(upload_errors))

            logger.info("Quota status at end: %s", quota.status())
            logger.info("=== Pipeline run completed successfully: %s ===", run_id)
            return 0, ""

    except Exception as exc:
        err_msg = f"RUN FAILED [{run_id}]: {exc}"
        logger.error(err_msg)
        logger.error(traceback.format_exc())
        send_notification(cfg, err_msg)
        print(err_msg, file=sys.stderr)
        return 1, str(exc)


def _seconds_until_next_day_reset() -> int:
    now = datetime.now()
    tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=2, second=0, microsecond=0)
    return max(60, int((tomorrow - now).total_seconds()))


def _classify_quota_pause(err_text: str) -> tuple[bool, int, str]:
    """Return (is_quota_error, wait_seconds, human_reason) for auto-loop recovery."""
    low = err_text.lower()
    if "daily llm request limit" in low or "daily youtube api quota limit" in low or "uploadlimitexceeded" in low or "quotaexceeded" in low:
        return True, _seconds_until_next_day_reset(), "Daily quota exhausted"
    if "429" in low or "resource_exhausted" in low or "quota" in low or "rate limit" in low or "503" in low or "unavailable" in low:
        return True, 180, "API quota/rate limit reached"
    return False, 0, ""


def run_auto_loop(
    dry_run: bool = False,
    copy_to: str | None = None,
    cooldown_sec: int = 30,
    privacy_override: str | None = None,
    upload_instagram: bool = False,
) -> int:
    """Continuously run Wildcard pipeline; pause and auto-resume when LLM or YouTube quota resets."""
    stop_flag = False

    def _handle_sig(signum, frame):
        nonlocal stop_flag
        stop_flag = True
        print("\n[AUTO-LOOP] Stop requested. Exiting cleanly...", flush=True)

    signal.signal(signal.SIGINT, _handle_sig)
    signal.signal(signal.SIGTERM, _handle_sig)

    def _sleep_interruptible(total_sec: int, label: str) -> None:
        end_ts = time.monotonic() + total_sec
        next_report = time.monotonic()
        while not stop_flag and time.monotonic() < end_ts:
            rem = int(max(0, end_ts - time.monotonic()))
            if time.monotonic() >= next_report:
                mins = rem // 60
                secs = rem % 60
                print(f"[AUTO-LOOP PAUSED] {label} — resuming in {mins}m {secs:02d}s...", flush=True)
                next_report = time.monotonic() + 300  # heartbeat every 5 min
            time.sleep(min(5, max(1, rem)))

    cycle = 0
    while not stop_flag:
        cycle += 1
        print(f"\n[AUTO-LOOP] Starting Wildcard Short #{cycle}...", flush=True)
        code, err_text = _run_pipeline_with_reason(
            dry_run=dry_run,
            override_topic=None,
            daily_once=False,
            copy_to=copy_to,
            privacy_override=privacy_override,
            upload_instagram=upload_instagram,
        )
        if stop_flag:
            break

        if code == 0:
            print(f"[AUTO-LOOP] Short #{cycle} completed! Cooling down {cooldown_sec}s before next run...", flush=True)
            _sleep_interruptible(cooldown_sec, "Cooldown between Shorts")
            continue

        is_quota, wait_sec, reason = _classify_quota_pause(err_text)
        if is_quota:
            resume_at = (datetime.now() + timedelta(seconds=wait_sec)).strftime("%Y-%m-%d %H:%M")
            _sleep_interruptible(wait_sec, f"{reason} (scheduled resume ~{resume_at})")
        else:
            print(f"[AUTO-LOOP] Non-quota error on cycle #{cycle}; retrying next wildcard topic in 20s...", flush=True)
            _sleep_interruptible(20, "Waiting before next wildcard attempt")

    print("[AUTO-LOOP] Stopped cleanly.", flush=True)
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Run full automated YouTube Shorts pipeline.")
    parser.add_argument("--dry-run", action="store_true", help="Run everything except YouTube upload")
    parser.add_argument("--topic", type=str, default=None, help="Override trending topic with custom topic")
    parser.add_argument("--daily-once", action="store_true", help="Wait for network on boot and skip if today already succeeded")
    parser.add_argument("--auto-loop", action="store_true", help="Continuously run Wildcard pipeline; pause on quota limit and resume automatically")
    parser.add_argument("--copy-to", type=str, default=None, help="Optional directory to copy the final MP4 into (e.g. ~/Desktop)")
    parser.add_argument("--privacy", choices=["public", "private", "unlisted"], default=None, help="Override configured YouTube publish privacy")
    parser.add_argument("--instagram", action="store_true", help="Also upload rendered MP4 as an Instagram Reel")
    args = parser.parse_args()

    if args.auto_loop:
        sys.exit(
            run_auto_loop(
                dry_run=args.dry_run,
                copy_to=args.copy_to,
                privacy_override=args.privacy,
                upload_instagram=args.instagram,
            )
        )

    sys.exit(
        run_pipeline(
            dry_run=args.dry_run,
            override_topic=args.topic,
            daily_once=args.daily_once,
            copy_to=args.copy_to,
            privacy_override=args.privacy,
            upload_instagram=args.instagram,
        )
    )


if __name__ == "__main__":
    main()

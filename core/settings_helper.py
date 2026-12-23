"""Safe credential, preference, and queue helper CLI for the Shorts Creator desktop app."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
from pathlib import Path
from typing import Any

import yaml

from core.config import PROJECT_ROOT, get_secret, load_config, read_json, resolve_path
from core.quota import QuotaTracker
from topic import list_queued_topics
from upload_instagram import clear_cached_instagram_account, get_cached_instagram_account


def _update_env_file(updates: dict[str, str]) -> None:
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        example = PROJECT_ROOT / ".env.example"
        env_path.write_text(example.read_text(encoding="utf-8") if example.exists() else "", encoding="utf-8")

    lines = env_path.read_text(encoding="utf-8").splitlines()
    remaining = {k: v for k, v in updates.items() if v is not None}
    new_lines: list[str] = []

    for line in lines:
        m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=", line)
        if m and m.group(1) in remaining:
            key = m.group(1)
            new_lines.append(f"{key}={remaining.pop(key)}")
        else:
            new_lines.append(line)

    for key, val in remaining.items():
        new_lines.append(f"{key}={val}")

    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def get_status() -> dict[str, Any]:
    """Return safe boolean status for credentials and current config settings (never raw secrets)."""
    cfg = load_config()
    client_secrets = resolve_path(get_secret("YOUTUBE_CLIENT_SECRETS_FILE") or "client_secret.json")
    token_file = resolve_path(get_secret("YOUTUBE_TOKEN_FILE") or "token.json")
    counter = read_json(cfg["paths"].get("run_counter_file", "data/run_counter.json"), default={"completed_uploads": 0}) or {}
    ig_cached = get_cached_instagram_account()
    ig_token_set = bool(get_secret("INSTAGRAM_ACCESS_TOKEN"))
    ig_user_id_set = bool(get_secret("INSTAGRAM_USER_ID"))
    ig_host = get_secret("INSTAGRAM_GRAPH_HOST") or str(cfg.get("instagram", {}).get("graph_host", "graph.facebook.com"))
    qstatus = QuotaTracker(cfg).status()

    return {
        "gemini_set": bool(get_secret("GEMINI_API_KEY")),
        "youtube_api_set": bool(get_secret("YOUTUBE_API_KEY")),
        "client_secret_exists": client_secrets.exists(),
        "token_exists": token_file.exists(),
        "instagram_token_set": ig_token_set,
        "instagram_user_id_set": ig_user_id_set,
        "instagram_connected": bool(ig_token_set and (ig_cached or ig_user_id_set)),
        "instagram_username": str((ig_cached or {}).get("username", "")),
        "instagram_graph_host": ig_host,
        "instagram_uploads_today": int(qstatus.get("instagram_uploads", 0)),
        "instagram_daily_limit": int(qstatus.get("instagram_limit", 25)),
        "publish_mode": str(cfg["channel"].get("publish_mode", "private")),
        "force_private_until_run": int(cfg["channel"].get("force_private_until_run", 20)),
        "completed_uploads": int(counter.get("completed_uploads", 0)),
        "voice": str(cfg["voice"].get("voice", "am_michael")),
        "github_repo": str(cfg.get("app", {}).get("github_repo", "")),
        "app_version": str(cfg.get("app", {}).get("version", "1.1.0")),
        "queued_topics": list_queued_topics(cfg),
    }


def save_credentials(
    gemini_key: str | None = None,
    youtube_api_key: str | None = None,
    client_secret_src: str | None = None,
    instagram_access_token: str | None = None,
    instagram_user_id: str | None = None,
    instagram_graph_host: str | None = None,
) -> dict[str, Any]:
    """Persist API keys to .env and/or validate & copy OAuth client_secret.json."""
    updates: dict[str, str] = {}
    if gemini_key and gemini_key.strip():
        updates["GEMINI_API_KEY"] = gemini_key.strip()
        os.environ["GEMINI_API_KEY"] = gemini_key.strip()
    if youtube_api_key is not None and youtube_api_key.strip():
        updates["YOUTUBE_API_KEY"] = youtube_api_key.strip()
        os.environ["YOUTUBE_API_KEY"] = youtube_api_key.strip()
    if instagram_access_token and instagram_access_token.strip():
        updates["INSTAGRAM_ACCESS_TOKEN"] = instagram_access_token.strip()
        os.environ["INSTAGRAM_ACCESS_TOKEN"] = instagram_access_token.strip()
    if instagram_user_id is not None and instagram_user_id.strip():
        updates["INSTAGRAM_USER_ID"] = instagram_user_id.strip()
        os.environ["INSTAGRAM_USER_ID"] = instagram_user_id.strip()
    if instagram_graph_host in {"graph.facebook.com", "graph.instagram.com"}:
        updates["INSTAGRAM_GRAPH_HOST"] = instagram_graph_host
        os.environ["INSTAGRAM_GRAPH_HOST"] = instagram_graph_host
    if updates:
        _update_env_file(updates)

    if client_secret_src:
        src = Path(client_secret_src).expanduser().resolve()
        if not src.exists():
            raise FileNotFoundError(f"Selected file does not exist: {src}")
        parsed = json.loads(src.read_text(encoding="utf-8"))
        if not isinstance(parsed, dict) or ("installed" not in parsed and "web" not in parsed):
            raise ValueError("Invalid Google OAuth client JSON: expected 'installed' or 'web' section.")
        dest = resolve_path(get_secret("YOUTUBE_CLIENT_SECRETS_FILE") or "client_secret.json")
        if src != dest:
            shutil.copy2(src, dest)

    return get_status()


def disconnect_instagram() -> dict[str, Any]:
    """Remove stored Instagram token, user ID, and cached account profile."""
    _update_env_file({"INSTAGRAM_ACCESS_TOKEN": "", "INSTAGRAM_USER_ID": ""})
    os.environ.pop("INSTAGRAM_ACCESS_TOKEN", None)
    os.environ.pop("INSTAGRAM_USER_ID", None)
    clear_cached_instagram_account()
    return get_status()


def save_preferences(
    publish_mode: str | None = None,
    voice: str | None = None,
    github_repo: str | None = None,
    force_private_until_run: int | None = None,
) -> dict[str, Any]:
    """Update user-facing preferences in config.yaml."""
    cfg_path = PROJECT_ROOT / "config.yaml"
    with cfg_path.open("r", encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)

    if publish_mode in {"private", "unlisted", "public"}:
        cfg.setdefault("channel", {})["publish_mode"] = publish_mode
    if force_private_until_run is not None:
        cfg.setdefault("channel", {})["force_private_until_run"] = max(0, int(force_private_until_run))
    if voice and voice.strip():
        cfg.setdefault("voice", {})["voice"] = voice.strip()
    if github_repo is not None:
        cfg.setdefault("app", {})["github_repo"] = github_repo.strip()

    with cfg_path.open("w", encoding="utf-8") as fh:
        yaml.safe_dump(cfg, fh, sort_keys=False, allow_unicode=True)

    return get_status()


def remove_queued_topic(index_zero_based: int) -> dict[str, Any]:
    """Remove the Nth active queued topic from topics.txt."""
    cfg = load_config()
    qpath = resolve_path(cfg["topic"].get("queue_file", "topics.txt"))
    if not qpath.exists():
        return get_status()

    lines = qpath.read_text(encoding="utf-8").splitlines()
    active_idx = 0
    kept: list[str] = []
    for raw in lines:
        s = raw.strip()
        if s and not s.startswith("#"):
            if active_idx == index_zero_based:
                active_idx += 1
                continue
            active_idx += 1
        kept.append(raw)
    qpath.write_text("\n".join(kept) + ("\n" if kept else ""), encoding="utf-8")
    return get_status()


def main() -> None:
    parser = argparse.ArgumentParser(description="Settings & credentials helper for Shorts Creator app.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status")

    p_creds = sub.add_parser("save-creds")
    p_creds.add_argument("--gemini-key", default="")
    p_creds.add_argument("--youtube-key", default="")
    p_creds.add_argument("--client-secret", default="")
    p_creds.add_argument("--instagram-token", default="")
    p_creds.add_argument("--instagram-user-id", default="")
    p_creds.add_argument("--instagram-host", default="")

    sub.add_parser("disconnect-instagram")

    p_prefs = sub.add_parser("save-prefs")
    p_prefs.add_argument("--publish-mode", default="")
    p_prefs.add_argument("--voice", default="")
    p_prefs.add_argument("--github-repo", default=None)
    p_prefs.add_argument("--force-private-until", type=int, default=None)

    p_rm = sub.add_parser("queue-remove")
    p_rm.add_argument("--index", type=int, required=True)

    args = parser.parse_args()
    if args.cmd == "status":
        print(json.dumps(get_status()))
    elif args.cmd == "save-creds":
        print(
            json.dumps(
                save_credentials(
                    args.gemini_key or None,
                    args.youtube_key or None,
                    args.client_secret or None,
                    args.instagram_token or None,
                    args.instagram_user_id or None,
                    args.instagram_host or None,
                )
            )
        )
    elif args.cmd == "disconnect-instagram":
        print(json.dumps(disconnect_instagram()))
    elif args.cmd == "save-prefs":
        print(json.dumps(save_preferences(args.publish_mode or None, args.voice or None, args.github_repo, args.force_private_until)))
    elif args.cmd == "queue-remove":
        print(json.dumps(remove_queued_topic(args.index)))


if __name__ == "__main__":
    main()

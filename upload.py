"""Stage 6 Module 9: YouTube Data API v3 OAuth uploader with safety privacy enforcement."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from core.config import get_secret, load_config, read_json, resolve_path, write_json
from core.logging_utils import setup_logger
from core.quota import QuotaTracker

YOUTUBE_UPLOAD_SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
UPLOAD_QUOTA_UNITS = 1600


def get_effective_privacy(cfg: dict[str, Any], privacy_override: str | None = None) -> tuple[str, int]:
    """Determine privacy status, respecting optional override and enforcing private for first N runs."""
    ch = cfg["channel"]
    force_until = int(ch.get("force_private_until_run", 20))
    configured_mode = str(privacy_override or ch.get("publish_mode", "private")).lower()
    if configured_mode not in {"private", "unlisted", "public"}:
        configured_mode = "private"

    counter_file = cfg["paths"].get("run_counter_file", "data/run_counter.json")
    counter = read_json(counter_file, default={"completed_uploads": 0}) or {"completed_uploads": 0}
    next_run_num = int(counter.get("completed_uploads", 0)) + 1

    if next_run_num <= force_until:
        return "private", next_run_num
    return configured_mode, next_run_num


def _increment_upload_counter(cfg: dict[str, Any], new_count: int) -> None:
    counter_file = cfg["paths"].get("run_counter_file", "data/run_counter.json")
    write_json(counter_file, {"completed_uploads": new_count})


def get_authenticated_youtube_service(cfg: dict[str, Any], logger=None, force_reauth: bool = False):
    """Authenticate via OAuth 2.0 Desktop flow and cache refreshable token locally."""
    log = logger or setup_logger("upload")
    client_secrets = resolve_path(get_secret("YOUTUBE_CLIENT_SECRETS_FILE") or "client_secret.json")
    token_path = resolve_path(get_secret("YOUTUBE_TOKEN_FILE") or "token.json")

    creds: Credentials | None = None
    if not force_reauth and token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), YOUTUBE_UPLOAD_SCOPES)

    if not creds or not creds.valid:
        if not force_reauth and creds and creds.expired and creds.refresh_token:
            log.info("Refreshing YouTube OAuth token...")
            try:
                creds.refresh(Request())
            except RefreshError as exc:
                raise RefreshError(
                    "YouTube OAuth token expired or was revoked (Google Testing-mode tokens expire every 7 days). "
                    "Click 'Reconnect YouTube OAuth' in Settings (or run `python upload.py --auth-only`). "
                    f"Details: {exc}"
                ) from exc
        else:
            if not client_secrets.exists():
                raise FileNotFoundError(
                    f"Missing YouTube OAuth client secrets file: {client_secrets}. "
                    "Download your Desktop OAuth JSON from Google Cloud Console and save it as client_secret.json."
                )
            log.info("Launching one-time browser OAuth consent flow...")
            flow = InstalledAppFlow.from_client_secrets_file(str(client_secrets), YOUTUBE_UPLOAD_SCOPES)
            creds = flow.run_local_server(port=0)

        token_path.parent.mkdir(parents=True, exist_ok=True)
        token_path.write_text(creds.to_json(), encoding="utf-8")
        log.info("Saved YouTube OAuth token to %s", token_path)

    return build("youtube", "v3", credentials=creds)


def upload_short(
    video_path: str | Path,
    meta_data: dict[str, Any],
    cfg: dict[str, Any],
    out_result_path: str | Path | None = None,
    privacy_override: str | None = None,
    logger=None,
) -> dict[str, Any]:
    """Upload MP4 Short to YouTube with private-first-20 guard and synthetic media disclosure."""
    log = logger or setup_logger("upload")
    vpath = resolve_path(video_path)
    if not vpath.exists():
        raise FileNotFoundError(f"Video file not found for upload: {vpath}")

    quota = QuotaTracker(cfg)
    quota.check_youtube(UPLOAD_QUOTA_UNITS)

    privacy, run_num = get_effective_privacy(cfg, privacy_override=privacy_override)
    log.info("Uploading '%s' as '%s' (upload run #%d)...", meta_data["title"], privacy, run_num)

    youtube = get_authenticated_youtube_service(cfg, log)

    status_body: dict[str, Any] = {
        "privacyStatus": privacy,
        "selfDeclaredMadeForKids": False,
    }
    if meta_data.get("altered_or_synthetic_content", True):
        status_body["containsSyntheticMedia"] = True

    body = {
        "snippet": {
            "title": meta_data["title"][:100],
            "description": meta_data["description"][:5000],
            "tags": meta_data.get("tags", []),
            "categoryId": str(meta_data.get("category_id", "27")),
            "defaultLanguage": meta_data.get("default_language", "en"),
        },
        "status": status_body,
    }

    media = MediaFileUpload(str(vpath), chunksize=4 * 1024 * 1024, resumable=True, mimetype="video/mp4")

    def _execute_upload(req_body: dict[str, Any]) -> dict[str, Any]:
        request = youtube.videos().insert(part="snippet,status", body=req_body, media_body=media)
        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                log.info("Upload progress: %d%%", int(status.progress() * 100))
        return response

    try:
        response = _execute_upload(body)
    except HttpError as exc:
        # Fallback if API rejects containsSyntheticMedia on specific channel/client
        if "containsSyntheticMedia" in str(exc):
            log.warning("API rejected containsSyntheticMedia field; retrying with description disclosure only.")
            body["status"].pop("containsSyntheticMedia", None)
            media = MediaFileUpload(str(vpath), chunksize=4 * 1024 * 1024, resumable=True, mimetype="video/mp4")
            response = _execute_upload(body)
        else:
            raise

    quota.record_youtube(UPLOAD_QUOTA_UNITS)
    _increment_upload_counter(cfg, run_num)

    video_id = response.get("id", "")
    result = {
        "video_id": video_id,
        "url": f"https://youtube.com/shorts/{video_id}" if video_id else "",
        "privacy_status": privacy,
        "upload_run_number": run_num,
        "synthetic_media_declared": "containsSyntheticMedia" in body["status"],
    }
    if out_result_path:
        write_json(out_result_path, result)
    log.info("Upload complete: %s (privacy=%s)", result["url"], privacy)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload a rendered Short MP4 to YouTube.")
    parser.add_argument("--video", type=str, required=False, help="Path to MP4 file")
    parser.add_argument("--meta", type=str, required=False, help="Path to meta.json")
    parser.add_argument("--out", type=str, default=None, help="Optional upload_result.json path")
    parser.add_argument("--privacy", choices=["public", "private", "unlisted"], default=None, help="Override configured publish_mode")
    parser.add_argument("--auth-only", action="store_true", help="Run OAuth sign-in and save token.json only")
    args = parser.parse_args()

    cfg = load_config()
    if args.auth_only:
        get_authenticated_youtube_service(cfg, force_reauth=True)
        print("YouTube OAuth connected and token.json saved.")
        return

    if not args.video or not args.meta:
        raise ValueError("Both --video and --meta are required unless --auth-only is set.")
    meta_data = read_json(args.meta)
    if not meta_data:
        raise FileNotFoundError(f"Metadata JSON not found: {args.meta}")
    res = upload_short(args.video, meta_data, cfg, out_result_path=args.out, privacy_override=args.privacy)
    print(f"Uploaded: {res['url']} ({res['privacy_status']})")


if __name__ == "__main__":
    main()

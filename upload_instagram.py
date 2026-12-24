"""Instagram Reels publisher using the official Meta Instagram Graph API (Resumable Upload)."""

from __future__ import annotations

import argparse
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import requests

from core.config import get_secret, load_config, read_json, resolve_path, write_json
from core.logging_utils import setup_logger
from core.quota import QuotaTracker

DEFAULT_GRAPH_HOST = "graph.facebook.com"
DEFAULT_API_VERSION = "v21.0"
INSTAGRAM_ACCOUNT_CACHE = "data/instagram_account.json"
MAX_CAPTION_LEN = 2200


class InstagramUploadError(RuntimeError):
    """Raised when Instagram Graph API authentication, processing, or publishing fails."""


def _graph_base(host: str | None = None, version: str | None = None) -> str:
    h = (host or get_secret("INSTAGRAM_GRAPH_HOST") or DEFAULT_GRAPH_HOST).strip().rstrip("/")
    if h.startswith("https://"):
        h = h[len("https://") :]
    elif h.startswith("http://"):
        h = h[len("http://") :]
    if h not in {"graph.facebook.com", "graph.instagram.com"}:
        h = DEFAULT_GRAPH_HOST
    v = (version or get_secret("INSTAGRAM_GRAPH_API_VERSION") or DEFAULT_API_VERSION).strip().strip("/")
    return f"https://{h}/{v}", h, v


def _extract_error(resp: requests.Response) -> str:
    try:
        payload = resp.json()
        err = payload.get("error") if isinstance(payload, dict) else None
        if isinstance(err, dict):
            msg = err.get("message") or str(err)
            code = err.get("code")
            sub = err.get("error_subcode")
            user_msg = err.get("error_user_msg")
            parts = [f"code={code}" if code is not None else "", f"subcode={sub}" if sub is not None else ""]
            suffix = f" ({', '.join(p for p in parts if p)})" if any(parts) else ""
            if user_msg and user_msg != msg:
                return f"{msg} — {user_msg}{suffix}"
            return f"{msg}{suffix}"
    except Exception:
        pass
    return (resp.text or f"HTTP {resp.status_code}")[:300]


def _detect_graph_host(access_token: str, configured_host: str | None = None) -> str:
    """Auto-select Meta Graph API host from token prefix (EAA -> graph.facebook.com, IGAA -> graph.instagram.com)."""
    tok = (access_token or "").strip()
    if tok.startswith("IGAA"):
        return "graph.instagram.com"
    if tok.startswith("EAA"):
        return "graph.facebook.com"
    return (configured_host or get_secret("INSTAGRAM_GRAPH_HOST") or DEFAULT_GRAPH_HOST).strip()


def get_instagram_credentials(cfg: dict[str, Any] | None = None) -> dict[str, str]:
    """Read Instagram API credentials from environment (.env)."""
    ig_cfg = (cfg or {}).get("instagram", {}) if cfg else {}
    token = get_secret("INSTAGRAM_ACCESS_TOKEN")
    user_id = get_secret("INSTAGRAM_USER_ID")
    host_default = str(ig_cfg.get("graph_host") or DEFAULT_GRAPH_HOST)
    ver_default = str(ig_cfg.get("api_version") or DEFAULT_API_VERSION)
    raw_host = get_secret("INSTAGRAM_GRAPH_HOST") or host_default
    host = _detect_graph_host(token, raw_host)
    version = get_secret("INSTAGRAM_GRAPH_API_VERSION") or ver_default
    base_url, clean_host, clean_ver = _graph_base(host, version)
    return {
        "access_token": token,
        "user_id": user_id,
        "graph_host": clean_host,
        "api_version": clean_ver,
        "base_url": base_url,
    }


def resolve_instagram_account(
    access_token: str,
    user_id: str | None = None,
    graph_host: str | None = None,
    api_version: str | None = None,
    timeout: int = 20,
) -> dict[str, str]:
    """Verify token and auto-discover linked Instagram Business/Creator User ID if omitted."""
    if not access_token:
        raise InstagramUploadError(
            "Missing INSTAGRAM_ACCESS_TOKEN. Add your Meta Graph API token in Settings or .env."
        )

    detected_host = _detect_graph_host(access_token, graph_host)
    base_url, host, version = _graph_base(detected_host, api_version)

    # 1. Explicit User ID provided -> verify directly
    if user_id and user_id.strip():
        uid = user_id.strip()
        # Note: graph.facebook.com IGUser node does not expose `account_type`
        fields = "id,username,account_type,media_count" if host == "graph.instagram.com" else "id,username,media_count"
        resp = requests.get(
            f"{base_url}/{uid}",
            params={"fields": fields, "access_token": access_token},
            timeout=timeout,
        )
        if resp.status_code != 200:
            raise InstagramUploadError(f"Instagram account check failed: {_extract_error(resp)}")
        data = resp.json()
        return {
            "user_id": str(data.get("id", uid)),
            "username": str(data.get("username", "")),
            "account_type": str(data.get("account_type", "PROFESSIONAL")),
            "graph_host": host,
            "api_version": version,
        }

    # 2. Try Instagram Login endpoint (/me) when using graph.instagram.com
    if host == "graph.instagram.com":
        resp = requests.get(
            f"{base_url}/me",
            params={"fields": "id,user_id,username,account_type", "access_token": access_token},
            timeout=timeout,
        )
        if resp.status_code != 200:
            raise InstagramUploadError(f"Instagram token verification failed: {_extract_error(resp)}")
        data = resp.json()
        resolved_id = str(data.get("user_id") or data.get("id") or "")
        if not resolved_id:
            raise InstagramUploadError("Could not determine Instagram user_id from token.")
        return {
            "user_id": resolved_id,
            "username": str(data.get("username", "")),
            "account_type": str(data.get("account_type", "CREATOR")),
            "graph_host": host,
            "api_version": version,
        }

    # 3. Try Facebook Login for Business endpoint (/me/accounts -> instagram_business_account)
    resp = requests.get(
        f"{base_url}/me/accounts",
        params={"fields": "id,name,instagram_business_account{id,username}", "access_token": access_token},
        timeout=timeout,
    )
    if resp.status_code != 200:
        raise InstagramUploadError(
            f"Could not look up linked Instagram account: {_extract_error(resp)}. "
            "You can also enter your INSTAGRAM_USER_ID manually."
        )
    pages = resp.json().get("data", [])
    for page in pages:
        ig_acc = page.get("instagram_business_account")
        if isinstance(ig_acc, dict) and ig_acc.get("id"):
            return {
                "user_id": str(ig_acc["id"]),
                "username": str(ig_acc.get("username", "")),
                "account_type": "BUSINESS",
                "graph_host": host,
                "api_version": version,
            }

    raise InstagramUploadError(
        "No linked Instagram Business/Creator account was found for this Facebook token. "
        "Link your Instagram Professional account to a Facebook Page or enter INSTAGRAM_USER_ID directly."
    )


def verify_and_cache_instagram_account(cfg: dict[str, Any] | None = None, logger=None) -> dict[str, str]:
    """Verify credentials against Meta Graph API and cache safe account metadata locally."""
    log = logger or setup_logger("upload_instagram")
    creds = get_instagram_credentials(cfg)
    info = resolve_instagram_account(
        access_token=creds["access_token"],
        user_id=creds["user_id"] or None,
        graph_host=creds["graph_host"],
        api_version=creds["api_version"],
    )
    cache_path = resolve_path(INSTAGRAM_ACCOUNT_CACHE)
    payload = {
        **info,
        "connected_at": datetime.now().isoformat(timespec="seconds"),
    }
    write_json(cache_path, payload)
    label = f"@{info['username']}" if info["username"] else info["user_id"]
    log.info("Instagram account verified & cached: %s (%s)", label, info["graph_host"])
    return payload


def get_cached_instagram_account() -> dict[str, Any] | None:
    """Return cached safe Instagram account metadata (never contains tokens)."""
    data = read_json(INSTAGRAM_ACCOUNT_CACHE, default=None)
    return data if isinstance(data, dict) and data.get("user_id") else None


def clear_cached_instagram_account() -> None:
    p = resolve_path(INSTAGRAM_ACCOUNT_CACHE)
    if p.exists():
        p.unlink()


def format_instagram_caption(meta_data: dict[str, Any], script_data: dict[str, Any] | None = None) -> str:
    """Format YouTube Shorts metadata into a crisp Instagram Reels caption (<= 2200 chars)."""
    raw_title = str(meta_data.get("title") or (script_data or {}).get("topic") or "Explainer Story")
    clean_title = " ".join(raw_title.replace("#Shorts", "").replace("#shorts", "").split()).strip(" -:|")

    raw_desc = str(meta_data.get("description") or "").strip()
    # Keep summary + disclosure while replacing YouTube-specific hashtags
    desc_lines: list[str] = []
    for line in raw_desc.splitlines():
        if line.strip().lower().startswith("#shorts"):
            continue
        desc_lines.append(line)
    body = "\n".join(desc_lines).strip()

    tags = [str(t).lstrip("#").strip() for t in meta_data.get("tags", []) if str(t).strip()]
    hashtags = ["#Reels", "#InstagramReels", "#Explainer", "#Storytelling"]
    for t in tags:
        if t.lower() in {"shorts", "youtubeshorts", "reels", "instagramreels", "explainer", "storytelling"}:
            continue
        cleaned_tag = "".join(ch for ch in t if ch.isalnum())
        if cleaned_tag and f"#{cleaned_tag}" not in hashtags:
            hashtags.append(f"#{cleaned_tag}")
        if len(hashtags) >= 12:
            break

    parts = [clean_title]
    if body:
        parts.append(body)
    parts.append(" ".join(hashtags))
    caption = "\n\n".join(p for p in parts if p)

    if len(caption) > MAX_CAPTION_LEN:
        tag_block = " ".join(hashtags)
        keep_len = max(100, MAX_CAPTION_LEN - len(tag_block) - 6)
        trimmed_body = "\n\n".join(parts[:-1])[:keep_len].rstrip()
        caption = f"{trimmed_body}...\n\n{tag_block}"
    return caption[:MAX_CAPTION_LEN]


def upload_reel(
    video_path: str | Path,
    meta_data: dict[str, Any],
    cfg: dict[str, Any],
    out_result_path: str | Path | None = None,
    script_data: dict[str, Any] | None = None,
    share_to_feed: bool = True,
    poll_interval_sec: float = 4.0,
    max_wait_sec: float = 240.0,
    logger=None,
) -> dict[str, Any]:
    """Upload a local 9:16 MP4 directly to Instagram Reels using Meta's Resumable Upload API."""
    log = logger or setup_logger("upload_instagram")
    vpath = resolve_path(video_path)
    if not vpath.exists():
        raise FileNotFoundError(f"Video file not found for Instagram upload: {vpath}")

    quota = QuotaTracker(cfg)
    quota.check_instagram(1)

    creds = get_instagram_credentials(cfg)
    if not creds["access_token"]:
        raise InstagramUploadError(
            "Missing INSTAGRAM_ACCESS_TOKEN. Configure Instagram in Settings before uploading Reels."
        )

    # Use explicit user_id or cached user_id; otherwise auto-resolve via API
    ig_user_id = creds["user_id"]
    username = ""
    cached = get_cached_instagram_account()
    if not ig_user_id and cached:
        ig_user_id = str(cached.get("user_id", ""))
        username = str(cached.get("username", ""))
    elif cached:
        username = str(cached.get("username", ""))

    if not ig_user_id:
        resolved = verify_and_cache_instagram_account(cfg, log)
        ig_user_id = resolved["user_id"]
        username = resolved.get("username", "")

    base_url = creds["base_url"]
    token = creds["access_token"]
    version = creds["api_version"]
    caption = format_instagram_caption(meta_data, script_data=script_data)
    file_size = vpath.stat().st_size

    log.info("Uploading Reel to Instagram (%s, %d bytes)...", f"@{username}" if username else ig_user_id, file_size)

    # Phase 1: Initialize Resumable Upload container
    init_resp = requests.post(
        f"{base_url}/{ig_user_id}/media",
        data={
            "media_type": "REELS",
            "upload_type": "resumable",
            "caption": caption,
            "share_to_feed": "true" if share_to_feed else "false",
            "access_token": token,
        },
        timeout=30,
    )
    if init_resp.status_code != 200:
        raise InstagramUploadError(f"Instagram container creation failed: {_extract_error(init_resp)}")
    init_data = init_resp.json()
    container_id = str(init_data.get("id") or "")
    upload_uri = str(init_data.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{version}/{container_id}")
    if not container_id:
        raise InstagramUploadError("Instagram API did not return a media container ID.")

    log.info("Instagram container created: %s — uploading MP4 binary...", container_id)

    # Phase 2: Stream local MP4 binary directly to rupload URI
    with vpath.open("rb") as fh:
        up_resp = requests.post(
            upload_uri,
            headers={
                "Authorization": f"OAuth {token}",
                "offset": "0",
                "file_size": str(file_size),
                "Content-Type": "application/octet-stream",
            },
            data=fh,
            timeout=180,
        )
    if up_resp.status_code not in (200, 201):
        raise InstagramUploadError(f"Instagram binary upload failed: {_extract_error(up_resp)}")
    log.info("Instagram MP4 upload complete; waiting for video processing...")

    # Phase 3: Poll container status until FINISHED
    deadline = time.monotonic() + max_wait_sec
    last_status = "IN_PROGRESS"
    while time.monotonic() < deadline:
        st_resp = requests.get(
            f"{base_url}/{container_id}",
            params={"fields": "status_code,status", "access_token": token},
            timeout=30,
        )
        if st_resp.status_code != 200:
            raise InstagramUploadError(f"Failed polling Instagram status: {_extract_error(st_resp)}")
        st_data = st_resp.json()
        status_code = str(st_data.get("status_code") or "").upper()
        last_status = status_code or last_status
        if status_code == "FINISHED":
            break
        if status_code in {"ERROR", "EXPIRED"}:
            detail = st_data.get("status") or status_code
            raise InstagramUploadError(f"Instagram Reel processing failed: {detail}")
        time.sleep(poll_interval_sec)
    else:
        raise InstagramUploadError(f"Timed out waiting for Instagram processing (last status: {last_status}).")

    # Phase 4: Publish the finished Reel container
    pub_resp = requests.post(
        f"{base_url}/{ig_user_id}/media_publish",
        data={
            "creation_id": container_id,
            "access_token": token,
        },
        timeout=30,
    )
    if pub_resp.status_code != 200:
        raise InstagramUploadError(f"Instagram media_publish failed: {_extract_error(pub_resp)}")
    media_id = str(pub_resp.json().get("id") or "")

    # Optional: fetch permalink for clickable UI button
    permalink = ""
    if media_id:
        try:
            info_resp = requests.get(
                f"{base_url}/{media_id}",
                params={"fields": "id,permalink", "access_token": token},
                timeout=20,
            )
            if info_resp.status_code == 200:
                permalink = str(info_resp.json().get("permalink") or "")
        except Exception:
            pass

    quota.record_instagram(1)
    result = {
        "media_id": media_id,
        "container_id": container_id,
        "url": permalink,
        "username": username,
        "graph_host": creds["graph_host"],
    }
    if out_result_path:
        write_json(out_result_path, result)
    log.info("Instagram upload complete: %s", permalink or f"media_id={media_id}")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload a rendered Short MP4 as an Instagram Reel.")
    parser.add_argument("--video", type=str, required=False, help="Path to MP4 file")
    parser.add_argument("--meta", type=str, required=False, help="Path to meta.json")
    parser.add_argument("--out", type=str, default=None, help="Optional instagram_result.json path")
    parser.add_argument("--auth-only", action="store_true", help="Verify Instagram credentials and cache account info")
    parser.add_argument("--disconnect", action="store_true", help="Clear cached Instagram account info")
    args = parser.parse_args()

    cfg = load_config()
    if args.disconnect:
        clear_cached_instagram_account()
        print("Disconnected Instagram account cache.")
        return

    if args.auth_only:
        info = verify_and_cache_instagram_account(cfg)
        handle = f"@{info['username']}" if info.get("username") else info["user_id"]
        print(f"Instagram connected: {handle} ({info['graph_host']})")
        return

    if not args.video or not args.meta:
        raise ValueError("Both --video and --meta are required unless --auth-only or --disconnect is set.")
    meta_data = read_json(args.meta)
    if not meta_data:
        raise FileNotFoundError(f"Metadata JSON not found: {args.meta}")
    res = upload_reel(args.video, meta_data, cfg, out_result_path=args.out)
    print(f"Uploaded Reel: {res['url'] or res['media_id']}")


if __name__ == "__main__":
    main()

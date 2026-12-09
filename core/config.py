"""Configuration, environment loading, and path helpers."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_env() -> None:
    """Load environment variables from .env in the project root without overwriting explicit env."""
    env_path = PROJECT_ROOT / ".env"
    if env_path.exists():
        load_dotenv(dotenv_path=env_path, override=False)


def load_config(config_path: str | Path | None = None) -> dict[str, Any]:
    """Load YAML configuration and ensure required directories exist."""
    load_env()
    path = Path(config_path) if config_path else PROJECT_ROOT / "config.yaml"
    with path.open("r", encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)

    paths = cfg.get("paths", {})
    for key in ("assets_dir", "research_dir", "output_dir", "logs_dir", "data_dir", "models_dir"):
        rel = paths.get(key)
        if rel:
            resolve_path(rel).mkdir(parents=True, exist_ok=True)
    return cfg


def resolve_path(path_like: str | Path) -> Path:
    """Resolve a path relative to PROJECT_ROOT if it is not already absolute."""
    p = Path(path_like)
    return p if p.is_absolute() else (PROJECT_ROOT / p)


def generate_run_id() -> str:
    """Create a collision-free timestamped run identifier."""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    suffix = uuid.uuid4().hex[:6]
    return f"{stamp}_{suffix}"


def read_json(path: str | Path, default: Any = None) -> Any:
    """Read JSON from disk or return default if missing."""
    p = resolve_path(path)
    if not p.exists():
        return default
    with p.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path: str | Path, payload: Any) -> Path:
    """Atomically write JSON with UTF-8 encoding."""
    p = resolve_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
    tmp.replace(p)
    return p


def get_secret(name: str, required: bool = False) -> str:
    """Fetch a secret from environment without ever logging its value."""
    load_env()
    val = os.environ.get(name, "").strip()
    if required and not val:
        raise RuntimeError(f"Missing required environment variable: {name}. Add it to .env.")
    return val

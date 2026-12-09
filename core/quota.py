"""Daily API quota tracking and enforcement."""

from __future__ import annotations

from datetime import date
from typing import Any

from core.config import read_json, write_json


class QuotaExceededError(RuntimeError):
    """Raised when daily API quota would be exceeded."""


class QuotaTracker:
    """Tracks daily LLM request count and YouTube Data API unit usage."""

    def __init__(self, cfg: dict[str, Any]) -> None:
        quota_cfg = cfg.get("quota", {})
        self.state_file = quota_cfg.get("state_file", "data/quota_state.json")
        self.youtube_limit = int(quota_cfg.get("daily_youtube_units_limit", 9000))
        self.llm_limit = int(quota_cfg.get("daily_llm_requests_limit", 120))

    def _load_today(self) -> dict[str, Any]:
        today = date.today().isoformat()
        state = read_json(self.state_file, default={}) or {}
        if state.get("date") != today:
            state = {"date": today, "youtube_units": 0, "llm_requests": 0}
            write_json(self.state_file, state)
        return state

    def status(self) -> dict[str, Any]:
        """Return today's quota usage and configured limits."""
        state = self._load_today()
        return {
            **state,
            "youtube_limit": self.youtube_limit,
            "llm_limit": self.llm_limit,
        }

    def check_llm(self, requests_needed: int = 1) -> None:
        """Fail if LLM daily request budget would be exceeded."""
        state = self._load_today()
        if state["llm_requests"] + requests_needed > self.llm_limit:
            raise QuotaExceededError(
                f"Daily LLM request limit reached ({state['llm_requests']}/{self.llm_limit}). Stopping for today."
            )

    def record_llm(self, requests_used: int = 1) -> dict[str, Any]:
        """Increment daily LLM request count."""
        state = self._load_today()
        state["llm_requests"] += requests_used
        write_json(self.state_file, state)
        return state

    def check_youtube(self, units_needed: int) -> None:
        """Fail if YouTube API daily unit budget would be exceeded."""
        state = self._load_today()
        if state["youtube_units"] + units_needed > self.youtube_limit:
            raise QuotaExceededError(
                f"Daily YouTube API quota limit reached ({state['youtube_units']}/{self.youtube_limit} units). Stopping for today."
            )

    def record_youtube(self, units_used: int) -> dict[str, Any]:
        """Increment daily YouTube API unit usage."""
        state = self._load_today()
        state["youtube_units"] += units_used
        write_json(self.state_file, state)
        return state

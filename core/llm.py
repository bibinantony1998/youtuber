"""Configurable LLM client supporting Gemini (Google AI Studio), OpenAI-compatible, and Ollama."""

from __future__ import annotations

import json
import re
import time
from typing import Any

import requests
from google import genai
from google.genai import types

from core.config import get_secret
from core.quota import QuotaTracker

_LAST_CALL_TS = 0.0


def _strip_json_fences(raw: str) -> str:
    txt = raw.strip()
    m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", txt, flags=re.DOTALL | re.IGNORECASE)
    txt = m.group(1).strip() if m else txt
    # Clean common trailing commas before } or ]
    txt = re.sub(r",(\s*[}\]])", r"\1", txt)
    return txt


class LLMClient:
    """Rate-limited, quota-tracked, provider-configurable LLM wrapper."""

    def __init__(self, cfg: dict[str, Any], quota: QuotaTracker | None = None) -> None:
        self.cfg = cfg
        self.lcfg = cfg.get("llm", {})
        self.provider = str(self.lcfg.get("provider", "gemini")).lower()
        self.model = str(self.lcfg.get("model", "gemini-3.5-flash-lite"))

        fallbacks: list[str] = []
        raw_fbs = self.lcfg.get("fallback_models") or []
        if isinstance(raw_fbs, list):
            fallbacks.extend(str(m) for m in raw_fbs if m)
        single_fb = self.lcfg.get("fallback_model")
        if single_fb:
            fallbacks.append(str(single_fb))
        self.fallback_models = [m for m in fallbacks if m != self.model]

        self.temperature = float(self.lcfg.get("temperature", 0.25))
        self.max_retries = int(self.lcfg.get("max_retries", 2))
        self.min_interval = float(self.lcfg.get("min_interval_sec", 4.5))
        self.quota = quota or QuotaTracker(cfg)

        self._gemini_client: genai.Client | None = None
        if self.provider == "gemini":
            api_key = get_secret("GEMINI_API_KEY", required=True)
            self._gemini_client = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    timeout=45_000,
                    retry_options=types.HttpRetryOptions(attempts=2),
                ),
            )

    def _throttle(self) -> None:
        global _LAST_CALL_TS
        now = time.monotonic()
        wait = self.min_interval - (now - _LAST_CALL_TS)
        if wait > 0:
            time.sleep(wait)
        _LAST_CALL_TS = time.monotonic()

    def _call_once(self, prompt: str, model_name: str, json_mode: bool) -> str:
        self._throttle()
        self.quota.check_llm(1)

        if self.provider == "gemini":
            assert self._gemini_client is not None
            config_kwargs: dict[str, Any] = {"temperature": self.temperature}
            if json_mode:
                config_kwargs["response_mime_type"] = "application/json"
            resp = self._gemini_client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(**config_kwargs),
            )
            self.quota.record_llm(1)
            return resp.text or ""

        if self.provider == "openai_compatible":
            api_key = get_secret("OPENAI_COMPATIBLE_API_KEY", required=True)
            base_url = get_secret("OPENAI_COMPATIBLE_BASE_URL") or "https://api.openai.com/v1"
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            payload: dict[str, Any] = {
                "model": model_name,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": self.temperature,
            }
            if json_mode:
                payload["response_format"] = {"type": "json_object"}
            r = requests.post(f"{base_url.rstrip('/')}/chat/completions", headers=headers, json=payload, timeout=60)
            r.raise_for_status()
            self.quota.record_llm(1)
            return r.json()["choices"][0]["message"]["content"]

        if self.provider == "ollama":
            base_url = str(self.lcfg.get("ollama_base_url", "http://localhost:11434")).rstrip("/")
            payload = {
                "model": model_name,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": self.temperature},
            }
            if json_mode:
                payload["format"] = "json"
            r = requests.post(f"{base_url}/api/generate", json=payload, timeout=120)
            r.raise_for_status()
            self.quota.record_llm(1)
            return r.json().get("response", "")

        raise ValueError(f"Unsupported llm.provider in config.yaml: {self.provider}")

    def generate_text(self, prompt: str, json_mode: bool = False) -> str:
        """Call configured LLM with retries and fallback models on transient/rate-limit errors."""
        models_to_try = [self.model, *self.fallback_models]

        last_err: Exception | None = None
        for model_name in models_to_try:
            for attempt in range(1, self.max_retries + 1):
                try:
                    return self._call_once(prompt, model_name, json_mode=json_mode)
                except Exception as exc:
                    last_err = exc
                    msg = str(exc).lower()
                    if "daily llm request limit" in msg:
                        raise
                    if "404" in msg or "not_found" in msg:
                        break
                    if attempt < self.max_retries:
                        backoff = min(15.0, 2.5 * attempt)
                        time.sleep(backoff)
        raise RuntimeError(f"LLM request failed after retries: {last_err}") from last_err

    def generate_json(self, prompt: str) -> Any:
        """Call LLM in JSON mode and parse response cleanly, retrying once on malformed JSON."""
        last_exc: Exception | None = None
        last_snippet = ""
        for attempt in range(2):
            raw = self.generate_text(prompt, json_mode=True)
            cleaned = _strip_json_fences(raw)
            try:
                return json.loads(cleaned)
            except json.JSONDecodeError as exc:
                last_exc = exc
                last_snippet = cleaned[:400]
                if attempt == 0:
                    time.sleep(1.5)
        raise ValueError(f"LLM returned invalid JSON: {last_exc}\nRaw snippet: {last_snippet}") from last_exc

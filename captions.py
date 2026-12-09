"""Local faster-whisper word-level timestamp generator for highlighted Shorts captions."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

from faster_whisper import WhisperModel

from core.config import load_config, resolve_path, write_json
from core.logging_utils import setup_logger


def generate_captions(
    audio_wav: str | Path,
    out_json: str | Path,
    cfg: dict[str, Any],
    logger=None,
) -> dict[str, Any]:
    """Transcribe narration WAV with word timestamps and chunk into phone-readable caption lines."""
    log = logger or setup_logger("captions")
    ccfg = cfg["captions"]
    model_size = str(ccfg.get("model_size", "base.en"))
    compute_type = str(ccfg.get("compute_type", "int8"))
    max_words = int(ccfg.get("max_words_per_chunk", 4))
    models_root = resolve_path(cfg["paths"].get("models_dir", "models")) / "whisper"
    models_root.mkdir(parents=True, exist_ok=True)

    audio_path = resolve_path(audio_wav)
    if not audio_path.exists():
        raise FileNotFoundError(f"Narration audio not found: {audio_path}")

    log.info("Loading faster-whisper model '%s' (%s)...", model_size, compute_type)
    model = WhisperModel(
        model_size,
        device="cpu",
        compute_type=compute_type,
        download_root=str(models_root),
    )

    segments, info = model.transcribe(
        str(audio_path),
        language=cfg["channel"].get("language", "en"),
        word_timestamps=True,
        vad_filter=True,
    )

    all_words: list[dict[str, Any]] = []
    for seg in segments:
        if not seg.words:
            continue
        for w in seg.words:
            txt = (w.word or "").strip()
            if not txt:
                continue
            all_words.append(
                {
                    "word": txt,
                    "start": round(float(w.start), 3),
                    "end": round(float(w.end), 3),
                }
            )

    if not all_words:
        raise RuntimeError("Whisper produced zero word timestamps from narration.")

    chunks: list[dict[str, Any]] = []
    current: list[dict[str, Any]] = []
    for w in all_words:
        if current:
            gap = w["start"] - current[-1]["end"]
            prev_ends_sentence = current[-1]["word"].endswith((".", "!", "?", ","))
            char_len = sum(len(x["word"]) + 1 for x in current) + len(w["word"])
            if len(current) >= max_words or gap > 0.35 or prev_ends_sentence or char_len > 26:
                chunks.append(
                    {
                        "start": current[0]["start"],
                        "end": current[-1]["end"],
                        "text": " ".join(x["word"] for x in current),
                        "words": current,
                    }
                )
                current = []
        current.append(w)

    if current:
        chunks.append(
            {
                "start": current[0]["start"],
                "end": current[-1]["end"],
                "text": " ".join(x["word"] for x in current),
                "words": current,
            }
        )

    payload = {
        "language": getattr(info, "language", "en"),
        "word_count": len(all_words),
        "chunk_count": len(chunks),
        "chunks": chunks,
    }
    out_path = write_json(out_json, payload)
    log.info("Captions generated: %d words -> %d chunks (%s)", len(all_words), len(chunks), out_path)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate word-level highlighted captions from WAV.")
    parser.add_argument("--audio", type=str, default="output/sample_test/narration.wav", help="Narration WAV path")
    parser.add_argument("--out", type=str, default="output/sample_test/captions.json", help="Output captions JSON")
    args = parser.parse_args()

    cfg = load_config()
    res = generate_captions(args.audio, args.out, cfg)
    print(f"Captions ready: {res['word_count']} words in {res['chunk_count']} chunks.")


if __name__ == "__main__":
    main()

"""Kokoro ONNX local narration generator (per-scene WAVs + merged audio + timings)."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import numpy as np
import requests
import soundfile as sf
from kokoro_onnx import Kokoro

from core.config import load_config, read_json, resolve_path, write_json
from core.logging_utils import setup_logger

MODEL_URLS = {
    "kokoro-v1.0.onnx": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx",
    "voices-v1.0.bin": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin",
}


def ensure_kokoro_models(cfg: dict[str, Any], logger=None) -> tuple[Path, Path]:
    """Ensure Kokoro ONNX model and voices binary exist locally, downloading if missing."""
    log = logger or setup_logger("voice")
    vcfg = cfg["voice"]
    model_dir = resolve_path(vcfg.get("model_dir", "models/kokoro"))
    model_dir.mkdir(parents=True, exist_ok=True)

    model_path = model_dir / vcfg.get("model_file", "kokoro-v1.0.onnx")
    voices_path = model_dir / vcfg.get("voices_file", "voices-v1.0.bin")

    for path, url in ((model_path, MODEL_URLS["kokoro-v1.0.onnx"]), (voices_path, MODEL_URLS["voices-v1.0.bin"])):
        if path.exists() and path.stat().st_size > 1_000_000:
            continue
        log.info("Downloading %s -> %s", url, path)
        tmp = path.with_suffix(path.suffix + ".part")
        with requests.get(url, stream=True, timeout=120) as resp:
            resp.raise_for_status()
            with tmp.open("wb") as fh:
                for chunk in resp.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        fh.write(chunk)
        tmp.replace(path)
        log.info("Downloaded %s (%.1f MB)", path.name, path.stat().st_size / (1024 * 1024))

    return model_path, voices_path


def generate_narration(
    script_data: dict[str, Any],
    out_dir: str | Path,
    cfg: dict[str, Any],
    logger=None,
) -> dict[str, Any]:
    """Synthesize Kokoro TTS per scene and merge into narration.wav + scene_timings.json."""
    log = logger or setup_logger("voice")
    vcfg = cfg["voice"]
    out_root = resolve_path(out_dir)
    scenes_dir = out_root / "scenes_audio"
    scenes_dir.mkdir(parents=True, exist_ok=True)

    model_path, voices_path = ensure_kokoro_models(cfg, log)
    kokoro = Kokoro(str(model_path), str(voices_path))

    voice_name = str(vcfg.get("voice", "am_michael"))
    lang = str(vcfg.get("lang", "en-us"))
    speed = float(vcfg.get("speed", 1.02))
    pause_sec = float(vcfg.get("scene_pause_sec", 0.20))

    scenes = script_data.get("scenes", [])
    if not scenes:
        raise ValueError("Script has no scenes to narrate.")

    def _synthesize_pass(run_speed: float) -> tuple[list[np.ndarray], list[dict[str, Any]], float, int]:
        parts: list[np.ndarray] = []
        timings_out: list[dict[str, Any]] = []
        cursor = 0.0
        sr_out = int(vcfg.get("sample_rate", 24000))

        for idx, scene in enumerate(scenes):
            text = (scene.get("narration") or "").strip()
            if not text:
                raise ValueError(f"Scene {scene.get('id', idx + 1)} has empty narration.")

            samples, sr = kokoro.create(text, voice=voice_name, speed=run_speed, lang=lang)
            sr_out = int(sr)
            samples = np.asarray(samples, dtype=np.float32)

            scene_wav = scenes_dir / f"scene_{int(scene.get('id', idx + 1)):02d}.wav"
            sf.write(str(scene_wav), samples, sr_out)

            dur_sec = len(samples) / float(sr_out)
            parts.append(samples)

            end_sec = cursor + dur_sec
            if idx < len(scenes) - 1 and pause_sec > 0:
                pause_samples = np.zeros(int(round(pause_sec * sr_out)), dtype=np.float32)
                parts.append(pause_samples)
                end_sec += pause_sec

            timings_out.append(
                {
                    "scene_id": scene.get("id", idx + 1),
                    "start_sec": round(cursor, 4),
                    "end_sec": round(end_sec, 4),
                    "speech_duration_sec": round(dur_sec, 4),
                    "audio_file": str(scene_wav),
                }
            )
            cursor = end_sec
            log.info("Scene %s narrated (%.2fs): %s", scene.get("id", idx + 1), dur_sec, text[:60])
        return parts, timings_out, cursor, sr_out

    merged_parts, timings, cursor_sec, sample_rate = _synthesize_pass(speed)
    target_max = float(cfg["script"].get("target_duration_max_sec", 55.0))
    max_dur = float(cfg["video"].get("max_duration_sec", 59.0))
    if cursor_sec > target_max and speed < 1.18:
        adjusted = min(1.18, round(speed * (cursor_sec / 53.0), 2))
        if adjusted > speed:
            log.info("Narration %.2fs > %.2fs target; re-synthesizing at speed=%.2f...", cursor_sec, target_max, adjusted)
            merged_parts, timings, cursor_sec, sample_rate = _synthesize_pass(adjusted)

    merged = np.concatenate(merged_parts) if merged_parts else np.zeros(0, dtype=np.float32)
    merged_wav = out_root / "narration.wav"
    sf.write(str(merged_wav), merged, sample_rate)

    if cursor_sec > max_dur:
        raise ValueError(
            f"Narration total duration ({cursor_sec:.2f}s) exceeds Shorts max duration ({max_dur:.2f}s)."
        )

    timings_path = out_root / "scene_timings.json"
    write_json(timings_path, timings)
    log.info("Merged narration written: %s (%.2fs)", merged_wav, cursor_sec)

    return {
        "audio_wav": str(merged_wav),
        "timings_json": str(timings_path),
        "timings": timings,
        "total_duration_sec": round(cursor_sec, 4),
        "sample_rate": sample_rate,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Kokoro TTS narration from script JSON.")
    parser.add_argument("--script", type=str, default="sample_script.json", help="Path to script JSON")
    parser.add_argument("--out-dir", type=str, default="output/sample_test", help="Output directory")
    args = parser.parse_args()

    cfg = load_config()
    script_data = read_json(args.script)
    result = generate_narration(script_data, args.out_dir, cfg)
    print(f"Narration ready: {result['audio_wav']} ({result['total_duration_sec']:.2f}s)")


if __name__ == "__main__":
    main()

"""Render 9:16 animated flat 2D cartoon Shorts from script JSON, asset kit, narration, and captions."""

from __future__ import annotations

import argparse
import math
import subprocess
import tempfile
import textwrap
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from core.assets import BACKGROUNDS, CHARACTERS, EXPRESSIONS, PROPS, ensure_asset_kit
from core.config import load_config, read_json, resolve_path
from core.logging_utils import setup_logger
from core.music import generate_background_music

VALID_BG_IDS = {b["id"] for b in BACKGROUNDS}
VALID_CHAR_IDS = {c.id for c in CHARACTERS}
VALID_EXPR_IDS = set(EXPRESSIONS)
VALID_PROP_IDS = set(PROPS)


def _find_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Supplemental/DIN Alternate Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    if not bold:
        candidates = [
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _wrap_two_lines(text: str, max_chars_per_line: int = 26, max_lines: int = 2) -> list[str]:
    lines: list[str] = []
    for raw_line in (text or "").strip().splitlines():
        wrapped = textwrap.wrap(raw_line.strip(), width=max_chars_per_line) or [""]
        lines.extend(wrapped)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        if len(lines[-1]) > max_chars_per_line - 3:
            lines[-1] = lines[-1][: max_chars_per_line - 3].rstrip() + "..."
    return [ln for ln in lines if ln]


def _hex_to_rgba(color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    c = color.lstrip("#")
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha)


class AssetCache:
    """Loads and caches PNG layers from the generated asset kit."""

    def __init__(self, assets_dir: Path) -> None:
        self.assets_dir = assets_dir
        self._cache: dict[tuple[str, int, int], Image.Image] = {}

    def load(self, rel_path: str, size: tuple[int, int] | None = None) -> Image.Image:
        key = (rel_path, size[0] if size else 0, size[1] if size else 0)
        if key not in self._cache:
            img = Image.open(self.assets_dir / rel_path).convert("RGBA")
            if size is not None and img.size != size:
                img = img.resize(size, Image.Resampling.LANCZOS)
            self._cache[key] = img
        return self._cache[key]

    def get_composed_head(self, char_id: str, expr: str, size: tuple[int, int]) -> Image.Image:
        cid = char_id if char_id in VALID_CHAR_IDS else "maya"
        eid = expr if expr in VALID_EXPR_IDS else "neutral"
        key = (f"head_{cid}_{eid}", size[0], size[1])
        if key not in self._cache:
            head = self.load(f"characters/{cid}/head.png", size).copy()
            face = self.load(f"expressions/{eid}.png", size)
            head.alpha_composite(face)
            self._cache[key] = head
        return self._cache[key]


def _build_overlay_card(
    width: int,
    height: int,
    date_label: str,
    on_screen_text: str,
    max_lines: int,
    max_chars_per_line: int,
) -> Image.Image:
    """Pre-render static date pill + 2-line headline card for a scene."""
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    font_badge = _find_font(36, bold=True)
    font_card = _find_font(54, bold=True)

    y_cursor = 140
    if date_label:
        label = date_label.strip().upper()[:28]
        bbox = draw.textbbox((0, 0), label, font=font_badge)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        pw, ph = tw + 56, th + 28
        px = (width - pw) // 2
        draw.rounded_rectangle(
            [px, y_cursor, px + pw, y_cursor + ph],
            radius=ph // 2,
            fill=(245, 158, 11, 245),
            outline=(30, 41, 59, 255),
            width=5,
        )
        draw.text((px + 28, y_cursor + 12 - bbox[1]), label, font=font_badge, fill=(15, 23, 42, 255))
        y_cursor += ph + 24

    lines = _wrap_two_lines(on_screen_text, max_chars_per_line=max_chars_per_line, max_lines=max_lines)
    if lines:
        line_heights = []
        max_w = 0
        for ln in lines:
            bb = draw.textbbox((0, 0), ln, font=font_card)
            max_w = max(max_w, bb[2] - bb[0])
            line_heights.append(bb[3] - bb[1])
        line_gap = 16
        total_th = sum(line_heights) + line_gap * (len(lines) - 1)
        card_w = min(width - 96, max(max_w + 76, 460))
        card_h = total_th + 54
        cx = (width - card_w) // 2
        draw.rounded_rectangle(
            [cx + 6, y_cursor + 8, cx + card_w + 6, y_cursor + card_h + 8],
            radius=28,
            fill=(15, 23, 42, 70),
        )
        draw.rounded_rectangle(
            [cx, y_cursor, cx + card_w, y_cursor + card_h],
            radius=28,
            fill=(255, 255, 255, 238),
            outline=(30, 41, 59, 255),
            width=6,
        )
        ty = y_cursor + 26
        for ln, lh in zip(lines, line_heights):
            bb = draw.textbbox((0, 0), ln, font=font_card)
            lw = bb[2] - bb[0]
            draw.text(((width - lw) // 2, ty - bb[1]), ln, font=font_card, fill=(15, 23, 42, 255))
            ty += lh + line_gap

    return overlay


def _build_simulated_captions(scenes: list[dict[str, Any]], scene_timings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Fallback proportional word timings when Whisper captions are not supplied (Stage 2 test)."""
    chunks: list[dict[str, Any]] = []
    for scene, timing in zip(scenes, scene_timings):
        words = (scene.get("narration") or "").split()
        if not words:
            continue
        start = float(timing["start_sec"])
        dur = max(0.5, float(timing["end_sec"]) - start)
        step = dur / len(words)
        word_objs = [
            {"word": w, "start": start + i * step, "end": start + (i + 1) * step}
            for i, w in enumerate(words)
        ]
        for idx in range(0, len(word_objs), 4):
            grp = word_objs[idx : idx + 4]
            chunks.append(
                {
                    "start": grp[0]["start"],
                    "end": grp[-1]["end"],
                    "words": grp,
                }
            )
    return chunks


def _draw_caption_chunk(
    canvas: Image.Image,
    chunk: dict[str, Any],
    t_sec: float,
    cfg: dict[str, Any],
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
) -> None:
    """Draw word-by-word highlighted caption pill at bottom-safe Short zone."""
    cap_cfg = cfg.get("captions", {})
    width, height = canvas.size
    y_center = int(height * float(cap_cfg.get("y_ratio", 0.77)))
    hi_rgba = _hex_to_rgba(cap_cfg.get("highlight_color", "#FFD166"))
    txt_rgba = _hex_to_rgba(cap_cfg.get("text_color", "#FFFFFF"))
    box_rgba = tuple(cap_cfg.get("box_color", [15, 23, 42, 200]))

    words = chunk["words"]
    if not words:
        return

    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    space_w = 18
    word_metrics: list[tuple[str, int, int, bool]] = []
    total_w = 0
    max_h = 0
    active_idx = 0
    for i, wobj in enumerate(words):
        if wobj["start"] <= t_sec <= wobj["end"]:
            active_idx = i
        elif t_sec > wobj["end"]:
            active_idx = i

    for i, wobj in enumerate(words):
        txt = wobj["word"].strip()
        bb = draw.textbbox((0, 0), txt, font=font)
        ww, wh = bb[2] - bb[0], bb[3] - bb[1]
        word_metrics.append((txt, ww, bb[1], i == active_idx))
        total_w += ww
        max_h = max(max_h, wh)
    total_w += space_w * (len(word_metrics) - 1)

    pad_x, pad_y = 36, 22
    box_w = min(width - 64, total_w + pad_x * 2)
    box_h = max_h + pad_y * 2
    bx = (width - box_w) // 2
    by = y_center - box_h // 2

    draw.rounded_rectangle([bx, by, bx + box_w, by + box_h], radius=24, fill=box_rgba)

    wx = (width - total_w) // 2
    wy = by + pad_y
    for txt, ww, y_off, is_active in word_metrics:
        if is_active:
            draw.rounded_rectangle(
                [wx - 10, by + 10, wx + ww + 10, by + box_h - 10],
                radius=14,
                fill=(51, 65, 85, 210),
            )
        color = hi_rgba if is_active else txt_rgba
        draw.text((wx + 2, wy - y_off + 2), txt, font=font, fill=(0, 0, 0, 180))
        draw.text((wx, wy - y_off), txt, font=font, fill=color)
        wx += ww + space_w

    canvas.alpha_composite(overlay)


def render_video(
    script_data: dict[str, Any],
    output_mp4: str | Path,
    cfg: dict[str, Any],
    audio_wav: str | Path | None = None,
    scene_timings: list[dict[str, Any]] | None = None,
    captions_data: dict[str, Any] | None = None,
    logger=None,
) -> Path:
    """Compose scenes, animate layers, overlay captions, mix audio/music, and encode MP4."""
    log = logger or setup_logger("render")
    vid_cfg = cfg["video"]
    scr_cfg = cfg["script"]
    width = int(vid_cfg["width"])
    height = int(vid_cfg["height"])
    fps = int(vid_cfg["fps"])
    max_dur = float(vid_cfg.get("max_duration_sec", 59.0))

    assets_dir = resolve_path(cfg["paths"]["assets_dir"])
    ensure_asset_kit(assets_dir)
    cache = AssetCache(assets_dir)

    scenes = script_data.get("scenes", [])
    if not scenes:
        raise ValueError("Script contains no scenes.")

    if scene_timings is None:
        scene_timings = []
        cur = 0.0
        for s in scenes:
            dur = float(s.get("duration_sec", 5.5))
            scene_timings.append({"scene_id": s["id"], "start_sec": cur, "end_sec": cur + dur})
            cur += dur

    total_duration = float(scene_timings[-1]["end_sec"])
    if total_duration > max_dur:
        raise ValueError(f"Total video duration {total_duration:.2f}s exceeds Shorts limit of {max_dur:.2f}s.")

    chunks = (captions_data or {}).get("chunks")
    if not chunks:
        chunks = _build_simulated_captions(scenes, scene_timings)

    # Pre-render static UI cards per scene & prepare overscaled backgrounds for smooth Ken Burns zoom
    bg_overscale = (int(width * 1.08), int(height * 1.08))
    scene_assets = []
    for s in scenes:
        bg_id = s.get("background_id", "abstract_timeline")
        if bg_id not in VALID_BG_IDS:
            bg_id = "abstract_timeline"
        bg_img = cache.load(f"backgrounds/{bg_id}.png", bg_overscale)
        card = _build_overlay_card(
            width,
            height,
            s.get("date_label", ""),
            s.get("on_screen_text", ""),
            int(scr_cfg.get("max_on_screen_lines", 2)),
            int(scr_cfg.get("max_chars_per_line", 26)),
        )
        scene_assets.append({"scene": s, "bg": bg_img, "card": card})

    cap_font = _find_font(int(cfg["captions"].get("font_size", 62)), bold=True)
    out_path = resolve_path(output_mp4)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        music_wav = tmp / "bg_music.wav"
        generate_background_music(music_wav, duration_sec=total_duration + 1.0, sample_rate=int(cfg["voice"]["sample_rate"]))

        mixed_wav = tmp / "mixed_audio.wav"
        if audio_wav and Path(audio_wav).exists():
            v_vol = float(vid_cfg.get("voice_volume", 1.0))
            m_vol = float(vid_cfg.get("music_volume", 0.09))
            mix_cmd = [
                "ffmpeg", "-y",
                "-i", str(audio_wav),
                "-i", str(music_wav),
                "-filter_complex",
                f"[0:a]volume={v_vol}[v];[1:a]volume={m_vol}[m];[v][m]amix=inputs=2:duration=first:dropout_transition=2[a]",
                "-map", "[a]",
                "-t", f"{total_duration:.3f}",
                str(mixed_wav),
            ]
            subprocess.run(mix_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            # Music-only track for Stage 2 sample test without narration
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(music_wav), "-af", "volume=0.25", "-t", f"{total_duration:.3f}", str(mixed_wav)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

        ffmpeg_cmd = [
            "ffmpeg", "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-pix_fmt", "rgb24",
            "-s", f"{width}x{height}",
            "-r", str(fps),
            "-i", "pipe:0",
            "-i", str(mixed_wav),
            "-c:v", str(vid_cfg.get("codec", "libx264")),
            "-preset", str(vid_cfg.get("preset", "medium")),
            "-crf", str(vid_cfg.get("crf", 20)),
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", str(vid_cfg.get("audio_bitrate", "192k")),
            "-shortest",
            "-movflags", "+faststart",
            str(out_path),
        ]

        log.info("Rendering %d frames (%.2fs @ %dfps) -> %s", int(round(total_duration * fps)), total_duration, fps, out_path)
        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        assert proc.stdin is not None

        total_frames = int(round(total_duration * fps))
        scene_idx = 0
        chunk_idx = 0

        for frame_i in range(total_frames):
            t_sec = frame_i / fps
            while scene_idx + 1 < len(scene_timings) and t_sec >= float(scene_timings[scene_idx]["end_sec"]):
                scene_idx += 1

            st = scene_timings[scene_idx]
            s_start = float(st["start_sec"])
            s_dur = max(0.1, float(st["end_sec"]) - s_start)
            progress = min(1.0, max(0.0, (t_sec - s_start) / s_dur))

            sa = scene_assets[scene_idx]
            s_data = sa["scene"]
            bg_big: Image.Image = sa["bg"]

            # Smooth Ken Burns zoom + pan
            zoom = 1.0 + 0.065 * progress if (scene_idx % 2 == 0) else 1.065 - 0.065 * progress
            crop_w = int(bg_big.width / zoom)
            crop_h = int(bg_big.height / zoom)
            max_dx = bg_big.width - crop_w
            max_dy = bg_big.height - crop_h
            pan_x = int(max_dx * (progress if scene_idx % 2 == 0 else (1.0 - progress)) * 0.6)
            pan_y = int(max_dy * 0.45)
            frame = bg_big.crop((pan_x, pan_y, pan_x + crop_w, pan_y + crop_h)).resize(
                (width, height), Image.Resampling.BILINEAR
            )

            # Composite prop with gentle vertical float
            prop_id = s_data.get("prop")
            if prop_id in VALID_PROP_IDS:
                prop_img = cache.load(f"props/{prop_id}.png", (210, 210))
                float_y = int(10 * math.sin(2.0 * math.pi * (t_sec * 0.8)))
                prop_x = width - 270 if len(s_data.get("characters", [])) == 1 else (width - 210) // 2
                frame.alpha_composite(prop_img, (prop_x, 620 + float_y))

            # Composite layered characters (body + bobbing head+expression)
            chars = s_data.get("characters", [])[:2]
            if len(chars) == 1:
                positions = {"left": 290, "center": 540, "right": 790}
                xs = [positions.get(chars[0].get("position", "center"), 540)]
            elif len(chars) == 2:
                xs = [310, 770]
            else:
                xs = []

            for ci, ch in enumerate(chars):
                cid = ch.get("id", "maya")
                if cid not in VALID_CHAR_IDS:
                    cid = "maya"
                expr = ch.get("expression", "neutral")
                cx = xs[ci]
                scale = 0.92 if len(chars) == 2 else 1.02
                body_sz = (int(460 * scale), int(460 * scale))
                head_sz = (int(360 * scale), int(360 * scale))

                body = cache.load(f"characters/{cid}/body.png", body_sz)
                head = cache.get_composed_head(cid, expr, head_sz)

                # Ground shadow
                shadow = Image.new("RGBA", (int(320 * scale), 44), (0, 0, 0, 0))
                sdraw = ImageDraw.Draw(shadow)
                sdraw.ellipse([0, 0, shadow.width, shadow.height], fill=(15, 23, 42, 65))
                base_y = 1365
                frame.alpha_composite(shadow, (cx - shadow.width // 2, base_y - 18))

                bob = int(7 * math.sin(2.0 * math.pi * (t_sec * 1.4 + ci * 0.35)))
                body_x = cx - body_sz[0] // 2
                body_y = base_y - body_sz[1] + 28
                frame.alpha_composite(body, (body_x, body_y))

                head_x = cx - head_sz[0] // 2
                head_y = body_y - int(head_sz[1] * 0.62) + bob
                frame.alpha_composite(head, (head_x, head_y))

            # Static date + 2-line fact card
            frame.alpha_composite(sa["card"])

            # Active highlighted caption chunk
            while chunk_idx + 1 < len(chunks) and t_sec > float(chunks[chunk_idx]["end"]):
                chunk_idx += 1
            if chunk_idx < len(chunks):
                ch_obj = chunks[chunk_idx]
                if float(ch_obj["start"]) - 0.08 <= t_sec <= float(ch_obj["end"]) + 0.12:
                    _draw_caption_chunk(frame, ch_obj, t_sec, cfg, cap_font)

            proc.stdin.write(frame.convert("RGB").tobytes())

        proc.stdin.close()
        stderr_bytes = proc.stderr.read() if proc.stderr else b""
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg failed with exit code {ret}: {stderr_bytes.decode('utf-8', 'ignore')}")

    log.info("Render complete: %s", out_path)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Render 9:16 cartoon Short video.")
    parser.add_argument("--sample", action="store_true", help="Render hardcoded sample_script.json")
    parser.add_argument("--script", type=str, help="Path to script JSON")
    parser.add_argument("--audio", type=str, help="Path to merged narration WAV")
    parser.add_argument("--timings", type=str, help="Path to scene_timings.json")
    parser.add_argument("--captions", type=str, help="Path to captions.json")
    parser.add_argument("--out", type=str, help="Output MP4 path")
    args = parser.parse_args()

    cfg = load_config()
    if args.sample or not args.script:
        script_path = resolve_path("sample_script.json")
        out_path = resolve_path(args.out or "output/sample_test/sample_stage2.mp4")
    else:
        script_path = resolve_path(args.script)
        out_path = resolve_path(args.out or "output/rendered.mp4")

    script_data = read_json(script_path)
    timings = read_json(args.timings) if args.timings else None
    captions = read_json(args.captions) if args.captions else None
    render_video(
        script_data=script_data,
        output_mp4=out_path,
        cfg=cfg,
        audio_wav=args.audio,
        scene_timings=timings,
        captions_data=captions,
    )


if __name__ == "__main__":
    main()

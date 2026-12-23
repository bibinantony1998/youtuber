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

from core.assets import (
    BACKGROUNDS,
    CHARACTER_ACTIONS,
    CHARACTERS,
    EXPRESSIONS,
    PROPS,
    ensure_asset_kit,
)
from core.config import load_config, read_json, resolve_path
from core.logging_utils import setup_logger
from core.music import generate_background_music

VALID_BG_IDS = {b["id"] for b in BACKGROUNDS}
VALID_CHAR_IDS = {c.id for c in CHARACTERS}
CHAR_SKIN_MAP = {c.id: c.skin for c in CHARACTERS}
VALID_EXPR_IDS = set(EXPRESSIONS)
VALID_PROP_IDS = set(PROPS)
VALID_ACTIONS = set(CHARACTER_ACTIONS)
CLOSED_EYE_EXPRS = {"proud", "laughing"}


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

    def get_composed_head(self, char_id: str, expr: str, size: tuple[int, int], blinking: bool = False) -> Image.Image:
        cid = char_id if char_id in VALID_CHAR_IDS else "maya"
        eid = expr if expr in VALID_EXPR_IDS else "neutral"
        do_blink = blinking and eid not in CLOSED_EYE_EXPRS
        key = (f"head_{cid}_{eid}_{int(do_blink)}", size[0], size[1])
        if key not in self._cache:
            head = self.load(f"characters/{cid}/head.png", size).copy()
            face = self.load(f"expressions/{eid}.png", size)
            head.alpha_composite(face)
            if do_blink:
                # Draw subtle closed-eyelid blink matching character skin tone
                w, h = size
                draw = ImageDraw.Draw(head)
                skin_rgba = _hex_to_rgba(CHAR_SKIN_MAP.get(cid, "#D99B72"), 255)
                ink_rgba = (30, 41, 59, 255)
                for ex_ratio in (155 / 400.0, 245 / 400.0):
                    ex = int(ex_ratio * w)
                    ey = int((216 / 400.0) * h)
                    rx = max(10, int(0.055 * w))
                    ry = max(10, int(0.055 * h))
                    draw.ellipse([ex - rx, ey - ry, ex + rx, ey + ry], fill=skin_rgba)
                    lw = max(3, int(0.017 * w))
                    draw.arc([ex - rx + 2, ey - int(ry * 0.4), ex + rx - 2, ey + int(ry * 0.65)], start=15, end=165, fill=ink_rgba, width=lw)
            self._cache[key] = head
        return self._cache[key]


def _ease_out_cubic(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return 1.0 - (1.0 - x) ** 3


def _ease_out_back(x: float) -> float:
    x = min(1.0, max(0.0, x))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((x - 1.0) ** 3) + c1 * ((x - 1.0) ** 2)


def _default_action_for_expression(expr: str, char_idx: int, scene_idx: int) -> str:
    """Choose a lively default animation when a script doesn't specify one."""
    if expr in {"excited", "laughing"}:
        return "jump_celebrate"
    if expr in {"happy", "proud", "inspired"}:
        return "bounce"
    if expr in {"thinking", "skeptical", "curious"}:
        return "lean_in"
    if expr in {"worried", "confused", "angry", "sad"}:
        return "shake_head"
    if expr in {"surprised", "shocked"}:
        return "entrance_pop"
    if scene_idx == 0:
        return "walk_in_left" if char_idx == 0 else "walk_in_right"
    if expr in {"determined", "confident", "focused"}:
        return "talk_nod"
    return ("wave_sway", "float_bob", "talk_nod")[char_idx % 3]


def _compute_character_motion(
    action: str,
    t_sec: float,
    local_t: float,
    progress: float,
    char_idx: int,
    target_x: int,
    width: int,
    is_speaking: bool,
) -> tuple[float, float, float, float, float, float, float, float]:
    """Return (cx, offset_y, head_bob, head_tilt_deg, body_tilt_deg, scale_x, scale_y, shadow_scale)."""
    phase = t_sec * 2.0 * math.pi + char_idx * 1.15
    cx = float(target_x)
    offset_y = 0.0
    head_bob = 7.0 * math.sin(phase * 1.25)
    head_tilt = 2.0 * math.sin(phase * 0.75)
    body_tilt = 1.0 * math.sin(phase * 0.6)
    scale_x = 1.0 + 0.012 * math.sin(phase * 1.0)
    scale_y = 1.0 - 0.012 * math.sin(phase * 1.0)
    shadow_scale = 1.0

    # Universal snappy entrance pop when entering a scene
    intro_dur = 0.55
    if action == "walk_in_left":
        e = _ease_out_cubic(min(1.0, local_t / 0.75))
        cx = (-180.0) + (target_x + 180.0) * e
        if local_t < 0.75:
            stride = abs(math.sin(local_t * 14.0))
            offset_y -= 26.0 * stride
            body_tilt += 5.5 * math.sin(local_t * 14.0)
            head_tilt -= 3.5 * math.sin(local_t * 14.0)
    elif action == "walk_in_right":
        e = _ease_out_cubic(min(1.0, local_t / 0.75))
        cx = (width + 180.0) + (target_x - (width + 180.0)) * e
        if local_t < 0.75:
            stride = abs(math.sin(local_t * 14.0))
            offset_y -= 26.0 * stride
            body_tilt -= 5.5 * math.sin(local_t * 14.0)
            head_tilt += 3.5 * math.sin(local_t * 14.0)
    elif action == "bounce":
        hop = abs(math.sin(phase * 1.35))
        offset_y -= 28.0 * hop
        head_bob -= 6.0 * hop
        scale_y *= 1.0 + 0.04 * (hop - 0.5)
        scale_x *= 1.0 - 0.03 * (hop - 0.5)
    elif action == "jump_celebrate":
        hop = abs(math.sin(phase * 1.75))
        offset_y -= 52.0 * (hop ** 0.85)
        head_bob -= 10.0 * hop
        head_tilt += 6.0 * math.sin(phase * 1.75)
        body_tilt += 3.5 * math.sin(phase * 0.9)
        scale_y *= 1.0 + 0.06 * (hop - 0.45)
        scale_x *= 1.0 - 0.05 * (hop - 0.45)
    elif action == "pace":
        amp = 48.0
        dx = math.sin(phase * 0.48) * amp
        cx += dx
        stride = abs(math.sin(phase * 1.9))
        offset_y -= 16.0 * stride
        body_tilt += 3.2 * math.cos(phase * 0.48)
    elif action == "lean_in":
        sway = math.sin(phase * 0.85)
        body_tilt += 4.5 * sway
        head_tilt += 7.5 * sway
        cx += 10.0 * sway
        head_bob += 4.0 * math.sin(phase * 1.7)
    elif action == "shake_head":
        shake = math.sin(phase * 2.6)
        head_tilt += 8.0 * shake
        cx += 4.0 * shake
        offset_y -= 5.0 * abs(math.sin(phase * 1.3))
    elif action == "talk_nod":
        nod = math.sin(phase * 2.1)
        head_bob += 11.0 * nod
        head_tilt += 3.8 * math.sin(phase * 1.05)
        offset_y -= 6.0 * abs(math.sin(phase * 1.05))
    elif action == "slide_swap":
        e = _ease_out_cubic(min(1.0, progress * 1.6))
        shift = (1.0 - e) * (72.0 if char_idx % 2 == 0 else -72.0)
        cx += shift
        body_tilt += 3.5 * (1.0 - e) * (-1.0 if char_idx % 2 == 0 else 1.0)
    elif action == "wave_sway":
        sway = math.sin(phase * 0.95)
        body_tilt += 4.8 * sway
        head_tilt -= 3.2 * sway
        offset_y -= 12.0 * abs(sway)
    elif action == "entrance_pop":
        if local_t < intro_dur:
            p = _ease_out_back(local_t / intro_dur)
            scale_x *= max(0.25, p)
            scale_y *= max(0.25, p)
            offset_y += (1.0 - min(1.0, p)) * 60.0
    else:  # float_bob
        head_bob = 9.0 * math.sin(phase * 1.35)
        offset_y -= 8.0 * abs(math.sin(phase * 0.7))

    # Extra lively talk pulse when caption word is actively spoken
    if is_speaking and char_idx == 0:
        speak_pulse = abs(math.sin(t_sec * 16.0))
        head_bob -= 5.5 * speak_pulse
        scale_y *= 1.0 + 0.015 * speak_pulse

    # Ground shadow responds to character height above ground
    shadow_scale = max(0.58, min(1.12, 1.0 + offset_y / 145.0))
    return cx, offset_y, head_bob, head_tilt, body_tilt, scale_x, scale_y, shadow_scale


def _draw_ambient_particles(frame: Image.Image, t_sec: float, scene_idx: int) -> None:
    """Draw soft drifting ambient bokeh/motes so every frame has subtle depth motion."""
    w, h = frame.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for i in range(14):
        seed = (i + 1) * 1.73 + scene_idx * 3.1
        base_x = ((i * 89 + scene_idx * 137) % (w - 80)) + 40
        speed = 24.0 + (i % 5) * 9.0
        px = int(base_x + 28.0 * math.sin(t_sec * (0.45 + (i % 3) * 0.15) + seed))
        py = int((h - ((t_sec * speed + i * 165) % (h + 120))) + 40)
        r = 6 + (i % 4) * 5
        alpha = 22 + (i % 3) * 14
        draw.ellipse([px - r, py - r, px + r, py + r], fill=(255, 255, 255, alpha))
    frame.alpha_composite(overlay)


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
            "-profile:v", "main",
            "-level", "4.1",
            "-preset", str(vid_cfg.get("preset", "medium")),
            "-crf", str(vid_cfg.get("crf", 20)),
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-ar", "48000",
            "-ac", "2",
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

            # Determine active caption state early so speaking character animates with voice
            while chunk_idx + 1 < len(chunks) and t_sec > float(chunks[chunk_idx]["end"]):
                chunk_idx += 1
            active_chunk = None
            is_speaking = False
            if chunk_idx < len(chunks):
                ch_obj = chunks[chunk_idx]
                if float(ch_obj["start"]) - 0.08 <= t_sec <= float(ch_obj["end"]) + 0.12:
                    active_chunk = ch_obj
                    is_speaking = float(ch_obj["start"]) <= t_sec <= float(ch_obj["end"])

            # Soft drifting ambient particles behind characters
            _draw_ambient_particles(frame, t_sec, scene_idx)

            # Composite prop with gentle float + sway rotation
            prop_id = s_data.get("prop")
            chars = s_data.get("characters", [])[:3]
            if prop_id in VALID_PROP_IDS:
                prop_img = cache.load(f"props/{prop_id}.png", (210, 210))
                local_t = max(0.0, t_sec - s_start)
                pop_scale = _ease_out_back(min(1.0, local_t / 0.4))
                prop_angle = 4.5 * math.sin(2.0 * math.pi * (t_sec * 0.65))
                if pop_scale < 0.99 or abs(prop_angle) > 0.35:
                    sz = max(40, int(210 * pop_scale))
                    p_render = prop_img.resize((sz, sz), Image.Resampling.BILINEAR).rotate(
                        prop_angle, resample=Image.Resampling.BICUBIC, expand=True
                    )
                else:
                    p_render = prop_img
                float_y = int(13 * math.sin(2.0 * math.pi * (t_sec * 0.85)))
                prop_x = (width - 270) if len(chars) == 1 else (width - 210) // 2
                px = prop_x + (210 - p_render.width) // 2
                py = 610 + float_y + (210 - p_render.height) // 2
                frame.alpha_composite(p_render, (px, py))

            # Composite layered moving characters (supports up to 3 characters)
            if len(chars) == 1:
                positions = {"left": 290, "center": 540, "right": 790}
                xs = [positions.get(chars[0].get("position", "center"), 540)]
                scales = [1.04]
            elif len(chars) == 2:
                xs = [300, 780]
                scales = [0.92, 0.92]
            elif len(chars) == 3:
                xs = [205, 540, 875]
                scales = [0.76, 0.84, 0.76]
            else:
                xs = []
                scales = []

            local_t = max(0.0, t_sec - s_start)
            for ci, ch in enumerate(chars):
                cid = ch.get("id", "maya")
                if cid not in VALID_CHAR_IDS:
                    cid = "maya"
                expr = ch.get("expression", "neutral")
                if expr not in VALID_EXPR_IDS:
                    expr = "neutral"
                action = ch.get("action")
                if action not in VALID_ACTIONS:
                    action = _default_action_for_expression(expr, ci, scene_idx)

                target_cx = xs[ci]
                base_scale = scales[ci]
                cx_f, offset_y, head_bob, head_tilt, body_tilt, sc_x, sc_y, shadow_sc = _compute_character_motion(
                    action=action,
                    t_sec=t_sec,
                    local_t=local_t,
                    progress=progress,
                    char_idx=ci,
                    target_x=target_cx,
                    width=width,
                    is_speaking=is_speaking,
                )
                cx = int(round(cx_f))

                body_w = max(80, int(460 * base_scale * sc_x))
                body_h = max(80, int(460 * base_scale * sc_y))
                head_w = max(80, int(360 * base_scale * sc_x))
                head_h = max(80, int(360 * base_scale * sc_y))

                # Periodic natural blink offset per character
                blink_period = 3.4 + ci * 0.55
                is_blinking = ((t_sec + ci * 1.37) % blink_period) < 0.12

                body = cache.load(f"characters/{cid}/body.png", (int(460 * base_scale), int(460 * base_scale)))
                if body.size != (body_w, body_h):
                    body = body.resize((body_w, body_h), Image.Resampling.BILINEAR)
                if abs(body_tilt) > 0.35:
                    body = body.rotate(body_tilt, resample=Image.Resampling.BICUBIC, expand=True)

                head = cache.get_composed_head(cid, expr, (int(360 * base_scale), int(360 * base_scale)), blinking=is_blinking)
                if head.size != (head_w, head_h):
                    head = head.resize((head_w, head_h), Image.Resampling.BILINEAR)
                if abs(head_tilt) > 0.35:
                    head = head.rotate(head_tilt, resample=Image.Resampling.BICUBIC, expand=True)

                # Dynamic ground shadow scales with hop height
                sh_w = max(60, int(320 * base_scale * shadow_sc))
                sh_h = max(18, int(44 * shadow_sc))
                shadow = Image.new("RGBA", (sh_w, sh_h), (0, 0, 0, 0))
                sdraw = ImageDraw.Draw(shadow)
                sdraw.ellipse([0, 0, sh_w, sh_h], fill=(15, 23, 42, int(68 * shadow_sc)))
                base_y = 1365
                frame.alpha_composite(shadow, (cx - sh_w // 2, base_y - sh_h // 2 + 2))

                body_x = cx - body.width // 2
                body_y = int(round(base_y - body_h + 28 + offset_y)) - (body.height - body_h) // 2
                frame.alpha_composite(body, (body_x, body_y))

                head_x = cx - head.width // 2
                head_y = int(round(base_y - body_h + 28 + offset_y - int(head_h * 0.62) + head_bob)) - (head.height - head_h) // 2
                frame.alpha_composite(head, (head_x, head_y))

            # Static date + 2-line fact card
            frame.alpha_composite(sa["card"])

            # Active highlighted caption chunk
            if active_chunk is not None:
                _draw_caption_chunk(frame, active_chunk, t_sec, cfg, cap_font)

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

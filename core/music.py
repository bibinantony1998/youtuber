"""Self-generated calm royalty-free ambient background music synthesizer."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf


def generate_background_music(out_path: str | Path, duration_sec: float = 60.0, sample_rate: int = 24000) -> Path:
    """Synthesize a warm, calm pentatonic marimba + pad instrumental WAV with zero copyright."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    n_samples = int(duration_sec * sample_rate)
    t = np.linspace(0.0, duration_sec, n_samples, endpoint=False, dtype=np.float64)

    # Warm C major pentatonic progression (C4, F4, A3, G4 roots)
    chords = [
        (261.63, 329.63, 392.00),  # C
        (174.61, 220.00, 261.63),  # F
        (220.00, 261.63, 329.63),  # Am
        (196.00, 246.94, 293.66),  # G
    ]

    pad = np.zeros(n_samples, dtype=np.float64)
    bar_sec = 4.0
    for i in range(int(np.ceil(duration_sec / bar_sec))):
        start_idx = int(i * bar_sec * sample_rate)
        end_idx = min(n_samples, int((i + 1) * bar_sec * sample_rate))
        if start_idx >= end_idx:
            break
        seg_t = t[start_idx:end_idx] - i * bar_sec
        seg_len = end_idx - start_idx
        env = np.sin(np.pi * np.linspace(0.0, 1.0, seg_len)) ** 0.7
        chord = chords[i % len(chords)]
        chord_wave = sum(np.sin(2.0 * np.pi * freq * seg_t) for freq in chord) / len(chord)
        pad[start_idx:end_idx] += 0.22 * env * chord_wave

    # Soft marimba-style eighth-note plucks every 0.5s
    notes = [523.25, 659.25, 587.33, 440.00, 523.25, 659.25, 783.99, 659.25]
    pluck_step = 0.5
    pluck_dur = 0.45
    pluck_samples = int(pluck_dur * sample_rate)
    pt = np.linspace(0.0, pluck_dur, pluck_samples, endpoint=False)
    pluck_env = np.exp(-7.5 * pt) * (1.0 - np.exp(-120.0 * pt))

    plucks = np.zeros(n_samples, dtype=np.float64)
    num_plucks = int(duration_sec / pluck_step)
    for k in range(num_plucks):
        idx = int(k * pluck_step * sample_rate)
        avail = min(pluck_samples, n_samples - idx)
        if avail <= 0:
            break
        freq = notes[k % len(notes)]
        wave = 0.75 * np.sin(2.0 * np.pi * freq * pt[:avail]) + 0.25 * np.sin(4.0 * np.pi * freq * pt[:avail])
        plucks[idx : idx + avail] += 0.20 * pluck_env[:avail] * wave

    mix = pad + plucks
    # Smooth fade-in and fade-out
    fade_n = min(int(1.2 * sample_rate), n_samples // 4)
    mix[:fade_n] *= np.linspace(0.0, 1.0, fade_n)
    mix[-fade_n:] *= np.linspace(1.0, 0.0, fade_n)

    peak = np.max(np.abs(mix)) or 1.0
    mix = (mix / peak * 0.45).astype(np.float32)
    sf.write(str(out), mix, sample_rate)
    return out

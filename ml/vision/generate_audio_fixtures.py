"""Generate deterministic valid .ogg audio fixtures for MilkShield's 5 Bangla scripts (ADR-007).

Studio-recorded or human-reviewed Bangla voice clips can replace these files
in frontend/public/audio/bn/ with zero application code changes.
"""

from __future__ import annotations

import math
import shutil
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
AUDIO_OUT_DIR = ROOT_DIR / "frontend" / "public" / "audio" / "bn"

# Distinct acoustic cue patterns (freq_hz_1, freq_hz_2, duration_sec) per severity tier
SCRIPT_AUDIO_SPECS: dict[str, tuple[float, float, float]] = {
    "red_01.ogg": (880.0, 660.0, 1.2),
    "amber_01.ogg": (587.33, 493.88, 1.0),
    "green_01.ogg": (523.25, 659.25, 0.9),
    "abstain_photo_01.ogg": (392.0, 349.23, 0.9),
    "abstain_weather_01.ogg": (440.0, 392.0, 0.9),
}


def _write_pcm_wav(path: Path, freq_a: float, freq_b: float, duration_sec: float) -> None:
    sample_rate = 16000
    total_samples = int(sample_rate * duration_sec)
    half = total_samples // 2

    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)

        frames = bytearray()
        for idx in range(total_samples):
            freq = freq_a if idx < half else freq_b
            # Smooth attack/decay envelope to avoid clicks
            t = idx / sample_rate
            env = min(1.0, idx / 400.0) * min(1.0, (total_samples - idx) / 400.0)
            sample = int(12000 * env * math.sin(2.0 * math.pi * freq * t))
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))


def generate_audio_fixtures(out_dir: Path = AUDIO_OUT_DIR) -> list[Path]:
    """Generate deterministic valid Ogg/Opus or Ogg/Vorbis audio files for all 5 scripts."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin is None:
        raise RuntimeError("ffmpeg binary is required to encode .ogg audio fixtures")

    out_dir.mkdir(parents=True, exist_ok=True)
    generated: list[Path] = []

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        for filename, (freq_a, freq_b, duration_sec) in SCRIPT_AUDIO_SPECS.items():
            wav_file = tmp_path / f"{filename}.wav"
            ogg_file = out_dir / filename
            _write_pcm_wav(wav_file, freq_a, freq_b, duration_sec)
            subprocess.run(
                [
                    ffmpeg_bin,
                    "-y",
                    "-loglevel",
                    "error",
                    "-i",
                    str(wav_file),
                    "-c:a",
                    "libopus",
                    "-b:a",
                    "24k",
                    str(ogg_file),
                ],
                check=True,
            )
            generated.append(ogg_file)

    return generated


if __name__ == "__main__":
    paths = generate_audio_fixtures()
    for p in paths:
        print(f"Generated {p} ({p.stat().st_size} bytes)")

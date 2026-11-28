"""Synthesize the fixed Bangla advisory scripts into speech (.ogg) for the farmer PWA.

The text comes verbatim from backend/app/modules/advisory/constants_scripts.py, so the
audio always says exactly the human-reviewed script — no generated wording.

This is an interim neural-TTS voice (Microsoft Edge `bn-BD-NabanitaNeural`), replacing
the earlier tone fixtures. The roadmap's P1 item (human-recorded clips approved by
Bangla-speaking food-safety reviewers) still applies; drop recorded files in with the
same names to replace these.

Requires: pip install edge-tts imageio-ffmpeg   (needs internet for synthesis)
Run from the repo root: python ml/vision/generate_bangla_tts.py
"""

from __future__ import annotations

import asyncio
import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

import edge_tts
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_FILE = ROOT / "backend" / "app" / "modules" / "advisory" / "constants_scripts.py"
AUDIO_DIR = ROOT / "frontend" / "public"
VOICE = "bn-BD-NabanitaNeural"
RATE = "-5%"  # slightly slower for low-literacy listeners


def load_scripts() -> dict:
    """Read ADVISORY_SCRIPTS without importing the whole backend package."""
    source = SCRIPTS_FILE.read_text(encoding="utf-8")
    source = source.replace("from app.modules.advisory.schemas import AdvisoryTier, ScriptId", "AdvisoryTier = ScriptId = str")
    spec = importlib.util.spec_from_loader("advisory_scripts", loader=None)
    module = importlib.util.module_from_spec(spec)
    exec(compile(source, str(SCRIPTS_FILE), "exec"), module.__dict__)  # noqa: S102 - trusted repo file
    return module.ADVISORY_SCRIPTS


async def synthesize(text: str, mp3_path: Path) -> None:
    for attempt in range(10):
        # the service intermittently returns no audio; alternating the rate parameter helps
        rate = RATE if attempt % 2 == 0 else "+0%"
        try:
            await asyncio.wait_for(edge_tts.Communicate(text, VOICE, rate=rate).save(str(mp3_path)), 60)
            if mp3_path.stat().st_size > 0:
                return
        except (edge_tts.exceptions.EdgeTTSException, OSError, TimeoutError) as error:  # network hiccups: retry
            print(f"  retry {attempt + 1}: {type(error).__name__}")
        await asyncio.sleep(3 + 3 * attempt)
    raise RuntimeError(f"TTS failed for: {text[:40]}")


def to_ogg(mp3_path: Path, ogg_path: Path) -> None:
    subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(mp3_path),
         "-af", "adelay=250,apad=pad_dur=0.3,loudnorm=I=-16:TP=-1.5",
         "-c:a", "libopus", "-b:a", "32k", "-ar", "48000", "-ac", "1", str(ogg_path)],
        check=True,
    )


def main() -> int:
    scripts = load_scripts()
    with tempfile.TemporaryDirectory() as tmp:
        for script_id, entry in scripts.items():
            ogg_path = AUDIO_DIR / entry["audio_asset_path"].lstrip("/")
            mp3_path = Path(tmp) / f"{script_id}.mp3"
            asyncio.run(synthesize(entry["bangla_text"], mp3_path))
            to_ogg(mp3_path, ogg_path)
            print(f"{script_id}: {ogg_path.relative_to(ROOT)} ({ogg_path.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

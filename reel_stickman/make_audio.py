"""Genera la locución neural en español (es-ES-AlvaroNeural), marcas de tiempo por palabra y mezcla de audio."""

from __future__ import annotations

import asyncio
import json
import math
import struct
import subprocess
import wave
from pathlib import Path

import edge_tts

OUT_DIR = Path(__file__).resolve().parent
SCRIPT_TEXT = (
    "Tienes el mejor local del barrio, pero casi nadie te encuentra. "
    "En el móvil ven una ficha sin web y llaman al de al lado. "
    "Con tu mini web y botón directo a WhatsApp, te escriben al instante. "
    "Escríbenos DEMO y te preparamos la tuya gratis."
)


async def generate_tts() -> tuple[float, list[dict]]:
    communicate = edge_tts.Communicate(SCRIPT_TEXT, "es-ES-AlvaroNeural", rate="+6%", boundary="WordBoundary")
    audio_chunks = bytearray()
    words: list[dict] = []

    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_chunks.extend(chunk["data"])
        elif chunk["type"] == "WordBoundary":
            start_s = chunk["offset"] / 10_000_000.0
            dur_s = chunk["duration"] / 10_000_000.0
            words.append(
                {
                    "text": chunk["text"],
                    "start": round(start_s, 3),
                    "end": round(start_s + dur_s, 3),
                }
            )

    voice_mp3 = OUT_DIR / "voice.mp3"
    voice_mp3.write_bytes(bytes(audio_chunks))

    # Obtener duración real con ffprobe
    res = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(voice_mp3),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    voice_dur = float(res.stdout.strip())
    if not words:
        tokens = SCRIPT_TEXT.split()
        step = voice_dur / max(1, len(tokens))
        words = [
            {"text": tok, "start": round(i * step, 3), "end": round((i + 1) * step, 3)}
            for i, tok in enumerate(tokens)
        ]
    duration = voice_dur + 0.8
    return duration, words


def generate_music_bed(duration: float, path: Path) -> None:
    sr = 48000
    n_samples = int(duration * sr)
    freqs = [220.0, 277.18, 329.63, 440.0]  # A major warm pad
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(n_samples):
            t = i / sr
            env = min(1.0, t / 0.5) * min(1.0, (duration - t) / 0.6)
            val = sum(math.sin(2 * math.pi * f * t) for f in freqs) / len(freqs)
            # Subtle pulse
            pulse = 0.75 + 0.25 * math.sin(2 * math.pi * 2.0 * t)
            sample = int(max(-1.0, min(1.0, val * env * pulse * 0.14)) * 32767)
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))


def main() -> None:
    duration, words = asyncio.run(generate_tts())
    (OUT_DIR / "caps.json").write_text(
        json.dumps({"duration": round(duration, 2), "words": words}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    bed_wav = OUT_DIR / "bed.wav"
    generate_music_bed(duration, bed_wav)

    audio_mix = OUT_DIR / "audio_mix.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(OUT_DIR / "voice.mp3"),
            "-i",
            str(bed_wav),
            "-filter_complex",
            "[1:a]volume=0.22[b];[0:a][b]amix=inputs=2:duration=longest:dropout_transition=2",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(audio_mix),
        ],
        check=True,
        capture_output=True,
    )
    print(f"Audio listo: {duration:.2f}s | Palabras: {len(words)}")


if __name__ == "__main__":
    main()

"""Fábrica automática de contenido para Instagram (Carruseles + Shorts estilo Finanzas/ROI).

Lee instagram/calendario_contenido.json, toma el siguiente contenido pendiente,
lo renderiza en instagram/cola_publicacion/<id>/ (PNGs o MP4 + caption.txt) y actualiza estado_contenido.json.
"""

from __future__ import annotations

import asyncio
import base64
import html
import json
import math
import struct
import subprocess
import wave
from pathlib import Path
from typing import Any

import edge_tts
from playwright.sync_api import sync_playwright

IG_DIR = Path(__file__).resolve().parent
BASE_DIR = IG_DIR.parent
CALENDAR_JSON = IG_DIR / "calendario_contenido.json"
STATE_JSON = IG_DIR / "estado_contenido.json"
QUEUE_DIR = IG_DIR / "cola_publicacion"
LOGO_SVG = (BASE_DIR / "logo.svg").read_text(encoding="utf-8")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

BASE_CSS = """
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@700;800&display=swap');
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1080px; height: 1350px; background: #FAF6F0; color: #1C1917;
    font-family: 'Inter', -apple-system, sans-serif;
    padding: 76px 84px; display: flex; flex-direction: column; justify-content: space-between;
  }
  .top { display: flex; justify-content: space-between; align-items: center; }
  .brand-inline svg { height: 64px; width: auto; display: block; }
  .pill { display: inline-block; padding: 12px 26px; border-radius: 999px; font-size: 22px; font-weight: 700; }
  h1 { font-family: 'Plus Jakarta Sans', sans-serif; font-size: 68px; line-height: 1.08; letter-spacing: -0.03em; color: #1C1917; font-weight: 800; }
  p.sub { font-size: 31px; line-height: 1.48; color: #57534E; margin-top: 24px; }
  .footer { display: flex; justify-content: space-between; align-items: center; font-size: 23px; font-weight: 600; color: #78716C; border-top: 2px solid #E5DDD0; padding-top: 26px; }
"""


def build_carousel(item: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    colors = [
        ("#BAE6FD", "#0369A1"),
        ("#FDE6D8", "#9A3412"),
        ("#A7F3D0", "#064E3B"),
        ("#1C1917", "#FAF6F0"),
    ]
    slides = item["slides"]
    for idx, s in enumerate(slides, start=1):
        bg, fg = colors[(idx - 1) % len(colors)]
        html_str = f"""<!DOCTYPE html><html><head><meta charset="UTF-8"><style>{BASE_CSS}</style></head><body>
        <div class="top"><div class="brand-inline">{LOGO_SVG}</div><span class="pill" style="background:{bg};color:{fg}">{html.escape(s['tag'])}</span></div>
        <div>
          <h1>{html.escape(s['h1'])}</h1>
          <p class="sub">{html.escape(s['sub'])}</p>
        </div>
        <div class="footer"><span>{idx} de {len(slides)}</span><span style="color:#1C1917">@impulsolocal.bcn</span></div>
        </body></html>"""
        html_p = out_dir / f"slide{idx}.html"
        png_p = out_dir / f"slide{idx}.png"
        html_p.write_text(html_str, encoding="utf-8")
        subprocess.run(
            [CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--window-size=1080,1350", f"--screenshot={png_p}", html_p.as_uri()],
            check=True,
            capture_output=True,
        )
        html_p.unlink(missing_ok=True)
    (out_dir / "caption.txt").write_text(item["caption"], encoding="utf-8")


async def _tts_async(text: str, voice_mp3: Path) -> tuple[float, list[dict[str, Any]]]:
    comm = edge_tts.Communicate(text, "es-ES-XimenaNeural", rate="+3%", boundary="WordBoundary")
    buf = bytearray()
    words: list[dict[str, Any]] = []
    async for ch in comm.stream():
        if ch["type"] == "audio":
            buf.extend(ch["data"])
        elif ch["type"] == "WordBoundary":
            st = ch["offset"] / 10_000_000.0
            du = ch["duration"] / 10_000_000.0
            words.append({"text": ch["text"], "start": round(st, 3), "end": round(st + du, 3)})
    voice_mp3.write_bytes(bytes(buf))
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(voice_mp3)],
        capture_output=True,
        text=True,
        check=True,
    )
    dur = float(res.stdout.strip()) + 0.8
    return dur, words


def _make_bed(dur: float, bed_wav: Path) -> None:
    sr = 48000
    n = int(dur * sr)
    # Progresión emocional cálida (Em9 -> Cmaj7 -> G -> D/F#) con armónicos suaves
    chords = [
        [164.81, 246.94, 293.66, 369.99],
        [130.81, 196.00, 246.94, 329.63],
        [196.00, 246.94, 293.66, 392.00],
        [146.83, 220.00, 293.66, 369.99],
    ]
    cue_times = [0.1, dur * 0.30, dur * 0.62, dur * 0.72]
    seg = max(1.0, dur / len(chords))
    with wave.open(str(bed_wav), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        raw = bytearray()
        for i in range(n):
            t = i / sr
            c_idx = min(len(chords) - 1, int(t / seg))
            local_t = t - c_idx * seg
            chord_env = min(1.0, local_t / 0.35) * min(1.0, (seg - local_t) / 0.35 + 0.35)
            master_env = min(1.0, t / 0.5) * min(1.0, (dur - t) / 0.6)
            pad = sum(math.sin(2 * math.pi * f * t) + 0.25 * math.sin(4 * math.pi * f * t) for f in chords[c_idx]) / (len(chords[c_idx]) * 1.25)
            pulse = 0.85 + 0.15 * math.sin(2 * math.pi * 1.5 * t)
            sfx = 0.0
            for ct in cue_times:
                dt = t - ct
                if 0.0 <= dt <= 0.18:
                    sfx += math.sin(2 * math.pi * (880 + 440 * (dt / 0.18)) * dt) * math.exp(-dt * 24) * 0.38
            val = pad * chord_env * master_env * pulse * 0.18 + sfx
            raw.extend(struct.pack("<h", int(max(-1.0, min(1.0, val)) * 32767)))
        wf.writeframes(bytes(raw))


def build_reel(item: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    voice_mp3 = out_dir / "voice.mp3"
    bed_wav = out_dir / "bed.wav"
    audio_mix = out_dir / "audio_mix.wav"
    out_mp4 = out_dir / "reel.mp4"
    qa_jpg = out_dir / "qa_sheet.jpg"

    dur, words = asyncio.run(_tts_async(item["voz"], voice_mp3))
    _make_bed(dur, bed_wav)
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(voice_mp3), "-i", str(bed_wav), "-filter_complex", "[1:a]volume=0.22[b];[0:a][b]amix=inputs=2:duration=longest", "-ar", "48000", "-ac", "2", str(audio_mix)],
        check=True,
        capture_output=True,
    )

    cfg = {
        "duration": round(dur, 2),
        "words": words,
        "titulo": item["titulo"],
        "metrica_antes": item["metrica_antes"],
        "metrica_despues": item["metrica_despues"],
        "valor_antes": item["valor_antes"],
        "valor_despues": item["valor_despues"],
    }

    fps = 30
    total_frames = int(dur * fps)
    ffmpeg_cmd = [
        "ffmpeg", "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(fps), "-i", "-",
        "-i", str(audio_mix), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17",
        "-af", "loudnorm=I=-15.0:TP=-1.5:LRA=4.0", "-c:a", "aac", "-b:a", "224k", "-ar", "48000", "-shortest", str(out_mp4),
    ]

    with (out_dir / "ffmpeg.log").open("w", encoding="utf-8") as ferr:
        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=ferr)
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1080, "height": 1920})
            page.goto((IG_DIR / "short_finanzas.html").as_uri(), wait_until="load")
            page.evaluate("(c) => window.setShortConfig(c)", cfg)
            for idx in range(total_frames):
                data_url = page.evaluate("(t) => window.renderFrame(t)", idx / fps)
                proc.stdin.write(base64.b64decode(data_url.split(",", 1)[1]))
            browser.close()
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("Error en FFmpeg al generar el Reel")

    subprocess.run(
        ["ffmpeg", "-y", "-i", str(out_mp4), "-vf", "fps=1,scale=360:-1,tile=5x3", "-frames:v", "1", str(qa_jpg)],
        check=True,
        capture_output=True,
    )
    for tmp in (voice_mp3, bed_wav, audio_mix, out_dir / "ffmpeg.log"):
        tmp.unlink(missing_ok=True)
    (out_dir / "caption.txt").write_text(item["caption"], encoding="utf-8")


def main() -> None:
    calendar: list[dict[str, Any]] = json.loads(CALENDAR_JSON.read_text(encoding="utf-8"))
    state = json.loads(STATE_JSON.read_text(encoding="utf-8")) if STATE_JSON.exists() else {"generados": []}
    done_ids = set(state.get("generados", []))

    pending = [c for c in calendar if c["id"] not in done_ids]
    if not pending:
        print("Todo el calendario actual ya fue generado.")
        return

    item = pending[0]
    out_dir = QUEUE_DIR / item["id"]
    print(f"Generando {item['id']} ({item['tipo']}): {item['titulo']}...")
    if item["tipo"] == "carrusel":
        build_carousel(item, out_dir)
    else:
        build_reel(item, out_dir)

    done_ids.add(item["id"])
    STATE_JSON.write_text(json.dumps({"generados": sorted(done_ids)}, indent=2), encoding="utf-8")
    print(f"Listo en {out_dir}")


if __name__ == "__main__":
    main()

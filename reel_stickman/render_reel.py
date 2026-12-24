"""Renderiza el Reel Stickman 3D (1080x1920 @ 30fps) con Three.js + Playwright + FFmpeg (-15 LUFS) y genera qa_sheet.jpg."""

from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright

DIR = Path(__file__).resolve().parent
OUT_MP4 = DIR.parent / "instagram" / "reel_stickman_bcn.mp4"
QA_JPG = DIR / "qa_sheet.jpg"
FPS = 30


def main() -> None:
    caps = json.loads((DIR / "caps.json").read_text(encoding="utf-8"))
    duration = float(caps["duration"])
    total_frames = int(duration * FPS)
    OUT_MP4.parent.mkdir(parents=True, exist_ok=True)

    ffmpeg_cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "image2pipe",
        "-vcodec",
        "mjpeg",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-i",
        str(DIR / "audio_mix.wav"),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "17",
        "-af",
        "loudnorm=I=-15.0:TP=-1.5:LRA=4.0",
        "-c:a",
        "aac",
        "-b:a",
        "224k",
        "-ar",
        "48000",
        "-shortest",
        str(OUT_MP4),
    ]
    log_file = DIR / "ffmpeg.log"
    with log_file.open("w", encoding="utf-8") as ferr:
        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=ferr)

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--use-gl=angle", "--use-angle=swiftshader"])
            page = browser.new_page(viewport={"width": 1080, "height": 1920})
            page.goto((DIR / "scene.html").as_uri(), wait_until="load")
            page.wait_for_function("() => typeof THREE !== 'undefined' && typeof window.renderFrame === 'function'")
            page.evaluate("(c) => window.setCaps(c)", caps)

            for frame_idx in range(total_frames):
                t = frame_idx / FPS
                data_url = page.evaluate("(t) => window.renderFrame(t)", t)
                b64 = data_url.split(",", 1)[1]
                proc.stdin.write(base64.b64decode(b64))
                if frame_idx % 90 == 0:
                    print(f"Frame {frame_idx}/{total_frames}", flush=True)

            browser.close()

        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg error ({ret}), ver {log_file}")

    # Generar hoja de contacto QA (1 fps, 5x3)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(OUT_MP4),
            "-vf",
            "fps=1,scale=360:-1,tile=5x3",
            str(QA_JPG),
        ],
        check=True,
        capture_output=True,
    )
    print(f"Reel listo: {OUT_MP4} ({total_frames} frames, {duration:.2f}s) | QA: {QA_JPG}")


if __name__ == "__main__":
    main()

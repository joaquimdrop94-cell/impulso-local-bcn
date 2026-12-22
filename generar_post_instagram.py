"""Genera el avatar oficial de Instagram (1080x1080) y las 4 plantillas de Post #1 (1080x1350) con el logo oficial."""

from __future__ import annotations

import subprocess
from pathlib import Path

BASE_DIR = Path(r"C:\Users\jmoli\.gemini\antigravity\scratch\agencia-local-bcn")
OUT_DIR = BASE_DIR / "instagram" / "post-01"
LOGO_SVG = (BASE_DIR / "logo.svg").read_text(encoding="utf-8")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

BASE_CSS = """
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@700;800&display=swap');
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1080px; height: 1350px; background: #FAF6F0; color: #1C1917;
    font-family: 'Inter', -apple-system, sans-serif;
    padding: 76px 84px; display: flex; flex-direction: column; justify-content: space-between;
    position: relative; overflow: hidden;
  }
  .top { display: flex; justify-content: space-between; align-items: center; }
  .brand-inline svg { height: 64px; width: auto; display: block; }
  .pill { display: inline-block; padding: 12px 26px; border-radius: 999px; font-size: 22px; font-weight: 700; }
  h1 { font-family: 'Plus Jakarta Sans', sans-serif; font-size: 72px; line-height: 1.08; letter-spacing: -0.03em; color: #1C1917; font-weight: 800; }
  p.sub { font-size: 31px; line-height: 1.48; color: #57534E; margin-top: 24px; }
  .card { background: #FFFFFF; border: 2px solid #E5DDD0; border-radius: 34px; padding: 46px; box-shadow: 0 24px 60px rgba(28,25,23,0.05); }
  .footer { display: flex; justify-content: space-between; align-items: center; font-size: 23px; font-weight: 600; color: #78716C; border-top: 2px solid #E5DDD0; padding-top: 26px; }
"""

PROFILE_HTML = """<!DOCTYPE html><html><head><meta charset="UTF-8"><style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { width: 1080px; height: 1080px; background: #FAF6F0; display: flex; align-items: center; justify-content: center; }
</style></head><body>
  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="820" height="820">
    <circle cx="50" cy="50" r="42" fill="#BAE6FD"/>
    <path d="M50 18c-12 0-21.5 9.5-21.5 21.5 0 15 21.5 36 21.5 36s21.5-21 21.5-36C71.5 27.5 62 18 50 18z" fill="#1C1917"/>
    <path d="M50 29l-8.5 10h5.5v13h6V39h5.5L50 29z" fill="#FAF6F0"/>
    <circle cx="77" cy="23" r="9.5" fill="#A7F3D0" stroke="#FAF6F0" stroke-width="3.5"/>
  </svg>
</body></html>"""

SLIDES = [
    (
        "slide1",
        f"""<!DOCTYPE html><html><head><meta charset="UTF-8"><style>{BASE_CSS}</style></head><body>
        <div class="top"><div class="brand-inline">{LOGO_SVG}</div><span class="pill" style="background:#BAE6FD;color:#0369A1">BARCELONA</span></div>
        <div>
          <span class="pill" style="background:#FDE6D8;color:#9A3412;margin-bottom:26px">VISIBILIDAD LOCAL</span>
          <h1>¿Tu negocio sale en Google Maps pero NO te llaman?</h1>
          <p class="sub">3 errores silenciosos que hacen que los clientes de tu barrio elijan a tu competencia.</p>
        </div>
        <div class="footer"><span>Desliza para verlos →</span><span style="color:#1C1917">@impulsolocal.bcn</span></div>
        </body></html>""",
    ),
    (
        "slide2",
        f"""<!DOCTYPE html><html><head><meta charset="UTF-8"><style>{BASE_CSS}</style></head><body>
        <div class="top"><div class="brand-inline">{LOGO_SVG}</div><span class="pill" style="background:#FDE6D8;color:#9A3412">ERROR 01</span></div>
        <div>
          <h1>Sin web ni botón directo a WhatsApp</h1>
          <p class="sub">Tus clientes no quieren copiar un teléfono ni rellenar formularios. Quieren escribirte en 1 clic.</p>
          <div class="card" style="margin-top:40px;display:flex;flex-direction:column;gap:20px">
            <div style="font-size:23px;color:#78716C;font-weight:600">Así conectamos tu negocio al móvil del cliente:</div>
            <div style="background:#A7F3D0;color:#064E3B;padding:28px;border-radius:20px;font-size:31px;font-weight:800;text-align:center">💬 Pedir información por WhatsApp</div>
          </div>
        </div>
        <div class="footer"><span>Error 1 de 3</span><span style="color:#1C1917">@impulsolocal.bcn</span></div>
        </body></html>""",
    ),
    (
        "slide3",
        f"""<!DOCTYPE html><html><head><meta charset="UTF-8"><style>{BASE_CSS}</style></head><body>
        <div class="top"><div class="brand-inline">{LOGO_SVG}</div><span class="pill" style="background:#BAE6FD;color:#0369A1">ERROR 02</span></div>
        <div>
          <h1>Fotos oscuras o ficha abandonada</h1>
          <p class="sub">La primera impresión en Google Maps decide en segundos si entran a tu local o pasan de largo.</p>
          <div class="card" style="margin-top:40px;display:grid;grid-template-columns:1fr 1fr;gap:24px">
            <div style="background:#FAF6F0;padding:30px;border-radius:22px;border:2px solid #E5DDD0">
              <div style="font-size:24px;font-weight:800;color:#9A3412;margin-bottom:10px">✕ Antes</div>
              <div style="font-size:24px;color:#78716C">Sin horarios, sin fotos reales del servicio y web caída.</div>
            </div>
            <div style="background:#A7F3D0;padding:30px;border-radius:22px">
              <div style="font-size:24px;font-weight:800;color:#064E3B;margin-bottom:10px">✓ Después</div>
              <div style="font-size:24px;color:#064E3B">Fotos profesionales, ficha clara y reseñas activas.</div>
            </div>
          </div>
        </div>
        <div class="footer"><span>Error 2 de 3</span><span style="color:#1C1917">@impulsolocal.bcn</span></div>
        </body></html>""",
    ),
    (
        "slide4",
        f"""<!DOCTYPE html><html><head><meta charset="UTF-8"><style>{BASE_CSS}</style></head><body>
        <div class="top"><div class="brand-inline">{LOGO_SVG}</div><span class="pill" style="background:#A7F3D0;color:#064E3B">SIN COMPROMISO</span></div>
        <div class="card" style="padding:62px;border:3px solid #BAE6FD">
          <span class="pill" style="background:#BAE6FD;color:#0369A1;margin-bottom:26px">BARCELONA · ESTUDIO LOCAL</span>
          <h1 style="font-size:64px">¿Quieres ver cómo quedaría tu web?</h1>
          <p class="sub">Escríbenos <strong>"DEMO"</strong> por mensaje directo y te preparamos una vista previa personalizada de tu negocio <strong>totalmente gratis</strong>.</p>
          <div style="margin-top:40px;background:#1C1917;color:#FAF6F0;padding:28px;border-radius:22px;font-size:30px;font-weight:700;text-align:center">📩 Envíanos "DEMO" por DM</div>
        </div>
        <div class="footer"><span>Sants · Eixample · Centro BCN</span><span style="color:#1C1917">@impulsolocal.bcn</span></div>
        </body></html>""",
    ),
]


def render_png(html_path: Path, png_path: Path, size: str) -> None:
    subprocess.run(
        [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            f"--window-size={size}",
            f"--screenshot={png_path}",
            html_path.as_uri(),
        ],
        check=True,
        capture_output=True,
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ig_dir = BASE_DIR / "instagram"
    ig_dir.mkdir(parents=True, exist_ok=True)

    # Avatar 1080x1080
    prof_html = ig_dir / "logo_perfil_instagram.html"
    prof_png = ig_dir / "logo_perfil_instagram.png"
    prof_html.write_text(PROFILE_HTML, encoding="utf-8")
    render_png(prof_html, prof_png, "1080,1080")
    print(f"Avatar generado: {prof_png}")

    for name, html_content in SLIDES:
        html_path = OUT_DIR / f"{name}.html"
        png_path = OUT_DIR / f"{name}.png"
        html_path.write_text(html_content, encoding="utf-8")
        render_png(html_path, png_path, "1080,1350")
        print(f"Slide generada: {png_path}")


if __name__ == "__main__":
    main()

"""Genera las 4 diapositivas 1080x1350 (4:5) del Post #2 de Instagram (WhatsApp vs Llamadas)."""

from __future__ import annotations

import subprocess
from pathlib import Path

BASE_DIR = Path(r"C:\Users\jmoli\.gemini\antigravity\scratch\agencia-local-bcn")
OUT_DIR = BASE_DIR / "instagram" / "post-02"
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
  h1 { font-family: 'Plus Jakarta Sans', sans-serif; font-size: 70px; line-height: 1.08; letter-spacing: -0.03em; color: #1C1917; font-weight: 800; }
  p.sub { font-size: 31px; line-height: 1.48; color: #57534E; margin-top: 24px; }
  .card { background: #FFFFFF; border: 2px solid #E5DDD0; border-radius: 34px; padding: 46px; box-shadow: 0 24px 60px rgba(28,25,23,0.05); }
  .footer { display: flex; justify-content: space-between; align-items: center; font-size: 23px; font-weight: 600; color: #78716C; border-top: 2px solid #E5DDD0; padding-top: 26px; }
"""

SLIDES = [
    (
        "slide1",
        f"""<!DOCTYPE html><html><head><meta charset="UTF-8"><style>{BASE_CSS}</style></head><body>
        <div class="top"><div class="brand-inline">{LOGO_SVG}</div><span class="pill" style="background:#A7F3D0;color:#064E3B">CONVERSIÓN LOCAL</span></div>
        <div>
          <span class="pill" style="background:#BAE6FD;color:#0369A1;margin-bottom:26px">COMPORTAMIENTO EN MÓVIL</span>
          <h1>¿Por qué tus clientes prefieren WhatsApp antes que llamarte?</h1>
          <p class="sub">Si tienen que copiar un número o rellenar un formulario largo, muchos se van al negocio de al lado.</p>
        </div>
        <div class="footer"><span>Desliza para verlo →</span><span style="color:#1C1917">@impulsolocal.bcn</span></div>
        </body></html>""",
    ),
    (
        "slide2",
        f"""<!DOCTYPE html><html><head><meta charset="UTF-8"><style>{BASE_CSS}</style></head><body>
        <div class="top"><div class="brand-inline">{LOGO_SVG}</div><span class="pill" style="background:#FDE6D8;color:#9A3412">MOTIVO 01</span></div>
        <div>
          <h1>Te escriben en 5 segundos con una foto</h1>
          <p class="sub">En reformas, fontanería, cerrajería o tiendas de muebles, el cliente quiere enseñarte lo que busca al instante.</p>
          <div class="card" style="margin-top:38px;display:flex;flex-direction:column;gap:18px">
            <div style="background:#FAF6F0;padding:24px;border-radius:18px;font-size:26px;color:#57534E">📷 *"Hola, tengo esta avería / busco este sofá en Sants, ¿me dais presupuesto?"*</div>
          </div>
        </div>
        <div class="footer"><span>1 de 2</span><span style="color:#1C1917">@impulsolocal.bcn</span></div>
        </body></html>""",
    ),
    (
        "slide3",
        f"""<!DOCTYPE html><html><head><meta charset="UTF-8"><style>{BASE_CSS}</style></head><body>
        <div class="top"><div class="brand-inline">{LOGO_SVG}</div><span class="pill" style="background:#BAE6FD;color:#0369A1">MOTIVO 02</span></div>
        <div>
          <h1>No pierdes consultas cuando estás ocupado</h1>
          <p class="sub">Si estás atendiendo en tienda o en una obra y no puedes coger el teléfono, el mensaje queda guardado para responder luego.</p>
          <div class="card" style="margin-top:38px;background:#A7F3D0;border:0">
            <div style="font-size:30px;font-weight:800;color:#064E3B">✓ Cada clic en tu mini-web abre directamente tu chat de WhatsApp</div>
          </div>
        </div>
        <div class="footer"><span>2 de 2</span><span style="color:#1C1917">@impulsolocal.bcn</span></div>
        </body></html>""",
    ),
    (
        "slide4",
        f"""<!DOCTYPE html><html><head><meta charset="UTF-8"><style>{BASE_CSS}</style></head><body>
        <div class="top"><div class="brand-inline">{LOGO_SVG}</div><span class="pill" style="background:#FDE6D8;color:#9A3412">SIN COMPROMISO</span></div>
        <div class="card" style="padding:62px;border:3px solid #A7F3D0">
          <span class="pill" style="background:#A7F3D0;color:#064E3B;margin-bottom:26px">BARCELONA · NEGOCIOS DE BARRIO</span>
          <h1 style="font-size:62px">¿Quieres una web conectada a tu WhatsApp?</h1>
          <p class="sub">Escríbenos <strong>"WEB"</strong> por mensaje directo y te enseñamos un borrador gratuito adaptado a tu oficio (con logo incluido si no tienes).</p>
          <div style="margin-top:38px;background:#1C1917;color:#FAF6F0;padding:28px;border-radius:22px;font-size:30px;font-weight:700;text-align:center">💬 Comenta o envíanos "WEB"</div>
        </div>
        <div class="footer"><span>Sants · Eixample · Centro BCN</span><span style="color:#1C1917">@impulsolocal.bcn</span></div>
        </body></html>""",
    ),
]


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, html_content in SLIDES:
        html_path = OUT_DIR / f"{name}.html"
        png_path = OUT_DIR / f"{name}.png"
        html_path.write_text(html_content, encoding="utf-8")
        subprocess.run(
            [
                CHROME,
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                "--window-size=1080,1350",
                f"--screenshot={png_path}",
                html_path.as_uri(),
            ],
            check=True,
            capture_output=True,
        )
        html_path.unlink(missing_ok=True)
        print(f"Generada: {png_path}")


if __name__ == "__main__":
    main()

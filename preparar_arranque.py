"""Pre-genera las 10 mejores demos y la cola de contacto HTML/MD para arrancar en 1 clic."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from urllib.parse import quote

import app

BASE_DIR = Path(__file__).resolve().parent
LEADS_JSON = BASE_DIR / "leads_barcelona.json"
PUBLIC_BASE = "https://impulsolocalbcn.pages.dev"


def main() -> None:
    leads = json.loads(LEADS_JSON.read_text(encoding="utf-8"))
    target_barrios = {"Sants", "Poble-sec", "Sant Antoni", "Eixample Esquerra"}
    candidates = [
        l
        for l in leads
        if l.get("prioridad") == "ALTA"
        and l.get("telefono")
        and l.get("barrio") in target_barrios
    ]
    # Priorizar móviles españoles (6xx / 7xx) antes que fijos (93x) para WhatsApp
    def is_mobile(lead: dict) -> int:
        digits = re.sub(r"\D+", "", lead.get("telefono", ""))
        if digits.startswith("34"):
            digits = digits[2:]
        return 0 if digits.startswith(("6", "7")) else 1

    candidates.sort(key=is_mobile)
    top = candidates[:10]

    app.DEMOS_DIR.mkdir(parents=True, exist_ok=True)
    md_lines = [
        "# Cola de Arranque (Top 10 con Teléfono y Demo Lista)\n",
    ]
    cards_html: list[str] = []

    for idx, l in enumerate(top, start=1):
        slug = app.slugify(l["nombre"])
        demo_file = app.DEMOS_DIR / f"{slug}.html"
        demo_html = app.render_demo_html(
            {
                "nombre": l["nombre"],
                "sector": l.get("categoria", ""),
                "barrio": l.get("barrio", "Barcelona"),
                "telefono": l.get("telefono", ""),
                "direccion": l.get("direccion", "Barcelona"),
                "web": l.get("web", ""),
            }
        )
        demo_file.write_text(demo_html, encoding="utf-8")

        public_demo_url = f"{PUBLIC_BASE}/demos/{slug}.html"
        tel_raw = re.sub(r"\D+", "", l.get("telefono", ""))
        wa_num = tel_raw if tel_raw.startswith("34") else f"34{tel_raw}"
        estado_web = l.get("estado_web", "SIN_WEB")
        if estado_web == "SIN_WEB":
            detalle = "no tenéis página web"
        elif estado_web.startswith("WEB_ERROR") or estado_web == "WEB_CAIDA":
            detalle = "vuestra web actual da error al abrirla"
        else:
            detalle = "se puede aprovechar mucho mejor vuestra ficha en Google"

        msg = (
            f"Hola, ¿qué tal? Soy Joaquín, diseñador web aquí en Sants (Impulso Local BCN). "
            f"Estaba mirando negocios de {l['barrio']} en Google Maps y vi {l['nombre']}, pero noté que {detalle}. "
            f"Como trabajo con locales del barrio, os armé un borrador de cómo quedaría vuestra página con botón directo a WhatsApp "
            f"(y si no tenéis logo, os diseño uno sin coste adicional). "
            f"¿Os importa si os paso por aquí una captura o el enlace para que lo veáis sin compromiso? ¡Un saludo!"
        )
        wa_url = f"https://wa.me/{wa_num}?text={quote(msg)}"

        md_lines.append(f"## {idx}. {l['nombre']} ({l['barrio']})")
        md_lines.append(f"- **Oficio:** {l['categoria']} | **Web:** `{l['estado_web']}`")
        md_lines.append(f"- **Dirección:** {l['direccion'] or 'Ver en Maps'}")
        md_lines.append(f"- **Demo pública:** {public_demo_url}")
        md_lines.append(f"- **Enviar WhatsApp:** {wa_url}\n")

        cards_html.append(f"""
        <div class="card">
          <div class="top-row">
            <span class="pill">{idx}. {html.escape(l.get('barrio', 'Barcelona'))}</span>
            <span class="tag">{html.escape(l.get('estado_web', ''))}</span>
          </div>
          <h3>{html.escape(l['nombre'])}</h3>
          <p class="meta">{html.escape(l.get('categoria', ''))} · {html.escape(l.get('direccion') or 'Ver en Google Maps')}<br/>📞 {html.escape(l.get('telefono', ''))}</p>
          <div class="actions">
            <a class="btn btn-mint" href="{wa_url}" target="_blank">💬 Enviar WhatsApp</a>
            <button class="btn btn-outline" onclick='copyMsg({json.dumps(msg)})'>📋 Copiar mensaje</button>
            <a class="btn btn-blue" href="{public_demo_url}" target="_blank">🌐 Demo</a>
            <a class="btn btn-outline" href="{html.escape(l.get('google_maps_url', '#'))}" target="_blank">🗺️ Maps</a>
          </div>
        </div>""")

    try:
        (BASE_DIR / "cola_arranque_manana.md").write_text("\n".join(md_lines), encoding="utf-8")
    except PermissionError:
        pass

    page_html = f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Cola de Arranque · Impulso Local BCN</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Inter', 'Segoe UI', sans-serif; }}
    body {{ background: #FAF6F0; color: #1C1917; padding: 28px 18px 60px; }}
    .wrap {{ max-width: 960px; margin: 0 auto; }}
    header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 24px; flex-wrap: wrap; gap: 12px; }}
    h1 {{ font-size: 26px; }}
    .sub {{ color: #78716C; font-size: 14px; margin-top: 4px; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 16px; }}
    .card {{ background: #FFFFFF; border: 1px solid #E5DDD0; border-radius: 16px; padding: 18px; display: flex; flex-direction: column; gap: 10px; box-shadow: 0 6px 20px rgba(28,25,23,0.04); }}
    .top-row {{ display: flex; justify-content: space-between; align-items: center; }}
    .pill {{ background: #FDE6D8; color: #9A3412; font-size: 12px; font-weight: 700; padding: 4px 10px; border-radius: 999px; }}
    .tag {{ font-size: 11px; font-weight: 700; color: #78716C; }}
    h3 {{ font-size: 18px; }}
    .meta {{ font-size: 13px; color: #57534E; line-height: 1.55; }}
    .actions {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: auto; padding-top: 6px; }}
    .btn {{ padding: 9px 13px; border-radius: 10px; text-decoration: none; font-size: 13px; font-weight: 700; display: inline-flex; align-items: center; gap: 6px; }}
    .btn-mint {{ background: #A7F3D0; color: #064E3B; }}
    .btn-blue {{ background: #BAE6FD; color: #0369A1; }}
    .btn-outline {{ background: #FAF6F0; color: #1C1917; border: 1px solid #E5DDD0; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <h1>Cola de Arranque · Top 10 Prospectos</h1>
        <p class="sub">Haz clic en "Enviar WhatsApp" para abrir el chat con el mensaje y el enlace real de su demo ya escritos.</p>
      </div>
      <a class="btn btn-outline" href="index.html">← Volver al inicio</a>
    </header>
    <div class="grid">{''.join(cards_html)}</div>
  </div>
  <script>
    function copyMsg(txt) {{
      navigator.clipboard.writeText(txt);
      alert('Mensaje copiado. Pégalo en WhatsApp.');
    }}
  </script>
</body>
</html>"""
    out_html = BASE_DIR / "cola_arranque_manana.html"
    out_html.write_text(page_html, encoding="utf-8")
    print(f"Generado {out_html.name} con {len(top)} tarjetas")


if __name__ == "__main__":
    main()

"""Generador automático de auditorías visuales y guiones de WhatsApp/visita presencial.

Lee leads_barcelona.json y genera:
1. Mensajes personalizados en mensajes_whatsapp.md para los mejores prospectos.
2. Fichas de auditoría HTML de 1 página en auditorias/ para enseñar en el iPhone o enviar por WhatsApp.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
LEADS_JSON = BASE_DIR / "leads_barcelona.json"
AUDITS_DIR = BASE_DIR / "auditorias"
WHATSAPP_MD = BASE_DIR / "mensajes_whatsapp.md"


def slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return cleaned[:60] or "negocio"


def build_pitch(lead: dict[str, Any]) -> str:
    nombre = lead["nombre"]
    estado_web = lead["estado_web"]
    sector = lead["sector"]

    if estado_web == "SIN_WEB":
        gancho = "vi vuestro local en el mapa pero no tenéis página web propia ni enlace directo a WhatsApp"
    elif estado_web.startswith("WEB_ERROR") or estado_web == "WEB_CAIDA":
        gancho = "al intentar entrar en vuestra web aparece caída o da error, y eso hace que clientes del barrio se vayan a la competencia"
    elif estado_web == "SIN_HTTPS":
        gancho = "vuestra web sale sin candado de seguridad (HTTPS) y muchos móviles muestran un aviso de 'sitio no seguro'"
    else:
        gancho = "vi margen claro para mejorar vuestra ficha de Google Maps con fotos profesionales y vídeos cortos"

    if sector == "Reformas / Oficios / Hogar":
        oferta = (
            "Por 90 € (pago único) os dejo la ficha de Google Maps optimizada, "
            "10 fotos profesionales de vuestros trabajos/local y una mini-web rápida con botón directo a WhatsApp para pedir presupuesto."
        )
    else:
        oferta = (
            "Por 80 € (pago único) os dejo Google Maps al día, 10 fotos profesionales del local "
            "y 2 Reels grabados en 20 minutos para atraer más clientes del barrio."
        )

    return (
        f"Hola, ¿qué tal? Soy [Tu Nombre], trabajo aquí en la zona de Sants / Barcelona ayudando a negocios locales. "
        f"Estaba revisando negocios del barrio y con {nombre} {gancho}. "
        f"{oferta} Si queréis, paso 5 minutos por el local esta semana y os enseño cómo quedaría sin compromiso."
    )


def render_audit_html(lead: dict[str, Any]) -> str:
    nombre = html.escape(lead["nombre"])
    direccion = html.escape(lead["direccion"] or "Barcelona")
    categoria = html.escape(lead["categoria"])
    estado_web = html.escape(lead["estado_web"])
    problemas = [html.escape(p.strip()) for p in lead["problemas_detectados"].split("|") if p.strip()]
    issues_li = "".join(f"<li>{p}</li>" for p in problemas)
    pitch = html.escape(build_pitch(lead))

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Auditoría Rápida - {nombre}</title>
  <style>
    * {{ box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }}
    body {{ margin: 0; background: #0f172a; color: #f8fafc; padding: 24px; }}
    .card {{ max-width: 680px; margin: 0 auto; background: #1e293b; border-radius: 16px; padding: 28px; border: 1px solid #334155; }}
    .badge {{ display: inline-block; background: #f59e0b; color: #0f172a; font-weight: 700; font-size: 12px; padding: 4px 10px; border-radius: 999px; }}
    h1 {{ margin: 12px 0 4px; font-size: 26px; }}
    .sub {{ color: #94a3b8; margin-bottom: 20px; font-size: 14px; }}
    .box {{ background: #0f172a; border-radius: 12px; padding: 16px; margin-bottom: 16px; border: 1px solid #334155; }}
    .box h2 {{ margin: 0 0 10px; font-size: 15px; color: #38bdf8; text-transform: uppercase; letter-spacing: .04em; }}
    ul {{ margin: 0; padding-left: 18px; line-height: 1.6; }}
    .offer {{ background: #064e3b; border: 1px solid #10b981; border-radius: 12px; padding: 16px; margin-top: 16px; }}
    .offer h2 {{ margin: 0 0 8px; font-size: 16px; color: #6ee7b7; }}
    .pitch {{ font-size: 14px; line-height: 1.5; color: #e2e8f0; }}
  </style>
</head>
<body>
  <div class="card">
    <span class="badge">AUDITORÍA LOCAL EXPRESS · BARCELONA</span>
    <h1>{nombre}</h1>
    <div class="sub">{direccion} · Categoría: {categoria} · Estado Web: <strong>{estado_web}</strong></div>

    <div class="box">
      <h2>Puntos de mejora detectados</h2>
      <ul>{issues_li}</ul>
    </div>

    <div class="box">
      <h2>Qué incluimos en el Pack Visibilidad (entrega en 48h)</h2>
      <ul>
        <li>Optimización completa de Google Maps (horarios, servicios, palabras clave de barrio).</li>
        <li>Sesión rápida de 10 fotos profesionales + 2 vídeos cortos (iPhone 15 Pro).</li>
        <li>Mini-web / Catálogo rápido con botón directo a WhatsApp y código QR.</li>
      </ul>
    </div>

    <div class="offer">
      <h2>Mensaje listo para enviar / mostrar</h2>
      <p class="pitch">{pitch}</p>
    </div>
  </div>
</body>
</html>
"""


def main() -> None:
    if not LEADS_JSON.exists():
        raise FileNotFoundError(f"Primero ejecuta buscar_clientes.py para generar {LEADS_JSON}")

    leads: list[dict[str, Any]] = json.loads(LEADS_JSON.read_text(encoding="utf-8"))
    top_leads = [l for l in leads if l["prioridad"] == "ALTA"][:30]

    AUDITS_DIR.mkdir(parents=True, exist_ok=True)
    md_lines = [
        "# Top 30 Prospectos Prioridad ALTA (Sants / Plaza España / Eixample)\n",
        "Lista generada automáticamente. Prioriza los que tienen **dirección exacta** para visita presencial o **teléfono** para WhatsApp.\n",
    ]

    for idx, lead in enumerate(top_leads, start=1):
        slug = f"{idx:02d}-{slugify(lead['nombre'])}"
        audit_file = AUDITS_DIR / f"{slug}.html"
        audit_file.write_text(render_audit_html(lead), encoding="utf-8")

        pitch = build_pitch(lead)
        md_lines.append(f"## {idx}. {lead['nombre']} ({lead['sector']})")
        md_lines.append(f"- **Dirección:** {lead['direccion'] or 'Revisar en Maps'}")
        md_lines.append(f"- **Teléfono:** {lead['telefono'] or 'No listado en OSM (ver en Google Maps)'}")
        md_lines.append(f"- **Web actual:** {lead['web'] or 'Ninguna'} (`{lead['estado_web']}`)")
        md_lines.append(f"- **Google Maps:** {lead['google_maps_url']}")
        md_lines.append(f"- **Auditoría visual:** `auditorias/{slug}.html`")
        md_lines.append(f"\n> **Guion WhatsApp / Puerta fría:**\n> {pitch}\n")

    WHATSAPP_MD.write_text("\n".join(md_lines), encoding="utf-8")
    print(f"Generadas {len(top_leads)} auditorías en {AUDITS_DIR} y guiones en {WHATSAPP_MD}")


if __name__ == "__main__":
    main()

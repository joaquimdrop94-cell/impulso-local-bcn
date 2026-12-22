"""Pre-genera las 10 mejores demos y la cola de contacto para arrancar mañana."""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import quote

import app

BASE_DIR = Path(__file__).resolve().parent
LEADS_JSON = BASE_DIR / "leads_barcelona.json"


def main() -> None:
    leads = json.loads(LEADS_JSON.read_text(encoding="utf-8"))
    target_barrios = {"Sants", "Poble-sec", "Sant Antoni", "Eixample Esquerra"}
    top = [
        l
        for l in leads
        if l.get("prioridad") == "ALTA"
        and l.get("telefono")
        and l.get("barrio") in target_barrios
    ][:10]

    app.DEMOS_DIR.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Cola de Arranque para Mañana (Top 10 con Teléfono y Demo Lista)\n",
        "Haz clic en el enlace de WhatsApp desde tu ordenador o móvil para enviar tu propuesta en segundos.\n",
    ]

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

        tel_raw = re.sub(r"\D+", "", l.get("telefono", ""))
        wa_num = tel_raw if tel_raw.startswith("34") else f"34{tel_raw}"
        msg = (
            f"Hola, soy de Impulso Local BCN (estoy en Sants). Vi {l['nombre']} en {l['barrio']} "
            f"y preparé sin compromiso una vista previa de cómo quedaría vuestra web con botón directo a WhatsApp. "
            f"¿Te la puedo enseñar?"
        )
        wa_url = f"https://wa.me/{wa_num}?text={quote(msg)}"

        lines.append(f"## {idx}. {l['nombre']} ({l['barrio']})")
        lines.append(f"- **Oficio:** {l['categoria']} | **Web:** `{l['estado_web']}`")
        lines.append(f"- **Dirección:** {l['direccion'] or 'Ver en Maps'}")
        lines.append(f"- **Demo lista:** `demos/{slug}.html`")
        lines.append(f"- **Enviar WhatsApp en 1 clic:** {wa_url}\n")

    out_md = BASE_DIR / "cola_arranque_manana.md"
    out_md.write_text("\n".join(lines), encoding="utf-8")
    print(f"Listo: {len(top)} demos generadas y cola guardada en {out_md.name}")


if __name__ == "__main__":
    main()

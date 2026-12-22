"""Motor diario de prospección y CRM Excel para Impulso Local BCN.

Funcionalidades:
1. Rota automáticamente por zonas de Barcelona (Sants, Poble-sec, Eixample, Les Corts, Gràcia, Centro).
2. Acumula prospectos nuevos sin borrar ni pisar los existentes en leads_barcelona.json.
3. Importa fichas rellenadas desde fichas_clientes/*.json.
4. Genera el Excel profesional Impulso_Local_BCN_CRM.xlsx con 3 pestañas y filtros.
"""

from __future__ import annotations

import concurrent.futures
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from buscar_clientes import check_website, fetch_osm_businesses, parse_element

BASE_DIR = Path(__file__).resolve().parent
LEADS_JSON = BASE_DIR / "leads_barcelona.json"
STATE_JSON = BASE_DIR / "estado_prospeccion.json"
FICHAS_DIR = BASE_DIR / "fichas_clientes"
EXCEL_PATH = BASE_DIR / "Impulso_Local_BCN_CRM.xlsx"

ZONES: list[dict[str, Any]] = [
    {"nombre": "Sants", "bbox": (41.368, 2.130, 41.383, 2.150)},
    {"nombre": "Poble-sec", "bbox": (41.369, 2.150, 41.379, 2.172)},
    {"nombre": "Sant Antoni", "bbox": (41.376, 2.152, 41.384, 2.168)},
    {"nombre": "Eixample Esquerra", "bbox": (41.382, 2.145, 41.396, 2.165)},
    {"nombre": "Eixample Dreta", "bbox": (41.388, 2.165, 41.406, 2.185)},
    {"nombre": "Gòtic", "bbox": (41.378, 2.172, 41.388, 2.182)},
    {"nombre": "Raval", "bbox": (41.375, 2.164, 41.386, 2.173)},
    {"nombre": "Born", "bbox": (41.381, 2.179, 41.390, 2.190)},
    {"nombre": "Poblenou", "bbox": (41.393, 2.190, 41.410, 2.215)},
    {"nombre": "Les Corts", "bbox": (41.380, 2.120, 41.395, 2.145)},
    {"nombre": "Gràcia", "bbox": (41.395, 2.148, 41.412, 2.168)},
]

REFORMAS_CATS = {
    "carpenter",
    "plumber",
    "electrician",
    "locksmith",
    "painter",
    "kitchen",
    "bathroom_furnishing",
    "interior_decoration",
    "construction_company",
    "hardware",
    "furniture",
    "doors",
    "flooring",
    "tiles",
    "glaziery",
    "hvac",
    "roofer",
    "stonemason",
    "architect",
    "interior_design",
    "metal_construction",
    "window_construction",
}
ESTETICA_CATS = {"hairdresser", "beauty"}


def refine_sector(categoria: str) -> str:
    if categoria in REFORMAS_CATS:
        return "Reformas / Oficios / Hogar"
    if categoria in ESTETICA_CATS:
        return "Estética / Barbería"
    return "Comercio / Servicios Locales"


def infer_barrio(lead: dict[str, Any]) -> str:
    addr = (lead.get("direccion") or "").lower()
    if "08014" in addr or "08028" in addr or "sants" in addr or "constituci" in addr or "badal" in addr:
        return "Sants"
    if "08004" in addr or "radas" in addr or "blai" in addr or "poble" in addr:
        return "Poble-sec"
    if "08015" in addr or "sant antoni" in addr or "mistral" in addr:
        return "Sant Antoni"
    if "08005" in addr or "poblenou" in addr:
        return "Poblenou"
    if "08002" in addr or "gòtic" in addr or "gotic" in addr:
        return "Gòtic"
    if "08001" in addr or "raval" in addr:
        return "Raval"
    if "08003" in addr or "born" in addr:
        return "Born"
    if "08012" in addr or "gràcia" in addr or "gracia" in addr:
        return "Gràcia"
    if "08029" in addr or "les corts" in addr:
        return "Les Corts"
    if "08036" in addr or "08011" in addr or "08008" in addr or "aragó" in addr or "muntaner" in addr or "viladomat" in addr:
        return "Eixample Esquerra"
    lat = lead.get("lat")
    lon = lead.get("lon")
    if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
        for z in ZONES:
            s, w, n, e = z["bbox"]
            if s <= lat <= n and w <= lon <= e:
                return z["nombre"]
    return lead.get("zona_barcelona") or "Barcelona Centro"


def match_offer(lead: dict[str, Any]) -> str:
    web_status = lead.get("estado_web", "SIN_WEB")
    if web_status == "SIN_WEB":
        return "Pack Presencia Express (95 €): Mini-web + WhatsApp + Maps"
    if web_status == "WEB_CAIDA" or web_status.startswith("WEB_ERROR") or web_status == "SIN_HTTPS":
        return "Pack Rescate Web (85 €): Reparar web/HTTPS + WhatsApp"
    return "Pack Impulso Visual (120 €): 10 fotos iPhone 15 Pro + 3 Reels"


def score_lead_refined(lead: dict[str, Any]) -> dict[str, Any]:
    issues: list[str] = []
    score = 0
    web_status = lead.get("estado_web", "SIN_WEB")

    if web_status == "SIN_WEB":
        issues.append("No tiene página web")
        score += 40
    elif web_status == "WEB_CAIDA" or web_status.startswith("WEB_ERROR"):
        issues.append(f"Web con fallo ({web_status})")
        score += 45
    elif web_status == "SIN_HTTPS":
        issues.append("Web sin HTTPS seguro")
        score += 20

    if not lead.get("instagram"):
        issues.append("Sin Instagram visible")
        score += 15
    if not lead.get("horarios_osm"):
        issues.append("Sin horarios en ficha")
        score += 10
    if not lead.get("telefono"):
        issues.append("Sin teléfono en mapa")
        score += 10

    if lead["sector"] == "Reformas / Oficios / Hogar":
        score += 15

    if score >= 55:
        prioridad = "ALTA"
    elif score >= 30:
        prioridad = "MEDIA"
    else:
        prioridad = "BAJA"

    lead["puntuacion_oportunidad"] = score
    lead["prioridad"] = prioridad
    lead["problemas_detectados"] = " | ".join(issues) if issues else "Presencia básica completa"
    lead["barrio"] = infer_barrio(lead)
    lead["oferta_recomendada"] = match_offer(lead)
    return lead


def load_existing_leads() -> dict[tuple[str, str], dict[str, Any]]:
    if not LEADS_JSON.exists():
        return {}
    raw: list[dict[str, Any]] = json.loads(LEADS_JSON.read_text(encoding="utf-8"))
    by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for item in raw:
        item["sector"] = refine_sector(item.get("categoria", ""))
        item.setdefault("zona_barcelona", "Sants / Plaza España / Eixample")
        item.setdefault("estado_comercial", "Pendiente")
        item.setdefault("fecha_alta", datetime.now().strftime("%Y-%m-%d"))
        item.setdefault("notas_seguimiento", "")
        score_lead_refined(item)
        key = (item["nombre"].strip().lower(), item.get("direccion", "").strip().lower())
        by_key[key] = item
    return by_key


def get_next_zone() -> tuple[int, dict[str, Any]]:
    if STATE_JSON.exists():
        state = json.loads(STATE_JSON.read_text(encoding="utf-8"))
        idx = (state.get("last_zone_index", -1) + 1) % len(ZONES)
    else:
        idx = 0
    return idx, ZONES[idx]


def scan_zone(zone: dict[str, Any], existing: dict[tuple[str, str], dict[str, Any]]) -> int:
    print(f"Escaneando zona: {zone['nombre']}...")
    elements = fetch_osm_businesses(zone["bbox"])
    candidates: list[dict[str, Any]] = []
    today = datetime.now().strftime("%Y-%m-%d")

    for el in elements:
        parsed = parse_element(el)
        if not parsed["nombre"]:
            continue
        key = (parsed["nombre"].lower(), parsed["direccion"].lower())
        if key in existing:
            continue
        parsed["sector"] = refine_sector(parsed["categoria"])
        parsed["zona_barcelona"] = zone["nombre"]
        parsed["estado_comercial"] = "Pendiente"
        parsed["fecha_alta"] = today
        parsed["notas_seguimiento"] = ""
        candidates.append(parsed)

    if not candidates:
        return 0

    print(f"Nuevos negocios detectados en {zone['nombre']}: {len(candidates)}. Verificando webs...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
        statuses = list(pool.map(check_website, [c["web"] for c in candidates]))

    added = 0
    for lead, status in zip(candidates, statuses):
        lead["estado_web"] = status
        score_lead_refined(lead)
        key = (lead["nombre"].lower(), lead["direccion"].lower())
        if key not in existing:
            existing[key] = lead
            added += 1
    return added


def load_client_fichas() -> list[dict[str, Any]]:
    FICHAS_DIR.mkdir(parents=True, exist_ok=True)
    fichas: list[dict[str, Any]] = []
    for path in sorted(FICHAS_DIR.glob("*.json")):
        try:
            fichas.append(json.loads(path.read_text(encoding="utf-8")))
        except Exception as exc:
            print(f"Aviso: no se pudo leer {path.name}: {exc}")
    return fichas


def style_header(ws: Any, headers: list[str], fill_hex: str = "0F172A") -> None:
    ws.append(headers)
    header_fill = PatternFill(start_color=fill_hex, end_color=fill_hex, fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 26
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"


def autofit_columns(ws: Any, max_width: int = 44) -> None:
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        longest = 10
        for cell in col[:200]:
            val = str(cell.value or "")
            longest = max(longest, min(len(val) + 3, max_width))
        ws.column_dimensions[col_letter].width = longest


def export_excel(leads: list[dict[str, Any]], fichas: list[dict[str, Any]]) -> None:
    wb = Workbook()

    # Hoja 1: Prospectos_Potenciales
    ws1 = wb.active
    ws1.title = "Prospectos_Potenciales"
    headers1 = [
        "Prioridad",
        "Puntuación",
        "Estado Comercial",
        "Barrio",
        "Nombre Negocio",
        "Sector",
        "Categoría",
        "Oferta Recomendada",
        "Dirección",
        "Teléfono",
        "Email",
        "Web Actual",
        "Estado Web",
        "Problemas Detectados",
        "Google Maps",
        "Fecha Alta",
        "Notas Seguimiento",
    ]
    style_header(ws1, headers1)

    fill_alta = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
    fill_media = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
    fill_baja = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")

    for l in leads:
        ws1.append([
            l.get("prioridad", ""),
            l.get("puntuacion_oportunidad", 0),
            l.get("estado_comercial", "Pendiente"),
            l.get("barrio", ""),
            l.get("nombre", ""),
            l.get("sector", ""),
            l.get("categoria", ""),
            l.get("oferta_recomendada", ""),
            l.get("direccion", ""),
            l.get("telefono", ""),
            l.get("email", ""),
            l.get("web", ""),
            l.get("estado_web", ""),
            l.get("problemas_detectados", ""),
            l.get("google_maps_url", ""),
            l.get("fecha_alta", ""),
            l.get("notas_seguimiento", ""),
        ])
        prio_cell = ws1.cell(row=ws1.max_row, column=1)
        if l.get("prioridad") == "ALTA":
            prio_cell.fill = fill_alta
            prio_cell.font = Font(bold=True, color="991B1B")
        elif l.get("prioridad") == "MEDIA":
            prio_cell.fill = fill_media
            prio_cell.font = Font(bold=True, color="92400E")
        else:
            prio_cell.fill = fill_baja
            prio_cell.font = Font(bold=True, color="166534")

    ws1.auto_filter.ref = f"A1:{get_column_letter(len(headers1))}{ws1.max_row}"
    autofit_columns(ws1)

    # Hoja 2: Clientes_Activos_BD
    ws2 = wb.create_sheet("Clientes_Activos_BD")
    headers2 = [
        "Fecha Registro",
        "Nombre Negocio",
        "Contacto",
        "Sector",
        "Teléfono / WhatsApp",
        "Dirección",
        "Email",
        "Horario",
        "Pack Contratado",
        "Estado Pago",
        "Método Cobro",
        "Servicios Destacados",
        "Notas",
    ]
    style_header(ws2, headers2, fill_hex="064E3B")
    for f in fichas:
        ws2.append([
            f.get("fecha_registro", ""),
            f.get("nombre_negocio", ""),
            f.get("contacto", ""),
            f.get("sector", ""),
            f.get("telefono", ""),
            f.get("direccion", ""),
            f.get("email", ""),
            f.get("horario", ""),
            f.get("pack", ""),
            f.get("estado_pago", ""),
            f.get("metodo_cobro", ""),
            f.get("servicios", ""),
            f.get("notas", ""),
        ])
    autofit_columns(ws2)

    # Hoja 3: Resumen_Diario
    ws3 = wb.create_sheet("Resumen_Diario")
    style_header(ws3, ["Métrica", "Valor"], fill_hex="1E293B")
    alta = sum(1 for l in leads if l.get("prioridad") == "ALTA")
    reformas = sum(1 for l in leads if l.get("sector") == "Reformas / Oficios / Hogar")
    sin_web = sum(1 for l in leads if l.get("estado_web") == "SIN_WEB")
    web_fallo = sum(1 for l in leads if l.get("estado_web", "").startswith("WEB_ERROR") or l.get("estado_web") == "WEB_CAIDA")
    con_tel = sum(1 for l in leads if l.get("telefono"))

    rows_summary = [
        ("Última actualización", datetime.now().strftime("%Y-%m-%d %H:%M")),
        ("Total prospectos en base de datos", len(leads)),
        ("Prioridad ALTA", alta),
        ("Sector Reformas / Oficios / Hogar", reformas),
        ("Negocios SIN WEB", sin_web),
        ("Negocios con WEB CAÍDA / ERROR", web_fallo),
        ("Negocios con teléfono directo", con_tel),
        ("Clientes activos (fichas rellenadas)", len(fichas)),
    ]
    for k, v in rows_summary:
        ws3.append([k, v])
    autofit_columns(ws3)

    wb.save(EXCEL_PATH)
    print(f"Excel actualizado: {EXCEL_PATH}")


def main() -> None:
    existing = load_existing_leads()
    zone_idx, zone = get_next_zone()
    added = scan_zone(zone, existing)

    leads = sorted(existing.values(), key=lambda x: (-x["puntuacion_oportunidad"], x["nombre"]))
    LEADS_JSON.write_text(json.dumps(leads, ensure_ascii=False, indent=2), encoding="utf-8")

    STATE_JSON.write_text(
        json.dumps(
            {
                "last_zone_index": zone_idx,
                "last_zone_name": zone["nombre"],
                "last_run": datetime.now().isoformat(timespec="seconds"),
                "added_last_run": added,
                "total_leads": len(leads),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    fichas = load_client_fichas()
    export_excel(leads, fichas)
    print(f"Resumen: +{added} nuevos en '{zone['nombre']}'. Total acumulado: {len(leads)} prospectos.")


if __name__ == "__main__":
    main()

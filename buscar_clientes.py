"""Buscador automatizado de negocios locales en Barcelona (Sants, Plaza España, Eixample).

Consulta OpenStreetMap (Overpass API), verifica el estado de la web de cada negocio,
calcula un nivel de oportunidad comercial y exporta un CSV listo para Excel y un JSON.
"""

from __future__ import annotations

import concurrent.futures
import csv
import json
import ssl
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

# Zona: Sants, Hostafrancs, Plaza España, Poble-sec, Sant Antoni, Eixample Esquerra
BBOX = (41.368, 2.130, 41.392, 2.165)

OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
OUTPUT_DIR = Path(__file__).resolve().parent


def build_overpass_query(bbox: tuple[float, float, float, float]) -> str:
    south, west, north, east = bbox
    area = f"{south},{west},{north},{east}"
    return f"""
[out:json][timeout:45];
(
  node["craft"]["name"]({area});
  way["craft"]["name"]({area});
  node["shop"~"^(bathroom_furnishing|kitchen|interior_decoration|paint|hardware|tiles|flooring|furniture|doors|glaziery|curtain|hairdresser|beauty)$"]["name"]({area});
  way["shop"~"^(bathroom_furnishing|kitchen|interior_decoration|paint|hardware|tiles|flooring|furniture|doors|glaziery|curtain|hairdresser|beauty)$"]["name"]({area});
  node["office"~"^(architect|construction_company|interior_design)$"]["name"]({area});
  way["office"~"^(architect|construction_company|interior_design)$"]["name"]({area});
);
out center tags;
""".strip()


def fetch_osm_businesses(bbox: tuple[float, float, float, float]) -> list[dict[str, Any]]:
    import time

    query = build_overpass_query(bbox)
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    last_err: Exception | None = None
    for url in OVERPASS_URLS:
        for attempt in range(2):
            req = urllib.request.Request(
                url,
                data=data,
                headers={"User-Agent": "AgenciaLocalBCN/1.0"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                return payload.get("elements", [])
            except Exception as exc:
                last_err = exc
                time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Error consultando Overpass API: {last_err}")


def check_website(url: str) -> str:
    if not url:
        return "SIN_WEB"
    normalized = url.strip()
    if not normalized.startswith(("http://", "https://")):
        normalized = "https://" + normalized

    ctx = ssl.create_default_context()
    req = urllib.request.Request(
        normalized,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
        method="HEAD",
    )
    try:
        with urllib.request.urlopen(req, timeout=6, context=ctx) as resp:
            code = resp.getcode()
            if code and code >= 400:
                return f"WEB_ERROR_{code}"
            if url.strip().startswith("http://"):
                return "SIN_HTTPS"
            return "WEB_OK"
    except urllib.error.HTTPError as exc:
        # Algunos servidores bloquean HEAD; probamos GET ligero
        if exc.code in (403, 405):
            try:
                get_req = urllib.request.Request(
                    normalized,
                    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
                    method="GET",
                )
                with urllib.request.urlopen(get_req, timeout=6, context=ctx) as resp:
                    if resp.getcode() < 400:
                        return "SIN_HTTPS" if url.strip().startswith("http://") else "WEB_OK"
            except Exception:
                pass
        return f"WEB_ERROR_{exc.code}"
    except Exception:
        return "WEB_CAIDA"


def classify_sector(tags: dict[str, str]) -> tuple[str, str]:
    craft = tags.get("craft", "")
    shop = tags.get("shop", "")
    office = tags.get("office", "")

    if craft or office or shop in {
        "bathroom_furnishing",
        "kitchen",
        "interior_decoration",
        "paint",
        "hardware",
        "tiles",
        "flooring",
        "furniture",
        "doors",
        "glaziery",
        "curtain",
    }:
        raw = craft or office or shop
        return "Reformas / Oficios / Hogar", raw
    return "Estética / Barbería", shop or "comercio"


def parse_element(el: dict[str, Any]) -> dict[str, Any]:
    tags = el.get("tags", {})
    name = tags.get("name", "").strip()
    street = tags.get("addr:street", "").strip()
    number = tags.get("addr:housenumber", "").strip()
    postcode = tags.get("addr:postcode", "").strip()
    address = f"{street} {number}".strip()
    if postcode:
        address = f"{address}, {postcode} Barcelona".strip(", ")
    elif address:
        address = f"{address}, Barcelona"

    phone = (tags.get("phone") or tags.get("contact:phone") or "").strip()
    email = (tags.get("email") or tags.get("contact:email") or "").strip()
    website = (tags.get("website") or tags.get("contact:website") or "").strip()
    hours = tags.get("opening_hours", "").strip()
    instagram = (tags.get("contact:instagram") or tags.get("instagram") or "").strip()

    lat = el.get("lat") or el.get("center", {}).get("lat")
    lon = el.get("lon") or el.get("center", {}).get("lon")
    sector, subcategoria = classify_sector(tags)

    maps_query = urllib.parse.quote_plus(f"{name} {address or 'Barcelona'}")
    maps_url = f"https://www.google.com/maps/search/?api=1&query={maps_query}"

    return {
        "nombre": name,
        "sector": sector,
        "categoria": subcategoria,
        "direccion": address,
        "telefono": phone,
        "email": email,
        "web": website,
        "instagram": instagram,
        "horarios_osm": hours,
        "lat": lat,
        "lon": lon,
        "google_maps_url": maps_url,
    }


def score_lead(lead: dict[str, Any]) -> dict[str, Any]:
    issues: list[str] = []
    score = 0

    web_status = lead["estado_web"]
    if web_status == "SIN_WEB":
        issues.append("No tiene página web")
        score += 40
    elif web_status in ("WEB_CAIDA",) or web_status.startswith("WEB_ERROR"):
        issues.append(f"Web con fallo ({web_status})")
        score += 45
    elif web_status == "SIN_HTTPS":
        issues.append("Web sin certificado HTTPS seguro")
        score += 20

    if not lead["instagram"]:
        issues.append("Sin Instagram visible")
        score += 15
    if not lead["horarios_osm"]:
        issues.append("Sin horarios publicados en ficha")
        score += 10
    if not lead["telefono"]:
        issues.append("Sin teléfono visible en mapa")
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
    return lead


def main() -> None:
    print("Consultando negocios en Sants / Plaza España / Eixample...")
    elements = fetch_osm_businesses(BBOX)
    print(f"Elementos encontrados en OpenStreetMap: {len(elements)}")

    seen: set[tuple[str, str]] = set()
    leads: list[dict[str, Any]] = []
    for el in elements:
        parsed = parse_element(el)
        key = (parsed["nombre"].lower(), parsed["direccion"].lower())
        if not parsed["nombre"] or key in seen:
            continue
        seen.add(key)
        leads.append(parsed)

    print(f"Negocios únicos: {len(leads)}. Verificando sitios web...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
        statuses = list(pool.map(check_website, [lead["web"] for lead in leads]))

    for lead, status in zip(leads, statuses):
        lead["estado_web"] = status
        score_lead(lead)

    leads.sort(key=lambda x: (-x["puntuacion_oportunidad"], x["nombre"]))

    csv_path = OUTPUT_DIR / "leads_barcelona.csv"
    json_path = OUTPUT_DIR / "leads_barcelona.json"

    fieldnames = [
        "prioridad",
        "puntuacion_oportunidad",
        "nombre",
        "sector",
        "categoria",
        "direccion",
        "telefono",
        "email",
        "web",
        "estado_web",
        "instagram",
        "problemas_detectados",
        "google_maps_url",
    ]
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(leads)

    with json_path.open("w", encoding="utf-8") as f:
        json.dump(leads, f, ensure_ascii=False, indent=2)

    alta = sum(1 for l in leads if l["prioridad"] == "ALTA")
    reformas = sum(1 for l in leads if l["sector"] == "Reformas / Oficios / Hogar")
    print(f"Guardado en {csv_path} y {json_path}")
    print(f"Total: {len(leads)} | Prioridad ALTA: {alta} | Reformas/Oficios/Hogar: {reformas}")


if __name__ == "__main__":
    main()

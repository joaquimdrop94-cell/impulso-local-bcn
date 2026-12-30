"""Aplicación web local de Impulso Local BCN (sin dependencias externas).

Abre un panel visual en http://127.0.0.1:8765 para:
- Ver y filtrar prospectos de Barcelona
- Copiar guiones de WhatsApp y cambiar estados comerciales
- Guardar fichas de clientes en la base de datos y actualizar el Excel CRM
- Generar demos de mini-web en 1 clic
- Lanzar nuevas búsquedas de negocios
"""

from __future__ import annotations

import html
import json
import os
import re
import subprocess
import sys
import webbrowser
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from actualizar_crm import export_excel, load_client_fichas

BASE_DIR = Path(__file__).resolve().parent
LEADS_JSON = BASE_DIR / "leads_barcelona.json"
STATE_JSON = BASE_DIR / "estado_prospeccion.json"
FICHAS_DIR = BASE_DIR / "fichas_clientes"
DEMOS_DIR = BASE_DIR / "demos"
AUDITS_DIR = BASE_DIR / "auditorias"
EXCEL_PATH = BASE_DIR / "Impulso_Local_BCN_CRM.xlsx"
DASHBOARD_HTML = BASE_DIR / "dashboard.html"

HOST = "127.0.0.1"
PORT = 8765


def slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", (text or "negocio").lower()).strip("-")
    return cleaned[:60] or "negocio"


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


NICHE_PHOTOS: dict[str, list[str]] = {
    "agua": [
        "https://images.unsplash.com/photo-1584622650111-993a426fbf0a?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1621905251189-08b45d6a269e?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1585704032915-c3400ca199e7?auto=format&fit=crop&w=900&q=80",
    ],
    "cerrajeria": [
        "https://images.unsplash.com/photo-1558002038-1055907df827?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1582139329536-e7284fece509?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1516455590571-18256e5bb9ff?auto=format&fit=crop&w=900&q=80",
    ],
    "muebles": [
        "https://images.unsplash.com/photo-1555041469-a586c61ea9bc?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1586023492125-27b2c045efd7?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1540574163026-643ea20ade25?auto=format&fit=crop&w=900&q=80",
    ],
    "reformas": [
        "https://images.unsplash.com/photo-1503387762-592deb58ef4e?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1581858726788-75bc0f6a952d?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1556911220-bff31c812dba?auto=format&fit=crop&w=900&q=80",
    ],
    "estetica": [
        "https://images.unsplash.com/photo-1585747860715-2ba37e788b70?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1560066984-138dadb4c035?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1522337360788-8b13dee7a37e?auto=format&fit=crop&w=900&q=80",
    ],
    "comercio": [
        "https://images.unsplash.com/photo-1441986300917-64674bd600d8?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1556742049-0cfed4f6a45d?auto=format&fit=crop&w=900&q=80",
        "https://images.unsplash.com/photo-1472851294608-062f824d29cc?auto=format&fit=crop&w=900&q=80",
    ],
}

NICHE_CATALOG: dict[str, dict[str, Any]] = {
    "agua": {
        "headline": "Fontanería, Electricidad y Climatización sin esperas",
        "sub": "Diagnóstico rápido, reparación limpia y boletines certificados en tu barrio con presupuesto cerrado.",
        "services": [
            ("Detección y Reparación de Fugas", "Localizamos humedades, bajantes y averías urgentes el mismo día."),
            ("Boletines Eléctricos y Cuadros", "Instalaciones seguras, cuadros modernos y certificados oficiales."),
            ("Calderas, Termos y Baños", "Instalación y mantenimiento de agua caliente y grifería de diseño."),
        ],
    },
    "cerrajeria": {
        "headline": "Cerrajería 24h y Alta Seguridad en tu Barrio",
        "sub": "Apertura rápida sin destrozos, bombines antibumping y refuerzo de puertas para hogares y locales.",
        "services": [
            ("Apertura Urgente 24 Horas", "Llegamos en minutos en Barcelona sin dañar tu puerta ni marco."),
            ("Bombines Antibumping", "Instalación de cilindros de máxima seguridad contra robo."),
            ("Persianas y Cerraduras de Local", "Motores, candados de suelo y cierres metálicos para comercios."),
        ],
    },
    "muebles": {
        "headline": "Sofás, Mobiliario y Confort a Medida para tu Hogar",
        "sub": "Diseños cómodos, telas antimanchas y entrega con montaje directo en tu piso de Barcelona.",
        "services": [
            ("Sofás y Chaise Longue", "Modelos modulares, camas y rinconeras adaptadas a tu salón."),
            ("Telas Antimanchas y Tapizado", "Acabados duraderos, fáciles de limpiar y colores actuales."),
            ("Entrega y Montaje en Barcelona", "Subimos y montamos tu mueble en casa con total cuidado."),
        ],
    },
    "reformas": {
        "headline": "Reformas, Carpintería y Soluciones de Hogar",
        "sub": "Acabados profesionales, materiales de primera y cumplimiento real de plazos y presupuesto.",
        "services": [
            ("Reformas de Baño y Cocina", "Renovación completa con diseño moderno y materiales duraderos."),
            ("Carpintería y Muebles a Medida", "Puertas, armarios empotrados, suelos y ajustes de precisión."),
            ("Ferretería Técnica y Montajes", "Asesoramiento experto y solución rápida para cualquier mejora."),
        ],
    },
    "estetica": {
        "headline": "Estilo, Cuidado Personal y Reserva Directa",
        "sub": "Cortes actuales, tratamientos personalizados y atención sin esperas en el corazón del barrio.",
        "services": [
            ("Corte, Barba y Estilo", "Asesoramiento de imagen adaptado a tu rostro y estilo diario."),
            ("Coloración y Tratamientos", "Productos de alta gama para cuidar la salud de tu cabello y piel."),
            ("Reserva Rápida por WhatsApp", "Elige tu hora en segundos y evita colas innecesarias."),
        ],
    },
    "comercio": {
        "headline": "Calidad de Barrio y Atención Personalizada",
        "sub": "Productos seleccionados, asesoramiento cercano y pedidos o consultas directas por WhatsApp.",
        "services": [
            ("Catálogo Seleccionado", "Productos de confianza elegidos para el día a día en el barrio."),
            ("Asesoramiento Cercano", "Te ayudamos a elegir exactamente lo que necesitas sin rodeos."),
            ("Encargos por WhatsApp", "Consulta stock o reserva tu pedido antes de pasar por tienda."),
        ],
    },
}


def build_sector_identity(sector_text: str, nombre: str, custom_color: str) -> tuple[dict[str, str], str, str]:
    """Devuelve (paleta_completa, svg_logo_inline, clave_nicho) según el oficio del negocio."""
    s = (sector_text or "").lower()
    words = [w for w in re.split(r"\s+", nombre.strip()) if w]
    initials = "".join(w[0].upper() for w in words[:2]) or "BL"

    if any(k in s for k in ("fontaner", "plumber", "lampist", "agua", "clima")):
        niche_key = "agua"
        theme = {
            "name": "Agua & Climatización (Limpio)",
            "bg": "#F4F8FB",
            "card": "#FFFFFF",
            "border": "#DBEAFE",
            "accent": custom_color or "#0284C7",
            "text": "#0F172A",
            "muted": "#475569",
            "bar_bg": "#0284C7",
            "bar_text": "#FFFFFF",
            "svg_bg": "#E0F2FE",
        }
        icon_path = '<path d="M24 10c-5 7-9 12-9 17a9 9 0 0018 0c0-5-4-10-9-17z" fill="#fff"/>'
    elif any(k in s for k in ("cerraj", "locksmith", "puerta", "door", "segur")):
        niche_key = "cerrajeria"
        theme = {
            "name": "Cerrajería & Seguridad 24h",
            "bg": "#111827",
            "card": "#1F2937",
            "border": "#374151",
            "accent": custom_color or "#EAB308",
            "text": "#F9FAFB",
            "muted": "#9CA3AF",
            "bar_bg": "#EAB308",
            "bar_text": "#111827",
            "svg_bg": "#111827",
        }
        icon_path = '<circle cx="20" cy="22" r="6" fill="none" stroke="#fff" stroke-width="3"/><path d="M25 22h11v5h-3v-2h-3v3h-5" fill="#fff"/>'
    elif any(k in s for k in ("mueble", "furniture", "sofa", "tapic", "colchon", "decor")):
        niche_key = "muebles"
        theme = {
            "name": "Mobiliario & Confort",
            "bg": "#FAF6F0",
            "card": "#FFFFFF",
            "border": "#E5DDD0",
            "accent": custom_color or "#9A3412",
            "text": "#1C1917",
            "muted": "#57534E",
            "bar_bg": "#1C1917",
            "bar_text": "#FAF6F0",
            "svg_bg": "#FDE6D8",
        }
        icon_path = '<rect x="10" y="20" width="28" height="14" rx="4" fill="#fff"/><rect x="14" y="14" width="20" height="8" rx="3" fill="#fff" fill-opacity="0.85"/>'
    elif any(k in s for k in ("reform", "construc", "carpint", "pintor", "arquitect", "hardware", "ferreter", "kitchen", "cocina")):
        niche_key = "reformas"
        theme = {
            "name": "Reformas, Hogar & Oficios",
            "bg": "#FAF8F5",
            "card": "#FFFFFF",
            "border": "#E7E5E4",
            "accent": custom_color or "#EA580C",
            "text": "#1C1917",
            "muted": "#57534E",
            "bar_bg": "#1C1917",
            "bar_text": "#FAF8F5",
            "svg_bg": "#FFEDD5",
        }
        icon_path = '<path d="M12 24l12-10 12 10v12H27v-8h-6v8h-9V24z" fill="#fff"/>'
    elif any(k in s for k in ("barber", "peluquer", "estet", "beauty", "hair")):
        niche_key = "estetica"
        theme = {
            "name": "Estética & Barbería",
            "bg": "#FDF8F6",
            "card": "#FFFFFF",
            "border": "#FBCFE8",
            "accent": custom_color or "#BE185D",
            "text": "#1F1218",
            "muted": "#6B4C59",
            "bar_bg": "#BE185D",
            "bar_text": "#FFFFFF",
            "svg_bg": "#FCE7F3",
        }
        icon_path = '<circle cx="18" cy="18" r="4" fill="none" stroke="#fff" stroke-width="2.5"/><circle cx="30" cy="18" r="4" fill="none" stroke="#fff" stroke-width="2.5"/><path d="M20 22l8 12M28 22l-8 12" stroke="#fff" stroke-width="2.5" stroke-linecap="round"/>'
    else:
        niche_key = "comercio"
        theme = {
            "name": "Comercio Local Moderno",
            "bg": "#FFFFFF",
            "card": "#F8FAFC",
            "border": "#E2E8F0",
            "accent": custom_color or "#059669",
            "text": "#0F172A",
            "muted": "#475569",
            "bar_bg": "#059669",
            "bar_text": "#FFFFFF",
            "svg_bg": "#D1FAE5",
        }
        icon_path = f'<text x="24" y="30" text-anchor="middle" font-family="sans-serif" font-size="16" font-weight="800" fill="#fff">{html.escape(initials)}</text>'

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="58" height="58">'
        f'<rect width="48" height="48" rx="14" fill="{theme["accent"]}"/>'
        f'{icon_path}'
        f'</svg>'
    )
    return theme, svg, niche_key


def build_service_svg_card(title: str, theme: dict[str, str]) -> str:
    """Genera una tarjeta visual limpia acorde a la paleta del nicho."""
    safe_t = html.escape(title[:28])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200" width="100%" height="140" preserveAspectRatio="xMidYMid slice">'
        f'<rect width="400" height="200" fill="{theme["svg_bg"]}"/>'
        f'<circle cx="340" cy="36" r="68" fill="{theme["accent"]}" fill-opacity="0.22"/>'
        f'<circle cx="52" cy="170" r="48" fill="{theme["accent"]}" fill-opacity="0.14"/>'
        f'<text x="22" y="168" font-family="sans-serif" font-size="19" font-weight="800" fill="{theme["text"]}">{safe_t}</text>'
        f'</svg>'
    )


def extract_existing_brand(web_url: str) -> dict[str, str]:
    """Intenta extraer logo/icono y color de la web actual del negocio si existe."""
    import ssl
    import urllib.request
    from urllib.parse import urljoin

    result: dict[str, str] = {"logo": "", "color": ""}
    if not web_url or not web_url.strip():
        return result
    url = web_url.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    try:
        ctx = ssl.create_default_context()
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=4, context=ctx) as resp:
            raw = resp.read(120_000).decode("utf-8", errors="ignore")
        m_logo = re.search(
            r'<link[^>]+rel=["\'](?:apple-touch-icon|icon|shortcut icon)["\'][^>]+href=["\']([^"\']+)["\']',
            raw,
            re.IGNORECASE,
        ) or re.search(
            r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
            raw,
            re.IGNORECASE,
        )
        if m_logo:
            result["logo"] = urljoin(url, m_logo.group(1).strip())
        m_col = re.search(
            r'<meta[^>]+name=["\']theme-color["\'][^>]+content=["\'](#[0-9a-fA-F]{6})["\']',
            raw,
            re.IGNORECASE,
        )
        if m_col:
            result["color"] = m_col.group(1)
    except Exception:
        pass
    return result


def save_bespoke_brand_assets(
    asset_dir: Path,
    nombre: str,
    barrio: str,
    theme: dict[str, str],
    niche_key: str,
    services: list[str],
    icon_path: str,
) -> tuple[str, list[str]]:
    """Crea y guarda un logo SVG completo y 3 imágenes de muestra locales para el negocio."""
    asset_dir.mkdir(parents=True, exist_ok=True)
    logo_file = asset_dir / "logo.svg"
    safe_name = html.escape(nombre[:26])
    safe_barrio = html.escape((barrio or "Barcelona").upper()[:26])

    logo_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 72" width="320" height="72">
  <rect x="2" y="8" width="56" height="56" rx="16" fill="{theme["accent"]}"/>
  <g transform="translate(6,12)">{icon_path}</g>
  <text x="72" y="37" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="20" font-weight="800" fill="{theme["text"]}">{safe_name}</text>
  <text x="72" y="56" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="11" font-weight="700" fill="{theme["muted"]}" letter-spacing="1.6">{safe_barrio}</text>
</svg>"""
    logo_file.write_text(logo_svg, encoding="utf-8")

    service_files: list[str] = []
    scenes = {
        "agua": [
            '<rect x="90" y="75" width="220" height="16" rx="8" fill="#CBD5E1"/><path d="M180 75V45c0-14 20-14 20 0v12" fill="none" stroke="#0284C7" stroke-width="10" stroke-linecap="round"/><circle cx="200" cy="112" r="10" fill="#38BDF8"/>',
            '<rect x="120" y="35" width="160" height="125" rx="12" fill="#FFFFFF" stroke="#94A3B8" stroke-width="3"/><rect x="145" y="60" width="24" height="45" rx="4" fill="#0284C7"/><rect x="182" y="60" width="24" height="45" rx="4" fill="#0EA5E9"/><rect x="219" y="60" width="24" height="45" rx="4" fill="#38BDF8"/>',
            '<rect x="135" y="30" width="130" height="130" rx="16" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="3"/><circle cx="200" cy="92" r="28" fill="#E0F2FE" stroke="#0284C7" stroke-width="4"/><path d="M200 76v18l12 8" stroke="#0284C7" stroke-width="4" stroke-linecap="round" fill="none"/>',
        ],
        "cerrajeria": [
            '<rect x="135" y="35" width="130" height="130" rx="18" fill="#1F2937" stroke="#EAB308" stroke-width="3"/><circle cx="200" cy="92" r="22" fill="none" stroke="#EAB308" stroke-width="6"/><rect x="195" y="108" width="10" height="24" rx="4" fill="#EAB308"/>',
            '<rect x="115" y="45" width="170" height="110" rx="14" fill="#1F2937" stroke="#4B5563" stroke-width="2"/><path d="M160 100h80M200 65v70" stroke="#EAB308" stroke-width="6" stroke-linecap="round"/>',
            '<circle cx="200" cy="95" r="46" fill="#1F2937" stroke="#EAB308" stroke-width="4"/><path d="M180 95l14 14 28-28" fill="none" stroke="#10B981" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>',
        ],
        "reformas": [
            '<path d="M90 140L200 50l110 90v20H90z" fill="#FFEDD5" stroke="#EA580C" stroke-width="4"/><rect x="172" y="105" width="56" height="55" rx="6" fill="#EA580C"/>',
            '<rect x="100" y="45" width="200" height="110" rx="12" fill="#FFFFFF" stroke="#D6D3D1" stroke-width="3"/><rect x="120" y="65" width="70" height="70" rx="8" fill="#FDE6D8"/><rect x="205" y="65" width="75" height="30" rx="6" fill="#EA580C"/><rect x="205" y="105" width="75" height="30" rx="6" fill="#FDBA74"/>',
            '<circle cx="200" cy="95" r="48" fill="#FFEDD5"/><path d="M175 110l50-50M170 85l15-15 30 30-15 15z" stroke="#EA580C" stroke-width="6" fill="none" stroke-linecap="round"/>',
        ],
        "estetica": [
            '<circle cx="200" cy="95" r="48" fill="#FCE7F3"/><circle cx="182" cy="82" r="10" fill="none" stroke="#BE185D" stroke-width="4"/><circle cx="218" cy="82" r="10" fill="none" stroke="#BE185D" stroke-width="4"/><path d="M188 92l24 32M212 92l-24 32" stroke="#BE185D" stroke-width="4" stroke-linecap="round"/>',
            '<rect x="115" y="45" width="170" height="110" rx="20" fill="#FFFFFF" stroke="#FBCFE8" stroke-width="3"/><circle cx="200" cy="95" r="28" fill="#FBCFE8"/>',
            '<rect x="120" y="45" width="160" height="110" rx="16" fill="#FCE7F3"/><path d="M170 100c15-24 45-24 60 0" fill="none" stroke="#BE185D" stroke-width="5" stroke-linecap="round"/>',
        ],
        "comercio": [
            '<rect x="105" y="45" width="190" height="110" rx="14" fill="#FFFFFF" stroke="#A7F3D0" stroke-width="3"/><rect x="130" y="70" width="140" height="20" rx="6" fill="#D1FAE5"/><rect x="130" y="102" width="90" height="20" rx="6" fill="#059669"/>',
            '<circle cx="200" cy="95" r="46" fill="#D1FAE5"/><path d="M178 96l15 15 30-32" fill="none" stroke="#059669" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>',
            '<rect x="120" y="45" width="160" height="110" rx="16" fill="#ECFDF5" stroke="#6EE7B7" stroke-width="2"/><circle cx="200" cy="95" r="24" fill="#059669"/>',
        ],
    }
    art_list = scenes.get(niche_key, scenes["comercio"])

    for idx, svc in enumerate(services[:3]):
        fn = f"servicio{idx + 1}.svg"
        safe_svc = html.escape((svc or f"Servicio {idx + 1}")[:26])
        svg_card = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 220" width="400" height="220">
  <rect width="400" height="220" fill="{theme["svg_bg"]}"/>
  {art_list[idx % len(art_list)]}
  <rect x="16" y="168" width="368" height="36" rx="10" fill="{theme["card"]}" fill-opacity="0.92"/>
  <text x="28" y="191" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="14" font-weight="700" fill="{theme["text"]}">{safe_svc}</text>
</svg>"""
        (asset_dir / fn).write_text(svg_card, encoding="utf-8")
        service_files.append(fn)

    return "logo.svg", service_files


def render_demo_html(payload: dict[str, Any]) -> str:
    nombre_raw = payload.get("nombre", "Mi Negocio")
    nombre = html.escape(nombre_raw)
    barrio = html.escape(payload.get("barrio", "Barcelona"))
    sector_raw = payload.get("sector", payload.get("categoria", ""))
    propuesta = html.escape(
        payload.get(
            "propuesta",
            "Atención rápida y profesional en el barrio. Pide tu presupuesto directo por WhatsApp.",
        )
    )
    telefono_raw = re.sub(r"\D+", "", payload.get("telefono", ""))
    wa_num = telefono_raw if telefono_raw.startswith("34") else (f"34{telefono_raw}" if telefono_raw else "34600000000")
    tel_display = html.escape(payload.get("telefono") or "Pendiente de teléfono")
    direccion = html.escape(payload.get("direccion") or "Barcelona")
    horario = html.escape(payload.get("horario") or "Lunes a Viernes 9:00 - 19:00")
    maps_url = (payload.get("google_maps_url") or "").strip() or f"https://www.google.com/maps/search/?api=1&query={re.sub(r'\\s+', '+', nombre_raw + ' ' + payload.get('barrio', 'Barcelona'))}"

    raw_reviews = (payload.get("reviews") or "").strip()
    parsed_reviews: list[dict[str, str]] = []
    for line in raw_reviews.splitlines():
        line = line.strip()
        if not line:
            continue
        if "|" in line:
            author, text = line.split("|", 1)
            parsed_reviews.append({"author": author.strip() or "Cliente local", "text": text.strip()})
        else:
            parsed_reviews.append({"author": "Cliente verificado", "text": line})

    raw_color = (payload.get("color") or "").strip()
    if raw_color and not re.match(r"^#[0-9a-fA-F]{6}$", raw_color):
        raw_color = ""
    extracted = extract_existing_brand(payload.get("web", ""))
    if not raw_color and extracted.get("color"):
        raw_color = extracted["color"]

    theme, auto_svg_logo, niche_key = build_sector_identity(sector_raw, nombre_raw, raw_color)

    slug = slugify(nombre_raw)
    asset_dir = DEMOS_DIR / "assets" / slug
    niche_info = NICHE_CATALOG.get(niche_key, NICHE_CATALOG["comercio"])
    default_svcs = niche_info["services"]

    s1_t = payload.get("s1_titulo") if payload.get("s1_titulo") not in (None, "", "Servicio Principal") else default_svcs[0][0]
    s1_d = html.escape(payload.get("s1_desc") or default_svcs[0][1])
    s2_t = payload.get("s2_titulo") if payload.get("s2_titulo") not in (None, "", "Presupuesto en el Día", "Presupuesto Sin Compromiso") else default_svcs[1][0]
    s2_d = html.escape(payload.get("s2_desc") or default_svcs[1][1])
    s3_t = payload.get("s3_titulo") if payload.get("s3_titulo") not in (None, "", "Garantía de Barrio", "Atención Local") else default_svcs[2][0]
    s3_d = html.escape(payload.get("s3_desc") or default_svcs[2][1])

    propuesta_raw = payload.get("propuesta")
    if not propuesta_raw or "Atención rápida y profesional en el barrio" in propuesta_raw:
        propuesta = html.escape(f"{niche_info['headline']}. {niche_info['sub']}")
    else:
        propuesta = html.escape(propuesta_raw)

    fallback_photos = NICHE_PHOTOS.get(niche_key, NICHE_PHOTOS["comercio"])

    # Extraer icono del SVG corto para generar el logo completo de marca si hace falta
    m_icon = re.search(r"<svg[^>]*><rect[^>]*/>(.*)</svg>", auto_svg_logo)
    icon_inner = m_icon.group(1) if m_icon else ""
    gen_logo_name, _ = save_bespoke_brand_assets(
        asset_dir, nombre_raw, payload.get("barrio", "Barcelona"), theme, niche_key, [s1_t, s2_t, s3_t], icon_inner
    )

    logo_src = (payload.get("logo_url") or "").strip()
    if not logo_src:
        for ext in ("png", "jpg", "jpeg", "webp"):
            if (asset_dir / f"logo.{ext}").exists():
                logo_src = f"assets/{slug}/logo.{ext}"
                break
    if not logo_src and extracted.get("logo"):
        logo_src = extracted["logo"]
    if not logo_src:
        logo_src = f"assets/{slug}/{gen_logo_name}"

    logo_html = f'<img src="{html.escape(logo_src)}" alt="Logo {nombre}" style="height:54px;width:auto;max-width:250px;border-radius:12px;object-fit:contain;" />'

    def media_block(photo_key: str, idx: int, title: str) -> str:
        src = (payload.get(photo_key) or "").strip()
        if not src:
            for ext in ("png", "jpg", "jpeg", "webp"):
                if (asset_dir / f"foto{idx + 1}.{ext}").exists():
                    src = f"assets/{slug}/foto{idx + 1}.{ext}"
                    break
        if not src:
            src = fallback_photos[idx % len(fallback_photos)]
        return (
            f'<div class="media-box">'
            f'<img src="{html.escape(src)}" alt="{html.escape(title)}" class="studio-photo" />'
            f'</div>'
        )

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{nombre} · {barrio}, Barcelona</title>
  <style>
    :root {{ --bg: {theme["bg"]}; --card: {theme["card"]}; --border: {theme["border"]}; --accent: {theme["accent"]}; --text: {theme["text"]}; --muted: {theme["muted"]}; --soft: {theme["svg_bg"]}; }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Inter', 'Segoe UI', Roboto, sans-serif; }}
    html {{ scroll-behavior: smooth; }}
    body {{ background: var(--bg); color: var(--text); line-height: 1.6; }}

    /* Top Nav */
    .topbar {{ position: sticky; top: 0; z-index: 40; backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px); background: rgba(255,255,255,0.78); border-bottom: 1px solid var(--border); }}
    .topbar-inner {{ max-width: 1080px; margin: 0 auto; padding: 12px 20px; display: flex; align-items: center; justify-content: space-between; gap: 16px; }}
    .nav-links {{ display: flex; gap: 22px; align-items: center; font-size: 14px; font-weight: 600; }}
    .nav-links a {{ color: var(--muted); text-decoration: none; }}
    .nav-links a:hover {{ color: var(--text); }}
    .nav-cta {{ background: #16A34A; color: #fff !important; padding: 9px 16px; border-radius: 999px; font-size: 13px; font-weight: 700; }}

    .container {{ max-width: 1080px; margin: 0 auto; padding: 0 20px; }}

    /* Split Editorial Hero */
    .hero {{ display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 36px; align-items: center; padding: 52px 0 44px; }}
    .tag {{ display: inline-flex; align-items: center; gap: 6px; background: var(--soft); color: var(--accent); padding: 6px 14px; border-radius: 999px; font-size: 12px; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; margin-bottom: 16px; }}
    h1 {{ font-size: 46px; line-height: 1.08; letter-spacing: -0.03em; margin-bottom: 16px; }}
    .lead {{ color: var(--muted); font-size: 17px; max-width: 520px; margin-bottom: 26px; }}
    .cta-row {{ display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 24px; }}
    .btn {{ display: inline-flex; align-items: center; gap: 8px; padding: 14px 24px; border-radius: 12px; font-weight: 700; text-decoration: none; font-size: 15px; transition: transform 0.15s ease; }}
    .btn:hover {{ transform: translateY(-2px); }}
    .btn-primary {{ background: #16A34A; color: #FFFFFF; box-shadow: 0 10px 24px rgba(22, 163, 74, 0.25); }}
    .btn-secondary {{ background: var(--card); color: var(--text); border: 1px solid var(--border); }}
    .trust-row {{ display: flex; gap: 18px; flex-wrap: wrap; font-size: 13px; color: var(--muted); font-weight: 600; }}

    .hero-visual {{ position: relative; border-radius: 24px; overflow: hidden; border: 1px solid var(--border); background: var(--card); box-shadow: 0 24px 48px rgba(15, 23, 42, 0.1); }}
    .hero-visual img {{ width: 100%; height: 380px; object-fit: cover; display: block; filter: contrast(1.05) saturate(1.08); }}
    .hero-float {{ position: absolute; bottom: 16px; left: 16px; right: 16px; background: rgba(255,255,255,0.92); backdrop-filter: blur(10px); border-radius: 14px; padding: 12px 16px; color: #0F172A; display: flex; justify-content: space-between; align-items: center; font-size: 13px; font-weight: 700; box-shadow: 0 8px 20px rgba(0,0,0,0.12); }}

    /* Sections */
    section {{ padding: 48px 0; }}
    .sec-head {{ margin-bottom: 24px; }}
    .sec-head span {{ font-size: 12px; font-weight: 700; color: var(--accent); text-transform: uppercase; letter-spacing: 0.08em; }}
    .sec-head h2 {{ font-size: 30px; letter-spacing: -0.02em; margin-top: 4px; }}

    .grid-3 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 20px; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 20px; padding: 16px; box-shadow: 0 10px 28px rgba(15, 23, 42, 0.04); transition: transform 0.2s ease; }}
    .card:hover {{ transform: translateY(-4px); }}
    .media-box {{ border-radius: 14px; overflow: hidden; margin-bottom: 14px; height: 190px; }}
    .studio-photo {{ width: 100%; height: 100%; object-fit: cover; filter: contrast(1.06) saturate(1.08) brightness(1.02); transition: transform 0.35s ease; }}
    .card:hover .studio-photo {{ transform: scale(1.04); }}
    .card h3 {{ font-size: 18px; margin-bottom: 6px; color: var(--text); }}
    .card p {{ font-size: 14px; color: var(--muted); }}

    /* Steps strip */
    .steps {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px; background: var(--card); border: 1px solid var(--border); border-radius: 22px; padding: 28px; }}
    .step-num {{ font-size: 28px; font-weight: 800; color: var(--accent); margin-bottom: 6px; }}
    .step h4 {{ font-size: 16px; margin-bottom: 4px; }}
    .step p {{ font-size: 13px; color: var(--muted); }}

    /* Contact Card & Reviews QR */
    .contact-box {{ display: grid; grid-template-columns: 1.2fr 0.8fr; gap: 24px; align-items: center; background: var(--card); border: 1px solid var(--border); border-radius: 22px; padding: 30px; }}
    .reviews-qr-grid {{ display: grid; grid-template-columns: 1.25fr 0.75fr; gap: 24px; align-items: stretch; }}
    .review-carousel {{ background: var(--card); border: 1px solid var(--border); border-radius: 22px; padding: 28px; display: flex; flex-direction: column; justify-content: space-between; position: relative; }}
    .g-badge {{ display: inline-flex; align-items: center; gap: 8px; font-size: 13px; font-weight: 700; color: var(--text); margin-bottom: 14px; }}
    .review-slide {{ display: none; animation: fadeInRev 0.45s ease; }}
    .review-slide.active {{ display: block; }}
    .review-stars {{ color: #F59E0B; font-size: 18px; letter-spacing: 2px; margin-bottom: 10px; }}
    .review-quote {{ font-size: 17px; line-height: 1.55; color: var(--text); margin-bottom: 14px; font-style: italic; }}
    .review-author {{ font-size: 13px; font-weight: 700; color: var(--muted); }}
    .carousel-dots {{ display: flex; gap: 8px; margin-top: 18px; align-items: center; }}
    .c-dot {{ width: 9px; height: 9px; border-radius: 999px; background: var(--border); border: 0; cursor: pointer; transition: width 0.2s, background 0.2s; }}
    .c-dot.active {{ width: 24px; background: var(--accent); }}
    .qr-card {{ background: var(--card); border: 1px solid var(--border); border-radius: 22px; padding: 24px; text-align: center; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 12px; }}
    .qr-frame {{ background: #fff; padding: 12px; border-radius: 14px; border: 1px solid #e2e8f0; display: inline-flex; }}
    @keyframes fadeInRev {{ from {{ opacity: 0; transform: translateY(4px); }} to {{ opacity: 1; transform: translateY(0); }} }}
    footer {{ padding: 32px 20px; text-align: center; font-size: 13px; color: var(--muted); border-top: 1px solid var(--border); margin-top: 24px; }}

    @media (max-width: 820px) {{
      .hero, .contact-box, .reviews-qr-grid {{ grid-template-columns: 1fr; }}
      h1 {{ font-size: 34px; }}
      .nav-links a:not(.nav-cta) {{ display: none; }}
    }}
  </style>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/qrcodejs/1.0.0/qrcode.min.js"></script>
</head>
<body>
  <nav class="topbar">
    <div class="topbar-inner">
      <div>{logo_html}</div>
      <div class="nav-links">
        <a href="#servicios">Servicios</a>
        <a href="#proceso">Cómo trabajamos</a>
        <a href="#contacto">Ubicación</a>
        <a class="nav-cta" href="https://wa.me/{wa_num}?text=Hola,%20vengo%20de%20vuestra%20web%20y%20quiero%20pedir%20presupuesto">WhatsApp Directo</a>
      </div>
    </div>
  </nav>

  <div class="container">
    <div class="hero">
      <div>
        <span class="tag">📍 {barrio} · Barcelona</span>
        <h1>{nombre}</h1>
        <p class="lead">{propuesta}</p>
        <div class="cta-row">
          <a class="btn btn-primary" href="https://wa.me/{wa_num}?text=Hola,%20vengo%20de%20vuestra%20web%20y%20quiero%20pedir%20informaci%C3%B3n">💬 Pedir presupuesto por WhatsApp</a>
          <a class="btn btn-secondary" href="tel:+{wa_num}">📞 {tel_display}</a>
        </div>
        <div class="trust-row">
          <span>✓ Atención en {barrio}</span>
          <span>✓ Presupuesto sin compromiso</span>
          <span>✓ Trato directo</span>
        </div>
      </div>
      <div class="hero-visual">
        {media_block("foto_1", 0, nombre_raw)}
        <div class="hero-float">
          <span>⭐ Calidad garantizada en {barrio}</span>
          <span style="color:#16A34A">Respuesta hoy →</span>
        </div>
      </div>
    </div>

    <section id="servicios">
      <div class="sec-head">
        <span>Especialidades</span>
        <h2>Qué hacemos por ti</h2>
      </div>
      <div class="grid-3">
        <div class="card">{media_block("foto_1", 0, s1_t)}<h3>{html.escape(s1_t)}</h3><p>{s1_d}</p></div>
        <div class="card">{media_block("foto_2", 1, s2_t)}<h3>{html.escape(s2_t)}</h3><p>{s2_d}</p></div>
        <div class="card">{media_block("foto_3", 2, s3_t)}<h3>{html.escape(s3_t)}</h3><p>{s3_d}</p></div>
      </div>
    </section>

    <section id="proceso">
      <div class="sec-head">
        <span>Sin complicaciones</span>
        <h2>Así de fácil</h2>
      </div>
      <div class="steps">
        <div class="step"><div class="step-num">01</div><h4>Escríbenos por WhatsApp</h4><p>Cuéntanos qué necesitas o envíanos una foto rápida.</p></div>
        <div class="step"><div class="step-num">02</div><h4>Presupuesto claro</h4><p>Te respondemos en el día con opciones y precio cerrado.</p></div>
        <div class="step"><div class="step-num">03</div><h4>Trabajo impecable</h4><p>Servicio rápido, limpio y garantizado en tu barrio.</p></div>
      </div>
    </section>

    <section id="contacto">
      <div class="contact-box">
        <div>
          <span class="tag">Visítanos o llámanos</span>
          <h2 style="font-size:28px;margin-bottom:10px">{nombre}</h2>
          <p style="color:var(--muted);margin-bottom:8px"><strong>Dirección:</strong> {direccion}</p>
          <p style="color:var(--muted);margin-bottom:8px"><strong>Horario:</strong> {horario}</p>
          <p style="color:var(--muted)"><strong>Teléfono / WhatsApp:</strong> {tel_display}</p>
        </div>
        <div style="display:flex;flex-direction:column;gap:10px">
          <a class="btn btn-primary" style="justify-content:center" href="https://wa.me/{wa_num}?text=Hola,%20quiero%20pedir%20presupuesto">💬 Abrir WhatsApp ahora</a>
          <a class="btn btn-secondary" style="justify-content:center" href="tel:+{wa_num}">📞 Llamar por teléfono</a>
        </div>
      </div>
    </section>

    <section id="resenas">
      <div class="sec-head">
        <span>Confianza verificada</span>
        <h2>Opiniones en Google y Reseñas</h2>
      </div>
      <div class="reviews-qr-grid">
        <div class="review-carousel">
          <div>
            <div class="g-badge">
              <span style="display:inline-flex;width:22px;height:22px;border-radius:50%;background:#eff6ff;color:#2563eb;align-items:center;justify-content:center;font-weight:800">G</span>
              Reseñas en Google · {nombre}
            </div>
            {"".join(
                f'''<div class="review-slide {'active' if i == 0 else ''}">
                  <div class="review-stars">★★★★★</div>
                  <p class="review-quote">“{html.escape(r['text'])}”</p>
                  <div class="review-author">— {html.escape(r['author'])} · Reseña en Google</div>
                </div>'''
                for i, r in enumerate(parsed_reviews)
            ) if parsed_reviews else f'''<div class="review-slide active">
              <div class="review-stars">★★★★★</div>
              <p class="review-quote">Consulta las valoraciones reales de clientes de {nombre} directamente en nuestra ficha oficial de Google Maps.</p>
              <div class="review-author">Opiniones verificadas en Google Maps · {barrio}</div>
            </div>'''}
          </div>
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;margin-top:16px">
            <div class="carousel-dots" id="revDots">
              {"".join(f'<button type="button" class="c-dot {"active" if i == 0 else ""}" onclick="showReview({i})" aria-label="Reseña {i+1}"></button>' for i in range(len(parsed_reviews))) if len(parsed_reviews) > 1 else ""}
            </div>
            <a class="btn btn-secondary" style="padding:10px 16px;font-size:13px" href="{html.escape(maps_url)}" target="_blank" rel="noopener">⭐ Ver / Dejar reseña en Google</a>
          </div>
        </div>

        <div class="qr-card">
          <div style="font-size:13px;font-weight:700;color:var(--accent);text-transform:uppercase;letter-spacing:.05em">Acceso rápido QR</div>
          <div class="qr-frame"><div id="miniWebQr"></div></div>
          <div style="font-size:13px;color:var(--muted);max-width:220px">Escanea con la cámara para ver la ficha o dejar tu reseña en 10 segundos.</div>
        </div>
      </div>
    </section>
  </div>

  <footer>© 2026 {nombre} · {barrio}, Barcelona · Propuesta diseñada por Impulso Local BCN</footer>

  <script>
    (function() {{
      const qrEl = document.getElementById('miniWebQr');
      if (qrEl && typeof QRCode !== 'undefined') {{
        new QRCode(qrEl, {{
          text: {json.dumps(maps_url)},
          width: 132,
          height: 132,
          colorDark: '#0f172a',
          colorLight: '#ffffff',
          correctLevel: QRCode.CorrectLevel.M
        }});
      }}
      const slides = document.querySelectorAll('.review-slide');
      const dots = document.querySelectorAll('#revDots .c-dot');
      let idx = 0;
      window.showReview = function(n) {{
        if (!slides.length) return;
        slides.forEach((s, i) => s.classList.toggle('active', i === n));
        dots.forEach((d, i) => d.classList.toggle('active', i === n));
        idx = n;
      }};
      if (slides.length > 1) {{
        setInterval(() => window.showReview((idx + 1) % slides.length), 4500);
      }}
    }})();
  </script>
</body>
</html>
"""


def compute_finances(fichas: list[dict[str, Any]]) -> dict[str, Any]:
    total_cobrado = 0.0
    total_pendiente = 0.0
    mrr_mensual = 0.0
    por_metodo: dict[str, float] = {}

    for f in fichas:
        raw_imp = str(f.get("importe") or "").strip()
        if raw_imp:
            try:
                amount = float(raw_imp.replace(",", "."))
            except ValueError:
                amount = 0.0
        else:
            m = re.search(r"(\d+(?:[.,]\d+)?)", str(f.get("pack") or ""))
            amount = float(m.group(1).replace(",", ".")) if m else 0.0

        estado_pago = str(f.get("estado_pago") or "Pendiente")
        metodo = str(f.get("metodo_cobro") or "Efectivo")
        pack_str = str(f.get("pack") or "").lower()

        if "pagado 100%" in estado_pago.lower():
            cobrado = amount
            pendiente = 0.0
        elif "50%" in estado_pago.lower():
            cobrado = amount * 0.5
            pendiente = amount * 0.5
        else:
            cobrado = 0.0
            pendiente = amount

        total_cobrado += cobrado
        total_pendiente += pendiente
        if "mensual" in pack_str or "/mes" in pack_str:
            mrr_mensual += amount
        if cobrado > 0:
            por_metodo[metodo] = por_metodo.get(metodo, 0.0) + cobrado

    return {
        "total_cobrado": round(total_cobrado, 2),
        "total_pendiente": round(total_pendiente, 2),
        "mrr_mensual": round(mrr_mensual, 2),
        "por_metodo": por_metodo,
    }


class AppHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_json(self, data: Any, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_static_file(self, path: Path) -> None:
        if not path.exists() or not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "Archivo no encontrado")
            return
        ext = path.suffix.lower()
        mime = {
            ".html": "text/html; charset=utf-8",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".webp": "image/webp",
            ".svg": "image/svg+xml; charset=utf-8",
        }.get(ext, "application/octet-stream")
        body = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        path = unquote(self.path.split("?", 1)[0])
        if path == "/" or path == "/dashboard.html":
            self._send_static_file(DASHBOARD_HTML)
            return

        if path == "/logo.svg":
            self._send_static_file(BASE_DIR / "logo.svg")
            return

        if path == "/identidad_marca.html":
            self._send_static_file(BASE_DIR / "identidad_marca.html")
            return

        if path == "/cartel_qr.html":
            self._send_static_file(BASE_DIR / "cartel_qr.html")
            return

        if path == "/cola_seguimientos.html":
            self._send_static_file(BASE_DIR / "cola_seguimientos.html")
            return

        if path.startswith("/demos/"):
            target = (DEMOS_DIR / path[len("/demos/") :]).resolve()
            if DEMOS_DIR.resolve() in target.parents:
                self._send_static_file(target)
                return

        if path.startswith("/auditorias/"):
            target = (AUDITS_DIR / path[len("/auditorias/") :]).resolve()
            if AUDITS_DIR.resolve() in target.parents:
                self._send_static_file(target)
                return

        if path == "/api/data":
            leads = load_json(LEADS_JSON, [])
            state = load_json(STATE_JSON, {})
            fichas = load_client_fichas()
            finanzas = compute_finances(fichas)
            DEMOS_DIR.mkdir(parents=True, exist_ok=True)
            demos = sorted(p.name for p in DEMOS_DIR.glob("*.html"))
            self._send_json({"leads": leads, "state": state, "fichas": fichas, "finanzas": finanzas, "demos": demos})
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Ruta no encontrada")

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        try:
            if path == "/api/lead-status":
                payload = self._read_json_body()
                nombre = payload.get("nombre", "").strip().lower()
                direccion = payload.get("direccion", "").strip().lower()
                leads = load_json(LEADS_JSON, [])
                updated = False
                for lead in leads:
                    if (
                        lead.get("nombre", "").strip().lower() == nombre
                        and lead.get("direccion", "").strip().lower() == direccion
                    ):
                        new_status = payload.get("estado_comercial", "Pendiente")
                        lead["estado_comercial"] = new_status
                        if new_status in ("Contactado", "Demo enviada"):
                            lead["fecha_ultimo_contacto"] = datetime.now().strftime("%Y-%m-%d")
                            lead["num_contactos"] = int(lead.get("num_contactos") or 0) + 1
                        if "notas_seguimiento" in payload:
                            lead["notas_seguimiento"] = payload["notas_seguimiento"]
                        updated = True
                        break
                if updated:
                    LEADS_JSON.write_text(json.dumps(leads, ensure_ascii=False, indent=2), encoding="utf-8")
                    export_excel(leads, load_client_fichas())
                self._send_json({"ok": updated})
                return

            if path == "/api/ficha":
                payload = self._read_json_body()
                FICHAS_DIR.mkdir(parents=True, exist_ok=True)
                today = datetime.now().strftime("%Y-%m-%d")
                payload["fecha_registro"] = payload.get("fecha_registro") or today
                slug = slugify(payload.get("nombre_negocio", "cliente"))
                out_file = FICHAS_DIR / f"{today}-{slug}.json"
                out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
                leads = load_json(LEADS_JSON, [])
                fichas = load_client_fichas()
                export_excel(leads, fichas)
                self._send_json({"ok": True, "file": out_file.name, "fichas": fichas})
                return

            if path == "/api/generate-demo":
                payload = self._read_json_body()
                DEMOS_DIR.mkdir(parents=True, exist_ok=True)
                slug = slugify(payload.get("nombre", "negocio"))
                out_file = DEMOS_DIR / f"{slug}.html"
                out_file.write_text(render_demo_html(payload), encoding="utf-8")
                self._send_json({"ok": True, "url": f"/demos/{out_file.name}", "file": out_file.name})
                return

            if path == "/api/scan-now":
                r1 = subprocess.run(
                    [sys.executable, str(BASE_DIR / "actualizar_crm.py")],
                    capture_output=True,
                    text=True,
                    timeout=90,
                )
                subprocess.run(
                    [sys.executable, str(BASE_DIR / "generar_auditorias.py")],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                self._send_json({"ok": r1.returncode == 0, "output": r1.stdout or r1.stderr})
                return

            if path == "/api/open-excel":
                if EXCEL_PATH.exists():
                    os.startfile(str(EXCEL_PATH))
                self._send_json({"ok": EXCEL_PATH.exists()})
                return

            if path == "/api/export-campaign":
                import csv
                from urllib.parse import quote

                payload = self._read_json_body()
                barrio = payload.get("barrio", "")
                oferta = payload.get("oferta", "")
                leads = load_json(LEADS_JSON, [])
                out_csv = BASE_DIR / "cola_prospeccion_wa_email.csv"

                rows = []
                for l in leads:
                    if barrio and l.get("barrio", "") != barrio:
                        continue
                    if oferta and oferta not in l.get("oferta_recomendada", ""):
                        continue
                    tel_raw = re.sub(r"\D+", "", l.get("telefono", ""))
                    wa_num = tel_raw if tel_raw.startswith("34") else (f"34{tel_raw}" if tel_raw else "")
                    msg = (
                        f"Hola, soy de Impulso Local BCN (Sants). Vi {l.get('nombre')} en Google Maps "
                        f"({l.get('barrio', 'Barcelona')}) y te recomiendo nuestro {l.get('oferta_recomendada')}. "
                        f"Si quieres te mando hoy gratis una vista previa sin compromiso."
                    )
                    rows.append({
                        "barrio": l.get("barrio", ""),
                        "nombre": l.get("nombre", ""),
                        "telefono": l.get("telefono", ""),
                        "email": l.get("email", ""),
                        "oferta_recomendada": l.get("oferta_recomendada", ""),
                        "enlace_whatsapp": f"https://wa.me/{wa_num}?text={quote(msg)}" if wa_num else "",
                        "asunto_email": f"Idea rápida para {l.get('nombre')} en {l.get('barrio', 'Barcelona')}",
                        "mensaje_personalizado": msg,
                    })

                with out_csv.open("w", newline="", encoding="utf-8-sig") as f:
                    writer = csv.DictWriter(
                        f,
                        fieldnames=[
                            "barrio",
                            "nombre",
                            "telefono",
                            "email",
                            "oferta_recomendada",
                            "enlace_whatsapp",
                            "asunto_email",
                            "mensaje_personalizado",
                        ],
                    )
                    writer.writeheader()
                    writer.writerows(rows)

                self._send_json({"ok": True, "count": len(rows), "file": out_csv.name})
                return

            if path == "/api/followups":
                from urllib.parse import quote

                leads = load_json(LEADS_JSON, [])
                today = datetime.now().date()
                due: list[dict[str, Any]] = []
                for l in leads:
                    status = l.get("estado_comercial", "Pendiente")
                    last_str = l.get("fecha_ultimo_contacto", "")
                    if status not in ("Contactado", "Demo enviada") or not last_str:
                        continue
                    try:
                        days = (today - datetime.strptime(last_str[:10], "%Y-%m-%d").date()).days
                    except ValueError:
                        continue
                    if days < 3:
                        continue
                    tel_raw = re.sub(r"\D+", "", l.get("telefono", ""))
                    wa_num = tel_raw if tel_raw.startswith("34") else (f"34{tel_raw}" if tel_raw else "")
                    if not wa_num:
                        continue
                    touch = 3 if days >= 7 else 2
                    if touch == 2:
                        msg = (
                            f"Hola de nuevo, soy Joaquín de Impulso Local BCN. "
                            f"Os escribí hace unos días por {l.get('nombre')}. ¿Pudisteis echarle un ojo a la propuesta? "
                            f"Si queréis os mando la vista previa lista sin compromiso."
                        )
                    else:
                        msg = (
                            f"Hola, soy Joaquín (Impulso Local BCN). Último mensaje para no molestar: "
                            f"esta semana estoy cerrando huecos en {l.get('barrio', 'Barcelona')} para {l.get('oferta_recomendada', 'mini-webs')}. "
                            f"Si os interesa verlo para {l.get('nombre')}, decidme y lo miramos."
                        )
                    due.append({
                        "nombre": l.get("nombre", ""),
                        "barrio": l.get("barrio", "Barcelona"),
                        "estado": status,
                        "dias": days,
                        "touch": touch,
                        "wa_link": f"https://wa.me/{wa_num}?text={quote(msg)}",
                        "msg": msg,
                    })

                out_html = BASE_DIR / "cola_seguimientos.html"
                cards = "\n".join(
                    f"""<div style="background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:16px;margin-bottom:12px;display:flex;justify-content:space-between;align-items:center;gap:16px;">
                      <div>
                        <div style="font-size:12px;color:#6b7280;font-weight:700;">TOQUE #{d['touch']} · Hace {d['dias']} días · {html.escape(d['barrio'])}</div>
                        <div style="font-size:17px;font-weight:700;margin:4px 0;">{html.escape(d['nombre'])}</div>
                        <div style="font-size:13px;color:#374151;">{html.escape(d['msg'])}</div>
                      </div>
                      <a href="{html.escape(d['wa_link'])}" target="_blank" style="background:#10b981;color:#fff;padding:10px 16px;border-radius:8px;text-decoration:none;font-weight:700;white-space:nowrap;">💬 Enviar Toque #{d['touch']}</a>
                    </div>"""
                    for d in due
                )
                page = f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Seguimientos — Impulso Local BCN</title></head>
                <body style="font-family:system-ui,sans-serif;max-width:900px;margin:32px auto;padding:0 16px;background:#f9fafb;color:#111827;">
                  <h1>🔔 Cola de Seguimientos ({len(due)})</h1>
                  <p style="color:#4b5563;">Leads contactados hace ≥ 3 días sin respuesta cerrada.</p>
                  {cards or '<p>No hay seguimientos pendientes hoy. ¡Todo al día!</p>'}
                </body></html>"""
                out_html.write_text(page, encoding="utf-8")
                self._send_json({"ok": True, "count": len(due), "url": f"/{out_html.name}"})
                return

            self.send_error(HTTPStatus.NOT_FOUND, "Acción no encontrada")
        except Exception as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), AppHandler)
    url = f"http://{HOST}:{PORT}"
    print(f"Impulso Local BCN activo en {url}")
    print("Cierra esta ventana cuando termines de trabajar.")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

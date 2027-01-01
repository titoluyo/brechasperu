#!/usr/bin/env python3
"""Comprueba que cada fuente de data/fuentes/ se puede leer como dice su ficha.

Uso: python scripts/comprobar_fuentes.py [slug ...]
Por fuente: robots.txt lo permite, el endpoint responde y trae notas recientes de su propio dominio.
Sale con 1 si alguna falla. No guarda nada y no descarga las notas.
"""
from __future__ import annotations

import gzip
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import yaml

from validar import Cargador, _dominio_de

RAIZ = Path(__file__).resolve().parent.parent
AGENTE = os.environ.get("MONITOR_UA", "news-feed-reader/0.1")
LIMA = timezone(timedelta(hours=-5))
PAUSA = 5  # segundos entre pedidos a un mismo sitio
PAUSA_MAX = 60
MAX_BYTES = 20_000_000
DIAS_MAX = 45
MESES = "enero febrero marzo abril mayo junio julio agosto setiembre octubre noviembre diciembre".split()
IA = re.compile(r"claude|anthropic", re.I)


@dataclass(frozen=True)
class Nota:
    url: str | None  # None en los rastreadores de ransomware: su enlace apunta al atacante
    titulo: str
    fecha: datetime | None


# --- fechas y lectores ---------------------------------------------------------


def leer_fecha(texto: str | None) -> datetime | None:
    texto = " ".join((texto or "").split())
    if not texto:
        return None
    m = re.match(r"(\d{1,2}) de (\w+) de (\d{4})", texto)
    if m:
        mes = m[2].lower().replace("septiembre", "setiembre")
        return datetime(int(m[3]), MESES.index(mes) + 1, int(m[1]), tzinfo=LIMA) if mes in MESES else None
    for leer in (datetime.fromisoformat, parsedate_to_datetime):
        try:
            fecha = leer(texto)
        except ValueError:
            continue
        return fecha if fecha.tzinfo else fecha.replace(tzinfo=LIMA)
    return None


def _xml(cuerpo: bytes) -> ET.Element:
    if b"<!ENTITY" in cuerpo:
        raise ValueError("el XML declara entidades")
    return ET.fromstring(cuerpo.strip())


def _campos(nodo: ET.Element) -> dict[str, str]:
    campos = {}
    for hijo in nodo.iter():
        nombre = hijo.tag.rsplit("}", 1)[-1]
        valor = (hijo.text or "").strip() or (hijo.get("href", "") if nombre == "link" else "")
        if valor:
            campos.setdefault(nombre, valor)
    return campos


def leer_rss(cuerpo: bytes) -> list[Nota]:
    notas = []
    for nodo in _xml(cuerpo).iter():
        if nodo.tag.rsplit("}", 1)[-1] in ("item", "entry"):
            c = _campos(nodo)
            fecha = c.get("pubDate") or c.get("published") or c.get("updated") or c.get("date")
            notas.append(Nota(c.get("link", ""), c.get("title", ""), leer_fecha(fecha)))
    return notas


def leer_sitemap(cuerpo: bytes) -> list[Nota]:
    notas = []
    for nodo in _xml(cuerpo):
        if nodo.tag.rsplit("}", 1)[-1] == "url":
            c = _campos(nodo)
            fecha = c.get("publication_date") or c.get("lastmod")
            notas.append(Nota(c.get("loc", ""), c.get("title", ""), leer_fecha(fecha)))
    return notas


def leer_listado_gob_pe(cuerpo: bytes) -> list[Nota]:
    texto = cuerpo.decode("utf-8", "replace")
    fechas = [(m.start(), m[1]) for m in re.finditer(r'<time[^>]*datetime="([^"]+)"', texto)]
    notas = {}
    for m in re.finditer(r"<a\b[^>]*>", texto):
        ruta = re.search(r'href="(/institucion/[\w-]+/noticias/\d+[^"]*)"', m[0])
        titulo = re.search(r'data-ga-label="([^"]*)"', m[0])
        if ruta and titulo and ruta[1] not in notas:
            fecha = next((f for pos, f in fechas if pos > m.start()), None)
            notas[ruta[1]] = Nota("https://www.gob.pe" + ruta[1], html.unescape(titulo[1]), leer_fecha(fecha))
    return list(notas.values())


def leer_busqueda_gob_pe(cuerpo: bytes) -> list[Nota]:
    notas = []
    for r in json.loads(cuerpo)["data"]["attributes"]["results"]:
        ruta = re.search(r'href="([^"]+)"', r.get("url") or "")
        if ruta and r.get("publication"):  # lo que no tiene fecha son páginas fijas
            titulo = html.unescape(re.sub(r"<[^>]+>", "", r.get("name_with_parent") or ""))
            notas.append(Nota(urljoin("https://www.gob.pe", ruta[1]), titulo, leer_fecha(r["publication"])))
    return notas


def leer_ransomware_live(cuerpo: bytes) -> list[Nota]:
    return [Nota(None, r["post_title"], leer_fecha(r.get("discovered"))) for r in json.loads(cuerpo)]


LECTORES = {
    "rss": leer_rss,
    "sitemap": leer_sitemap,
    ("html", "www.gob.pe"): leer_listado_gob_pe,
    ("api", "www.gob.pe"): leer_busqueda_gob_pe,
    ("api", "api.ransomware.live"): leer_ransomware_live,
}


def lector(metodo: str, url: str):
    return LECTORES.get(metodo) or LECTORES[(metodo, urlsplit(url).hostname)]


# --- robots.txt (RFC 9309) -----------------------------------------------------


def _grupos(robots: str) -> dict[str, list[tuple[str, str]]]:
    grupos, agentes, en_reglas = defaultdict(list), [], True
    for linea in robots.splitlines():
        clave, sep, valor = linea.split("#")[0].partition(":")
        clave, valor = clave.strip().lower(), valor.strip()
        if not sep:
            continue
        if clave == "user-agent":
            agentes = [valor.lower()] if en_reglas else agentes + [valor.lower()]
            en_reglas = False
            grupos[valor.lower()]
        elif clave in ("allow", "disallow"):
            en_reglas = True
            for a in agentes:
                grupos[a].append((clave, valor))
        elif clave == "crawl-delay":
            for a in agentes:
                grupos[a].append((clave, valor))
    return grupos


def _reglas(robots: str, agente: str) -> list[tuple[str, str]]:
    grupos = _grupos(robots)
    return grupos.get(agente.split("/")[0].lower(), grupos.get("*", []))


def robots_permite(robots: str, url: str, agente: str = AGENTE) -> bool:
    partes = urlsplit(url)
    ruta = (partes.path or "/") + (f"?{partes.query}" if partes.query else "")
    mejor = (0, True)
    for clave, patron in _reglas(robots, agente):
        if clave == "crawl-delay":
            continue
        regex = re.escape(patron.removesuffix("$")).replace(r"\*", ".*") + ("$" if patron.endswith("$") else "")
        if patron and re.match(regex, ruta):
            mejor = max(mejor, (len(patron), clave == "allow"))
    return mejor[1]


def pausa_de(robots: str, agente: str = AGENTE) -> float:
    """Segundos entre pedidos: los que pida el sitio, con PAUSA como mínimo y PAUSA_MAX como tope."""
    pedidas = [float(v) for c, v in _reglas(robots, agente) if c == "crawl-delay" and re.fullmatch(r"\d+(\.\d+)?", v)]
    return min(max([PAUSA, *pedidas]), PAUSA_MAX)


def robots_rechaza_ia(robots: str) -> bool:
    return any(IA.search(a) and ("disallow", "/") in reglas for a, reglas in _grupos(robots).items())


# --- red -----------------------------------------------------------------------


def pedir(url: str) -> tuple[int, str, bytes]:
    pedido = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(pedido, timeout=25) as r:
            codigo, final, cuerpo = r.status, r.url, r.read(MAX_BYTES + 1)
            comprimido = r.headers.get("Content-Encoding") == "gzip"
    except urllib.error.HTTPError as e:
        return e.code, url, b""
    if len(cuerpo) > MAX_BYTES:
        raise ValueError("respuesta demasiado grande")
    return codigo, final, gzip.decompress(cuerpo) if comprimido else cuerpo


def leer_robots(host: str) -> str:
    codigo, _, cuerpo = pedir(f"https://{host}/robots.txt")
    if codigo >= 500:
        raise ValueError(f"robots.txt responde {codigo}")
    return cuerpo.decode("utf-8", "replace") if codigo < 400 else ""


def evaluar(f: dict, robots: str, codigo: int, final: str, cuerpo: bytes, ahora: datetime) -> tuple[list[str], str]:
    """Problemas encontrados y un resumen de lo leído."""
    r = f["recoleccion"]
    if codigo != 200:
        return [f"responde {codigo}"], ""
    if not _dominio_de(final, f["dominios"]):
        return [f"redirige a {urlsplit(final).hostname}"], ""
    try:
        notas = lector(r["metodo"], r["endpoint"])(cuerpo)
    except (ValueError, KeyError, TypeError, ET.ParseError) as e:
        return [f"no se pudo leer: {e}"], ""
    fechas = sorted(n.fecha for n in notas if n.fecha)
    if not fechas:
        return [f"{len(notas)} notas, ninguna con fecha"], ""
    problemas = []
    if any(not n.titulo for n in notas):
        problemas.append("hay notas sin título")
    if any(n.url is not None and not _dominio_de(n.url, f["dominios"]) for n in notas):
        problemas.append("hay notas de otro dominio")
    if (ahora - fechas[-1]).days > DIAS_MAX:
        problemas.append(f"sin notas desde {fechas[-1]:%Y-%m-%d}")
    if robots_rechaza_ia(robots) != (r["ia"] == "rechaza"):
        problemas.append("el campo «ia» no coincide con robots.txt")
    horas = (fechas[-1] - fechas[0]).total_seconds() / 3600
    return problemas, f"{len(notas):4} notas, última {fechas[-1].astimezone(LIMA):%Y-%m-%d}, cubren {horas:.0f} h"


def comprobar_sitio(host: str, fuentes: list[dict]) -> list[tuple[str, list[str], str]]:
    salida, robots = [], None
    for f in fuentes:
        url = f["recoleccion"]["endpoint"]
        try:
            if robots is None:
                robots = leer_robots(host)
            if not robots_permite(robots, url):
                salida.append((f["slug"], ["robots.txt no permite el endpoint"], ""))
                continue
            time.sleep(pausa_de(robots))
            salida.append((f["slug"], *evaluar(f, robots, *pedir(url), datetime.now(timezone.utc))))
        except (OSError, ValueError) as e:
            salida.append((f["slug"], [f"sin respuesta: {e}"], ""))
    return salida


def main() -> int:
    pedidas = set(sys.argv[1:])
    sitios = defaultdict(list)
    for ruta in sorted((RAIZ / "data" / "fuentes").glob("*.yaml")):
        f = yaml.load(ruta.read_text("utf-8"), Loader=Cargador)
        if "endpoint" in f.get("recoleccion", {}) and (not pedidas or f["slug"] in pedidas):
            sitios[urlsplit(f["recoleccion"]["endpoint"]).hostname].append(f)
    with ThreadPoolExecutor(16) as hilos:
        filas = sorted(x for s in hilos.map(lambda i: comprobar_sitio(*i), sitios.items()) for x in s)
    for slug, problemas, resumen in filas:
        print(f"{'FALLA' if problemas else 'ok   '} {slug:18} {'; '.join([*problemas, resumen]).strip('; ')}")
    fallas = sum(bool(p) for _, p, _ in filas)
    print(f"\n{len(filas)} fuentes automáticas, {fallas} con fallas")
    return 1 if fallas or not filas else 0


if __name__ == "__main__":
    sys.exit(main())

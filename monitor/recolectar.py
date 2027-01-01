#!/usr/bin/env python3
"""Recolector: lee las fuentes automáticas de data/fuentes/ y anota en SQLite las notas que no conocía.

Uso: python monitor/recolectar.py [--base RUTA] [--minutos N] [slug ...]
Guarda URL, título, fecha y hash; nunca el texto. Repetirlo no duplica nada. Las reglas están en docs/fuentes.md.
Sale con 1 si fallaron todas las fuentes o si alguna acaba de cumplir FALLAS_PARA_AVISAR fallas seguidas.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import os
import re
import sqlite3
import sys
import time
import unicodedata
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import yaml

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import comprobar_fuentes as cf  # noqa: E402
from validar import Cargador, _dominio_de  # noqa: E402

BASE = RAIZ / "monitor" / "estado" / "monitor.sqlite"
MINUTOS_ENTRE_LECTURAS = 10  # una segunda corrida inmediata no vuelve a pedir nada
FALLAS_PARA_AVISAR = 12  # cerca de un día, con una lectura cada 2 horas
DIAS_LECTURAS = 90
DIAS_REPETIDA = 3
PALABRAS_MIN = 4  # «Comunicado» se repite sin ser la misma nota
TITULO_MAX = 500
RASTREO = re.compile(r"(utm|pk|mtm|at)_\w+|fbclid|gclid|igshid|mc_cid|mc_eid", re.I)
ID_GOB_PE = re.compile(r"(/institucion/[\w-]+/[\w-]+/\d+)(-[^/]*)?")

# Un cambio de esquema se agrega al final; abrir() aplica los que falten.
ESQUEMAS = ["""
CREATE TABLE notas (
    id       INTEGER PRIMARY KEY,
    clave    TEXT NOT NULL UNIQUE,            -- identidad de la nota; ver clave_de()
    fuente   TEXT NOT NULL,                   -- slug en data/fuentes/
    url      TEXT,                            -- NULL si la fuente es de atacantes
    titulo   TEXT NOT NULL,
    fecha    TEXT,                            -- publicación, en UTC; NULL si la fuente no la da
    hash     TEXT NOT NULL,                   -- sha256 del título normalizado
    repite_a INTEGER REFERENCES notas(id),    -- otra nota con el mismo título en fechas cercanas
    ia       TEXT NOT NULL CHECK (ia IN ('sin_restriccion', 'rechaza')),
    vista    TEXT NOT NULL,                   -- primera vez que se leyó, en UTC
    cambiada TEXT                             -- último título nunca visto antes, en UTC
);
CREATE INDEX notas_hash ON notas(hash);
CREATE INDEX notas_vista ON notas(vista);
CREATE TABLE titulos_previos (                -- El Comercio alterna dos versiones de su feed con títulos distintos
    nota INTEGER NOT NULL REFERENCES notas(id),
    hash TEXT NOT NULL,
    PRIMARY KEY (nota, hash)
) WITHOUT ROWID;
CREATE TABLE lecturas (
    id          INTEGER PRIMARY KEY,
    fuente      TEXT NOT NULL,
    inicio      TEXT NOT NULL,
    ok          INTEGER NOT NULL,
    leidas      INTEGER NOT NULL DEFAULT 0,
    nuevas      INTEGER NOT NULL DEFAULT 0,
    cambiadas   INTEGER NOT NULL DEFAULT 0,
    descartadas INTEGER NOT NULL DEFAULT 0,
    detalle     TEXT NOT NULL DEFAULT ''
);
CREATE INDEX lecturas_fuente ON lecturas(fuente, id);
""", """
CREATE TABLE filtros (                        -- veredicto de monitor/filtrar.py
    nota      INTEGER PRIMARY KEY REFERENCES notas(id),
    hash      TEXT NOT NULL,                  -- título que se juzgó
    resultado TEXT NOT NULL CHECK (resultado IN ('no', 'candidata', 'si', 'duda', 'persona', 'pista')),
    clase     TEXT,                           -- la que eligió el modelo
    motivo    TEXT NOT NULL,
    por       TEXT NOT NULL,                  -- versión de las palabras clave o modelo
    filtrada  TEXT NOT NULL                   -- en UTC
);
CREATE INDEX filtros_resultado ON filtros(resultado);
CREATE INDEX filtros_hash ON filtros(hash);
""", """
CREATE TABLE extracciones (                   -- lo que sacó monitor/extraer.py; el texto de la nota no se guarda
    nota     INTEGER PRIMARY KEY REFERENCES notas(id),
    estado   TEXT NOT NULL CHECK (estado IN ('lista', 'revisar', 'sin_caso', 'pendiente', 'fallida')),
    datos    TEXT,                            -- casos con sus citas, en JSON
    detalle  TEXT NOT NULL DEFAULT '',        -- por qué no está lista
    intentos INTEGER NOT NULL DEFAULT 1,
    por      TEXT NOT NULL,                   -- modelo
    extraida TEXT NOT NULL                    -- último intento, en UTC
);
CREATE INDEX extracciones_estado ON extracciones(estado);
""", """
CREATE TABLE casos (                          -- lo que decidió monitor/agrupar.py; se recalcula en cada corrida
    nota      INTEGER NOT NULL REFERENCES notas(id),
    orden     INTEGER NOT NULL,               -- posición del caso en extracciones.datos
    entidad   TEXT,                           -- slug, del registro o propuesto
    propuesta TEXT,                           -- entidad nueva por completar, en JSON
    decision  TEXT NOT NULL CHECK (decision IN ('nuevo', 'novedad', 'duplicado', 'revisar')),
    brecha    TEXT,                           -- ficha del registro o identificador provisional del grupo
    aporta    TEXT NOT NULL,                  -- lo que la nota agrega al caso, en JSON
    motivo    TEXT NOT NULL,
    PRIMARY KEY (nota, orden)
) WITHOUT ROWID;
"""]


@dataclass(frozen=True)
class Fila:
    clave: str
    url: str | None
    titulo: str
    fecha: str | None
    hash: str


@dataclass
class Lectura:
    fuente: str
    inicio: datetime
    error: str = ""
    ia: str = "sin_restriccion"
    filas: list[Fila] = field(default_factory=list)
    descartadas: int = 0
    avisos: list[str] = field(default_factory=list)


# --- identidad de una nota -----------------------------------------------------


def limpiar_url(url: str) -> str:
    """La misma dirección sin parámetros de rastreo ni fragmento."""
    p = urlsplit(url.strip())
    consulta = urlencode([(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if not RASTREO.fullmatch(k)])
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path or "/", consulta, ""))


def clave_de(url: str) -> str:
    """Iguala las variantes de una dirección limpia: http o https, con o sin www, con o sin barra final."""
    p = urlsplit(url)
    host, ruta = p.netloc.removeprefix("www."), p.path.rstrip("/")
    if host == "gob.pe" and (m := ID_GOB_PE.fullmatch(ruta)):
        ruta = m[1]  # el número identifica a la nota; el texto que sigue puede cambiar
    return host + ruta + (f"?{p.query}" if p.query else "")


def limpiar_titulo(titulo: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html.unescape(titulo)).split())[:TITULO_MAX]


def normalizar(titulo: str) -> str:
    sin_tildes = "".join(c for c in unicodedata.normalize("NFKD", titulo.casefold()) if not unicodedata.combining(c))
    return " ".join(re.findall(r"\w+", sin_tildes))


def en_utc(fecha: datetime) -> str:
    return fecha.astimezone(timezone.utc).isoformat(timespec="seconds")


def preparar(f: dict, nota: cf.Nota) -> Fila | None:
    """Lo que se guarda de una nota, o None si no sirve: sin título, sin dirección o de otro dominio."""
    atacante = f["tipo"] == "atacante"
    titulo = limpiar_titulo(nota.titulo)
    if atacante:  # solo nombre y fecha
        titulo = " ".join(re.sub(r"\S*\.onion\S*", "", titulo).split())
    normal = normalizar(titulo)
    if not normal:
        return None
    huella = hashlib.sha256(normal.encode()).hexdigest()
    fecha = en_utc(nota.fecha) if nota.fecha else None
    if atacante:
        return Fila(f"{f['slug']}:{(fecha or '')[:10]}:{huella}", None, titulo, fecha, huella)
    if not re.match(r"https?://", nota.url or "", re.I) or not _dominio_de(nota.url, f["dominios"]):
        return None
    url = limpiar_url(nota.url)
    return Fila(clave_de(url), url, titulo, fecha, huella)


# --- lectura -------------------------------------------------------------------


def leer_fuente(f: dict, robots: str) -> Lectura:
    r, lectura = f["recoleccion"], Lectura(f["slug"], datetime.now(timezone.utc))
    rechaza = cf.robots_rechaza_ia(robots)
    lectura.ia = "rechaza" if rechaza or r["ia"] == "rechaza" else "sin_restriccion"
    if rechaza != (r["ia"] == "rechaza"):
        lectura.avisos.append("el campo «ia» no coincide con robots.txt")
    if not cf.robots_permite(robots, r["endpoint"]):
        lectura.error = "robots.txt no permite el endpoint"
        return lectura
    time.sleep(cf.pausa_de(robots))
    codigo, final, cuerpo = cf.pedir(r["endpoint"])
    if codigo != 200:
        lectura.error = f"responde {codigo}"
    elif not _dominio_de(final, f["dominios"]):
        lectura.error = f"redirige a {urlsplit(final).hostname}"
    else:
        notas = cf.lector(r["metodo"], r["endpoint"])(cuerpo)
        filas = [preparar(f, n) for n in notas]
        lectura.filas = list({x.clave: x for x in reversed(filas) if x}.values())[::-1]  # queda la primera
        lectura.descartadas = filas.count(None)
        fechas = [x.fecha for x in lectura.filas if x.fecha]
        if not lectura.filas:
            lectura.error = f"{len(notas)} notas, ninguna utilizable"
        elif fechas and max(fechas) < en_utc(lectura.inicio - timedelta(days=cf.DIAS_MAX)):
            lectura.avisos.append(f"sin notas desde {max(fechas)[:10]}")
    return lectura


def leer_sitio(host: str, fuentes: list[dict]) -> list[Lectura]:
    """Lee una tras otra las fuentes de un mismo sitio. Ninguna falla sale de aquí."""
    def falla(f: dict, e: Exception) -> Lectura:
        return Lectura(f["slug"], datetime.now(timezone.utc), " ".join(f"{type(e).__name__}: {e}".split())[:200])

    try:
        robots = cf.leer_robots(host)
    except Exception as e:  # sin robots.txt legible no se lee nada del sitio
        return [falla(f, e) for f in fuentes]
    salida = []
    for f in fuentes:
        try:
            salida.append(leer_fuente(f, robots))
        except Exception as e:  # una respuesta rara no debe detener la corrida
            salida.append(falla(f, e))
    return salida


# --- base ----------------------------------------------------------------------


def abrir(ruta: Path) -> sqlite3.Connection:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ruta)
    version = con.execute("PRAGMA user_version").fetchone()[0]
    if version == 0:
        print("Base nueva: todo lo leído contará como nuevo.")
    elif version > len(ESQUEMAS):
        raise SystemExit(f"{ruta}: esquema {version}, se esperaba {len(ESQUEMAS)} o menos")
    for n, esquema in enumerate(ESQUEMAS[version:], version + 1):
        con.executescript(f"BEGIN; {esquema} PRAGMA user_version = {n}; COMMIT;")
    return con


def original_de(con: sqlite3.Connection, x: Fila, ahora: str, antes_de: int | None = None) -> int | None:
    """La primera nota con el mismo título en fechas cercanas."""
    if len(normalizar(x.titulo).split()) < PALABRAS_MIN:
        return None
    return con.execute(
        "SELECT min(id) FROM notas WHERE hash = ? AND repite_a IS NULL AND (? IS NULL OR id < ?)"
        " AND abs(julianday(coalesce(fecha, vista)) - julianday(?)) <= ?",
        (x.hash, antes_de, antes_de, x.fecha or ahora, DIAS_REPETIDA)).fetchone()[0]


def guardar(con: sqlite3.Connection, lectura: Lectura) -> tuple[int, int]:
    """Anota una lectura completa o nada. Devuelve cuántas notas son nuevas y cuántas cambiaron de título."""
    ahora, nuevas, cambiadas = en_utc(lectura.inicio), 0, 0
    with con:
        habia = con.execute("SELECT 1 FROM notas WHERE fuente = ? LIMIT 1", (lectura.fuente,)).fetchone()
        for x in lectura.filas:
            previa = con.execute("SELECT id, hash FROM notas WHERE clave = ?", (x.clave,)).fetchone()
            if previa is None:
                con.execute(
                    "INSERT INTO notas (clave, fuente, url, titulo, fecha, hash, repite_a, ia, vista)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (x.clave, lectura.fuente, x.url, x.titulo, x.fecha, x.hash,
                     original_de(con, x, ahora), lectura.ia, ahora))
                nuevas += 1
            elif previa[1] != x.hash and not con.execute(
                    "SELECT 1 FROM titulos_previos WHERE nota = ? AND hash = ?", (previa[0], x.hash)).fetchone():
                con.execute("INSERT INTO titulos_previos (nota, hash) VALUES (?, ?)", previa)
                con.execute("UPDATE notas SET titulo = ?, hash = ?, repite_a = ?, cambiada = ? WHERE id = ?",
                            (x.titulo, x.hash, original_de(con, x, ahora, previa[0]), ahora, previa[0]))
                cambiadas += 1
        if lectura.ia == "rechaza":  # si el sitio cambió de postura, vale también para lo ya guardado
            con.execute("UPDATE notas SET ia = 'rechaza' WHERE fuente = ? AND ia <> 'rechaza'", (lectura.fuente,))
        if habia and nuevas > 1 and nuevas == len(lectura.filas):
            lectura.avisos.append("ninguna nota conocida: pudieron perderse notas entre lecturas")
        con.execute(
            "INSERT INTO lecturas (fuente, inicio, ok, leidas, nuevas, cambiadas, descartadas, detalle)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (lectura.fuente, ahora, not lectura.error, len(lectura.filas), nuevas, cambiadas,
             lectura.descartadas, "; ".join(filter(None, [lectura.error, *lectura.avisos]))))
    return nuevas, cambiadas


def fallas_seguidas(con: sqlite3.Connection, fuente: str) -> int:
    return con.execute(
        "SELECT count(*) FROM lecturas WHERE fuente = :f AND id >"
        " coalesce((SELECT max(id) FROM lecturas WHERE fuente = :f AND ok), 0)", {"f": fuente}).fetchone()[0]


def recien_leidas(con: sqlite3.Connection, ahora: datetime, minutos: int) -> set[str]:
    limite = en_utc(ahora - timedelta(minutes=minutos))
    return {f for (f,) in con.execute("SELECT DISTINCT fuente FROM lecturas WHERE inicio > ?", (limite,))}


# --- corrida -------------------------------------------------------------------


def cargar_fuentes() -> list[dict]:
    fichas = [yaml.load(p.read_text("utf-8"), Loader=Cargador) for p in sorted((RAIZ / "data" / "fuentes").glob("*.yaml"))]
    return [f for f in fichas if "endpoint" in f.get("recoleccion", {})]


def recolectar(con: sqlite3.Connection, fuentes: list[dict], minutos: int | None = None) -> int:
    ahora = datetime.now(timezone.utc)
    omitidas = recien_leidas(con, ahora, MINUTOS_ENTRE_LECTURAS if minutos is None else minutos) & {f["slug"] for f in fuentes}
    sitios = defaultdict(list)
    for f in fuentes:
        if f["slug"] not in omitidas:
            sitios[urlsplit(f["recoleccion"]["endpoint"]).hostname].append(f)
    leidas = fallas = total = 0
    avisar = []
    with ThreadPoolExecutor(16) as hilos:
        for tarea in as_completed([hilos.submit(leer_sitio, *s) for s in sitios.items()]):
            for lectura in tarea.result():
                nuevas, cambiadas = guardar(con, lectura)
                leidas, fallas, total = leidas + 1, fallas + bool(lectura.error), total + nuevas
                cuenta = f"{len(lectura.filas):4} leídas, {nuevas:4} nuevas, {cambiadas:3} con otro título"
                if lectura.descartadas:
                    cuenta += f", {lectura.descartadas} descartadas"
                print(f"{'FALLA' if lectura.error else 'ok   '} {lectura.fuente:18} "
                      + "; ".join([lectura.error or cuenta, *lectura.avisos]))
                if lectura.error and fallas_seguidas(con, lectura.fuente) == FALLAS_PARA_AVISAR:
                    avisar.append(lectura.fuente)
    with con:
        con.execute("DELETE FROM lecturas WHERE inicio < ?", (en_utc(ahora - timedelta(days=DIAS_LECTURAS)),))
    print(f"\n{leidas} fuentes leídas, {fallas} con fallas, {len(omitidas)} omitidas por lectura reciente; {total} notas nuevas")
    if ruta := os.environ.get("GITHUB_OUTPUT"):  # el flujo no guarda la base si no se leyó nada
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(f"leidas={leidas}\n")
    if avisar:
        print(f"{FALLAS_PARA_AVISAR} fallas seguidas: {', '.join(sorted(avisar))}. Revisar la ficha o pasarla a manual.")
    return 1 if avisar or (leidas and fallas == leidas) else 0


def main() -> int:
    args = argparse.ArgumentParser(description="Lee las fuentes y anota las notas nuevas.")
    args.add_argument("slug", nargs="*", help="solo estas fuentes; por defecto, todas")
    args.add_argument("--base", type=Path, default=BASE)
    args.add_argument("--minutos", type=int, help="no volver a leer una fuente leída hace menos de estos minutos")
    a = args.parse_args()
    fuentes = cargar_fuentes()
    if desconocidas := set(a.slug) - {f["slug"] for f in fuentes}:
        args.error(f"no son fuentes automáticas: {', '.join(sorted(desconocidas))}")
    con = abrir(a.base)
    try:
        return recolectar(con, [f for f in fuentes if not a.slug or f["slug"] in a.slug], a.minutos)
    finally:
        con.close()


if __name__ == "__main__":
    sys.exit(main())

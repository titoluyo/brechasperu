#!/usr/bin/env python3
"""Une los borradores del extractor con las entidades y fichas del registro. Ver docs/agrupacion.md.

Uso: python monitor/agrupar.py [--base RUTA]
Son reglas, sin modelo ni costo. Se recalcula todo en cada corrida: si el registro cambió, las decisiones también.
Lo que no está claro queda en «revisar» con el motivo: unir dos incidentes distintos es peor que preguntar.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sqlite3
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import yaml

import extraer as ex
import recolectar as rc

CERCA = 10  # días: dos incidentes de una entidad en menos tiempo son raros
MEDIO = 45
LEJOS = 365
PARECIDO, MUY_PARECIDO = 0.18, 0.35
CIFRA_MIN = 1000  # «296 docentes» puede coincidir por azar
CONFIRMAN = {"confirmado_entidad", "confirmado_autoridad", "desmentido"}

# Palabras que acompañan a un nombre sin cambiar de quién se habla.
RELLENO = set("de del la el los las y en peru sa sac saa srl eirl".split())
DESCRIPCION = set("aseguradora empresa compania banco entidad bancaria financiera cadena farmacia farmacias operadora operador "
                  "proveedor internet tienda tiendas marca grupo institucion ministerio universidad colegio".split())
SIN_NOMBRE = re.compile(r"^(?:no (?:se )?(?:identificad|especific|precis|indica|menciona)|sin |desconocid|divers[oa]s|vari[oa]s|multiples|"
                        r"entidad(?:es)? (?:publicas?|del estado|peruanas?)|instituciones|organizacion(?:es)? |empresas? peruanas?|estado peruano$|peru$|gobierno(?: peruano| del peru)?$)")
SANCION = re.compile(r"\b(?:multa|multad|multo|sancion|infraccion)")


def palabras(t: str) -> list[str]:
    t = re.sub(r"(?<=\b\w)\.", "", t)  # «S.A.A.» es una palabra
    t = re.sub(r"[^a-z0-9]+", " ", rc.normalizar(t))
    t = re.sub(r"\bmunicipalidad (?:distrital|provincial|metropolitana)\b", "municipalidad", t)  # la prensa suele omitirlo
    return [p for p in t.split() if p not in RELLENO]


# --- entidades -----------------------------------------------------------------


@dataclass
class Resolutor:
    """Encuentra la entidad del registro que corresponde a un nombre escrito en una nota."""

    nombres: dict[tuple[str, ...], str] = field(default_factory=dict)

    def agregar(self, slug: str, *nombres: str) -> None:
        for n in nombres:
            if p := tuple(palabras(n)):
                self.nombres.setdefault(p, slug)

    def resolver(self, nombre: str) -> tuple[str | None, bool]:
        """Slug y si es seguro. (None, True) es una entidad que no está; (slug, False), una que se parece."""
        partes = [nombre, *re.split(r"[(),/]| - ", nombre)]  # «Ministerio del Interior (Mininter)»
        exactas = {self.nombres[p] for p in map(tuple, map(palabras, partes)) if p in self.nombres}
        if len(exactas) == 1:
            return exactas.pop(), True
        if exactas:  # nombra a dos entidades conocidas
            return sorted(exactas)[0], False
        p = palabras(nombre)
        parecidas = {}
        for n, slug in self.nombres.items():
            for i in range(len(p) - len(n) + 1):
                if tuple(p[i:i + len(n)]) == n:
                    resto = set(p[:i] + p[i + len(n):])
                    parecidas[slug] = parecidas.get(slug, False) or resto <= DESCRIPCION
        seguras = [s for s, ok in parecidas.items() if ok]
        if len(seguras) == 1 and len(parecidas) == 1:
            return seguras[0], True  # «la aseguradora Interseguro»
        # «Hospital del Minsa» contiene a Minsa y no es Minsa.
        return (sorted(parecidas)[0], False) if parecidas else (None, True)


def proponer(nombre: str) -> dict:
    """Borrador de una entidad nueva. Lo que no se deduce del nombre queda por completar."""
    sigla = re.search(r"\(([A-ZÁÉÍÓÚÑ][\w.]{1,11})\)", nombre)
    limpio = " ".join(re.sub(r"\([^)]*\)", " ", nombre).split()) or nombre
    e = {"slug": ex.slug(sigla[1] if sigla else limpio), "nombre": limpio, "tipo": None, "sector": None}
    if sigla:
        e["alias"] = [sigla[1]]
    for patron, tipo, sector, nivel in (
            (r"^ministerio\b", "publica", "gobierno", "nacional"),
            (r"^municipalidad\b", "publica", "gobierno", "local"),
            (r"^gobierno regional\b", "publica", "gobierno", "regional"),
            (r"^(superintendencia|presidencia|congreso)\b", "publica", "gobierno", None),
            (r"^(hospital|clinica|essalud|diresa)\b", None, "salud", None),
            (r"^(poder judicial|corte|fiscalia|ministerio publico)\b", "publica", "justicia", "autonomo"),
            (r"^(universidad|colegio|instituto|ugel)\b", None, "educacion", None),
            (r"^(banco|caja|cooperativa|financiera)\b", None, "banca", None),
            (r"^(ejercito|marina|fuerza aerea|comando conjunto)\b", "publica", "seguridad_defensa", "nacional")):
        if re.search(patron, rc.normalizar(nombre)):
            e["tipo"], e["sector"] = tipo, sector  # «ministerio publico» cae después en justicia
            if tipo == "publica":
                e["nivel_gobierno"] = nivel  # obligatorio en las públicas
    return e


# --- incidentes ----------------------------------------------------------------


@dataclass
class Huella:
    """Lo que permite reconocer un incidente en otra nota."""

    id: str
    entidad: str
    publicacion: str
    incidente: str | None
    dias: set[str]  # fechas de los hechos, con día
    notas: dict[str, str]  # url -> fecha
    textos: list[str]
    tipos: set[str]
    cifras: set[int]
    estado: str
    fechas: set[str]
    respuesta: dict[str, str]
    relacionadas: set[str]

    def unir(self, o: Huella) -> None:
        for k in ("dias", "notas", "tipos", "cifras", "fechas", "respuesta"):
            getattr(self, k).update(getattr(o, k))
        self.textos += o.textos
        self.incidente = self.incidente or o.incidente
        if self.estado not in CONFIRMAN:
            self.estado = o.estado


def huella(b: dict) -> Huella:
    f = b["fechas"]
    return Huella(
        id=b["id"], entidad=b["entidad"], publicacion=f["publicacion"], incidente=f.get("incidente"),
        dias={h["fecha"] for h in b["cronologia"] if len(h["fecha"]) == 10},
        notas={x["url"]: x["fecha"] for x in b["fuentes"]},
        textos=[t for x in b["fuentes"] for t in (x["titulo"], *(c["texto"] for c in x["citas"]))],
        tipos={d["tipo"] for d in b["datos_expuestos"]}, cifras={a["cifra"] for a in b["afectados"]},
        estado=b["verificacion"]["estado"], fechas={k for k, v in f.items() if v and k != "publicacion"},
        respuesta={k: v["valor"] for k, v in b.get("respuesta_entidad", {}).items()},
        relacionadas={r["entidad"] for r in b.get("entidades_relacionadas", [])})


class Parecido:
    """De 0 a 1. Pesan más las palabras que aparecen en pocos casos: «Guacamaya» dice más que «filtración»."""

    def __init__(self, huellas: list[Huella], ignorar: dict[str, set[str]]):
        self.ignorar = ignorar  # los nombres de la entidad están en todos sus casos
        self.casos = len(huellas)
        self.veces = Counter(p for h in huellas for p in self.terminos(h))

    def terminos(self, h: Huella) -> set[str]:
        return {p for t in h.textos for p in palabras(t) if len(p) > 3 or p.isdigit()} - self.ignorar.get(h.entidad, set())

    def __call__(self, a: Huella, b: Huella) -> float:
        def peso(ps: set[str]) -> float:
            return sum(math.log((self.casos + 2) / (self.veces[p] + 1)) for p in ps)

        x, y = self.terminos(a), self.terminos(b)
        if len(x & y) < 3:  # con textos cortos, una palabra en común no dice nada
            return 0.0
        menor = min(peso(x), peso(y))
        return peso(x & y) / menor if menor > 0 else 0.0


def dias_entre(a: str, b: str) -> int:
    return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)


def mismo_periodo(a: str | None, b: str | None) -> bool:
    """Si dos fechas coinciden hasta donde ambas dicen, y dicen al menos el mes."""
    return bool(a and b) and min(len(a), len(b)) >= 7 and a[:min(len(a), len(b))] == b[:min(len(a), len(b))]


def comparar(c: Huella, h: Huella, parecido: Parecido) -> tuple[str, int, float, str]:
    """(mismo | quizas | otro, días de distancia, parecido, motivo)."""
    # Una nota tardía sobre un caso viejo no acerca ese caso a lo que pasó después.
    propias = {h.publicacion, *(f for f in h.notas.values() if dias_entre(f, h.publicacion) <= MEDIO)}
    nota = min(c.notas.values())
    dist = min(dias_entre(nota, f) for f in propias)
    p = parecido(c, h)
    dia = (c.dias - {nota}) & (h.dias | {h.publicacion})
    cifra = {x for x in c.cifras & h.cifras if x >= CIFRA_MIN}
    senales = [s for s, si in ((f"comparten el {min(dia, default='')}", dia), (f"comparten la cifra {min(cifra, default=0)}", cifra),
                               ("coincide la fecha del incidente", mismo_periodo(c.incidente, h.incidente or h.publicacion)),
                               (f"parecido {p:.2f}", p >= PARECIDO)) if si]
    motivo = f"{dist} días; " + (", ".join(senales) or "sin más coincidencias")
    if dist <= CERCA or (dist <= MEDIO and senales) or p >= MUY_PARECIDO and dist <= LEJOS:
        return "mismo", dist, p, motivo
    firmes = [s for s in senales if not s.startswith("parecido")]
    if dist <= MEDIO or firmes or (p >= PARECIDO and dist <= LEJOS) or p >= MUY_PARECIDO:
        return "quizas", dist, p, motivo
    return "otro", dist, p, motivo


def aporta(c: Huella, h: Huella) -> list[str]:
    """Qué dice la nota que el caso no tenía."""
    nuevo = [f"dato {t}" for t in sorted(c.tipos - h.tipos)] + [f"cifra {x}" for x in sorted(c.cifras - h.cifras)]
    if c.estado in CONFIRMAN and c.estado != h.estado:
        nuevo.append(f"estado {c.estado}")
    nuevo += [f"fecha {f}" for f in sorted(c.fechas - h.fechas)]
    return nuevo + [f"respuesta {k}: {v}" for k, v in sorted(c.respuesta.items()) if h.respuesta.get(k) != v]


@dataclass
class Decision:
    decision: str  # nuevo, novedad, duplicado o revisar
    brecha: str | None  # la ficha del registro, o el identificador provisional del grupo
    motivo: str
    aporta: list[str] = field(default_factory=list)


def decidir(c: Huella, casos: list[Huella], parecido: Parecido) -> Decision:
    propios = [h for h in casos if h.entidad == c.entidad]
    url = next(iter(c.notas))
    for h in propios:
        if url in h.notas:
            return Decision("duplicado", h.id, "el caso ya cita esta nota")
    vistos = [(h, *comparar(c, h, parecido)) for h in propios]
    mismos = sorted((x for x in vistos if x[1] == "mismo"), key=lambda x: (x[2] > CERCA, -x[3], x[2]))
    quizas = sorted((x for x in vistos if x[1] == "quizas"), key=lambda x: (x[2], -x[3]))
    if len(mismos) > 1 and mismos[1][2] <= CERCA:
        return Decision("revisar", mismos[0][0].id, f"también puede ser {mismos[1][0].id}: {mismos[1][4]}")
    if mismos:
        h, _, _, _, motivo = mismos[0]
        nuevo = aporta(c, h)
        return Decision("novedad" if nuevo else "duplicado", h.id, motivo, nuevo)
    if quizas:
        h, _, _, _, motivo = quizas[0]
        return Decision("revisar", h.id, f"puede ser este caso o uno nuevo: {motivo}", aporta(c, h))
    previos = [h for h in propios if h.publicacion <= min(c.notas.values())]
    if previos and any(SANCION.search(rc.normalizar(t)) for t in c.textos):
        h = max(previos, key=lambda h: h.publicacion)
        return Decision("revisar", h.id, "habla de una sanción, que suele llegar meses después del incidente", aporta(c, h))
    for h in casos:  # Reniec como dueña de la base que se consultó desde otra entidad
        if c.entidad in h.relacionadas and min(dias_entre(f, h.publicacion) for f in c.notas.values()) <= CERCA:
            return Decision("revisar", h.id, "la entidad figura como relacionada en este caso")
    return Decision("nuevo", c.id, "ningún caso de la entidad coincide" if propios else "la entidad no tenía casos")


# --- corrida -------------------------------------------------------------------


def cargar(carpeta: str) -> list[dict]:
    return [yaml.load(p.read_text("utf-8"), Loader=rc.Cargador) for p in sorted((rc.RAIZ / "data" / carpeta).glob("*.yaml"))]


def nombres_de(e: dict) -> list[str]:
    return [e["nombre"], *(e.get("alias") or [])]


def agrupar(borradores: list[tuple[int, int, str, dict]], entidades: list[dict], brechas: list[dict]) -> list[dict]:
    """borradores: (nota, orden, nombre de la entidad, ficha), en el orden en que se descubrieron."""
    resolutor, casos = Resolutor(), [huella(b) for b in brechas if b["estado_editorial"] != "retirado"]
    retirados = {f["url"]: b["id"] for b in brechas if b["estado_editorial"] == "retirado" for f in b["fuentes"]}
    ignorar = {e["slug"]: {p for n in nombres_de(e) for p in palabras(n)} for e in entidades}
    for e in entidades:
        resolutor.agregar(e["slug"], *nombres_de(e))
    parecido = Parecido(casos, ignorar)
    salida = []
    for nota, orden, nombre, ficha in borradores:
        slug, seguro = resolutor.resolver(nombre)
        fila = {"nota": nota, "orden": orden, "nombre": nombre, "entidad": slug, "segura": seguro, "propuesta": None}
        salida.append(fila)
        if SIN_NOMBRE.search(rc.normalizar(nombre)) or not palabras(nombre):
            fila["decision"] = Decision("revisar", None, "la nota no dice de qué entidad salieron los datos")
            continue
        if slug is None:
            fila["propuesta"] = proponer(nombre)
            slug = fila["propuesta"]["slug"]
            if slug in ignorar:  # una sigla que ya usa otra entidad
                fila["decision"] = Decision("revisar", None, f"el nombre no coincide con la entidad {slug}, pero la sigla sí")
                continue
            resolutor.agregar(slug, *nombres_de(fila["propuesta"]), nombre)
            ignorar[slug] = {p for p in palabras(nombre)}
            fila["entidad"] = slug
        c = huella({**ficha, "entidad": slug, "id": f"{slug}-{ficha['fechas']['publicacion']}"})
        url = next(iter(c.notas))
        if url in retirados:
            fila["decision"] = Decision("revisar", retirados[url], "la nota es de un caso retirado")
            continue
        d = fila["decision"] = decidir(c, casos, parecido)
        if not seguro:
            fila["decision"] = Decision("revisar", d.brecha if d.decision != "nuevo" else None,
                                        f"«{nombre}» se parece a la entidad {slug}, pero puede ser otra", d.aporta)
        elif d.decision == "nuevo":
            while any(h.id == c.id for h in casos):  # dos casos con la misma entidad y fecha de publicación
                c.id += "-b"
            d.brecha = c.id
            casos.append(c)
        elif d.decision in ("novedad", "duplicado"):
            next(h for h in casos if h.id == d.brecha).unir(c)
    return salida


def clave(ficha: dict, orden: int) -> str:
    """Identifica un borrador en los PR. Una nota puede contar varios casos, y cada uno va aparte."""
    return ficha["fuentes"][0]["url"] + (f"#caso-{orden + 1}" if orden else "")


def leer(con: sqlite3.Connection, excluir: frozenset[str] | set[str] = frozenset()) -> list[tuple[int, int, str, dict]]:
    """excluir: claves de los borradores que ya se aceptaron en un PR."""
    return [(nota, i, c["entidad"], c["ficha"])
            for nota, datos in con.execute("SELECT nota, datos FROM extracciones WHERE datos IS NOT NULL ORDER BY nota")
            for i, c in enumerate(json.loads(datos)) if c["ficha"] and clave(c["ficha"], i) not in excluir]


def correr(con: sqlite3.Connection) -> int:
    brechas = cargar("brechas")
    filas = agrupar(leer(con), cargar("entidades"), brechas)
    with con:
        con.execute("DELETE FROM casos")
        con.executemany(
            "INSERT INTO casos (nota, orden, entidad, propuesta, decision, brecha, aporta, motivo) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [(f["nota"], f["orden"], f["entidad"], json.dumps(f["propuesta"], ensure_ascii=False) if f["propuesta"] else None,
              f["decision"].decision, f["decision"].brecha, json.dumps(f["decision"].aporta, ensure_ascii=False), f["decision"].motivo)
             for f in filas])
    registro = {b["id"] for b in brechas}
    for nota, decision, brecha, url in con.execute("SELECT c.nota, c.decision, c.brecha, n.url FROM casos c JOIN notas n ON n.id = c.nota"
                                                   " ORDER BY c.nota, c.orden"):
        # El registro de la corrida es público: solo nombra fichas que ya están en el repositorio.
        print(f"{decision:9} {brecha if brecha in registro else '-':40} {url}")
    print("Casos: " + (", ".join(f"{n} {d}" for d, n in sorted(Counter(f["decision"].decision for f in filas).items())) or "ninguno"))
    return 0


def main() -> int:
    args = argparse.ArgumentParser(description="Une los borradores con las entidades y fichas del registro.")
    args.add_argument("--base", type=Path, default=rc.BASE)
    con = rc.abrir(args.parse_args().base)
    try:
        return correr(con)
    finally:
        con.close()


if __name__ == "__main__":
    sys.exit(main())

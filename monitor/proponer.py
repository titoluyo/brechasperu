#!/usr/bin/env python3
"""Abre un pull request por cada caso que propone el monitor, con las citas a la vista. Ver docs/propuestas.md.

Uso: python monitor/proponer.py [--base RUTA] [--ensayo CARPETA]
Con --ensayo escribe los archivos y el texto de cada PR en una carpeta y no toca GitHub.
Fusionar acepta la propuesta; cerrar sin fusionar la rechaza, y esas notas no se vuelven a proponer.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

import agrupar as ag
import extraer as ex
import fichas as fi
import puntajes as pt
import recolectar as rc
import validar as va

ROBOT = "github-actions[bot]"
PREFIJO = "monitor/"
MAX_NUEVOS = 5  # por corrida
MAX_ABIERTOS = 10  # revisa una sola persona
MARCA = re.compile(r"<!-- monitor (\{.*?\}) -->")
CONFIRMA = {"comunicado_publico": "Comunicado público", "aviso_directo_afectados": "Aviso directo a los afectados", "detalle": "Detalle",
            "medidas": "Medidas", "seguimiento": "Seguimiento", "nego_y_luego_admitio": "Negó y luego admitió"}


@dataclass
class Propuesta:
    """Un caso nuevo, o novedades para una ficha del registro."""

    notas: list[dict]  # filas de agrupar(), con su borrador en «ficha»
    ficha: str | None = None  # la del registro, si es una novedad
    dudas: list[str] = field(default_factory=list)

    @property
    def claves(self) -> list[str]:
        return [n["clave"] for n in self.notas]


@dataclass
class Paquete:
    """Lo que va en el PR."""

    titulo: str
    cuerpo: str
    archivos: dict[str, str]
    claves: list[str]
    rama: str
    valido: bool


# --- qué se propone ------------------------------------------------------------


def reunir(filas: list[dict], registro: set[str], rechazadas: dict[str, str] | None = None) -> tuple[list[Propuesta], int]:
    """Las propuestas y cuántos borradores no dicen de qué entidad hablan. rechazadas: clave del borrador -> PR donde se rechazó."""
    casos: dict[str, Propuesta] = {}
    novedades: dict[str, Propuesta] = {}
    sueltas, sin_entidad = [], 0
    for f in filas:
        d = f["decision"]
        if d.decision == "revisar":
            if f["entidad"] is None and f["propuesta"] is None:
                sin_entidad += 1
            else:
                sueltas.append(Propuesta([f], dudas=[limpio(d.motivo) + (f" (posible caso: `{d.brecha}`)" if d.brecha in registro else "")]))
        elif d.brecha in registro:
            if d.decision == "novedad":
                novedades.setdefault(d.brecha, Propuesta([], d.brecha)).notas.append(f)
        elif d.decision == "nuevo":
            casos[d.brecha] = Propuesta([f])
        else:  # también las que no agregan datos: otro medio que lo cuenta suma confianza
            casos[d.brecha].notas.append(f)
    propuestas = []
    for p in (*casos.values(), *novedades.values(), *sueltas):
        # Lo rechazado no vuelve, pero si llegan notas nuevas de ese caso conviene saber que ya se rechazó.
        previos = sorted({rechazadas[c] for c in p.claves if c in rechazadas}) if rechazadas else []
        p.notas = [n for n in p.notas if n["clave"] not in (rechazadas or {})]
        p.dudas += [f"ya se rechazaron otras notas de este caso en {u}" for u in previos]
        if p.notas:
            propuestas.append(p)
    return propuestas, sin_entidad


class Registro:
    """El registro del repositorio, y qué pasaría si se le agregara una propuesta."""

    def __init__(self, hoy: date):
        self.hoy = hoy
        self.v = va.Validador(rc.RAIZ, hoy)
        self.v.validar()
        self.fuentes = self.v.datos["fuente"]
        self.base = {s: self.v.tax["nivel_fuente"][f["nivel_base"]]["puntaje_base"] for s, f in self.fuentes.items()}

    def errores(self, archivos: dict[str, str]) -> list[str]:
        """Lo que diría scripts/validar.py con estos archivos puestos."""
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            for c in ("data", "schemas"):
                shutil.copytree(rc.RAIZ / c, raiz / c)
            for ruta, texto in archivos.items():
                (raiz / ruta).write_text(texto, "utf-8")
            return va.Validador(raiz, self.hoy).validar().errores

    def puntajes(self, b: dict) -> dict:
        return pt.puntuar(b, self.v.tax, self.base)


def armar(p: Propuesta, reg: Registro) -> tuple[dict, dict[str, str], dict | None]:
    """La ficha final, los archivos que cambian y la entidad nueva, si hace falta."""
    primera = p.notas[0]
    if p.ficha:
        texto = (rc.RAIZ / "data" / "brechas" / f"{p.ficha}.yaml").read_text("utf-8")
        b = fi.leer(texto)
        for n in p.notas:
            b = fi.unir(b, n["ficha"], propia=False)
        return b, {f"data/brechas/{p.ficha}.yaml": fi.editar(texto, b)}, None
    entidad, slug = primera["propuesta"], primera["entidad"]
    if p.dudas and not entidad and not primera["segura"]:
        entidad = ag.proponer(primera["nombre"])  # se parece a una del registro, pero quizá es otra
        if entidad["slug"] in reg.v.datos["entidad"]:
            entidad["slug"] = ex.slug(primera["nombre"])
        slug = entidad["slug"]
    b = {**primera["ficha"], "entidad": slug, "id": f"{slug}-{primera['ficha']['fechas']['publicacion']}"}
    for n in p.notas[1:]:
        b = fi.unir(b, n["ficha"], propia=True)
    archivos = {f"data/brechas/{b['id']}.yaml": fi.a_yaml(b)}
    if entidad:
        archivos[f"data/entidades/{slug}.yaml"] = fi.yaml.dump(entidad, Dumper=fi._Escritor, allow_unicode=True, sort_keys=False, width=10**6)
    return b, archivos, entidad


# --- texto del PR --------------------------------------------------------------


def limpio(t: str) -> str:
    """Texto ajeno que GitHub no debe interpretar: ni enlaces, ni menciones, ni HTML."""
    t = " ".join(str(t).split()).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    t = re.sub(r"([\\`*_\[\]()|~#!{}])", r"\\\1", t)
    return re.sub(r"(?i)(@|://|www\.)", lambda m: m[0][0] + "\u200b" + m[0][1:], t)


def direccion(url: str) -> str:
    """Una dirección que no puede cerrar el enlace que la contiene."""
    return re.sub(r"[()<>|\s]", lambda m: f"%{ord(m[0]):02X}", url)


def _cifra(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def tabla_puntajes(ahora: dict, antes: dict | None) -> list[str]:
    def texto(p: dict) -> list[str]:
        r, e, c = p["riesgo"], p["escala"], p["comunicacion"]
        return [
            " / ".join(f"{(v or 'ninguno').replace('_', ' ')} {k}" for k, v in r.items() if v or k == "confirmado"),
            f"nivel {e['nivel']}" + (f", {_cifra(e['cifra'])} personas ({e['respaldo'].replace('_', ' ')})" if e["cifra"] else ""),
            f"{c['puntaje']} de 100" if c["puntaje"] is not None else f"sin puntaje ({(c.get('motivo') or '').replace('_', ' ')})",
            f"{p['confianza']:.2f}".replace(".", ",") if p["confianza"] is not None else "nadie afirma el hecho"]

    nombres, a = ("Riesgo", "Escala", "Comunicación", "Confianza"), texto(ahora)
    if antes is None:
        return ["| Puntaje | |", "|---|---|", *(f"| {n} | {x} |" for n, x in zip(nombres, a))]
    return ["| Puntaje | Hoy | Con esta propuesta |", "|---|---|---|",
            *(f"| {n} | {x} | {'igual' if x == y else f'**{y}**'} |" for n, x, y in zip(nombres, texto(antes), a))]


def lista_verificacion() -> list[str]:
    """La de docs/criterios.md, para no tener dos."""
    seccion = (rc.RAIZ / "docs" / "criterios.md").read_text("utf-8").split("## Antes de publicar una ficha")[1].split("\n## ")[0]
    return re.findall(r"^- \[ \] .+", seccion, re.M)


def tabla_citas(b: dict, sostiene: dict[str, list[str]], nombres: dict[str, str], viejas: set[str]) -> list[str]:
    """Cada cita una sola vez, bajo su fuente, con lo que sostiene en la ficha."""
    lineas = []
    for f in b["fuentes"]:
        citas = [c for c in f["citas"] if f"{f['id']}.{c['id']}" not in viejas]
        if not citas:
            continue
        lineas += [f"**[{limpio(nombres.get(f['fuente'], f['fuente']))}](<{direccion(f['url'])}>)**, {f['fecha']}: {limpio(f['titulo'])}", "",
                   "| Cita | Quién habla | Sostiene |", "|---|---|---|",
                   *(f"| «{limpio(c['texto'])}» | {limpio(c['emisor']['nombre'])} ({c['emisor']['rol'].replace('_', ' ')}) **{c['postura']}** | "
                     f"{'<br>'.join(sostiene.get(f['id'] + '.' + c['id'], ['nada en la ficha']))} |" for c in citas), ""]
    return lineas


def completar(entidad: dict, reg: Registro) -> str:
    """Qué le falta a una entidad nueva y con qué valores se llena."""
    valores = {"tipo": "`publica`, `privada` o `mixta`" + ("" if "nivel_gobierno" in entidad else "; si es pública, agregar también `nivel_gobierno`"),
               "nivel_gobierno": "`nacional`, `regional`, `local` o `autonomo`", "sector": ", ".join(f"`{s}`" for s in reg.v.tax["sector"])}
    faltan = [k for k, v in entidad.items() if v is None]
    if not faltan:
        return "Comprobar el nombre, el tipo y el sector."
    return (f"Falta completar `data/entidades/{entidad['slug']}.yaml`. Hasta entonces no pasa la validación y el PR queda como borrador.\n"
            + "\n".join(f"  - `{k}`: {valores[k]}" for k in faltan))


def describir(p: Propuesta, b: dict, entidad: dict | None, errores: list[str], reg: Registro) -> tuple[str, str]:
    """Título y cuerpo del PR."""
    antes = reg.v.datos["brecha"].get(p.ficha) if p.ficha else None
    nombre = entidad["nombre"] if entidad else reg.v.datos["entidad"][b["entidad"]]["nombre"]
    titulo = f"{'Novedad' if p.ficha else 'Caso'} para revisar: {' '.join(nombre.split())[:80]} ({b['fechas']['publicacion']})".replace("@", "")
    viejas = {f"{f['id']}.{c['id']}" for f in antes["fuentes"] for c in f["citas"]} if antes else set()

    estado = reg.v.tax["verificacion"][b["verificacion"]["estado"]]["nombre"]
    datos = [(f"Estado: {estado}", b["verificacion"].get("respaldo", []))]
    datos += [(reg.v.tax["tipo_dato"][d["tipo"]]["nombre"], d["respaldo"]) for d in b["datos_expuestos"]]
    datos += [(f"{_cifra(a['cifra'])} {a['unidad']} ({a.get('precision', 'sin precisar')})", a["respaldo"]) for a in b["afectados"]]
    if b.get("vector"):
        datos.append(("Cómo: " + reg.v.tax["vector"][b["vector"]["tipo"]]["nombre"], b["vector"]["respaldo"]))
    datos += [(f"{CONFIRMA[k]}: {x['valor']}", x["respaldo"]) for k, x in b.get("respuesta_entidad", {}).items()]
    datos += [(f"Cronología, {h['fecha']}: {limpio(h['hecho'])}", h["respaldo"]) for h in b["cronologia"]]
    sostiene: dict[str, list[str]] = {}
    for que, respaldo in datos:
        for r in respaldo:
            sostiene.setdefault(r, []).append(que)

    decidir = [f"**Duda:** {d}." for d in p.dudas]
    if antes and antes["verificacion"]["estado"] != b["verificacion"]["estado"]:
        decidir.append(f"**Cambia el estado** de `{antes['verificacion']['estado']}` a `{b['verificacion']['estado']}`. Es en lo que más falla el monitor: hay que mirar quién lo afirma.")
    if entidad:
        decidir.append(f"**Entidad nueva:** {limpio(entidad['nombre'])}. " + completar(entidad, reg))
    if p.ficha:
        decidir.append("El título y el resumen no cambian. Conviene ajustarlos si la novedad lo amerita.")
    if errores:
        decidir.append("**No pasa la validación**, por eso el PR está como borrador:\n" + "\n".join(f"  - {limpio(e)}" for e in errores[:10]))
    quitado = sum(len(n.get("quitado", [])) for n in p.notas)
    resumenes = [b["resumen"]] if not p.ficha else [n["ficha"]["resumen"] for n in p.notas]
    cuerpo = [
        marca(p.claves),  # va primero: si el texto se corta por largo, no se pierde
        "> [!WARNING]",
        "> Borrador automático que nadie ha revisado. No afirma que el hecho haya ocurrido.", "",
        *(["### Qué decidir", "", *(f"- {d}" for d in decidir), ""] if decidir else []),
        "### Resumen propuesto" if not p.ficha else "### Qué cuenta la nota", "",
        *([f"**{limpio(b['titulo'])}**", ""] if not p.ficha else []), *(x for r in resumenes for x in (limpio(r), "")),
        *([f"**Estado:** {estado}", ""] if not p.ficha else []),
        "### Citas" if not p.ficha else "### Citas que agrega", "", *tabla_citas(b, sostiene, {s: f["nombre"] for s, f in reg.fuentes.items()}, viejas),
        *([f"Se quitaron {quitado} datos que el modelo propuso sin una cita literal.", ""] if quitado else []),
        *tabla_puntajes(reg.puntajes(b), reg.puntajes(antes) if antes else None), "",
        "### Antes de aceptar", "", *lista_verificacion(), "",
        "**Aceptar:** fusionar. La ficha entra como `borrador`; publicarla es cambiar `estado_editorial` a `publicado`." if not p.ficha
        else "**Aceptar:** fusionar.",
        "**Rechazar:** cerrar sin fusionar. Estas notas no se vuelven a proponer."]
    return titulo, "\n".join(cuerpo)


def marca(claves: list[str]) -> str:
    return "<!-- monitor " + json.dumps({"notas": claves}).replace(">", "\\u003e") + " -->"


def notas_de(cuerpo: str | None) -> set[str]:
    try:
        return set(json.loads(MARCA.findall(cuerpo or "")[0])["notas"])
    except (IndexError, ValueError, KeyError, TypeError):
        return set()


def preparar(p: Propuesta, reg: Registro) -> Paquete:
    b, archivos, entidad = armar(p, reg)
    errores = reg.errores(archivos)
    valido = not errores
    if entidad and None in entidad.values():
        # Lo que seguiría mal aunque una persona complete la entidad, que ya se pide aparte.
        relleno = {"tipo": "privada", "sector": next(iter(reg.v.tax["sector"])), "nivel_gobierno": "nacional"}
        completa = {k: relleno[k] if v is None else v for k, v in entidad.items()}
        errores = reg.errores({**archivos, f"data/entidades/{entidad['slug']}.yaml": fi.yaml.safe_dump(completa)})
    titulo, cuerpo = describir(p, b, entidad, errores, reg)
    huella = hashlib.sha256(p.claves[0].encode()).hexdigest()[:8]
    return Paquete(titulo, cuerpo[:65_000], archivos, p.claves, f"{PREFIJO}{b['entidad'][:40]}-{huella}", valido)


# --- GitHub --------------------------------------------------------------------


class SinPermiso(Exception):
    pass


class GitHub:
    def __init__(self, repo: str, clave: str, rama_base: str, commit: str):
        """commit: el de la rama base con el que se prepararon las propuestas."""
        self.repo, self.clave, self.rama_base, self.base = repo, clave, rama_base, commit

    def pedir(self, metodo: str, ruta: str, datos: dict | None = None):
        pedido = urllib.request.Request(
            f"https://api.github.com/repos/{self.repo}/{ruta}", method=metodo, data=json.dumps(datos).encode() if datos is not None else None,
            headers={"Authorization": f"Bearer {self.clave}", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
                     "User-Agent": "monitor"})
        with urllib.request.urlopen(pedido, timeout=30) as r:
            return json.loads(r.read() or b"null")

    def todo(self, ruta: str) -> list[dict]:
        """Todas las páginas de una lista."""
        todos, pagina = [], 1
        while lote := self.pedir("GET", f"{ruta}{'&' if '?' in ruta else '?'}per_page=100&page={pagina}"):
            todos += lote
            pagina += 1
        return todos

    def propios(self) -> list[dict]:
        """Los PR del monitor. Cualquiera puede abrir uno con el mismo nombre de rama: cuentan solo los del robot en este repositorio."""
        return [p for p in self.todo("pulls?state=all") if p["user"]["login"] == ROBOT and p["head"]["ref"].startswith(PREFIJO)
                and (p["head"]["repo"] or {}).get("full_name") == self.repo]

    def _confirmar(self, padres: list[str], archivos: dict[str, str], mensaje: str) -> str:
        """Un commit con la rama base más estos archivos."""
        arbol = self.pedir("GET", f"git/commits/{self.base}")["tree"]["sha"]
        cambios = [{"path": r, "mode": "100644", "type": "blob", "content": t} for r, t in archivos.items()]
        nuevo = self.pedir("POST", "git/trees", {"base_tree": arbol, "tree": cambios})["sha"]
        return self.pedir("POST", "git/commits", {"message": mensaje, "tree": nuevo, "parents": padres})["sha"]

    def abrir(self, q: Paquete) -> str:
        commit = self._confirmar([self.base], q.archivos, q.titulo)
        try:
            self.pedir("POST", "git/refs", {"ref": f"refs/heads/{q.rama}", "sha": commit})
        except urllib.error.HTTPError as e:
            if e.code != 422:
                raise
            # Quedó de un intento sin PR.
            self.pedir("PATCH", f"git/refs/heads/{q.rama}", {"sha": commit, "force": True})
        try:
            return self.pedir("POST", "pulls", {"title": q.titulo, "body": q.cuerpo, "head": q.rama, "base": self.rama_base,
                                              "draft": not q.valido})["html_url"]
        except urllib.error.HTTPError as e:
            self.pedir("DELETE", f"git/refs/heads/{q.rama}")
            if e.code == 403:
                raise SinPermiso from e
            raise

    def actualizar(self, pr: dict, q: Paquete) -> str:
        """Agrega notas a un PR abierto. Si una persona ya lo editó, no toca sus archivos: lo avisa en un comentario."""
        commits = self.pedir("GET", f"pulls/{pr['number']}/commits?per_page=100")
        vistas = notas_de(pr["body"])
        if any((c.get("author") or {}).get("login") != ROBOT for c in commits):
            nuevas = [c for c in q.claves if c not in vistas]
            self.pedir("POST", f"issues/{pr['number']}/comments", {
                "body": "Hay más notas sobre este caso. No cambié los archivos porque ya los editó una persona.\n\n" + "\n".join(f"- <{u}>" for u in nuevas)})
            cuerpo = marca(sorted(vistas | set(q.claves))) + "\n" + MARCA.sub("", pr["body"]).lstrip()
            self.pedir("PATCH", f"pulls/{pr['number']}", {"body": cuerpo})
            return "comentado"
        # También trae lo nuevo de la rama base: una ficha del registro pudo cambiar desde que se abrió el PR.
        commit = self._confirmar(list(dict.fromkeys([pr["head"]["sha"], self.base])), q.archivos, "Agregar notas nuevas")
        self.pedir("PATCH", f"git/refs/heads/{pr['head']['ref']}", {"sha": commit})
        self.pedir("PATCH", f"pulls/{pr['number']}", {"title": q.titulo, "body": q.cuerpo})
        return "actualizado"

    def limpiar_ramas(self, prs: list[dict]) -> int:
        """Borra las ramas de los PR ya cerrados. GitHub permite restaurarlas desde cada PR."""
        abiertas = {p["head"]["ref"] for p in prs if p["state"] == "open"}
        cerradas = {p["head"]["ref"] for p in prs if p["state"] == "closed"} - abiertas
        existen = {r["ref"].removeprefix("refs/heads/") for r in self.pedir("GET", f"git/matching-refs/heads/{PREFIJO}")}
        for rama in sorted(cerradas & existen):
            self.pedir("DELETE", f"git/refs/heads/{rama}")
        return len(cerradas & existen)


# --- corrida -------------------------------------------------------------------


def calcular(con: sqlite3.Connection, aceptadas: set[str], rechazadas: dict[str, str]) -> tuple[list[Propuesta], int]:
    borradores = ag.leer(con, aceptadas)
    brechas = ag.cargar("brechas")
    filas = ag.agrupar(borradores, ag.cargar("entidades"), brechas)
    quitado = {(nota, i): c["quitado"] for nota, datos in con.execute("SELECT nota, datos FROM extracciones WHERE datos IS NOT NULL")
               for i, c in enumerate(json.loads(datos))}
    nuevas = {f["propuesta"]["slug"]: f["propuesta"] for f in filas if f["propuesta"]}
    for f, (nota, orden, _, ficha) in zip(filas, borradores):
        f |= {"ficha": ficha, "quitado": quitado[nota, orden], "clave": ag.clave(ficha, orden),
              # Solo la primera nota trae la entidad nueva, pero cada PR la necesita.
              "propuesta": nuevas.get(f["entidad"])}
    return reunir(filas, {b["id"] for b in brechas}, rechazadas)


def correr(con: sqlite3.Connection, github, hoy: date) -> int:
    prs = github.propios()
    if borradas := github.limpiar_ramas(prs):
        print(f"Ramas de PR cerrados, borradas: {borradas}")
    abiertos = [p for p in prs if p["state"] == "open"]
    aceptadas = {c for p in prs if p.get("merged_at") for c in notas_de(p["body"])}
    rechazadas = {c: p["html_url"] for p in prs if p["state"] == "closed" and not p.get("merged_at") for c in notas_de(p["body"])}
    propuestas, sin_entidad = calcular(con, aceptadas, rechazadas)
    reg = Registro(hoy) if propuestas else None
    nuevos = esperan = 0
    for p in propuestas:
        pr = next((x for x in abiertos if notas_de(x["body"]) & set(p.claves)), None)
        if pr and set(p.claves) <= notas_de(pr["body"]):
            continue
        if not pr and (nuevos >= MAX_NUEVOS or len(abiertos) + nuevos >= MAX_ABIERTOS):
            esperan += 1
            continue
        q = preparar(p, reg)
        try:
            if pr:
                print(f"{github.actualizar(pr, q)}: {pr['html_url']}")
            else:
                print(f"abierto: {github.abrir(q)}")
                nuevos += 1
        except SinPermiso:
            # No es una falla de la corrida: lo leído vale, y la propuesta se intenta de nuevo en la siguiente.
            print("::warning::GitHub no deja que Actions abra pull requests. Se activa en Settings > Actions > General > Workflow permissions.")
            return 0
    print(f"Propuestas: {len(propuestas)}. PR abiertos antes: {len(abiertos)}, nuevos: {nuevos}, en espera por el tope: {esperan}."
          f" Borradores sin entidad: {sin_entidad}")
    return 0


def ensayar(con: sqlite3.Connection, carpeta: Path, hoy: date) -> int:
    propuestas, sin_entidad = calcular(con, set(), {})
    reg = Registro(hoy)
    for n, p in enumerate(propuestas, 1):
        q = preparar(p, reg)
        for ruta, texto in {"PR.md": f"# {q.titulo}\n\n{q.cuerpo}\n", **q.archivos}.items():
            destino = carpeta / f"{n:02}" / ruta
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(texto, "utf-8")
    print(f"{len(propuestas)} propuestas en {carpeta}; {sin_entidad} borradores sin entidad")
    return 0


def main() -> int:
    args = argparse.ArgumentParser(description="Propone los casos en pull requests.")
    args.add_argument("--base", type=Path, default=rc.BASE)
    args.add_argument("--ensayo", type=Path, help="escribir las propuestas en una carpeta, sin tocar GitHub")
    a = args.parse_args()
    hoy = datetime.now(timezone.utc).astimezone(rc.cf.LIMA).date()
    con = rc.abrir(a.base)
    try:
        if a.ensayo:
            return ensayar(con, a.ensayo, hoy)
        return correr(con, GitHub(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"], os.environ["RAMA_BASE"], os.environ["GITHUB_SHA"]), hoy)
    finally:
        con.close()


if __name__ == "__main__":
    sys.exit(main())

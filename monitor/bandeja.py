#!/usr/bin/env python3
"""Mantiene un issue con las notas que necesitan que las mire una persona, y guarda lo que decide. Ver docs/bandeja.md.

Uso: python monitor/bandeja.py [--base RUTA] [--ensayo]
Con --ensayo muestra el texto del issue y no toca GitHub.
Las casillas marcadas se leen en la corrida siguiente. La decisión queda en un comentario del mismo issue, no en la base:
la base vive en la caché y puede perderse.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import extraer as ex
import proponer as pr
import recolectar as rc

TITULO = "Notas para revisión manual"
MARCA = "<!-- bandeja -->"
DECISIONES = re.compile(r"<!-- decisiones (\[.*?\]) -->")
OPCIONES = {"caso": "Es un caso", "sin_datos": "No se expusieron datos", "fuera": "No es de Perú o es anterior a 2019",
            "general": "Noticia general o recomendaciones de ciberseguridad", "ruido": "No trata de una brecha"}
DIAS = 30  # las que nadie decide salen de la lista; siguen en la base
MAXIMO = 40  # notas a la vista; las demás entran cuando se decidan estas
MAXIMO_DECIDIDAS = 20  # las últimas, por si hay que cambiar alguna
LARGO = 60_000  # un issue admite 65 536 caracteres

# En orden de lectura: (clave, título, explicación).
GRUPOS = (
    ("sin_leer", "Nadie las ha leído", "El medio no permite usar IA con sus notas, o la página no abrió."),
    ("a_medias", "El monitor no pudo terminarlas", "Parecen un caso, pero no se sabe de qué entidad o la ficha quedó incompleta."),
    ("mencion", "Alertas del CNSD que nombran a Perú", "El modelo las leyó y no encontró un caso. Conviene confirmarlo, porque cada alerta reúne muchos temas."),
    ("sin_caso", "El modelo las leyó y no encontró un caso", "Por el título podían serlo."))
ALERTAS = "alertas"  # las del CNSD que no nombran a Perú: van en una línea, sin casillas


def dudosas(con: sqlite3.Connection, ahora: datetime) -> list[dict]:
    """Las notas que el monitor no supo resolver, sin las de atacantes, que no se enlazan."""
    filas = con.execute(
        "SELECT n.clave, n.fuente, n.url, n.titulo, coalesce(n.fecha, n.vista), f.resultado, f.motivo, e.estado, coalesce(e.detalle, ''),"
        " EXISTS (SELECT 1 FROM casos c WHERE c.nota = n.id AND c.decision = 'revisar' AND c.entidad IS NULL AND c.propuesta IS NULL)"
        " FROM notas n JOIN filtros f ON f.nota = n.id LEFT JOIN extracciones e ON e.nota = n.id"
        " WHERE f.resultado IN ('si', 'duda', 'persona') AND n.url IS NOT NULL AND n.vista >= ?"
        " AND (n.repite_a IS NULL OR f.resultado <> 'persona') ORDER BY coalesce(n.fecha, n.vista) DESC, n.id DESC",
        (rc.en_utc(ahora - timedelta(days=DIAS)),)).fetchall()
    notas = []
    for clave, fuente, url, titulo, fecha, resultado, motivo, estado, detalle, sin_entidad in filas:
        if resultado == "persona" or estado == "fallida":
            grupo = "sin_leer"
        elif estado == "revisar" or sin_entidad:
            grupo = "a_medias"
        elif estado == "sin_caso" and detalle == ex.NO_NOMBRA:
            grupo = ALERTAS
        elif estado == "sin_caso" and detalle.startswith(ex.NOMBRA):
            grupo, motivo = "mencion", detalle[0].upper() + detalle[1:]
        elif estado == "sin_caso":
            grupo = "sin_caso"
        else:  # ya es una propuesta, o todavía le toca al extractor
            continue
        notas.append({"clave": clave, "fuente": fuente, "url": url, "titulo": titulo, "motivo": motivo, "grupo": grupo,
                      "fecha": datetime.fromisoformat(fecha).astimezone(rc.cf.LIMA).date().isoformat()})
    return notas


# --- texto ---------------------------------------------------------------------


def comentario(datos) -> str:
    """JSON que no puede cerrar el comentario HTML que lo contiene."""
    return json.dumps(datos, ensure_ascii=False).replace(">", "\\u003e")


def enlace(n: dict) -> str:
    return f"[{pr.limpio(n['titulo'])}](<{pr.direccion(n['url'])}>)"


def item(n: dict, nombres: dict[str, str]) -> str:
    casillas = "\n".join(f"- [{'x' if op == n.get('decision') else ' '}] {texto} <!-- {op} -->" for op, texto in OPCIONES.items())
    return (f"<!-- nota {comentario([n['clave']])} -->\n**{enlace(n)}**\n"
            f"{pr.limpio(nombres.get(n['fuente'], n['fuente']))}, {'decidida el ' if 'decision' in n else ''}{n['fecha']}. {pr.limpio(n['motivo'])}\n{casillas}\n")


def redactar(notas: list[dict], casos: list[dict], nombres: dict[str, str], decididas: list[dict] = (), maximo: int = MAXIMO) -> str:
    texto = _redactar(notas, casos, nombres, decididas, maximo)
    return texto if len(texto) <= LARGO or maximo <= 5 else redactar(notas, casos, nombres, decididas, maximo - 5)


def _redactar(notas: list[dict], casos: list[dict], nombres: dict[str, str], decididas: list[dict], maximo: int) -> str:
    partes = [MARCA, "Notas que el monitor no supo resolver. Marca **una** casilla en cada una; la corrida siguiente guarda tu decisión y la saca de la lista.", "",
              f"Son noticias ya publicadas que nadie ha revisado: estar aquí no significa que haya ocurrido una brecha. Las que nadie decide salen a los {DIAS} días.", ""]
    visibles = notas[:0]
    for clave, titulo, explicacion in GRUPOS:
        grupo = [n for n in notas if n["grupo"] == clave]
        muestra = grupo[:maximo - len(visibles)]
        if not muestra:
            continue
        visibles += muestra
        cuerpo = "\n".join(item(n, nombres) for n in muestra)
        cuenta = f"{len(grupo)}" if len(muestra) == len(grupo) else f"{len(muestra)} de {len(grupo)}"
        if clave == "sin_caso":  # son muchas y casi nunca hay algo: van plegadas
            partes += [f"<details><summary><strong>{titulo} ({cuenta})</strong></summary>", "", explicacion, "", cuerpo, "</details>", ""]
        else:
            partes += [f"### {titulo} ({cuenta})", "", explicacion, "", cuerpo]
    if not visibles:
        partes += ["**No hay notas por revisar.**", ""]
    if alertas := [n for n in notas if n["grupo"] == ALERTAS]:
        partes += [f"<details><summary>Alertas del CNSD leídas que no nombran a Perú ni a una entidad peruana: {len(alertas)}</summary>", "",
                   *(f"- {enlace(n)}" for n in alertas), "", "</details>", ""]
    if casos:
        partes += ["### Casos por convertir en ficha", "", "Los marcaste como caso. Salen de aquí cuando una ficha cita la nota.", "",
                   *(f"- {enlace(c)}" for c in casos), ""]
    if decididas:
        partes += [f"<details><summary>Decididas hace poco ({len(decididas)})</summary>", "", "Para cambiar una decisión, marca la casilla correcta.", "",
                   "\n".join(item(d, nombres) for d in decididas), "</details>", ""]
    return "\n".join(partes).strip() + "\n"


def leer_casillas(cuerpo: str) -> dict[str, list[str]]:
    """Clave de la nota -> opciones marcadas."""
    marcadas = {}
    for trozo in cuerpo.replace("\r\n", "\n").split("<!-- nota ")[1:]:
        try:
            (clave,) = json.loads(trozo.split(" -->")[0])
        except ValueError:
            continue
        if ops := [op for op in re.findall(r"^- \[[xX]\] .*<!-- (\w+) -->$", trozo, re.M) if op in OPCIONES]:
            marcadas[clave] = ops
    return marcadas


# --- GitHub --------------------------------------------------------------------


def previas(comentarios: list[dict]) -> dict[str, dict]:
    """Lo ya decidido. Solo cuentan los comentarios del robot: en un repositorio público comenta cualquiera."""
    decididas = {}
    for c in comentarios:
        if c["user"]["login"] == pr.ROBOT:
            for lista in DECISIONES.findall(c["body"] or ""):
                decididas |= {d["clave"]: d for d in json.loads(lista)}
    return decididas


def citadas() -> set[str]:
    return {rc.clave_de(f["url"]) for b in pr.ag.cargar("brechas") for f in b["fuentes"]}


def correr(con: sqlite3.Connection, github, nombres: dict[str, str], ahora: datetime) -> int:
    issue = next((i for i in github.todo("issues?state=all")
                  if "pull_request" not in i and i["user"]["login"] == pr.ROBOT and (i["body"] or "").startswith(MARCA)), None)
    if issue and issue["state"] == "closed":
        print("La bandeja está cerrada. Para usarla de nuevo, reabre el issue.")
        return 0
    notas = dudosas(con, ahora)
    if not issue:
        if any(n["grupo"] != ALERTAS for n in notas):
            print("Bandeja abierta: " + github.pedir("POST", "issues", {"title": TITULO, "body": redactar(notas, [], nombres)})["html_url"])
        return 0
    decididas = previas(github.todo(f"issues/{issue['number']}/comments"))
    por_clave = {n["clave"]: n for n in notas}
    nuevas, dobles = [], 0
    for clave, ops in leer_casillas(issue["body"]).items():
        previa = decididas.get(clave)
        if previa:  # la casilla de antes sigue marcada: cuenta la otra
            ops = [op for op in ops if op != previa["decision"]]
        if not ops:
            continue
        if len(ops) > 1:  # se contradice: no cambia nada
            dobles += 1
            continue
        # Si se perdió la caché, la nota ya no está en la base, pero la decisión vale.
        n = previa or por_clave.get(clave) or {"fuente": "", "url": f"https://{clave}", "titulo": clave, "motivo": "", "grupo": ""}
        nuevas.append({"clave": clave, "decision": ops[0], "fecha": ahora.astimezone(rc.cf.LIMA).date().isoformat(),
                       **{k: n[k] for k in ("fuente", "url", "titulo", "motivo", "grupo")}, **({"antes": previa["decision"]} if previa else {})})
    if nuevas:
        # Primero se guarda y después se borra de la lista: si algo falla en medio, no se pierde.
        # En partes, porque un comentario también tiene un largo máximo.
        for i in range(0, len(nuevas), 20):
            parte = nuevas[i:i + 20]
            github.pedir("POST", f"issues/{issue['number']}/comments", {
                "body": "Decisiones guardadas:\n\n" + "\n".join(f"- **{OPCIONES[d['decision']]}:** {enlace(d)}" for d in parte)
                + f"\n\n<!-- decisiones {comentario(parte)} -->"})
        decididas |= {d["clave"]: d for d in nuevas}
    ya = citadas()
    casos = [d for d in decididas.values() if d["decision"] == "caso" and d["clave"] not in ya]
    desde = (ahora - timedelta(days=DIAS)).astimezone(rc.cf.LIMA).date().isoformat()
    recientes = sorted((d for d in decididas.values() if d["fecha"] >= desde and d["clave"] not in ya), key=lambda d: (d["fecha"], d["clave"]), reverse=True)
    cuerpo = redactar([n for n in notas if n["clave"] not in decididas and n["clave"] not in ya], casos, nombres, recientes[:MAXIMO_DECIDIDAS])
    if dobles:
        cuerpo = cuerpo.replace("\n\n", f"\n\n**En {dobles} había más de una casilla marcada. Márcalas de nuevo.**\n\n", 1)
    if cuerpo.strip() != issue["body"].replace("\r\n", "\n").strip():
        github.pedir("PATCH", f"issues/{issue['number']}", {"body": cuerpo})
    print(f"Bandeja: {len(nuevas)} decisiones nuevas, {len(decididas)} en total, {len(casos)} casos por convertir en ficha")
    return 0


def main() -> int:
    args = argparse.ArgumentParser(description="Mantiene la bandeja de revisión manual.")
    args.add_argument("--base", type=Path, default=rc.BASE)
    args.add_argument("--ensayo", action="store_true", help="mostrar el issue sin tocar GitHub")
    a = args.parse_args()
    ahora = datetime.now(timezone.utc)
    if not a.base.exists():
        print("No hay base: no se toca la bandeja.")
        return 1
    nombres = {f["slug"]: f["nombre"] for f in rc.cargar_fuentes()}
    con = rc.abrir(a.base)
    try:
        if a.ensayo:
            print(redactar(dudosas(con, ahora), [], nombres))
            return 0
        return correr(con, pr.GitHub(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"], "", ""), nombres, ahora)
    finally:
        con.close()


if __name__ == "__main__":
    sys.exit(main())

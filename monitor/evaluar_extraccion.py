#!/usr/bin/env python3
"""Mide el extractor: vuelve a leer notas citadas en data/brechas/ y compara lo que saca con la ficha.

Uso: python monitor/evaluar_extraccion.py [--maximo N] [--desde N] [--modelo ID] [--tope USD] [--salida RUTA]
Abre las páginas de verdad y cada corrida cuesta dinero. Ver docs/extractor.md.
Sale con 1 si no llega a los mínimos y con 2 si no se pudo medir.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import anthropic
import yaml

import evaluar as ev
import extraer as ex

rc = ex.rc
PRECIOS = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-6": (2.0, 10.0), "claude-opus-5-6": (4.0, 20.0)}  # USD por millón
MINIMOS = {"casos": 0.90, "citas": 0.90, "validos": 0.80}


def cargar(carpeta: str) -> list[dict]:
    return [yaml.load(p.read_text("utf-8"), Loader=rc.Cargador) for p in sorted((rc.RAIZ / "data" / carpeta).glob("*.yaml"))]


def elegir(fuentes: dict[str, dict], maximo: int, desde: int = 0) -> list[tuple[dict, dict]]:
    """Una nota por ficha, la que más citas tiene. Siempre las mismas, sin orden alfabético."""
    pares = []
    for b in cargar("brechas"):
        posibles = [f for f in b["fuentes"] if f["fuente"] in fuentes and fuentes[f["fuente"]]["recoleccion"]["ia"] != "rechaza"]
        if posibles:
            pares.append((b, max(posibles, key=lambda f: len(f["citas"]))))
    return sorted(pares, key=lambda p: hashlib.sha256(p[0]["id"].encode()).hexdigest())[desde:desde + maximo]


def es_entidad(nombre: str, entidad: dict) -> bool:
    """Si el nombre contiene uno de los de la entidad. «Policía Nacional» vale por «Policía Nacional del Perú»."""
    def palabras(t: str) -> str:
        return f" {' '.join(p for p in ex.slug(t).split('-') if p not in ('de', 'del', 'peru'))} "

    return any(palabras(a) in palabras(nombre) for a in [entidad["nombre"], *entidad.get("alias", [])])


FIRMES = {"confirmado_entidad", "confirmado_autoridad"}


class Medidor(ev.Medidor):
    pensados = 0

    def create(self, **pedido):
        r = super().create(**pedido)
        self.pensados += getattr(getattr(r.usage, "output_tokens_details", None), "thinking_tokens", None) or 0
        return r


def esperado(b: dict, f: dict) -> dict:
    """Lo que la ficha apoya en esta nota."""
    def de_aqui(x: dict) -> bool:
        return any(r.startswith(f["id"] + ".") for r in x["respaldo"])

    return {"tipos": {d["tipo"] for d in b["datos_expuestos"] if de_aqui(d)},
            "cifras": {a["cifra"] for a in b["afectados"] if de_aqui(a)},
            "posturas": {(c["emisor"]["rol"], c["postura"]) for c in f["citas"] if c["postura"] != "contexto"},
            # El de la ficha puede venir de otra nota; este es el que dan las citas de esta.
            "estado": ex.verificacion(f)[0]}


def comparar(b: dict, f: dict, entidad: dict, r: dict) -> dict:
    """Aciertos y diferencias de una nota. Cada medida es (aciertos, total)."""
    espera = esperado(b, f)
    estado = espera.pop("estado")
    ficha = next((c["ficha"] for c in r["casos"] if c["ficha"] and es_entidad(c["entidad"], entidad)), None)
    sacado = {"tipos": set(), "cifras": set(), "posturas": set()}
    if ficha:
        sacado = {"tipos": {d["tipo"] for d in ficha["datos_expuestos"]}, "cifras": {a["cifra"] for a in ficha["afectados"]},
                  "posturas": {(c["emisor"]["rol"], c["postura"]) for c in ficha["fuentes"][0]["citas"] if c["postura"] != "contexto"}}
    buenas = sum(len(c["ficha"]["fuentes"][0]["citas"]) for c in r["casos"] if c["ficha"])
    malas = sum(q.startswith("cita") for c in r["casos"] for q in c["quitado"])
    # Un tipo que la ficha apoya en otra nota también es correcto.
    en_ficha = {d["tipo"] for d in b["datos_expuestos"]}
    return {
        "medidas": {
            "casos": (int(ficha is not None), 1),
            "citas": (buenas, buenas + malas),
            "validos": (sum(not c["errores"] for c in r["casos"]), len(r["casos"])),
            "tipos hallados": (len(espera["tipos"] & sacado["tipos"]), len(espera["tipos"])),
            "tipos que están en la ficha": (len(en_ficha & sacado["tipos"]), len(sacado["tipos"])),
            "cifras halladas": (len(espera["cifras"] & sacado["cifras"]), len(espera["cifras"])),
            "posturas halladas": (len(espera["posturas"] & sacado["posturas"]), len(espera["posturas"])),
            "estado": (int(ficha["verificacion"]["estado"] == estado), 1) if ficha else (0, 0),
            "sin confirmar de más": (int(ficha["verificacion"]["estado"] not in FIRMES), 1) if ficha and estado not in FIRMES else (0, 0),
        },
        "diferencias": [f"{k}: falta {sorted(map(str, espera[k] - sacado[k]))}" for k in espera if espera[k] - sacado[k]]
        + ([f"tipos de más: {sorted(sacado['tipos'] - en_ficha)}"] if sacado["tipos"] - en_ficha else [])
        + ([f"estado: {ficha['verificacion']['estado']}, por las citas de la ficha {estado}"]
           if ficha and ficha["verificacion"]["estado"] != estado else [])
        + ([] if ficha else [f"entidad: salió {[c['entidad'] for c in r['casos']]}"])
        + [q for c in r["casos"] for q in c["quitado"] + c["errores"]],
    }


def sumar(filas: list[dict]) -> dict[str, tuple[int, int]]:
    total: dict[str, tuple[int, int]] = {}
    for fila in filas:
        for k, (a, n) in fila["medidas"].items():
            x, y = total.get(k, (0, 0))
            total[k] = (x + a, y + n)
    return total


def cumple(total: dict[str, tuple[int, int]]) -> bool:
    return bool(total) and all(total[k][0] >= m * total[k][1] for k, m in MINIMOS.items())


def main() -> int:
    args = argparse.ArgumentParser(description="Mide el extractor contra el registro.")
    args.add_argument("--maximo", type=int, default=24, help="notas que se leen")
    args.add_argument("--desde", type=int, default=0, help="saltar las primeras; las 24 iniciales se usaron para ajustar")
    args.add_argument("--modelo", default=ex.MODELO, choices=PRECIOS)
    args.add_argument("--tope", type=float, default=0.25, help="USD; al llegar, se detiene")
    args.add_argument("--salida", type=Path, help="guardar lo extraído como JSON, uno por línea")
    a = args.parse_args()
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Falta ANTHROPIC_API_KEY")
        return 2
    cliente = Medidor(anthropic.Anthropic(timeout=300, max_retries=4))
    fuentes = {f["slug"]: f for f in rc.cargar_fuentes()}
    entidades = {e["slug"]: e for e in cargar("entidades")}
    paginas, comprobador = ex.Paginas(), ex.Comprobador(date.today())
    pares = elegir(fuentes, a.maximo, a.desde)

    def leer(par):
        try:
            return paginas.texto(par[1]["url"], fuentes[par[1]["fuente"]])
        except ex.SinTexto as e:
            return e

    # Un hilo por sitio: Paginas ya espera entre pedidos a un mismo sitio.
    with ThreadPoolExecutor(len({urlsplit(f["url"]).hostname for _, f in pares})) as hilos:
        textos = list(hilos.map(leer, pares))
    entra, sale = PRECIOS[a.modelo]

    def sacar(par, t):
        """Lo extraído, o por qué no se midió. El tope se mira antes de cada pregunta: puede pasarse por las que ya iban."""
        f = par[1]
        if isinstance(t, ex.SinTexto):
            return t
        if (cliente.entrada * entra + cliente.salida * sale) / 1e6 >= a.tope:
            return ex.SinTexto(f"se llegó al tope de {a.tope} USD")
        nota = {"fuente": f["fuente"], "medio": fuentes[f["fuente"]]["nombre"], "url": f["url"], "titulo": f["titulo"], "fecha": f["fecha"]}
        try:
            return ex.extraer(nota, t, cliente, comprobador, a.modelo)
        except anthropic.APIError as e:
            return ex.SinTexto(f"{type(e).__name__}: {' '.join(str(e).split())[:200]}")

    with ThreadPoolExecutor(4) as hilos:
        respuestas = list(hilos.map(sacar, pares, textos))
    filas, sin_medir = [], 0
    for (b, f), r in zip(pares, respuestas):
        print(f"\n{b['id']} | {f['fuente']}")
        if isinstance(r, ex.SinTexto):
            sin_medir += 1
            print(f"  sin medir: {r}".replace("::", " ").replace("##[", " "))
            continue
        fila = comparar(b, f, entidades[b["entidad"]], r)
        filas.append({"id": b["id"], "extraccion": r, **fila})
        print("\n".join(f"  {d}".replace("::", " ").replace("##[", " ") for d in fila["diferencias"] or ["igual que la ficha"])
              + (f"\n  {r['detalle']}" if r["estado"] == "pendiente" else ""))
    if a.salida:
        a.salida.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in filas), "utf-8")
    total = sumar(filas)
    print("\nResultado")
    for k, (x, n) in total.items():
        print(f"  {k}: {x}/{n}" + (f" = {x / n:.0%}" if n else "") + (f" (mínimo {MINIMOS[k]:.0%})" if k in MINIMOS else ""))
    usd = (cliente.entrada * entra + cliente.salida * sale) / 1e6
    print(f"{dict(cliente.modelos)}: {cliente.entrada} tokens de entrada y {cliente.salida} de salida ({cliente.pensados} de razonamiento); {usd:.4f} USD,"
          f" {usd / max(1, len(filas)):.5f} por nota")
    if len(filas) < len(pares) * 0.75:
        print(f"Evaluación incompleta: {len(filas)} de {len(pares)} notas, {sin_medir} sin medir")
        return 2
    print("Cumple los mínimos" if cumple(total) else "NO cumple los mínimos")
    return 0 if cumple(total) else 1


if __name__ == "__main__":
    sys.exit(main())

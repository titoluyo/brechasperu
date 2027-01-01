#!/usr/bin/env python3
"""Mide el filtro de relevancia con titulares etiquetados a mano. Ver docs/evaluacion.md.

Uso: python monitor/evaluar.py [--sin-modelo] [--repeticiones N] [--grupo ajuste|reserva] [--ver-reserva] [--salida RUTA]
Usa las mismas palabras clave, el mismo pedido y el mismo modelo que filtrar.py. Cada corrida con modelo cuesta dinero.
Sale con 1 si no llega a los mínimos y con 2 si no se pudo medir.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic
import yaml

import filtrar as fl

CASOS = fl.rc.RAIZ / "monitor" / "evaluacion" / "titulares.yaml"
# Perder una brecha es peor que revisar una nota de más.
MINIMO_RECUPERADAS = 0.95  # de lo que debía pasar, cuánto pasa como «si» o «duda»
MINIMO_DESCARTADAS = 0.90  # de lo que debía descartarse, cuánto se descarta
USD_POR_MILLON = (0.10, 0.50)  # entrada y salida, a diciembre de 2026


class Medidor:
    """Deja pasar los pedidos y anota los tokens y el modelo que respondió."""

    def __init__(self, cliente):
        self.cliente, self.messages = cliente, self
        self.entrada = self.salida = 0
        self.modelos: Counter = Counter()

    def create(self, **pedido):
        r = self.cliente.messages.create(**pedido)
        self.entrada += r.usage.input_tokens
        self.salida += r.usage.output_tokens
        self.modelos[r.model] += 1
        return r

    @property
    def usd(self) -> float:
        return (self.entrada * USD_POR_MILLON[0] + self.salida * USD_POR_MILLON[1]) / 1e6


def cargar(ruta: Path = CASOS) -> list[dict]:
    return yaml.safe_load(ruta.read_text("utf-8"))


def evaluar_caso(caso: dict, fuentes: dict[str, dict], peru, cliente) -> dict:
    """El camino que sigue una nota en filtrar.py: palabras clave y, si pasa, modelo."""
    fuente = fuentes[caso["fuente"]]
    nota = {"titulo": caso["titular"], "url": caso["url"], "fuente": caso["fuente"], "ia": fuente["recoleccion"]["ia"]}
    resultado, motivo = fl.juzgar(nota, fuente["tipo"], peru)
    fila = {**caso, "etapa": "palabras", "clase": None, "resultado": resultado, "motivo": motivo}
    if resultado != "candidata" or cliente is None:
        return fila
    try:
        clase, motivo = fl.preguntar(cliente, fl.para_modelo(caso["titular"], caso["url"], caso.get("fecha"), fuente))
    except anthropic.APIError as e:  # una falla de la API no es un error del filtro
        return {**fila, "etapa": "error", "resultado": None, "motivo": f"{type(e).__name__}: {' '.join(str(e).split())[:200]}"}
    return {**fila, "etapa": "modelo", "clase": clase, "resultado": fl.CLASES.get(clase, "duda"), "motivo": motivo}


def pasa(fila: dict) -> bool:
    return fila["resultado"] != "no"


def intervalo(k: int, n: int) -> tuple[float, float]:
    """Wilson al 95 %: con pocos casos, el porcentaje solo engaña."""
    if not n:
        return 0.0, 1.0
    z, p = 1.96, k / n
    centro, ancho = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centro - ancho) / (1 + z * z / n), (centro + ancho) / (1 + z * z / n)


def metricas(filas: list[dict]) -> dict[str, tuple[int, int]]:
    medidas = [f for f in filas if f["etapa"] != "error"]
    relevantes = [f for f in medidas if f["espera"] != "no"]
    ruido = [f for f in medidas if f["espera"] == "no" and f["resultado"] != "candidata"]  # sin modelo no hay veredicto
    return {"recuperadas": (sum(map(pasa, relevantes)), len(relevantes)),
            "descartadas": (sum(not pasa(f) for f in ruido), len(ruido))}


def informe(filas: list[dict], con_reserva: bool = False) -> str:
    """De la reserva solo da la cantidad: si se leen sus errores, al ajustar se termina memorizando."""
    partes = []
    for nombre, grupo in (("todos", filas), ("ajuste", [f for f in filas if f["grupo"] == "ajuste"]),
                          ("reserva", [f for f in filas if f["grupo"] == "reserva"])):
        for medida, (k, n) in metricas(grupo).items():
            if n:
                bajo, alto = intervalo(k, n)
                partes.append(f"{nombre:8} {medida}: {k}/{n} = {k / n:.1%} (entre {bajo:.0%} y {alto:.0%})")
    for titulo, malas in (("Perdidas", [f for f in filas if f["espera"] != "no" and f["resultado"] == "no"]),
                          ("De más", [f for f in filas if f["espera"] == "no" and f["resultado"] not in ("no", "candidata", None)]),
                          ("Sin medir", [f for f in filas if f["etapa"] == "error"])):
        partes.append(f"{titulo}: {len(malas)}")
        ver = [f for f in malas if con_reserva or f["grupo"] == "ajuste"]
        partes += [f"  {f['etapa']} | {f['clase'] or f['resultado']} | {f['titular']} | {f['motivo']}" for f in ver]
        if len(ver) < len(malas):
            partes.append(f"  … y {len(malas) - len(ver)} de la reserva")
    return "\n".join(partes)


def cumple(filas: list[dict]) -> bool:
    (k, n), (d, m) = metricas(filas).values()
    return k >= MINIMO_RECUPERADAS * n and d >= MINIMO_DESCARTADAS * m


def main() -> int:
    args = argparse.ArgumentParser(description="Mide el filtro de relevancia.")
    args.add_argument("--sin-modelo", action="store_true", help="solo las palabras clave, sin costo")
    args.add_argument("--repeticiones", type=int, default=1, help="veces que se pregunta cada titular")
    args.add_argument("--grupo", choices=("ajuste", "reserva"))
    args.add_argument("--ver-reserva", action="store_true", help="mostrar también los errores de la reserva")
    args.add_argument("--salida", type=Path, help="guardar cada respuesta como JSON, una por línea")
    a = args.parse_args()
    cliente = None
    if not a.sin_modelo:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            print("Falta ANTHROPIC_API_KEY. Con --sin-modelo se miden solo las palabras clave.")
            return 2
        cliente = Medidor(anthropic.Anthropic(timeout=60, max_retries=4))
    fuentes, peru = {f["slug"]: f for f in fl.rc.cargar_fuentes()}, fl.nombres_peruanos()
    casos = [c for c in cargar() if a.grupo in (None, c["grupo"])] * (a.repeticiones if cliente else 1)
    with ThreadPoolExecutor(4) as hilos:
        filas = list(hilos.map(lambda c: evaluar_caso(c, fuentes, peru, cliente), casos))
    if a.salida:
        a.salida.write_text("".join(json.dumps(f, ensure_ascii=False) + "\n" for f in filas), "utf-8")
    texto = informe(filas, a.ver_reserva).replace("::", " ").replace("##[", " ")  # órdenes de GitHub Actions; el título es ajeno
    print(texto)
    if cliente:
        print(f"Modelo que respondió: {dict(cliente.modelos)}. Tokens: {cliente.entrada} de entrada y {cliente.salida} de salida;"
              f" {cliente.usd:.4f} USD")
        if any(f["etapa"] == "error" for f in filas):
            print("Evaluación incompleta: hubo fallas de la API")
            return 2
    bien = cumple(filas)
    print("Cumple los mínimos" if bien else "NO cumple los mínimos")
    return 0 if bien else 1


if __name__ == "__main__":
    sys.exit(main())

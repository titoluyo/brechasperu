#!/usr/bin/env python3
"""Mide la agrupación con el registro: saca una nota de su ficha y mira si vuelve al mismo caso. Gratis.

Uso: python monitor/evaluar_agrupacion.py
Ver docs/agrupacion.md.
"""
from __future__ import annotations

import sys
from collections import Counter

import agrupar as ag


def solo(b: dict, ids: set[str]) -> dict | None:
    """La ficha con solo esas fuentes y lo que ellas respaldan."""
    def queda(xs: list[dict]) -> list[dict]:
        return [x for x in xs if any(r.split(".")[0] in ids for r in x["respaldo"])]

    if not (fuentes := [f for f in b["fuentes"] if f["id"] in ids]):
        return None
    hechos = queda(b["cronologia"])
    fechas = {h["fecha"] for h in hechos}
    respuesta = {k: v for k, v in b.get("respuesta_entidad", {}).items() if queda([v])}
    return {**b, "fuentes": fuentes, "cronologia": hechos, "datos_expuestos": queda(b["datos_expuestos"]), "afectados": queda(b["afectados"]),
            "respuesta_entidad": respuesta, "verificacion": {"estado": ag.ex.verificacion({"citas": [c for f in fuentes for c in f["citas"]]})[0]},
            "fechas": {k: v for k, v in b["fechas"].items() if k != "publicacion" and v in fechas}
            | {"publicacion": primera if (primera := b["fechas"]["publicacion"]) in fechas else min(f["fecha"] for f in fuentes)}}


def medir() -> list[dict]:
    entidades, brechas = ag.cargar("entidades"), ag.cargar("brechas")
    nombre = {e["slug"]: e["nombre"] for e in entidades}
    veces = Counter((b["entidad"], f["url"]) for b in brechas for f in b["fuentes"])
    filas = []
    for b in brechas:
        for f in b["fuentes"]:
            # Una nota que cuenta dos incidentes de la misma entidad sale del extractor como uno solo.
            if veces[b["entidad"], f["url"]] > 1:
                continue
            c = solo(b, {f["id"]})
            c["fechas"]["publicacion"] = f["fecha"]  # lo que pone el extractor
            otras = [x for x in brechas if x is not b]
            resto = solo(b, {x["id"] for x in b["fuentes"]} - {f["id"]})
            for espera, registro in (("nuevo", otras), *([(b["id"], [*otras, resto])] if resto else [])):
                d = ag.agrupar([(1, 0, nombre[b["entidad"]], c)], entidades, registro)[0]["decision"]
                bien = d.decision == "nuevo" if espera == "nuevo" else d.decision in ("novedad", "duplicado") and d.brecha == espera
                filas.append({"nota": f["url"], "ficha": b["id"], "fuente": f["fuente"], "espera": espera, "sale": d.decision, "brecha": d.brecha,
                              "motivo": d.motivo, "resultado": "bien" if bien else "revisar" if d.decision == "revisar" else "mal"})
    return filas


def cumple(filas: list[dict]) -> bool:
    """Ningún caso nuevo perdido dentro de otro, y 3 de cada 4 notas de vuelta en su ficha sin preguntar."""
    vuelven = [x for x in filas if x["espera"] != "nuevo"]
    return (not any(x["resultado"] == "mal" for x in filas if x["espera"] == "nuevo")
            and sum(x["resultado"] == "bien" for x in vuelven) >= 0.75 * len(vuelven))


def main() -> int:
    filas = medir()
    for x in filas:
        if x["resultado"] != "bien":
            print(f"{x['resultado']:7} {x['ficha']} | {x['fuente']} | se espera {x['espera']}, sale {x['sale']} {x['brecha']}: {x['motivo']}")
    for que, grupo in (("del mismo caso", [x for x in filas if x["espera"] != "nuevo"]), ("de un caso nuevo", [x for x in filas if x["espera"] == "nuevo"])):
        print(f"Notas {que}: {len(grupo)}. " + ", ".join(f"{n} {r}" for r, n in Counter(x["resultado"] for x in grupo).most_common()))
    print("Cumple los mínimos" if cumple(filas) else "NO cumple los mínimos")
    return 0 if cumple(filas) else 1


if __name__ == "__main__":
    sys.exit(main())

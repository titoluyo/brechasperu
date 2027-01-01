#!/usr/bin/env python3
"""Calcula los puntajes de las fichas. La metodología está en docs/puntajes.md.

Las funciones son puras: reciben la ficha y las taxonomías, y no leen ni escriben nada.
Uso: python scripts/puntajes.py [raiz] > puntajes.json
"""
from __future__ import annotations

import calendar
import json
import sys
from datetime import date
from math import prod
from pathlib import Path

VERSION = 2

NIVELES_RIESGO = ("bajo", "medio", "alto", "muy_alto")
ROLES_CONFIRMAN = {"entidad", "entidad_relacionada", "autoridad"}

PESOS = {
    "rapidez": 30,
    "reconocimiento": 20,
    "aviso_directo_afectados": 15,
    "detalle": 15,
    "medidas": 10,
    "seguimiento": 10,
}
VALOR = {"hecho": 1.0, "parcial": 0.5, "ausente": 0.0}
# (días como máximo, valor). Dos días es el plazo de 48 horas medido con fechas sin hora.
TRAMOS_RAPIDEZ = ((2, 1.0), (7, 0.7), (30, 0.4), (90, 0.2))
COBERTURA_MINIMA = 50
COBERTURA_COMPARABLE = 70

TOPE_ATACANTE = 0.25
CONFIANZA_MAXIMA = 0.99


def citas_de(brecha: dict) -> dict[str, dict]:
    return {
        f"{f['id']}.{c['id']}": {"rol": c["emisor"]["rol"], "postura": c["postura"], "fuente": f["fuente"], "fecha": f["fecha"]}
        for f in brecha["fuentes"] for c in f["citas"]
    }


def _respaldo(roles: set[str], estado: str) -> str:
    """Quién sostiene un dato: confirmado, reportado o afirmado_por_atacante."""
    if roles & ROLES_CONFIRMAN:
        return "confirmado"
    if roles - {"atacante"}:
        return "confirmado" if estado == "verificado" else "reportado"
    return "afirmado_por_atacante"


def _es_firme(brecha: dict, tax: dict) -> bool:
    return bool(tax["verificacion"][brecha["verificacion"]["estado"]].get("firme"))


def riesgo(brecha: dict, tax: dict) -> dict:
    """Nivel más alto entre los datos expuestos, separando lo confirmado de lo que no lo está."""
    estado = brecha["verificacion"]["estado"]
    if estado == "desmentido":
        return {"confirmado": None, "potencial": None}
    citas, firme = citas_de(brecha), _es_firme(brecha, tax)
    todos, confirmados = [], []
    for d in brecha["datos_expuestos"]:
        nivel = NIVELES_RIESGO.index(tax["tipo_dato"][d["tipo"]]["riesgo"])
        todos.append(nivel)
        if firme and _respaldo({citas[r]["rol"] for r in d["respaldo"]}, estado) == "confirmado":
            confirmados.append(nivel)
    confirmado = max(confirmados, default=None)
    potencial = max(todos, default=None)
    return {
        "confirmado": None if confirmado is None else NIVELES_RIESGO[confirmado],
        # Solo se informa cuando agrega algo a lo confirmado.
        "potencial": None if potencial is None or potencial == confirmado else NIVELES_RIESGO[potencial],
    }


def nivel_escala(personas: int) -> int:
    """1: menos de 100 … 6: menos de 10 millones, 7: 10 millones o más."""
    return min(max(len(str(personas)) - 1, 1), 7)


def escala(brecha: dict, tax: dict) -> dict:
    """Usa la cifra mejor respaldada; entre iguales, la más reciente y luego la mayor."""
    estado = brecha["verificacion"]["estado"]
    nada = {"nivel": 0, "cifra": None, "respaldo": None}
    if estado == "desmentido":
        return nada
    citas, firme = citas_de(brecha), _es_firme(brecha, tax)
    orden = ("afirmado_por_atacante", "reportado", "confirmado")
    candidatas = []
    for a in brecha["afectados"]:
        if a["unidad"] != "personas":
            continue
        respaldo = _respaldo({citas[r]["rol"] for r in a["respaldo"]}, estado)
        if respaldo == "confirmado" and not firme:
            respaldo = "reportado"
        reciente = max(citas[r]["fecha"] for r in a["respaldo"])
        candidatas.append((orden.index(respaldo), reciente, a["cifra"], respaldo))
    if not candidatas:
        return nada
    *_, cifra, respaldo = max(candidatas)
    return {"nivel": nivel_escala(cifra), "cifra": cifra, "respaldo": respaldo}


def _rango(fecha: str) -> tuple[date, date]:
    """Primer y último día posibles de una fecha que puede ser solo año o mes."""
    partes = [int(p) for p in fecha.split("-")]
    if len(partes) == 3:
        return (date(*partes),) * 2
    anio, mes_a, mes_b = partes[0], partes[1] if len(partes) == 2 else 1, partes[1] if len(partes) == 2 else 12
    return date(anio, mes_a, 1), date(anio, mes_b, calendar.monthrange(anio, mes_b)[1])


def _tramo(dias: int) -> float:
    return next((v for maximo, v in TRAMOS_RAPIDEZ if dias <= maximo), 0.0)


def rapidez(fechas: dict) -> float | None:
    """Demora entre la detección y el aviso público. None si las fechas no permiten decidir."""
    aviso = fechas.get("aviso_publico")
    if not aviso:
        return None
    aviso_min, aviso_max = _rango(aviso)
    if deteccion := fechas.get("deteccion"):
        det_min, det_max = _rango(deteccion)
        rapido = _tramo(max((aviso_min - det_max).days, 0))
        lento = _tramo((aviso_max - det_min).days)
        return rapido if rapido == lento else None
    # Sin fecha de detección solo se puede acreditar rapidez: nadie detecta antes del incidente.
    # Una demora larga no prueba nada, porque la entidad pudo enterarse tarde.
    if incidente := fechas.get("incidente"):
        if (aviso_max - _rango(incidente)[0]).days <= TRAMOS_RAPIDEZ[0][0]:
            return 1.0
    return None


def comunicacion(brecha: dict, tax: dict) -> dict:
    """Cómo respondió la entidad, de 0 a 100. Solo se evalúan casos confirmados."""
    vacio = {"puntaje": None, "minimo": None, "maximo": None, "cobertura": 0, "comparable": False, "componentes": {}}
    if not _es_firme(brecha, tax):
        return {**vacio, "motivo": "caso_no_confirmado"}
    respuesta = brecha.get("respuesta_entidad", {})
    valores = {k: VALOR[respuesta[k]["valor"]] if k in respuesta else None for k in PESOS}
    valores["rapidez"] = rapidez(brecha["fechas"])
    if "comunicado_publico" in respuesta:
        valores["reconocimiento"] = VALOR[respuesta["comunicado_publico"]["valor"]]
        nego = respuesta.get("nego_y_luego_admitio", {}).get("valor", "ausente")
        valores["reconocimiento"] *= {"ausente": 1.0, "parcial": 0.5, "hecho": 0.25}[nego]
    conocidos = {k: v for k, v in valores.items() if v is not None}
    cobertura = sum(PESOS[k] for k in conocidos)
    puntos = sum(PESOS[k] * v for k, v in conocidos.items())
    suficiente = cobertura >= COBERTURA_MINIMA
    return {
        "puntaje": _entero(100 * puntos / cobertura) if suficiente else None,
        "minimo": _entero(puntos),
        "maximo": _entero(puntos + 100 - cobertura),
        "cobertura": cobertura,
        "comparable": cobertura >= COBERTURA_COMPARABLE,
        "componentes": valores,
        "motivo": None if suficiente else "datos_insuficientes",
    }


def confianza(brecha: dict, puntaje_fuente: dict[str, float]) -> float | None:
    """Qué tan establecido está que el incidente ocurrió, de 0 a 0,99. None si ninguna cita lo afirma.

    puntaje_fuente: confianza de cada fuente, inicial o ya ajustada por su reputación.
    """
    por_fuente: dict[str, set[str]] = {}
    for c in citas_de(brecha).values():
        # Negar el incidente o dar contexto no es evidencia de que ocurrió.
        if c["postura"] == "afirma":
            por_fuente.setdefault(c["fuente"], set()).add(c["rol"])
    if not por_fuente:
        return None
    # Varias notas del mismo medio cuentan una vez.
    firmes = [puntaje_fuente[f] for f, roles in por_fuente.items() if roles - {"atacante"}]
    # Un medio que solo recoge al atacante prueba que la afirmación existe, no que sea cierta,
    # y que la recojan muchos medios no la vuelve independiente.
    solo_atacante = [min(puntaje_fuente[f], TOPE_ATACANTE) for f, roles in por_fuente.items() if roles == {"atacante"}]
    partes = firmes + ([max(solo_atacante)] if solo_atacante else [])
    return round(min(1 - prod(1 - p for p in partes), CONFIANZA_MAXIMA), 2)


def _entero(x: float) -> int:
    return int(x + 0.5)


def puntuar(brecha: dict, tax: dict, puntaje_fuente: dict[str, float]) -> dict:
    return {
        "riesgo": riesgo(brecha, tax),
        "escala": escala(brecha, tax),
        "comunicacion": comunicacion(brecha, tax),
        "confianza": confianza(brecha, puntaje_fuente),
    }


def puntuar_registro(raiz: Path) -> dict:
    from validar import Validador

    v = Validador(raiz)
    res = v.validar()
    if res.errores:
        raise ValueError("el registro tiene errores; ejecuta scripts/validar.py")
    base = {s: v.tax["nivel_fuente"][f["nivel_base"]]["puntaje_base"] for s, f in v.datos["fuente"].items()}
    return {
        "version": VERSION,
        # La página pública de método lee los pesos de aquí, para no repetirlos a mano.
        "metodo": {
            "pesos": PESOS,
            "tramos_rapidez": TRAMOS_RAPIDEZ,
            "cobertura_minima": COBERTURA_MINIMA,
            "cobertura_comparable": COBERTURA_COMPARABLE,
        },
        "brechas": {
            i: {"estado_editorial": b["estado_editorial"], **puntuar(b, v.tax, base)}
            for i, b in v.datos["brecha"].items()
        },
    }


if __name__ == "__main__":
    raiz = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    try:
        print(json.dumps(puntuar_registro(raiz), ensure_ascii=False, indent=2))
    except ValueError as e:
        sys.exit(f"ERROR  {e}")

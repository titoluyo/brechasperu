"""Escribe fichas en YAML con el estilo de data/brechas/ y agrega notas a una ficha sin tocar el resto del archivo."""
from __future__ import annotations

import copy
import re
import textwrap

import yaml

import extraer as ex
import recolectar as rc
import validar as va

ORDEN = ("version_esquema", "id", "estado_editorial", "entidad", "entidades_relacionadas", "titulo", "resumen", "fechas", "datos_expuestos",
         "afectados", "vector", "verificacion", "respuesta_entidad", "contraste", "descargos", "sanciones", "cronologia", "correcciones", "fuentes")
ORDEN_CITA = ("id", "texto", "tipo", "postura", "emisor")
EN_LINEA = {"datos_expuestos", "afectados", "entidades_relacionadas"}  # {tipo: dni, respaldo: [f1.c1]}


class _Linea(dict):
    """Un mapa que se escribe entre llaves, en una línea."""


class _Comillas(str):
    """Un texto que siempre va entre comillas."""


class _Escritor(yaml.SafeDumper):
    # Las mismas reglas con que se lee: una fecha es texto y no necesita comillas.
    yaml_implicit_resolvers = va.Cargador.yaml_implicit_resolvers

    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)

    def ignore_aliases(self, data):
        return True


_Escritor.add_representer(_Linea, lambda d, x: d.represent_mapping("tag:yaml.org,2002:map", x.items(), flow_style=True))
_Escritor.add_representer(_Comillas, lambda d, x: d.represent_scalar("tag:yaml.org,2002:str", str(x), style='"'))
_Escritor.add_representer(list, lambda d, x: d.represent_sequence("tag:yaml.org,2002:seq", x, flow_style=all(isinstance(i, str) for i in x)))


def _estilo(clave: str, v):
    if clave in EN_LINEA:
        return [_Linea(x) for x in v]
    if clave == "vector" and v:
        return _Linea(v)
    if clave == "respuesta_entidad":
        return {k: _Linea(x) for k, x in v.items()}
    if clave == "fuentes":
        return [{**f, "titulo": _Comillas(f["titulo"]),
                 "citas": [{k: _Comillas(c[k]) if k == "texto" else _Linea(c[k]) if k == "emisor" else c[k] for k in ORDEN_CITA} for c in f["citas"]]}
                for f in v]
    return v


def _bloque(clave: str, v) -> str:
    if clave == "resumen":
        cuerpo = textwrap.fill(" ".join(v.split()), 108, break_long_words=False, break_on_hyphens=False)
        return "resumen: >-\n" + textwrap.indent(cuerpo, "  ") + "\n"
    return yaml.dump({clave: _estilo(clave, v)}, Dumper=_Escritor, allow_unicode=True, sort_keys=False, width=10**6)


def leer(texto: str) -> dict:
    return yaml.load(texto, Loader=va.Cargador)


def a_yaml(b: dict) -> str:
    texto = "".join(_bloque(k, b[k]) for k in (*ORDEN, *(k for k in b if k not in ORDEN)) if k in b)
    if leer(texto) != b:  # un texto raro que no sobrevive al viaje no debe cambiar en silencio
        raise ValueError("la ficha no se puede escribir en YAML sin alterarla")
    return texto


# --- unir ----------------------------------------------------------------------


def _siguiente(b: dict) -> int:
    return 1 + max(int(f["id"][1:]) for f in b["fuentes"])


def unir(b: dict, nota: dict, propia: bool) -> dict:
    """La ficha con una nota más. En una ficha del registro (propia=False) solo agrega; lo escrito por una persona queda igual."""
    b, nota = copy.deepcopy(b), copy.deepcopy(nota)
    fid = f"f{_siguiente(b)}"
    (fuente,) = nota["fuentes"]
    citas = {f"{fid}.{c['id']}": c for c in fuente["citas"]}

    def r(x: dict) -> dict:
        return {**x, "respaldo": [f"{fid}.{i.split('.')[1]}" for i in x["respaldo"]]}

    b["fuentes"].append({**fuente, "id": fid})
    for clave, igual in (("datos_expuestos", "tipo"), ("afectados", "cifra")):
        for x in map(r, nota[clave]):
            previo = next((y for y in b[clave] if y[igual] == x[igual]), None)
            if previo is None:
                b[clave].append(x)
            elif propia:
                previo["respaldo"] += x["respaldo"]
    if nota.get("vector") and not b.get("vector"):
        b["vector"] = r(nota["vector"])
    hechos = [r(h) for h in nota["cronologia"]]
    for k, v in nota["fechas"].items():
        if v and k != "publicacion" and not b["fechas"].get(k):
            b["fechas"][k] = v
    for h in hechos:
        if h["fecha"] not in {x["fecha"] for x in b["cronologia"]}:
            # Después de los hechos con fecha igual o anterior, sin mover los que ya están.
            i = sum(x["fecha"][:len(h["fecha"])] <= h["fecha"][:len(x["fecha"])] for x in b["cronologia"])
            b["cronologia"].insert(i, h)
    for k, x in nota.get("respuesta_entidad", {}).items():
        b.setdefault("respuesta_entidad", {}).setdefault(k, r(x))
    if propia:
        b["fechas"]["publicacion"] = min(b["fechas"]["publicacion"], nota["fechas"]["publicacion"])
        b["id"] = f"{b['entidad']}-{b['fechas']['publicacion']}"
    nuevo, _ = ex.verificacion({"citas": list(citas.values())})
    if propia or (nuevo in va.ESTADOS_RESUELTOS and b["verificacion"]["estado"] not in va.ESTADOS_RESUELTOS):
        todas = [{**c, "id": f"{f['id']}.{c['id']}"} for f in b["fuentes"] for c in f["citas"]]
        estado, sostienen = ex.verificacion({"citas": todas})
        b["verificacion"] = ex.bloque_verificacion(estado, sostienen, nota["verificacion"]["fecha"])
    return b


# --- editar sin reescribir -----------------------------------------------------


def _limites(texto: str, clave: str) -> tuple[int, int] | None:
    """Dónde empieza y termina el bloque de una clave de primer nivel."""
    if not (m := re.search(rf"^{clave}:.*\n(?:(?:[ \t].*|#.*)?\n)*", texto, re.M)):
        return None
    return m.start(), m.end()


def _items(bloque: str) -> list[int]:
    return [m.start() for m in re.finditer(r"^  - ", bloque, re.M)]


def editar(texto: str, final: dict) -> str:
    """El archivo con lo que le falta para ser `final`. Cambia solo los bloques necesarios y, en una lista, solo inserta."""
    actual = leer(texto)
    if not texto.endswith("\n"):
        texto += "\n"
    for clave in [k for k in ORDEN if k in final and final[k] != actual.get(k)]:
        nuevo = _bloque(clave, final[clave])
        if (donde := _limites(texto, clave)) is None:
            siguiente = next(k for k in ORDEN[ORDEN.index(clave) + 1:] if _limites(texto, k))
            i = _limites(texto, siguiente)[0]
            texto = texto[:i] + nuevo + texto[i:]
            continue
        a, z = donde
        viejo, antes, despues = texto[a:z], actual[clave], final[clave]
        if isinstance(antes, list) and antes and [x for x in despues if x in antes] == antes and len(_items(viejo)) == len(antes):
            # De atrás hacia adelante, para que los lugares no se corran.
            cortes_v, cortes_n = [*_items(viejo), len(viejo)], [*_items(nuevo), len(nuevo)]
            pos = len(antes)
            for i in range(len(despues) - 1, -1, -1):
                if despues[i] in antes:
                    pos -= 1
                else:
                    viejo = viejo[:cortes_v[pos]] + nuevo[cortes_n[i]:cortes_n[i + 1]] + viejo[cortes_v[pos]:]
            nuevo = viejo
        elif isinstance(antes, dict) and clave in ("fechas", "respuesta_entidad") and all(antes[k] == despues.get(k) or antes[k] is None for k in antes):
            for linea in nuevo.splitlines(keepends=True)[1:]:
                k = linea.split(":")[0].strip()
                if k not in antes:
                    viejo += linea
                elif antes[k] != despues[k]:
                    viejo = re.sub(rf"^  {k}:.*\n", lambda _: linea, viejo, flags=re.M)
            nuevo = viejo
        texto = texto[:a] + nuevo + texto[z:]
    return texto if leer(texto) == final else a_yaml(final)

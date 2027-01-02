#!/usr/bin/env python3
"""Valida el registro de data/ contra schemas/ y las reglas que un esquema no puede expresar.

Uso: python scripts/validar.py [raiz]
Sale con 1 si hay errores. Los avisos no bloquean: piden una lectura humana.
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit

import yaml
from jsonschema import Draft202012Validator, FormatChecker

CARPETAS = {
    "taxonomia": "taxonomias",
    "entidad": "entidades",
    "fuente": "fuentes",
    "brecha": "brechas",
}
ESTADOS_RESUELTOS = {"confirmado_entidad", "confirmado_autoridad", "verificado", "desmentido"}
DIAS_MAX_REVISION = 30
NIVELES_DEBILES = {"d", "e"}

# Identificadores de personas que nunca deben entrar al registro.
IDENTIFICADORES = {
    "un correo electrónico": re.compile(r"[\w.+-]+@[\w-]+\.\w+"),
    "un número de 8 dígitos (¿DNI?)": re.compile(r"(?<![\d.,])\d{8}(?![\d.,]*\d)"),
    "un celular": re.compile(r"(?<!\d)(?:\+?51[ -]?)?9\d{2}[ -]?\d{3}[ -]?\d{3}(?!\d)"),
    "un número largo (¿tarjeta o cuenta?)": re.compile(r"(?<!\d)\d(?:[ -]?\d){12,19}(?!\d)"),
    "un enlace .onion": re.compile(r"\.onion\b"),
}
# El título de un desmentido abre con quién desmiente.
ABRE_DESMINTIENDO = re.compile(r"^[^,;:()]{2,80}? desmiente ")
# Giros que la sección 11 del plan desaconseja en texto propio.
REDACCION = {
    "condicional sin atribuir": re.compile(r"\bhabr[ií]an?\b", re.I),
    "«por confirmar» no dice quién falta": re.compile(r"\bpor confirmar\b", re.I),
    "calificación legal propia": re.compile(r"\bincumpli(?:ó|eron|miento)\b", re.I),
    "valoración": re.compile(r"\b(?:grave|escándalo|negligen\w+|irresponsab\w+)\b", re.I),
}


class Cargador(yaml.SafeLoader):
    """YAML sin sorpresas: fechas como texto, solo true/false booleanos, sin claves repetidas."""

    yaml_implicit_resolvers = {
        k: [r for r in v if r[0] not in ("tag:yaml.org,2002:timestamp", "tag:yaml.org,2002:bool")]
        for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()
    }

    def construct_mapping(self, node, deep=False):
        vistas = set()
        for clave, _ in node.value:
            if clave.value in vistas:
                raise yaml.constructor.ConstructorError(
                    None, None, f"clave repetida «{clave.value}»", clave.start_mark
                )
            vistas.add(clave.value)
        return super().construct_mapping(node, deep)


Cargador.add_implicit_resolver(
    "tag:yaml.org,2002:bool", re.compile(r"^(?:true|false)$"), list("tf")
)


@dataclass
class Resultado:
    errores: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    conteo: dict[str, int] = field(default_factory=dict)


def ruc_valido(ruc: str) -> bool:
    suma = sum(int(d) * p for d, p in zip(ruc, (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)))
    return (11 - suma % 11) % 10 == int(ruc[10])


def _dominio_de(url: str, dominios: list[str]) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return any(host == d or host.endswith("." + d) for d in dominios)


def _textos(nodo, ruta=""):
    """Recorre los textos de una ficha, sin URL."""
    if isinstance(nodo, dict):
        for k, v in nodo.items():
            if k not in ("url", "resolucion_url"):
                yield from _textos(v, f"{ruta}.{k}" if ruta else k)
    elif isinstance(nodo, list):
        for i, v in enumerate(nodo):
            yield from _textos(v, f"{ruta}[{i}]")
    elif isinstance(nodo, str):
        yield ruta, nodo


def _respaldos(nodo, ruta=""):
    if isinstance(nodo, dict):
        for k, v in nodo.items():
            if k == "respaldo":
                yield ruta, v
            else:
                yield from _respaldos(v, f"{ruta}.{k}" if ruta else k)
    elif isinstance(nodo, list):
        for i, v in enumerate(nodo):
            yield from _respaldos(v, f"{ruta}[{i}]")


class Validador:
    def __init__(self, raiz: Path, hoy: date | None = None):
        self.raiz = raiz
        self.hoy = hoy or date.today()
        self.res = Resultado()
        self.datos: dict[str, dict[str, dict]] = {}
        self.tax: dict[str, dict[str, dict]] = {}

    def validar(self) -> Resultado:
        for tipo, carpeta in CARPETAS.items():
            self.datos[tipo] = self._cargar(tipo, self.raiz / "data" / carpeta)
            self.res.conteo[carpeta] = len(self.datos[tipo])
        for nombre, doc in self.datos["taxonomia"].items():
            self._unicos(f"taxonomias/{nombre}", [t["id"] for t in doc["terminos"]], "término")
            self.tax[nombre] = {t["id"]: t for t in doc["terminos"]}
        for slug, e in self.datos["entidad"].items():
            self._entidad(slug, e)
        for slug, f in self.datos["fuente"].items():
            self._fuente(f"fuentes/{slug}", f)
        for id_, b in self.datos["brecha"].items():
            self._brecha(f"brechas/{id_}", b)
        return self.res

    # --- carga -----------------------------------------------------------------

    def _cargar(self, tipo: str, carpeta: Path) -> dict[str, dict]:
        esquema = json.loads((self.raiz / "schemas" / f"{tipo}.schema.json").read_text("utf-8"))
        validador = Draft202012Validator(esquema, format_checker=FormatChecker())
        clave = {"taxonomia": "taxonomia", "brecha": "id"}.get(tipo, "slug")
        buenos = {}
        for ruta in sorted(carpeta.iterdir()) if carpeta.is_dir() else []:
            donde = f"{carpeta.name}/{ruta.stem}"
            if ruta.suffix != ".yaml":
                self._error(f"{carpeta.name}/{ruta.name}", "solo se admiten archivos .yaml")
                continue
            try:
                doc = yaml.load(ruta.read_text("utf-8"), Loader=Cargador)
            except (yaml.YAMLError, UnicodeDecodeError) as e:
                self._error(donde, f"YAML inválido: {' '.join(str(e).split())}")
                continue
            fallos = sorted(validador.iter_errors(doc), key=lambda e: e.json_path)
            for f in fallos:
                self._error(donde, f"{f.json_path}: {f.message}")
            if fallos:
                continue
            if doc[clave] != ruta.stem:
                self._error(donde, f"{clave} «{doc[clave]}» no coincide con el nombre del archivo")
            buenos[ruta.stem] = doc
        return buenos

    # --- reglas ----------------------------------------------------------------

    def _entidad(self, slug: str, e: dict) -> None:
        donde = f"entidades/{slug}"
        self._termino(donde, "sector", e["sector"])
        if "departamento" in e:
            self._termino(donde, "departamento", e["departamento"])
        if e.get("ruc") and not ruc_valido(e["ruc"]):
            self._error(donde, "el dígito verificador del RUC no es correcto")
        if "matriz" in e:
            self._existe(donde, "entidad", e["matriz"])

    def _fuente(self, donde: str, f: dict) -> None:
        self._termino(donde, "tipo_fuente", f["tipo"])
        self._termino(donde, "nivel_fuente", f["nivel_base"])
        r = f.get("recoleccion", {})
        if "endpoint" in r and not _dominio_de(r["endpoint"], f["dominios"]):
            self._error(donde, "el endpoint no pertenece a los dominios de la fuente")
        if r.get("comprobado", "") > self.hoy.isoformat():
            self._error(donde, "recoleccion.comprobado está en el futuro")

    def _brecha(self, donde: str, b: dict) -> None:
        if b["id"] != f"{b['entidad']}-{b['fechas']['publicacion']}":
            self._error(donde, "id debe ser <entidad>-<fechas.publicacion>")
        entidad = self._existe(donde, "entidad", b["entidad"])
        if "retiro" in b and b["estado_editorial"] != "retirado":
            self._error(donde, "lleva retiro, pero no está retirada")
        if "retiro" in b and entidad:
            # El motivo se publica: no puede repetir a quién se acusaba.
            nombres = [b["entidad"], entidad["nombre"], *entidad.get("alias", [])]
            if any(re.search(rf"\b{re.escape(n)}\b", b["retiro"]["motivo"], re.I) for n in nombres):
                self._error(donde, "retiro.motivo no debe nombrar a la entidad")
            if b["retiro"]["fecha"] > self.hoy.isoformat():
                self._error(donde, "retiro.fecha está en el futuro")
        for r in b.get("entidades_relacionadas", []):
            self._existe(donde, "entidad", r["entidad"])
            self._termino(donde, "rol_relacion", r["rol"])
        for d in b["datos_expuestos"]:
            self._termino(donde, "tipo_dato", d["tipo"])
        self._unicos(donde, [d["tipo"] for d in b["datos_expuestos"]], "tipo de dato")
        if b.get("vector"):
            self._termino(donde, "vector", b["vector"]["tipo"])

        citas = self._fuentes(donde, b)
        for ruta, refs in _respaldos(b):
            for ref in refs:
                if ref not in citas:
                    self._error(donde, f"{ruta}: la cita {ref} no existe")
        self._verificacion(donde, b, citas)
        self._fechas(donde, b)
        self._texto(donde, b)

    def _fuentes(self, donde: str, b: dict) -> dict[str, dict]:
        citas = {}
        self._unicos(donde, [f["id"] for f in b["fuentes"]], "fuente")
        self._unicos(donde, [f["url"] for f in b["fuentes"]], "URL de fuente")
        for f in b["fuentes"]:
            self._unicos(donde, [c["id"] for c in f["citas"]], f"cita en {f['id']}")
            fuente = self._existe(donde, "fuente", f["fuente"])
            if fuente and not _dominio_de(f["url"], fuente["dominios"]):
                self._error(donde, f"{f['id']}: la URL no pertenece a {f['fuente']}")
            for c in f["citas"]:
                self._termino(donde, "rol_emisor", c["emisor"]["rol"])
                citas[f"{f['id']}.{c['id']}"] = c
        return citas

    def _verificacion(self, donde: str, b: dict, citas: dict[str, dict]) -> None:
        v = b["verificacion"]
        estado = self._termino(donde, "verificacion", v["estado"])
        if not estado:
            return
        roles = {citas[r]["emisor"]["rol"] for r in v.get("respaldo", []) if r in citas}
        exigido = estado.get("exige_rol")
        if exigido and exigido not in roles:
            self._error(donde, f"verificacion: «{v['estado']}» exige en respaldo una cita con rol {exigido}")
        if exigido in roles:
            postura = "niega" if v["estado"] == "desmentido" else "afirma"
            if not any(citas[r]["emisor"]["rol"] == exigido and citas[r]["postura"] == postura
                       for r in v["respaldo"] if r in citas):
                self._error(donde, f"verificacion: «{v['estado']}» exige que esa cita de {exigido} tenga postura {postura}")
        if v["estado"] == "afirmado_por_atacante":
            for ref, c in citas.items():
                if c["postura"] == "afirma" and c["emisor"]["rol"] != "atacante":
                    self._error(donde, f"verificacion: solo lo afirma el atacante, pero {ref} ({c['emisor']['rol']}) tiene postura afirma")
        if v["estado"] == "verificado" and not b.get("contraste"):
            self._error(donde, "verificacion: «verificado» exige describir el contraste realizado")
        if v["estado"] not in ESTADOS_RESUELTOS:
            if not v.get("falta_confirmar"):
                self._error(donde, "verificacion: falta indicar en falta_confirmar quién no ha confirmado")
            if "proxima_revision" not in v:
                self._error(donde, "verificacion: un caso sin resolver exige proxima_revision")
            else:
                evaluado, proxima = (date.fromisoformat(v[k]) for k in ("fecha", "proxima_revision"))
                if not evaluado < proxima <= evaluado + timedelta(days=DIAS_MAX_REVISION):
                    self._error(donde, f"verificacion: proxima_revision debe caer en los {DIAS_MAX_REVISION} días siguientes a fecha")
                elif proxima < self.hoy and b["estado_editorial"] == "publicado":
                    self._aviso(donde, f"revisión vencida el {proxima}")

        if b["estado_editorial"] == "publicado" and not estado.get("firme"):
            niveles = {
                self.datos["fuente"][f["fuente"]]["nivel_base"]
                for f in b["fuentes"] if f["fuente"] in self.datos["fuente"]
            }
            if niveles and niveles <= NIVELES_DEBILES:
                self._error(donde, "no se publica un caso sin confirmar que solo tiene fuentes de nivel D o E")

    def _fechas(self, donde: str, b: dict) -> None:
        fechas = b["fechas"]
        hechos = {h["fecha"] for h in b["cronologia"]}
        for k, v in fechas.items():
            if v and k != "publicacion" and v not in hechos:
                self._error(donde, f"fechas.{k}: ningún hecho de la cronología respalda {v}")
        # Compara solo hasta la precisión común: 2025-03 no contradice a 2025-03-15.
        orden = [(k, fechas[k]) for k in ("incidente", "deteccion", "aviso_publico") if fechas.get(k)]
        orden += [(k, fechas[k]) for k in ("aviso_afectados", "aviso_anpd") if fechas.get(k)]
        base = [p for p in orden if p[0] in ("incidente", "deteccion")]
        for i, (ka, a) in enumerate(base):
            for kb, c in orden[i + 1:]:
                n = min(len(a), len(c))
                if a[:n] > c[:n]:
                    self._error(donde, f"fechas: {ka} ({a}) es posterior a {kb} ({c})")
        cron = [h["fecha"] for h in b["cronologia"]]
        if any(x[: min(len(x), len(y))] > y[: min(len(x), len(y))] for x, y in zip(cron, cron[1:])):
            self._error(donde, "la cronología no está en orden")

        propias = [("verificacion.fecha", b["verificacion"]["fecha"])]
        propias += [(f"fechas.{k}", v) for k, v in fechas.items() if v]
        propias += [(f"{f['id']}.fecha", f["fecha"]) for f in b["fuentes"]]
        propias += [("cronologia", f) for f in cron]
        for k, v in propias:
            try:
                date.fromisoformat((v + "-01-01")[:10] if len(v) == 4 else (v + "-01")[:10])
            except ValueError:
                self._error(donde, f"{k}: la fecha {v} no existe")
                continue
            # Un día de margen: el autor puede estar en otro huso horario que el CI.
            limite = (self.hoy + timedelta(days=1)).isoformat()
            if v > limite[: len(v)]:
                self._error(donde, f"{k}: {v} está en el futuro")

    def _texto(self, donde: str, b: dict) -> None:
        for ruta, t in _textos(b):
            for nombre, patron in IDENTIFICADORES.items():
                if patron.search(t):
                    self._error(donde, f"{ruta}: parece contener {nombre}")
        propios = [("titulo", b["titulo"]), ("resumen", b["resumen"])]
        propios += [(f"cronologia[{i}]", h["hecho"]) for i, h in enumerate(b["cronologia"])]
        if b["estado_editorial"] == "publicado":
            estado = b["verificacion"]["estado"]
            if estado == "desmentido" and not ABRE_DESMINTIENDO.match(b["titulo"]):
                self._error(donde, "titulo: un caso desmentido abre con «[Entidad] desmiente …»")
            if estado == "afirmado_por_atacante" and re.search(r"brecha", b["titulo"], re.I):
                self._error(donde, "titulo: no puede decir «brecha» si solo lo afirma el atacante")
        for ruta, t in propios:
            for nombre, patron in REDACCION.items():
                if m := patron.search(t):
                    self._aviso(donde, f"{ruta}: «{m.group()}» — {nombre}")

    # --- utilidades --------------------------------------------------------------

    def _termino(self, donde: str, taxonomia: str, valor: str) -> dict | None:
        termino = self.tax.get(taxonomia, {}).get(valor)
        if termino is None:
            self._error(donde, f"«{valor}» no está en la taxonomía {taxonomia}")
        return termino

    def _existe(self, donde: str, tipo: str, slug: str) -> dict | None:
        doc = self.datos[tipo].get(slug)
        if doc is None:
            self._error(donde, f"la {tipo} «{slug}» no existe o no es válida")
        return doc

    def _unicos(self, donde: str, valores: list[str], que: str) -> None:
        for v in sorted({v for v in valores if valores.count(v) > 1}):
            self._error(donde, f"{que} repetido: {v}")

    def _error(self, donde: str, msg: str) -> None:
        self.res.errores.append(f"{donde}: {msg}")

    def _aviso(self, donde: str, msg: str) -> None:
        self.res.avisos.append(f"{donde}: {msg}")


def main() -> int:
    raiz = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    res = Validador(raiz).validar()
    for a in res.avisos:
        print(f"AVISO  {a}")
    for e in res.errores:
        print(f"ERROR  {e}")
    print(", ".join(f"{n} {c}" for c, n in res.conteo.items()) + f" — {len(res.errores)} errores, {len(res.avisos)} avisos")
    return 1 if res.errores else 0


if __name__ == "__main__":
    sys.exit(main())

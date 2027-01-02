import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import puntajes as p  # noqa: E402
from validar import Validador  # noqa: E402

_v = Validador(RAIZ)
_v.validar()
TAX = _v.tax
FUENTES = {"oficial": 0.95, "medio-1": 0.80, "medio-2": 0.80, "blog": 0.40}


def caso(estado="confirmado_entidad", citas=(("medio-1", "entidad"),), **campos):
    """Ficha mínima. La cita n.º i de `citas` (fuente, rol[, fecha[, postura]]) se llama f<i>.c1."""
    return {
        "verificacion": {"estado": estado},
        "fechas": {},
        "datos_expuestos": [],
        "afectados": [],
        "fuentes": [
            {"id": f"f{i}", "fuente": c[0], "fecha": c[2] if len(c) > 2 else "2026-01-01",
             "citas": [{"id": "c1", "postura": c[3] if len(c) > 3 else "afirma", "emisor": {"rol": c[1]}}]}
            for i, c in enumerate(citas, 1)
        ],
        **campos,
    }


def dato(tipo, *fuentes):
    return {"tipo": tipo, "respaldo": [f"{f}.c1" for f in fuentes]}


def cifra(n, *fuentes, unidad="personas"):
    return {"cifra": n, "unidad": unidad, "respaldo": [f"{f}.c1" for f in fuentes]}


# --- riesgo

ENT_ATA = (("medio-1", "entidad"), ("medio-1", "atacante"), ("medio-2", "prensa"))


@pytest.mark.parametrize("estado, datos, confirmado, potencial", [
    ("confirmado_entidad", [dato("correo", "f1")], "bajo", None),
    ("confirmado_entidad", [dato("correo", "f1"), dato("dni", "f1")], "alto", None),
    ("confirmado_entidad", [dato("correo", "f1"), dato("salud", "f2")], "bajo", "muy_alto"),
    ("confirmado_entidad", [dato("dni", "f3")], None, "alto"),            # la prensa no confirma
    ("confirmado_entidad", [dato("dni", "f2", "f1")], "alto", None),      # basta una cita que confirme
    ("verificado", [dato("dni", "f3")], "alto", None),
    ("verificado", [dato("dni", "f2")], None, "alto"),                    # el atacante nunca confirma
    ("reportado", [dato("dni", "f1")], None, "alto"),
    ("desmentido", [dato("salud", "f2")], None, None),
    ("confirmado_entidad", [], None, None),
])
def test_riesgo(estado, datos, confirmado, potencial):
    r = p.riesgo(caso(estado, ENT_ATA, datos_expuestos=datos), TAX)
    assert r == {"confirmado": confirmado, "potencial": potencial}


def test_todo_tipo_de_dato_tiene_riesgo():
    assert all(t.get("riesgo") in p.NIVELES_RIESGO for t in TAX["tipo_dato"].values())


# --- escala

@pytest.mark.parametrize("n, nivel", [
    (1, 1), (99, 1), (100, 2), (999, 2), (1_000, 3), (99_999, 4), (999_999, 5),
    (1_000_000, 6), (9_999_999, 6), (10_000_000, 7), (500_000_000, 7),
])
def test_nivel_escala(n, nivel):
    assert p.nivel_escala(n) == nivel


def test_escala_prefiere_la_cifra_mejor_respaldada():
    b = caso(citas=ENT_ATA, afectados=[cifra(3_000_000, "f2"), cifra(500, "f1"), cifra(9_000, "f3")])
    assert p.escala(b, TAX) == {"nivel": 2, "cifra": 500, "respaldo": "confirmado"}


def test_escala_con_igual_respaldo_usa_la_mas_reciente():
    citas = (("medio-1", "entidad", "2026-01-01"), ("medio-1", "entidad", "2026-02-01"))
    b = caso(citas=citas, afectados=[cifra(9_000, "f1"), cifra(500, "f2")])
    assert p.escala(b, TAX)["cifra"] == 500


def test_escala_ignora_registros_y_casos_desmentidos():
    nada = {"nivel": 0, "cifra": None, "respaldo": None}
    assert p.escala(caso(afectados=[cifra(5_000, "f1", unidad="registros")]), TAX) == nada
    assert p.escala(caso("desmentido", afectados=[cifra(5_000, "f1")]), TAX) == nada


# --- comunicación

@pytest.mark.parametrize("fechas, valor", [
    ({"deteccion": "2026-03-01", "aviso_publico": "2026-03-03"}, 1.0),
    ({"deteccion": "2026-03-01", "aviso_publico": "2026-03-04"}, 0.7),
    ({"deteccion": "2026-03-01", "aviso_publico": "2026-03-31"}, 0.4),
    ({"deteccion": "2026-03-01", "aviso_publico": "2026-05-30"}, 0.2),
    ({"deteccion": "2026-03-01", "aviso_publico": "2026-05-31"}, 0.0),
    ({"deteccion": "2026-03", "aviso_publico": "2026-04-05"}, None),      # entre 5 y 35 días
    ({"deteccion": "2025", "aviso_publico": "2026-12-01"}, 0.0),          # lento en cualquier caso
    ({"incidente": "2026-03-01", "aviso_publico": "2026-03-02"}, 1.0),
    ({"incidente": "2026-03-01", "aviso_publico": "2026-06-01"}, None),   # pudo enterarse tarde
    ({"deteccion": "2026-03-01"}, None),
    ({}, None),
])
def test_rapidez(fechas, valor):
    assert p.rapidez(fechas) == valor


def respuesta(**valores):
    return {k: {"valor": v} for k, v in valores.items()}


TODO = dict(comunicado_publico="hecho", aviso_directo_afectados="hecho", detalle="hecho", medidas="hecho", seguimiento="hecho")
A_TIEMPO = {"deteccion": "2026-03-01", "aviso_publico": "2026-03-02"}


def test_comunicacion_extremos():
    r = p.comunicacion(caso(fechas=A_TIEMPO, respuesta_entidad=respuesta(**TODO)), TAX)
    assert (r["puntaje"], r["cobertura"], r["comparable"]) == (100, 100, True)
    lento = {"deteccion": "2026-01-01", "aviso_publico": "2026-12-01"}
    r = p.comunicacion(caso(fechas=lento, respuesta_entidad=respuesta(**dict.fromkeys(TODO, "ausente"))), TAX)
    assert (r["puntaje"], r["minimo"], r["maximo"]) == (0, 0, 0)


def test_sin_datos_no_penaliza_pero_abre_el_rango():
    # rapidez 30 + reconocimiento 20 conocidos y perfectos; faltan 50 puntos
    r = p.comunicacion(caso(fechas=A_TIEMPO, respuesta_entidad=respuesta(comunicado_publico="hecho")), TAX)
    assert (r["puntaje"], r["minimo"], r["maximo"], r["cobertura"], r["comparable"]) == (100, 50, 100, 50, False)


def test_cobertura_insuficiente_no_da_puntaje():
    r = p.comunicacion(caso(respuesta_entidad=respuesta(comunicado_publico="hecho")), TAX)
    assert (r["puntaje"], r["motivo"]) == (None, "datos_insuficientes")


def test_negar_y_luego_admitir_reduce_el_reconocimiento():
    r = p.comunicacion(caso(fechas=A_TIEMPO, respuesta_entidad=respuesta(**TODO, nego_y_luego_admitio="hecho")), TAX)
    assert r["componentes"]["reconocimiento"] == 0.25
    assert r["puntaje"] == 85


@pytest.mark.parametrize("estado", ["desmentido", "reportado", "afirmado_por_atacante"])
def test_no_se_evalua_la_comunicacion_de_casos_sin_confirmar(estado):
    r = p.comunicacion(caso(estado, fechas=A_TIEMPO, respuesta_entidad=respuesta(**TODO)), TAX)
    assert (r["puntaje"], r["motivo"]) == (None, "caso_no_confirmado")


def test_los_pesos_suman_100():
    assert sum(p.PESOS.values()) == 100


# --- confianza

@pytest.mark.parametrize("estado, citas, esperado", [
    ("confirmado_entidad", [("medio-1", "entidad")], 0.80),
    ("confirmado_entidad", [("medio-1", "entidad"), ("medio-1", "prensa")], 0.80),   # mismo medio
    ("confirmado_entidad", [("medio-1", "entidad"), ("medio-2", "prensa")], 0.96),
    ("confirmado_autoridad", [("oficial", "autoridad"), ("medio-1", "prensa")], 0.99),
    ("afirmado_por_atacante", [("medio-1", "atacante")], 0.25),
    ("afirmado_por_atacante", [("medio-1", "atacante"), ("medio-2", "atacante")], 0.25),
    ("reportado", [("medio-1", "prensa"), ("medio-2", "atacante")], 0.85),
    ("desmentido", [("medio-1", "entidad", "2026-01-01", "niega"), ("medio-2", "atacante")], 0.25),
    ("desmentido", [("medio-1", "entidad", "2026-01-01", "niega")], None),
    # la advertencia del medio no respalda al atacante
    ("afirmado_por_atacante", [("medio-1", "atacante"), ("medio-1", "prensa", "2026-01-01", "contexto")], 0.25),
    ("afirmado_por_atacante", [("medio-1", "atacante"), ("medio-2", "prensa", "2026-01-01", "contexto")], 0.25),
    # una negación de la entidad no suma aunque el caso siga abierto
    ("en_verificacion", [("medio-1", "prensa"), ("medio-2", "entidad", "2026-01-01", "niega")], 0.80),
    ("en_verificacion", [("medio-1", "prensa", "2026-01-01", "contexto")], None),
])
def test_confianza(estado, citas, esperado):
    assert p.confianza(caso(estado, citas), FUENTES) == esperado


# --- fichas reales, calculadas a mano en docs/puntajes.md

def test_ejemplos_del_registro():
    r = p.puntuar_registro(RAIZ)["brechas"]

    ib = r["interbank-2024-10-30"]
    assert ib["riesgo"] == {"confirmado": "alto", "potencial": "muy_alto"}
    assert ib["escala"] == {"nivel": 6, "cifra": 3_000_000, "respaldo": "afirmado_por_atacante"}
    c = ib["comunicacion"]
    assert (c["puntaje"], c["minimo"], c["maximo"], c["cobertura"]) == (77, 43, 88, 55)
    assert ib["confianza"] == 0.99

    mi = r["mininter-2025-04-04"]
    assert mi["riesgo"] == {"confirmado": None, "potencial": "alto"}
    assert mi["escala"] == {"nivel": 7, "cifra": 15_000_000, "respaldo": "reportado"}
    c = mi["comunicacion"]
    assert (c["puntaje"], c["minimo"], c["maximo"], c["cobertura"]) == (None, 38, 93, 45)
    assert mi["confianza"] == 0.80

    # Casos que motivaron la postura: todos los afirma solo el atacante.
    for caso_id in ("essalud-2026-10-22", "hosting-peru-2026-10-19", "topitop-2024-10-31"):
        assert r[caso_id]["confianza"] == 0.25

    bb = r["bbva-peru-2024-11-11"]
    assert bb["riesgo"] == {"confirmado": None, "potencial": None}
    assert bb["escala"]["nivel"] == 0
    assert bb["comunicacion"]["motivo"] == "caso_no_confirmado"
    assert bb["confianza"] == 0.25

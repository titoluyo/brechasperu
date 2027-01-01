import copy
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "monitor"))
import agrupar as ag  # noqa: E402
import evaluar_agrupacion as ea  # noqa: E402

rc = ag.rc
ENTIDADES, BRECHAS = ag.cargar("entidades"), ag.cargar("brechas")


def resolutor():
    r = ag.Resolutor()
    for e in ENTIDADES:
        r.agregar(e["slug"], *ag.nombres_de(e))
    return r


@pytest.mark.parametrize("nombre, slug", [
    ("Policía Nacional", "pnp"), ("PNP", "pnp"), ("Ministerio del Interior (Mininter)", "mininter"), ("Movistar", "telefonica-del-peru"),
    ("la aseguradora Interseguro", "interseguro"), ("BANCO DE CREDITO DEL PERU", "bcp"), ("Telefónica del Perú S.A.A.", "telefonica-del-peru"),
    ("Seguro Social de Salud - EsSalud", "essalud"), ("Municipalidad de Miraflores", "municipalidad-miraflores")])
def test_reconoce_entidades_del_registro(nombre, slug):
    assert resolutor().resolver(nombre) == (slug, True)


@pytest.mark.parametrize("nombre, slug", [
    ("Hospital Dos de Mayo del Minsa", "minsa"), ("BBVA España", "bbva-peru"), ("Ministerio de Salud de Chile", "minsa"),
    ("Dirección de Inteligencia de la PNP", "pnp"), ("Reniec y Sunarp", None)])
def test_lo_que_se_parece_no_es_seguro(nombre, slug):
    hallado, seguro = resolutor().resolver(nombre)
    assert not seguro and (slug is None or hallado == slug)


@pytest.mark.parametrize("nombre", ["Ministerio de Cultura", "Clínica Ejemplo", "Universidad de Lima", "Banco Ejemplo", "Municipalidad de San Isidro"])
def test_una_entidad_desconocida_es_nueva(nombre):
    assert resolutor().resolver(nombre) == (None, True)


def test_propone_la_entidad_sin_inventar_lo_que_no_sabe():
    assert ag.proponer("Organismo de Ejemplo (ODE)") == {"slug": "ode", "nombre": "Organismo de Ejemplo", "tipo": None, "sector": None, "alias": ["ODE"]}
    assert (ag.proponer("Ministerio Público")["sector"], ag.proponer("Ministerio de Cultura")["sector"]) == ("justicia", "gobierno")
    assert [ag.proponer(n).get("nivel_gobierno", "no va") for n in ("Municipalidad de Comas", "Ministerio Público", "Congreso", "Clínica X")] == ["local", "autonomo", None, "no va"]
    assert ag.proponer("Banco Ejemplo")["tipo"] is None  # hay bancos públicos


# --- incidentes ----------------------------------------------------------------


def ficha(fecha="2026-12-10", url="https://gestion.pe/a/", texto="un usuario ofrece datos de clientes", tipos=("dni",), cifras=(), estado="reportado",
          hechos=(), incidente=None):
    r = ["f1.c1"]
    return {"id": f"x-{fecha}", "entidad": "x", "estado_editorial": "borrador", "fechas": {"publicacion": fecha, "incidente": incidente},
            "datos_expuestos": [{"tipo": t, "respaldo": r} for t in tipos],
            "afectados": [{"cifra": n, "unidad": "personas", "respaldo": r} for n in cifras], "verificacion": {"estado": estado},
            "cronologia": [{"fecha": h, "hecho": "h", "respaldo": r} for h in (hechos or [fecha])],
            "fuentes": [{"id": "f1", "fuente": "gestion", "url": url, "titulo": "Banco Ejemplo", "fecha": fecha, "citas": [{"id": "c1", "texto": texto}]}]}


def decidir(*fichas, nombre="Clínica Ejemplo", entidades=ENTIDADES, brechas=BRECHAS):
    filas = ag.agrupar([(i, 0, nombre if isinstance(nombre, str) else nombre[i], f) for i, f in enumerate(fichas)], entidades, brechas)
    return [(f["decision"].decision, f["decision"].brecha) for f in filas], filas


def test_dos_notas_de_una_entidad_nueva_forman_un_solo_caso():
    d, filas = decidir(ficha(), ficha("2026-12-12", "https://rpp.pe/b/", cifras=(5000,)), ficha("2026-12-13", "https://x.pe/c/", cifras=(5000,)),
                       ficha("2024-01-05", "https://x.pe/d/", texto="otro asunto distinto"))
    caso = "clinica-ejemplo-2026-12-10"
    assert d == [("nuevo", caso), ("novedad", caso), ("duplicado", caso), ("nuevo", "clinica-ejemplo-2024-01-05")]
    assert filas[1]["decision"].aporta == ["cifra 5000"]
    assert filas[0]["propuesta"]["sector"] == "salud" and all(f["propuesta"] is None for f in filas[1:])


def test_el_tipo_de_municipalidad_no_separa_el_caso():
    a, b = ag.palabras("Municipalidad Distrital de Comas"), ag.palabras("Municipalidad de Comas")
    assert a == b != ag.palabras("Municipalidad de Lima")
    assert ag.palabras("Dirección Provincial de Salud") == ["direccion", "provincial", "salud"]


def test_la_misma_nota_de_una_ficha_es_duplicada():
    b = next(b for b in BRECHAS if b["id"] == "interseguro-2026-10-11")
    d, _ = decidir(ficha("2026-10-13", b["fuentes"][0]["url"]), nombre="Interseguro")
    assert d == [("duplicado", b["id"])]


def test_una_confirmacion_posterior_es_novedad():
    d, filas = decidir(ficha("2026-12-20", tipos=(), estado="confirmado_entidad"), ficha("2026-12-21", "https://x.pe/2/", tipos=()),
                       nombre=["Interbank", "Interbank"])
    assert [x[0] for x in d] == ["nuevo", "duplicado"]
    d, filas = decidir(ficha(tipos=()), ficha("2026-12-11", "https://x.pe/2/", tipos=(), estado="confirmado_entidad"))
    assert d[1][0] == "novedad" and filas[1]["decision"].aporta == ["estado confirmado_entidad"]


def test_en_la_duda_pregunta():
    lejos = ficha("2027-01-10", "https://x.pe/2/", texto="asunto sin relación alguna")
    assert decidir(ficha(), lejos)[0][1] == ("revisar", "clinica-ejemplo-2026-12-10")  # 31 días y nada en común
    multa = ficha("2028-06-10", "https://x.pe/3/", texto="la autoridad impuso una multa de 20 UIT")
    assert decidir(ficha(), multa)[0][1] == ("revisar", "clinica-ejemplo-2026-12-10")
    assert decidir(ficha(), nombre="Hospital Ejemplo del Minsa")[0] == [("revisar", None)]


@pytest.mark.parametrize("nombre", ["No identificada", "Diversas entidades públicas", "entidades del Estado", "Perú", "-"])
def test_sin_entidad_lo_mira_una_persona(nombre):
    assert decidir(ficha(), nombre=nombre)[0] == [("revisar", None)]


def test_un_gobierno_regional_si_es_una_entidad():
    assert decidir(ficha(), nombre="Gobierno Regional de Piura")[0] == [("nuevo", "gobierno-regional-de-piura-2026-12-10")]


def test_la_duena_de_la_base_apunta_al_caso_de_quien_la_consulto():
    # Sin los casos propios de Reniec, queda el del Mininter, que la nombra como titular.
    brechas = [b for b in BRECHAS if b["entidad"] != "reniec"]
    d, _ = decidir(ficha("2025-04-05"), nombre="Reniec", brechas=brechas)
    assert d[0][0] == "revisar" and d[0][1].endswith("2025-04-04")


def test_un_caso_retirado_no_vuelve_a_entrar_solo():
    b = {**copy.deepcopy(next(b for b in BRECHAS if b["id"] == "interseguro-2026-10-11")), "estado_editorial": "retirado"}
    d, _ = decidir(ficha("2026-10-13", b["fuentes"][0]["url"]), nombre="Interseguro", brechas=[b])
    assert d == [("revisar", b["id"])]


def test_agrupar_no_modifica_el_registro():
    antes = copy.deepcopy(BRECHAS)
    decidir(ficha("2026-10-14", cifras=(9999,)), nombre="Interseguro")
    assert BRECHAS == antes


def test_mide_bien_contra_el_registro():
    filas = ea.medir()
    assert len(filas) > 100 and ea.cumple(filas)
    assert sum(f["resultado"] == "mal" for f in filas) <= 3


# --- corrida -------------------------------------------------------------------


def test_la_corrida_es_repetible_y_no_revela_casos_sin_revisar(tmp_path, capsys):
    con = rc.abrir(tmp_path / "m.sqlite")
    url = next(b for b in BRECHAS if b["id"] == "interseguro-2026-10-11")["fuentes"][0]["url"]
    for n, (nombre, f) in enumerate([("Clínica Ejemplo", ficha()), ("Interseguro", ficha("2026-10-13", url))], 1):
        with con:
            con.execute("INSERT INTO notas VALUES (?,?,'gestion',?,'t',NULL,'h',NULL,'sin_restriccion','2026-12-10',NULL)", (n, str(n), f["fuentes"][0]["url"]))
            con.execute("INSERT INTO extracciones VALUES (?,'lista',?,'',1,'x','2026-12-10')",
                        (n, json.dumps([{"entidad": "Sin ficha", "ficha": None}, {"entidad": nombre, "ficha": f}])))
    assert ag.correr(con) == 0
    primera = con.execute("SELECT * FROM casos").fetchall()
    assert ag.correr(con) == 0 and con.execute("SELECT * FROM casos").fetchall() == primera
    assert [(x[0], x[1], x[4]) for x in primera] == [(1, 1, "nuevo"), (2, 1, "duplicado")]
    salida = capsys.readouterr().out.lower()
    assert "interseguro-2026-10-11" in salida and "clinica" not in salida and "clínica" not in salida
    ag.ex.copiar(con, tmp_path / "copia.sqlite")
    assert b"clinica-ejemplo" in (tmp_path / "m.sqlite").read_bytes() and b"clinica-ejemplo" not in (tmp_path / "copia.sqlite").read_bytes()
    con.close()

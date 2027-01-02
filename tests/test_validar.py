import copy
import shutil
import sys
from datetime import date
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
from validar import Cargador, Validador, ruc_valido  # noqa: E402

HOY = date(2027, 1, 1)
CASO = "interbank-2024-10-30"


@pytest.fixture
def repo(tmp_path):
    for carpeta in ("data", "schemas"):
        shutil.copytree(RAIZ / carpeta, tmp_path / carpeta)
    return tmp_path


def editar(repo, cambio, ruta=f"brechas/{CASO}"):
    archivo = repo / "data" / f"{ruta}.yaml"
    doc = yaml.load(archivo.read_text("utf-8"), Loader=Cargador)
    cambio(doc)
    archivo.write_text(yaml.safe_dump(copy.deepcopy(doc), allow_unicode=True), "utf-8")
    return Validador(repo, HOY).validar()


def poner(ruta, valor):
    def cambio(doc):
        *previas, ultima = ruta
        for k in previas:
            doc = doc[k]
        doc[ultima] = valor
    return cambio


def sin_resolver(**extra):
    return poner(["verificacion"], {"estado": "reportado", "fecha": "2026-12-20", **extra})


def verificado_sin_contraste(doc):
    poner(["verificacion", "estado"], "verificado")(doc)
    doc.pop("contraste", None)


def test_el_registro_real_es_valido():
    res = Validador(RAIZ).validar()
    assert res.errores == []
    assert res.conteo["brechas"] >= 3


@pytest.mark.parametrize("cambio, esperado", [
    # esquema
    (lambda d: d.pop("titulo"), "'titulo' is a required property"),
    (poner(["puntajes"], {"riesgo": "alto"}), "'puntajes' was unexpected"),
    (poner(["estado_editorial"], "listo"), "is not one of"),
    (poner(["afectados", 0, "cifra"], "3 millones"), "is not of type 'integer'"),
    (lambda d: d["datos_expuestos"][0].pop("respaldo"), "'respaldo' is a required property"),
    (poner(["fuentes", 0, "url"], "gestion.pe/nota"), "does not match"),
    # referencias
    (poner(["entidad"], "banco-x"), "la entidad «banco-x» no existe"),
    (poner(["fuentes", 0, "fuente"], "diario-x"), "la fuente «diario-x» no existe"),
    (poner(["datos_expuestos", 0, "tipo"], "horoscopo"), "no está en la taxonomía tipo_dato"),
    (poner(["datos_expuestos", 1, "tipo"], "nombre"), "tipo de dato repetido: nombre"),
    (poner(["vector", "respaldo"], ["f1.c9"]), "la cita f1.c9 no existe"),
    (poner(["fuentes", 0, "url"], "https://gestion.pe.otro.com/x"), "la URL no pertenece a gestion"),
    # id y fechas
    (poner(["fechas", "publicacion"], "2024-10-29"), "id debe ser"),
    (poner(["fechas", "deteccion"], "2024-10-28"), "ningún hecho de la cronología respalda"),
    (poner(["fechas", "incidente"], "2024-10-31"), "es posterior a aviso_publico"),
    (poner(["fuentes", 0, "fecha"], "2027-06-01"), "está en el futuro"),
    (poner(["cronologia", 0, "fecha"], "2024-13"), "no existe"),
    (lambda d: d["cronologia"].reverse(), "la cronología no está en orden"),
    # verificación y atribución
    (poner(["verificacion", "respaldo"], ["f1.c3"]), "exige en respaldo una cita con rol entidad"),
    (poner(["verificacion", "estado"], "confirmado_autoridad"), "con rol autoridad"),
    (lambda d: d["fuentes"][0]["citas"][0].pop("postura"), "'postura' is a required property"),
    (poner(["fuentes", 0, "citas", 0, "postura"], "contexto"), "tenga postura afirma"),
    (poner(["verificacion", "estado"], "desmentido"), "tenga postura niega"),
    (poner(["verificacion"], {"estado": "afirmado_por_atacante", "fecha": "2026-12-20", "respaldo": ["f1.c3"]}), "solo lo afirma el atacante"),
    (verificado_sin_contraste, "exige describir el contraste"),
    (sin_resolver(proxima_revision="2027-01-10"), "falta_confirmar"),
    (sin_resolver(falta_confirmar=["entidad"]), "exige proxima_revision"),
    (sin_resolver(falta_confirmar=["entidad"], proxima_revision="2027-03-01"), "30 días"),
    # identificadores de personas
    (poner(["resumen"], "Escribir a juan@correo.pe"), "correo electrónico"),
    (poner(["resumen"], "El DNI 40123456 figura en la lista"), "8 dígitos"),
    (poner(["resumen"], "Llamar al 987 654 321"), "celular"),
    (poner(["resumen"], "Tarjeta 4111 1111 1111 1111"), "número largo"),
])
def test_rechaza(repo, cambio, esperado):
    errores = editar(repo, cambio).errores
    assert any(esperado in e for e in errores), errores


@pytest.mark.parametrize("caso, titulo, esperado", [
    ("reniec-2024-10-31", "Una filtración en Reniec que la entidad niega", "abre con «[Entidad] desmiente"),
    ("essalud-2026-10-22", "Presunta brecha en EsSalud", "no puede decir «brecha»"),
])
def test_titulo_segun_el_estado(repo, caso, titulo, esperado):
    assert any(esperado in e for e in editar(repo, poner(["titulo"], titulo), f"brechas/{caso}").errores)


def test_no_publica_sin_confirmar_con_solo_fuentes_debiles(repo):
    for f in ("gestion", "infobae-peru"):
        editar(repo, poner(["nivel_base"], "d"), f"fuentes/{f}")

    def cambio(doc):
        sin_resolver(falta_confirmar=["entidad"], proxima_revision="2027-01-10")(doc)
        doc["estado_editorial"] = "publicado"

    assert any("nivel D o E" in e for e in editar(repo, cambio).errores)


def test_caso_sin_resolver_bien_formado_se_acepta(repo):
    res = editar(repo, sin_resolver(falta_confirmar=["entidad", "autoridad"], proxima_revision="2027-01-10"))
    assert res.errores == []


def test_cifras_con_separadores_no_parecen_dni(repo):
    assert editar(repo, poner(["resumen"], "Afectó a 15 000 000 personas, o 15.000.000")).errores == []


def test_redaccion_desaconsejada_avisa_sin_bloquear(repo):
    res = editar(repo, poner(["titulo"], "Interbank habría ocultado la brecha"))
    assert res.errores == []
    assert any("habría" in a for a in res.avisos)


def test_clave_repetida(repo):
    with (repo / f"data/brechas/{CASO}.yaml").open("a", encoding="utf-8") as f:
        f.write("titulo: Otro\n")
    assert any("clave repetida" in e for e in Validador(repo, HOY).validar().errores)


def test_nombre_de_archivo(repo):
    (repo / f"data/brechas/{CASO}.yaml").rename(repo / "data/brechas/otro-2024-10-30.yaml")
    assert any("nombre del archivo" in e for e in Validador(repo, HOY).validar().errores)


def test_entidad_publica_exige_nivel_de_gobierno(repo):
    res = editar(repo, lambda d: d.pop("nivel_gobierno"), "entidades/mininter")
    assert any("nivel_gobierno" in e for e in res.errores)


def test_ruc():
    assert ruc_valido("20131312955")  # SUNAT
    assert not ruc_valido("20131312954")


def test_yaml_no_convierte_fechas_ni_no():
    assert yaml.load("a: 2024-10-30\nb: no\nc: true", Loader=Cargador) == {"a": "2024-10-30", "b": "no", "c": True}


@pytest.mark.parametrize("cambio, esperado", [
    (poner(["recoleccion", "endpoint"], "https://otro.pe/rss"), "no pertenece a los dominios"),
    (poner(["recoleccion", "comprobado"], "2027-01-02"), "en el futuro"),
    (poner(["recoleccion", "metodo"], "manual"), "recoleccion"),
    (lambda d: d["recoleccion"].pop("ia"), "'ia' is a required property"),
    (lambda d: d["recoleccion"].pop("terminos"), "'terminos' is a required property"),
])
def test_recoleccion_de_fuentes(repo, cambio, esperado):
    assert esperado in "\n".join(editar(repo, cambio, "fuentes/rpp").errores)


def retirar(**retiro):
    def cambio(doc):
        doc["estado_editorial"] = "retirado"
        if retiro:
            doc["retiro"] = {"fecha": "2026-12-31", "motivo": "La fuente se corrigió.", **retiro}
    return cambio


def test_retirar_una_ficha(repo):
    assert editar(repo, retirar(fecha="2026-12-31")).errores == []


@pytest.mark.parametrize("cambio, esperado", [
    (retirar(), "'retiro' is a required property"),
    (poner(["retiro"], {"fecha": "2026-12-31", "motivo": "x"}), "no está retirada"),
    (retirar(motivo="Interbank lo desmintió."), "no debe nombrar a la entidad"),
    (retirar(fecha="2027-01-02"), "retiro.fecha está en el futuro"),
])
def test_retiro_incompleto_o_que_acusa(repo, cambio, esperado):
    assert esperado in "\n".join(editar(repo, cambio).errores)

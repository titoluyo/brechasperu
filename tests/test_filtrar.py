import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import anthropic
import httpx2
import pytest
import yaml

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "monitor"))
import filtrar as fl  # noqa: E402

rc = fl.rc
FUENTES = {f["slug"]: f for f in rc.cargar_fuentes()}
PERU = fl.nombres_peruanos()


@pytest.fixture
def con(tmp_path):
    con = rc.abrir(tmp_path / "m.sqlite")
    yield con
    con.close()


def poner(con, titulo, fuente="gestion", url=None, ia="sin_restriccion", vista=None):
    hash_ = rc.hashlib.sha256(rc.normalizar(titulo).encode()).hexdigest()
    url = url or f"https://medio.pe/{con.execute('SELECT count(*) FROM notas').fetchone()[0]}"
    with con:
        return con.execute("INSERT INTO notas (clave, fuente, url, titulo, hash, ia, vista) VALUES (?,?,?,?,?,?,?)",
                           (url, fuente, url, titulo, hash_, ia, vista or rc.en_utc(datetime.now(timezone.utc)))).lastrowid


def cambiar_titulo(con, id_, titulo):
    with con:
        con.execute("UPDATE notas SET titulo = ?, hash = ? WHERE id = ?",
                    (titulo, rc.hashlib.sha256(rc.normalizar(titulo).encode()).hexdigest(), id_))


def resultados(con):
    return [tuple(f) for f in con.execute("SELECT resultado FROM filtros ORDER BY nota")]


class Modelo:
    """Cliente de mentira: responde según el titular y recuerda lo que se le preguntó."""

    def __init__(self, *respuestas):
        self.respuestas, self.preguntas = dict(respuestas), []
        self.messages = self

    def create(self, **p):
        nota = json.loads(p["messages"][0]["content"])
        self.preguntas.append(nota)
        r = self.respuestas.get(nota["titular"], "ruido")
        if isinstance(r, Exception):
            raise r
        if isinstance(r, SimpleNamespace):
            return r
        return respuesta(json.dumps({"motivo": "porque sí", "clase": r}))


def respuesta(texto, stop="end_turn"):
    return SimpleNamespace(stop_reason=stop, content=[
        SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=texto)])


def error(codigo):
    r = httpx2.Response(codigo, request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages"))
    return anthropic.APIStatusError(f"error {codigo}", response=r, body=None)


def juzgar(titulo, fuente="gestion", url="https://medio.pe/a", ia="sin_restriccion"):
    return fl.juzgar({"titulo": titulo, "fuente": fuente, "url": url, "ia": ia}, FUENTES[fuente]["tipo"], PERU)[0]


# --- palabras clave ------------------------------------------------------------


def test_deja_pasar_los_titulares_reales_del_registro():
    citas = {f["url"]: f for p in (RAIZ / "data/brechas").glob("*.yaml")
             for f in yaml.load(p.read_text("utf-8"), Loader=rc.Cargador)["fuentes"]}
    perdidos = [f["titulo"] for u, f in citas.items() if f["fuente"] in FUENTES and juzgar(f["titulo"], f["fuente"], u) == "no"]
    assert len(citas) > 50 and len(perdidos) <= 0.05 * len(citas), perdidos


@pytest.mark.parametrize("titulo", [
    "Filtran audio de ministro con empresario", "Sunat amplía plazo para declarar la renta",
    "Cyber Wow: cómo reclamar si no llega tu compra", "Cómo elegir un filtro de agua", "Roban banco en Trujillo",
    "Venta de departamentos sube 5%", "Datos del censo muestran menos nacimientos",
])
def test_descarta_lo_ajeno(titulo):
    assert juzgar(titulo) == "no"


def test_la_direccion_tambien_cuenta():
    assert juzgar("¿Qué pasó con tu banco?", url="https://medio.pe/hackeo-a-banco-noticia/") == "candidata"


@pytest.mark.parametrize("titulo, fuente, ia, esperado", [
    ("El MINJUSDH inicia proceso al BCP", "minjusdh", "sin_restriccion", "candidata"),
    ("Alerta integrada de seguridad digital N° 264-2026-CNSD", "cnsd", "sin_restriccion", "duda"),
    ("Presentaciones – Jornada Lima", "cnsd", "sin_restriccion", "no"),
    ("Hackean a un banco", "rpp", "rechaza", "persona"),
    ("Hackers breach US hospital", "bleepingcomputer", "rechaza", "no"),
    ("Hackers breach Peruvian hospital", "bleepingcomputer", "rechaza", "persona"),
    ("Hackers breach Interbank", "databreaches", "rechaza", "persona"),
    ("Hackers win again after breach", "databreaches", "rechaza", "no"),
    ("Empresa Cualquiera", "ransomware-live", "sin_restriccion", "pista"),
    ("Acme Inc", "ransomlook", "sin_restriccion", "no"),
    ("acme.com.pe", "ransomlook", "sin_restriccion", "pista"),
])
def test_reglas_por_fuente(titulo, fuente, ia, esperado):
    assert juzgar(titulo, fuente, ia=ia) == esperado


# --- corrida -------------------------------------------------------------------


def test_al_modelo_solo_llega_lo_permitido(con):
    poner(con, "Hackean a un banco", "rpp", ia="rechaza")
    poner(con, "Hackeada S.A.", "ransomware-live")
    poner(con, "Receta de ceviche")
    poner(con, "Hackean a una clínica", url="https://medio.pe/peru/clinica")
    modelo = Modelo(("Hackean a una clínica", "brecha_peru"))
    assert fl.filtrar(con, FUENTES, modelo) == 0
    assert resultados(con) == [("persona",), ("pista",), ("no",), ("si",)]
    assert modelo.preguntas == [{"titular": "Hackean a una clínica", "direccion": "https://medio.pe/peru/clinica",
                                 "medio": "Gestión", "tipo_de_medio": "prensa_nacional", "fecha": None}]


def test_una_candidata_deja_de_serlo_si_su_fuente_empieza_a_rechazar_la_ia(con):
    poner(con, "Hackean a un banco")
    fl.filtrar(con, FUENTES, None)
    con.execute("UPDATE notas SET ia = 'rechaza'")
    modelo = Modelo()
    fl.filtrar(con, FUENTES, modelo)
    assert resultados(con) == [("persona",)] and modelo.preguntas == []


def test_sin_clave_esperan_y_luego_se_clasifican_una_vez(con):
    poner(con, "Hackean a un banco")
    assert fl.filtrar(con, FUENTES, None) == 0
    assert resultados(con) == [("candidata",)]
    modelo = Modelo(("Hackean a un banco", "brecha_peru"))
    fl.filtrar(con, FUENTES, modelo)
    fl.filtrar(con, FUENTES, modelo)
    assert resultados(con) == [("si",)] and len(modelo.preguntas) == 1


def test_un_mismo_titulo_se_pregunta_una_sola_vez(con):
    modelo = Modelo(("Hackean a un banco", "brecha_peru"))
    poner(con, "Hackean a un banco")
    poner(con, "HACKEAN a un banco", "correo")
    fl.filtrar(con, FUENTES, modelo)
    poner(con, "Hackean a un banco", "trome")
    fl.filtrar(con, FUENTES, modelo)
    assert resultados(con) == [("si",)] * 3 and len(modelo.preguntas) == 1


def test_lo_descartado_se_vuelve_a_mirar_si_cambia_de_titulo_y_lo_relevante_no_se_pierde(con):
    a, b = poner(con, "Problemas en un banco"), poner(con, "Hackean a una clínica")
    modelo = Modelo(("Hackean a una clínica", "brecha_peru"), ("Hackean a un banco", "brecha_peru"))
    fl.filtrar(con, FUENTES, modelo)
    assert resultados(con) == [("no",), ("si",)]
    cambiar_titulo(con, a, "Hackean a un banco")
    cambiar_titulo(con, b, "Clínica responde a sus pacientes")
    fl.filtrar(con, FUENTES, modelo)
    assert resultados(con) == [("si",), ("si",)]


def test_otra_lista_de_palabras_revisa_lo_que_descarto_la_anterior_pero_no_lo_que_dijo_el_modelo(con, monkeypatch):
    poner(con, "Problemas en un banco")
    poner(con, "Hackean a un banco de Chile")
    modelo = Modelo(("Hackean a un banco de Chile", "brecha_fuera"))
    fl.filtrar(con, FUENTES, modelo)
    monkeypatch.setattr(fl, "FUERTES", r"\b(?:problemas|hackean)\b")
    monkeypatch.setattr(fl, "VERSION", "palabras:otra")
    fl.filtrar(con, FUENTES, modelo)
    assert [p["titular"] for p in modelo.preguntas] == ["Hackean a un banco de Chile", "Problemas en un banco"]


@pytest.mark.parametrize("rara", [
    respuesta("", "refusal"), respuesta('{"motivo": "a', "max_tokens"), respuesta("no es json"),
    respuesta('{"motivo": "a", "clase": "inventada"}'), respuesta("[]"),
])
def test_una_respuesta_inservible_queda_en_duda_y_no_se_repite(con, rara):
    poner(con, "Hackean a un banco")
    modelo = Modelo(("Hackean a un banco", rara))
    assert fl.filtrar(con, FUENTES, modelo) == 0
    fl.filtrar(con, FUENTES, modelo)
    assert resultados(con) == [("duda",)] and len(modelo.preguntas) == 1


@pytest.mark.parametrize("falla, salida", [
    (error(429), 0), (error(529), 0), (error(401), 1), (error(400), 1), (ValueError("error nuestro"), 1),
    (anthropic.APIConnectionError(request=httpx2.Request("POST", "https://api.anthropic.com")), 0),
])
def test_si_la_api_falla_las_candidatas_esperan(con, falla, salida):
    poner(con, "Hackean a un banco")
    assert fl.filtrar(con, FUENTES, Modelo(("Hackean a un banco", falla))) == salida
    assert resultados(con) == [("candidata",)]


def test_hay_un_tope_de_llamadas_por_corrida(con, monkeypatch):
    monkeypatch.setattr(fl, "MAX_LLAMADAS", 2)
    for i in range(5):
        poner(con, f"Hackean a un banco {i}")
    modelo = Modelo()
    fl.filtrar(con, FUENTES, modelo)
    assert len(modelo.preguntas) == 2 and resultados(con).count(("candidata",)) == 3


def test_solo_se_borra_lo_viejo_que_descartaron_las_palabras(con):
    poner(con, "Receta de ceviche", vista="2026-01-01T00:00:00+00:00")
    poner(con, "Hackean a un banco", vista="2026-01-01T00:00:00+00:00")
    poner(con, "Receta de causa")
    con.execute("UPDATE notas SET repite_a = 1 WHERE id = 3")
    fl.filtrar(con, FUENTES, Modelo())
    assert [tuple(f) for f in con.execute("SELECT titulo, repite_a FROM notas")] == [
        ("Hackean a un banco", None), ("Receta de causa", None)]
    assert con.execute("SELECT count(*) FROM filtros").fetchone()[0] == 2


def test_el_resumen_no_nombra_victimas_de_atacantes_ni_deja_pasar_marcado(con, tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "r.md"))
    poner(con, "Empresa Reservada", "ransomware-live")
    poner(con, "Hackean <img src=x> [clic](http://malo) a un banco")
    fl.filtrar(con, FUENTES, None)
    texto = (tmp_path / "r.md").read_text("utf-8")
    assert "Empresa Reservada" not in texto and "pista: 1" in texto
    assert "<img" not in texto.replace("\\<", "") and "[clic]" not in texto.replace("\\[", "").replace("\\]", "]")


def test_el_registro_muestra_lo_descartado_por_el_modelo_sin_ordenes_para_github(con, capsys):
    poner(con, "::error::Hackean ##[group] a un banco de Chile")
    poner(con, "Empresa Reservada", "ransomware-live")
    fl.filtrar(con, FUENTES, Modelo(("::error::Hackean ##[group] a un banco de Chile", "brecha_fuera")))
    salida = capsys.readouterr().out
    assert "brecha_fuera | gestion |" in salida and "a un banco de Chile | porque sí" in salida
    assert "::" not in salida and "##[" not in salida and "Empresa Reservada" not in salida


def test_el_pedido_que_sale_por_la_red(con):
    """Con el SDK real y una red de mentira: el formato del pedido y la lectura de la respuesta."""
    pedidos = []

    def servidor(pedido):
        pedidos.append(json.loads(pedido.content))
        return httpx2.Response(200, json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": fl.MODELO, "stop_reason": "end_turn",
            "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}, "content": [
                {"type": "thinking", "thinking": "", "signature": "x"},
                {"type": "text", "text": '{"motivo": "Dice «hackean».", "clase": "brecha_peru"}'}]})

    cliente = anthropic.Anthropic(api_key="prueba", http_client=anthropic.DefaultHttpxClient(
        transport=httpx2.MockTransport(servidor)))
    poner(con, "Hackean a un banco")
    assert fl.filtrar(con, FUENTES, cliente) == 0
    assert tuple(con.execute("SELECT resultado, clase, motivo, por FROM filtros").fetchone()) == (
        "si", "brecha_peru", "Dice «hackean».", fl.MODELO)
    [p] = pedidos
    assert p["model"] == fl.MODELO and p["output_config"]["format"]["type"] == "json_schema"
    assert not {"temperature", "fallbacks", "tools"} & p.keys()

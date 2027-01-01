import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "monitor"))
import recolectar as rc  # noqa: E402

cf = rc.cf
AYER = datetime.now(timezone.utc) - timedelta(days=1)


def fuente(slug="medio", host="medio.pe", **r):
    return {"slug": slug, "tipo": "prensa_nacional", "dominios": [host], "recoleccion": {
        "metodo": "rss", "endpoint": f"https://{host}/{slug}", "ia": "sin_restriccion", **r}}


ATACANTE = {"slug": "rastreador", "tipo": "atacante", "dominios": ["ransomware.live"], "recoleccion": {
    "metodo": "api", "endpoint": "https://api.ransomware.live/v2/countryvictims/PE", "ia": "sin_restriccion"}}


def rss(*notas, fecha=AYER):
    items = "".join(f"<item><title>{t}</title><link>{u}</link><pubDate>{fecha.isoformat()}</pubDate>"
                    "<description>TEXTO DE LA NOTA</description></item>" for u, t in notas)
    return f"<rss><channel>{items}</channel></rss>".encode()


class Red:
    """Internet de mentira: respuestas por URL y registro de lo pedido."""

    def __init__(self):
        self.respuestas, self.pedidos = {}, []

    def pedir(self, url):
        self.pedidos.append(url)
        r = self.respuestas.get(url, b"" if url.endswith("/robots.txt") else OSError("sin conexión"))
        if isinstance(r, Exception):
            raise r
        return r if isinstance(r, tuple) else (200, url, r)


@pytest.fixture
def red(monkeypatch):
    red = Red()
    monkeypatch.setattr(cf, "pedir", red.pedir)
    monkeypatch.setattr(cf, "PAUSA", 0)
    monkeypatch.setattr(rc, "MINUTOS_ENTRE_LECTURAS", -1)
    return red


@pytest.fixture
def con(tmp_path):
    con = rc.abrir(tmp_path / "estado" / "m.sqlite")
    yield con
    con.close()


def notas(con, campos="url, titulo"):
    return con.execute(f"SELECT {campos} FROM notas ORDER BY id").fetchall()


# --- identidad -----------------------------------------------------------------


@pytest.mark.parametrize("a, b", [
    ("https://medio.pe/a/", "http://www.medio.pe/a"),
    ("https://medio.pe/a", "https://MEDIO.pe/a?utm_source=x&fbclid=1#arriba"),
    ("https://medio.pe/a", "https://medio.pe/a?pk_campaign=feed&pk_kwd=a"),
    ("https://medio.pe/a?id=1", "https://medio.pe/a?id=1&utm_medium=rss"),
    ("https://www.gob.pe/institucion/pcm/noticias/12-titulo", "https://www.gob.pe/institucion/pcm/noticias/12-corregido"),
])
def test_misma_nota(a, b):
    assert rc.clave_de(rc.limpiar_url(a)) == rc.clave_de(rc.limpiar_url(b))


@pytest.mark.parametrize("a, b", [
    ("https://medio.pe/a?id=1", "https://medio.pe/a?id=2"),
    ("https://medio.pe/a", "https://medio.pe/b"),
    ("https://medio.pe/a", "https://blog.medio.pe/a"),
    ("https://www.gob.pe/institucion/pcm/noticias/12-t", "https://www.gob.pe/institucion/pcm/noticias/123-t"),
    ("https://elperuano.pe/noticia/12-t", "https://elperuano.pe/noticia/12-u"),
])
def test_notas_distintas(a, b):
    assert rc.clave_de(rc.limpiar_url(a)) != rc.clave_de(rc.limpiar_url(b))


def test_la_direccion_guardada_sigue_siendo_la_del_medio():
    assert rc.limpiar_url("https://www.medio.pe/a/?utm_source=x") == "https://www.medio.pe/a/"


# --- corrida -------------------------------------------------------------------


def test_repetir_la_corrida_no_cambia_las_notas(red, con):
    red.respuestas["https://medio.pe/medio"] = rss(("https://medio.pe/a", "Uno"), ("https://medio.pe/b", "Dos"))
    assert rc.recolectar(con, [fuente()]) == 0
    antes = notas(con, "*")
    assert len(antes) == 2
    assert rc.recolectar(con, [fuente()]) == 0
    assert notas(con, "*") == antes


def test_una_nota_repetida_en_el_mismo_feed_entra_una_vez(red, con):
    red.respuestas["https://medio.pe/medio"] = rss(("https://medio.pe/a", "Uno"), ("https://medio.pe/a?utm_source=x", "Otro"))
    rc.recolectar(con, [fuente()])
    assert notas(con) == [("https://medio.pe/a", "Uno")]


def test_el_cambio_de_titulo_se_anota_sin_duplicar(red, con):
    red.respuestas["https://medio.pe/medio"] = rss(("https://medio.pe/a", "Reniec investiga"))
    rc.recolectar(con, [fuente()])
    red.respuestas["https://medio.pe/medio"] = rss(("https://medio.pe/a", "Reniec niega"))
    rc.recolectar(con, [fuente()])
    [(titulo, cambiada)] = notas(con, "titulo, cambiada")
    assert titulo == "Reniec niega" and cambiada


def test_un_feed_que_alterna_dos_titulos_cuenta_un_solo_cambio(red, con):
    for titulo in ("Uno", "Dos", "Uno", "Dos", "Uno"):
        red.respuestas["https://medio.pe/medio"] = rss(("https://medio.pe/a", titulo))
        rc.recolectar(con, [fuente()])
    assert [n for (n,) in con.execute("SELECT cambiadas FROM lecturas ORDER BY id")] == [0, 1, 0, 0, 0]
    assert notas(con, "titulo") == [("Dos",)]


def test_no_se_guarda_el_texto_de_la_nota(red, con):
    red.respuestas["https://medio.pe/medio"] = rss(("https://medio.pe/a", "Uno"))
    rc.recolectar(con, [fuente()])
    assert "TEXTO" not in "\n".join(con.iterdump())


def test_el_mismo_titulo_en_otro_medio_se_marca_y_se_conserva(red, con):
    titulo = "Filtran datos de clientes de un banco"
    for slug in "abc":
        red.respuestas[f"https://{slug}.pe/{slug}"] = rss(
            (f"https://{slug}.pe/1", titulo.upper() if slug == "b" else titulo), (f"https://{slug}.pe/2", "Comunicado"))
        rc.recolectar(con, [fuente(slug, f"{slug}.pe")])
    assert notas(con, "fuente, repite_a") == [("a", None), ("a", None), ("b", 1), ("b", None), ("c", 1), ("c", None)]


def test_el_mismo_titulo_semanas_despues_no_es_repeticion(red, con):
    for slug, dias in (("a", 30), ("b", 1)):
        red.respuestas[f"https://{slug}.pe/{slug}"] = rss(
            (f"https://{slug}.pe/1", "Filtran datos de un banco"), fecha=AYER - timedelta(days=dias))
        rc.recolectar(con, [fuente(slug, f"{slug}.pe")])
    assert notas(con, "repite_a") == [(None,), (None,)]


def test_se_descarta_lo_ajeno_y_lo_incompleto(red, con):
    red.respuestas["https://medio.pe/medio"] = rss(
        ("https://otro.pe/a", "Ajena"), ("javascript://medio.pe/a", "Guion"), ("https://medio.pe/b", " "),
        ("", "Sin dirección"), ("https://medio.pe/c", "Buena &amp;#8220;cita&amp;#8221;"))
    rc.recolectar(con, [fuente()])
    assert notas(con) == [("https://medio.pe/c", "Buena “cita”")]
    assert con.execute("SELECT descartadas FROM lecturas").fetchone() == (4,)


def test_de_un_atacante_solo_quedan_nombre_y_fecha(red, con):
    red.respuestas[ATACANTE["recoleccion"]["endpoint"]] = json.dumps([
        {"post_title": "Empresa http://abc.onion/x", "discovered": "2026-12-01T00:00:00+00:00",
         "post_url": "http://abc.onion/", "description": "secreto"}]).encode()
    rc.recolectar(con, [ATACANTE])
    rc.recolectar(con, [ATACANTE])
    assert notas(con, "url, titulo, fecha") == [(None, "Empresa", "2026-12-01T00:00:00+00:00")]
    volcado = "\n".join(con.iterdump())
    assert "onion" not in volcado and "secreto" not in volcado


def test_tampoco_se_guarda_el_enlace_de_un_rastreador_con_rss(red, con):
    f = {**fuente(), "tipo": "atacante"}
    red.respuestas["https://medio.pe/medio"] = rss(("https://medio.pe/grupo/victima", "Empresa"))
    rc.recolectar(con, [f])
    assert notas(con) == [(None, "Empresa")]


# --- permisos y frecuencia -----------------------------------------------------


@pytest.mark.parametrize("robots", [b"User-agent: *\nDisallow: /", OSError("caído"), (503, "", b"")])
def test_sin_permiso_de_robots_no_se_pide_el_endpoint(red, con, robots):
    red.respuestas["https://medio.pe/robots.txt"] = (
        ValueError("robots.txt responde 503") if isinstance(robots, tuple) else robots)
    assert rc.recolectar(con, [fuente()]) == 1
    assert red.pedidos == ["https://medio.pe/robots.txt"]


def test_si_el_sitio_rechaza_la_ia_gana_robots_y_alcanza_a_lo_guardado(red, con):
    red.respuestas["https://medio.pe/medio"] = rss(("https://medio.pe/a", "Uno"))
    rc.recolectar(con, [fuente()])
    assert notas(con, "ia") == [("sin_restriccion",)]
    red.respuestas["https://medio.pe/robots.txt"] = b"User-agent: ClaudeBot\nDisallow: /"
    rc.recolectar(con, [fuente()])
    assert notas(con, "ia") == [("rechaza",)]
    assert "no coincide" in con.execute("SELECT detalle FROM lecturas ORDER BY id DESC").fetchone()[0]


def test_la_ficha_basta_para_marcar_rechazo(red, con):
    red.respuestas["https://medio.pe/medio"] = rss(("https://medio.pe/a", "Uno"))
    rc.recolectar(con, [fuente(ia="rechaza")])
    assert notas(con, "ia") == [("rechaza",)]


def test_una_corrida_inmediata_no_pide_nada(red, con, monkeypatch):
    monkeypatch.setattr(rc, "MINUTOS_ENTRE_LECTURAS", 10)
    red.respuestas["https://medio.pe/medio"] = rss(("https://medio.pe/a", "Uno"))
    rc.recolectar(con, [fuente()])
    red.pedidos.clear()
    assert rc.recolectar(con, [fuente()]) == 0
    assert red.pedidos == []


def test_avisa_al_flujo_cuantas_fuentes_leyo(red, con, tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "salida"))
    red.respuestas["https://medio.pe/medio"] = rss(("https://medio.pe/a", "Uno"))
    rc.recolectar(con, [fuente()])
    rc.recolectar(con, [fuente()], minutos=90)
    assert (tmp_path / "salida").read_text() == "leidas=1\nleidas=0\n"


def test_robots_se_pide_una_vez_por_sitio_y_se_espera_antes_de_cada_fuente(red, con, monkeypatch):
    esperas = []
    monkeypatch.setattr(rc.time, "sleep", esperas.append)
    monkeypatch.setattr(cf, "PAUSA", 5)
    for slug in "ab":
        red.respuestas[f"https://medio.pe/{slug}"] = rss((f"https://medio.pe/{slug}1", slug))
    rc.recolectar(con, [fuente("a"), fuente("b")])
    assert red.pedidos == ["https://medio.pe/robots.txt", "https://medio.pe/a", "https://medio.pe/b"]
    assert esperas == [5, 5]


@pytest.mark.parametrize("robots, pausa", [
    ("", 5),
    ("User-agent: *\nCrawl-delay: 20\nDisallow:", 20),
    ("User-agent: *\nCrawl-delay: 1", 5),
    ("User-agent: *\nCrawl-delay: 9000", 60),
    ("User-agent: *\nCrawl-delay: pronto", 5),
    ("User-agent: GPTBot\nCrawl-delay: 30\n\nUser-agent: *\nDisallow:", 5),
])
def test_pausa_que_pide_el_sitio(robots, pausa):
    assert cf.pausa_de(robots, "news-feed-reader/0.1") == pausa
    assert cf.robots_permite(robots, "https://medio.pe/rss", "news-feed-reader/0.1")


# --- fallas --------------------------------------------------------------------


@pytest.mark.parametrize("respuesta, detalle", [
    (OSError("caído"), "caído"),
    (RuntimeError("imprevisto"), "imprevisto"),
    ((403, "", b""), "responde 403"),
    ((200, "https://otro.pe/", b""), "redirige a otro.pe"),
    (b"<html><p>Just a moment...", "ParseError"),
    (b"<rss/>", "ninguna utilizable"),
])
def test_una_falla_no_detiene_a_las_demas(red, con, respuesta, detalle):
    red.respuestas["https://medio.pe/a"] = respuesta
    red.respuestas["https://medio.pe/b"] = rss(("https://medio.pe/1", "Uno"))
    assert rc.recolectar(con, [fuente("a"), fuente("b")]) == 0
    assert notas(con) == [("https://medio.pe/1", "Uno")]
    ok, texto = con.execute("SELECT ok, detalle FROM lecturas WHERE fuente = 'a'").fetchone()
    assert not ok and detalle in texto


def test_avisa_una_sola_vez_cuando_una_fuente_lleva_un_dia_fallando(red, con, monkeypatch):
    monkeypatch.setattr(rc, "FALLAS_PARA_AVISAR", 3)
    red.respuestas["https://medio.pe/b"] = rss(("https://medio.pe/1", "Uno"))
    fuentes = [fuente("a"), fuente("b")]
    assert [rc.recolectar(con, fuentes) for _ in range(5)] == [0, 0, 1, 0, 0]
    red.respuestas["https://medio.pe/a"] = rss(("https://medio.pe/2", "Dos"))
    rc.recolectar(con, fuentes)
    assert rc.fallas_seguidas(con, "a") == 0


def test_avisa_si_pudieron_perderse_notas_entre_lecturas(red, con):
    def leer(*n):
        red.respuestas["https://medio.pe/medio"] = rss(*((f"https://medio.pe/{i}", f"Nota {i}") for i in n))
        rc.recolectar(con, [fuente()])
        return con.execute("SELECT detalle FROM lecturas ORDER BY id DESC").fetchone()[0]
    assert leer(1, 2) == ""
    assert leer(2, 3) == ""
    assert "pudieron perderse" in leer(4, 5)


def test_una_base_anterior_se_actualiza_sin_perder_notas(tmp_path):
    ruta = tmp_path / "vieja.sqlite"
    vieja = rc.sqlite3.connect(ruta)
    vieja.executescript(rc.ESQUEMAS[0] + "PRAGMA user_version = 1; INSERT INTO notas VALUES"
                        " (1, 'k', 'medio', 'https://medio.pe/a', 'Uno', NULL, 'h', NULL, 'rechaza', '2027-01-01', NULL);")
    vieja.close()
    for _ in range(2):
        con = rc.abrir(ruta)
        assert notas(con) == [("https://medio.pe/a", "Uno")]
        assert con.execute("SELECT count(*) FROM filtros").fetchone() == (0,)
        assert con.execute("PRAGMA user_version").fetchone() == (len(rc.ESQUEMAS),)
        con.close()


def test_una_base_de_otra_version_se_rechaza(con, tmp_path):
    con.execute("PRAGMA user_version = 9")
    con.close()
    with pytest.raises(SystemExit):
        rc.abrir(tmp_path / "estado" / "m.sqlite")

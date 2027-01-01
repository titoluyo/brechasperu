import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import comprobar_fuentes as cf  # noqa: E402
from validar import Cargador  # noqa: E402

AHORA = datetime(2027, 1, 1, 12, tzinfo=timezone.utc)
FUENTES = [yaml.load(p.read_text("utf-8"), Loader=Cargador) for p in sorted((RAIZ / "data/fuentes").glob("*.yaml"))]
AUTOMATICAS = [f for f in FUENTES if "endpoint" in f["recoleccion"]]


def rss(titulo="Nota", url="https://medio.pe/a", fecha="Thu, 31 Dec 2026 10:00:00 -0500"):
    return f"<rss><channel><item><title>{titulo}</title><link>{url}</link><pubDate>{fecha}</pubDate></item></channel></rss>".encode()


def fuente(**r):
    return {"dominios": ["medio.pe"], "recoleccion": {
        "metodo": "rss", "endpoint": "https://medio.pe/rss", "ia": "sin_restriccion", **r}}


def evaluar(cuerpo=None, robots="", codigo=200, final="https://medio.pe/rss", **r):
    return cf.evaluar(fuente(**r), robots, codigo, final, cuerpo or rss(), AHORA)[0]


def test_el_catalogo_tiene_al_menos_25_fuentes_automaticas_con_lector():
    assert len(AUTOMATICAS) >= 25
    for f in AUTOMATICAS:
        assert cf.lector(f["recoleccion"]["metodo"], f["recoleccion"]["endpoint"])


@pytest.mark.parametrize("texto, esperada", [
    ("Thu, 31 Dec 2026 10:00:00 -0500", "2026-12-31T10:00:00-05:00"),
    ("2027-01-01T05:46:14.863Z", "2027-01-01T05:46:14.863000+00:00"),
    ("2026-12-23 10:09:00.000", "2026-12-23T10:09:00-05:00"),
    ("  23 de diciembre de 2026 - 10:09 a. m.", "2026-12-23T00:00:00-05:00"),
    ("1 de septiembre de 2026", "2026-09-01T00:00:00-05:00"),
])
def test_fechas(texto, esperada):
    assert cf.leer_fecha(texto).isoformat() == esperada


@pytest.mark.parametrize("texto", [None, "", "ayer", "3 de brumario de 2026"])
def test_fechas_ilegibles(texto):
    assert cf.leer_fecha(texto) is None


def test_atom():
    cuerpo = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>T</title><link href="https://medio.pe/a"/><updated>2026-12-31T00:00:00Z</updated></entry></feed>'
    [nota] = cf.leer_rss(cuerpo)
    assert (nota.url, nota.titulo) == ("https://medio.pe/a", "T") and nota.fecha


def test_sitemap_de_noticias():
    cuerpo = b"""<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:n="http://www.google.com/schemas/sitemap-news/0.9">
    <url><loc>https://medio.pe/a</loc><lastmod>2027-01-01</lastmod><n:news><n:publication_date>2026-12-31</n:publication_date><n:title>T</n:title></n:news></url></urlset>"""
    [nota] = cf.leer_sitemap(cuerpo)
    assert (nota.url, nota.titulo, nota.fecha.day) == ("https://medio.pe/a", "T", 31)


def test_listado_gob_pe_une_cada_nota_con_su_fecha_y_no_la_repite():
    def tarjeta(n):
        return (f'<a data-ga-label="Nota &amp; {n}" href="/institucion/anpd/noticias/{n}-x"></a>'
                f'<time datetime="2026-12-0{n} 10:00:00.000"></time>'
                f'<a data-ga-label="Leer más" href="/institucion/anpd/noticias/{n}-x"></a>')
    notas = cf.leer_listado_gob_pe((tarjeta(2) + tarjeta(1)).encode())
    assert [(n.titulo, n.fecha.day) for n in notas] == [("Nota & 2", 2), ("Nota & 1", 1)]


def test_rastreador_no_entrega_el_enlace_ni_el_texto_del_atacante():
    cuerpo = b'[{"post_title": "Empresa", "discovered": "2026-12-01T00:00:00+00:00", "post_url": "http://x.onion/", "description": "secreto"}]'
    [nota] = cf.leer_ransomware_live(cuerpo)
    assert nota.url is None and "onion" not in repr(nota) and "secreto" not in repr(nota)


def test_xml_con_entidades_se_rechaza():
    with pytest.raises(ValueError):
        cf.leer_rss(b'<!DOCTYPE a [<!ENTITY b "c">]><rss/>')


@pytest.mark.parametrize("robots, permitido", [
    ("", True),
    ("User-agent: *\nDisallow:", True),
    ("User-agent: *\nDisallow: /", False),
    ("User-agent: *\nDisallow: /rss", False),
    ("User-agent: *\nDisallow: /\nAllow: /rss", True),
    ("User-agent: *\nDisallow: /*.xml$", True),
    ("User-agent: *\nDisallow: /*?s=*", True),
    ("User-agent: otro\nDisallow: /", True),
    ("User-agent: otro\nUser-agent: *\nDisallow: /", False),
    ("User-agent: news-feed-reader\nDisallow: /\n\nUser-agent: *\nAllow: /", False),
])
def test_robots(robots, permitido):
    assert cf.robots_permite(robots, "https://medio.pe/rss", "news-feed-reader/0.1") is permitido


@pytest.mark.parametrize("robots, rechaza", [
    ("User-agent: GPTBot\nUser-agent: ClaudeBot\nDisallow: /", True),
    ("User-agent: ClaudeBot\nAllow: /", False),
    ("User-agent: ClaudeBot\nDisallow: /buscar", False),
    ("User-agent: *\nDisallow: /", False),
])
def test_robots_de_ia(robots, rechaza):
    assert cf.robots_rechaza_ia(robots) is rechaza


def test_fuente_sana():
    assert evaluar() == []


@pytest.mark.parametrize("cambio, problema", [
    ({"codigo": 403}, "responde 403"),
    ({"final": "https://otro.pe/"}, "redirige a otro.pe"),
    ({"cuerpo": b"<!DOCTYPE html><html><p>Just a moment...</html>"}, "no se pudo leer"),
    ({"cuerpo": b"<rss><channel/></rss>"}, "ninguna con fecha"),
    ({"cuerpo": rss(titulo="")}, "sin título"),
    ({"cuerpo": rss(url="https://otro.pe/a")}, "de otro dominio"),
    ({"cuerpo": rss(fecha="Tue, 06 Jan 2026 15:01:43 +0000")}, "sin notas desde 2026-01-06"),
    ({"robots": "User-agent: ClaudeBot\nDisallow: /"}, "«ia» no coincide"),
])
def test_fallas(cambio, problema):
    assert problema in " ".join(evaluar(**cambio))

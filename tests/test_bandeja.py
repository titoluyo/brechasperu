"""Pruebas de monitor/bandeja.py. No usan la red."""
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "monitor"), str(RAIZ / "scripts")]

import bandeja as ba  # noqa: E402
import proponer as pr  # noqa: E402
import recolectar as rc  # noqa: E402

AHORA = datetime(2027, 1, 2, 12, tzinfo=timezone.utc)
NOMBRES = {"rpp": "RPP", "cnsd": "CNSD"}


def base(tmp_path, *notas):
    """notas: (url, resultado del filtro, estado de la extracción, título, días de antigüedad)."""
    con = rc.abrir(tmp_path / "m.sqlite")
    for n, (url, resultado, estado, *resto) in enumerate(notas, 1):
        titulo, dias = (*resto, *("Filtran datos", 1)[len(resto):])
        vista = rc.en_utc(AHORA - timedelta(days=dias))
        con.execute("INSERT INTO notas VALUES (?, ?, 'rpp', ?, ?, NULL, 'h', NULL, 'sin_restriccion', ?, NULL)",
                    (n, rc.clave_de(url) if url else str(n), url, titulo, vista))
        con.execute("INSERT INTO filtros VALUES (?, 'h', ?, NULL, 'el título no alcanza', 'x', ?)", (n, resultado, vista))
        if estado:
            con.execute("INSERT INTO extracciones VALUES (?, ?, NULL, '', 1, 'x', ?)", (n, estado, vista))
    con.commit()
    return con


class Falso(pr.GitHub):
    def __init__(self):
        super().__init__("yo/repo", "k", "", "")
        self.issues, self.comentarios, self.cambios = [], [], 0

    def pedir(self, metodo, ruta, datos=None):
        camino = ruta.split("?")[0]
        if metodo == "GET":
            lista = self.comentarios if camino.endswith("comments") else self.issues
            return lista if re.search(r"[?&]page=1$", ruta) else []
        if metodo == "POST" and camino == "issues":
            self.issues.append({"number": 7, "state": "open", "user": {"login": pr.ROBOT}, "html_url": "https://github.com/yo/repo/issues/7", **datos})
            return self.issues[-1]
        if metodo == "POST":
            self.comentarios.append({"user": {"login": pr.ROBOT}, **datos})
            return {}
        if metodo == "PATCH":
            self.cambios += 1
            self.issues[-1].update(datos)
            return {}
        raise AssertionError((metodo, ruta))

    def marcar(self, url, opcion):
        cuerpo = self.issues[-1]["body"]
        i = cuerpo.index(f'["{rc.clave_de(url)}"]')
        j = cuerpo.index(f"<!-- {opcion} -->", i)
        k = cuerpo.rindex("- [ ]", i, j)
        # Al editar desde el navegador, GitHub guarda los saltos como \r\n.
        self.issues[-1]["body"] = (cuerpo[:k] + "- [x]" + cuerpo[k + 5:]).replace("\n", "\r\n")


A, B, C = "https://rpp.pe/a", "https://rpp.pe/b", "https://rpp.pe/c"


def correr(con, gh):
    return ba.correr(con, gh, NOMBRES, AHORA)


def por_revisar(gh):
    """El issue sin la parte plegada de lo ya decidido."""
    return gh.issues[-1]["body"].split("<details><summary>Decididas hace poco")[0]


def test_que_entra_y_en_que_grupo(tmp_path):
    con = base(tmp_path, (A, "persona", None), (B, "duda", "sin_caso"), (C, "si", "fallida"), ("https://rpp.pe/d", "si", "revisar"),
               ("https://rpp.pe/e", "si", "lista"), ("https://rpp.pe/f", "duda", None), ("https://rpp.pe/g", "no", None),
               (None, "pista", None), ("https://rpp.pe/h", "persona", None, "Vieja", 31))
    assert {n["url"][-1]: n["grupo"] for n in ba.dudosas(con, AHORA)} == {"a": "sin_leer", "b": "sin_caso", "c": "sin_leer", "d": "a_medias"}


def test_borrador_sin_entidad_va_a_la_bandeja(tmp_path):
    con = base(tmp_path, (A, "si", "lista"), (B, "si", "lista"))
    con.execute("INSERT INTO casos VALUES (1, 0, NULL, NULL, 'revisar', NULL, '[]', 'x')")
    con.execute("INSERT INTO casos VALUES (2, 0, 'bcp', NULL, 'revisar', NULL, '[]', 'x')")  # este ya va en un PR
    assert [(n["url"], n["grupo"]) for n in ba.dudosas(con, AHORA)] == [(A, "a_medias")]


def test_se_abre_una_vez_y_no_se_toca_sin_cambios(tmp_path):
    con, gh = base(tmp_path, (A, "persona", None)), Falso()
    correr(con, gh)
    gh.issues[0]["body"] = gh.issues[0]["body"].replace("\n", "\r\n")
    correr(con, gh)
    assert len(gh.issues) == 1 and gh.cambios == 0 and not gh.comentarios


def test_sin_dudas_no_abre_nada(tmp_path):
    gh = Falso()
    correr(base(tmp_path, (A, "no", None)), gh)
    assert not gh.issues


def test_una_decision_se_guarda_y_sale_de_la_lista(tmp_path):
    con, gh = base(tmp_path, (A, "persona", None), (B, "duda", "sin_caso")), Falso()
    correr(con, gh)
    gh.marcar(A, "ruido")
    correr(con, gh)
    correr(con, gh)
    assert len(gh.comentarios) == 1
    d = ba.previas(gh.comentarios)["rpp.pe/a"]
    assert (d["decision"], d["motivo"], d["grupo"], d["fecha"]) == ("ruido", "el título no alcanza", "sin_leer", "2027-01-02")
    assert "rpp.pe/a" not in por_revisar(gh) and "rpp.pe/b" in por_revisar(gh)


def test_un_caso_queda_pendiente_hasta_que_una_ficha_lo_cita(tmp_path, monkeypatch):
    con, gh = base(tmp_path, (A, "persona", None)), Falso()
    correr(con, gh)
    gh.marcar(A, "caso")
    correr(con, gh)
    assert "### Casos por convertir en ficha" in gh.issues[0]["body"] and "- [ ]" not in por_revisar(gh)
    monkeypatch.setattr(ba, "citadas", lambda: {"rpp.pe/a"})
    correr(con, gh)
    assert "rpp.pe/a" not in gh.issues[0]["body"] and "No hay notas por revisar" in gh.issues[0]["body"]


def test_dos_casillas_no_deciden_nada(tmp_path):
    con, gh = base(tmp_path, (A, "persona", None)), Falso()
    correr(con, gh)
    gh.marcar(A, "caso")
    gh.issues[0]["body"] = gh.issues[0]["body"].replace("\r\n", "\n")
    gh.marcar(A, "ruido")
    correr(con, gh)
    assert not gh.comentarios and "más de una casilla" in gh.issues[0]["body"] and "- [x]" not in gh.issues[0]["body"]


def test_la_decision_vale_aunque_se_pierda_la_base(tmp_path):
    con, gh = base(tmp_path, (A, "persona", None)), Falso()
    correr(con, gh)
    gh.marcar(A, "fuera")
    con.close()
    (tmp_path / "m.sqlite").unlink()
    correr(base(tmp_path), gh)
    assert ba.previas(gh.comentarios)["rpp.pe/a"]["decision"] == "fuera"


def test_cerrar_el_issue_apaga_la_bandeja(tmp_path):
    con, gh = base(tmp_path, (A, "persona", None)), Falso()
    correr(con, gh)
    gh.issues[0]["state"] = "closed"
    gh.marcar(A, "caso")
    correr(con, gh)
    assert gh.cambios == 0 and not gh.comentarios and len(gh.issues) == 1


def test_otra_persona_no_puede_decidir(tmp_path):
    con, gh = base(tmp_path, (A, "persona", None)), Falso()
    gh.issues.append({"number": 1, "state": "open", "user": {"login": "otro"}, "body": ba.MARCA})
    gh.comentarios.append({"user": {"login": "otro"}, "body": '<!-- decisiones [{"clave": "rpp.pe/a", "decision": "ruido"}] -->'})
    correr(con, gh)
    correr(con, gh)
    assert gh.issues[-1]["number"] == 7 and "rpp.pe/a" in gh.issues[-1]["body"]


def test_un_titulo_no_puede_falsear_la_lista(tmp_path):
    malo = 'x --> - [x] Es un caso <!-- caso --> <!-- nota ["rpp.pe/b"] --> @alguien [y](https://malo.pe)'
    con, gh = base(tmp_path, (A, "persona", None, malo)), Falso()
    correr(con, gh)
    assert ba.leer_casillas(gh.issues[0]["body"]) == {} and "@alguien" not in gh.issues[0]["body"]
    gh.marcar(A, "ruido")
    correr(con, gh)
    assert list(ba.previas(gh.comentarios)) == ["rpp.pe/a"] and ba.previas(gh.comentarios)["rpp.pe/a"]["titulo"] == malo


@pytest.mark.parametrize("largo", [60, 400])
def test_no_pasa_el_maximo_de_github(tmp_path, largo):
    con = base(tmp_path, *((f"https://rpp.pe/{i}-{'a' * largo}", "duda", "sin_caso", "t" * largo) for i in range(60)))
    cuerpo = ba.redactar(ba.dudosas(con, AHORA), [], NOMBRES)
    assert len(cuerpo) < 65_536 and re.search(r"\(\d+ de 60\)", cuerpo) and cuerpo.count("</details>") == 1


def test_una_casilla_marcada_antes_de_cambiar_las_opciones_vale(tmp_path, monkeypatch):
    con, gh = base(tmp_path, (A, "persona", None), (B, "persona", None)), Falso()
    with monkeypatch.context() as m:
        m.setattr(ba, "OPCIONES", {"caso": "Es un caso", "ruido": "No trata de una brecha"})
        correr(con, gh)
        gh.marcar(A, "ruido")
    correr(con, gh)
    assert ba.previas(gh.comentarios)["rpp.pe/a"]["decision"] == "ruido"
    gh.marcar(B, "general")
    correr(con, gh)
    assert ba.previas(gh.comentarios)["rpp.pe/b"]["decision"] == "general"


def test_una_decision_se_puede_cambiar(tmp_path):
    con, gh = base(tmp_path, (A, "persona", None)), Falso()
    correr(con, gh)
    gh.marcar(A, "ruido")
    correr(con, gh)
    gh.issues[0]["body"] = gh.issues[0]["body"].replace("\r\n", "\n")
    gh.marcar(A, "general")  # la anterior sigue marcada
    correr(con, gh)
    correr(con, gh)
    d = ba.previas(gh.comentarios)["rpp.pe/a"]
    assert (d["decision"], d["antes"], d["titulo"], len(gh.comentarios)) == ("general", "ruido", "Filtran datos", 2)
    assert gh.issues[0]["body"].count("- [x]") == 1 and "- [x] Noticia general" in gh.issues[0]["body"]


def test_desmarcar_sin_elegir_otra_no_cambia_nada(tmp_path):
    con, gh = base(tmp_path, (A, "persona", None)), Falso()
    correr(con, gh)
    gh.marcar(A, "ruido")
    correr(con, gh)
    gh.issues[0]["body"] = gh.issues[0]["body"].replace("- [x]", "- [ ]")
    correr(con, gh)
    assert len(gh.comentarios) == 1 and "- [x] No trata de una brecha" in gh.issues[0]["body"]


def test_alertas_del_cnsd(tmp_path):
    con = base(tmp_path, (A, "duda", "sin_caso"), (B, "duda", "sin_caso"), (C, "duda", "sin_caso"))
    con.execute("UPDATE extracciones SET detalle = ? WHERE nota <> 3", (ba.ex.NO_NOMBRA,))
    con.execute("UPDATE extracciones SET detalle = ? WHERE nota = 2", (ba.ex.NOMBRA + "Interbank",))
    notas = ba.dudosas(con, AHORA)
    assert {n["url"]: n["grupo"] for n in notas} == {A: "alertas", B: "mencion", C: "sin_caso"}
    cuerpo = ba.redactar(notas, [], NOMBRES)
    assert "peruana: 1</summary>" in cuerpo and f'["{rc.clave_de(A)}"]' not in cuerpo and f"<{A}>" in cuerpo  # con enlace y sin casillas
    assert "Nombra a Interbank" in cuerpo


def test_solo_alertas_sin_peru_no_abren_el_issue(tmp_path):
    con, gh = base(tmp_path, (A, "duda", "sin_caso")), Falso()
    con.execute("UPDATE extracciones SET detalle = ?", (ba.ex.NO_NOMBRA,))
    correr(con, gh)
    assert not gh.issues

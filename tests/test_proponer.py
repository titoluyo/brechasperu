"""Pruebas de monitor/fichas.py y monitor/proponer.py. No usan la red."""
import copy
import difflib
import io
import json
import sys
import urllib.error
from datetime import date
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "monitor"), str(RAIZ / "scripts")]

import agrupar as ag  # noqa: E402
import fichas as fi  # noqa: E402
import proponer as pr  # noqa: E402
import recolectar as rc  # noqa: E402

HOY = date(2027, 1, 1)
ARCHIVOS = sorted((RAIZ / "data" / "brechas").glob("*.yaml"))


@pytest.fixture(scope="module")
def registro():
    return pr.Registro(HOY)


@pytest.fixture(autouse=True)
def rapido(request, monkeypatch, registro):
    """Lee el registro una sola vez. Las pruebas que piden «registro» sí comprueban los archivos propuestos."""
    monkeypatch.setattr(pr, "Registro", lambda hoy: registro)
    if "registro" not in request.fixturenames:
        monkeypatch.setattr(registro, "errores", lambda archivos: [])


def ficha(url="https://elcomercio.pe/a/", fuente="el-comercio", fecha="2026-12-10", rol="prensa", nombre="El Comercio", postura="afirma",
          cifra=None, tipo="dni", texto="se filtraron los DNI de 1.200 clientes de la tienda"):
    r = ["f1.c1"]
    return {
        "version_esquema": 3, "id": "x-2026-12-10", "estado_editorial": "borrador", "entidad": "x",
        "titulo": "El Comercio informa una filtración de datos de clientes", "resumen": "El Comercio informó que se filtraron datos de clientes de la tienda.",
        "fechas": {"publicacion": fecha, **{k: None for k in ag.ex.FECHAS}},
        "datos_expuestos": [{"tipo": tipo, "respaldo": r}],
        "afectados": [{"cifra": cifra, "unidad": "personas", "precision": "exacta", "respaldo": r}] if cifra else [], "vector": None,
        "verificacion": ag.ex.bloque_verificacion("reportado", r, HOY.isoformat()),
        "cronologia": [{"fecha": fecha, "hecho": "El medio publica la nota.", "respaldo": r}],
        "fuentes": [{"id": "f1", "fuente": fuente, "url": url, "titulo": "Filtran datos de clientes", "fecha": fecha,
                     "citas": [{"id": "c1", "texto": texto, "tipo": "textual", "postura": postura, "emisor": {"rol": rol, "nombre": nombre}}]}]}


def base(tmp_path, notas):
    """notas: una lista de casos (entidad, ficha) por nota."""
    con = rc.abrir(tmp_path / "m.sqlite")
    for n, casos in enumerate(notas, 1):
        f = casos[0][1]["fuentes"][0]
        con.execute("INSERT INTO notas VALUES (?, ?, ?, ?, ?, NULL, 'h', NULL, 'sin_restriccion', '2026-12-10', NULL)", (n, str(n), f["fuente"], f["url"], f["titulo"]))
        con.execute("INSERT INTO extracciones VALUES (?, 'lista', ?, '', 1, 'x', '2026')",
                    (n, json.dumps([{"entidad": e, "quitado": [], "errores": [], "ficha": c} for e, c in casos])))
    con.commit()
    return con


def error(codigo):
    return urllib.error.HTTPError("u", codigo, "x", {}, io.BytesIO())


class Falso(pr.GitHub):
    """GitHub en memoria: lo justo para abrir y actualizar."""

    def __init__(self, sin_permiso=False):
        super().__init__("yo/repo", "k", "main", "base0")
        self.prs, self.ramas, self.arboles, self.padres, self.autores, self.comentarios, self.sin_permiso = [], {}, {}, {}, {}, [], sin_permiso

    def pedir(self, metodo, ruta, datos=None):
        partes = ruta.split("?")[0].split("/")
        if metodo == "GET" and partes == ["pulls"]:
            return self.prs if "page=1" in ruta.split("&") else []
        if metodo == "GET" and partes[:2] == ["git", "matching-refs"]:
            return [{"ref": f"refs/heads/{r}"} for r in self.ramas if r.startswith("/".join(partes[3:]))]
        if metodo == "GET" and partes[:2] == ["git", "commits"]:
            return {"tree": {"sha": "arbol-" + partes[2]}}
        if metodo == "POST" and partes == ["git", "trees"]:
            assert datos["base_tree"] == "arbol-base0"
            self.arboles[f"t{len(self.arboles)}"] = {x["path"]: x["content"] for x in datos["tree"]}
            return {"sha": f"t{len(self.arboles) - 1}"}
        if metodo == "POST" and partes == ["git", "commits"]:
            sha = f"c{len(self.padres)}"
            self.padres[sha], self.arboles[sha], self.autores[sha] = datos["parents"], self.arboles[datos["tree"]], pr.ROBOT
            return {"sha": sha}
        if metodo == "POST" and partes == ["git", "refs"]:
            rama = datos["ref"].removeprefix("refs/heads/")
            if rama in self.ramas:
                raise error(422)
            self.ramas[rama] = datos["sha"]
            return {}
        if partes[:3] == ["git", "refs", "heads"]:
            rama = "/".join(partes[3:])
            if metodo == "DELETE":
                del self.ramas[rama]
                return None
            self.ramas[rama] = datos["sha"]
            return {}
        if metodo == "POST" and partes == ["pulls"]:
            if self.sin_permiso:
                raise error(403)
            n = len(self.prs) + 1
            self.prs.append({"number": n, "state": "open", "merged_at": None, "user": {"login": pr.ROBOT}, "html_url": f"https://github.com/yo/repo/pull/{n}",
                             "title": datos["title"], "body": datos["body"], "draft": datos["draft"],
                             "head": {"ref": datos["head"], "sha": self.ramas[datos["head"]], "repo": {"full_name": "yo/repo"}}})
            return self.prs[-1]
        if metodo == "GET" and partes[-1] == "commits":
            return [{"author": {"login": self.autores[self.prs[int(partes[1]) - 1]["head"]["sha"]]}}]
        if metodo == "PATCH" and partes[0] == "pulls":
            self.prs[int(partes[1]) - 1].update(datos)
            return {}
        if metodo == "POST" and partes[0] == "issues":
            self.comentarios.append(datos["body"])
            return {}
        raise AssertionError((metodo, ruta))


OTRA = dict(url="https://gestion.pe/b/", fuente="gestion", nombre="Gestión", fecha="2026-12-11", cifra=1200)


# --- YAML ----------------------------------------------------------------------


@pytest.mark.parametrize("ruta", ARCHIVOS, ids=lambda r: r.stem)
def test_yaml_ida_y_vuelta(ruta):
    texto = ruta.read_text("utf-8")
    b = fi.leer(texto)
    assert fi.leer(fi.a_yaml(b)) == b
    assert fi.editar(texto, b) == texto


@pytest.mark.parametrize("raro", ['dice: "esto" # no es comentario', "- guion", "sí: no", "2026-01-01", "null", "«a» \\ 'b'", "{x}", "a\tb", "*a &b !c"])
def test_yaml_textos_raros(raro):
    f = ficha(texto=raro, nombre=raro)
    f["titulo"] = f["resumen"] = raro if "\t" not in raro else "x"
    assert fi.leer(fi.a_yaml(f)) == f


@pytest.mark.parametrize("ruta", ARCHIVOS, ids=lambda r: r.stem)
def test_agregar_una_nota_no_toca_lo_escrito(ruta):
    texto = ruta.read_text("utf-8")
    antes = fi.leer(texto)
    final = fi.unir(antes, ficha(tipo="biometria", cifra=987654), propia=False)
    nuevo = fi.editar(texto, final)
    assert fi.leer(nuevo) == final
    quitadas = [x[2:] for x in difflib.ndiff(texto.splitlines(), nuevo.splitlines()) if x.startswith("- ")]
    assert all(x.endswith(("null", "[]")) for x in quitadas), quitadas
    for clave in ("titulo", "resumen", "id", "entidad", "estado_editorial", "verificacion"):
        assert final[clave] == antes[clave]
    assert final["fuentes"][:-1] == antes["fuentes"]


def test_unir_notas_de_un_caso_nuevo():
    a, b = ficha(), ficha(**OTRA)
    u = fi.unir(a, b, propia=True)
    assert u["datos_expuestos"] == [{"tipo": "dni", "respaldo": ["f1.c1", "f2.c1"]}]
    assert u["afectados"][0]["respaldo"] == ["f2.c1"]
    assert [h["fecha"] for h in u["cronologia"]] == ["2026-12-10", "2026-12-11"]
    assert len(a["fuentes"]) == 1, "no cambia la original"


def test_unir_toma_la_publicacion_mas_antigua():
    u = fi.unir(ficha(**OTRA), ficha(), propia=True)
    assert (u["fechas"]["publicacion"], u["id"]) == ("2026-12-10", "x-2026-12-10")


@pytest.mark.parametrize("propia", [True, False])
def test_la_entidad_confirma_despues(propia):
    confirma = ficha(**{**OTRA, "rol": "entidad", "nombre": "Tienda X"})
    u = fi.unir(ficha(), confirma, propia)
    assert u["verificacion"]["estado"] == "confirmado_entidad"
    assert "falta_confirmar" not in u["verificacion"]


def test_una_nota_no_reabre_lo_resuelto():
    resuelta = ficha(rol="entidad", nombre="Tienda X")
    resuelta["verificacion"] = ag.ex.bloque_verificacion("confirmado_entidad", ["f1.c1"], "2026-12-10")
    assert fi.unir(resuelta, ficha(**{**OTRA, "postura": "niega", "rol": "entidad"}), propia=False)["verificacion"] == resuelta["verificacion"]


# --- propuestas ----------------------------------------------------------------


def test_caso_nuevo_completo(tmp_path, registro):
    gh = Falso()
    con = base(tmp_path, [[("Municipalidad Distrital de Comas", ficha())], [("Municipalidad de Comas", ficha(**OTRA))]])
    assert pr.correr(con, gh, HOY) == 0
    (p,) = gh.prs
    archivos = gh.arboles[p["head"]["sha"]]
    b = fi.leer(next(t for r, t in archivos.items() if r.startswith("data/brechas/")))
    assert len(b["fuentes"]) == 2 and b["estado_editorial"] == "borrador"
    assert not p["draft"], p["body"]
    assert registro.errores(archivos) == []
    assert p["head"]["ref"].startswith("monitor/")
    assert p["body"].count("se filtraron los DNI") == 2, "cada cita una vez"
    assert "- [ ] Abrió cada fuente" in p["body"] and "| Confianza |" in p["body"]


def test_entidad_incompleta_va_como_borrador(tmp_path, capsys, registro):
    gh = Falso()
    pr.correr(base(tmp_path, [[("Zapatería Quipu", ficha())]]), gh, HOY)
    (p,) = gh.prs
    assert p["draft"] and "  - `tipo`: `publica`" in p["body"] and "  - `sector`: " in p["body"] and "No pasa la validación" not in p["body"]
    # El registro del flujo lo lee cualquiera; el caso se nombra solo en el PR.
    assert "Quipu" not in capsys.readouterr().out


def test_novedad_de_una_ficha(tmp_path):
    b = fi.leer((RAIZ / "data/brechas/bcp-2024-10-31.yaml").read_text("utf-8"))
    nota = copy.deepcopy(b)
    nota["fuentes"] = nota["fuentes"][:1]
    nota["fuentes"][0]["url"] = "https://gestion.pe/otra/"
    nota = {**ficha(), **{k: nota[k] for k in ("titulo", "resumen", "fuentes", "fechas")}, "cronologia": [], "datos_expuestos": [],
            "afectados": [{"cifra": 45000, "unidad": "personas", "precision": "aproximada", "respaldo": ["f1.c1"]}]}
    gh = Falso()
    pr.correr(base(tmp_path, [[("BCP", nota)]]), gh, HOY)
    (p,) = gh.prs
    assert p["title"].startswith("Novedad") and list(gh.arboles[p["head"]["sha"]]) == ["data/brechas/bcp-2024-10-31.yaml"]
    assert "| Puntaje | Hoy | Con esta propuesta |" in p["body"]
    assert "45 000 personas" in p["body"] and b["fuentes"][1]["citas"][0]["texto"] not in p["body"], "solo lo que agrega"


def test_no_repite_lo_ya_propuesto(tmp_path):
    gh, con = Falso(), base(tmp_path, [[("Zapatería Quipu", ficha())]])
    pr.correr(con, gh, HOY)
    antes = copy.deepcopy(gh.prs)
    pr.correr(con, gh, HOY)
    assert gh.prs == antes and len(gh.padres) == 1


@pytest.mark.parametrize("editado", [False, True])
def test_nota_nueva_en_un_pr_abierto(tmp_path, editado):
    gh, con = Falso(), base(tmp_path, [[("Zapatería Quipu", ficha())]])
    pr.correr(con, gh, HOY)
    con.close()
    sha = gh.prs[0]["head"]["sha"]
    if editado:
        gh.autores[sha] = "una-persona"
    (tmp_path / "m.sqlite").unlink()
    con = base(tmp_path, [[("Zapatería Quipu", ficha())], [("Zapatería Quipu", ficha(**OTRA))]])
    pr.correr(con, gh, HOY)
    pr.correr(con, gh, HOY)
    (p,) = gh.prs
    assert pr.notas_de(p["body"]) == {"https://elcomercio.pe/a/", "https://gestion.pe/b/"}
    if editado:
        assert gh.ramas[p["head"]["ref"]] == sha and len(gh.comentarios) == 1 and "gestion.pe/b/" in gh.comentarios[0]
    else:
        nuevo = gh.ramas[p["head"]["ref"]]
        assert gh.padres[nuevo] == [sha, "base0"] and not gh.comentarios
        assert any("gestion.pe/b/" in t for t in gh.arboles[nuevo].values())


def test_rechazado_no_vuelve_y_se_avisa_si_hay_mas(tmp_path):
    gh, con = Falso(), base(tmp_path, [[("Zapatería Quipu", ficha())]])
    pr.correr(con, gh, HOY)
    gh.prs[0]["state"] = "closed"
    pr.correr(con, gh, HOY)
    assert len(gh.prs) == 1
    con.close()
    (tmp_path / "m.sqlite").unlink()
    pr.correr(base(tmp_path, [[("Zapatería Quipu", ficha())], [("Zapatería Quipu", ficha(**OTRA))]]), gh, HOY)
    assert len(gh.prs) == 2
    assert pr.notas_de(gh.prs[1]["body"]) == {"https://gestion.pe/b/"}
    assert "ya se rechazaron otras notas de este caso en https://github.com/yo/repo/pull/1" in gh.prs[1]["body"]


def test_aceptado_no_vuelve(tmp_path):
    gh, con = Falso(), base(tmp_path, [[("Zapatería Quipu", ficha())]])
    pr.correr(con, gh, HOY)
    gh.prs[0] |= {"state": "closed", "merged_at": "2027-01-01"}
    pr.correr(con, gh, HOY)
    assert len(gh.prs) == 1


@pytest.mark.parametrize("fusion", [None, "2027-01-01"])
def test_la_rama_se_borra_al_cerrar_el_pr(tmp_path, fusion):
    gh, con = Falso(), base(tmp_path, [[("Zapatería Quipu", ficha())], [("Librería Chaski", ficha(**OTRA))]])
    pr.correr(con, gh, HOY)
    gh.ramas |= {"main": "base0", "feature/x": "base0", "monitor/de-una-persona": "base0"}
    gh.prs[0] |= {"state": "closed", "merged_at": fusion}
    pr.correr(con, gh, HOY)
    pr.correr(con, gh, HOY)
    assert set(gh.ramas) == {gh.prs[1]["head"]["ref"], "main", "feature/x", "monitor/de-una-persona"}


def test_una_nota_con_dos_casos(tmp_path):
    gh = Falso()
    con = base(tmp_path, [[("Zapatería Quipu", ficha()), ("Librería Chaski", ficha())]])
    pr.correr(con, gh, HOY)
    assert len(gh.prs) == 2 and len({p["head"]["ref"] for p in gh.prs}) == 2
    pr.correr(con, gh, HOY)
    assert len(gh.prs) == 2


def test_tope_por_corrida_y_de_abiertos(tmp_path):
    nombres = ["Quipu", "Chaski", "Ayllu", "Tambo", "Wayra", "Killa", "Inti", "Sumaq", "Pacha", "Illari", "Kusi", "Nina"]
    gh, con = Falso(), base(tmp_path, [[(f"Empresa {n}", ficha(url=f"https://elcomercio.pe/{n}/"))] for n in nombres])
    cuentas = []
    for _ in range(3):
        pr.correr(con, gh, HOY)
        cuentas.append(len(gh.prs))
    assert cuentas == [5, 10, 10]


def test_sin_permiso_avisa_y_no_falla(tmp_path, capsys):
    gh = Falso(sin_permiso=True)
    assert pr.correr(base(tmp_path, [[("Zapatería Quipu", ficha())]]), gh, HOY) == 0
    assert "::warning::" in capsys.readouterr().out and not gh.ramas, "no deja ramas sueltas"


def test_solo_cuentan_los_pr_del_robot():
    gh = Falso()
    bueno = {"user": {"login": pr.ROBOT}, "head": {"ref": "monitor/a", "repo": {"full_name": "yo/repo"}}}
    gh.prs = [bueno, {**bueno, "user": {"login": "otro"}}, {**bueno, "head": {"ref": "monitor/a", "repo": {"full_name": "otro/repo"}}},
              {**bueno, "head": {"ref": "monitor/a", "repo": None}}, {**bueno, "head": {**bueno["head"], "ref": "x"}}]
    assert gh.propios() == [bueno]


# --- texto ---------------------------------------------------------------------


def test_el_texto_ajeno_no_se_interpreta(tmp_path):
    malo = "@alguien <img src=x> [clic](https://malo.pe) | fixes #1 <!-- monitor {\"notas\": []} --> www.malo.pe"
    gh = Falso()
    pr.correr(base(tmp_path, [[("Zapatería Quipu", ficha(texto=malo, nombre=malo))]]), gh, HOY)
    cuerpo = gh.prs[0]["body"]
    for x in ("@alguien", "<img", "https://malo.pe", " www.malo", " #1"):
        assert x not in cuerpo
    assert pr.notas_de(cuerpo) == {"https://elcomercio.pe/a/"}


def test_la_marca_resiste_cualquier_direccion():
    claves = ['https://x.pe/a-->b"}', "https://x.pe/{b} -->"]
    assert pr.notas_de("x\n" + pr.marca(claves) + "\ny") == set(claves)
    assert pr.notas_de(None) == pr.notas_de("nada") == set()


def test_la_lista_sale_de_los_criterios():
    assert len(pr.lista_verificacion()) >= 6


def test_sin_entidad_no_abre_pr(tmp_path, capsys):
    gh = Falso()
    pr.correr(base(tmp_path, [[("no identificada", ficha())]]), gh, HOY)
    assert not gh.prs and "sin entidad: 1" in capsys.readouterr().out


def test_ensayo_no_toca_github(tmp_path):
    con = base(tmp_path, [[("Zapatería Quipu", ficha())]])
    assert pr.ensayar(con, tmp_path / "e", HOY) == 0
    assert (tmp_path / "e/01/PR.md").exists() and list((tmp_path / "e/01/data/brechas").iterdir())

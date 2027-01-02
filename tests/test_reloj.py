"""Prueba los frenos de .github/workflows/reloj.yml con un «gh» falso. No usa la red."""
import json
import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

FLUJOS = Path(__file__).resolve().parent.parent / ".github" / "workflows"
GH = """#!/bin/bash
echo "$*" >> "$REGISTRO"
case "$*" in
  *created_at*) echo "$CREADA" ;;
  *runs?per_page*) echo "$NUEVAS" ;;
  *"$ROTO"*) exit 1 ;;
esac
"""


def correr(tmp_path, minutos, nuevas=0, roto="nada"):
    (paso,) = yaml.safe_load((FLUJOS / "reloj.yml").read_text("utf-8"))["jobs"]["lanzar"]["steps"]
    for nombre, texto in (("gh", GH), ("sleep", "#!/bin/bash\n")):
        (tmp_path / nombre).write_text(texto)
        (tmp_path / nombre).chmod(0o755)
    creada = (datetime.now(timezone.utc) - timedelta(minutes=minutos)).strftime("%Y-%m-%dT%H:%M:%SZ")
    registro = tmp_path / "r"
    env = {"PATH": f"{tmp_path}:{os.environ['PATH']}", "REGISTRO": str(registro), "CREADA": creada, "NUEVAS": str(nuevas), "ROTO": roto,
           "FLUJOS": "f", "CORRIDA": "c", "RUN_ID": "5", "RAMA": "main"}
    r = subprocess.run(["bash", "-e", "-c", paso["run"]], env=env, capture_output=True, text=True)
    return r.returncode, [x.split()[3] for x in registro.read_text().splitlines() if "POST" in x]


def test_espera_lanza_y_sigue(tmp_path):
    assert correr(tmp_path, 45) == (0, ["f/reloj.yml/dispatches", "f/recolector.yml/dispatches"])


def test_sin_espera_no_entra_en_bucle(tmp_path):
    assert correr(tmp_path, 1) == (1, [])


def test_nunca_hay_dos_cadenas(tmp_path):
    assert correr(tmp_path, 45, nuevas=1) == (0, ["f/recolector.yml/dispatches"])


@pytest.mark.parametrize("roto, otro", [("reloj.yml/dis", "recolector"), ("recolector.yml/dis", "reloj")])
def test_una_falla_se_reintenta_y_no_frena_lo_otro(tmp_path, roto, otro):
    codigo, lanzados = correr(tmp_path, 45, roto=roto)
    assert codigo == 1 and len(lanzados) == 5 and lanzados.count(f"f/{otro}.yml/dispatches") == 1


def test_el_recolector_acepta_lo_que_envia_el_reloj():
    flujo = yaml.safe_load((FLUJOS / "recolector.yml").read_text("utf-8"))
    assert "minutos" in flujo[True]["workflow_dispatch"]["inputs"]  # YAML lee «on» como verdadero
    assert "inputs[minutos]=" in (FLUJOS / "reloj.yml").read_text("utf-8")
    assert {"minutos", "fuentes"} == set(flujo[True]["workflow_dispatch"]["inputs"])  # lo que envía reloj-privado.mjs


def test_solo_la_rama_principal_toca_lo_publico():
    principal = "github.ref_name == github.event.repository.default_branch"
    for archivo, trabajo in (("sitio.yml", "desplegar"), ("recolector.yml", "proponer")):
        assert principal in yaml.safe_load((FLUJOS / archivo).read_text("utf-8"))["jobs"][trabajo]["if"]


# --- repositorio privado -------------------------------------------------------


def node(programa, *args):
    r = subprocess.run(["node", "--input-type=module", "-e", programa, *args], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def trabajos(privado, evento="workflow_dispatch", cita=None, leidas="5", fuentes=""):
    """Qué trabajos correrían. Las condiciones de Actions usadas aquí son también JavaScript válido."""
    flujos = [yaml.safe_load((FLUJOS / f).read_text("utf-8"))["jobs"] for f in ("reloj.yml", "recolector.yml")]
    datos = {"condiciones": {n: j["if"] for f in flujos for n, j in f.items()}, "inputs": {"fuentes": fuentes} if evento == "workflow_dispatch" else {},
             "needs": {"recolectar": {"outputs": {"leidas": leidas}}},
             "github": {"event_name": evento, "ref_name": "main", "event": {"schedule": cita, "repository": {"private": privado, "default_branch": "main"}}}}
    return set(node("""
        const d = JSON.parse(process.argv[1]);
        const corre = (c) => new Function("github", "inputs", "needs", "cancelled", `return Boolean(${c})`)(d.github, d.inputs, d.needs, () => false);
        console.log(JSON.stringify(Object.keys(d.condiciones).filter((n) => corre(d.condiciones[n]))));""", json.dumps(datos)))


TODO = {"lanzar", "recolectar", "proponer"}
PRIVADA = "37 */3 * * *"


@pytest.mark.parametrize("corrida, esperado", [
    # Público: como siempre, también cuando no tocaba leer nada.
    ({"privado": False}, TODO),
    ({"privado": False, "evento": "schedule", "cita": "7,22,52 * * * *", "leidas": "0"}, TODO),
    # Privado: sin Reloj, una sola cita del cron y sin trabajos en vano.
    ({"privado": True}, {"recolectar", "proponer"}),
    ({"privado": True, "fuentes": "andina"}, {"recolectar"}),
    ({"privado": True, "leidas": "0"}, {"recolectar"}),
    ({"privado": True, "evento": "schedule", "cita": PRIVADA}, {"recolectar", "proponer"}),
])
def test_que_corre_segun_la_visibilidad(corrida, esperado):
    assert trabajos(**corrida) == esperado


def test_en_privado_no_corren_las_otras_citas():
    citas = [c["cron"] for c in yaml.safe_load((FLUJOS / "recolector.yml").read_text("utf-8"))[True]["schedule"]]
    assert PRIVADA in citas
    for cita in set(citas) - {PRIVADA}:
        assert "recolectar" not in trabajos(True, "schedule", cita)


@pytest.mark.parametrize("cron, respuestas, esperado", [
    ("TODAS", [204], {"fuentes": [""], "falla": None}),
    ("ANDINA", [204], {"fuentes": ["andina"], "falla": None}),
    ("TODAS", [502, 0, 204], {"fuentes": ["", "", ""], "falla": None}),
    ("TODAS", [502, 502, 502], {"fuentes": ["", "", ""], "falla": "GitHub respondió 502"}),
    ("TODAS", [401], {"fuentes": [""], "falla": "GitHub respondió 401"}),
])
def test_reloj_de_cloudflare(cron, respuestas, esperado):
    assert node("""
        const [ruta, cron, respuestas] = process.argv.slice(1);
        const reloj = await import(ruta), cola = JSON.parse(respuestas), fuentes = [];
        globalThis.fetch = async (url, p) => {
          if (url !== "https://api.github.com/repos/org/repo/actions/workflows/recolector.yml/dispatches") throw new Error(url);
          fuentes.push(JSON.parse(p.body).inputs.fuentes);
          const estado = cola.shift();
          if (!estado) throw new Error("sin red");
          return { ok: estado < 300, status: estado };
        };
        let falla = null;
        try { await reloj.default.scheduled({ cron: reloj[cron] }, { REPO: "org/repo", GITHUB_TOKEN: "x", SEGUNDO: 0 }); } catch (e) { falla = e.message; }
        console.log(JSON.stringify({ fuentes, falla }));""",
                str(FLUJOS.parent.parent / "monitor" / "reloj-privado.mjs"), cron, json.dumps(respuestas)) == esperado

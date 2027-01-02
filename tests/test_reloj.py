"""Prueba los frenos de .github/workflows/reloj.yml con un «gh» falso. No usa la red."""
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


def test_solo_la_rama_principal_toca_lo_publico():
    principal = "github.ref_name == github.event.repository.default_branch"
    for archivo, trabajo in (("sitio.yml", "desplegar"), ("recolector.yml", "proponer")):
        assert principal in yaml.safe_load((FLUJOS / archivo).read_text("utf-8"))["jobs"][trabajo]["if"]

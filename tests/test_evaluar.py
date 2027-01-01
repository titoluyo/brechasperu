import json
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import anthropic
import httpx2
import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "monitor"))
import evaluar as ev  # noqa: E402

fl = ev.fl
CASOS = ev.cargar()
FUENTES = {f["slug"]: f for f in fl.rc.cargar_fuentes()}
PERU = fl.nombres_peruanos()


class Modelo:
    """Responde siempre lo que diga la función, con la forma de la API."""

    def __init__(self, clase_de):
        self.clase_de, self.messages = clase_de, self

    def create(self, **p):
        clase = self.clase_de(json.loads(p["messages"][0]["content"])["titular"])
        if isinstance(clase, Exception):
            raise clase
        texto = json.dumps({"motivo": "porque sí", "clase": clase})
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=texto)],
                               model=p["model"], usage=SimpleNamespace(input_tokens=1000, output_tokens=100))


def correr(clase_de):
    cliente = ev.Medidor(Modelo(clase_de))
    return [ev.evaluar_caso(c, FUENTES, PERU, cliente) for c in CASOS], cliente


def test_los_casos_estan_bien_formados():
    assert len({fl.rc.normalizar(c["titular"]) for c in CASOS}) == len(CASOS)
    for c in CASOS:
        assert c["espera"] in ("si", "duda", "no") and c["grupo"] in ("ajuste", "reserva"), c
        assert c["origen"] in ("registro", "corrida", "busqueda", "inventado") and c["url"].startswith("https://"), c
    for espera in ("si", "no"):
        grupos = Counter(c["grupo"] for c in CASOS if c["espera"] == espera)
        assert 0.25 < grupos["reserva"] / grupos.total() < 0.4


def test_ningun_caso_es_de_una_fuente_que_rechaza_la_ia():
    assert not [c for c in CASOS if FUENTES[c["fuente"]]["recoleccion"]["ia"] == "rechaza"]
    assert not [c for c in CASOS if FUENTES[c["fuente"]]["tipo"] == "atacante"]


def test_las_palabras_clave_llegan_al_minimo():
    filas = [ev.evaluar_caso(c, FUENTES, PERU, None) for c in CASOS]
    assert ev.cumple(filas), ev.informe(filas)


def test_lo_que_debe_descartarse_llega_al_modelo():
    """Lo que ya quitan las palabras clave no mide al modelo."""
    assert all(ev.pasa(ev.evaluar_caso(c, FUENTES, PERU, None)) for c in CASOS if c["espera"] == "no")


def test_las_respuestas_correctas_cumplen_y_una_respuesta_fija_no():
    espera = {c["titular"]: c["espera"] for c in CASOS}
    correctas = {"si": "brecha_peru", "duda": "no_se_puede_saber", "no": "ruido"}
    filas, cliente = correr(lambda t: correctas[espera[t]])
    assert all(k == n for k, n in ev.metricas(filas).values()) and ev.cumple(filas)
    assert cliente.usd == pytest.approx(len(CASOS) * (1000 * 0.10 + 100 * 0.50) / 1e6)
    for fija in fl.CLASES:
        assert not ev.cumple(correr(lambda t, f=fija: f)[0]), fija


def test_una_falla_de_la_api_no_cuenta_como_error_del_filtro():
    caida = anthropic.APIConnectionError(request=httpx2.Request("POST", "https://api.anthropic.com"))
    filas, _ = correr(lambda t: caida)
    assert all(n == 0 for _, n in ev.metricas(filas).values())
    assert f"Sin medir: {len(CASOS)}" in ev.informe(filas)


def test_el_informe_no_muestra_los_errores_de_la_reserva():
    filas, _ = correr(lambda t: "ruido")
    ajuste, reserva = (next(c["titular"] for c in CASOS if c["espera"] == "si" and c["grupo"] == g) for g in ("ajuste", "reserva"))
    assert ajuste in ev.informe(filas) and reserva not in ev.informe(filas)
    assert reserva in ev.informe(filas, con_reserva=True)


def test_sin_clave_avisa_y_no_mide(monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(sys, "argv", ["evaluar.py"])
    assert ev.main() == 2 and "ANTHROPIC_API_KEY" in capsys.readouterr().out


def test_intervalo():
    assert ev.intervalo(0, 0) == (0.0, 1.0)
    bajo, alto = ev.intervalo(95, 100)
    assert 0.88 < bajo < 0.90 and 0.97 < alto < 0.99

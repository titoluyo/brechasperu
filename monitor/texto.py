"""Texto de una nota a partir de su HTML, y búsqueda de citas literales en él. Nada de esto se guarda."""
from __future__ import annotations

import html
import io
import json
import re
import unicodedata
from html.parser import HTMLParser

BLOQUES = {"p", "h1", "h2", "h3", "h4", "li", "blockquote", "td", "div", "section", "article", "main", "br", "tr", "figcaption"}
OMITIR = {"script", "style", "noscript", "nav", "header", "footer", "aside", "form", "button", "svg", "iframe", "template", "select"}
VACIOS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
MIN_PARRAFO = 40  # menos que esto suele ser un botón, un crédito o un enlace
COMILLAS = str.maketrans({"“": '"', "”": '"', "„": '"', "«": '"', "»": '"', "‘": "'", "’": "'", "´": "'", "`": "'",
                          "–": "-", "—": "-", "‑": "-", "…": "...", "\u00ad": "", "\u200b": "", "\ufeff": ""})


class _Lector(HTMLParser):
    """Párrafos visibles de cada zona, y los datos estructurados de la página."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.pila: list[str] = []
        self.parrafos: list[tuple[str, bool]] = []  # texto y si está dentro de <article> o <main>
        self.actual: list[str] = []
        self.ld: list[str] = []
        self.en_ld = False

    def _cerrar(self):
        t = " ".join("".join(self.actual).split())
        if t:
            self.parrafos.append((t, any(x in ("article", "main") for x in self.pila)))
        self.actual = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.en_ld = dict(attrs).get("type") == "application/ld+json"
            if self.en_ld:
                self.ld.append("")
        if tag in BLOQUES:
            self._cerrar()
        if tag not in VACIOS:
            self.pila.append(tag)

    def handle_endtag(self, tag):
        if tag in BLOQUES:
            self._cerrar()
        if tag == "script":
            self.en_ld = False
        if tag in self.pila:  # tolera etiquetas sin cerrar
            while self.pila.pop() != tag:
                pass

    def handle_data(self, data):
        if self.en_ld:
            self.ld[-1] += data
        elif not OMITIR.intersection(self.pila):
            self.actual.append(data)


def _cuerpo_declarado(bloques: list[str]) -> str:
    """El articleBody más largo de los datos estructurados."""
    mejor = ""

    def recorrer(n):
        nonlocal mejor
        if isinstance(n, dict):
            if isinstance(c := n.get("articleBody"), str) and len(c) > len(mejor):
                mejor = c
            for v in n.values():
                recorrer(v)
        elif isinstance(n, list):
            for v in n:
                recorrer(v)

    for b in bloques:
        try:
            recorrer(json.loads(b, strict=False))
        except ValueError:
            continue
    return "\n".join(filter(None, (" ".join(re.sub(r"<[^>]+>", " ", html.unescape(x)).split()) for x in mejor.split("\n"))))


def de_html(cuerpo: bytes) -> str:
    """Un párrafo por línea. Vacío si la página no trae el texto."""
    lector = _Lector()
    lector.feed(cuerpo.decode("utf-8", "replace"))
    lector._cerrar()
    dentro = [t for t, zona in lector.parrafos if zona and len(t) >= MIN_PARRAFO]
    todos = [t for t, _ in lector.parrafos if len(t) >= MIN_PARRAFO]
    visibles = "\n".join(dict.fromkeys(dentro if sum(map(len, dentro)) >= 600 else todos))
    declarado = _cuerpo_declarado(lector.ld)
    # El declarado no trae menús ni notas relacionadas, pero a veces es solo un resumen.
    return declarado if len(declarado) >= 600 and len(declarado) >= len(visibles) * 0.4 else visibles


def plano(t: str) -> str:
    """Para comparar: sin diferencias de comillas, guiones, espacios ni mayúsculas. Las tildes y las cifras sí cuentan."""
    return " ".join(unicodedata.normalize("NFC", unicodedata.normalize("NFKC", t).translate(COMILLAS)).casefold().split())


def contiene(texto: str, cita: str) -> bool:
    return bool(c := plano(cita).strip(" \"'.,;:")) and c in plano(texto)


# --- cifras --------------------------------------------------------------------

PALABRAS = {"medio": 0.5, "un": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
            "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "quince": 15, "veinte": 20, "treinta": 30,
            "cuarenta": 40, "cincuenta": 50, "cien": 100, "doscientos": 200, "trescientos": 300, "quinientos": 500}
ESCALA = {"": 1, "mil": 1_000, "k": 1_000, "millon": 1_000_000, "millones": 1_000_000, "million": 1_000_000, "m": 1_000_000}
MILES = r"[ .,'’′\u00a0\u202f]"
NUMERO = re.compile(rf"(?<![\w.,])(?:(\d{{1,3}}(?:{MILES}\d{{3}})+)|(\d+)(?:[.,](\d{{1,2}}))?|({'|'.join(PALABRAS)}))(?![\d])"
                    r"(?:\s*(millones|millon|million|mil|k|m)\b)?(\s+y\s+medio\b)?")


def cifras(t: str) -> set[int]:
    """Cantidades escritas en el texto: «18,5 millones», «103,744», «1′810.084», «un millón y medio»."""
    t = "".join(c for c in unicodedata.normalize("NFD", t.casefold()) if not unicodedata.combining(c))
    halladas = set()
    for miles, entero, decimal, palabra, escala, medio in NUMERO.findall(t):
        if miles:
            n = float(re.sub(MILES, "", miles))
        elif entero:
            n = float(f"{entero}.{decimal or 0}")
        elif escala or palabra not in ("un", "una", "medio"):  # «una» suelta es un artículo
            n = PALABRAS[palabra]
        else:
            continue
        halladas.add(round((n + (0.5 if medio else 0)) * ESCALA[escala]))
    return halladas


def de_pdf(cuerpo: bytes) -> str:
    from pypdf import PdfReader  # solo lo usan las alertas del CNSD

    return "\n".join(" ".join(linea.split()) for p in PdfReader(io.BytesIO(cuerpo)).pages
                     for linea in p.extract_text().splitlines() if linea.strip())

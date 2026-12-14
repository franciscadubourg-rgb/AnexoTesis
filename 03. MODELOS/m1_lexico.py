"""
M1 - Clasificación léxica (diccionario de keywords).

Para cada titular cuenta cuántas keywords de cada encuadre aparecen y asigna el
encuadre con más coincidencias. Si ninguna keyword aparece, el titular es "No aplica".

Reglas:
  1. Se aplica stemming (Snowball, inglés) a titulares y keywords, para que
     "sanctions"/"sanctioned" o "deport"/"deported" cuenten igual.
  2. Las keywords de varias palabras ("national security") deben aparecer como frase.
  3. Si dos keywords se solapan en el texto, gana la frase más larga
     (ej.: "unvetted males" gana sobre "unvetted").
  4. Empate entre encuadres: gana el encuadre cuya keyword aparece primero en el titular.

Uso:
  python3 src/m1_lexico.py data/raw/Afghanistan.xlsx data/output/Afghanistan_clasificado.xlsx
"""
import html
import json
import re
import sys
import unicodedata
from pathlib import Path

import openpyxl
from nltk.stem.snowball import SnowballStemmer

RAIZ = Path(__file__).resolve().parent.parent
CONFIG = RAIZ / "config" / "encuadres.json"
COLUMNAS_NUEVAS = ["M1_lexico", "M2_semantico", "M3_claude"]

stemmer = SnowballStemmer("english")
_cache = {}

EXCEPCIONES_STEM = {
    "irishness": "irishness", "europeanness": "europeanness", "othering": "othering",
    "extremism": "extremism", "hospitality": "hospitality",
    "allowance": "allowance", "allowances": "allowance",
    "emergency": "emergency", "emergencies": "emergency",
    "housing": "housing", "territorial": "territorial",
}

def tokenizar(texto):
    """Minúsculas, sin tildes, solo letras/números, y stemming de cada palabra."""
    texto = unicodedata.normalize("NFKD", html.unescape(str(texto)).lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    tokens = re.findall(r"[a-z0-9]+", texto)
    salida = []
    for t in tokens:
        if t not in _cache:
            _cache[t] = EXCEPCIONES_STEM.get(t) or stemmer.stem(t)
        salida.append(_cache[t])
    return salida

def cargar_diccionario():
    cfg = json.load(open(CONFIG, encoding="utf-8"))
    entradas = []  # (tokens_de_la_keyword, clave_encuadre, keyword_original)
    for clave, enc in cfg["encuadres"].items():
        for kw in enc["keywords"]:
            entradas.append((tuple(tokenizar(kw)), clave, kw))
    # frases largas primero, para que ganen sobre las cortas
    entradas.sort(key=lambda e: -len(e[0]))
    nombres = {k: v["nombre"] for k, v in cfg["encuadres"].items()}
    return entradas, nombres, cfg["no_aplica"]["nombre"]

def clasificar(titular, entradas):
    """Devuelve (puntajes por encuadre, keywords halladas, posición de la primera coincidencia por encuadre)."""
    toks = tokenizar(titular)
    usado = [False] * len(toks)
    puntajes, halladas, primera = {}, {}, {}
    for kw_toks, clave, kw in entradas:
        n = len(kw_toks)
        if n == 0:
            continue
        for i in range(len(toks) - n + 1):
            if tuple(toks[i:i + n]) == kw_toks and not any(usado[i:i + n]):
                for j in range(i, i + n):
                    usado[j] = True
                puntajes[clave] = puntajes.get(clave, 0) + 1
                halladas.setdefault(clave, []).append(kw)
                primera[clave] = min(primera.get(clave, i), i)
    return puntajes, halladas, primera


def elegir(puntajes, primera):
    if not puntajes:
        return None
    mejor = max(puntajes.values())
    candidatos = [c for c, p in puntajes.items() if p == mejor]
    return min(candidatos, key=lambda c: primera[c])


def main(entrada, salida):
    entradas, nombres, no_aplica = cargar_diccionario()
    wb = openpyxl.load_workbook(entrada)
    ws = wb.worksheets[0]  # primera hoja
    for extra in wb.worksheets[1:]:  # el resultado conserva solo la primera hoja
        wb.remove(extra)

    # primera columna libre (hay columnas vacías al final del Excel original)
    ultima = max(c.column for fila in ws.iter_rows() for c in fila if c.value is not None)
    col_titular = next(c.column for c in ws[1] if c.value == "headline")
    col_m1 = ultima + 1
    for k, nombre in enumerate(COLUMNAS_NUEVAS):
        ws.cell(row=1, column=col_m1 + k, value=nombre)

    detalle = wb.create_sheet("M1_detalle")
    detalle.append(["fila", "headline", "M1_lexico", "puntajes", "keywords_halladas"])

    conteo = {}
    for r in range(2, ws.max_row + 1):
        titular = ws.cell(row=r, column=col_titular).value
        if titular is None:
            continue
        puntajes, halladas, primera = clasificar(titular, entradas)
        ganador = elegir(puntajes, primera)
        etiqueta = nombres[ganador] if ganador else no_aplica
        ws.cell(row=r, column=col_m1, value=etiqueta)
        conteo[etiqueta] = conteo.get(etiqueta, 0) + 1
        detalle.append([
            r, titular, etiqueta,
            "; ".join(f"{nombres[c]}={p}" for c, p in sorted(puntajes.items(), key=lambda x: -x[1])),
            "; ".join(f"{nombres[c]}: {', '.join(v)}" for c, v in halladas.items()),
        ])

    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    wb.save(salida)
    total = sum(conteo.values())
    print(f"{salida}  ({total} titulares)")
    for etiqueta, n in sorted(conteo.items(), key=lambda x: -x[1]):
        print(f"  {etiqueta:28s} {n:5d}  {n / total:6.1%}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

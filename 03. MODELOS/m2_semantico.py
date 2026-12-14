"""
M2 - Clasificación semántica (embeddings + similitud coseno).

Cada encuadre se representa con el promedio de dos embeddings: su definición (en inglés)
y la lista de keywords. Cada titular se asigna al encuadre más similar. Si la
similitud máxima no supera el umbral, el titular es "No aplica".

El umbral se debe calibrar con la muestra codificada a mano. Mientras tanto se usa un valor
provisional.

Uso:
  python3 src/m2_semantico.py data/output/Afghanistan_clasificado.xlsx [--umbral 0.30]
"""
import argparse
import html
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")  # usa solo el modelo ya descargado

import numpy as np
import openpyxl
from sentence_transformers import SentenceTransformer

RAIZ = Path(__file__).resolve().parent.parent
CONFIG = RAIZ / "config" / "encuadres.json"
MODELO = "sentence-transformers/all-mpnet-base-v2"


def prototipos(modelo, cfg):
    claves = list(cfg["encuadres"])
    defs = [cfg["encuadres"][k]["definicion_en"] for k in claves]
    kws = ["Keywords: " + ", ".join(cfg["encuadres"][k]["keywords"]) for k in claves]
    e_def = modelo.encode(defs, normalize_embeddings=True)
    e_kw = modelo.encode(kws, normalize_embeddings=True)
    proto = e_def + e_kw
    proto /= np.linalg.norm(proto, axis=1, keepdims=True)
    return claves, proto


def main(ruta, umbral):
    cfg = json.load(open(CONFIG, encoding="utf-8"))
    nombres = [cfg["encuadres"][k]["nombre"] for k in cfg["encuadres"]]
    no_aplica = cfg["no_aplica"]["nombre"]
    modelo = SentenceTransformer(MODELO)
    claves, proto = prototipos(modelo, cfg)

    wb = openpyxl.load_workbook(ruta)
    ws = wb.worksheets[0]
    cab = {c.value: c.column for c in ws[1] if c.value}
    col_t, col_m2 = cab["headline"], cab["M2_semantico"]
    filas = [r for r in range(2, ws.max_row + 1) if ws.cell(row=r, column=col_t).value]
    titulares = [html.unescape(str(ws.cell(row=r, column=col_t).value)) for r in filas]

    emb = modelo.encode(titulares, normalize_embeddings=True, batch_size=64, show_progress_bar=False)
    sims = emb @ proto.T  # (n_titulares, n_encuadres)

    if "M2_detalle" in wb.sheetnames:
        del wb["M2_detalle"]
    det = wb.create_sheet("M2_detalle")
    det.append(["fila", "headline", "M2_semantico", "sim_max"] + [f"sim_{n}" for n in nombres])

    conteo = {}
    for r, t, s in zip(filas, titulares, sims):
        mejor = int(np.argmax(s))
        etiqueta = nombres[mejor] if s[mejor] >= umbral else no_aplica
        ws.cell(row=r, column=col_m2, value=etiqueta)
        conteo[etiqueta] = conteo.get(etiqueta, 0) + 1
        det.append([r, t, etiqueta, round(float(s[mejor]), 4)] + [round(float(x), 4) for x in s])

    wb.save(ruta)
    total = len(filas)
    p = np.percentile(sims.max(axis=1), [10, 25, 50, 75, 90])
    print(f"{ruta}  umbral={umbral}  ({total} titulares)")
    print("  percentiles de sim_max (10/25/50/75/90):", np.round(p, 3))
    for etiqueta, n in sorted(conteo.items(), key=lambda x: -x[1]):
        print(f"  {etiqueta:28s} {n:5d}  {n / total:6.1%}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("archivo")
    ap.add_argument("--umbral", type=float, default=0.0)
    a = ap.parse_args()
    main(a.archivo, a.umbral)

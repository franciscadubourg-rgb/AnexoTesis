"""
Se calculan dos variantes de prototipo de encuadre y se evalúan contra la muestra codificada a mano:
  a) solo definición (en inglés)
  b) definición + keywords

El umbral de "No aplica" se calibra para cada variante sobre la muestra.

Uso:  python3 scripts/m2_unificado.py
"""
import csv
import os
import sys
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.metrics import accuracy_score, f1_score

from util_unificado import NA, RAIZ, cargar_config, escribir_columnas, leer_muestra, leer_titulares

MODELO = "sentence-transformers/all-mpnet-base-v2"


def norm(m):
    return m / np.linalg.norm(m, axis=1, keepdims=True)


def etiquetar(sims, claves, umbral):
    mejor = sims.argmax(axis=1)
    return [claves[j] if sims[i, j] >= umbral else NA for i, j in enumerate(mejor)]


def main():
    cfg, nombres = cargar_config()
    claves = list(cfg["encuadres"])
    modelo = SentenceTransformer(MODELO)
    e_def = norm(modelo.encode([cfg["encuadres"][k]["definicion_en"] for k in claves], normalize_embeddings=True))
    e_kw = norm(modelo.encode(["Keywords: " + ", ".join(cfg["encuadres"][k]["keywords"]) for k in claves], normalize_embeddings=True))
    protos = {"a_definiciones": e_def, "b_definiciones_keywords": norm(e_def + e_kw)}

    titulares = leer_titulares()
    ids = [i for i, _ in titulares]
    emb = modelo.encode([t for _, t in titulares], normalize_embeddings=True, batch_size=64, show_progress_bar=False)
    humano = leer_muestra()
    idx = [k for k, i in enumerate(ids) if i in humano]
    y = [humano[ids[k]] for k in idx]

    res = {}
    for nombre, P in protos.items():
        sims = emb @ P.T
        mejor_u, mejor_acc = None, -1
        for u in np.arange(0.10, 0.50, 0.01):
            acc = accuracy_score(y, etiquetar(sims[idx], claves, u))
            if acc > mejor_acc + 1e-9:
                mejor_u, mejor_acc = round(float(u), 2), acc
        pred = etiquetar(sims, claves, mejor_u)
        f1 = f1_score(y, [pred[k] for k in idx], average="macro", zero_division=0)
        res[nombre] = dict(sims=sims, umbral=mejor_u, pred=pred, acc=mejor_acc, f1=f1)
        print(f"{nombre:26s} umbral={mejor_u:.2f}  exactitud={mejor_acc:.3f}  F1 macro={f1:.3f}  (n={len(y)}, calibrado en la misma muestra)")

    elegida = "b_definiciones_keywords" if res["b_definiciones_keywords"]["acc"] >= res["a_definiciones"]["acc"] + 0.05 else "a_definiciones"
    print("elegida:", elegida)

    with open(RAIZ / "data" / "m2" / "variantes.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "a_etiqueta", "a_sim_max", "b_etiqueta", "b_sim_max"])
        for k, i in enumerate(ids):
            w.writerow([i] + [x for n in protos for x in (nombres[res[n]["pred"][k]], round(float(res[n]["sims"][k].max()), 4))])

    r = res[elegida]
    escribir_columnas({
        "M2_semantico": {i: nombres[r["pred"][k]] for k, i in enumerate(ids)},
        "M2_similitud": {i: round(float(r["sims"][k].max()), 4) for k, i in enumerate(ids)},
    })
    from collections import Counter
    c = Counter(nombres[p] for p in r["pred"])
    for e, n in c.most_common():
        print(f"  {e:26s} {n:5d} {n / len(ids):6.1%}")


if __name__ == "__main__":
    main()

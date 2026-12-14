"""
M3 v3 - Preparación: prompts sin keywords, con definiciones y ejemplos codificados a mano, más los lotes de titulares.

Esquema para poder evaluar contra la muestra sin que Claude haya visto los titulares evaluados como ejemplos:

  - Las 200 codificadas se parten en dos mitades (A y B), estratificadas por encuadre.
  - La mitad A se clasifica con un prompt cuyos ejemplos salen solo de B, y la mitad B con ejemplos solo de A
    (hasta 5 por encuadre; los encuadres con pocos casos tienen menos).
  - El resto de los titulares (los que no están en la muestra) se clasifica con el prompt final:
    5 ejemplos por encuadre tomados de toda la muestra.

Genera en prompts/ los tres prompts y en data/m3_v3/lotes/ los lotes (evalA, evalB, final_01...).
Uso:  python3 scripts/m3_v3_preparar.py
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from util_unificado import NA, RAIZ, cargar_config, leer_muestra, leer_titulares

N_EJ = 5
LOTE = 250

PROMPT = """You are coding newspaper headlines for a thesis on how Irish media frame refugees and war \
(Afghanistan 2021 and Ukraine 2022). Assign EACH headline to exactly ONE of the frames below, or to "no_aplica".

# FRAMES

{marcos}

# NO APLICA ("no_aplica")

{no_aplica}

# RULES

1. Choose exactly one frame per headline: the one that best describes what the headline is mainly about.
2. Decide by the CONTENT of the headline, whether or not it mentions refugees. For example, a headline about \
troop deployments belongs to "seguridad"; a court case for assault belongs to "criminalidad".
3. Use "no_aplica" when the headline fits none of the nine frames (e.g. sport, entertainment, general \
politics or business with no link to any frame).
4. If two frames compete, pick the one that carries the headline's main claim or subject.
5. Judge only from the headline text. Do not search or use outside knowledge of the story.
6. The examples below were coded by a human researcher. Use them to understand how the frames are applied; \
do not simply match surface words.

# EXAMPLES (human-coded)

{ejemplos}

# CONTEXT

Headlines come from Irish news outlets. "IPAS" is Ireland's state accommodation system for asylum seekers; \
"Direct Provision" is its older name.

# OUTPUT

Write a JSON array to the output file you are given. One object per headline, same order as the input:
{{"id": "<id>", "encuadre": "<frame key>", "confianza": "alta|media|baja", "justificacion": "<max 15 words>"}}
Valid values for "encuadre": {claves}.
Do not skip any headline. Do not add any other text to the file.
"""


def prompt(cfg, nombres, ejemplos):
    marcos = "\n\n".join(f"## {k} ({e['nombre']})\n{e['definicion_en']}" for k, e in cfg["encuadres"].items())
    claves = list(cfg["encuadres"]) + [NA]
    bloques = []
    for k in claves:
        ex = [t for t, c in ejemplos if c == k]
        if ex:
            bloques.append(f"## {k}\n" + "\n".join(f'- "{t}"' for t in ex))
    return PROMPT.format(marcos=marcos, no_aplica=cfg["no_aplica"]["definicion_en"],
                         ejemplos="\n\n".join(bloques), claves=", ".join(f'"{c}"' for c in claves))


def elegir(ids, humano, semilla):
    """Hasta N_EJ ids por encuadre, al azar con semilla fija."""
    azar = random.Random(semilla)
    out = []
    for k in sorted(set(humano.values())):
        pool = sorted(i for i in ids if humano[i] == k)
        out += azar.sample(pool, min(N_EJ, len(pool)))
    return out


def main():
    cfg, nombres = cargar_config()
    humano = leer_muestra()
    tit = dict(leer_titulares())
    azar = random.Random(7)
    A, B = [], []
    for k in sorted(set(humano.values())):
        ids = sorted(i for i, c in humano.items() if c == k)
        azar.shuffle(ids)
        for j, i in enumerate(ids):
            (A if j % 2 == 0 else B).append(i)
    mitades = {"A": sorted(A), "B": sorted(B)}
    json.dump(mitades, open(RAIZ / "data" / "m3_v3" / "mitades.json", "w"), indent=1)

    ej_final = elegir(list(humano), humano, 11)
    ej_para_A = elegir(B, humano, 12)  
    ej_para_B = elegir(A, humano, 13)
    registro = {}
    for nombre, ids in (("final", ej_final), ("evalA", ej_para_A), ("evalB", ej_para_B)):
        texto = prompt(cfg, nombres, [(tit[i], humano[i]) for i in ids])
        (RAIZ / "prompts" / f"m3_prompt_v3_{nombre}.txt").write_text(texto, encoding="utf-8")
        registro[nombre] = ids
    json.dump(registro, open(RAIZ / "data" / "m3_v3" / "ejemplos.json", "w"), indent=1)

    lotes = {
        "evalA": [{"id": i, "headline": tit[i]} for i in mitades["A"]],
        "evalB": [{"id": i, "headline": tit[i]} for i in mitades["B"]],
    }
    resto = [(i, t) for i, t in tit.items() if i not in humano]
    for n in range(0, len(resto), LOTE):
        lotes[f"final_{n // LOTE + 1:02d}"] = [{"id": i, "headline": t} for i, t in resto[n:n + LOTE]]
    for nombre, items in lotes.items():
        json.dump(items, open(RAIZ / "data" / "m3_v3" / "lotes" / f"{nombre}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print({n: len(v) for n, v in lotes.items()})
    print("ejemplos por prompt:", {k: len(v) for k, v in registro.items()})
    assert not set(ej_para_A) & set(mitades["A"]) and not set(ej_para_B) & set(mitades["B"])


if __name__ == "__main__":
    main()

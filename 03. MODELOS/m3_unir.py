"""
M3 v3 - Unión: valida las respuestas de Claude (data/m3_v3/respuestas/*.json) y las escribe en Clasificacion_unificada.xlsx
(M3_claude, M3_confianza, M3_justificacion) y completa la columna 'acuerdo' (M1 = M2 = M3).
Los titulares de la muestra toman la respuesta de evalA/evalB (prompt cuyos ejemplos NO incluyen ese titular).

Uso:  python3 scripts/m3_v3_unir.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import openpyxl

from util_unificado import RAIZ, UNIFICADO, cargar_config, escribir_columnas, leer_titulares


def main():
    cfg, nombres = cargar_config()
    resp = {}
    for f in sorted((RAIZ / "data" / "m3_v3" / "respuestas").glob("*.json")):
        for x in json.load(open(f, encoding="utf-8")):
            if x["encuadre"] not in nombres:
                raise ValueError(f"{f.name}: encuadre inválido en {x['id']}: {x['encuadre']}")
            resp[x["id"]] = x
    ids = [i for i, _ in leer_titulares()]
    faltan = [i for i in ids if i not in resp]
    print(f"respuestas: {len(resp)} de {len(ids)} titulares; faltan {len(faltan)} {faltan[:5]}")

    escribir_columnas({
        "M3_claude": {i: nombres[x["encuadre"]] for i, x in resp.items()},
        "M3_confianza": {i: x["confianza"] for i, x in resp.items()},
        "M3_justificacion": {i: x["justificacion"] for i, x in resp.items()},
    })
    ws = openpyxl.load_workbook(UNIFICADO, read_only=True)["Datos"]
    filas = list(ws.iter_rows(values_only=True))
    h = filas[0]
    m1, m2, m3, ci = h.index("M1_lexico"), h.index("M2_semantico"), h.index("M3_claude"), h.index("id")
    acuerdo = {f[ci]: ("sí" if f[m1] == f[m2] == f[m3] else "no") for f in filas[1:] if f[m3]}
    escribir_columnas({"acuerdo": acuerdo})
    print("acuerdo de los tres métodos:", sum(v == "sí" for v in acuerdo.values()), "de", len(acuerdo))


if __name__ == "__main__":
    main()

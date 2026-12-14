"""M1 (léxico) aplicado directamente sobre Clasificacion_unificada.xlsx. Usa solo las keywords de config/encuadres.json."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m1_lexico as m1
from util_unificado import cargar_config, escribir_columnas, leer_titulares


def main():
    entradas, nombres, no_aplica = m1.cargar_diccionario()
    etiquetas, palabras, conteo = {}, {}, {}
    for id_, titular in leer_titulares():
        puntajes, halladas, primera = m1.clasificar(titular, entradas)
        g = m1.elegir(puntajes, primera)
        et = nombres[g] if g else no_aplica
        etiquetas[id_] = et
        palabras[id_] = "; ".join(f"{nombres[c]}: {', '.join(v)}" for c, v in halladas.items()) or None
        conteo[et] = conteo.get(et, 0) + 1
    escribir_columnas({"M1_lexico": etiquetas, "M1_keywords": palabras})
    n = sum(conteo.values())
    for e, c in sorted(conteo.items(), key=lambda t: -t[1]):
        print(f"  {e:26s} {c:5d} {c / n:6.1%}")


if __name__ == "__main__":
    main()

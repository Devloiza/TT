'''
Cortes automáticos de las sesiones en pedazos (Obj. 3, Metodología §4.4): el autor solo valida la clase de cada uno.

Uso:
    python Avances/obj3_base_de_datos/cortes.py P28 P08            # esas sesiones, con figura y resumen
    python Avances/obj3_base_de_datos/cortes.py                    # todas las que no tengan pedazos validados
    python Avances/obj3_base_de_datos/cortes.py P28 --forzar       # vuelve a cortar aunque haya pedazos validados

Cómo corta (criterio del autor, 2026-12-23):
  - Misma cadena que el revisor: 16 kHz y pasa-altas Butterworth de 2.º orden con el corte de revisiones/config.json.
    Nivel RMS por ventana de 32 ms cada 10 ms y piso de ruido (mediana del silencio de referencia), con las
    funciones de detectores.py.
  - Voz: dentro de cada tramo de voz o de otra persona de frases.csv, las ventanas a más de UMBRAL_DB sobre el piso
    y a menos de RANGO_DB del máximo de voz de la sesión. Un silencio de más de SILENCIO_PARTE_S parte el pedazo
    (pausa larga según Campione y Véronis, 2002); las pausas menores quedan dentro.
  - A cada pedazo de voz se le agrega MARGEN_S a cada lado, sin salirse del tramo ni encimarse con el vecino.
  - Un pedazo de voz de más de MAXIMO_S se parte en su pausa más larga, hasta que todos midan eso o menos, para
    validar rápido (decisión del autor, 2026-12-23).
  - Ruido: el silencio de referencia y los tramos leer_* completos (sin lo que habló el conductor encima), y los silencios que quedan entre dos pedazos de
    voz de un mismo tramo. Los huecos entre tramos no se usan (ahí van las instrucciones).
  - Clase propuesta: voz_participante, voz_otra (conductor), ruido o descartar (pedazos de voz de menos de
    MINIMO_S). Los tramos del conductor (tecla H) que caen dentro de otro tramo se le quitan a ese tramo.
    Nada se borra: el autor valida. Se marca revisar = 1 en pregunta_conductor (quién habla), en los
    tramos marcados, interrumpidos o repetidos, y en los tramos de voz donde no se encontró voz.

Salida, en el repo (solo tiempos, nunca audio):
    revisiones/<sesión>/cortes.csv    pieza, inicio_s, fin_s, duracion_s, tipo, fila_frases, estilo,
                                      clase_propuesta, clase (vacía hasta validar), contaminado, revisar, nota
    revisiones/<sesión>/cortes.json   parámetros con los que se cortó
Y una figura por sesión en SALIDAS/cortes/.

No vuelve a cortar una sesión con pedazos ya validados, salvo con --forzar. Hecho por Claude con la especificación
del autor.
'''
import argparse
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import detectores as det

CARPETA_REVISIONES = Path(__file__).resolve().parent / "revisiones"
ARCHIVO_CONFIG = CARPETA_REVISIONES / "config.json"
CARPETA_SALIDAS = Path(__file__).resolve().parents[2] / "SALIDAS" / "cortes"

UMBRAL_DB = det.ACTIVA_SOBRE_PISO_DB   # dB sobre el piso: el mismo umbral de voz de los detectores
RANGO_DB = 40.0                        # dB bajo el máximo de voz de la sesión
SILENCIO_PARTE_S = 1.0                 # un silencio más largo parte el pedazo
MARGEN_S = 0.2                         # a cada lado de un pedazo de voz
MINIMO_S = 0.5                         # pedazos de voz más cortos se proponen para descartar
MAXIMO_S = 15.0                        # pedazos de voz más largos se parten en su pausa más larga
LADO_MIN_S = 1.0                       # al partir, cada mitad mide al menos esto
PASO_S = det.HOP / det.SR              # 10 ms entre ventanas

TIPOS_VOZ = det.TIPOS_VOZ + ("pregunta_conductor",)
TIPOS_OTRA = ("conductor",)
TIPOS_RUIDO = det.TIPOS_SIN_VOZ        # silencio_referencia, leer_pregunta, leer_secuencia
COLUMNAS = ["pieza", "inicio_s", "fin_s", "duracion_s", "tipo", "fila_frases", "estilo", "clase_propuesta",
            "clase", "contaminado", "revisar", "nota"]

PARAMETROS = {"version": 2, "umbral_db": UMBRAL_DB, "rango_db": RANGO_DB, "silencio_parte_s": SILENCIO_PARTE_S,
              "margen_s": MARGEN_S, "minimo_s": MINIMO_S, "maximo_s": MAXIMO_S, "ventana": det.VENTANA, "hop": det.HOP, "sr": det.SR}


def _nota(tramo) -> list:
    notas = []
    if tramo.tipo == "pregunta_conductor":
        notas.append("revisar quién habla")
    for marca in ("marcada", "interrumpida", "repetida"):
        if getattr(tramo, marca, 0) == 1:
            notas.append(f"tramo {marca}")
    return notas


def _restar(a:float, b:float, quitar:list) -> list:
    """Partes de [a, b] que no caen en ningún intervalo de `quitar`."""
    partes = [(a, b)]
    for qa, qb in quitar:
        partes = [p for x, y in partes for p in ((x, min(y, qa)), (max(x, qb), y)) if p[1] - p[0] > 0]
    return partes


def _partir(ini:float, fin:float, es_voz:np.ndarray, niveles:np.ndarray) -> list:
    """
    Parte un pedazo de más de MAXIMO_S en su pausa más larga (la racha más larga de ventanas sin voz), y repite
    con cada mitad hasta que todas midan MAXIMO_S o menos. Si no hay ninguna ventana sin voz, parte en la de menor
    nivel. Cada mitad mide al menos LADO_MIN_S.
    """
    if fin - ini <= MAXIMO_S:
        return [(ini, fin)]
    lo, hi = int(round((ini + LADO_MIN_S) / PASO_S)), int(round((fin - LADO_MIN_S) / PASO_S))
    silencio = ~es_voz[lo:hi]
    if silencio.any():
        d = np.diff(np.concatenate([[0], silencio.astype(np.int8), [0]]))
        a, b = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
        j = int(np.argmax(b - a))
        k = lo + (a[j] + b[j]) // 2                          # a la mitad de la pausa más larga
    else:
        k = lo + int(np.argmin(niveles[lo:hi]))
    corte = round(k * PASO_S, 3)
    return _partir(ini, corte, es_voz, niveles) + _partir(corte, fin, es_voz, niveles)


def cortar(frases:pd.DataFrame, niveles:np.ndarray, piso:float) -> pd.DataFrame:
    '''
    Pedazos de una sesión a partir de su frases.csv y su nivel por ventana.

    Returns:
        pd.DataFrame: Una fila por pedazo, ordenada por inicio, con las columnas de COLUMNAS (clase vacía).
    '''
    zona_voz = np.zeros(len(niveles), bool)
    for t in frases[frases.tipo.isin(TIPOS_VOZ)].itertuples():
        zona_voz[int(t.inicio_s / PASO_S):int(np.ceil(t.fin_s / PASO_S))] = True
    maximo = float(niveles[zona_voz].max())
    es_voz = (niveles > piso + UMBRAL_DB) & (niveles > maximo - RANGO_DB)

    # Los tramos del conductor (tecla H) pueden caer dentro de los del participante: esa parte es suya, no del
    # participante, así que se quita del tramo del participante antes de cortar
    otra = sorted(zip(frases.inicio_s[frases.tipo.isin(TIPOS_OTRA)], frases.fin_s[frases.tipo.isin(TIPOS_OTRA)]))
    filas = []
    for fila, t in zip(frases.index, frases.itertuples()):
        estilo = "" if pd.isna(t.estilo) else t.estilo
        base = dict(tipo=t.tipo, fila_frases=fila, estilo=estilo)
        if t.tipo in TIPOS_RUIDO:                            # sin lo que habló el conductor encima
            for p0, p1 in _restar(t.inicio_s, t.fin_s, otra):
                filas.append(dict(base, inicio_s=p0, fin_s=p1, clase_propuesta="ruido", revisar=0, nota=""))
            continue
        if t.tipo not in TIPOS_VOZ + TIPOS_OTRA:
            continue
        notas = _nota(t)
        clase = "voz_otra" if t.tipo in TIPOS_OTRA else "voz_participante"
        partes = [(t.inicio_s, t.fin_s)] if t.tipo in TIPOS_OTRA else _restar(t.inicio_s, t.fin_s, otra)
        hubo_voz = False
        for p0, p1 in partes:
            a, b = int(p0 / PASO_S), int(np.ceil(p1 / PASO_S))
            voz = det.tramos_de(es_voz[a:b], PASO_S, unir_s=SILENCIO_PARTE_S)
            hubo_voz |= bool(voz)
            pedazos, fin_anterior = [], p0
            for ini, fin in voz:
                ini = max(a * PASO_S + ini - MARGEN_S, fin_anterior, p0)
                fin = min(a * PASO_S + fin + MARGEN_S, p1)
                pedazos.append((ini, fin))
                fin_anterior = fin
            for k, (ini, fin) in enumerate(pedazos):
                subpedazos = _partir(ini, fin, es_voz, niveles)
                for s0, s1 in subpedazos:
                    corto = s1 - s0 < MINIMO_S
                    extra = (["corto"] if corto else []) + ([f"partido (> {MAXIMO_S:g} s)"] if len(subpedazos) > 1 else [])
                    filas.append(dict(base, inicio_s=s0, fin_s=s1, clase_propuesta="descartar" if corto else clase,
                                      revisar=int(bool(notas)), nota="; ".join(notas + extra)))
                if k + 1 < len(pedazos):                     # silencio entre dos pedazos de la misma parte
                    filas.append(dict(base, inicio_s=fin, fin_s=pedazos[k + 1][0], clase_propuesta="ruido",
                                      revisar=0, nota="silencio dentro del tramo"))
        if not hubo_voz:                                     # se deja para validar, sin lo del conductor
            for p0, p1 in partes:
                filas.append(dict(base, inicio_s=p0, fin_s=p1, clase_propuesta="descartar", revisar=1,
                                  nota="; ".join(notas + ["sin voz detectada"])))

    cortes = pd.DataFrame(filas).sort_values("inicio_s").reset_index(drop=True)
    cortes[["inicio_s", "fin_s"]] = cortes[["inicio_s", "fin_s"]].astype(float).round(3)
    cortes["duracion_s"] = (cortes.fin_s - cortes.inicio_s).round(3)
    cortes["pieza"] = [f"{i + 1:04d}" for i in range(len(cortes))]
    cortes["clase"] = ""
    cortes["contaminado"] = 0
    return cortes[COLUMNAS]


def ya_validada(carpeta_rev:Path) -> bool:
    archivo = carpeta_rev / "cortes.csv"
    if not archivo.exists():
        return False
    clase = pd.read_csv(archivo, dtype=str, keep_default_na=False)["clase"]
    return bool((clase != "").any())


## FIGURA Y RESUMEN

COLORES = {"voz_participante": "#0072B2", "voz_otra": "#E69F00", "ruido": "#9E9E9E", "descartar": "#D55E00"}
NOMBRES = {"voz_participante": "Voz del participante", "voz_otra": "Voz de otra persona", "ruido": "Ruido",
           "descartar": "Descartar (propuesta)"}
MINUTOS_POR_FILA = 2.0


def figura(sesion:str, niveles:np.ndarray, piso:float, maximo:float, cortes:pd.DataFrame, frases:pd.DataFrame):
    '''Nivel de la sesión con el piso, el umbral y los pedazos coloreados por clase propuesta, 2 min por fila.'''
    t = np.arange(len(niveles)) * PASO_S
    inicio = max(0.0, frases.inicio_s.min() - 5)
    fin = frases.fin_s.max() + 5
    largo = MINUTOS_POR_FILA * 60
    n = int(np.ceil((fin - inicio) / largo))
    fig, ejes = plt.subplots(n, 1, figsize=(14, 1.6 * n + 0.8), sharey=True, constrained_layout=True)
    ejes = np.atleast_1d(ejes)
    umbral = max(piso + UMBRAL_DB, maximo - RANGO_DB)
    for i, ax in enumerate(ejes):
        a, b = inicio + i * largo, inicio + (i + 1) * largo
        for c in cortes[(cortes.fin_s > a) & (cortes.inicio_s < b)].itertuples():
            ax.axvspan(c.inicio_s, c.fin_s, color=COLORES[c.clase_propuesta], alpha=0.35, lw=0,
                       hatch="//" if c.revisar else None)
        k = (t >= a) & (t < b)
        ax.plot(t[k], niveles[k], color="#333333", lw=0.4)
        ax.axhline(piso, color="#555555", lw=0.8, ls=":")
        ax.axhline(umbral, color="#555555", lw=0.8, ls="--")
        ax.set_xlim(a, b)
        ax.tick_params(labelsize=7)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_ylabel("dBFS", fontsize=7)
    ejes[-1].set_xlabel("Tiempo en el audio de la sesión (s)", fontsize=8)
    ejes[0].set_ylim(piso - 15, maximo + 5)
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    leyenda = [Patch(color=COLORES[k], alpha=0.35, label=v) for k, v in NOMBRES.items()]
    leyenda += [Patch(facecolor="white", edgecolor="#555555", hatch="//", label="Revisar"),
                Line2D([], [], color="#555555", ls=":", lw=0.8, label=f"Piso ({piso:.1f} dBFS)"),
                Line2D([], [], color="#555555", ls="--", lw=0.8, label="Umbral de voz")]
    fig.legend(handles=leyenda, loc="outside lower center", ncol=7, fontsize=8, frameon=False)
    fig.suptitle(f"{sesion}: cortes automáticos (+{UMBRAL_DB:g} dB sobre el piso, silencio > {SILENCIO_PARTE_S:g} s "
                 f"parte, margen {MARGEN_S:g} s)", fontsize=10, x=0.01, ha="left")
    CARPETA_SALIDAS.mkdir(parents=True, exist_ok=True)
    archivo = CARPETA_SALIDAS / f"cortes_{sesion.split('_')[0]}.png"
    fig.savefig(archivo, dpi=130)
    plt.close(fig)
    return archivo


def resumen(sesion:str, cortes:pd.DataFrame, frases:pd.DataFrame) -> dict:
    voz_tramos = frases[frases.tipo.isin(TIPOS_VOZ + TIPOS_OTRA)]
    s = cortes.groupby("clase_propuesta").agg(pedazos=("pieza", "size"), segundos=("duracion_s", "sum"))
    voz = cortes[cortes.clase_propuesta.isin(["voz_participante", "voz_otra"])]
    return {"sesion": sesion, "tramos_voz_s": round(float((voz_tramos.fin_s - voz_tramos.inicio_s).sum()), 1),
            "pedazos_voz_s": round(float(voz.duracion_s.sum()), 1),
            **{f"{k}_n": int(v) for k, v in s.pedazos.items()}, **{f"{k}_s": round(float(v), 1) for k, v in s.segundos.items()},
            "revisar_n": int(cortes.revisar.sum()), "voz_mediana_s": round(float(voz.duracion_s.median()), 2),
            "voz_max_s": round(float(voz.duracion_s.max()), 2)}


def procesar(carpeta:Path, corte:float, forzar:bool) -> dict:
    carpeta_rev = CARPETA_REVISIONES / carpeta.name
    if ya_validada(carpeta_rev) and not forzar:
        print(f"  {carpeta.name}: ya tiene pedazos validados; no se corta (usa --forzar)")
        return {}
    frases = pd.read_csv(carpeta / "frases.csv")
    _, y = det.cargar(carpeta, corte)
    niveles = det.nivel_db(y)
    piso = det.piso_db(niveles, frases)
    cortes = cortar(frases, niveles, piso)
    carpeta_rev.mkdir(parents=True, exist_ok=True)
    cortes.to_csv(carpeta_rev / "cortes.csv", index=False)
    (carpeta_rev / "cortes.json").write_text(json.dumps({**PARAMETROS, "corte_hz": corte, "piso_dbfs": round(piso, 2)},
                                                       indent=2), encoding="utf-8")
    zona_voz = np.zeros(len(niveles), bool)
    for t in frases[frases.tipo.isin(TIPOS_VOZ)].itertuples():
        zona_voz[int(t.inicio_s / PASO_S):int(np.ceil(t.fin_s / PASO_S))] = True
    archivo = figura(carpeta.name, niveles, piso, float(niveles[zona_voz].max()), cortes, frases)
    print(f"  {carpeta.name}: {len(cortes)} pedazos -> {carpeta_rev / 'cortes.csv'}; figura {archivo}")
    return resumen(carpeta.name, cortes, frases)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Cortes automáticos de las sesiones en pedazos para validar.")
    p.add_argument("codigos", nargs="*", help="códigos de participante (p. ej. P28 P08); por defecto, todas")
    p.add_argument("--forzar", action="store_true", help="volver a cortar aunque haya pedazos validados")
    a = p.parse_args()
    print(det.rutas_datos.describir())
    corte = json.loads(ARCHIVO_CONFIG.read_text(encoding="utf-8"))["corte_hz"]
    sesiones = det.sesiones_disponibles(a.codigos or None)
    tabla = pd.DataFrame([r for s in sesiones if (r := procesar(Path(s), corte, a.forzar))])
    if len(tabla):
        print(tabla.set_index("sesion").T.to_string())

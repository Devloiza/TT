"""Frecuencia fundamental (F0) de cada participante, para elegir con datos el corte del pasa-altas (Obj. 3, §4.4).

Diagnóstico: sus cifras no son resultados del TT. Responde a una pregunta concreta: ¿cuánta voz queda cerca o por
debajo de cada corte candidato del Butterworth de 2.º orden (causal, después de remuestrear a 16 kHz)?

Por cada sesión de BD_VOZ (sin las P00):
  1. Lee audio.wav (48 kHz), lo remuestrea a 16 kHz y NO lo filtra: la F0 se mide en la señal sin pasa-altas.
  2. Estima la F0 con pYIN (librosa) en los tramos con voz de la persona (TIPOS_VOZ de frases.csv).
  3. Se queda con las ventanas fiables: sonoras según pYIN, con energía mayor que el piso del silencio de referencia
     más MARGEN_PISO_DB, y fuera del borde inferior del rango de búsqueda. En pruebas del 2026-12-17, sin el umbral
     de energía, cerca del 40 % de las ventanas "sonoras" quedaban pegadas en FMIN: eran pausas con ruido grave, no voz.
  4. Guarda la F0 de cada ventana en <sesión>/f0_16k.npz, fuera del repo, para no recalcular y para que la
     herramienta de revisión avise en qué tramos la voz baja cerca del corte.

Salidas en SALIDAS/filtro_pasa_altas/:
  f0_participantes.csv  una fila por participante y estilo (todas, normal, fuerte): percentiles de F0, porcentaje de
                        ventanas debajo de cada corte y atenuación del filtro en los percentiles 1 y 5.
  f0_participantes.png  rango de F0 de cada participante frente a los cortes, y la respuesta del filtro.
  f0_tramos_graves.csv  cada tramo con ventanas debajo del corte más alto: dónde está y cuántas caen bajo cada corte,
                        para ir a escucharlo. Incluye los tramos anormalmente largos, marcados.
Las ventanas en BANDA_RED (57–63 Hz) se cuentan aparte (pct_banda_red, ventanas_banda_red): suelen ser zumbido de la
red eléctrica que pasó el umbral de energía, no voz. No se quitan del resumen: se descuentan al leerlo.

Los tramos de voz de más de DURACION_MAX_TRAMO_S se calculan pero no entran al resumen ni a la figura: son anomalías
de la sesión (en P13, una pregunta de 27 min) y se avisan en la consola.

Limitación: la voz rasposa al final de las frases es grave y de poca energía, y pYIN la detecta mal; el umbral de
energía puede quitar parte de ella. Los percentiles bajos son, por eso, una cota optimista: conviene escuchar con la
herramienta de revisión los tramos que se acerquen al corte.

Uso:
  python Avances/obj3_base_de_datos/f0_participantes.py                  todas las sesiones (usa lo ya calculado)
  python Avances/obj3_base_de_datos/f0_participantes.py --sesiones P07 P13
  python Avances/obj3_base_de_datos/f0_participantes.py --recalcular     ignora los f0_16k.npz guardados
  python Avances/obj3_base_de_datos/f0_participantes.py --trabajadores 2 sesiones en paralelo (por omisión, núcleos - 1)
"""
import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd
import soundfile as sf
from scipy.signal import resample_poly

# ----------------------------------------------------------------- configuración
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # Avances/, para rutas_datos
import rutas_datos  # noqa: E402
CARPETA_BD = rutas_datos.BD_VOZ                # disco externo ADR_DD o respaldo de Descargas
CARPETA_SALIDAS = Path(__file__).resolve().parents[2] / "SALIDAS" / "filtro_pasa_altas"
ARCHIVO_F0 = "f0_16k.npz"

SR = 16000                 # Hz, frecuencia de trabajo (la que verá la red)
HOP = 160                  # muestras entre ventanas (10 ms)
VENTANA = 2048             # muestras por ventana (128 ms: caben varios periodos de FMIN)
FMIN, FMAX = 40.0, 700.0   # Hz, rango de búsqueda de pYIN: debajo de los cortes y arriba de la voz fuerte de niños
RESOLUCION = 0.25          # semitonos entre candidatos de pYIN. Con 0.1 (el valor de librosa) tarda 5 veces más y, en
                           # la prueba del 2026-12-17, daba los mismos percentiles 1 y 5 (±1.2 Hz a 80 Hz)
DURACION_MAX_TRAMO_S = 300 # un tramo más largo es una anomalía de la sesión (p. ej. un bloque que no se cerró): se
                           # calcula, pero se deja fuera del resumen y se avisa, para revisarlo con la herramienta
MARGEN_PISO_DB = 10.0      # dB sobre el piso del silencio de referencia para aceptar una ventana
MARGEN_BORDE = 1.03        # se descarta la F0 < FMIN·MARGEN_BORDE: el borde del rango atrae los artefactos

TIPOS_VOZ = ("calibracion", "frase", "lectura", "secuencia", "imagen", "pregunta")
CORTES = (60, 70, 80, 90, 100)   # Hz, cortes candidatos
BANDA_RED = (57.0, 63.0)         # Hz: una "F0" aquí suele ser zumbido de la red eléctrica (60 Hz), no voz. En P25 un
                                 # zumbido intermitente 32 dB sobre su vecindad pasó el umbral de energía (2026-12-17)
ORDEN = 2                        # orden del Butterworth decidido (2026-12-17)

# Parámetros que, si cambian, obligan a recalcular el archivo guardado
PARAMETROS = {"version": 2, "sr": SR, "hop": HOP, "ventana": VENTANA, "fmin": FMIN, "fmax": FMAX, "resolucion": RESOLUCION,
              "tipos": list(TIPOS_VOZ)}

SEXOS = {"h": ("Hombres", "#1f77b4"), "m": ("Mujeres", "#e377c2")}  # los de estadisticas_audios.py
COLOR_FILTRO = "#1f77b4"


# ----------------------------------------------------------------- cálculo por sesión
def atenuacion_db(f, fc, orden=ORDEN):
    """Atenuación (dB, positiva) de un Butterworth pasa-altas en f. La magnitud del causal es la misma que la del
    diseño analógico; la fase no interviene aquí."""
    r = np.asarray(f, dtype=float) / fc
    return -10 * np.log10(r ** (2 * orden) / (1 + r ** (2 * orden)))


def energia_db(x):
    """Energía RMS por ventana (dBFS), con las mismas ventanas que pYIN (centradas)."""
    import librosa
    return 20 * np.log10(librosa.feature.rms(y=x, frame_length=VENTANA, hop_length=HOP)[0] + 1e-12)


def calcular_sesion(carpeta):
    """Calcula la F0 de las ventanas de voz de una sesión y la guarda en <carpeta>/f0_16k.npz."""
    import librosa
    carpeta = Path(carpeta)
    frases = pd.read_csv(carpeta / "frases.csv")
    x, fs = sf.read(carpeta / "audio.wav", dtype="float32")
    if x.ndim > 1:
        x = x[:, 0]
    if fs != 48000:
        raise ValueError(f"{carpeta.name}: se esperaba audio a 48 kHz y está a {fs} Hz")
    y = resample_poly(x, 1, 3).astype(np.float32)

    ref = frases[frases.tipo == "silencio_referencia"]
    if len(ref):
        a, b = ref.iloc[0].inicio_s, ref.iloc[0].fin_s
        piso = float(np.median(energia_db(y[int(a * SR):int(b * SR)])))
    else:
        piso = np.nan  # se resuelve abajo, con la energía de los tramos

    partes = {k: [] for k in ("t", "f0", "prob", "sonora", "energia", "fila")}
    for fila, tramo in frases[frases.tipo.isin(TIPOS_VOZ)].iterrows():
        seg = y[int(tramo.inicio_s * SR):int(tramo.fin_s * SR)]
        if len(seg) < VENTANA:
            continue
        f0, sonora, prob = librosa.pyin(seg, fmin=FMIN, fmax=FMAX, sr=SR, frame_length=VENTANA, hop_length=HOP,
                                         resolution=RESOLUCION)
        e = energia_db(seg)
        n = min(len(f0), len(e))
        partes["t"].append(tramo.inicio_s + np.arange(n) * HOP / SR)
        partes["f0"].append(f0[:n])
        partes["prob"].append(prob[:n])
        partes["sonora"].append(sonora[:n])
        partes["energia"].append(e[:n])
        partes["fila"].append(np.full(n, fila))
    datos = {k: (np.concatenate(v) if v else np.array([])) for k, v in partes.items()}

    if np.isnan(piso):  # sin silencio de referencia: el percentil 10 de la energía de los tramos lo aproxima
        piso = float(np.percentile(datos["energia"], 10)) if len(datos["energia"]) else np.nan
        print(f"  AVISO {carpeta.name}: sin silencio de referencia; piso aproximado {piso:.1f} dBFS")

    np.savez_compressed(carpeta / ARCHIVO_F0, piso_dbfs=piso, parametros=json.dumps(PARAMETROS), **datos)
    return carpeta.name


def cargar_sesion(carpeta):
    """Lee el f0_16k.npz de una sesión, o None si no existe o se calculó con otros parámetros."""
    archivo = Path(carpeta) / ARCHIVO_F0
    if not archivo.exists():
        return None
    d = np.load(archivo)
    if json.loads(str(d["parametros"])) != PARAMETROS:
        return None
    return {k: d[k] for k in d.files}


def ventanas_fiables(d):
    """Máscara de las ventanas cuya F0 se acepta (ver el paso 3 del encabezado)."""
    return (d["sonora"].astype(bool) & (d["energia"] > d["piso_dbfs"] + MARGEN_PISO_DB)
            & (d["f0"] > FMIN * MARGEN_BORDE))


# ----------------------------------------------------------------- resumen
def tramos_largos(frases):
    """Índices de los tramos de voz más largos que DURACION_MAX_TRAMO_S."""
    voz = frases[frases.tipo.isin(TIPOS_VOZ)]
    return voz.index[(voz.fin_s - voz.inicio_s) > DURACION_MAX_TRAMO_S]


def resumir(carpeta, d):
    """Filas del CSV de una sesión (una por estilo: todas, normal, fuerte) y filas de los tramos con voz grave."""
    with open(Path(carpeta) / "sesion.json", encoding="utf-8") as f:
        sesion = json.load(f)
    frases = pd.read_csv(Path(carpeta) / "frases.csv")
    fila_tramo = d["fila"].astype(int)
    estilo = frases["estilo"].reindex(fila_tramo).to_numpy()
    largos = tramos_largos(frases)
    for i in largos:
        print(f"  AVISO {sesion['codigo']}: el tramo {i} ({frases.loc[i, 'tipo']}, {frases.loc[i, 'estilo']}) dura "
              f"{frases.loc[i, 'fin_s'] - frases.loc[i, 'inicio_s']:.0f} s; queda fuera del resumen")
    fiable = ventanas_fiables(d) & ~np.isin(fila_tramo, largos)
    codigo = Path(carpeta).name.split("_")[0]  # el de la carpeta; el de sesion.json puede no coincidir
    if sesion["codigo"] != codigo:
        print(f"  AVISO {Path(carpeta).name}: sesion.json dice {sesion['codigo']}")

    filas = []
    for nombre, mascara in (("todas", fiable), ("normal", fiable & (estilo == "normal")),
                            ("fuerte", fiable & (estilo == "fuerte"))):
        f = d["f0"][mascara]
        fila = {"codigo": codigo, "codigo_sesion_json": sesion["codigo"], "sesion": Path(carpeta).name,
                "sexo": sesion["sexo"],
                "edad": sesion["edad"], "grupo_edad": sesion.get("grupo_edad", ""),
                "tipo_sesion": sesion.get("tipo_sesion", "adultos"), "estilo": nombre,
                "piso_dbfs": round(float(d["piso_dbfs"]), 1), "ventanas": int(mascara.sum()),
                "voz_fiable_s": round(mascara.sum() * HOP / SR, 1)}
        if len(f):
            for p in (1, 5, 10, 50, 95, 99):
                fila[f"f0_p{p}"] = round(float(np.percentile(f, p)), 1)
            for fc in CORTES:
                fila[f"pct_bajo_{fc}"] = round(100 * float(np.mean(f < fc)), 2)
            fila["pct_banda_red"] = round(100 * float(np.mean((f > BANDA_RED[0]) & (f < BANDA_RED[1]))), 2)
            for fc in CORTES:
                fila[f"atn_p1_{fc}_db"] = round(float(atenuacion_db(fila["f0_p1"], fc)), 2)
                fila[f"atn_p5_{fc}_db"] = round(float(atenuacion_db(fila["f0_p5"], fc)), 2)
        filas.append(fila)

    graves = []  # tramos con ventanas fiables debajo del corte más alto, para ir a escucharlos
    bajo = ventanas_fiables(d) & (d["f0"] < max(CORTES))
    for i in np.unique(fila_tramo[bajo]):
        f = d["f0"][bajo & (fila_tramo == i)]
        graves.append({"codigo": codigo, "sesion": Path(carpeta).name, "fila_frases": int(i),
                       "tipo": frases.loc[i, "tipo"], "estilo": frases.loc[i, "estilo"],
                       "inicio_s": frases.loc[i, "inicio_s"], "fin_s": frases.loc[i, "fin_s"],
                       "tramo_largo": bool(i in largos), "f0_min": round(float(f.min()), 1),
                       "ventanas_banda_red": int(np.sum((f > BANDA_RED[0]) & (f < BANDA_RED[1]))),
                       **{f"ventanas_bajo_{fc}": int(np.sum(f < fc)) for fc in CORTES}})
    return filas, graves


# ----------------------------------------------------------------- figura
def figura(tabla, distribuciones, archivo):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    todas = tabla[tabla.estilo == "todas"].dropna(subset=["f0_p5"])
    todas = todas.sort_values(["sexo", "f0_p5"], ascending=[True, False]).reset_index(drop=True)
    n = len(todas)
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(9, 3 + 0.28 * n), sharex=True,
                                  gridspec_kw={"height_ratios": [max(n, 4) * 0.28 + 1, 2.2], "hspace": 0.08})

    for fc in CORTES:
        for a in (ax, ax2):
            a.set_axisbelow(True)  # la cuadrícula debajo de las líneas de corte
            a.axvline(fc, color="0.55", linewidth=1, linestyle=(0, (3, 3)), zorder=1)
        ax.text(fc, n - 0.3, f"{fc}", ha="center", va="bottom", fontsize=8, color="0.35")

    for i, r in todas.iterrows():
        color = SEXOS.get(r.sexo, ("", "0.4"))[1]
        f = distribuciones[r.sesion]
        ax.plot([r.f0_p1, r.f0_p99], [i, i], color=color, linewidth=1.2, solid_capstyle="round")
        ax.plot([r.f0_p5, r.f0_p95], [i, i], color=color, linewidth=5, solid_capstyle="round")
        ax.plot(r.f0_p50, i, "o", markersize=8, color="white", markeredgecolor=color, markeredgewidth=2)
        bajo = f[f < max(CORTES)]          # las ventanas debajo del corte más alto se ven una por una
        if len(bajo):
            ax.plot(bajo, np.full(len(bajo), i), "|", markersize=7, color="0.15", alpha=0.5)

    ax.set_yticks(range(n))
    ax.set_yticklabels([f"{r.codigo} · {r.sexo.upper()} {int(r.edad)} a" for r in todas.itertuples()], fontsize=8)
    ax.set_ylim(-0.7, n + 0.6)
    ax.set_title("F0 de cada participante frente a los cortes candidatos (Hz)", fontsize=11, loc="left", pad=34)
    ax.grid(axis="x", color="0.92")
    ax.spines[["top", "right"]].set_visible(False)
    marcas = [plt.Line2D([], [], color=c, linewidth=5, label=nombre) for nombre, c in SEXOS.values()]
    marcas += [plt.Line2D([], [], color="0.3", linewidth=1.2, label="p1–p99"),
               plt.Line2D([], [], color="0.3", linewidth=5, label="p5–p95"),
               plt.Line2D([], [], marker="o", color="white", markeredgecolor="0.3", markeredgewidth=2,
                          markersize=8, linestyle="", label="mediana"),
               plt.Line2D([], [], marker="|", color="0.15", linestyle="", markersize=7,
                          label=f"ventana < {max(CORTES)} Hz")]
    ax.legend(handles=marcas, loc="lower left", bbox_to_anchor=(0, 1.0), fontsize=8, frameon=False, ncol=6,
              handlelength=1.6, columnspacing=1.2, borderaxespad=1.4)

    f = np.geomspace(FMIN, 600, 400)
    for k, fc in enumerate(CORTES):
        tono = 0.75 - 0.55 * k / (len(CORTES) - 1)   # un solo tono, de claro a oscuro con el corte
        ax2.plot(f, -atenuacion_db(f, fc), color=plt.cm.Blues(1 - tono + 0.2), linewidth=2)
        ax2.text(fc * 1.015, -19.5, f"{fc} Hz", fontsize=8, color="0.3", rotation=90, va="bottom")
    ax2.axhline(-3, color="0.75", linewidth=1)
    ax2.text(600, -3.3, "−3 dB", fontsize=8, color="0.4", ha="right", va="top")
    ax2.set_ylim(-20, 1)
    ax2.set_ylabel("Ganancia (dB)", fontsize=9)
    ax2.set_title(f"Butterworth pasa-altas de orden {ORDEN} en cada corte", fontsize=10, loc="left")
    ax2.set_xscale("log")
    ax2.set_xlim(FMIN, 600)
    ax2.set_xticks([40, 50, 60, 70, 80, 100, 150, 200, 300, 400, 600])
    ax2.set_xticklabels(["40", "50", "60", "70", "80", "100", "150", "200", "300", "400", "600"], fontsize=8)
    ax2.set_xlabel("Frecuencia (Hz)", fontsize=9)
    ax2.grid(color="0.92")
    ax2.spines[["top", "right"]].set_visible(False)
    fig.text(0.01, 0.005, f"Diagnóstico, no resultado del TT. Ventanas sonoras (pYIN) con energía > piso del silencio "
             f"de referencia + {MARGEN_PISO_DB:.0f} dB; audio a {SR // 1000} kHz sin filtrar.",
             fontsize=7, color="0.4")
    fig.savefig(archivo, dpi=150, bbox_inches="tight")
    plt.close(fig)


# ----------------------------------------------------------------- programa
def sesiones_disponibles(codigos=None):
    carpetas = sorted(p for p in CARPETA_BD.iterdir()
                      if p.is_dir() and re.match(r"P\d+_\d{8}_\d{6}$", p.name) and not p.name.startswith("P00_"))
    if codigos:
        carpetas = [p for p in carpetas if p.name.split("_")[0] in codigos]
    return carpetas


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--sesiones", nargs="+", help="códigos a procesar (p. ej. P07 P13); por omisión, todas")
    parser.add_argument("--recalcular", action="store_true", help="ignora los f0_16k.npz guardados")
    parser.add_argument("--trabajadores", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = parser.parse_args()
    print(rutas_datos.describir())

    carpetas = sesiones_disponibles(args.sesiones)
    if not carpetas:
        raise SystemExit(f"No hay sesiones en {CARPETA_BD}")
    pendientes = [c for c in carpetas if args.recalcular or cargar_sesion(c) is None]
    print(f"{len(carpetas)} sesiones; {len(pendientes)} por calcular con {args.trabajadores} procesos.")

    inicio = time.time()
    if pendientes:
        with ProcessPoolExecutor(max_workers=args.trabajadores) as ex:
            futuros = {ex.submit(calcular_sesion, c): c for c in pendientes}
            for k, fut in enumerate(as_completed(futuros), 1):
                try:
                    print(f"  [{k}/{len(pendientes)}] {fut.result()}  ({time.time() - inicio:.0f} s)")
                except Exception as e:  # una sesión dañada no detiene las demás
                    print(f"  [{k}/{len(pendientes)}] ERROR en {futuros[fut].name}: {e}")

    filas, graves, distribuciones = [], [], {}
    for c in carpetas:
        d = cargar_sesion(c)
        if d is None:
            continue
        f, g = resumir(c, d)
        filas += f
        graves += g
        largos = tramos_largos(pd.read_csv(c / "frases.csv"))
        distribuciones[c.name] = d["f0"][ventanas_fiables(d) & ~np.isin(d["fila"].astype(int), largos)]
    tabla = pd.DataFrame(filas)

    CARPETA_SALIDAS.mkdir(parents=True, exist_ok=True)
    tabla.to_csv(CARPETA_SALIDAS / "f0_participantes.csv", index=False)
    if graves:
        (pd.DataFrame(graves).sort_values(f"ventanas_bajo_{min(CORTES)}", ascending=False)
         .to_csv(CARPETA_SALIDAS / "f0_tramos_graves.csv", index=False))
    figura(tabla, distribuciones, CARPETA_SALIDAS / "f0_participantes.png")

    todas = tabla[tabla.estilo == "todas"]
    cols = ["codigo", "sexo", "edad", "voz_fiable_s", "f0_p1", "f0_p5", "f0_p50"] + [f"pct_bajo_{fc}" for fc in CORTES] + ["pct_banda_red"]
    print("\n" + todas.sort_values("f0_p1")[cols].to_string(index=False))
    print(f"\nGuardado en {CARPETA_SALIDAS}")


if __name__ == "__main__":
    main()

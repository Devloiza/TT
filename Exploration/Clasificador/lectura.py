'''
Lectura homogénea de audio a partir de los índices de las bases (Obj. 4): una sola función para cualquier base.

Hecho por Claude con la especificación del autor (2026-12-26): «todo el revoltijo se queda en las tablas y las
funciones solo reorganizan y adaptan». Lo que cambia entre bases (formato, frecuencia, si la fila es un archivo
completo o un pedazo de una sesión) ya está en Datos/indices/<base>.csv (indice_bases.py, Metodología obj3 §4.10),
así que aquí no hay un caso por base:
    - ruta relativa a Datos/ (rutas_datos.DATOS);
    - fs, canales y formato del archivo (soundfile lee WAV y FLAC igual);
    - inicio_s y fin_s, solo en la base propia (un pedazo de cortes.csv dentro del audio.wav de la sesión).
La señal sale a 16 kHz y con el pasa-altas, con procesamiento() de senal.py (la misma cadena para todas).

Uso:
    import lectura
    df = lectura.leer_indice(["librispeech", "propia"], clase="voz", particion=["train", ""])
    x = lectura.leer_audio(df.iloc[0])                 # np.float32 a 16 kHz, con el pasa-altas vigente
    x = lectura.leer_audio(df.iloc[0], corte=None)     # sin pasa-altas
'''
import sys
from math import gcd
from pathlib import Path

import numpy as np
import pandas as pd
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import senal                                   # noqa: E402  procesamiento(), leer_corte() y FS_RED

DATOS = senal.ea.rutas_datos.DATOS             # Datos/ en C: (Avances/rutas_datos.py)
INDICES = senal.ea.rutas_datos.INDICES
NUMERICAS = ("duracion_s", "fs", "canales", "bits", "tamano_bytes", "inicio_s", "fin_s", "repetido", "validado",
             "contaminado", "revisar", "marcada", "interrumpida", "repetida", "edad", "fondo")
MARGEN_S = 0.1   # se lee esto antes y después del pedazo y se tira después de remuestrear y filtrar


def leer_indice(bases=None, sin_errores=True, **filtros) -> pd.DataFrame:
    '''
    Junta los índices de las bases pedidas en una sola tabla y la filtra.

    Args:
        bases (list, optional): Nombres de los índices (librispeech, mls_es, ciempiess, musan, propia). Por
            defecto, todos los que haya en Datos/indices/.
        sin_errores (bool, optional): Quitar las filas con algo en la columna error (archivos que no se pudieron
            leer al indexar). Por defecto, sí.
        **filtros: columna=valor o columna=[valores]; p. ej. clase="voz", particion=["train", ""].
            Los valores se comparan como texto, igual que en el CSV (vacío = "").

    Returns:
        pd.DataFrame: Una fila por archivo o pedazo, con las columnas de todas las bases (vacías donde una base no
            las tiene) y las numéricas ya convertidas (NaN si están vacías).
    '''
    if bases is None:
        bases = sorted(p.stem for p in INDICES.glob("*.csv"))
    tablas = []
    for b in bases:
        archivo = INDICES / f"{b}.csv"
        if not archivo.exists():
            raise FileNotFoundError(f"No existe {archivo}: corre indice_bases.py --base {b}")
        tablas.append(pd.read_csv(archivo, dtype=str, keep_default_na=False))
    df = pd.concat(tablas, ignore_index=True).fillna("")
    if sin_errores and "error" in df:
        df = df[df["error"] == ""]
    for col, valor in filtros.items():
        if col not in df:
            raise KeyError(f"Ningún índice pedido tiene la columna {col!r}")
        valores = [str(v) for v in valor] if isinstance(valor, (list, tuple, set)) else [str(valor)]
        df = df[df[col].isin(valores)]
    for col in NUMERICAS:
        if col in df:
            df[col] = pd.to_numeric(df[col].replace("", np.nan), errors="coerce")
    return df.reset_index(drop=True)


def leer_audio(fila, corte="vigente", fs_salida:int = senal.FS_RED) -> np.ndarray:
    '''
    Audio de una fila de un índice, a fs_salida y con el pasa-altas.

    Si la fila trae inicio_s y fin_s (base propia), lee solo ese pedazo del archivo, más MARGEN_S antes y después,
    que se tiran después de remuestrear y filtrar: así el pedazo sale igual que si se hubiera procesado la sesión
    completa (el filtro ya viene asentado y el remuestreo no ve el borde).

    Args:
        fila (pd.Series): Una fila de leer_indice().
        corte (float | str | None, optional): Corte del pasa-altas en Hz; "vigente" usa el de revisiones/config.json
            (senal.leer_corte()); None no filtra.
        fs_salida (int, optional): Frecuencia de salida. Por defecto, la de la red (16 kHz).

    Returns:
        np.ndarray: Señal de un canal en float32.
    '''
    ruta = DATOS / fila["ruta"]
    fs = int(fila["fs"]) if pd.notna(fila.get("fs", np.nan)) else sf.info(ruta).samplerate
    inicio, fin = fila.get("inicio_s", np.nan), fila.get("fin_s", np.nan)
    pedazo = pd.notna(inicio) and pd.notna(fin)
    if pedazo:
        # El inicio de la lectura cae en la rejilla de la decimación (múltiplo de fs / mcd), para que las muestras de
        # salida coincidan con las de la sesión completa remuestreada; si no, quedan corridas una fracción de muestra
        paso = fs // gcd(fs, fs_salida)
        a = max(0, int(round((float(inicio) - MARGEN_S) * fs)) // paso * paso)
        b = int(round((float(fin) + MARGEN_S) * fs))    # el remuestreo también necesita muestras después del fin
        x, fs = sf.read(ruta, start=a, stop=b, dtype="float32", always_2d=True)
    else:
        x, fs = sf.read(ruta, dtype="float32", always_2d=True)
    x = x[:, 0]                                # el primer canal, como el revisor y detectores.py
    if corte == "vigente":
        corte = senal.leer_corte()
    if corte is None:
        y = senal.procesamiento(x, fs, 1.0, fs_salida)[1] if fs != fs_salida else x
    else:
        y = senal.procesamiento(x, fs, corte, fs_salida)[2]
    if pedazo:                                 # se tira el margen: de inicio_s a fin_s en la rejilla de salida
        i0 = int(round(float(inicio) * fs_salida)) - a * fs_salida // fs
        y = y[i0:i0 + int(round(float(fin) * fs_salida)) - int(round(float(inicio) * fs_salida))]
    return y.astype(np.float32)


if __name__ == "__main__":
    # Prueba rápida: una fila de cada base, con su duración leída contra la del índice
    df = leer_indice()
    print(df.groupby(["base", "clase"]).size().to_string())
    for base, grupo in df.groupby("base"):
        fila = grupo.iloc[0]
        x = leer_audio(fila)
        print(f"{base:12s} {fila['id']}: {len(x) / senal.FS_RED:7.3f} s leídos, índice {fila['duracion_s']:.3f} s")

'''
Señal para el clasificador habla/ruido (Obj. 4), paso 1: leer los tramos de una sesión, pasarlos a 16 kHz
y aplicarles el pasa-altas de la revisión del Obj. 3.

Código del autor; Claude lo optimizó y documentó a petición del autor, conservando su estructura, e hizo
la gráfica con su especificación.

Pendientes:
    - Leer FLAC con una función homogénea (bases públicas).
'''
import json
from math import gcd
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import soundfile as sf
from scipy.signal import butter, resample_poly, sosfilt

import estadisticas_audios as ea

## CONFIGURACIONES INICIALES
DBG = False
RAIZ = Path(__file__).resolve().parents[2]                     # raíz del repo
CARPETA_AUDIOS = ea.CARPETA_AUDIOS
CARPETA_PUBLICOS = ea.rutas_datos.PUBLICAS     # Datos/publicas del disco externo o de Descargas
CARPETA_MODELOS = ea.rutas_datos.MODELOS
CARPETA_SALIDAS = RAIZ / "SALIDAS" / "clasificador"
ARCHIVO_CONFIG = RAIZ / "Avances" / "obj3_base_de_datos" / "revisiones" / "config.json"

FS_RED = 16000                 # Hz: frecuencia de trabajo de la red
ORDEN_FILTRO = 2               # Butterworth de 2° orden, el mismo de la revisión (obj3 §4.4)

## FUNCIONES AUXILIARES

def muestra_especifica(muestras:list, particular:str):
    '''
    Encuentra la carpeta de un participante por su código.

    Compara con el inicio del nombre más el guion bajo, para que "P2" no encuentre "P20" ni "P28".

    Args:
        muestras (list): Nombres de las carpetas de sesión (p. ej. "P28_20261210_150325").
        particular (str): Código del participante (p. ej. "P28"), o None para no filtrar.

    Returns:
        list | None: Lista con la carpeta encontrada, o None si no se pidió ninguna o no existe.
    '''
    if particular is None: return None
    for m in muestras:
        if m.startswith(f"{particular}_"): return [m]
    return None

def buscar_en_columna(df:pd.DataFrame, tipo:str) -> list:
    '''
    Índices de las filas de frases.csv que son de un tipo de tramo.

    Args:
        df (pd.DataFrame): frases.csv de una sesión.
        tipo (str): Tipo de tramo a buscar (p. ej. "calibracion").

    Returns:
        list: Índices de las filas de ese tipo, en el orden de la sesión.
    '''
    return df.index[df['tipo'] == tipo].tolist()

def leer_corte() -> float:
    '''
    Corte vigente del pasa-altas, el mismo que usa el revisor de sesiones.

    Returns:
        float: corte_hz de revisiones/config.json (provisional hasta que el autor decida el definitivo).
    '''
    with open(ARCHIVO_CONFIG, encoding="utf-8") as f:
        return json.load(f)["corte_hz"]

## LEER
def lector_csv(particular:str = None, tipos:list = None):
    '''
    Lee frases.csv y el audio de los tramos de cada participante.

    Args:
        particular (str, optional): Código de un participante (p. ej. "P28"). Por defecto, todos.
        tipos (list, optional): Tipos de tramo que se leen (p. ej. ["calibracion"]). Por defecto, todos.
            Conviene pedir solo los que se usan: una sesión completa a 48 kHz ocupa unos 550 MB.

    Returns:
        tuple:
            dict: {código: {tipo: [un arreglo de audio por tramo], "tramos": frases.csv completo}}.
            list: Carpetas de sesión leídas, en el mismo orden.
    '''
    pro = "lector_csv"
    muestras = ea.encontrar_muestras()
    M = muestra_especifica(muestras, particular)
    if M is None: M = muestras

    participantes = {}
    for m in M:
        tramos = pd.read_csv(ea.rutinador(m, 'frases.csv'))
        KEYS = tramos['tipo'].unique().tolist() if tipos is None else tipos
        participante = {}
        for k in KEYS:
            seccion = tramos.loc[buscar_en_columna(tramos, k)].reset_index(drop=True)
            participante[k] = ea.leer_tramos(m, seccion)    # lista vacía si la sesión no tiene ese tipo
        participante["tramos"] = tramos                      # con inicio_s y fin_s, para alinear las etiquetas
        participantes[m[:3]] = participante

        if DBG:
            ea.debug(pro, f"{m}: {', '.join(f'{k} ({len(participante[k])})' for k in KEYS)}")

    return participantes, M

def procesamiento(senal:np.ndarray, fs:int, fc:float, fs_nueva:int = FS_RED):
    '''
    Remuestrea un tramo y le aplica el pasa-altas Butterworth causal.

    Primero remuestrea (resample_poly ya incluye el antialiasing) y después filtra, con el filtro diseñado
    para la frecuencia nueva.

    Args:
        senal (np.ndarray): Audio del tramo a la frecuencia original.
        fs (int): Frecuencia de muestreo original (Hz).
        fc (float): Corte del pasa-altas (Hz).
        fs_nueva (int, optional): Frecuencia de salida (Hz). Por defecto, FS_RED.

    Returns:
        tuple: (original, remuestreada, filtrada, fs_nueva).
    '''
    g = gcd(fs, fs_nueva)                                     # 48000 -> 16000: up=1, down=3
    y = resample_poly(senal, up=fs_nueva // g, down=fs // g)
    sos = butter(ORDEN_FILTRO, fc, btype="highpass", fs=fs_nueva, output="sos")
    z = sosfilt(sos, y)
    return senal, y, z, fs_nueva

## GRÁFICAS
COLOR_SENAL = '#2a6f97'

def graficar_frase_y_silencio(frase, silencio, fs, fc, participante:str):
    '''
    Frase y silencio de referencia ya procesados, uno arriba del otro, con el tiempo en segundos
    y la misma escala vertical, para ver cuánto sobresale la voz del ruido del lugar.

    Args:
        frase (np.ndarray): Tramo de voz remuestreado y filtrado.
        silencio (np.ndarray): Silencio de referencia remuestreado y filtrado.
        fs (int): Frecuencia de muestreo de las dos señales (después de remuestrear).
        fc (float): Corte del pasa-altas, solo para el título.
        participante (str): Código del participante, para el título y el nombre del archivo.
    '''
    fig, ejes = plt.subplots(2, 1, figsize=(10, 6), sharey=True, constrained_layout=True)
    for ax, x, nombre in zip(ejes, (frase, silencio), ('Frase de calibración', 'Silencio de referencia')):
        t = np.arange(len(x)) / fs                      # segundos de cada muestra
        ax.plot(t, x, color=COLOR_SENAL, linewidth=0.6)
        ax.set_title(f'{nombre} ({len(x) / fs:.2f} s)', loc='left', fontsize=10)
        ax.set_xlim(0, t[-1])
        ax.set_ylabel('Amplitud')
        ax.spines[['top', 'right']].set_visible(False)
        ax.grid(axis='y', color='0.9')
    ejes[-1].set_xlabel('Tiempo desde el inicio del tramo (s)')
    pico = max(np.abs(frase).max(), np.abs(silencio).max()) * 1.05
    ejes[0].set_ylim(-pico, pico)                       # simétrica; sharey la aplica a las dos
    fig.suptitle(f'{participante}: {fs / 1000:g} kHz, pasa-altas de {fc:g} Hz', x=0.01, ha='left')

    CARPETA_SALIDAS.mkdir(parents=True, exist_ok=True)
    fig.savefig(CARPETA_SALIDAS / f'senal_{participante}.png', dpi=150)
    plt.show()

def resample(particular:str = None):
    '''
    Paso 1 completo para un participante: lee la primera frase de calibración y el silencio de referencia,
    los procesa y los grafica.

    Args:
        particular (str, optional): Código del participante. Si no se da, usa el primero que encuentre.
    '''
    pro = "resample"
    audios_participantes, muestras = lector_csv(particular, tipos=["silencio_referencia", "calibracion"])
    codigo = next(iter(audios_participantes))               # el primero (el único, si se pidió uno)
    audios = audios_participantes[codigo]

    fc = leer_corte()
    fs = sf.info(ea.rutinador(muestras[0], 'audio.wav')).samplerate   # solo el encabezado del audio

    _, _, silencio, fs2 = procesamiento(audios["silencio_referencia"][0], fs, fc)
    _, _, frase, _ = procesamiento(audios["calibracion"][0], fs, fc)

    if DBG:
        ea.debug(pro, f"{codigo}: {fs} -> {fs2} Hz, corte {fc} Hz; frase {len(frase) / fs2:.2f} s, "
                      f"silencio {len(silencio) / fs2:.2f} s")

    graficar_frase_y_silencio(frase, silencio, fs2, fc, codigo)


## MAIN
if __name__ == "__main__":
    DBG = True
    resample(particular="P28")

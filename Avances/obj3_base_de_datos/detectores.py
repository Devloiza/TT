"""Detectores para la revisión de las sesiones de voz (Obj. 3, §4.4): avisos, nunca etiquetas.

Hecho por Claude con la especificación del autor (2026-12-18). Señalan dónde escuchar con atención; la decisión es
siempre de quien revisa. Trabajan sobre la señal que entra a la base: 16 kHz y pasa-altas Butterworth de 2.º orden,
causal, con el corte dado (--corte). Los niveles van en dBFS, sin normalizar: la normalización por sesión es una sola
ganancia y no cambia ninguna diferencia en dB.

Referencia de cada sesión: el piso, la mediana del nivel en el silencio de referencia.

Detectores (cada uno da filas de avisos: inicio_s, fin_s, detector, zona, valor, detalle):
  actividad_sin_voz  energía sobre el piso + UMBRAL_ACTIVIDAD_DB donde la persona no debería hablar: huecos entre
                     tramos, lectura en silencio (leer_pregunta, leer_secuencia), silencio de referencia, y antes
                     del primer tramo y después del último. Encuentra, p. ej., a la persona que siguió hablando en
                     las instrucciones o una voz de fondo. Dice si la actividad está pegada a un tramo con voz.
  tono               un tono que se mantiene en la misma frecuencia (bloques de 1 s, resolución de 1 Hz) y sobresale de
                     su vecindad mucho más que en el silencio de referencia: zumbido de la red (60 Hz y armónicos),
                     ventiladores, aparatos. La voz no se queda tanto tiempo en la misma frecuencia.
  transitorio        golpe: un salto brusco de nivel (en 20 ms) que vuelve a bajar en 30-50 ms; una sílaba se
                     sostiene más. Calibrado por cantidad de avisos, no contra golpes verificados: ajustar los
                     umbrales con las primeras revisiones.
  saturacion         muestras en o cerca del máximo de 24 bits, en el audio original de 48 kHz.
  duracion           tramos mucho más largos o cortos que los de su tipo (cuartiles ± 3 RIC): en todas las sesiones,
                     salvo frases y calibración, que dependen del ritmo de la persona y se comparan en su sesión.
  voz_cerca_corte    un aviso por tramo con voz cuya F0 fiable (f0_participantes.py) el filtro atenúa
                     ATENUACION_AVISO_DB o más durante al menos VOZ_CORTE_MIN_S.
  snr_bajo           tramos de voz con SNR estimada menor que SNR_AVISO_DB.
  codigo             el código de sesion.json no coincide con el de la carpeta (§4.5).

Salidas, en la carpeta de la sesión (fuera del repo, junto al audio):
  detectores_<corte>hz.npz   nivel por ventana y zona (para dibujar en la herramienta), piso, nivel de voz para la
                             normalización por sesión y tonos recurrentes
  avisos_<corte>hz.csv       los avisos
  tramos_<corte>hz.csv       cada tramo con su nivel, su SNR estimada y su nivel sobre el piso
Y un resumen de todas las sesiones en SALIDAS/revision_detectores/resumen_<corte>hz.csv, con los tonos que se
repiten en cada sesión (p. ej. un chillido electrónico de unos 3.5 y 4.2 kHz apareció en varias).

Uso:
  python Avances/obj3_base_de_datos/detectores.py                 todas las sesiones (usa lo ya calculado)
  python Avances/obj3_base_de_datos/detectores.py --sesiones P25 --corte 70
  python Avances/obj3_base_de_datos/detectores.py --recalcular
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
from numpy.lib.stride_tricks import sliding_window_view
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, resample_poly, sosfilt

# ----------------------------------------------------------------- configuración
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # Avances/, para rutas_datos
import rutas_datos  # noqa: E402
CARPETA_BD = rutas_datos.BD_VOZ                # Datos/BD_VOZ en C: (Avances/rutas_datos.py)
CARPETA_SALIDAS = Path(__file__).resolve().parents[2] / "SALIDAS" / "revision_detectores"

SR = 16000
ORDEN = 2
CORTE_HZ = 80             # provisional hasta que el autor elija el corte definitivo (§4.4)
HOP = 160                 # 10 ms entre ventanas de nivel
VENTANA = 512             # 32 ms por ventana de nivel

TIPOS_VOZ = ("calibracion", "frase", "lectura", "secuencia", "imagen", "pregunta")
TIPOS_OTRA_PERSONA = ("conductor", "pregunta_conductor")
TIPOS_SIN_VOZ = ("silencio_referencia", "leer_pregunta", "leer_secuencia")
ZONAS = ("hueco", "voz", "otra_persona", "sin_voz", "inicio", "final")   # código = índice. "hueco": entre tramos;
# "inicio": antes del primer tramo (bienvenida, código); "final": después del último (plática al terminar)

UMBRAL_ACTIVIDAD_DB = 10.0   # dB sobre el piso para la actividad en zonas sin voz
UNIR_S = 0.10                # dos avisos separados por menos de esto se unen
ACTIVIDAD_MIN_S = 0.10       # duración mínima de una actividad

TONO_PROMINENCIA_DB = 12.0   # cuánto sobresale el pico de su vecindad (±15 Hz)
TONO_EXCESO_DB = 10.0        # cuánto más sobresale que en el silencio de referencia
TONO_PERSISTENCIA_S = 3      # bloques de 1 s seguidos en la misma frecuencia (±1 Hz)
TONO_FMIN, TONO_FMAX = 45, 7900

SALTO_DB = 15.0              # transitorio: subida sobre la mediana de los 200 ms anteriores,
ATAQUE_DB = 12.0             # subida en 20 ms,
CAIDA_DB = 10.0              # y bajada desde el pico entre 30 y 50 ms después. Con la caída a 60-100 ms y sin el
                             # ataque, las sílabas cortas daban 150-550 avisos por sesión; así, 8-26 (2026-12-18)
TRANSITORIO_SOBRE_PISO_DB = 15.0

SATURACION = 0.999           # fracción de la escala completa
CASI_SATURACION = 0.95       # -0.45 dBFS

RIC_DURACION = 3.0           # tramos fuera de [Q1 - 3·RIC, Q3 + 3·RIC] de su tipo
TIPOS_RITMO_PROPIO = ("frase", "calibracion")   # su duración depende del ritmo de la persona (el programa alarga las
                             # frases de quien lee despacio): se comparan con los de la misma sesión, no con todas
DURACION_MAX_VOZ_S = 300     # además, cualquier tramo de voz de más de 5 min (como f0_participantes.py)

ATENUACION_AVISO_DB = 2.0    # el filtro atenúa la F0 al menos esto
VOZ_CORTE_MIN_S = 0.10

SNR_AVISO_DB = 20.0          # SNR estimada de un tramo de voz menor que esto
ACTIVA_SOBRE_PISO_DB = 6.0   # ventanas que cuentan como voz activa: para su nivel y para cortes.py (antes 10;
                             # 6 dB, el umbral del prototipo, por decisión del autor del 2026-12-23)

PARAMETROS = {"version": 4, "sr": SR, "orden": ORDEN, "hop": HOP, "ventana": VENTANA,
              "umbral_actividad": UMBRAL_ACTIVIDAD_DB, "tono": [TONO_PROMINENCIA_DB, TONO_EXCESO_DB,
              TONO_PERSISTENCIA_S], "transitorio": [SALTO_DB, ATAQUE_DB, CAIDA_DB, TRANSITORIO_SOBRE_PISO_DB],
              "saturacion": [SATURACION, CASI_SATURACION], "atenuacion_aviso": ATENUACION_AVISO_DB,
              "snr_aviso": SNR_AVISO_DB, "activa": ACTIVA_SOBRE_PISO_DB}


# ----------------------------------------------------------------- señal
def filtro(corte):
    return butter(ORDEN, corte, "highpass", fs=SR, output="sos")


def cargar(carpeta, corte):
    """Audio original a 48 kHz y la señal de la base: 16 kHz con el pasa-altas causal."""
    x, fs = sf.read(Path(carpeta) / "audio.wav", dtype="float32")
    if x.ndim > 1:
        x = x[:, 0]
    if fs != 48000:
        raise ValueError(f"{Path(carpeta).name}: se esperaba audio a 48 kHz y está a {fs} Hz")
    y = sosfilt(filtro(corte), resample_poly(x, 1, 3)).astype(np.float32)
    return x, y


def nivel_db(y, ventana=VENTANA, hop=HOP):
    """Nivel RMS (dBFS) de ventanas centradas cada `hop` muestras, con sumas acumuladas (sin bucles)."""
    c = np.concatenate([[0.0], np.cumsum(y.astype(np.float64) ** 2)])
    centros = np.arange(0, len(y), hop)
    a = np.clip(centros - ventana // 2, 0, len(y))
    b = np.clip(centros + ventana // 2, 0, len(y))
    potencia = (c[b] - c[a]) / np.maximum(b - a, 1)
    return (10 * np.log10(potencia + 1e-20)).astype(np.float32)


def zonas(frases, n, hop=HOP):
    """Zona de cada ventana (índice en ZONAS), según los tramos de frases.csv."""
    z = np.zeros(n, dtype=np.int8)
    for tramo in frases.itertuples():
        if tramo.tipo in TIPOS_VOZ:
            codigo = 1
        elif tramo.tipo in TIPOS_OTRA_PERSONA:
            codigo = 2
        elif tramo.tipo in TIPOS_SIN_VOZ:
            codigo = 3
        else:
            continue
        z[int(tramo.inicio_s * SR / hop):int(np.ceil(tramo.fin_s * SR / hop))] = codigo
    if len(frases):
        z[:int(frases.inicio_s.min() * SR / hop)] = 4
        z[int(np.ceil(frases.fin_s.max() * SR / hop)):] = 5
    return z


def tramos_de(mascara, paso_s, unir_s=UNIR_S, min_s=0.0):
    """Intervalos (inicio, fin) en segundos donde `mascara` es verdadera, uniendo huecos menores que `unir_s`."""
    if not mascara.any():
        return []
    d = np.diff(np.concatenate([[0], mascara.astype(np.int8), [0]]))
    ini, fin = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    salida = []
    for a, b in zip(ini * paso_s, fin * paso_s):
        if salida and a - salida[-1][1] < unir_s:
            salida[-1][1] = b
        else:
            salida.append([a, b])
    return [(a, b) for a, b in salida if b - a >= min_s]


def piso_db(niveles, frases):
    """Mediana del nivel en el silencio de referencia; sin él, el percentil 10 de toda la sesión."""
    ref = frases[frases.tipo == "silencio_referencia"]
    if len(ref):
        r = ref.iloc[0]
        tramo = niveles[int(r.inicio_s * SR / HOP):int(r.fin_s * SR / HOP)]
        if len(tramo):
            return float(np.median(tramo))
    return float(np.percentile(niveles, 10))


# ----------------------------------------------------------------- detectores
def actividad_sin_voz(niveles, zona, piso):
    avisos = []
    sin_voz = np.isin(zona, (0, 3, 4, 5))
    con_voz = np.isin(zona, (1, 2))
    for a, b in tramos_de(sin_voz & (niveles > piso + UMBRAL_ACTIVIDAD_DB), HOP / SR, min_s=ACTIVIDAD_MIN_S):
        i, j = int(a * SR / HOP), int(b * SR / HOP)
        zonas_aqui = sorted({ZONAS[k] for k in np.unique(zona[i:j]) if k in (0, 3, 4, 5)})
        pegada = [lado for lado, k in (("anterior", i - 5), ("siguiente", j + 5)) if 0 <= k < len(zona) and con_voz[k]]
        extra = f"; pegada al tramo {' y '.join(pegada)}" if pegada else ""
        avisos.append((a, b, "actividad_sin_voz", round(float(niveles[i:j].max() - piso), 1),
                       f"zona: {', '.join(zonas_aqui)}{extra}; dB sobre el piso"))
    return avisos


def espectro_bloques(y):
    """Potencia (dB) en bloques de 1 s sin traslape, con resolución de 1 Hz y ventana de Hann."""
    n = len(y) // SR
    hann = np.hanning(SR).astype(np.float32)
    salida = np.empty((n, SR // 2 + 1), dtype=np.float32)   # bloque × Hz
    for k in range(0, n, 128):  # por partes: una sesión de 50 min entera ocuparía cientos de MB
        bloques = y[k * SR:min(n, k + 128) * SR].reshape(-1, SR) * hann
        salida[k:k + len(bloques)] = 10 * np.log10(np.abs(np.fft.rfft(bloques, axis=1)) ** 2 + 1e-20)
    return salida


def tonos(y, frases):
    espectro = espectro_bloques(y)
    if not len(espectro):
        return [], ""
    f0, f1 = TONO_FMIN, min(TONO_FMAX, espectro.shape[1] - 16)
    banda = espectro[:, f0 - 15:f1 + 16]
    prominencia = (banda - uniform_filter1d(banda, 31, axis=1))[:, 15:-15]   # sobre la media de ±15 Hz
    ref = frases[frases.tipo == "silencio_referencia"]
    if len(ref):
        r = ref.iloc[0]
        prom_ref = np.median(prominencia[int(r.inicio_s):int(r.fin_s)], axis=0)
    else:
        prom_ref = np.median(prominencia, axis=0)
    candidato = (prominencia >= TONO_PROMINENCIA_DB) & (prominencia - prom_ref >= TONO_EXCESO_DB)
    candidato = candidato | np.roll(candidato, 1, axis=1) | np.roll(candidato, -1, axis=1)   # ±1 Hz
    seguidos = sliding_window_view(candidato, TONO_PERSISTENCIA_S, axis=0).all(axis=2)
    persistente = np.zeros_like(candidato)
    for k in range(TONO_PERSISTENCIA_S):
        persistente[k:k + len(seguidos)] |= seguidos
    persistente &= (prominencia >= TONO_PROMINENCIA_DB) & (prominencia - prom_ref >= TONO_EXCESO_DB)
    avisos = []
    for bloque_ini, bloque_fin in tramos_de(persistente.any(axis=1), 1.0, unir_s=1.5):
        i, j = int(bloque_ini), int(bloque_fin)
        frecs = np.flatnonzero(persistente[i:j].any(axis=0))
        grupos = np.split(frecs, np.flatnonzero(np.diff(frecs) > 2) + 1)   # bins vecinos = un tono
        descripcion = []
        for g in grupos:
            k = g[np.argmax(prominencia[i:j, g].max(axis=0))]
            hz = f0 + k
            red = " (red)" if min(hz % 60, 60 - hz % 60) <= 1.5 else ""
            descripcion.append((float(prominencia[i:j, k].max() - prom_ref[k]), f"{hz} Hz{red}"))
        descripcion.sort(reverse=True)
        avisos.append((bloque_ini, bloque_fin, "tono", round(descripcion[0][0], 1),
                       "; ".join(d for _, d in descripcion[:5]) + "; dB sobre lo que sobresale en el silencio"))
    # frecuencias que se repiten en la sesión: segundos con el tono, uniendo bins vecinos
    segundos = persistente.sum(axis=0)
    frecs = np.flatnonzero(segundos >= 10)
    recurrentes = []
    for g in np.split(frecs, np.flatnonzero(np.diff(frecs) > 2) + 1) if len(frecs) else []:
        recurrentes.append((int(persistente[:, g].any(axis=1).sum()), f0 + int(g[np.argmax(segundos[g])])))
    recurrentes.sort(reverse=True)
    return avisos, "; ".join(f"{hz} Hz ({s} s)" for s, hz in recurrentes[:6])


def transitorios(y, piso):
    rapido = nivel_db(y, ventana=256, hop=HOP)   # 16 ms, más fino que el nivel general
    n = len(rapido)
    if n < 40:
        return []
    antes = np.full(n, np.inf, dtype=np.float32)
    antes[20:] = np.median(sliding_window_view(rapido, 20)[:-1], axis=1)       # 200 ms anteriores
    despues = np.full(n, np.inf, dtype=np.float32)
    despues[:-5] = sliding_window_view(rapido, 3)[3:n - 2].max(axis=1)[:n - 5]   # 30-50 ms después
    ataque = np.full(n, -np.inf, dtype=np.float32)
    ataque[2:] = rapido[2:] - rapido[:-2]                                         # subida en 20 ms
    golpe = ((rapido - antes >= SALTO_DB) & (ataque >= ATAQUE_DB) & (rapido - despues >= CAIDA_DB)
             & (rapido >= piso + TRANSITORIO_SOBRE_PISO_DB))
    avisos = []
    for a, b in tramos_de(golpe, HOP / SR):
        i, j = int(a * SR / HOP), max(int(b * SR / HOP), int(a * SR / HOP) + 1)
        avisos.append((a, b + 0.1, "transitorio", round(float((rapido[i:j] - antes[i:j]).max()), 1),
                       "dB de subida sobre los 200 ms anteriores"))
    return avisos


def saturacion(x):
    avisos = []
    for umbral, nombre in ((SATURACION, "saturación"), (CASI_SATURACION, "casi saturación")):
        muestras = np.abs(x) >= umbral
        if nombre == "casi saturación":
            muestras &= np.abs(x) < SATURACION
        for a, b in tramos_de(muestras, 1 / 48000, unir_s=0.01):
            i, j = int(a * 48000), max(int(b * 48000), int(a * 48000) + 1)
            avisos.append((a, b, "saturacion", int(muestras[i:j].sum()), f"{nombre}: muestras"))
    return avisos


def estadistica_duraciones(carpetas):
    """Cuartiles de la duración de cada tipo de tramo en todas las sesiones."""
    todas = pd.concat([pd.read_csv(Path(c) / "frases.csv") for c in carpetas], ignore_index=True)
    todas["dur"] = todas.fin_s - todas.inicio_s
    q = todas.groupby("tipo").dur.quantile([0.25, 0.75]).unstack()
    q.columns = ["q1", "q3"]
    return q


def duraciones(frases, cuartiles):
    avisos = []
    propios = frases.assign(dur=frases.fin_s - frases.inicio_s).groupby("tipo").dur.quantile([0.25, 0.75]).unstack()
    for i, tramo in frases.iterrows():
        dur = tramo.fin_s - tramo.inicio_s
        referencia = propios if tramo.tipo in TIPOS_RITMO_PROPIO else cuartiles
        if tramo.tipo not in referencia.index:
            continue
        q1, q3 = referencia.loc[tramo.tipo]
        ric = q3 - q1
        largo = dur > q3 + RIC_DURACION * ric or (tramo.tipo in TIPOS_VOZ and dur > DURACION_MAX_VOZ_S)
        corto = dur < q1 - RIC_DURACION * ric
        if largo or corto:
            avisos.append((tramo.inicio_s, tramo.fin_s, "duracion", round(float(dur), 1),
                           f"{tramo.tipo} (fila {i}) {'larga' if largo else 'corta'}: s; "
                           f"lo usual {'en la sesión ' if referencia is propios else ''}es {q1:.0f}–{q3:.0f} s"))
    return avisos


def voz_cerca_corte(carpeta, corte, frases):
    """Un aviso por tramo con voz cuya F0 (f0_participantes.py, si ya se calculó) el filtro atenúa
    ATENUACION_AVISO_DB o más durante al menos VOZ_CORTE_MIN_S."""
    import f0_participantes as f0p
    d = f0p.cargar_sesion(carpeta)
    if d is None:
        return [], False
    fiable = f0p.ventanas_fiables(d) & ~((d["f0"] > f0p.BANDA_RED[0]) & (d["f0"] < f0p.BANDA_RED[1]))
    aten = np.where(fiable, f0p.atenuacion_db(np.nan_to_num(d["f0"], nan=1e6), corte), 0.0)
    marca = aten >= ATENUACION_AVISO_DB
    fila = d["fila"].astype(int)
    paso = f0p.HOP / f0p.SR
    avisos = []
    for i in np.unique(fila[marca]):
        m = marca & (fila == i)
        if m.sum() * paso < VOZ_CORTE_MIN_S:
            continue
        tramo = frases.loc[i]
        avisos.append((float(tramo.inicio_s), float(tramo.fin_s), "voz_cerca_corte", round(float(aten[m].max()), 1),
                       f"{tramo.tipo} (fila {i}): {m.sum() * paso:.1f} s de voz con la F0 atenuada "
                       f"{ATENUACION_AVISO_DB:g} dB o más; F0 mín {d['f0'][m].min():.0f} Hz; dB de atenuación máxima"))
    return avisos, True


def tabla_tramos(frases, niveles, piso):
    """Nivel de cada tramo y, en los de voz, su nivel activo y su SNR estimada."""
    filas = []
    for i, tramo in frases.iterrows():
        v = niveles[int(tramo.inicio_s * SR / HOP):int(np.ceil(tramo.fin_s * SR / HOP))]
        if not len(v):
            continue
        potencia = 10 ** (v / 10)
        activa = v > piso + ACTIVA_SOBRE_PISO_DB
        nivel_activo = 10 * np.log10(potencia[activa].mean()) if activa.any() else np.nan
        filas.append({"fila_frases": i, "tipo": tramo.tipo, "estilo": tramo.estilo, "inicio_s": tramo.inicio_s,
                      "fin_s": tramo.fin_s, "nivel_dbfs": round(float(10 * np.log10(potencia.mean())), 1),
                      "sobre_piso_db": round(float(10 * np.log10(potencia.mean()) - piso), 1),
                      "nivel_activo_dbfs": round(float(nivel_activo), 1),
                      "snr_estimada_db": round(float(nivel_activo - piso), 1) if tramo.tipo in TIPOS_VOZ else np.nan,
                      "fraccion_activa": round(float(activa.mean()), 2)})
    return pd.DataFrame(filas)


def nivel_sobre_piso(niveles, piso, inicio_s, fin_s):
    """Intensidad medida de un evento (nivel B): nivel medio del intervalo menos el piso, en dB."""
    v = niveles[int(inicio_s * SR / HOP):int(np.ceil(fin_s * SR / HOP))]
    return float(10 * np.log10((10 ** (v / 10)).mean()) - piso) if len(v) else np.nan


def nivel_voz_db(frases, niveles, piso):
    """Nivel de voz de la sesión (dBFS): media de potencia de las ventanas activas de los tramos de voz. Es la
    medida para la normalización por sesión (§4.4); el nivel objetivo está pendiente."""
    z = zonas(frases, len(niveles))
    activa = (z == 1) & (niveles > piso + ACTIVA_SOBRE_PISO_DB)
    return float(10 * np.log10((10 ** (niveles[activa] / 10)).mean())) if activa.any() else np.nan


# ----------------------------------------------------------------- sesión
def sufijo(corte):
    return f"{int(round(corte))}hz"


def calcular_sesion(carpeta, corte, cuartiles):
    carpeta = Path(carpeta)
    frases = pd.read_csv(carpeta / "frases.csv")
    with open(carpeta / "sesion.json", encoding="utf-8") as f:
        sesion = json.load(f)
    x, y = cargar(carpeta, corte)
    niveles = nivel_db(y)
    zona = zonas(frases, len(niveles))
    piso = piso_db(niveles, frases)

    avisos = []
    codigo = carpeta.name.split("_")[0]
    if sesion.get("codigo") != codigo:
        avisos.append((0.0, 0.0, "codigo", np.nan, f"sesion.json dice {sesion.get('codigo')}; la carpeta, {codigo}"))
    avisos += actividad_sin_voz(niveles, zona, piso)
    avisos_tono, recurrentes = tonos(y, frases)
    avisos += avisos_tono
    avisos += transitorios(y, piso)
    avisos += saturacion(x)
    avisos += duraciones(frases, cuartiles)
    cerca, hay_f0 = voz_cerca_corte(carpeta, corte, frases)
    avisos += cerca
    tramos = tabla_tramos(frases, niveles, piso)
    for t in tramos[tramos.snr_estimada_db < SNR_AVISO_DB].itertuples():
        avisos.append((t.inicio_s, t.fin_s, "snr_bajo", t.snr_estimada_db, f"{t.tipo} (fila {t.fila_frases}): dB"))

    tabla = pd.DataFrame(avisos, columns=["inicio_s", "fin_s", "detector", "valor", "detalle"])
    k = np.clip((tabla.inicio_s.astype(float) * SR / HOP).astype(int), 0, len(zona) - 1)
    tabla.insert(3, "zona", [ZONAS[z] for z in zona[k]])   # zona donde empieza el aviso
    tabla[["inicio_s", "fin_s"]] = tabla[["inicio_s", "fin_s"]].astype(float).round(3)
    tabla = tabla.sort_values(["inicio_s", "detector"]).reset_index(drop=True)
    s = sufijo(corte)
    tabla.to_csv(carpeta / f"avisos_{s}.csv", index=False)
    tramos.to_csv(carpeta / f"tramos_{s}.csv", index=False)
    voz = nivel_voz_db(frases, niveles, piso)
    np.savez_compressed(carpeta / f"detectores_{s}.npz", nivel_db=niveles, zona=zona, piso_dbfs=piso,
                        nivel_voz_dbfs=voz, corte_hz=corte, hop=HOP, sr=SR, tonos_recurrentes=recurrentes,
                        f0_disponible=hay_f0,
                        parametros=json.dumps(PARAMETROS))
    return carpeta.name



def vigente(carpeta, corte):
    """True si la sesión ya tiene detectores calculados con este corte y estos parámetros."""
    archivo = Path(carpeta) / f"detectores_{sufijo(corte)}.npz"
    if not archivo.exists() or not (Path(carpeta) / f"avisos_{sufijo(corte)}.csv").exists():
        return False
    with np.load(archivo) as d:
        return json.loads(str(d["parametros"])) == PARAMETROS


def sesiones_disponibles(codigos=None):
    carpetas = sorted(p for p in CARPETA_BD.iterdir()
                      if p.is_dir() and re.match(r"P\d+_\d{8}_\d{6}$", p.name) and not p.name.startswith("P00_"))
    return [p for p in carpetas if not codigos or p.name.split("_")[0] in codigos]


DETECTORES = ("actividad_sin_voz", "tono", "transitorio", "saturacion", "duracion", "voz_cerca_corte", "snr_bajo",
              "codigo")


def resumen_guardado(carpeta, corte):
    """Una fila por sesión: piso, nivel de voz, SNR mediana, avisos por detector y tonos recurrentes."""
    s = sufijo(corte)
    tabla = pd.read_csv(Path(carpeta) / f"avisos_{s}.csv")
    tramos = pd.read_csv(Path(carpeta) / f"tramos_{s}.csv")
    with np.load(Path(carpeta) / f"detectores_{s}.npz") as d:
        piso, voz, recurrentes = float(d["piso_dbfs"]), float(d["nivel_voz_dbfs"]), str(d["tonos_recurrentes"])
    return {"sesion": Path(carpeta).name, "codigo": Path(carpeta).name.split("_")[0], "piso_dbfs": round(piso, 1),
            "nivel_voz_dbfs": round(voz, 1), "snr_mediana_db": round(float(tramos.snr_estimada_db.median()), 1),
            **{f"n_{d}": int((tabla.detector == d).sum()) for d in DETECTORES},
            "tonos_recurrentes": recurrentes}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--sesiones", nargs="+", help="códigos (p. ej. P25 P13); por omisión, todas")
    parser.add_argument("--corte", type=float, default=CORTE_HZ, help=f"Hz del pasa-altas (por omisión {CORTE_HZ})")
    parser.add_argument("--recalcular", action="store_true")
    parser.add_argument("--trabajadores", type=int, default=max(1, min(8, (os.cpu_count() or 2) - 1)))
    args = parser.parse_args()
    print(rutas_datos.describir())

    todas = sesiones_disponibles()
    carpetas = sesiones_disponibles(args.sesiones)
    if not carpetas:
        raise SystemExit(f"No hay sesiones en {CARPETA_BD}")
    cuartiles = estadistica_duraciones(todas)
    pendientes = [c for c in carpetas if args.recalcular or not vigente(c, args.corte)]
    print(f"{len(carpetas)} sesiones, corte {args.corte:g} Hz; {len(pendientes)} por calcular.")
    inicio = time.time()
    if pendientes:
        with ProcessPoolExecutor(max_workers=args.trabajadores) as ex:
            futuros = {ex.submit(calcular_sesion, c, args.corte, cuartiles): c for c in pendientes}
            for k, fut in enumerate(as_completed(futuros), 1):
                try:
                    fut.result()
                    print(f"  [{k}/{len(pendientes)}] {futuros[fut].name}  ({time.time() - inicio:.0f} s)")
                except Exception as e:
                    print(f"  [{k}/{len(pendientes)}] ERROR en {futuros[fut].name}: {e!r}")

    resumen = pd.DataFrame([resumen_guardado(c, args.corte) for c in carpetas if vigente(c, args.corte)])
    CARPETA_SALIDAS.mkdir(parents=True, exist_ok=True)
    resumen.to_csv(CARPETA_SALIDAS / f"resumen_{sufijo(args.corte)}.csv", index=False)
    print("\n" + resumen.drop(columns=["sesion", "tonos_recurrentes"]).to_string(index=False))
    print("\nTonos recurrentes (segundos con el tono en la sesión):")
    for r in resumen.itertuples():
        if r.tonos_recurrentes:
            print(f"  {r.codigo}: {r.tonos_recurrentes}")
    print(f"\nAvisos de cada sesión en {CARPETA_BD}\\<sesión>\\avisos_{sufijo(args.corte)}.csv; "
          f"resumen en {CARPETA_SALIDAS}")


if __name__ == "__main__":
    main()

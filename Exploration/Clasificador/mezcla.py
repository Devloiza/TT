'''
Mezcla de voz y ruido a una SNR dada (Obj. 4; mezclas sintéticas del Obj. 3, protocolo p. 7).

Hecho por Claude con la especificación del autor (2026-12-26): SNR por el nivel de la voz activa.
    SNR = 10·log10(P_voz / P_ruido)                         (protocolo, p. 10)
    P_voz:   potencia media de las ventanas con voz activa (no de todo el archivo, que cuenta las pausas como voz).
             Ventanas de 32 ms cada 10 ms, las de cortes.py y detectores.py. Una ventana es activa si está a menos de
             RANGO_DB de la ventana más fuerte del archivo y, si se conoce el piso de ruido, a más de UMBRAL_DB sobre
             él: la regla de energía de las etiquetas (Metodología obj4 §4.3). Sin piso, solo cuenta el rango.
    P_ruido: potencia media de todo el segmento de ruido que se usa.
Coincide con cómo el protocolo estima la SNR al evaluar: habla activa contra silencio (p. 11), como las dos
lecturas del sonómetro (p. 7). El rango comprometido de las mezclas es de −5 a 10 dB (p. 7), y es el de evaluación
(las franjas); para entrenar, la SNR va de −10 a 15 dB (decisión del autor, 2026-12-29; Metodología obj4 §4.6).

Uso:
    import lectura, mezcla
    rng = np.random.default_rng(0)
    voz = lectura.leer_audio(fila_voz); ruido = lectura.leer_audio(fila_ruido)
    m = mezcla.mezclar(voz, ruido, mezcla.snr_aleatoria(rng), rng)     # entrenamiento: SNR de −10 a 15 dB
    snr_prueba = mezcla.snr_por_franja(rng)                              # prueba: 500 por franja, de −5 a 10 dB
    m["mezcla"], m["voz"], m["ruido"]      # la mezcla y sus dos partes ya escaladas (referencia limpia, D10)
'''
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Avances" / "obj3_base_de_datos"))
import detectores as det                     # noqa: E402  nivel_db(): las mismas ventanas que cortes.py

SNR_MIN_DB = -5.0      # rango de evaluación (las franjas): el comprometido en el protocolo (p. 7)
SNR_MAX_DB = 10.0
SNR_ENTRENAMIENTO_MIN_DB = -10.0   # rango de entrenamiento, más amplio (decisión del autor, 2026-12-29; obj4 §4.6)
SNR_ENTRENAMIENTO_MAX_DB = 15.0
RANGO_DB = 40.0        # una ventana con voz está a menos de esto de la más fuerte (regla de obj4 §4.3)
UMBRAL_DB = det.ACTIVA_SOBRE_PISO_DB          # y a más de esto sobre el piso, si se conoce (6 dB)
PICO_MAX = 0.99        # si la mezcla pasa de este pico, se bajan las dos partes por igual (la SNR no cambia)

# Franjas de SNR para reportar (decisión del autor, 2026-12-26): de 2.5 dB, con el mismo número de mezclas de prueba
# en cada una. La última incluye su borde superior (10 dB).
ANCHO_FRANJA_DB = 2.5
FRANJAS = tuple((float(a), float(a + ANCHO_FRANJA_DB)) for a in np.arange(SNR_MIN_DB, SNR_MAX_DB, ANCHO_FRANJA_DB))
N_POR_FRANJA = 500


def franja_de(snr_db) -> np.ndarray:
    '''Índice de la franja (en FRANJAS) de cada SNR; acepta un número o un arreglo (p. ej. la SNR de cada cuadro).'''
    snr = np.asarray(snr_db, np.float64)
    if np.any((snr < SNR_MIN_DB) | (snr > SNR_MAX_DB)):
        raise ValueError(f"SNR fuera del rango de las franjas ({SNR_MIN_DB} a {SNR_MAX_DB} dB)")
    return np.minimum(((snr - SNR_MIN_DB) // ANCHO_FRANJA_DB).astype(int), len(FRANJAS) - 1)


def nombre_franja(i:int) -> str:
    '''Nombre de la franja i, p. ej. "[-5.0, -2.5)"; la última se cierra: "[7.5, 10.0]".'''
    a, b = FRANJAS[i]
    return f"[{a:.1f}, {b:.1f}{']' if i == len(FRANJAS) - 1 else ')'}"


def snr_por_franja(rng:np.random.Generator, n_por_franja:int = N_POR_FRANJA) -> np.ndarray:
    '''
    SNR para el conjunto de prueba: n_por_franja valores uniformes dentro de cada franja, en orden al azar.

    El orden al azar importa: si las voces de prueba vienen ordenadas (p. ej. por hablante), emparejarlas con SNR
    ordenadas por franja juntaría a cada hablante con una sola franja.
    '''
    snr = np.concatenate([rng.uniform(a, b, n_por_franja) for a, b in FRANJAS])
    return rng.permutation(snr)


def potencia_db(x:np.ndarray) -> float:
    '''Potencia media de toda la señal, en dB (dBFS si x va de −1 a 1).'''
    return float(10 * np.log10(np.mean(np.asarray(x, np.float64) ** 2) + 1e-20))


def nivel_activo_db(voz:np.ndarray, piso_db:float = None) -> tuple:
    '''
    Nivel de la voz activa: la potencia media de las ventanas con voz.

    Args:
        voz (np.ndarray): Voz a 16 kHz (la de lectura.leer_audio).
        piso_db (float, optional): Piso de ruido de la grabación en dBFS (p. ej. el del silencio de referencia de la
            sesión). Si se da, una ventana activa también tiene que estar UMBRAL_DB sobre él.

    Returns:
        tuple: (nivel en dBFS, máscara de ventanas activas, cada 10 ms).
    '''
    niveles = det.nivel_db(voz)
    activa = niveles > niveles.max() - RANGO_DB
    if piso_db is not None:
        activa &= niveles > piso_db + UMBRAL_DB
    if not activa.any():
        raise ValueError("La voz no tiene ninguna ventana activa: no se puede medir su nivel")
    return float(10 * np.log10(np.mean(10 ** (niveles[activa] / 10)))), activa


def ajustar_largo(ruido:np.ndarray, n:int, rng:np.random.Generator = None) -> np.ndarray:
    '''
    Ruido de n muestras: un trozo que empieza al azar si sobra, o repetido hasta llenar si falta.

    Args:
        ruido (np.ndarray): Ruido a 16 kHz.
        n (int): Muestras que se necesitan (las de la voz).
        rng (np.random.Generator, optional): Para el inicio al azar. Sin él, empieza en 0.
    '''
    if len(ruido) >= n:
        inicio = int(rng.integers(0, len(ruido) - n + 1)) if rng is not None else 0
        return ruido[inicio:inicio + n]
    veces = int(np.ceil(n / len(ruido)))
    return np.tile(ruido, veces)[:n]


def snr_aleatoria(rng:np.random.Generator, minimo:float = SNR_ENTRENAMIENTO_MIN_DB,
                  maximo:float = SNR_ENTRENAMIENTO_MAX_DB) -> float:
    '''SNR uniforme entre minimo y maximo (por omisión, el rango de entrenamiento; la prueba usa snr_por_franja).'''
    return float(rng.uniform(minimo, maximo))


def mezclar(voz:np.ndarray, ruido:np.ndarray, snr_db:float, rng:np.random.Generator = None,
            piso_db:float = None) -> dict:
    '''
    Mezcla voz y ruido de modo que nivel_activo(voz) − potencia(ruido) = snr_db.

    El ruido se recorta (o se repite) al largo de la voz y se escala; la voz no cambia, salvo que la mezcla pase de
    PICO_MAX: entonces las dos partes se bajan por igual, lo que conserva la SNR.

    Args:
        voz (np.ndarray): Voz a 16 kHz.
        ruido (np.ndarray): Ruido a 16 kHz, de cualquier largo.
        snr_db (float): SNR deseada en dB.
        rng (np.random.Generator, optional): Para elegir el trozo de ruido.
        piso_db (float, optional): Piso de ruido de la voz, para medir su nivel activo (nivel_activo_db).

    Returns:
        dict: mezcla, voz y ruido (las dos partes ya escaladas, con mezcla = voz + ruido), snr_db, nivel_voz_db y
            nivel_ruido_db (de las partes escaladas), ganancia_ruido_db, escala_db (lo que se bajó por el pico; 0 si
            nada) y activa (máscara de ventanas con voz, cada 10 ms).
    '''
    voz = np.asarray(voz, np.float32)
    nivel_voz, activa = nivel_activo_db(voz, piso_db)
    ruido = ajustar_largo(np.asarray(ruido, np.float32), len(voz), rng)
    nivel_ruido = potencia_db(ruido)
    if nivel_ruido < -150:
        raise ValueError("El ruido es silencio digital: no se puede escalar a una SNR")
    ganancia_db = nivel_voz - snr_db - nivel_ruido
    ruido = ruido * np.float32(10 ** (ganancia_db / 20))
    m = voz + ruido
    pico = float(np.abs(m).max())
    escala = PICO_MAX / pico if pico > PICO_MAX else 1.0
    voz, ruido, m = voz * np.float32(escala), ruido * np.float32(escala), m * np.float32(escala)
    escala_db = 20 * np.log10(escala)
    return {"mezcla": m, "voz": voz, "ruido": ruido, "snr_db": float(snr_db),
            "nivel_voz_db": nivel_voz + escala_db, "nivel_ruido_db": nivel_ruido + ganancia_db + escala_db,
            "ganancia_ruido_db": ganancia_db, "escala_db": escala_db, "activa": activa}


GUARDAR_PRUEBA = False   # True: la prueba guarda sus mezclas para escucharlas (validación humana)
N_PRUEBA = 40


def _carpeta_prueba() -> Path:
    '''Carpeta de las mezclas de prueba, vacía de mezclas anteriores: así solo existen las de la última corrida.'''
    import lectura
    carpeta = lectura.senal.ea.rutas_datos.LOCAL / "mezclas_prueba"   # siempre en C:, no se sincroniza
    carpeta.mkdir(parents=True, exist_ok=True)
    for viejo in [*carpeta.glob("mezcla_*.wav"), carpeta / "mezclas.csv"]:   # solo lo que escribe esta prueba
        viejo.unlink(missing_ok=True)
    return carpeta


if __name__ == "__main__":
    # Prueba: la SNR medida en las partes escaladas es la pedida, con voz y ruido reales de los índices
    import csv
    import time
    import soundfile as sf
    import lectura
    rng = np.random.default_rng(0)
    voces = lectura.leer_indice(["librispeech", "propia"], clase="voz").sample(N_PRUEBA, random_state=0)
    ruidos = lectura.leer_indice(["musan"], clase="ruido").sample(N_PRUEBA, random_state=0)
    carpeta = _carpeta_prueba() if GUARDAR_PRUEBA else None
    filas = []
    peor, t = 0.0, 0.0
    for i, ((_, fv), (_, fr)) in enumerate(zip(voces.iterrows(), ruidos.iterrows())):
        v, r = lectura.leer_audio(fv), lectura.leer_audio(fr)
        snr = snr_aleatoria(rng)
        t0 = time.perf_counter()
        m = mezclar(v, r, snr, rng)
        t += time.perf_counter() - t0
        medida = nivel_activo_db(m["voz"])[0] - potencia_db(m["ruido"])
        peor = max(peor, abs(medida - snr))
        assert np.allclose(m["mezcla"], m["voz"] + m["ruido"], atol=1e-6) and np.abs(m["mezcla"]).max() <= PICO_MAX + 1e-6
        if carpeta is not None:
            nombre = f"mezcla_{i:02d}_snr{snr:+05.1f}dB.wav"
            sf.write(carpeta / nombre, m["mezcla"], 16000, subtype="PCM_16")
            filas.append({"archivo": nombre, "snr_db": round(snr, 2), "voz": fv["ruta"], "voz_inicio_s": "" if np.isnan(fv["inicio_s"]) else fv["inicio_s"],
                          "ruido": fr["ruta"], "escala_db": round(m["escala_db"], 2)})
    print(f"{N_PRUEBA} mezclas: error máximo de SNR {peor:.2e} dB; {1000 * t / N_PRUEBA:.2f} ms por mezcla (sin leer)")
    if carpeta is not None:
        with open(carpeta / "mezclas.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(filas[0]))
            w.writeheader()
            w.writerows(filas)
        print(f"Guardadas en {carpeta} (mezclas.csv dice de qué voz y ruido salió cada una)")

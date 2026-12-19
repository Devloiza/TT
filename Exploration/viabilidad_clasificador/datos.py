"""Lectura de las bases públicas y de las sesiones propias, mezclas y etiquetas por cuadro.

PROTOTIPO DE VIABILIDAD: rama claude/viabilidad-clasificador, no se fusiona a main.
"""
import json
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
import soundfile as sf
from scipy.signal import resample_poly

import config as C

# ---------------------------------------------------------------- listados

def _particion(path, frac=(0.8, 0.1)):
    """Partición fija por archivo (hash del nombre): entrenamiento, validación o prueba."""
    h = zlib.crc32(Path(path).name.encode()) % 1000 / 1000
    if h < frac[0]:
        return "entrenamiento"
    return "validacion" if h < frac[0] + frac[1] else "prueba"


def listar_voz_publica(particion):
    carpeta = {"entrenamiento": "train-clean-100", "validacion": "dev-clean", "prueba": "test-clean"}[particion]
    archivos = sorted((C.libri(carpeta)).rglob("*.flac"))
    if not archivos:
        raise FileNotFoundError(f"No hay .flac en {C.libri(carpeta)}")
    return archivos


def listar_ruido_publico(particion):
    """MUSAN: 'ruido' (noise/), 'musica' (music/) y voces para armar 'babble' (speech/)."""
    out = {}
    for tipo, sub in (("ruido", "noise"), ("musica", "music"), ("babble", "speech")):
        archivos = sorted(p for p in (C.MUSAN / sub).rglob("*.wav") if _particion(p) == particion)
        if not archivos:
            raise FileNotFoundError(f"No hay .wav de {particion} en {C.MUSAN / sub}")
        out[tipo] = archivos
    return out

# ---------------------------------------------------------------- audio

_LONGITUDES = {}


def _frames(path):
    if path not in _LONGITUDES:
        _LONGITUDES[path] = sf.info(str(path)).frames
    return _LONGITUDES[path]


def leer_recorte(path, n, rng):
    """Recorte aleatorio de n muestras (16 kHz). Si el archivo es más corto, se repite."""
    total = _frames(path)
    if total >= n:
        ini = int(rng.integers(0, total - n + 1))
        x, fs = sf.read(str(path), start=ini, stop=ini + n, dtype="float32", always_2d=True)
    else:
        x, fs = sf.read(str(path), dtype="float32", always_2d=True)
        x = np.tile(x, (int(np.ceil(n / len(x))), 1))[:n]
    assert fs == C.FS, f"{path}: {fs} Hz (se esperaba {C.FS})"
    return x[:, 0]


def rms(x):
    return float(np.sqrt(np.mean(x ** 2) + 1e-12))

# ---------------------------------------------------------------- etiquetas

def energia_cuadros(x):
    """Energía (dB) por cuadro, con el mismo encuadre que torch.stft(center=True): 1 + len//HOP cuadros."""
    pad = C.N_FFT // 2
    xp = np.pad(x, (pad, pad))
    marcos = np.lib.stride_tricks.sliding_window_view(xp, C.N_FFT)[:: C.HOP]
    return 10 * np.log10(np.mean(marcos ** 2, axis=1) + 1e-12)


def etiquetas_desde_limpia(limpia, piso_db=None):
    """1 = habla: cuadros de la voz limpia a menos de UMBRAL_ACTIVIDAD_DB del cuadro más fuerte y, si se da
    piso_db (piso de ruido en la escala de limpia), a más de MARGEN_PISO_DB sobre él."""
    e = energia_cuadros(limpia)
    if limpia.max() == 0:
        return np.zeros(len(e), np.int8)
    activo = e > e.max() - C.UMBRAL_ACTIVIDAD_DB
    if piso_db is not None:
        activo &= e > piso_db + C.MARGEN_PISO_DB
    activo[1:] |= activo[:-1]          # un cuadro de holgura a cada lado
    activo[:-1] |= activo[1:].copy()
    return activo.astype(np.int8)


def potencia_activa(limpia, etiquetas):
    """Potencia de la voz solo en los cuadros con habla (así el SNR no depende de los silencios)."""
    e = 10 ** (energia_cuadros(limpia) / 10)
    return float(e[etiquetas == 1].mean()) if etiquetas.any() else 0.0


def mezclar(limpia, ruido, snr_db, etiquetas):
    p_voz = potencia_activa(limpia, etiquetas)
    p_ruido = float(np.mean(ruido ** 2) + 1e-12)
    if p_voz > 0:
        ruido = ruido * np.sqrt(p_voz / (p_ruido * 10 ** (snr_db / 10)))
    return limpia + ruido

# ---------------------------------------------------------------- fuentes

class FuentesPublicas:
    """Voz de LibriSpeech y ruido de MUSAN de una partición."""

    def __init__(self, particion):
        self.voz = listar_voz_publica(particion)
        self.ruido = listar_ruido_publico(particion)

    def voz_recorte(self, n, rng):
        return leer_recorte(self.voz[rng.integers(len(self.voz))], n, rng)


class FuentesPropias:
    """Voz limpia propia (AT2020, remuestreada a 16 kHz) desde la caché de preparar_voz_propia()."""

    def __init__(self, codigos, modo_etiqueta="fina"):
        self.modo_etiqueta = modo_etiqueta     # ver etiquetas_de_trabajo()
        idx = pd.read_csv(C.CACHE / "voz_propia.csv")
        self.idx = idx[idx["codigo"].isin(codigos)].reset_index(drop=True)
        if self.idx.empty:
            raise ValueError(f"Sin tramos propios para {codigos}")
        self.audio = np.load(C.CACHE / "voz_propia.npy", mmap_mode="r")
        self.pisos = pisos_sesiones()
        self.piso_ultimo = None     # piso (dB, escala original) de la sesión del último recorte

    def voz_recorte(self, n, rng):
        fila = self.idx.iloc[rng.integers(len(self.idx))]
        self.piso_ultimo = self.pisos.get(fila["codigo"])
        ini, fin = int(fila["ini"]), int(fila["fin"])
        if fin - ini > n:
            ini = int(rng.integers(ini, fin - n + 1))
        return np.array(self.audio[ini:min(fin, ini + n)], dtype=np.float32)


def piso_escalado(voz, v):
    """Piso de ruido de la sesión del recorte v, llevado a la escala de v / rms(v) * 0.05 (None si no aplica)."""
    piso = getattr(voz, "piso_ultimo", None)
    if piso is None or v is None or rms(v) == 0:
        return None
    return piso + 20 * np.log10(0.05 / rms(v))


def ruido_recorte(ruidos, tipo, n, rng):
    if tipo == "babble":   # 3 a 5 voces de MUSAN al mismo nivel
        voces = [leer_recorte(ruidos["babble"][rng.integers(len(ruidos["babble"]))], n, rng)
                 for _ in range(int(rng.integers(3, 6)))]
        return sum(v / rms(v) for v in voces).astype(np.float32)
    return leer_recorte(ruidos[tipo][rng.integers(len(ruidos[tipo]))], n, rng)


def generar_ejemplo(rng, voz, ruidos, snr_db=None, tipo=None):
    """Un ejemplo de SEG_S segundos: voz colocada en una posición aleatoria (con huecos sin habla)
    sobre ruido. Devuelve (mezcla, etiquetas por cuadro, limpia)."""
    n = int(C.SEG_S * C.FS)
    limpia = np.zeros(n, np.float32)
    tramo, v = None, None
    if rng.random() > 0.1:            # 10 % de los ejemplos sin voz
        largo = int(rng.uniform(0.25, 1.0) * n)
        v = voz.voz_recorte(largo, rng)
        ini = int(rng.integers(0, n - len(v) + 1))
        limpia[ini:ini + len(v)] = v / rms(v) * 0.05
        tramo = (ini, ini + len(v))
    etiquetas = etiquetas_desde_limpia(limpia, piso_escalado(voz, v))
    if tipo is None:
        tipo = rng.choice(list(C.TIPOS_RUIDO), p=list(C.TIPOS_RUIDO.values()))
    if snr_db is None:
        snr_db = rng.uniform(*C.SNR_ENTRENAMIENTO)
    ruido = ruido_recorte(ruidos, tipo, n, rng)
    if not limpia.any():
        ruido = ruido / rms(ruido) * 0.05 * 10 ** (-snr_db / 20)
    mezcla = mezclar(limpia, ruido, snr_db, etiquetas)
    mezcla = mezcla / rms(mezcla) * 10 ** (rng.uniform(*C.NIVEL_DBFS) / 20)   # nivel aleatorio
    pico = np.abs(mezcla).max()
    if pico > 0.99:
        mezcla = mezcla / pico * 0.99
    modo = getattr(voz, "modo_etiqueta", "fina")
    if modo != "fina":    # el SNR se fijó con la etiqueta fina (la verdadera); solo cambia lo que ve el modelo
        etiquetas = etiquetas_de_trabajo(modo, len(etiquetas), tramo, rng, etiquetas)
    return mezcla.astype(np.float32), etiquetas, limpia


def etiquetas_de_trabajo(modo, n_cuadros, tramo, rng, fina):
    """Etiquetas de menor calidad, para medir cuánto importa etiquetar con minucia (estudio de robustez).
    gruesa:  todo el tramo de voz es habla, con sus pausas (como frases.csv sin revisar).
    desfase: gruesa, con el inicio y el fin del tramo corridos al azar hasta 0.3 s.
    errores: gruesa, y en el 10 % de los ejemplos un pedazo de 0.5 a 2 s con la etiqueta invertida."""
    t = np.arange(n_cuadros) * C.HOP / C.FS
    y = np.zeros(n_cuadros, np.int8)
    if tramo is not None:
        a, b = tramo[0] / C.FS, tramo[1] / C.FS
        if modo == "desfase":
            a, b = a + rng.uniform(-0.3, 0.3), b + rng.uniform(-0.3, 0.3)
        y[(t >= a) & (t < b)] = 1
    if modo == "errores" and rng.random() < 0.1:
        largo = rng.uniform(0.5, 2.0)
        a = rng.uniform(0, max(t[-1] - largo, 0))
        sel = (t >= a) & (t < a + largo)
        y[sel] = 1 - y[sel]
    return y

# ---------------------------------------------------------------- sesiones propias

def listar_sesiones():
    """Sesiones P01 en adelante (sin las P00 de prueba ni las de ruido): {codigo: carpeta}."""
    out = {}
    for f in sorted(C.BD_VOZ.glob("P*/sesion.json")):
        codigo = f.parent.name.split("_")[0]
        if codigo != "P00":
            out[codigo] = f.parent
    return out


def particion_propia():
    """Participantes fijos de prueba y banco para la prueba 4 (semilla fija)."""
    codigos = sorted(listar_sesiones())
    rng = np.random.default_rng(C.SEMILLA)
    prueba = sorted(rng.choice(codigos, size=C.N_PRUEBA_PROPIA, replace=False).tolist())
    banco = [c for c in codigos if c not in prueba]
    return prueba, banco


def leer_sesion(carpeta):
    x, fs = sf.read(str(Path(carpeta) / "audio.wav"), dtype="float32", always_2d=True)
    x = x[:, 0]
    if fs != C.FS:
        x = resample_poly(x, C.FS, fs).astype(np.float32)
    tramos = pd.read_csv(Path(carpeta) / "frases.csv")
    return x, tramos


def tramos_utiles(tramos):
    """Tramos de voz de la persona y sin voz, sin marcados, interrumpidos ni repetidos,
    y recortando lo que se cruce con la voz del conductor (decisión del autor: fuera)."""
    ok = (tramos["marcada"] == 0) & (tramos["interrumpida"] == 0) & (tramos["repetida"] == 0)
    voz = tramos[ok & tramos["tipo"].isin(C.TIPOS_VOZ)]
    sin_voz = tramos[ok & tramos["tipo"].isin(C.TIPOS_SIN_VOZ)]
    conductor = tramos[tramos["tipo"].isin(C.TIPOS_CONDUCTOR)]
    return voz, sin_voz, conductor


def etiquetas_sesion(n_cuadros, tramos):
    """Etiqueta gruesa por cuadro: 1 voz de la persona, 0 sin voz, -1 se ignora (huecos, conductor)."""
    voz, sin_voz, conductor = tramos_utiles(tramos)
    t = np.arange(n_cuadros) * C.HOP / C.FS
    y = np.full(n_cuadros, -1, np.int8)
    for df, valor in ((sin_voz, 0), (voz, 1)):
        for a, b in zip(df["inicio_s"], df["fin_s"]):
            y[(t >= a) & (t < b)] = valor
    for a, b in zip(conductor["inicio_s"], conductor["fin_s"]):
        y[(t >= a) & (t < b)] = -1
    return y


def pisos_sesiones():
    """Mediana de la energía por cuadro (dB) de los silencios de referencia de cada sesión, sin sus bordes
    de 0.5 s. Se calcula una vez y se guarda en C.CACHE/pisos.json."""
    f = C.CACHE / "pisos.json"
    if f.exists():
        return json.loads(f.read_text())
    pisos = {}
    for codigo, carpeta in listar_sesiones().items():
        x, tramos = leer_sesion(carpeta)
        s = tramos[tramos["tipo"] == "silencio_referencia"]
        e = [energia_cuadros(x[int(a * C.FS) + C.FS // 2:int(b * C.FS) - C.FS // 2]) for a, b in s[["inicio_s", "fin_s"]].values
             if (b - a) > 2]
        if e:
            pisos[codigo] = float(np.median(np.concatenate(e)))
    f.write_text(json.dumps(pisos, indent=1))
    return pisos


def preparar_voz_propia():
    """Extrae una vez la voz limpia de cada participante a 16 kHz (caché en C.CACHE, fuera de OneDrive)."""
    destino = C.CACHE
    destino.mkdir(parents=True, exist_ok=True)
    trozos, filas, pos = [], [], 0
    for codigo, carpeta in listar_sesiones().items():
        x, tramos = leer_sesion(carpeta)
        voz, _, conductor = tramos_utiles(tramos)
        for a, b in zip(voz["inicio_s"], voz["fin_s"]):
            if ((conductor["inicio_s"] < b) & (conductor["fin_s"] > a)).any():
                continue        # se cruza con el conductor: fuera
            seg = x[int(a * C.FS):int(b * C.FS)]
            if len(seg) < C.FS:
                continue
            trozos.append(seg)
            filas.append({"codigo": codigo, "ini": pos, "fin": pos + len(seg)})
            pos += len(seg)
        print(f"  {codigo}: {sum(f['fin'] - f['ini'] for f in filas if f['codigo'] == codigo) / C.FS / 60:.1f} min de voz")
    np.save(destino / "voz_propia.npy", np.concatenate(trozos).astype(np.float32))
    pd.DataFrame(filas).to_csv(destino / "voz_propia.csv", index=False)
    prueba, banco = particion_propia()
    (destino / "particion.json").write_text(json.dumps({"prueba": prueba, "banco": banco}, indent=1))
    print(f"Voz propia: {pos / C.FS / 3600:.2f} h. Prueba: {prueba}")

"""Estudio de robustez del clasificador habla/ruido: ¿funciona, es robusto y no es mejor por azar?

PROTOTIPO DE VIABILIDAD (CLAUDE.md): rama claude/viabilidad-clasificador, nunca se fusiona a main
y se borra al terminar. Sus cifras no son resultados del TT ni entran en la tesina.

Uso (con el venv tt-viab; cada paso se salta lo que ya existe, así que se puede reanudar):
    python robustez.py preparar    # sesiones a 16 kHz, ruido real del lugar y conjuntos de prueba fijos
    python robustez.py entrenar    # 3 arquitecturas x 5 semillas, y ajustes (3 semillas x 4 calidades de etiqueta)
    python robustez.py evaluar     # todos los modelos y la referencia por energía en todos los conjuntos
    python robustez.py costo       # tiempo de cómputo en CPU
    python robustez.py analizar    # estadística, figuras y resumen_robustez.md
    python robustez.py todo

Diseño (detalle en el README del prototipo):
  1. Semillas: cada arquitectura se entrena 5 veces (inicialización y orden de los datos distintos),
     con la misma receta (Adam, decaimiento coseno, gradiente acotado a 5).
  2. Participantes: los modelos base nunca oyen voz propia, así que se evalúan con los 28.
  3. Condiciones: SNR de -15 a 20 dB; 5 ruidos (3 de MUSAN, y 2 nunca vistos: voces en español de
     otros participantes y ruido real del lugar); nivel de -70 a -10 dBFS; reverberación (RT60 hasta
     0.9 s); canal (pasa-altas de 100 Hz y banda telefónica). Etiqueta verdadera: la fina (energía de
     la voz limpia).
  4. Sesiones reales completas, con las etiquetas gruesas de frases.csv (por segmento de 1 s).
  5. Referencia: detector por energía relativa, con umbral elegido en validación.
  6. Ajuste con 5 participantes propios (3 subconjuntos distintos) y 4 calidades de etiqueta.
  7. Estadística: bootstrap jerárquico (semillas y participantes), Wilcoxon por participante y
     comparaciones semilla contra semilla.
"""
import argparse
import json
import os
import time
from functools import partial
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from scipy.signal import butter, fftconvolve, sosfilt
from scipy.stats import wilcoxon
from sklearn.metrics import balanced_accuracy_score, roc_auc_score

import config as C
import datos
from entrenar import conjunto_fijo, entrenar
from metricas import mejor_umbral
from modelo import CRNN, GTCRNClasificador, parametros

# ---------------------------------------------------------------- rutas y registro

SAL = C.SALIDA / "robustez"
MOD = C.SALIDA / "modelos" / "robustez"
RES = SAL / "resultados"
FIG = SAL / "figuras"
CACHE = C.CACHE / "robustez"            # voz de participantes: fuera de OneDrive
SES16 = CACHE / "sesiones_16k"

ARQ = {   # nombre: (clave de archivo, cómo crearla para entrenar, tasa de aprendizaje)
    "CRNN": ("crnn", CRNN, 1e-3),
    "GTCRN-GRU cero": ("gcero", GTCRNClasificador, 1e-3),
    "GTCRN-GRU DNS3": ("gdns3", partial(GTCRNClasificador, True), 3e-4),
}
CLASE = {"crnn": CRNN, "gcero": GTCRNClasificador, "gdns3": GTCRNClasificador}
TASA_AJUSTE = {"crnn": 1e-4, "gcero": 1e-4, "gdns3": 3e-5}   # la décima parte de la tasa inicial de cada una
# (v1 usó 1e-4 en las tres; con DNS3 eso borraba lo preentrenado: bajaba también en voz pública)
RAPIDO = os.environ.get("TT_RAPIDO") == "1"     # solo para comprobar que todo corre: sus cifras no valen
SEMILLAS = [1, 2] if RAPIDO else [1, 2, 3, 4, 5]
SEMILLAS_AJUSTE = [1] if RAPIDO else [1, 2, 3]
PASOS = 40 if RAPIDO else C.PASOS
PASOS_AJUSTE = 20 if RAPIDO else C.PASOS_AJUSTE
MODOS = ["fina", "gruesa", "desfase", "errores"]
NOMBRE_MODO = {"fina": "Fina (minuciosa)", "gruesa": "Gruesa (tramo entero)",
               "desfase": "Gruesa, límites ±0.3 s", "errores": "Gruesa, 10 % con errores"}
ENERGIA = "Energía (referencia)"

# Paleta categórica validada (skill dataviz, slots 1-3, todos los pares) y gris neutro para la referencia
COLOR = {"CRNN": "#257de0", "GTCRN-GRU cero": "#f47230", "GTCRN-GRU DNS3": "#00b894", ENERGIA: "#8c8c8c"}
TEXTO, TEXTO2, REJILLA = "#191919", "#666666", "#e6e6e6"

SNR_TODAS = [-15, -10, -5, 0, 5, 10, 15, 20]
TIPOS = ["ruido", "musica", "babble", "babble_es", "ruido_real"]
NOMBRE_TIPO = {"ruido": "Ruido\n(MUSAN)", "musica": "Música\n(MUSAN)", "babble": "Voces inglés\n(MUSAN)",
               "babble_es": "Voces español\n(no visto)", "ruido_real": "Ruido del lugar\n(no visto)"}
NIVELES = [-70, -60, -50, -40, -30, -20, -10]
RT60 = [0.0, 0.3, 0.6, 0.9]
CANALES = ["original", "pasa_altas_100", "telefonica"]


def ckpt(clave, semilla, modo=None):
    return MOD / (f"{clave}_s{semilla}.pt" if modo is None else f"{clave}_s{semilla}_ajuste_{modo}.pt")


def particion_ajuste(semilla, banco):
    """Subconjunto de 5 participantes para ajustar y 3 distintos para validar, según la semilla."""
    rng = np.random.default_rng(100 + semilla)
    orden = list(rng.permutation(banco))
    return sorted(orden[:5]), sorted(orden[5:8])

# ---------------------------------------------------------------- preparar

def preparar():
    SES16.mkdir(parents=True, exist_ok=True)
    sesiones = datos.listar_sesiones()
    piezas, filas, pos = [], [], 0
    for codigo, carpeta in sesiones.items():
        f = SES16 / f"{codigo}.npy"
        if not f.exists():
            x, _ = datos.leer_sesion(carpeta)
            np.save(f, x)
        x = np.load(f, mmap_mode="r")
        tramos = datos.pd.read_csv(Path(carpeta) / "frases.csv")
        ok = (tramos["marcada"] == 0) & (tramos["interrumpida"] == 0) & (tramos["repetida"] == 0)
        for a, b in tramos.loc[ok & (tramos["tipo"] == "silencio_referencia"), ["inicio_s", "fin_s"]].values:
            seg = np.array(x[int(a * C.FS) + C.FS // 2:int(b * C.FS) - C.FS // 2])   # sin los bordes
            if len(seg) > C.SEG_S * C.FS:
                piezas.append(seg); filas.append({"codigo": codigo, "ini": pos, "fin": pos + len(seg)}); pos += len(seg)
    for w in sorted(C.BD_VOZ.glob("ruido_*/audio.wav")):
        x, fs = datos.sf.read(str(w), dtype="float32", always_2d=True)
        x = datos.resample_poly(x[:, 0], C.FS, fs).astype(np.float32)
        piezas.append(x); filas.append({"codigo": "LUGAR", "ini": pos, "fin": pos + len(x)}); pos += len(x)
    np.save(CACHE / "ruido_real.npy", np.concatenate(piezas))
    pd.DataFrame(filas).to_csv(CACHE / "ruido_real.csv", index=False)
    print(f"Ruido real del lugar: {pos / C.FS / 60:.1f} min ({len(filas)} pedazos)")
    construir_conjuntos()


class Generador:
    """Ejemplos de prueba con voz propia de un participante y condiciones controladas."""

    def __init__(self):
        self.ruidos = datos.listar_ruido_publico("prueba")
        self.todos = datos.FuentesPropias(sorted(datos.listar_sesiones()))
        self.rr = np.load(CACHE / "ruido_real.npy", mmap_mode="r")
        self.rr_idx = pd.read_csv(CACHE / "ruido_real.csv")

    def _ruido(self, tipo, codigo, n, rng):
        if tipo in ("ruido", "musica", "babble"):
            return datos.ruido_recorte(self.ruidos, tipo, n, rng)
        if tipo == "babble_es":      # 3 a 5 voces de OTROS participantes, al mismo nivel
            otros = self.todos.idx[self.todos.idx.codigo != codigo]
            voces = []
            for _ in range(int(rng.integers(3, 6))):
                f = otros.iloc[rng.integers(len(otros))]
                ini = int(rng.integers(f.ini, max(f.ini + 1, f.fin - n)))
                v = np.array(self.todos.audio[ini:min(f.fin, ini + n)], np.float32)
                v = np.resize(v, n) if len(v) < n else v
                voces.append(v / datos.rms(v))
            return sum(voces).astype(np.float32)
        otros = self.rr_idx[self.rr_idx.codigo != codigo]     # ruido real: nunca el de la misma sesión
        f = otros.iloc[rng.integers(len(otros))]
        ini = int(rng.integers(f.ini, f.fin - n))
        return np.array(self.rr[ini:ini + n], np.float32)

    def ejemplo(self, rng, voz, codigo, tipo, snr, nivel=None, rt60=0.0, canal="original"):
        n = int(C.SEG_S * C.FS)
        limpia = np.zeros(n, np.float32)
        if rng.random() > 0.1:
            v = voz.voz_recorte(int(rng.uniform(0.25, 1.0) * n), rng)
            ini = int(rng.integers(0, n - len(v) + 1))
            limpia[ini:ini + len(v)] = v / datos.rms(v) * 0.05
        else:
            v = None
        y = datos.etiquetas_desde_limpia(limpia, datos.piso_escalado(voz, v))   # verdad: etiqueta fina de la voz seca
        voz_m = limpia
        if rt60 > 0 and limpia.any():
            voz_m = fftconvolve(limpia, rir(rt60, rng))[:n].astype(np.float32)
        ruido = self._ruido(tipo, codigo, n, rng)
        if not limpia.any():
            ruido = ruido / datos.rms(ruido) * 0.05 * 10 ** (-snr / 20)
        m = datos.mezclar(voz_m, ruido, snr, y)
        if canal != "original":
            m = sosfilt(FILTROS[canal], m)
        m = m / datos.rms(m) * 10 ** ((rng.uniform(*C.NIVEL_DBFS) if nivel is None else nivel) / 20)
        pico = np.abs(m).max()
        if pico > 0.99:
            m = m / pico * 0.99
        return m.astype(np.float32), y


def rir(rt60, rng):
    """Respuesta al impulso sintética: trayectoria directa + cola de ruido con decaimiento exponencial
    (RT60 dado), con la energía de la cola igual a la directa (DRR 0 dB) y 2.5 ms de retardo."""
    n = int(1.5 * rt60 * C.FS)
    t = np.arange(n) / C.FS
    cola = rng.standard_normal(n) * np.exp(-6.91 * t / rt60)
    cola[: int(0.0025 * C.FS)] = 0
    cola /= np.sqrt(np.sum(cola ** 2))
    h = cola.copy()
    h[0] = 1.0
    return h.astype(np.float32)


FILTROS = {"pasa_altas_100": butter(2, 100, "highpass", fs=C.FS, output="sos"),
           "telefonica": butter(4, [300, 3400], "bandpass", fs=C.FS, output="sos")}


def construir_conjuntos():
    """Conjuntos fijos (semilla fija), guardados una vez y usados con todos los modelos."""
    g = Generador()
    codigos = sorted(datos.listar_sesiones())
    if RAPIDO:
        codigos = codigos[:4]
    planes = {
        "snr_tipo": [dict(tipo=t, snr=s) for s in SNR_TODAS for t in TIPOS for _ in range(4)],
        "nivel": [dict(tipo=TIPOS[i % 5], snr=5, nivel=l) for l in NIVELES for i in range(5)],
        "reverberacion": [dict(tipo=TIPOS[i % 5], snr=5, rt60=r) for r in RT60 for i in range(5)],
        "canal": [dict(tipo=TIPOS[i % 5], snr=5, canal=c) for c in CANALES for i in range(5)],
    }
    for nombre, plan in planes.items():
        if (CACHE / f"{nombre}_meta.csv").exists():
            continue
        n_total = len(plan) * len(codigos)
        X = np.lib.format.open_memmap(CACHE / f"{nombre}_X.npy", "w+", np.float32, (n_total, int(C.SEG_S * C.FS)))
        Y = np.zeros((n_total, int(C.SEG_S * C.FS) // C.HOP + 1), np.int8)
        meta, k = [], 0
        for j, codigo in enumerate(codigos):
            rng = np.random.default_rng([C.SEMILLA, 7, j, len(nombre)])
            voz = datos.FuentesPropias([codigo])
            for cond in plan:
                X[k], Y[k] = g.ejemplo(rng, voz, codigo, **cond)
                meta.append({"codigo": codigo, **cond}); k += 1
        X.flush(); del X
        np.save(CACHE / f"{nombre}_Y.npy", Y)
        pd.DataFrame(meta).to_csv(CACHE / f"{nombre}_meta.csv", index=False)
        print(f"Conjunto {nombre}: {n_total} ejemplos de {C.SEG_S:.0f} s")

# ---------------------------------------------------------------- entrenar

def entrenar_todo(device):
    MOD.mkdir(parents=True, exist_ok=True); RES.mkdir(parents=True, exist_ok=True)
    publica = [(partial(datos.FuentesPublicas, "entrenamiento"), 1.0)]
    for nombre, (clave, crear, tasa) in ARQ.items():
        for s in SEMILLAS:
            destino = ckpt(clave, s)
            if (RES / f"historia_{clave}_s{s}.csv").exists():   # el .pt se escribe a medio entrenamiento; la historia, al final
                continue
            print(f"== {nombre}, semilla {s}")
            h = entrenar(publica, PASOS, destino, device, tasa=tasa, crear=crear, semilla=s, estable=True)
            pd.DataFrame(h).to_csv(RES / f"historia_{clave}_s{s}.csv", index=False)
    _, banco = datos.particion_propia()
    for nombre, (clave, _, _) in ARQ.items():
        for s in SEMILLAS_AJUSTE:
            ajuste, val = particion_ajuste(s, banco)
            for modo in MODOS:
                destino = ckpt(clave, s, modo)
                if (RES / f"historia_{clave}_s{s}_ajuste_{modo}.csv").exists():
                    continue
                print(f"== Ajuste {nombre}, semilla {s}, etiqueta {modo}: {ajuste} (validación {val})")
                mixta = [(partial(datos.FuentesPublicas, "entrenamiento"), 0.5),
                         (partial(datos.FuentesPropias, ajuste, modo_etiqueta=modo), 0.5)]
                h = entrenar(mixta, PASOS_AJUSTE, destino, device, inicial=ckpt(clave, s), tasa=TASA_AJUSTE[clave],
                             crear=CLASE[clave], semilla=1000 + s, estable=True, n_val=15,
                             voz_val=datos.FuentesPropias(val, modo_etiqueta=modo))
                pd.DataFrame(h).to_csv(RES / f"historia_{clave}_s{s}_ajuste_{modo}.csv", index=False)
    (RES / "particiones.json").write_text(json.dumps(
        {"prueba": datos.particion_propia()[0],
         "ajustes": {s: particion_ajuste(s, banco) for s in SEMILLAS_AJUSTE}}, indent=1))

# ---------------------------------------------------------------- evaluar

def energia_relativa(x):
    """Puntaje de la referencia: energía del cuadro (dB) menos la del cuadro más fuerte de la señal."""
    e = datos.energia_cuadros(x)
    return e - e.max()


@torch.no_grad()
def puntajes(modelo, X, device, lote=96):
    """Probabilidad de habla por cuadro (o puntaje de energía si modelo es None)."""
    out = []
    for i in range(0, len(X), lote):
        x = np.array(X[i:i + lote], np.float32)
        if modelo is None:
            out.append(np.stack([energia_relativa(v) for v in x]))
        else:
            out.append(torch.sigmoid(modelo(torch.from_numpy(x).to(device))).cpu().numpy())
    return np.concatenate(out)


def _ba_auc(y, p, umbral):
    y, p = y.ravel(), p.ravel()
    ok = y >= 0
    y, p = y[ok], p[ok]
    if len(y) == 0 or y.min() == y.max():
        return np.nan, np.nan, len(y)
    return balanced_accuracy_score(y, p >= umbral), roc_auc_score(y, p), len(y)


def metricas_conjunto(nombre, P, umbral):
    Y = np.load(CACHE / f"{nombre}_Y.npy")
    meta = pd.read_csv(CACHE / f"{nombre}_meta.csv")
    cond = {"snr_tipo": ["snr", "tipo"], "nivel": ["nivel"], "reverberacion": ["rt60"], "canal": ["canal"]}[nombre]
    filas = []
    for claves, g in meta.groupby(["codigo"] + cond):
        ba, auc, n = _ba_auc(Y[g.index], P[g.index], umbral)
        filas.append({"conjunto": nombre, **dict(zip(["codigo"] + cond, claves)), "ba": ba, "auc": auc, "n": n})
    for claves, g in meta.groupby(cond):       # todos los participantes juntos
        claves = claves if isinstance(claves, tuple) else (claves,)
        ba, auc, n = _ba_auc(Y[g.index], P[g.index], umbral)
        filas.append({"conjunto": nombre, "codigo": "todos", **dict(zip(cond, claves)), "ba": ba, "auc": auc, "n": n})
    return filas


@torch.no_grad()
def metricas_sesiones(modelo, device, codigos, umbral):
    sesiones = datos.listar_sesiones()
    filas, trozo, seg = [], 30 * C.FS, C.FS // C.HOP
    for codigo in codigos:
        x = np.load(SES16 / f"{codigo}.npy")
        tramos = pd.read_csv(Path(sesiones[codigo]) / "frases.csv")
        p = []
        for i in range(0, len(x), trozo):
            t = x[i:i + trozo]
            if len(t) < C.N_FFT:
                continue
            q = puntajes(modelo, t[None, :], device)[0]
            p.append(q[: len(t) // C.HOP])
        p = np.concatenate(p)
        y = datos.etiquetas_sesion(len(p), tramos)
        ys, ps = [], []
        for i in range(0, len(p) - seg, seg):
            b = y[i:i + seg]
            if (b == b[0]).all() and b[0] >= 0:
                ys.append(b[0]); ps.append(np.percentile(p[i:i + seg], 90))
        ba, auc, n = _ba_auc(np.array(ys), np.array(ps), umbral)
        filas.append({"conjunto": "sesiones", "codigo": codigo, "ba": ba, "auc": auc, "n": n,
                      "habla_en_voz": float((p[y == 1] >= umbral).mean()),
                      "habla_en_sin_voz": float((p[y == 0] >= umbral).mean())})
    return filas


def evaluar_publico(modelo, device, umbral):
    X, Y, cond = conjunto_fijo(datos.FuentesPublicas("prueba"), "prueba", 3 if RAPIDO else 100, C.SEMILLA + 2)
    P = puntajes(modelo, X, device)
    filas = []
    for snr in C.SNR_EVALUACION:
        sel = np.array([c[0] == snr for c in cond])
        ba, auc, n = _ba_auc(Y[sel], P[sel], umbral)
        filas.append({"conjunto": "publico", "codigo": "todos", "snr": snr, "ba": ba, "auc": auc, "n": n})
    return filas


def evaluar_todo(device):
    (RES / "eval").mkdir(parents=True, exist_ok=True)
    codigos = sorted(datos.listar_sesiones())
    prueba = datos.particion_propia()[0]
    if RAPIDO:
        codigos, prueba = codigos[:4], prueba[:2]
    conjuntos = ["snr_tipo", "nivel", "reverberacion", "canal"]
    trabajos = [(ENERGIA, None, None, None, None)]
    for nombre, (clave, _, _) in ARQ.items():
        trabajos += [(nombre, clave, s, None, "base") for s in SEMILLAS]
        trabajos += [(nombre, clave, s, m, "ajuste") for s in SEMILLAS_AJUSTE for m in MODOS]
    for nombre, clave, s, modo, tipo in trabajos:
        archivo = RES / "eval" / (("energia" if clave is None else ckpt(clave, s, modo).stem) + ".csv")
        if archivo.exists():
            continue
        t0 = time.time()
        if clave is None:
            Xv, Yv, _ = conjunto_fijo(datos.FuentesPublicas("validacion"), "validacion", 40, C.SEMILLA + 1)
            umbral = mejor_umbral(Yv, puntajes(None, Xv, device))
            modelo = None
        else:
            umbral = 0.5
            modelo = CLASE[clave]().to(device)
            modelo.load_state_dict(torch.load(ckpt(clave, s, modo), map_location=device, weights_only=True))
            modelo.eval()
        filas = evaluar_publico(modelo, device, umbral)
        for c in conjuntos:
            X = np.load(CACHE / f"{c}_X.npy", mmap_mode="r")
            filas += metricas_conjunto(c, puntajes(modelo, X, device), umbral)
        filas += metricas_sesiones(modelo, device, prueba if tipo == "ajuste" else codigos, umbral)
        df = pd.DataFrame(filas)
        df["modelo"], df["semilla"], df["etiqueta"], df["fase"], df["umbral"] = nombre, 0 if s is None else s, modo, tipo or "base", umbral
        df.to_csv(archivo, index=False)
        print(f"  evaluado {archivo.stem} ({(time.time() - t0) / 60:.1f} min)")


def costo():
    """Tiempo de cómputo en CPU con 1 hilo (como referencia para la Raspberry Pi, que es más lenta)."""
    torch.set_num_threads(1)
    x = torch.randn(1, 10 * C.FS) * 0.01
    filas = []
    for nombre, (clave, _, _) in ARQ.items():
        m = CLASE[clave]().eval()
        with torch.no_grad():
            m(x)
            t0 = time.perf_counter()
            for _ in range(5):
                m(x)
        t = (time.perf_counter() - t0) / 5
        filas.append({"modelo": nombre, "parametros": parametros(m), "s_por_s_de_audio": t / 10,
                      "ms_por_cuadro_16ms": t / (10 * C.FS / C.HOP) * 1000})
    pd.DataFrame(filas).to_csv(RES / "costo_cpu.csv", index=False)
    print(pd.DataFrame(filas).round(4).to_string(index=False))

# ---------------------------------------------------------------- análisis

def cargar_eval():
    return pd.concat([pd.read_csv(f) for f in sorted((RES / "eval").glob("*.csv"))], ignore_index=True)


PRUEBAS = {   # nombre: (conjunto, filtro sobre las filas por participante)
    "Rango del protocolo (-5 a 10 dB), 5 ruidos": ("snr_tipo", lambda d: d.snr.between(-5, 10)),
    "Ruido (MUSAN)": ("snr_tipo", lambda d: d.snr.between(-5, 10) & (d.tipo == "ruido")),
    "Música (MUSAN)": ("snr_tipo", lambda d: d.snr.between(-5, 10) & (d.tipo == "musica")),
    "Voces en inglés (MUSAN)": ("snr_tipo", lambda d: d.snr.between(-5, 10) & (d.tipo == "babble")),
    "Voces en español (no visto)": ("snr_tipo", lambda d: d.snr.between(-5, 10) & (d.tipo == "babble_es")),
    "Ruido del lugar (no visto)": ("snr_tipo", lambda d: d.snr.between(-5, 10) & (d.tipo == "ruido_real")),
    "SNR muy baja (-15 y -10 dB)": ("snr_tipo", lambda d: d.snr <= -10),
    "SNR alta (15 y 20 dB)": ("snr_tipo", lambda d: d.snr >= 15),
    "Nivel fuera de entrenamiento (-70, -60, -10 dBFS)": ("nivel", lambda d: d.nivel.isin([-70, -60, -10])),
    "Reverberación (RT60 0.3 a 0.9 s)": ("reverberacion", lambda d: d.rt60 > 0),
    "Canal: pasa-altas 100 Hz": ("canal", lambda d: d.canal == "pasa_altas_100"),
    "Canal: banda telefónica": ("canal", lambda d: d.canal == "telefonica"),
    "Sesiones reales (segmentos de 1 s)": ("sesiones", lambda d: d.conjunto == "sesiones"),
}


def matriz(ev, modelo, prueba, metrica="ba", fase="base", etiqueta=None):
    """Valor por (semilla, participante): promedio de la métrica en las condiciones de la prueba."""
    conjunto, filtro = PRUEBAS[prueba]
    d = ev[(ev.modelo == modelo) & (ev.fase == fase) & (ev.conjunto == conjunto) & (ev.codigo != "todos")]
    if etiqueta is not None:
        d = d[d.etiqueta == etiqueta]
    d = d[filtro(d)]
    return d.groupby(["semilla", "codigo"])[metrica].mean().unstack()   # filas: semilla; columnas: participante


def bootstrap_dif(A, B, n=4000, semilla=0):
    """Diferencia media A - B con remuestreo jerárquico: semillas de cada modelo (independientes)
    y participantes (los mismos para ambos, pareados). Devuelve media, IC 95 % y P(dif <= 0)."""
    rng = np.random.default_rng(semilla)
    cod = A.columns.intersection(B.columns)
    a, b = A[cod].to_numpy(), B[cod].to_numpy()
    ia = rng.integers(0, a.shape[0], (n, a.shape[0]))
    ib = rng.integers(0, b.shape[0], (n, b.shape[0]))
    ip = rng.integers(0, len(cod), (n, len(cod)))
    ma = np.nanmean(a[ia], axis=1)                         # (n, participantes)
    mb = np.nanmean(b[ib], axis=1)
    dif = np.nanmean(np.take_along_axis(ma - mb, ip, axis=1), axis=1)
    real = np.nanmean(np.nanmean(a, 0) - np.nanmean(b, 0))
    return real, *np.percentile(dif, [2.5, 97.5]), float((dif <= 0).mean())


def comparar(ev, A, B):
    filas = []
    for prueba in PRUEBAS:
        MA, MB = matriz(ev, A, prueba), matriz(ev, B, prueba)
        if MA.empty or MB.empty:
            continue
        media, lo, hi, p0 = bootstrap_dif(MA, MB)
        pa, pb = MA.mean(0), MB.mean(0)
        cod = pa.index.intersection(pb.index)
        gana = int((pa[cod] > pb[cod]).sum())
        w = wilcoxon(pa[cod], pb[cod]).pvalue if (pa[cod] != pb[cod]).any() else np.nan
        sa, sb = MA.mean(1).to_numpy(), MB.mean(1).to_numpy()
        semillas = float((sa[:, None] > sb[None, :]).mean())
        filas.append({"prueba": prueba, "A": A, "B": B, "A_media": pa.mean(), "B_media": pb.mean(),
                      "dif": media, "ic_bajo": lo, "ic_alto": hi, "p_boot": p0, "wilcoxon_p": w,
                      "gana_participantes": f"{gana}/{len(cod)}", "gana_semillas": semillas,
                      "A_sd_semillas": sa.std(ddof=1), "B_sd_semillas": sb.std(ddof=1)})
    return pd.DataFrame(filas)


def _estilo(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#b0b0b0")
    ax.tick_params(colors=TEXTO2, labelsize=9)
    ax.grid(axis="y", color=REJILLA, lw=0.8)
    ax.set_axisbelow(True)


def _guardar(fig, nombre):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / nombre, dpi=150, facecolor="white")
    plt.close(fig)


def _curva(ax, ev, conjunto, x, filtro=None, metrica="ba", modelos=None):
    for modelo in modelos or list(ARQ) + [ENERGIA]:
        d = ev[(ev.modelo == modelo) & (ev.fase == "base") & (ev.conjunto == conjunto) & (ev.codigo == "todos")]
        if filtro is not None:
            d = d[filtro(d)]
        if d.empty:
            continue
        g = d.groupby(["semilla", x])[metrica].mean().unstack(0)   # x por semilla
        xs = g.index.to_numpy()
        ax.fill_between(xs, g.min(1), g.max(1), color=COLOR[modelo], alpha=0.18, lw=0)
        ax.plot(xs, g.mean(1), color=COLOR[modelo], lw=2, marker="o", ms=5, label=modelo,
                ls="--" if modelo == ENERGIA else "-")


def figuras(ev, comps):
    plt.rcParams.update({"font.size": 10, "axes.titlesize": 11, "axes.labelcolor": TEXTO, "text.color": TEXTO})
    # 1. SNR: media y rango de 5 semillas
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharex=True)
    for ax, met, tit in zip(axes, ("ba", "auc"), ("Exactitud balanceada (umbral fijo)", "AUC (sin umbral)")):
        ax.axvspan(-5, 10, color="#f2f2f2", lw=0)
        ax.text(2.5, 0.505, "rango del protocolo", ha="center", va="bottom", fontsize=8, color=TEXTO2)
        _curva(ax, ev, "snr_tipo", "snr", metrica=met)
        ax.set_title(tit, loc="left"); ax.set_xlabel("SNR de entrada (dB)"); ax.set_xticks(SNR_TODAS)
        ax.set_ylim(0.5, 1.0); _estilo(ax)
    axes[0].legend(frameon=False, loc="lower right", fontsize=9)
    fig.suptitle("Voz de los 28 participantes con 5 tipos de ruido. Línea: media de 5 semillas; banda: mínimo a máximo",
                 x=0.01, ha="left", fontsize=10, color=TEXTO2)
    fig.tight_layout(); _guardar(fig, "1_snr_semillas.png")

    # 2. Por tipo de ruido: un punto por semilla
    fig, ax = plt.subplots(figsize=(11, 4.4))
    modelos = list(ARQ) + [ENERGIA]
    for j, modelo in enumerate(modelos):
        for i, tipo in enumerate(TIPOS):
            d = ev[(ev.modelo == modelo) & (ev.fase == "base") & (ev.conjunto == "snr_tipo") & (ev.codigo == "todos")]
            d = d[d.snr.between(-5, 10) & (d.tipo == tipo)]
            v = d.groupby("semilla").ba.mean()
            xpos = i + (j - 1.5) * 0.18
            ax.scatter(np.full(len(v), xpos), v, s=22, color=COLOR[modelo], alpha=0.75, lw=0)
            ax.plot([xpos - 0.07, xpos + 0.07], [v.mean()] * 2, color=COLOR[modelo], lw=2.5,
                    label=modelo if i == 0 else None)
    ax.set_xticks(range(len(TIPOS)), [NOMBRE_TIPO[t] for t in TIPOS])
    ax.set_ylabel("Exactitud balanceada (-5 a 10 dB)"); ax.set_ylim(0.5, 1.0); _estilo(ax)
    ax.legend(frameon=False, ncol=4, loc="lower center", fontsize=9)
    ax.set_title("Por tipo de ruido. Punto: una semilla; raya: media", loc="left")
    fig.tight_layout(); _guardar(fig, "2_tipos_de_ruido.png")

    # 3. Estrés: nivel, reverberación, canal
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2), sharey=True)
    axes[0].axvspan(-55, -15, color="#f2f2f2", lw=0)
    axes[0].text(-35, 0.505, "nivel de entrenamiento", ha="center", va="bottom", fontsize=8, color=TEXTO2)
    _curva(axes[0], ev, "nivel", "nivel"); axes[0].set_xlabel("Nivel de la mezcla (dBFS)"); axes[0].set_xticks(NIVELES)
    _curva(axes[1], ev, "reverberacion", "rt60"); axes[1].set_xlabel("RT60 (s)"); axes[1].set_xticks(RT60)
    for j, modelo in enumerate(modelos):
        d = ev[(ev.modelo == modelo) & (ev.fase == "base") & (ev.conjunto == "canal") & (ev.codigo == "todos")]
        for i, canal in enumerate(CANALES):
            v = d[d.canal == canal].groupby("semilla").ba.mean()
            xpos = i + (j - 1.5) * 0.18
            axes[2].scatter(np.full(len(v), xpos), v, s=22, color=COLOR[modelo], alpha=0.75, lw=0)
            axes[2].plot([xpos - 0.07, xpos + 0.07], [v.mean()] * 2, color=COLOR[modelo], lw=2.5)
    axes[2].set_xticks(range(3), ["Original", "Pasa-altas\n100 Hz", "Banda\ntelefónica"])
    for ax, t in zip(axes, ("Nivel de entrada (SNR 5 dB)", "Reverberación (SNR 5 dB)", "Canal (SNR 5 dB)")):
        ax.set_title(t, loc="left"); ax.set_ylim(0.5, 1.0); _estilo(ax)
    axes[0].set_ylabel("Exactitud balanceada"); axes[1].legend(frameon=False, loc="lower center", ncol=2, fontsize=9)
    fig.tight_layout(); _guardar(fig, "3_estres.png")

    # 4. Por participante: GTCRN-GRU contra CRNN (media de semillas)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.8))
    for ax, prueba in zip(axes, ("Rango del protocolo (-5 a 10 dB), 5 ruidos", "Sesiones reales (segmentos de 1 s)")):
        base = matriz(ev, "CRNN", prueba).mean(0)
        todos = [base]
        for modelo in ("GTCRN-GRU cero", "GTCRN-GRU DNS3"):
            v = matriz(ev, modelo, prueba).mean(0)
            cod = base.index.intersection(v.index)
            ax.scatter(base[cod], v[cod], s=36, color=COLOR[modelo], alpha=0.85, lw=0,
                       label=f"{modelo}: mejor en {(v[cod] > base[cod]).sum()}/{len(cod)}")
            todos.append(v)
        lo = min(x.min() for x in todos) - 0.02
        ax.plot([lo, 1], [lo, 1], color="#9a9a9a", lw=1, ls=":")
        ax.set_xlim(lo, 1); ax.set_ylim(lo, 1)
        ax.set_xlabel("CRNN (exactitud balanceada)"); ax.set_ylabel("GTCRN-GRU (exactitud balanceada)")
        ax.set_title(prueba.replace(", 5 ruidos", ""), loc="left", fontsize=10)
        ax.legend(frameon=False, loc="lower right", fontsize=8.5); _estilo(ax); ax.grid(axis="x", color=REJILLA, lw=0.8)
    fig.suptitle("Cada punto es un participante (media de 5 semillas). Arriba de la diagonal: GTCRN-GRU es mejor",
                 x=0.01, ha="left", fontsize=10, color=TEXTO2)
    fig.tight_layout(); _guardar(fig, "4_por_participante.png")

    # 5. Diferencias con IC 95 % (bootstrap jerárquico)
    fig, ax = plt.subplots(figsize=(10, 7))
    pruebas = list(PRUEBAS)
    for k, modelo in enumerate(("GTCRN-GRU cero", "GTCRN-GRU DNS3")):
        c = comps[(comps.A == modelo) & (comps.B == "CRNN")].set_index("prueba").reindex(pruebas)
        ys = np.arange(len(pruebas)) + (k - 0.5) * 0.3
        ax.errorbar(c.dif, ys, xerr=[c.dif - c.ic_bajo, c.ic_alto - c.dif], fmt="o", ms=6, lw=2, capsize=0,
                    color=COLOR[modelo], label=f"{modelo} − CRNN")
    ax.axvline(0, color="#7a7a7a", lw=1)
    ax.set_yticks(range(len(pruebas)), pruebas); ax.invert_yaxis()
    ax.set_xlabel("Diferencia de exactitud balanceada (IC 95 %, bootstrap de semillas y participantes)")
    ax.set_title("A la derecha de 0: mejor que la CRNN. Un intervalo que no toca el 0 no es azar", loc="left", pad=30)
    _estilo(ax); ax.grid(axis="x", color=REJILLA, lw=0.8); ax.grid(axis="y", visible=False)
    ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, fontsize=9)
    fig.tight_layout(); _guardar(fig, "5_diferencias_ic95.png")

    # 6. Estabilidad del entrenamiento: validación de cada semilla
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8), sharey=True)
    for ax, (modelo, (clave, _, _)) in zip(axes, ARQ.items()):
        for s in SEMILLAS:
            f = RES / f"historia_{clave}_s{s}.csv"
            if f.exists():
                h = pd.read_csv(f)
                ax.plot(h.paso, h.exactitud_balanceada, color=COLOR[modelo], lw=1.5, alpha=0.8)
        ax.set_title(f"{modelo}: 5 semillas", loc="left"); ax.set_xlabel("Paso de entrenamiento")
        ax.set_ylim(0.6, 1.0); _estilo(ax)
    axes[0].set_ylabel("Exactitud balanceada (validación)")
    fig.tight_layout(); _guardar(fig, "6_estabilidad_entrenamiento.png")

    # 7. Ajuste con voz propia y calidad de etiqueta (participantes de prueba)
    prueba_cod = datos.particion_propia()[0]
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.6), sharey=False)
    for ax, (prueba, tit) in zip(axes, (("Rango del protocolo (-5 a 10 dB), 5 ruidos", "Voz propia con ruido (etiqueta fina)"),
                                        ("Sesiones reales (segmentos de 1 s)", "Sesiones reales (etiqueta gruesa)"))):
        etiquetas = ["base"] + MODOS
        for j, modelo in enumerate(ARQ):
            for i, et in enumerate(etiquetas):
                if et == "base":
                    M = matriz(ev, modelo, prueba)
                    M = M[[c for c in prueba_cod if c in M.columns]].loc[[s for s in SEMILLAS_AJUSTE if s in M.index]]
                else:
                    M = matriz(ev, modelo, prueba, fase="ajuste", etiqueta=et)
                if M.empty:
                    continue
                v = M.mean(1)
                xpos = i + (j - 1) * 0.22
                ax.scatter(np.full(len(v), xpos), v, s=24, color=COLOR[modelo], alpha=0.8, lw=0)
                ax.plot([xpos - 0.08, xpos + 0.08], [v.mean()] * 2, color=COLOR[modelo], lw=2.5,
                        label=modelo if i == 0 else None)
        ax.set_xticks(range(len(etiquetas)), ["Sin ajustar"] + [NOMBRE_MODO[m].replace(", ", ",\n").replace(" (", "\n(")
                                                                 for m in MODOS], fontsize=8.5)
        ax.set_title(tit, loc="left"); ax.set_ylabel("Exactitud balanceada"); _estilo(ax)
    axes[0].legend(frameon=False, loc="lower left", fontsize=9)
    fig.suptitle("Ajuste con 5 participantes propios según la calidad de la etiqueta. Punto: un subconjunto/semilla (3); "
                 "evaluado en los 8 participantes de prueba", x=0.01, ha="left", fontsize=10, color=TEXTO2)
    fig.tight_layout(); _guardar(fig, "7_ajuste_y_etiquetas.png")


def analizar():
    ev = cargar_eval()
    comps = pd.concat([comparar(ev, A, "CRNN") for A in ("GTCRN-GRU cero", "GTCRN-GRU DNS3")]
                      + [comparar(ev, "GTCRN-GRU DNS3", "GTCRN-GRU cero")]
                      + [comparar(ev, A, ENERGIA) for A in ARQ], ignore_index=True)
    comps.to_csv(RES / "comparaciones.csv", index=False)
    figuras(ev, comps)
    escribir_resumen(ev, comps)


def escribir_resumen(ev, comps):
    tabla = lambda d: "```\n" + d.to_string(index=False) + "\n```\n"
    p = ["# Estudio de robustez del clasificador (prototipo de viabilidad; no son resultados del TT)\n"]
    base = ev[(ev.fase == "base") & (ev.codigo == "todos")]
    t = (base[base.conjunto == "snr_tipo"].groupby(["modelo", "semilla", "snr"], dropna=False).ba.mean()
         .groupby(["modelo", "snr"]).agg(["mean", "std"]).round(3))
    t = t.assign(v=t["mean"].map("{:.3f}".format) + " ± " + t["std"].fillna(0).map("{:.3f}".format)).v.unstack()
    p += ["## Exactitud balanceada vs. SNR (media ± desviación entre 5 semillas; 28 participantes, 5 ruidos)\n",
          tabla(t.reset_index())]
    c = comps.copy()
    for k in ("A_media", "B_media", "dif", "ic_bajo", "ic_alto"):
        c[k] = c[k].round(3)
    c["p_boot"] = c.p_boot.round(4); c["wilcoxon_p"] = c.wilcoxon_p.map(lambda v: f"{v:.1e}")
    c["gana_semillas"] = c.gana_semillas.round(2)
    p += ["## Comparaciones (A - B). IC 95 % por bootstrap jerárquico; gana_semillas = fracción de las 25 parejas "
          "de semillas en que A supera a B\n",
          tabla(c[["prueba", "A", "B", "A_media", "B_media", "dif", "ic_bajo", "ic_alto", "p_boot", "wilcoxon_p",
                   "gana_participantes", "gana_semillas"]])]
    ses = ev[(ev.conjunto == "sesiones") & (ev.fase == "base")]
    t = ses.groupby("modelo")[["ba", "auc", "habla_en_voz", "habla_en_sin_voz"]].mean().round(3)
    p += ["## Sesiones reales (28 participantes, media de semillas)\n", tabla(t.reset_index())]
    aj = ev[(ev.fase == "ajuste") & ev.conjunto.isin(["snr_tipo", "sesiones"]) & (ev.codigo != "todos")]
    aj = aj[(aj.conjunto == "sesiones") | aj.snr.between(-5, 10)]
    t = aj.groupby(["conjunto", "modelo", "etiqueta", "semilla"]).ba.mean().groupby(["conjunto", "modelo", "etiqueta"]) \
        .agg(["mean", "min", "max"]).round(3)
    p += ["## Ajuste con 5 participantes por calidad de etiqueta (8 de prueba; media, mínimo y máximo de 3 subconjuntos)\n",
          tabla(t.reset_index())]
    if (RES / "costo_cpu.csv").exists():
        p += ["## Costo en CPU (1 hilo)\n", tabla(pd.read_csv(RES / "costo_cpu.csv").round(4))]
    (SAL / "resumen_robustez.md").write_text("\n".join(p), encoding="utf-8")
    print((SAL / "resumen_robustez.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paso", choices=["preparar", "entrenar", "evaluar", "costo", "analizar", "todo"])
    a = ap.parse_args()
    t0 = time.time()
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Dispositivo: {dev}")
    if a.paso in ("preparar", "todo"):
        preparar()
    if a.paso in ("entrenar", "todo"):
        entrenar_todo(dev)
    if a.paso in ("evaluar", "todo"):
        evaluar_todo(dev)
    if a.paso in ("costo", "todo"):
        costo()
    if a.paso in ("analizar", "todo"):
        analizar()
    print(f"Listo en {(time.time() - t0) / 60:.1f} min")

"""Evaluación de las pruebas 1 a 4.

PROTOTIPO DE VIABILIDAD: rama claude/viabilidad-clasificador, no se fusiona a main.
"""
import numpy as np
import pandas as pd
import torch

import config as C
import datos
from entrenar import conjunto_fijo, predecir
from metricas import metricas_binarias
from modelo import puntaje_gtcrn

TROZO_S = 30   # las sesiones largas se procesan en trozos de 30 s


@torch.no_grad()
def puntajes(modelo, X, device, tipo, lote=64):
    """Probabilidad (CRNN) o puntaje (GTCRN) por cuadro para un lote de señales de igual largo."""
    if tipo == "crnn":
        return predecir(modelo, X, device, lote)
    out = []
    for i in range(0, len(X), lote):
        out.append(puntaje_gtcrn(modelo, torch.from_numpy(X[i:i + lote]).to(device)).cpu().numpy())
    return np.concatenate(out)


def por_condicion(nombre, Y, P, cond, umbral):
    filas = []
    cond = np.array(cond, dtype=object)
    for snr in C.SNR_EVALUACION:
        for tipo in list(C.TIPOS_RUIDO) + ["todos"]:
            sel = np.array([c[0] == snr and (tipo == "todos" or c[1] == tipo) for c in cond])
            filas.append({"modelo": nombre, "snr_db": snr, "ruido": tipo,
                          **metricas_binarias(Y[sel], P[sel], umbral)})
    return filas


def evaluar_sintetico(modelos, device, voz, n=100, semilla=C.SEMILLA + 2, etiqueta=""):
    """Pruebas 1 y 2b: voz (pública o propia) con ruido de MUSAN (partición de prueba) por SNR y tipo."""
    X, Y, cond = conjunto_fijo(voz, "prueba", n, semilla)
    filas = []
    for nombre, (m, tipo, umbral) in modelos.items():
        filas += por_condicion(nombre, Y, puntajes(m, X, device, tipo), cond, umbral)
    df = pd.DataFrame(filas)
    df["datos"] = etiqueta
    return df


def umbral_gtcrn(m, device):
    from metricas import mejor_umbral
    X, Y, _ = conjunto_fijo(datos.FuentesPublicas("validacion"), "validacion", 20, C.SEMILLA + 1)
    return mejor_umbral(Y, puntajes(m, X, device, "gtcrn"))


@torch.no_grad()
def puntajes_sesion(m, tipo, x, device):
    n = TROZO_S * C.FS
    trozos = [x[i:i + n] for i in range(0, len(x), n)]
    out = []
    for t in trozos:
        if len(t) < C.N_FFT:
            continue
        p = puntajes(m, t[None, :].astype(np.float32), device, tipo)[0]
        out.append(p[: len(t) // C.HOP])       # sin el cuadro extra del final de cada trozo
    return np.concatenate(out)


def evaluar_sesiones(modelos, device, codigos):
    """Prueba 2a: sesiones reales completas con las etiquetas gruesas de frases.csv.
    Cuadro: fracción de cuadros marcados como habla dentro de tramos de voz y de tramos sin voz.
    Segmento de 1 s (totalmente dentro de un tramo): puntaje = percentil 90 de sus cuadros."""
    sesiones = datos.listar_sesiones()
    filas = []
    for codigo in codigos:
        x, tramos = datos.leer_sesion(sesiones[codigo])
        for nombre, (m, tipo, umbral) in modelos.items():
            p = puntajes_sesion(m, tipo, x, device)
            y = datos.etiquetas_sesion(len(p), tramos)
            seg = 1 * C.FS // C.HOP
            ys, ps = [], []
            for i in range(0, len(p) - seg, seg):
                bloque = y[i:i + seg]
                if (bloque == bloque[0]).all() and bloque[0] >= 0:
                    ys.append(bloque[0]); ps.append(np.percentile(p[i:i + seg], 90))
            ms = metricas_binarias(ys, ps, umbral)
            filas.append({
                "modelo": nombre, "codigo": codigo,
                "cuadros_habla_en_voz": float((p[y == 1] >= umbral).mean()),
                "cuadros_habla_en_sin_voz": float((p[y == 0] >= umbral).mean()),
                "seg_exactitud_balanceada": ms["exactitud_balanceada"], "seg_auc": ms["auc"],
                "seg_f1_habla": ms["f1_habla"], "seg_f1_ruido": ms["f1_ruido"],
                "seg_n": ms["n"], "seg_frac_habla": ms["frac_habla"],
            })
        print(f"  {codigo} listo")
    return pd.DataFrame(filas)

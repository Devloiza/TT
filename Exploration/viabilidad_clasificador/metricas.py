"""Métricas del clasificador (cuadro por cuadro o por segmento).

PROTOTIPO DE VIABILIDAD: rama claude/viabilidad-clasificador, no se fusiona a main.
"""
import numpy as np
from sklearn.metrics import balanced_accuracy_score, f1_score, roc_auc_score


def metricas_binarias(y, p, umbral=0.5):
    """y: 0/1 (se ignoran los -1); p: probabilidad o puntaje de habla."""
    y, p = np.asarray(y).ravel(), np.asarray(p).ravel()
    ok = y >= 0
    y, p = y[ok], p[ok]
    pred = (p >= umbral).astype(int)
    out = {
        "exactitud_balanceada": balanced_accuracy_score(y, pred),
        "f1_habla": f1_score(y, pred, pos_label=1, zero_division=0),
        "f1_ruido": f1_score(y, pred, pos_label=0, zero_division=0),
        "n": int(len(y)),
        "frac_habla": float(y.mean()),
    }
    out["auc"] = roc_auc_score(y, p) if 0 < y.mean() < 1 else float("nan")
    return out


def mejor_umbral(y, p):
    """Umbral que maximiza la exactitud balanceada (se elige con validación, nunca con prueba)."""
    y, p = np.asarray(y).ravel(), np.asarray(p).ravel()
    ok = y >= 0
    y, p = y[ok], p[ok]
    candidatos = np.quantile(p, np.linspace(0.01, 0.99, 99))
    return float(max(candidatos, key=lambda u: balanced_accuracy_score(y, (p >= u).astype(int))))

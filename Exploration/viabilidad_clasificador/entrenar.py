"""Entrenamiento de la CRNN con mezclas generadas al vuelo (prueba 1) y ajuste con voz propia (prueba 4).

PROTOTIPO DE VIABILIDAD: rama claude/viabilidad-clasificador, no se fusiona a main.
"""
import time

import numpy as np
import torch
from torch.utils.data import DataLoader, IterableDataset

import config as C
import datos
from metricas import metricas_binarias
from modelo import CRNN, parametros


class Mezclas(IterableDataset):
    """Ejemplos infinitos. fuentes_voz: lista de (fuente, peso) para mezclar voz pública y propia."""

    def __init__(self, fuentes_voz, particion_ruido="entrenamiento", semilla=None):
        self.fuentes_voz = fuentes_voz
        self.particion_ruido = particion_ruido
        self.semilla = semilla      # None: distinta en cada corrida; un número: corrida reproducible

    def __iter__(self):
        info = torch.utils.data.get_worker_info()
        extra = [int(time.time())] if self.semilla is None else []
        rng = np.random.default_rng([C.SEMILLA if self.semilla is None else self.semilla, info.id if info else 0] + extra)
        voces = [f() for f, _ in self.fuentes_voz]     # se crean dentro de cada proceso
        pesos = np.array([p for _, p in self.fuentes_voz], float)
        ruidos = datos.listar_ruido_publico(self.particion_ruido)
        while True:
            voz = voces[rng.choice(len(voces), p=pesos / pesos.sum())]
            x, y, _ = datos.generar_ejemplo(rng, voz, ruidos)
            yield torch.from_numpy(x), torch.from_numpy(y.astype(np.float32))


def conjunto_fijo(voz, particion_ruido, n_por_condicion, semilla):
    """Ejemplos fijos por SNR y tipo de ruido (para validar y evaluar siempre con lo mismo)."""
    rng = np.random.default_rng(semilla)
    ruidos = datos.listar_ruido_publico(particion_ruido)
    X, Y, cond = [], [], []
    for snr in C.SNR_EVALUACION:
        for tipo in C.TIPOS_RUIDO:
            for _ in range(n_por_condicion):
                x, y, _ = datos.generar_ejemplo(rng, voz, ruidos, snr_db=snr, tipo=tipo)
                X.append(x); Y.append(y); cond.append((snr, tipo))
    return np.stack(X), np.stack(Y), cond


@torch.no_grad()
def predecir(modelo, X, device, lote=128):
    modelo.eval()
    out = []
    for i in range(0, len(X), lote):
        out.append(torch.sigmoid(modelo(torch.from_numpy(X[i:i + lote]).to(device))).cpu().numpy())
    return np.concatenate(out)


def entrenar(fuentes_voz, pasos, destino, device, inicial=None, tasa=C.TASA_APRENDIZAJE, n_val=40, crear=CRNN,
             semilla=None, estable=False, voz_val=None):
    """estable=True (estudio de robustez): tasa de aprendizaje con decaimiento coseno y gradiente acotado.
    semilla fija la inicialización y el orden de las mezclas. voz_val: fuente de voz para validar
    (por defecto, LibriSpeech dev-clean)."""
    if semilla is not None:
        torch.manual_seed(semilla)
    modelo = crear().to(device)
    if inicial is not None:
        modelo.load_state_dict(torch.load(inicial, map_location=device, weights_only=True))
    print(f"{type(modelo).__name__}: {parametros(modelo):,} parámetros; {pasos} pasos en {device}")
    cargador = DataLoader(Mezclas(fuentes_voz, semilla=semilla), batch_size=C.LOTE, num_workers=C.TRABAJADORES,
                          persistent_workers=C.TRABAJADORES > 0)
    Xv, Yv, _ = conjunto_fijo(voz_val or datos.FuentesPublicas("validacion"), "validacion", n_val, C.SEMILLA + 1)
    opt = torch.optim.Adam(modelo.parameters(), lr=tasa)
    plan = torch.optim.lr_scheduler.CosineAnnealingLR(opt, pasos, eta_min=tasa * 0.05) if estable else None
    perdida = torch.nn.BCEWithLogitsLoss()
    mejor, historia, t0 = -1.0, [], time.time()
    for paso, (x, y) in enumerate(cargador, start=1):
        modelo.train()
        x, y = x.to(device), y.to(device)
        l = perdida(modelo(x), y)
        opt.zero_grad(); l.backward()
        if estable:
            torch.nn.utils.clip_grad_norm_(modelo.parameters(), 5.0)
        opt.step()
        if plan is not None:
            plan.step()
        if paso % C.PASOS_VALIDACION == 0 or paso == pasos:
            m = metricas_binarias(Yv.ravel(), predecir(modelo, Xv, device).ravel())
            historia.append({"paso": paso, "perdida": l.item(), **m})
            print(f"  paso {paso:5d}  pérdida {l.item():.3f}  val. exactitud balanceada {m['exactitud_balanceada']:.3f}"
                  f"  ({(time.time() - t0) / 60:.1f} min)")
            if m["exactitud_balanceada"] > mejor:
                mejor = m["exactitud_balanceada"]
                torch.save(modelo.state_dict(), destino)
        if paso >= pasos:
            break
    return historia

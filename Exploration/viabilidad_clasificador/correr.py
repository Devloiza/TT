"""Prototipo de viabilidad del clasificador habla/ruido (Obj. 4). Punto de entrada.

PROTOTIPO DE VIABILIDAD (CLAUDE.md): rama claude/viabilidad-clasificador, nunca se fusiona a main
y se borra al terminar. Sus cifras no son resultados del TT ni entran en la tesina.

Uso (con el venv tt-viab):
    python correr.py preparar     # revisa datos, extrae la voz propia a 16 kHz, baja los pesos de GTCRN
    python correr.py entrenar     # prueba 1: CRNN con LibriSpeech + MUSAN
    python correr.py evaluar      # pruebas 1, 2 y 3 (CRNN y GTCRN)
    python correr.py curva        # prueba 4: ajuste con 5, 10 y 20 participantes propios
    python correr.py todo         # todo lo anterior, en orden
Opcional: --rapido (pocos pasos y pocos ejemplos, para comprobar que todo corre).
"""
import argparse
import json
import time
from functools import partial

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import torch

import config as C
import datos
from entrenar import entrenar
from evaluar import evaluar_sesiones, evaluar_sintetico, umbral_gtcrn
from modelo import CRNN, cargar_gtcrn

MODELOS = C.SALIDA / "modelos"
RES = C.SALIDA / "resultados"
FIG = C.SALIDA / "figuras"
COLORES = {"CRNN pública": "#1f77b4", "GTCRN (máscara)": "#e9a23b"}


def dispositivo():
    d = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Dispositivo: {d}" + (f" ({torch.cuda.get_device_name(0)})" if d == "cuda" else ""))
    return torch.device(d)


def preparar(rapido):
    for p in (C.LIBRI / "train-clean-100", C.LIBRI / "dev-clean", C.LIBRI / "test-clean", C.MUSAN / "noise"):
        print(f"  {'ok ' if p.exists() else 'FALTA'} {p}")
    print(f"Sesiones propias en {C.BD_VOZ}: {len(datos.listar_sesiones())}")
    datos.preparar_voz_propia()
    cargar_gtcrn("cpu")
    print("Pesos de GTCRN listos")


def cargar_crnn(ruta, device):
    m = CRNN().to(device)
    m.load_state_dict(torch.load(ruta, map_location=device, weights_only=True))
    return m.eval()


def prueba_entrenar(rapido, device):
    MODELOS.mkdir(parents=True, exist_ok=True)
    pasos = 60 if rapido else C.PASOS
    historia = entrenar([(partial(datos.FuentesPublicas, "entrenamiento"), 1.0)], pasos,
                        MODELOS / "crnn_publico.pt", device, n_val=4 if rapido else 40)
    RES.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(historia).to_csv(RES / "historia_entrenamiento.csv", index=False)


def prueba_evaluar(rapido, device):
    RES.mkdir(parents=True, exist_ok=True)
    n = 3 if rapido else 100
    crnn = cargar_crnn(MODELOS / "crnn_publico.pt", device)
    gt = cargar_gtcrn(device)
    u = umbral_gtcrn(gt, device)
    print(f"Umbral de GTCRN (elegido con validación): {u:.1f} dB")
    modelos = {"CRNN pública": (crnn, "crnn", 0.5), "GTCRN (máscara)": (gt, "gtcrn", u)}
    prueba, banco = datos.particion_propia()

    print("Prueba 1: voz pública + ruido público")
    d1 = evaluar_sintetico(modelos, device, datos.FuentesPublicas("prueba"), n, etiqueta="publica")
    print("Prueba 2b: voz propia (participantes de prueba) + ruido público")
    d2 = evaluar_sintetico(modelos, device, datos.FuentesPropias(prueba), n, etiqueta="propia")
    pd.concat([d1, d2]).to_csv(RES / "sintetico.csv", index=False)

    print("Prueba 2a: sesiones completas, etiquetas de frases.csv")
    codigos = prueba[:2] if rapido else prueba + banco
    d3 = evaluar_sesiones(modelos, device, codigos)
    d3["grupo"] = d3["codigo"].map(lambda c: "prueba" if c in prueba else "banco")
    d3.to_csv(RES / "sesiones.csv", index=False)
    (RES / "umbral_gtcrn.json").write_text(json.dumps({"umbral_db": u}))
    figuras_evaluar(pd.concat([d1, d2]), d3)


def prueba_curva(rapido, device):
    prueba, banco = datos.particion_propia()
    filas = []
    ks = [2] if rapido else C.CURVA_K
    for k in [0] + ks:
        ruta = MODELOS / ("crnn_publico.pt" if k == 0 else f"crnn_ajuste_{k}.pt")
        if k > 0:
            elegidos = banco[:k]
            print(f"Ajuste con {k} participantes: {elegidos}")
            entrenar([(partial(datos.FuentesPublicas, "entrenamiento"), 0.5),
                      (partial(datos.FuentesPropias, elegidos), 0.5)],
                     30 if rapido else C.PASOS_AJUSTE, ruta, device,
                     inicial=MODELOS / "crnn_publico.pt", tasa=3e-4, n_val=4 if rapido else 40)
        m = cargar_crnn(ruta, device)
        modelos = {"CRNN": (m, "crnn", 0.5)}
        d = evaluar_sintetico(modelos, device, datos.FuentesPropias(prueba), 3 if rapido else 100, etiqueta="propia")
        s = evaluar_sesiones(modelos, device, prueba[:1] if rapido else prueba)
        for snr in C.SNR_EVALUACION:
            r = d[(d.snr_db == snr) & (d.ruido == "todos")].iloc[0]
            filas.append({"k": k, "snr_db": snr, "exactitud_balanceada": r.exactitud_balanceada, "f1_habla": r.f1_habla,
                          "sesiones_seg_exactitud_balanceada": s.seg_exactitud_balanceada.mean()})
    df = pd.DataFrame(filas)
    df.to_csv(RES / "curva.csv", index=False)
    figura_curva(df)


# ---------------------------------------------------------------- figuras

def _limpiar(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", color="#e0e0e0", lw=0.8)
    ax.set_axisbelow(True)


def figuras_evaluar(sint, ses):
    FIG.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    for ax, (datos_, titulo) in zip(axes, (("publica", "Voz pública (LibriSpeech)"), ("propia", "Voz propia (AT2020)"))):
        d = sint[(sint.datos == datos_) & (sint.ruido == "todos")]
        for modelo, g in d.groupby("modelo"):
            ax.plot(g.snr_db, g.exactitud_balanceada, marker="o", lw=2, color=COLORES.get(modelo), label=modelo)
        ax.set_title(titulo, fontsize=11)
        ax.set_xlabel("SNR de entrada (dB)")
        ax.set_xticks(C.SNR_EVALUACION)
        _limpiar(ax)
    axes[0].set_ylabel("Exactitud balanceada por cuadro")
    axes[0].set_ylim(0.5, 1.0)
    axes[1].legend(frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(FIG / "exactitud_vs_snr.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 4))
    d = sint[(sint.datos == "propia") & (sint.ruido != "todos")]
    tipos = list(C.TIPOS_RUIDO)
    ancho = 0.38
    for i, (modelo, g) in enumerate(d.groupby("modelo")):
        medias = g.groupby("ruido").exactitud_balanceada.mean().reindex(tipos)
        barras = ax.bar([j + (i - 0.5) * ancho for j in range(len(tipos))], medias, ancho * 0.95,
                        color=COLORES.get(modelo), label=modelo)
        ax.bar_label(barras, fmt="%.2f", fontsize=8)
    ax.set_xticks(range(len(tipos)), tipos)
    ax.set_ylabel("Exactitud balanceada (promedio de -5 a 10 dB)")
    ax.set_ylim(0.5, 1.0)
    ax.legend(frameon=False)
    _limpiar(ax)
    fig.tight_layout()
    fig.savefig(FIG / "por_tipo_de_ruido_voz_propia.png", dpi=150)
    plt.close(fig)


def figura_curva(df):
    FIG.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(6, 4))
    tonos = ["#9ecae1", "#6baed6", "#3182bd", "#08519c"]     # un solo tono: más oscuro = más SNR
    for (snr, g), color in zip(df.groupby("snr_db"), tonos):
        ax.plot(g.k, g.exactitud_balanceada, marker="o", lw=2, color=color, label=f"{snr} dB")
    ax.set_ylim(0.5, 1.0)
    ax.set_xlabel("Participantes propios usados para ajustar (0 = solo datos públicos)")
    ax.set_ylabel("Exactitud balanceada (voz propia de prueba)")
    ax.set_xticks(sorted(df.k.unique()))
    ax.legend(title="SNR", frameon=False)
    _limpiar(ax)
    fig.tight_layout()
    fig.savefig(FIG / "curva_participantes.png", dpi=150)
    plt.close(fig)


def escribir_resumen():
    """Tablas principales en un solo archivo de texto, con lo que ya exista."""
    partes = ["# Resumen del prototipo de viabilidad (no son resultados del TT)\n"]
    tabla = lambda df: "```\n" + df.round(3).to_string(index=False) + "\n```\n"
    if (RES / "sintetico.csv").exists():
        s = pd.read_csv(RES / "sintetico.csv")
        t = s[s.ruido == "todos"].pivot_table(index=["datos", "modelo"], columns="snr_db", values="exactitud_balanceada")
        partes += ["## Pruebas 1 y 2b: exactitud balanceada por cuadro vs. SNR (dB)\n", tabla(t.reset_index())]
        t = s[s.ruido != "todos"].pivot_table(index=["datos", "modelo"], columns="ruido", values="exactitud_balanceada")
        partes += ["## Por tipo de ruido (promedio de -5 a 10 dB)\n", tabla(t.reset_index())]
    if (RES / "sesiones.csv").exists():
        d = pd.read_csv(RES / "sesiones.csv")
        cols = ["cuadros_habla_en_voz", "cuadros_habla_en_sin_voz", "seg_exactitud_balanceada", "seg_auc"]
        partes += ["## Prueba 2a: sesiones completas (promedio por participante)\n",
                   tabla(d.groupby(["grupo", "modelo"])[cols].mean().reset_index())]
    if (RES / "curva.csv").exists():
        c = pd.read_csv(RES / "curva.csv")
        t = c.pivot_table(index="k", columns="snr_db", values="exactitud_balanceada")
        t["sesiones"] = c.groupby("k").sesiones_seg_exactitud_balanceada.first()
        partes += ["## Prueba 4: exactitud balanceada vs. participantes propios (k) y SNR; "
                   "'sesiones' = prueba 2a por segmento\n", tabla(t.reset_index())]
    (C.SALIDA / "resumen.md").write_text("\n".join(partes), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paso", choices=["preparar", "entrenar", "evaluar", "curva", "todo"])
    ap.add_argument("--rapido", action="store_true", help="pocos pasos y ejemplos, solo para comprobar que corre")
    a = ap.parse_args()
    t0 = time.time()
    if a.paso in ("preparar", "todo"):
        preparar(a.rapido)
    if a.paso != "preparar":
        dev = dispositivo()
        if a.paso in ("entrenar", "todo"):
            prueba_entrenar(a.rapido, dev)
        if a.paso in ("evaluar", "todo"):
            prueba_evaluar(a.rapido, dev)
        if a.paso in ("curva", "todo"):
            prueba_curva(a.rapido, dev)
        escribir_resumen()
    print(f"Listo en {(time.time() - t0) / 60:.1f} min. Salidas en {C.SALIDA}")

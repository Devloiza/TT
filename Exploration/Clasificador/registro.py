'''
Registro de corridas del clasificador: guarda las métricas por franja de SNR que calcula el autor, y las grafica.

Hecho por Claude con la especificación del autor (2026-12-26). Las métricas las calcula el autor en su evaluación
(matriz de confusión, exactitud balanceada, F1 por clase y curva de precisión contra exhaustividad con su área,
obj4 §4.6); este módulo solo las guarda, arma las tablas y dibuja. Las franjas son las de mezcla.FRANJAS (2.5 dB).

Cada corrida queda en SALIDAS/clasificador/corridas/<fecha_hora>_<nombre>/:
    config.json      fecha, commit (y si había cambios sin commit), clases, franjas, ruta del modelo y la
                     configuración que pase el autor (datos, partición, semilla, hiperparámetros...)
    metricas.csv     una fila por franja (y "total", si viene): n, exactitud balanceada, F1 y AP por clase y cualquier
                     otro número que se pase
    matrices.csv     matriz de confusión por franja, en formato largo (franja, real, predicha, cuenta)
    pr.npz           curvas de precisión contra exhaustividad por franja y clase
    metricas_por_snr.png, pr_por_snr.png, matrices.png
y SALIDAS/clasificador/corridas/resumen.csv se rehace con todas las corridas. Todo es provisional mientras el Obj. 3
no se cierre (CONTEXTO.md §3.2).

Uso (en la evaluación del autor):
    import registro, mezcla
    resultados = {i: {"n_mezclas": ..., "matriz": M, "exactitud_balanceada": ba, "f1": [f1_clase0, f1_clase1],
                      "pr": {"habla": {"precision": p, "exhaustividad": r, "ap": ap}}}
                  for i in range(len(mezcla.FRANJAS))}          # más "total": {...} con todas las franjas juntas
    carpeta = registro.guardar("primera", config, resultados, clases=["ruido", "habla"], ruta_modelo=...)
    print(registro.fila_metodologia(carpeta))                   # fila para la tabla de obj4 §6
'''
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                       # noqa: E402
import numpy as np                                    # noqa: E402
import pandas as pd                                   # noqa: E402

import mezcla                                         # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
CARPETA = RAIZ / "SALIDAS" / "clasificador" / "corridas"

# Colores fijos por clase, en el orden de `clases` (separación ΔE ≥ 17 bajo protanopía, deuteranopía y tritanopía);
# la exactitud balanceada, que no es de una clase, va en tinta. Las franjas, de claro (−5 dB) a oscuro (10 dB).
COLORES = ("#2a6f97", "#e9a23b", "#c2410c")
TINTA = "#333333"
GRIS = "0.9"
CLAVES = {"n_mezclas", "matriz", "exactitud_balanceada", "f1", "pr"}


def _commit() -> tuple:
    '''(hash corto, hay cambios sin commit) del repo, o ("", None) si git no responde.'''
    try:
        h = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ, capture_output=True, text=True,
                           check=True).stdout.strip()
        sucio = bool(subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=RAIZ,
                                    capture_output=True, text=True, check=True).stdout.strip())
        return h, sucio
    except (OSError, subprocess.CalledProcessError):
        return "", None


def _a_json(x):
    '''Para json.dump: numpy y rutas a tipos de Python.'''
    if isinstance(x, np.generic):
        return x.item()
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, Path):
        return str(x)
    raise TypeError(f"No se puede guardar en config.json: {type(x).__name__}")


def _nombre(clave) -> str:
    return "total" if clave == "total" else mezcla.nombre_franja(int(clave))


def _revisar(resultados:dict, clases:list):
    '''Errores de forma antes de escribir nada: así una corrida no queda a medias.'''
    if len(clases) > len(COLORES):
        raise ValueError(f"Hay colores para {len(COLORES)} clases; con más, agrupa o amplía COLORES")
    franjas = [k for k in resultados if k != "total"]
    if not franjas:
        raise ValueError("No hay resultados por franja")
    for k in franjas:
        if not (isinstance(k, (int, np.integer)) and 0 <= k < len(mezcla.FRANJAS)):
            raise ValueError(f"Franja {k!r}: usa el índice de mezcla.FRANJAS (0 a {len(mezcla.FRANJAS) - 1}) o 'total'")
    for k, r in resultados.items():
        if "matriz" in r and np.shape(r["matriz"]) != (len(clases), len(clases)):
            raise ValueError(f"{_nombre(k)}: la matriz debe ser {len(clases)}×{len(clases)} (filas = clase real)")
        if "f1" in r and len(r["f1"]) != len(clases):
            raise ValueError(f"{_nombre(k)}: f1 debe tener un valor por clase, en el orden de `clases`")
        for c, curva in r.get("pr", {}).items():
            if c not in clases:
                raise ValueError(f"{_nombre(k)}: la curva PR es de '{c}', que no está en `clases`")
            if len(curva["precision"]) != len(curva["exhaustividad"]):
                raise ValueError(f"{_nombre(k)}, {c}: precisión y exhaustividad deben tener el mismo largo")


def guardar(nombre:str, config:dict, resultados:dict, clases:list, ruta_modelo=None, graficar:bool = True,
            carpeta_base:Path = CARPETA) -> Path:
    '''
    Guarda una corrida y sus figuras, y rehace resumen.csv.

    Args:
        nombre (str): Nombre corto de la corrida (va en la carpeta).
        config (dict): Lo que define la corrida, para poder repetirla: datos, partición, etiquetas, modelo,
            hiperparámetros, semilla... Lo que tenga las claves "datos", "etiquetas" y "modelo" sale en la fila de §6.
        resultados (dict): {índice de franja (mezcla.FRANJAS) o "total": {...}}, cada uno con las claves que haya de:
            n_mezclas, matriz (clases × clases, filas = real, columnas = predicha), exactitud_balanceada,
            f1 (lista en el orden de clases), pr ({clase: {"precision", "exhaustividad", "ap"}}). Cualquier otro
            número se guarda como columna de metricas.csv.
        clases (list): Nombres de las clases, en el orden de la matriz y de f1.
        ruta_modelo (optional): Dónde quedó el modelo (Datos/modelos/ de la carpeta de datos).
        graficar (bool, optional): Si dibuja las tres figuras.
        carpeta_base (Path, optional): Dónde van las corridas (para pruebas).

    Returns:
        Path: Carpeta de la corrida.
    '''
    _revisar(resultados, clases)
    ahora = datetime.now()
    limpio = re.sub(r"[^\w-]+", "_", nombre).strip("_")             # letras (con acento), números, _ y -
    carpeta = Path(carpeta_base) / f"{ahora:%Y%m%d_%H%M%S}_{limpio}"
    carpeta.mkdir(parents=True, exist_ok=False)
    commit, sucio = _commit()
    meta = {"nombre": nombre, "fecha": ahora.isoformat(timespec="seconds"), "commit": commit,
            "cambios_sin_commit": sucio, "clases": list(clases),
            "franjas": {mezcla.nombre_franja(i): list(f) for i, f in enumerate(mezcla.FRANJAS)},
            "ruta_modelo": ruta_modelo, "config": config}
    (carpeta / "config.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2, default=_a_json),
                                         encoding="utf-8")

    orden = sorted((k for k in resultados if k != "total"), key=int) + (["total"] if "total" in resultados else [])
    filas, matrices, curvas = [], [], {}
    for k in orden:
        r = resultados[k]
        fila = {"franja": _nombre(k)}
        if "n_mezclas" in r:
            fila["n_mezclas"] = int(r["n_mezclas"])
        if "exactitud_balanceada" in r:
            fila["exactitud_balanceada"] = float(r["exactitud_balanceada"])
        for c, v in zip(clases, r.get("f1", [])):
            fila[f"f1_{c}"] = float(v)
        for c, curva in r.get("pr", {}).items():
            fila[f"ap_{c}"] = float(curva["ap"])
            curvas[f"{_nombre(k)}|{c}|precision"] = np.asarray(curva["precision"], np.float32)
            curvas[f"{_nombre(k)}|{c}|exhaustividad"] = np.asarray(curva["exhaustividad"], np.float32)
        fila.update({c: v for c, v in r.items() if c not in CLAVES and np.isscalar(v)})
        filas.append(fila)
        if "matriz" in r:
            m = np.asarray(r["matriz"])
            matrices += [{"franja": _nombre(k), "real": clases[a], "predicha": clases[b], "cuenta": m[a, b].item()}
                         for a in range(len(clases)) for b in range(len(clases))]
    tabla = pd.DataFrame(filas)
    tabla.to_csv(carpeta / "metricas.csv", index=False)
    if matrices:
        pd.DataFrame(matrices).to_csv(carpeta / "matrices.csv", index=False)
    if curvas:
        np.savez_compressed(carpeta / "pr.npz", **curvas)
    if graficar:
        graficar_corrida(carpeta)
    resumen(carpeta_base)
    return carpeta


def leer(carpeta:Path) -> dict:
    '''Lee una corrida guardada: config (dict), metricas y matrices (DataFrame) y pr (dict de arreglos).'''
    carpeta = Path(carpeta)
    meta = json.loads((carpeta / "config.json").read_text(encoding="utf-8"))
    m = carpeta / "matrices.csv"
    p = carpeta / "pr.npz"
    pr = {}
    if p.exists():
        with np.load(p) as z:
            pr = {k: z[k] for k in z.files}
    return {"config": meta, "metricas": pd.read_csv(carpeta / "metricas.csv"),
            "matrices": pd.read_csv(m) if m.exists() else None, "pr": pr}


def _centros(nombres) -> np.ndarray:
    '''Centro en dB de cada franja, por su nombre.'''
    por_nombre = {mezcla.nombre_franja(i): (a + b) / 2 for i, (a, b) in enumerate(mezcla.FRANJAS)}
    return np.array([por_nombre[n] for n in nombres])


def _ejes_snr(ax):
    ax.set_xticks([(a + b) / 2 for a, b in mezcla.FRANJAS])
    ax.set_xticklabels([mezcla.nombre_franja(i) for i in range(len(mezcla.FRANJAS))], fontsize=8)
    ax.set_xlabel("Franja de SNR (dB)")
    ax.grid(axis="y", color=GRIS)
    ax.spines[["top", "right"]].set_visible(False)


def _sello(fig, meta):
    sucio = " (con cambios sin commit)" if meta["cambios_sin_commit"] else ""
    fig.text(0.99, 0.01, f"Provisional · {meta['fecha'][:16].replace('T', ' ')} · commit {meta['commit']}{sucio}",
             ha="right", va="bottom", fontsize=7, color="0.45")


def graficar_corrida(carpeta:Path):
    '''Dibuja metricas_por_snr.png, pr_por_snr.png y matrices.png de una corrida (las que tengan datos).'''
    carpeta = Path(carpeta)
    d = leer(carpeta)
    meta, clases = d["config"], d["config"]["clases"]
    t = d["metricas"]
    pf = t[t["franja"] != "total"]
    x = _centros(pf["franja"])

    # 1. Métricas contra SNR: color = clase, trazo = métrica; exactitud balanceada en tinta
    series = []
    if "exactitud_balanceada" in pf:
        series.append(("Exactitud balanceada", pf["exactitud_balanceada"], TINTA, "-", "o"))
    for c, color in zip(clases, COLORES):
        if f"f1_{c}" in pf:
            series.append((f"F1 {c}", pf[f"f1_{c}"], color, "-", "o"))
        if f"ap_{c}" in pf:
            series.append((f"AP {c}", pf[f"ap_{c}"], color, "--", "s"))
    if series:
        fig, ax = plt.subplots(figsize=(8, 4.5))
        for nombre, y, color, trazo, marca in series:
            ax.plot(x, y, trazo, color=color, linewidth=2, marker=marca, markersize=6,
                    markeredgecolor="white", markeredgewidth=1.5, label=nombre)
        _ejes_snr(ax)
        ax.set_ylim(0, 1.02)
        ax.set_ylabel("Valor")
        ax.legend(frameon=False, fontsize=8, loc="lower right")
        ax.set_title(f"Métricas por franja de SNR · {meta['nombre']}", loc="left", fontsize=11)
        _sello(fig, meta)
        fig.tight_layout(rect=(0, 0.05, 1, 1))     # abajo, espacio para el sello
        fig.savefig(carpeta / "metricas_por_snr.png", dpi=200)
        plt.close(fig)

    # 2. Curvas PR por franja: un panel por clase, de claro (−5 dB) a oscuro (10 dB); "total" punteada
    con_pr = sorted({k.split("|")[1] for k in d["pr"]}, key=clases.index)
    if con_pr:
        fig, axs = plt.subplots(1, len(con_pr), figsize=(max(7.5, 5 * len(con_pr)), 5), squeeze=False)
        tonos = plt.get_cmap("Blues")(np.linspace(0.35, 1.0, len(mezcla.FRANJAS)))
        for ax, c in zip(axs[0], con_pr):
            for i in range(len(mezcla.FRANJAS)):
                n = mezcla.nombre_franja(i)
                if f"{n}|{c}|precision" in d["pr"]:
                    ap = t.loc[t["franja"] == n, f"ap_{c}"].iloc[0]
                    ax.plot(d["pr"][f"{n}|{c}|exhaustividad"], d["pr"][f"{n}|{c}|precision"], color=tonos[i],
                            linewidth=2, label=f"{n} dB · AP {ap:.3f}")
            if f"total|{c}|precision" in d["pr"]:
                ap = t.loc[t["franja"] == "total", f"ap_{c}"].iloc[0]
                ax.plot(d["pr"][f"total|{c}|exhaustividad"], d["pr"][f"total|{c}|precision"], ":", color=TINTA,
                        linewidth=2, label=f"Total · AP {ap:.3f}")
            ax.set_xlim(0, 1)
            ax.set_ylim(0, 1.02)
            ax.set_xlabel("Exhaustividad")
            ax.set_ylabel("Precisión")
            ax.grid(color=GRIS)
            ax.spines[["top", "right"]].set_visible(False)
            ax.set_title(f"Clase positiva: {c}", loc="left", fontsize=10)
            ax.legend(frameon=False, fontsize=7, loc="lower left")
        fig.suptitle(f"Precisión contra exhaustividad por franja de SNR · {meta['nombre']}", x=0.01, ha="left",
                     fontsize=11)
        _sello(fig, meta)
        fig.tight_layout(rect=(0, 0.05, 1, 1))     # abajo, espacio para el sello
        fig.savefig(carpeta / "pr_por_snr.png", dpi=200)
        plt.close(fig)

    # 3. Matrices de confusión por franja, normalizadas por fila (clase real), con el porcentaje y la cuenta
    m = d["matrices"]
    if m is not None and len(m):
        nombres = list(dict.fromkeys(m["franja"]))
        k = len(clases)
        fig, axs = plt.subplots(1, len(nombres), figsize=(2.3 * len(nombres) + 0.6, 2.9 + 0.35 * k), squeeze=False)
        for ax, n in zip(axs[0], nombres):
            sub = m[m["franja"] == n]
            M = (sub.pivot(index="real", columns="predicha", values="cuenta")
                 .reindex(index=clases, columns=clases).to_numpy(np.float64))
            P = M / np.maximum(M.sum(axis=1, keepdims=True), 1)
            ax.imshow(P, cmap="Blues", vmin=0, vmax=1)
            for a in range(k):
                for b in range(k):
                    ax.text(b, a, f"{100 * P[a, b]:.1f} %\n{int(M[a, b]):,}", ha="center", va="center", fontsize=7,
                            color="white" if P[a, b] > 0.6 else TINTA)
            ax.set_xticks(range(k))
            ax.set_xticklabels(clases, fontsize=7)
            ax.set_yticks(range(k))
            ax.set_yticklabels(clases if ax is axs[0][0] else [], fontsize=7)
            ax.set_title(n if n == "total" else f"{n} dB", fontsize=8)
            ax.set_xlabel("Predicha", fontsize=7)
            if ax is axs[0][0]:
                ax.set_ylabel("Real", fontsize=7)
        fig.suptitle(f"Matrices de confusión por franja de SNR (por fila) · {meta['nombre']}", x=0.01, ha="left",
                     fontsize=10)
        _sello(fig, meta)
        fig.tight_layout(rect=(0, 0.05, 1, 1))     # abajo, espacio para el sello
        fig.savefig(carpeta / "matrices.png", dpi=200)
        plt.close(fig)


def corridas(carpeta_base:Path = CARPETA) -> list:
    '''Carpetas de las corridas guardadas, de la más vieja a la más nueva.'''
    base = Path(carpeta_base)
    return sorted(p for p in base.glob("*") if (p / "config.json").exists() and (p / "metricas.csv").exists()) \
        if base.exists() else []


def resumen(carpeta_base:Path = CARPETA) -> pd.DataFrame:
    '''Rehace resumen.csv: una fila por corrida, con sus métricas totales y la exactitud balanceada por franja.'''
    filas = []
    for c in corridas(carpeta_base):
        d = leer(c)
        meta, t = d["config"], d["metricas"]
        fila = {"corrida": c.name, "nombre": meta["nombre"], "fecha": meta["fecha"], "commit": meta["commit"],
                "cambios_sin_commit": meta["cambios_sin_commit"]}
        total = t[t["franja"] == "total"]
        if len(total):
            fila.update({f"total_{k}": v for k, v in total.iloc[0].items() if k != "franja"})
        if "exactitud_balanceada" in t:
            fila.update({f"ba_{n}": v for n, v in zip(t["franja"], t["exactitud_balanceada"]) if n != "total"})
        filas.append(fila)
    tabla = pd.DataFrame(filas)
    if filas:
        tabla.to_csv(Path(carpeta_base) / "resumen.csv", index=False)
    return tabla


def comparar(carpetas:list, metrica:str = "exactitud_balanceada", archivo:str = None,
             carpeta_base:Path = CARPETA) -> Path:
    '''
    Una métrica contra la SNR para varias corridas (hasta cuatro), en comparacion_<métrica>.png de carpeta_base.

    Args:
        carpetas (list): Carpetas (o nombres de carpeta) de las corridas a comparar.
        metrica (str, optional): Columna de metricas.csv, p. ej. "exactitud_balanceada", "f1_habla" o "ap_habla".
    '''
    colores = (*COLORES, TINTA)
    if not 1 <= len(carpetas) <= len(colores):
        raise ValueError(f"Se comparan de 1 a {len(colores)} corridas a la vez")
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for c, color in zip(carpetas, colores):
        c = Path(c) if Path(c).is_absolute() else Path(carpeta_base) / c
        d = leer(c)
        t = d["metricas"]
        if metrica not in t:
            raise ValueError(f"{c.name} no tiene la métrica '{metrica}'")
        pf = t[t["franja"] != "total"]
        ax.plot(_centros(pf["franja"]), pf[metrica], color=color, linewidth=2, marker="o", markersize=6,
                markeredgecolor="white", markeredgewidth=1.5, label=f"{d['config']['nombre']} ({c.name[:15]})")
    _ejes_snr(ax)
    ax.set_ylim(0, 1.02)
    ax.set_ylabel(metrica.replace("_", " ").capitalize())
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.set_title(f"{metrica.replace('_', ' ').capitalize()} por franja de SNR · comparación (provisional)",
                 loc="left", fontsize=11)
    fig.tight_layout()
    salida = Path(carpeta_base) / (archivo or f"comparacion_{metrica}.png")
    fig.savefig(salida, dpi=200)
    plt.close(fig)
    return salida


def fila_metodologia(carpeta:Path) -> str:
    '''Fila en Markdown para la tabla de corridas de obj4 §6, con las métricas de "total" (o la media por franja).'''
    d = leer(carpeta)
    meta, cfg, t = d["config"], d["config"]["config"], d["metricas"]
    total = t[t["franja"] == "total"]
    r = total.iloc[0] if len(total) else t.drop(columns="franja").mean(numeric_only=True)
    partes = []
    if "exactitud_balanceada" in r:
        partes.append(f"exactitud balanceada {r['exactitud_balanceada']:.3f}")
    partes += [f"F1 {c} {r[f'f1_{c}']:.3f}" for c in meta["clases"] if f"f1_{c}" in r]
    partes += [f"AP {c} {r[f'ap_{c}']:.3f}" for c in meta["clases"] if f"ap_{c}" in r]
    origen = "total" if len(total) else "media de las franjas"
    celda = lambda k: str(cfg.get(k, "")).replace("|", "/")      # noqa: E731
    return (f"| {meta['fecha'][:10]} | {celda('datos')} | {celda('etiquetas')} | {celda('modelo')} | "
            f"{'; '.join(partes)} ({origen}) | Provisional; `SALIDAS/clasificador/corridas/{Path(carpeta).name}`, "
            f"commit `{meta['commit']}` |")


if __name__ == "__main__":
    # Sin argumentos: rehace resumen.csv y muestra la fila de §6 de cada corrida
    tabla = resumen()
    if tabla.empty:
        sys.exit(f"Todavía no hay corridas en {CARPETA}")
    print(tabla.to_string(index=False))
    for c in corridas():
        print(fila_metodologia(c))

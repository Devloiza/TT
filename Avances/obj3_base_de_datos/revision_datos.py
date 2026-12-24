"""Datos de la validación de pedazos de una sesión de voz (Obj. 3, §4.4, §4.9 y §4.11): lectura, cambios y guardado.

Hecho por Claude con la especificación del autor (2026-12-18; pasado a la validación de pedazos el 2026-12-23). No
tiene interfaz: lo usa revisor_sesiones.py, y se puede probar sin pantalla.

Cada sesión tiene su carpeta en revisiones/<carpeta de la sesión>/ (versionada; solo etiquetas y tiempos, en segundos
del audio.wav original):
  cortes.csv    los pedazos que propuso cortes.py. Quien revisa llena `clase` (voz_participante, voz_otra, ruido o
                descartar; vacía = sin validar) y `contaminado`, y puede ajustar los límites, partir un pedazo o unirlo
                con el siguiente (`ajustado` = 1). Cada fila lleva quién la cambió por última vez y cuándo
                (`autor`, `fecha`); vacías si nadie la ha tocado.
  estado.json   estado de la sesión (sin_revisar, en_revision, revisada, aprobada) con su historial, y con qué corte y
                normalización se escuchó. El estado del esquema anterior (niveles A, B y C) queda en
                `historial_anterior`.
Los archivos del esquema anterior (tramos.csv, eventos.csv, clases.csv, avisos.csv; solo P01 y P28) no se tocan.
"""
import datetime
import json
import os
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

CARPETA_REVISIONES = Path(__file__).resolve().parent / "revisiones"
ARCHIVO_CONFIG = CARPETA_REVISIONES / "config.json"

CLASES = ("voz_participante", "voz_otra", "ruido", "descartar")    # teclas 1 a 4, en este orden
ESTADOS_SESION = ("sin_revisar", "en_revision", "revisada", "aprobada")
COLUMNAS = ["pieza", "inicio_s", "fin_s", "duracion_s", "tipo", "fila_frases", "estilo", "clase_propuesta", "clase",
            "contaminado", "revisar", "nota", "ajustado", "autor", "fecha"]
MINIMO_S = 0.05      # ningún pedazo queda más corto que esto al ajustar o partir
TOCA_S = 1e-3        # dos pedazos con menos de esto entre ellos comparten el borde
VERSION = 3          # 2 era el esquema de niveles A, B y C

CONFIG_INICIAL = {"corte_hz": 80, "normalizacion": "sesion", "nivel_objetivo_dbfs": -26.0,
                  "nota": "corte_hz y nivel_objetivo_dbfs son provisionales hasta que el autor los decida (§4.4)"}


def ahora():
    return datetime.datetime.now().isoformat(timespec="seconds")


def leer_config():
    if ARCHIVO_CONFIG.exists():
        return {**CONFIG_INICIAL, **json.loads(ARCHIVO_CONFIG.read_text(encoding="utf-8"))}
    return dict(CONFIG_INICIAL)


def guardar_config(config):
    _escribir_texto(ARCHIVO_CONFIG, json.dumps(config, ensure_ascii=False, indent=2) + "\n")


def _escribir_texto(ruta, texto):
    """Escribe en un archivo temporal y lo reemplaza: un corte a medias no deja el archivo dañado."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(ruta.suffix + ".tmp")
    tmp.write_text(texto, encoding="utf-8", newline="")
    os.replace(tmp, ruta)


def leer_cortes(carpeta_rev):
    """cortes.csv con sus tipos, y con las columnas de la validación aunque cortes.py no las haya escrito."""
    c = pd.read_csv(Path(carpeta_rev) / "cortes.csv", keep_default_na=False,
                    dtype={"pieza": str, "tipo": str, "estilo": str, "clase_propuesta": str, "clase": str,
                           "nota": str})
    for col, valor in (("ajustado", 0), ("autor", ""), ("fecha", "")):
        if col not in c:
            c[col] = valor
    c["autor"] = c.autor.astype(str)
    c["fecha"] = c.fecha.astype(str)
    for col in ("fila_frases", "contaminado", "revisar", "ajustado"):
        c[col] = pd.to_numeric(c[col], errors="coerce").fillna(0).astype(int)
    for col in ("inicio_s", "fin_s", "duracion_s"):
        c[col] = c[col].astype(float)
    return c[COLUMNAS].sort_values("inicio_s", kind="stable").reset_index(drop=True)


@dataclass
class Validacion:
    sesion: str                 # nombre de la carpeta de la sesión
    pedazos: pd.DataFrame       # cortes.csv
    estado: dict = field(default_factory=dict)

    @classmethod
    def abrir(cls, carpeta_sesion):
        """La validación de la sesión. Sin cortes.csv no hay nada que validar: hay que correr cortes.py antes."""
        nombre = Path(carpeta_sesion).name
        carpeta = CARPETA_REVISIONES / nombre
        if not (carpeta / "cortes.csv").exists():
            raise FileNotFoundError(f"{nombre} no tiene revisiones/{nombre}/cortes.csv: corre cortes.py antes.")
        estado = {"sesion": nombre, "estado": "sin_revisar", "historial": [], "corte_hz": None,
                  "normalizacion": None}
        if (carpeta / "estado.json").exists():
            guardado = json.loads((carpeta / "estado.json").read_text(encoding="utf-8"))
            if guardado.get("version", 0) >= VERSION:
                estado = guardado
            else:            # esquema anterior: su historial se conserva aparte y la validación empieza de cero
                estado["historial_anterior"] = guardado
        estado["version"] = VERSION
        return cls(nombre, leer_cortes(carpeta), estado)

    # ------------------------------------------------------------- consultas
    def clase_vigente(self, i):
        """La clase validada, o la propuesta si todavía no se valida."""
        p = self.pedazos.loc[i]
        return p.clase or p.clase_propuesta

    def validados(self):
        return self.pedazos.clase != ""

    def avance(self):
        return float(self.validados().mean()) if len(self.pedazos) else 0.0

    def pedazo_en(self, t):
        p = self.pedazos
        dentro = p.index[(p.inicio_s <= t) & (p.fin_s > t)]
        return int(dentro[0]) if len(dentro) else None

    def siguiente_pendiente(self, i):
        """El primer pedazo sin validar después de i; si no hay, el primero sin validar desde el principio."""
        pendientes = self.pedazos.index[~self.validados()]
        despues = pendientes[pendientes > (-1 if i is None else i)]
        if len(despues):
            return int(despues[0])
        return int(pendientes[0]) if len(pendientes) else None

    # ------------------------------------------------------------- cambios
    def _firmar(self, i, autor):
        self.pedazos.at[i, "autor"] = autor
        self.pedazos.at[i, "fecha"] = ahora()

    def validar(self, i, autor, clase=None):
        """Visto bueno del pedazo i con la clase dada, o con la vigente (la propuesta si no se había cambiado)."""
        clase = clase or self.clase_vigente(i)
        if clase not in CLASES:
            raise ValueError(clase)
        self.pedazos.at[i, "clase"] = clase
        self._firmar(i, autor)

    def alternar_contaminado(self, i, autor):
        self.pedazos.at[i, "contaminado"] = 1 - int(self.pedazos.at[i, "contaminado"])
        if self.pedazos.at[i, "clase"] == "":     # marcar contaminado también es validarlo
            self.pedazos.at[i, "clase"] = self.clase_vigente(i)
        self._firmar(i, autor)

    def poner_nota(self, i, nota, autor):
        self.pedazos.at[i, "nota"] = nota
        self._firmar(i, autor)

    def ajustar(self, i, inicio, fin, autor):
        """Nuevos límites del pedazo i. Si un vecino compartía el borde, el borde se mueve en los dos; si no, el
        pedazo no se encima con él. Devuelve los límites que quedaron."""
        p = self.pedazos
        inicio, fin = sorted((float(inicio), float(fin)))
        viejo_ini, viejo_fin = p.at[i, "inicio_s"], p.at[i, "fin_s"]
        if i > 0:
            a = i - 1
            if abs(p.at[a, "fin_s"] - viejo_ini) < TOCA_S:
                inicio = max(inicio, p.at[a, "inicio_s"] + MINIMO_S)
            else:
                inicio = max(inicio, p.at[a, "fin_s"])
        if i + 1 < len(p):
            b = i + 1
            if abs(p.at[b, "inicio_s"] - viejo_fin) < TOCA_S:
                fin = min(fin, p.at[b, "fin_s"] - MINIMO_S)
            else:
                fin = min(fin, p.at[b, "inicio_s"])
        if fin - inicio < MINIMO_S:
            return viejo_ini, viejo_fin
        inicio, fin = round(inicio, 3), round(fin, 3)
        if i > 0 and abs(p.at[i - 1, "fin_s"] - viejo_ini) < TOCA_S and inicio != viejo_ini:
            self._poner_limites(i - 1, p.at[i - 1, "inicio_s"], inicio, autor)
        if i + 1 < len(p) and abs(p.at[i + 1, "inicio_s"] - viejo_fin) < TOCA_S and fin != viejo_fin:
            self._poner_limites(i + 1, fin, p.at[i + 1, "fin_s"], autor)
        self._poner_limites(i, inicio, fin, autor)
        return inicio, fin

    def _poner_limites(self, i, inicio, fin, autor):
        p = self.pedazos
        p.at[i, "inicio_s"], p.at[i, "fin_s"] = round(float(inicio), 3), round(float(fin), 3)
        p.at[i, "duracion_s"] = round(p.at[i, "fin_s"] - p.at[i, "inicio_s"], 3)
        p.at[i, "ajustado"] = 1
        self._firmar(i, autor)

    def partir(self, i, t, autor):
        """Parte el pedazo i en t. Las dos mitades quedan sin validar, con la clase propuesta del original; la
        segunda se llama como el original con una letra (0012 -> 0012b). Devuelve el índice de la segunda o None."""
        p = self.pedazos
        t = round(float(t), 3)
        if not (p.at[i, "inicio_s"] + MINIMO_S <= t <= p.at[i, "fin_s"] - MINIMO_S):
            return None
        segunda = p.loc[i].copy()
        nombres = set(p.pieza)
        base = p.at[i, "pieza"].rstrip("bcdefghijklmnopqrstuvwxyz")
        letra = next(c for c in "bcdefghijklmnopqrstuvwxyz" if base + c not in nombres)
        segunda["pieza"] = base + letra
        segunda["inicio_s"] = t
        segunda["duracion_s"] = round(segunda.fin_s - t, 3)
        nota = "; ".join(x for x in (p.at[i, "nota"], "partido a mano") if x)
        segunda["nota"] = nota
        segunda["clase"], segunda["ajustado"] = "", 1
        segunda["autor"], segunda["fecha"] = autor, ahora()
        p.at[i, "fin_s"], p.at[i, "duracion_s"] = t, round(t - p.at[i, "inicio_s"], 3)
        p.at[i, "nota"], p.at[i, "clase"], p.at[i, "ajustado"] = nota, "", 1
        self._firmar(i, autor)
        self.pedazos = pd.concat([p.iloc[:i + 1], segunda.to_frame().T, p.iloc[i + 1:]], ignore_index=True)
        self.pedazos = self.pedazos.astype(p.dtypes.to_dict())
        return i + 1

    def unir_con_siguiente(self, i, autor):
        """Une el pedazo i con el siguiente si son del mismo tramo y comparten el borde. Queda sin validar."""
        p = self.pedazos
        if i + 1 >= len(p):
            return "no hay pedazo siguiente"
        if p.at[i, "fila_frases"] != p.at[i + 1, "fila_frases"]:
            return "el siguiente pedazo es de otro tramo de frases.csv"
        if abs(p.at[i + 1, "inicio_s"] - p.at[i, "fin_s"]) >= TOCA_S:
            return "hay un hueco entre los dos pedazos"
        p.at[i, "fin_s"] = p.at[i + 1, "fin_s"]
        p.at[i, "duracion_s"] = round(p.at[i, "fin_s"] - p.at[i, "inicio_s"], 3)
        p.at[i, "revisar"] = max(p.at[i, "revisar"], p.at[i + 1, "revisar"])
        p.at[i, "nota"] = "; ".join(x for x in (p.at[i, "nota"], f"unido con {p.at[i + 1, 'pieza']}") if x)
        p.at[i, "clase"], p.at[i, "ajustado"] = "", 1
        self._firmar(i, autor)
        self.pedazos = p.drop(index=i + 1).reset_index(drop=True)
        return None

    def cambiar_estado(self, nuevo, quien):
        if nuevo not in ESTADOS_SESION:
            raise ValueError(nuevo)
        if self.estado.get("estado") != nuevo:
            self.estado["estado"] = nuevo
            self.estado.setdefault("historial", []).append({"estado": nuevo, "quien": quien, "fecha": ahora()})

    # ------------------------------------------------------------- guardar
    def guardar(self, corte_hz=None, normalizacion=None):
        carpeta = CARPETA_REVISIONES / self.sesion
        if corte_hz is not None:
            self.estado["corte_hz"] = corte_hz
        if normalizacion is not None:
            self.estado["normalizacion"] = normalizacion
        self.estado["version"] = VERSION
        _escribir_texto(carpeta / "estado.json", json.dumps(self.estado, ensure_ascii=False, indent=2) + "\n")
        _escribir_texto(carpeta / "cortes.csv", self.pedazos[COLUMNAS].to_csv(index=False, lineterminator="\n"))

    def copia(self):
        """Copia independiente, para deshacer."""
        return Validacion(self.sesion, self.pedazos.copy(), json.loads(json.dumps(self.estado)))


def estado_de(carpeta_sesion):
    """Estado guardado de la validación de una sesión, sin abrir su audio (el del esquema anterior no cuenta)."""
    archivo = CARPETA_REVISIONES / Path(carpeta_sesion).name / "estado.json"
    if not archivo.exists():
        return "sin_revisar"
    estado = json.loads(archivo.read_text(encoding="utf-8"))
    return estado.get("estado", "sin_revisar") if estado.get("version", 0) >= VERSION else "sin_revisar"

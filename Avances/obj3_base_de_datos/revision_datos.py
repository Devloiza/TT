"""Datos de la revisión de una sesión de voz (Obj. 3, §4.4 y §4.9): lectura, guardado y clases por duración.

Hecho por Claude con la especificación del autor (2026-12-18). No tiene interfaz: lo usa revisor_sesiones.py, y se
puede probar sin pantalla.

Cada sesión revisada tiene su carpeta en revisiones/<carpeta de la sesión>/ (versionada; solo etiquetas y tiempos, en
segundos del audio.wav original):
  estado.json   estado de la sesión (sin_revisar, en_revision, revisada, aprobada) con su historial, y con qué corte y
                normalización se escuchó.
  tramos.csv    nivel A: los tramos de frases.csv (fila_frases) y los que agrega quien revisa (fila_frases vacía),
                con límites corregidos, estado (valido, contaminado, descartado) y si ya se revisó.
  eventos.csv   nivel B: eventos de ruido con su categoría y su intensidad medida (dB sobre el piso).
  clases.csv    nivel C: intervalos continuos que cubren todo el audio: habla, pausa, silencio_largo u otra_persona,
                con una marca opcional (risa, respiracion).
  avisos.csv    veredicto de quien revisa sobre cada aviso de detectores.py: correcto o no_es_asi, y qué es en
                realidad (que_es). Los avisos de la bienvenida y la plática final no exigen veredicto (2026-12-18).

Nivel C: quien revisa solo marca dónde habla el sujeto y dónde habla otra persona, y las marcas. Lo demás se llena
por duración (criterio de §4.4, Campione y Véronis, 2002): un hueco de menos de PAUSA_MIN_S se une al habla vecina;
de PAUSA_MIN_S a PAUSA_MAX_S es pausa; de más de PAUSA_MAX_S, silencio largo. Si el sujeto y otra persona hablan a la
vez, cuenta como habla del sujeto (el competidor va como evento B).

Cada fila guarda quién la hizo y cuándo (autor, fecha), para que la segunda revisión se vea en el historial de git.
"""
import csv
import datetime
import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path

import pandas as pd

CARPETA_REVISIONES = Path(__file__).resolve().parent / "revisiones"
ARCHIVO_CONFIG = CARPETA_REVISIONES / "config.json"

PAUSA_MIN_S = 0.200
PAUSA_MAX_S = 1.000

HABLANTES = ("habla", "otra_persona")             # lo que se marca a mano en el nivel C
CLASES = ("habla", "pausa", "silencio_largo", "otra_persona")
MARCAS = ("risa", "respiracion")
ESTADOS_TRAMO = ("valido", "contaminado", "descartado")
CATEGORIAS_RUIDO = ("estacionario", "fluctuante", "impulsivo", "babble_competidor", "tonal_musica")
ESTADOS_SESION = ("sin_revisar", "en_revision", "revisada", "aprobada")
TIPO_FUERA_DE_TAREA = "habla_fuera_de_tarea"
TIPOS_OTRA_PERSONA = ("conductor", "pregunta_conductor")   # se cargan de frases.csv como habla de otra persona
VEREDICTOS = ("correcto", "no_es_asi")
QUE_ES = ("nada", "habla", "otra_persona", "risa", "respiracion") + CATEGORIAS_RUIDO + ("otro", "confirmado")
ZONAS_SIN_VEREDICTO = ("inicio", "final")   # bienvenida y plática final: visibles, sin veredicto obligatorio
EMPAREJAR_S = 0.10   # un veredicto vale para un aviso del mismo detector que se cruce con él o quede a menos de esto
VERSION = 2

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


@dataclass
class Intervalo:
    inicio_s: float
    fin_s: float
    clase: str            # habla u otra_persona (marcadas), o la marca (risa, respiracion)
    origen: str = "manual"
    autor: str = ""
    fecha: str = ""


@dataclass
class Revision:
    sesion: str                       # nombre de la carpeta de la sesión
    duracion_s: float
    tramos: pd.DataFrame
    eventos: pd.DataFrame
    habla: list = field(default_factory=list)    # Intervalo con clase en HABLANTES
    marcas: list = field(default_factory=list)   # Intervalo con clase en MARCAS
    estado: dict = field(default_factory=dict)
    veredictos: pd.DataFrame = None              # avisos.csv

    # ------------------------------------------------------------- crear y leer
    @classmethod
    def nueva(cls, carpeta_sesion, duracion_s, autor):
        """Revisión inicial: los tramos de frases.csv y, en el nivel C, la voz del conductor (tecla H)."""
        frases = pd.read_csv(Path(carpeta_sesion) / "frases.csv")
        fecha = ahora()
        tramos = pd.DataFrame({
            "fila_frases": frases.index.astype("Int64"), "tipo": frases.tipo, "estilo": frases.estilo.fillna(""),
            "texto": frases.texto.fillna("").astype(str), "inicio_s": frases.inicio_s.astype(float),
            "fin_s": frases.fin_s.astype(float), "estado": "valido", "revisado": 0, "nota": "",
            "autor": "frases.csv", "fecha": fecha})
        habla = [Intervalo(float(t.inicio_s), float(t.fin_s), "otra_persona", "frases.csv", "frases.csv", fecha)
                 for t in frases.itertuples() if t.tipo in TIPOS_OTRA_PERSONA]
        estado = {"sesion": Path(carpeta_sesion).name, "estado": "sin_revisar", "historial": [],
                  "corte_hz": None, "normalizacion": None, "version": VERSION}
        return cls(Path(carpeta_sesion).name, float(duracion_s), tramos, cls._eventos_vacios(), habla, [], estado,
                   cls._veredictos_vacios())

    @staticmethod
    def _eventos_vacios():
        return pd.DataFrame(columns=["inicio_s", "fin_s", "categoria", "intensidad_db", "nota", "autor", "fecha"])

    @staticmethod
    def _veredictos_vacios():
        return pd.DataFrame(columns=["detector", "inicio_s", "fin_s", "corte_hz", "veredicto", "que_es", "nota",
                                     "autor", "fecha"])

    @classmethod
    def abrir(cls, carpeta_sesion, duracion_s, autor):
        """La revisión guardada de la sesión, o una nueva si todavía no existe."""
        carpeta = CARPETA_REVISIONES / Path(carpeta_sesion).name
        if not (carpeta / "estado.json").exists():
            return cls.nueva(carpeta_sesion, duracion_s, autor)
        estado = json.loads((carpeta / "estado.json").read_text(encoding="utf-8"))
        tramos = pd.read_csv(carpeta / "tramos.csv", keep_default_na=False,
                             dtype={"tipo": str, "estilo": str, "texto": str, "estado": str, "nota": str,
                                    "autor": str, "fecha": str})
        tramos["fila_frases"] = pd.to_numeric(tramos.fila_frases, errors="coerce").astype("Int64")
        eventos = pd.read_csv(carpeta / "eventos.csv", keep_default_na=False,
                              dtype={"categoria": str, "nota": str, "autor": str, "fecha": str})
        if not len(eventos):
            eventos = cls._eventos_vacios()
        habla, marcas = cls._de_clases(pd.read_csv(carpeta / "clases.csv", keep_default_na=False,
                                                   dtype={"clase": str, "marca": str, "origen": str,
                                                          "autor": str, "fecha": str}))
        veredictos = cls._veredictos_vacios()
        if (carpeta / "avisos.csv").exists():
            leidos = pd.read_csv(carpeta / "avisos.csv", keep_default_na=False,
                                 dtype={"detector": str, "veredicto": str, "que_es": str, "nota": str, "autor": str,
                                        "fecha": str})
            if len(leidos):
                veredictos = leidos
        return cls(Path(carpeta_sesion).name, float(duracion_s), tramos, eventos, habla, marcas, estado, veredictos)

    @staticmethod
    def _de_clases(tabla):
        """Recupera lo marcado a mano (habla, otra persona y marcas) de clases.csv, uniendo los pedazos seguidos."""
        def unir(filas, clave):
            salida = []
            for f in filas:
                ultimo = salida[-1] if salida else None
                if ultimo and ultimo.clase == f[clave] and abs(ultimo.fin_s - f["inicio_s"]) < 1e-6:
                    ultimo.fin_s = f["fin_s"]
                else:
                    salida.append(Intervalo(float(f["inicio_s"]), float(f["fin_s"]), f[clave],
                                            f.get("origen", "manual") or "manual", f["autor"], f["fecha"]))
            return salida
        filas = tabla.to_dict("records")
        habla = unir([f for f in filas if f["clase"] in HABLANTES], "clase")
        marcas = unir([f for f in filas if f["marca"] in MARCAS], "marca")
        return habla, marcas

    # ------------------------------------------------------------- nivel C por duración
    def clases(self):
        """Intervalos continuos de 0 a la duración: [inicio, fin, clase, marca, origen, autor, fecha]."""
        cortes = {0.0, self.duracion_s}
        for iv in self.habla + self.marcas:
            cortes.update((min(max(iv.inicio_s, 0.0), self.duracion_s), min(max(iv.fin_s, 0.0), self.duracion_s)))
        cortes = sorted(cortes)

        def dueño(a, b, lista, clase=None):
            m = (a + b) / 2
            for iv in reversed(lista):  # el último marcado manda
                if iv.inicio_s <= m < iv.fin_s and (clase is None or iv.clase == clase):
                    return iv
            return None

        # 1) quién habla en cada pedazo: el sujeto manda sobre otra persona
        piezas = []
        for a, b in zip(cortes[:-1], cortes[1:]):
            if b - a <= 1e-9:
                continue
            iv = dueño(a, b, self.habla, "habla") or dueño(a, b, self.habla, "otra_persona")
            clase = iv.clase if iv else None
            if piezas and piezas[-1][2] == clase and (iv is piezas[-1][3]):
                piezas[-1][1] = b
            else:
                piezas.append([a, b, clase, iv])
        # 2) huecos por duración; los menores de PAUSA_MIN_S se unen a la voz de antes (o a la de después)
        for k, p in enumerate(piezas):
            if p[2] is not None:
                continue
            dur = p[1] - p[0]
            vecino = piezas[k - 1] if k > 0 and piezas[k - 1][2] in HABLANTES else (
                piezas[k + 1] if k + 1 < len(piezas) and piezas[k + 1][2] in HABLANTES else None)
            if dur < PAUSA_MIN_S and vecino is not None:
                p[2], p[3] = vecino[2], vecino[3]
            else:
                p[2] = "pausa" if PAUSA_MIN_S <= dur <= PAUSA_MAX_S else "silencio_largo"
                p[3] = None
        # 3) marcas encima, partiendo los pedazos donde empiezan y terminan
        filas = []
        for a, b, clase, iv in piezas:
            puntos = sorted({a, b} | {x for m in self.marcas for x in (m.inicio_s, m.fin_s) if a < x < b})
            for x, y in zip(puntos[:-1], puntos[1:]):
                marca = dueño(x, y, self.marcas)
                fuente = marca or iv
                filas.append({"inicio_s": round(x, 3), "fin_s": round(y, 3), "clase": clase,
                              "marca": marca.clase if marca else "",
                              "origen": (iv.origen if iv else "duracion") if not marca else "manual",
                              "autor": fuente.autor if fuente else "duracion",
                              "fecha": fuente.fecha if fuente else ""})
        # unir pedazos idénticos seguidos
        salida = []
        for f in filas:
            if salida and all(salida[-1][k] == f[k] for k in ("clase", "marca", "origen", "autor", "fecha")) \
                    and abs(salida[-1]["fin_s"] - f["inicio_s"]) < 1e-6:
                salida[-1]["fin_s"] = f["fin_s"]
            else:
                salida.append(f)
        return pd.DataFrame(salida, columns=["inicio_s", "fin_s", "clase", "marca", "origen", "autor", "fecha"])

    # ------------------------------------------------------------- cambios
    def marcar_habla(self, inicio, fin, clase, autor):
        inicio, fin = sorted((max(0.0, inicio), min(self.duracion_s, fin)))
        if fin - inicio > 0.01:
            self.habla.append(Intervalo(inicio, fin, clase, "manual", autor, ahora()))
            self._unir_iguales(self.habla)

    def borrar_habla(self, inicio, fin, clase=None):
        """Quita el habla marcada entre inicio y fin (recorta o parte los intervalos que se cruzan)."""
        self.habla = _recortar(self.habla, inicio, fin, clase)

    def marcar(self, inicio, fin, marca, autor):
        inicio, fin = sorted((max(0.0, inicio), min(self.duracion_s, fin)))
        if fin - inicio > 0.01:
            self.marcas.append(Intervalo(inicio, fin, marca, "manual", autor, ahora()))
            self._unir_iguales(self.marcas)

    def borrar_marcas(self, inicio, fin):
        self.marcas = _recortar(self.marcas, inicio, fin, None)

    @staticmethod
    def _unir_iguales(lista):
        """Une los intervalos de la misma clase que se tocan o se enciman (el último conserva autor y fecha)."""
        lista.sort(key=lambda iv: iv.inicio_s)
        salida = []
        for iv in lista:
            if salida and salida[-1].clase == iv.clase and iv.inicio_s <= salida[-1].fin_s + 1e-6:
                ultimo = salida[-1]
                ultimo.fin_s = max(ultimo.fin_s, iv.fin_s)
                if iv.fecha >= ultimo.fecha:
                    ultimo.autor, ultimo.fecha, ultimo.origen = iv.autor, iv.fecha, iv.origen
            else:
                salida.append(iv)
        lista[:] = salida

    def agregar_evento(self, inicio, fin, categoria, intensidad_db, autor, nota=""):
        inicio, fin = sorted((inicio, fin))
        fila = {"inicio_s": round(inicio, 3), "fin_s": round(fin, 3), "categoria": categoria,
                "intensidad_db": round(float(intensidad_db), 1), "nota": nota, "autor": autor, "fecha": ahora()}
        self.eventos = pd.concat([self.eventos, pd.DataFrame([fila])], ignore_index=True)

    def agregar_tramo(self, inicio, fin, autor, tipo=TIPO_FUERA_DE_TAREA):
        inicio, fin = sorted((inicio, fin))
        fila = {"fila_frases": pd.NA, "tipo": tipo, "estilo": "", "texto": "", "inicio_s": round(inicio, 3),
                "fin_s": round(fin, 3), "estado": "valido", "revisado": 0, "nota": "", "autor": autor,
                "fecha": ahora()}
        self.tramos = pd.concat([self.tramos, pd.DataFrame([fila])], ignore_index=True)
        self.tramos = self.tramos.sort_values("inicio_s", kind="stable").reset_index(drop=True)

    def editar_tramo(self, i, autor, **cambios):
        for k, v in cambios.items():
            self.tramos.at[i, k] = v
        self.tramos.at[i, "autor"] = autor
        self.tramos.at[i, "fecha"] = ahora()

    def cambiar_estado(self, nuevo, quien):
        if nuevo not in ESTADOS_SESION:
            raise ValueError(nuevo)
        if self.estado.get("estado") != nuevo:
            self.estado["estado"] = nuevo
            self.estado.setdefault("historial", []).append({"estado": nuevo, "quien": quien, "fecha": ahora()})

    # ------------------------------------------------------------- veredictos de los avisos
    def buscar_veredicto(self, detector, inicio, fin):
        """Índice del veredicto que corresponde a un aviso, o None. Se empareja por detector y cruce de tiempo, porque
        los avisos cambian un poco con el corte."""
        v = self.veredictos
        if not len(v):
            return None
        a, b = v.inicio_s.astype(float).to_numpy(), v.fin_s.astype(float).to_numpy()
        m = (v.detector.to_numpy() == detector) & (a <= fin + EMPAREJAR_S) & (b >= inicio - EMPAREJAR_S)
        if not m.any():
            return None
        centro = (inicio + fin) / 2
        candidatos = v.index[m]
        return candidatos[abs((a[m] + b[m]) / 2 - centro).argmin()]

    def dar_veredicto(self, detector, inicio, fin, corte_hz, veredicto, que_es, autor, nota=""):
        if veredicto not in VEREDICTOS or que_es not in QUE_ES:
            raise ValueError((veredicto, que_es))
        fila = {"detector": detector, "inicio_s": round(float(inicio), 3), "fin_s": round(float(fin), 3),
                "corte_hz": corte_hz, "veredicto": veredicto, "que_es": que_es, "nota": nota, "autor": autor,
                "fecha": ahora()}
        i = self.buscar_veredicto(detector, inicio, fin)
        if i is None:
            self.veredictos = pd.concat([self.veredictos, pd.DataFrame([fila])], ignore_index=True)
        else:
            for k, x in fila.items():
                self.veredictos.at[i, k] = x

    def avance(self):
        """Fracción de tramos marcados como revisados."""
        return float(self.tramos.revisado.astype(int).mean()) if len(self.tramos) else 0.0

    # ------------------------------------------------------------- guardar
    def guardar(self, corte_hz=None, normalizacion=None):
        carpeta = CARPETA_REVISIONES / self.sesion
        if corte_hz is not None:
            self.estado["corte_hz"] = corte_hz
        if normalizacion is not None:
            self.estado["normalizacion"] = normalizacion
        self.estado["version"] = VERSION
        _escribir_texto(carpeta / "estado.json", json.dumps(self.estado, ensure_ascii=False, indent=2) + "\n")
        tramos = self.tramos.copy()
        tramos[["inicio_s", "fin_s"]] = tramos[["inicio_s", "fin_s"]].astype(float).round(3)
        _escribir_texto(carpeta / "tramos.csv", tramos.to_csv(index=False, lineterminator="\n"))
        _escribir_texto(carpeta / "eventos.csv", self.eventos.to_csv(index=False, lineterminator="\n"))
        _escribir_texto(carpeta / "clases.csv", self.clases().to_csv(index=False, lineterminator="\n"))
        veredictos = self.veredictos.sort_values("inicio_s", kind="stable") if len(self.veredictos) else self.veredictos
        _escribir_texto(carpeta / "avisos.csv", veredictos.to_csv(index=False, lineterminator="\n"))

    def copia(self):
        """Copia independiente, para deshacer."""
        return Revision(self.sesion, self.duracion_s, self.tramos.copy(), self.eventos.copy(),
                        [Intervalo(**asdict(iv)) for iv in self.habla], [Intervalo(**asdict(iv)) for iv in self.marcas],
                        json.loads(json.dumps(self.estado)), self.veredictos.copy())


def _recortar(lista, inicio, fin, clase):
    inicio, fin = sorted((inicio, fin))
    salida = []
    for iv in lista:
        if (clase and iv.clase != clase) or iv.fin_s <= inicio or iv.inicio_s >= fin:
            salida.append(iv)
            continue
        if iv.inicio_s < inicio:
            salida.append(Intervalo(iv.inicio_s, inicio, iv.clase, iv.origen, iv.autor, iv.fecha))
        if iv.fin_s > fin:
            salida.append(Intervalo(fin, iv.fin_s, iv.clase, iv.origen, iv.autor, iv.fecha))
    return salida


def estado_de(carpeta_sesion):
    """Estado guardado de una sesión, sin abrir su audio."""
    archivo = CARPETA_REVISIONES / Path(carpeta_sesion).name / "estado.json"
    if not archivo.exists():
        return "sin_revisar"
    return json.loads(archivo.read_text(encoding="utf-8")).get("estado", "sin_revisar")

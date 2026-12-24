"""Herramienta de revisión de las sesiones de voz (Obj. 3, §4.4 y §4.9).

Esquema anterior: desde el 2026-12-23 la revisión es una validación de pedazos (cortes.py, Metodología §4.4 y
§4.11), y esta herramienta está pendiente de pasar a ese esquema (§4.9).

Hecho por Claude con la especificación del autor (2026-12-18). Para escuchar cada sesión completa con el apoyo de los
detectores (detectores.py) y de la F0 (f0_participantes.py), y marcar los tres niveles de la revisión:
  A  tramos de frases.csv: límites, estado (válido, contaminado, descartado) y avance; tramos nuevos
  B  eventos de ruido con su categoría; la intensidad se mide sola (dB sobre el piso)
  C  dónde habla el sujeto y dónde habla otra persona, y las marcas de risa y respiración; pausa y silencio largo
     se llenan solos por duración (revision_datos.py)
Además, cada aviso de los detectores pasa por validación humana: correcto, o no es así y qué es en realidad.
Lee el audio de BD_VOZ/<sesión>/ (Datos/BD_VOZ en C:; Avances/rutas_datos.py) y guarda la revisión en revisiones/<sesión>/ (solo etiquetas y tiempos).
Guarda en cada cambio. Todo lo de las teclas también está en los botones de abajo y en el menú del clic derecho.

Uso:  python Avances/obj3_base_de_datos/revisor_sesiones.py [--sesion P07]

Teclas (F1 las muestra en la herramienta):
  Espacio         reproducir o pausar desde el cursor          T        reproducir el tramo (o la selección)
  Inicio          volver al tiempo 0                           P        seguir el audio: continuo o por páginas
  ← →             tramo anterior o siguiente (← vuelve al inicio del tramo actual; si suena, sigue sonando)
  ↑ ↓             acercar o alejar                             Ctrl+← →   recorrer la vista
  [  ]            inicio o fin de la selección en el cursor     Esc      quitar la selección y el aviso actual
  S (mantener)    habla del sujeto mientras suena; sin sonido, marca la selección
  O (mantener)    habla de otra persona (igual que S)
  R / Shift+R     marca de risa / respiración en la selección
  1-5             evento de ruido en la selección: 1 estacionario, 2 fluctuante, 3 impulsivo,
                  4 babble o hablante competidor, 5 tonal o música
  A               agregar un tramo (habla fuera de tarea) con la selección
  V / C / D       tramo actual válido, contaminado o descartado
  Enter           tramo actual revisado y pasar al siguiente
  Shift+← →       aviso anterior o siguiente
  Y               el aviso actual es correcto           X   no es así: menú para decir qué es
  F               con o sin pasa-altas        G   16 kHz o la original de 48 kHz      N   con o sin normalización
  Supr            borrar lo seleccionado (un elemento con clic, o lo marcado del nivel C dentro de la selección)
  Ctrl+Z          deshacer
Mouse: clic pone el cursor; Shift+clic extiende la selección; clic derecho abre el menú (sobre un elemento, el de ese
elemento); arrastrar los bordes de un elemento corrige sus límites; la rueda acerca o aleja; en la vista general,
clic lleva ahí; en la tabla de avisos, clic salta al aviso y doble clic además lo reproduce. Los botones S y O se
mantienen presionados igual que las teclas.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import soundfile as sf
from scipy.signal import resample_poly, sosfilt

import pyqtgraph as pg
from PyQt6 import QtCore, QtGui, QtWidgets

sys.path.insert(0, str(Path(__file__).resolve().parent))
import detectores as det          # noqa: E402
import revision_datos as rd       # noqa: E402

pg.setConfigOptions(imageAxisOrder="row-major", antialias=False, background="w", foreground="k")

ARCHIVO_LOCAL = det.rutas_datos.LOCAL / "revisor_local.json"   # usuario, modo de seguimiento y posición: no se versiona
VISTA_INICIAL_S = 20.0
BLOQUE_S = 30                 # el espectrograma se calcula por bloques de 30 s y se guarda en memoria
HOP_ESPECTRO = 160            # 10 ms por columna
CURSOR_FIJO = 1 / 3           # en modo continuo, el cursor se queda a un tercio de la vista
REFRESCO_MS = 30

COLOR_TIPO = {"frase": "#4e79a7", "calibracion": "#76b7b2", "lectura": "#59a14f", "secuencia": "#8cd17d",
              "imagen": "#f28e2b", "pregunta": "#e15759", "conductor": "#9c755f", "pregunta_conductor": "#9c755f",
              "silencio_referencia": "#bab0ac", "leer_pregunta": "#d7d3cf", "leer_secuencia": "#d7d3cf",
              rd.TIPO_FUERA_DE_TAREA: "#b07aa1"}
COLOR_ESTADO = {"valido": None, "contaminado": "#f1a340", "descartado": "#d7301f"}
COLOR_CLASE = {"habla": "#2c7fb8", "otra_persona": "#9c755f", "pausa": "#c7e9b4", "silencio_largo": "#eeeeee"}
COLOR_MARCA = {"risa": "#e7298a", "respiracion": "#66a61e"}
COLOR_CATEGORIA = {"estacionario": "#1b9e77", "fluctuante": "#7570b3", "impulsivo": "#d95f02",
                   "babble_competidor": "#e7298a", "tonal_musica": "#e6ab02"}
COLOR_DETECTOR = {"actividad_sin_voz": "#d95f02", "tono": "#7570b3", "transitorio": "#e7298a",
                  "saturacion": "#d7301f", "duracion": "#666666", "voz_cerca_corte": "#1b9e77",
                  "snr_bajo": "#a6761d", "codigo": "#000000"}
NOMBRE_DETECTOR = {"actividad_sin_voz": "actividad sin voz", "tono": "tono", "transitorio": "golpe",
                   "saturacion": "saturación", "duracion": "duración", "voz_cerca_corte": "voz cerca del corte",
                   "snr_bajo": "SNR baja", "codigo": "código"}
NOMBRE_CATEGORIA = {"estacionario": "Estacionario", "fluctuante": "Fluctuante", "impulsivo": "Impulsivo",
                    "babble_competidor": "Babble o hablante competidor", "tonal_musica": "Tonal o música"}
NOMBRE_QUE_ES = {"nada": "Nada (falsa alarma)", "habla": "Habla del sujeto", "otra_persona": "Otra persona",
                 "risa": "Risa", "respiracion": "Respiración", "otro": "Otro (con nota)", "confirmado": "confirmado",
                 **NOMBRE_CATEGORIA}
# «correcto» en un aviso de ruido crea su evento B con esta categoría; actividad sin voz pregunta cuál
CATEGORIA_DE_DETECTOR = {"tono": "tonal_musica", "transitorio": "impulsivo"}
COLOR_REVISION = {"pendiente": "#d95f02", "correcto": "#1a9850", "no_es_asi": "#4575b4", "no_exige": "#999999"}
CARRIL = {"C": 0, "C_marcado": 1, "B": 2, "A": 3}   # y inicial de cada carril en el gráfico de marcas


def leer_local():
    if ARCHIVO_LOCAL.exists():
        return {"continuo": True, **json.loads(ARCHIVO_LOCAL.read_text(encoding="utf-8"))}
    return {"usuario": "", "posiciones": {}, "ultima": "", "continuo": True}


def guardar_local(local):
    ARCHIVO_LOCAL.write_text(json.dumps(local, ensure_ascii=False, indent=2), encoding="utf-8")


def qcolor(hexa, alfa=255):
    c = QtGui.QColor(hexa)
    c.setAlpha(alfa)
    return c


def espectrograma(y, hop, nfft=512):
    """Potencia en dB (frecuencia × tiempo) con ventana de Hann, sin bucles."""
    if len(y) < nfft:
        return np.zeros((nfft // 2 + 1, 0), dtype=np.float32)
    marcos = np.lib.stride_tricks.sliding_window_view(y, nfft)[::hop] * np.hanning(nfft).astype(np.float32)
    p = np.abs(np.fft.rfft(marcos, axis=1)) ** 2
    return (10 * np.log10(p + 1e-20)).T.astype(np.float32)


# ----------------------------------------------------------------- audio de una sesión
class AudioSesion:
    """Audio original, la señal de la base con el corte vigente, el espectrograma por bloques y los detectores."""

    def __init__(self, carpeta, corte):
        self.carpeta = Path(carpeta)
        x, fs = sf.read(self.carpeta / "audio.wav", dtype="float32")
        self.x48 = x[:, 0] if x.ndim > 1 else x
        self.duracion = len(self.x48) / 48000
        self.y16 = resample_poly(self.x48, 1, 3).astype(np.float32)
        self.frases = pd.read_csv(self.carpeta / "frases.csv")
        self.n_bloques = int(np.ceil(self.duracion / BLOQUE_S))
        self.cambiar_corte(corte)

    def cambiar_corte(self, corte):
        self.corte = corte
        self.yf = sosfilt(det.filtro(corte), self.y16).astype(np.float32)
        if not det.vigente(self.carpeta, corte):
            cuartiles = det.estadistica_duraciones(det.sesiones_disponibles())
            det.calcular_sesion(self.carpeta, corte, cuartiles)
        s = det.sufijo(corte)
        with np.load(self.carpeta / f"detectores_{s}.npz") as d:
            self.niveles = d["nivel_db"]
            self.piso = float(d["piso_dbfs"])
            self.nivel_voz = float(d["nivel_voz_dbfs"])
        self.avisos = pd.read_csv(self.carpeta / f"avisos_{s}.csv").reset_index(drop=True)
        self.tramos_det = pd.read_csv(self.carpeta / f"tramos_{s}.csv")
        ref = self.frases[self.frases.tipo == "silencio_referencia"]
        trozo = self.yf[int(ref.iloc[0].inicio_s * 16000):int(ref.iloc[0].fin_s * 16000)] if len(ref) else self.yf
        e = espectrograma(trozo[:16000 * 10], HOP_ESPECTRO)
        bajo = float(np.median(e)) - 5 if e.size else -120.0
        self.niveles_espectro = (bajo, bajo + 75)
        self._espectros = {}

    def bloque_espectro(self, filtrada, k):
        """Espectrograma del bloque k (BLOQUE_S segundos) en uint8, con los niveles fijos de la sesión."""
        clave = (filtrada, k)
        if clave not in self._espectros:
            y = self.yf if filtrada else self.y16
            n = BLOQUE_S * 16000
            e = espectrograma(y[k * n:(k + 1) * n + 512 - HOP_ESPECTRO], HOP_ESPECTRO)
            bajo, alto = self.niveles_espectro
            self._espectros[clave] = np.clip((e - bajo) * (255 / (alto - bajo)), 0, 255).astype(np.uint8)
        return self._espectros[clave]

    def senal(self, modo, filtrada):
        """(señal, frecuencia) para escuchar: 16 kHz con o sin filtro, o la original de 48 kHz."""
        if modo == "48k":
            return self.x48, 48000
        return (self.yf if filtrada else self.y16), 16000

    def nivel_sobre_piso(self, a, b):
        return det.nivel_sobre_piso(self.niveles, self.piso, a, b)


# ----------------------------------------------------------------- reproducción
class Reproductor:
    """Reproduce un trozo de señal con PyAudio. La posición se estima con el reloj entre bloque y bloque (y la
    latencia de la salida), para que el cursor avance continuo y no a saltos de un bloque."""

    def __init__(self):
        import pyaudio
        self.pa = pyaudio.PyAudio()
        self.pyaudio = pyaudio
        self.stream = None
        self.senal, self.sr, self.ganancia = None, 16000, 1.0
        self.pos = self.inicio = self.fin = 0
        self.bloque = None          # (primera muestra del último bloque entregado, momento de entrega)
        self.latencia = 0.0
        self.ultima = 0.0           # última posición en segundos (la que queda al detener)

    def tocar(self, senal, sr, inicio_s, fin_s=None, ganancia=1.0):
        self.detener()
        if sr != 48000 and not self._acepta(sr):     # si la salida no acepta 16 kHz, se sube a 48 kHz
            senal, sr = resample_poly(senal, 48000 // sr, 1).astype(np.float32), 48000
        self.senal, self.sr, self.ganancia = senal, sr, ganancia
        self.pos = self.inicio = int(max(0.0, inicio_s) * sr)
        self.fin = len(senal) if fin_s is None else min(len(senal), int(fin_s * sr))
        self.bloque = None
        self.ultima = self.inicio / sr
        self.stream = self.pa.open(format=self.pyaudio.paFloat32, channels=1, rate=sr, output=True,
                                   frames_per_buffer=1024, stream_callback=self._callback)
        self.latencia = self.stream.get_output_latency()
        self.stream.start_stream()

    def _acepta(self, sr):
        try:
            return self.pa.is_format_supported(sr, output_device=self.pa.get_default_output_device_info()["index"],
                                               output_channels=1, output_format=self.pyaudio.paFloat32)
        except Exception:   # sin salida de audio o formato rechazado
            return False

    def _callback(self, _entrada, n, _tiempo, _estado):
        i = self.pos
        j = min(i + n, self.fin)
        trozo = np.clip(self.senal[i:j] * self.ganancia, -1, 1).astype(np.float32)
        self.pos = j
        self.bloque = (i, time.perf_counter())
        if len(trozo) < n:
            return np.pad(trozo, (0, n - len(trozo))).tobytes(), self.pyaudio.paComplete
        return trozo.tobytes(), self.pyaudio.paContinue

    def sonando(self):
        return self.stream is not None and self.stream.is_active()

    def posicion(self):
        """Segundo que se está escuchando."""
        if self.stream is None:
            return self.ultima
        if not self.stream.is_active():
            self.ultima = self.fin / self.sr
            return self.ultima
        bloque = self.bloque
        if bloque is None:
            return self.inicio / self.sr
        i, t = bloque
        p = i + (time.perf_counter() - t - self.latencia) * self.sr
        self.ultima = min(max(p, self.inicio), self.fin) / self.sr
        return self.ultima

    def detener(self):
        if self.stream is not None:
            self.posicion()          # deja la posición donde se detuvo
            self.stream.stop_stream()
            self.stream.close()
            self.stream = None

    def cerrar(self):
        self.detener()
        self.pa.terminate()


# ----------------------------------------------------------------- elementos del gráfico
class Region(pg.LinearRegionItem):
    """Región de un carril que avisa cuando se le da clic (para elegirla) o clic derecho (para su menú)."""
    sigClic = QtCore.pyqtSignal(object)
    sigMenu = QtCore.pyqtSignal(object, object)

    def __init__(self, a, b, carril, color, movible, clave, alto=1.0):
        y0 = CARRIL[carril] / 4
        super().__init__(values=(a, b), orientation="vertical", brush=pg.mkBrush(color),
                         pen=pg.mkPen(QtGui.QColor(color).darker(150), width=1), movable=movible,
                         span=(y0 + 0.02, y0 + 0.25 * alto - 0.02))
        self.clave = clave
        if not movible:
            for linea in self.lines:
                linea.setPen(pg.mkPen(None))
        self.setZValue(-5 if not movible else 0)

    def mouseClickEvent(self, ev):
        if self.clave is None:          # resultado del nivel C: el clic es del fondo (cursor o menú general)
            ev.ignore()
            return
        if ev.button() == QtCore.Qt.MouseButton.LeftButton:
            ev.accept()
            self.sigClic.emit(self)
        elif ev.button() == QtCore.Qt.MouseButton.RightButton:
            ev.accept()
            self.sigMenu.emit(self, ev.screenPos().toPoint())
        else:
            super().mouseClickEvent(ev)


def accion(menu, texto, funcion, activa=True):
    a = menu.addAction(texto)
    a.triggered.connect(lambda _=False: funcion())
    a.setEnabled(activa)
    return a


# ----------------------------------------------------------------- ventana
class Revisor(QtWidgets.QMainWindow):
    def __init__(self, sesion_inicial=None):
        super().__init__()
        self.setWindowTitle("Revisión de sesiones de voz")
        self.local = leer_local()
        self.config = rd.leer_config()
        self.sesiones = det.sesiones_disponibles()
        self.reproductor = Reproductor()
        self.audio = self.rev = None
        self.deshacer = []
        self.cursor_s = 0.0
        self.sel = None            # (inicio, fin) de la selección
        self.elegido = None        # clave del elemento al que se le dio clic
        self.aviso_actual = None   # índice del aviso que se está validando
        self.filtrada, self.modo, self.normalizar = True, "16k", self.config.get("normalizacion") == "sesion"
        self.continuo = bool(self.local.get("continuo", True))
        self.tecla_inicio = {}     # clase -> segundo en que empezó (S u O mantenida)
        self.items_espectro = {}   # bloque -> ImageItem
        self.dibujado = (0.0, -1.0)
        self._sonaba = False
        self._tramo_mostrado = None
        self._construir()
        self._pedir_usuario()
        self.combo.setCurrentIndex(self._sesion_inicial(sesion_inicial))
        if self.audio is None:   # setCurrentIndex(0) no emite la señal si ya era 0
            self._abrir_sesion(self.combo.currentIndex())
        self.temporizador = QtCore.QTimer(self, interval=REFRESCO_MS, timeout=self._seguir_reproduccion)
        self.temporizador.start()
        QtWidgets.QApplication.instance().installEventFilter(self)

    # ------------------------------------------------------------- construcción
    def _construir(self):
        self._construir_barra()
        self._construir_graficos()
        abajo = QtWidgets.QSplitter()
        abajo.addWidget(self._construir_botones())
        self.info = QtWidgets.QLabel()
        self.info.setTextFormat(QtCore.Qt.TextFormat.RichText)
        self.info.setAlignment(QtCore.Qt.AlignmentFlag.AlignTop | QtCore.Qt.AlignmentFlag.AlignLeft)
        self.info.setWordWrap(True)
        self.info.setMargin(6)
        abajo.addWidget(self.info)
        abajo.addWidget(self._construir_avisos())
        abajo.setSizes([560, 330, 610])
        principal = QtWidgets.QSplitter(QtCore.Qt.Orientation.Vertical)
        principal.addWidget(self.graficos)
        principal.addWidget(abajo)
        principal.setSizes([640, 290])
        self.setCentralWidget(principal)
        self.statusBar()
        self.resize(1500, 960)

    def _construir_barra(self):
        barra = QtWidgets.QToolBar()
        self.addToolBar(barra)
        self.combo = QtWidgets.QComboBox()
        self.combo.setMinimumWidth(230)
        for c in self.sesiones:
            self.combo.addItem(self._etiqueta_sesion(c))
        self.combo.currentIndexChanged.connect(self._abrir_sesion)
        barra.addWidget(QtWidgets.QLabel(" Sesión "))
        barra.addWidget(self.combo)
        barra.addSeparator()
        barra.addWidget(QtWidgets.QLabel(" Corte "))
        self.barra_corte = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self.barra_corte.setRange(60, 100)
        self.barra_corte.setSingleStep(5)
        self.barra_corte.setPageStep(5)
        self.barra_corte.setTickInterval(5)
        self.barra_corte.setTickPosition(QtWidgets.QSlider.TickPosition.TicksBelow)
        self.barra_corte.setFixedWidth(160)
        self.caja_corte = QtWidgets.QSpinBox()
        self.caja_corte.setRange(20, 200)
        self.caja_corte.setSuffix(" Hz")
        corte = int(self.config["corte_hz"])
        self.barra_corte.setValue(corte)
        self.caja_corte.setValue(corte)
        self.barra_corte.sliderReleased.connect(lambda: self._cambiar_corte(5 * round(self.barra_corte.value() / 5)))
        self.caja_corte.editingFinished.connect(lambda: self._cambiar_corte(self.caja_corte.value()))
        barra.addWidget(self.barra_corte)
        barra.addWidget(self.caja_corte)
        barra.addSeparator()
        self.etiqueta_modo = QtWidgets.QLabel()
        barra.addWidget(self.etiqueta_modo)
        barra.addSeparator()
        self.etiqueta_avance = QtWidgets.QLabel()
        barra.addWidget(self.etiqueta_avance)
        espacio = QtWidgets.QWidget()
        espacio.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Preferred)
        barra.addWidget(espacio)
        self.boton_terminar = QtWidgets.QPushButton("Terminar revisión")
        self.boton_terminar.clicked.connect(self._terminar)
        self.boton_aprobar = QtWidgets.QPushButton("Visto bueno")
        self.boton_aprobar.clicked.connect(self._aprobar)
        barra.addWidget(self.boton_terminar)
        barra.addWidget(self.boton_aprobar)
        for w in (self.combo, self.barra_corte, self.caja_corte, self.boton_terminar, self.boton_aprobar):
            w.setFocusPolicy(QtCore.Qt.FocusPolicy.ClickFocus)

    def _construir_graficos(self):
        self.graficos = pg.GraphicsLayoutWidget()
        self.graficos.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
        self.g_general = self.graficos.addPlot(row=0, col=0)
        self.g_espectro = self.graficos.addPlot(row=1, col=0)
        self.g_nivel = self.graficos.addPlot(row=2, col=0)
        self.g_carriles = self.graficos.addPlot(row=3, col=0)
        lay = self.graficos.ci.layout
        for fila, alto in enumerate((70, 260, 150, 150)):
            lay.setRowPreferredHeight(fila, alto)
        lay.setRowStretchFactor(1, 3)
        for g in (self.g_general, self.g_espectro, self.g_nivel, self.g_carriles):
            g.setMouseEnabled(x=True, y=False)
            g.setMenuEnabled(False)          # el clic derecho abre el menú de la herramienta
            g.hideButtons()
            g.getAxis("left").setWidth(70)
        self.g_general.setMouseEnabled(x=False, y=False)
        for g in (self.g_nivel, self.g_carriles):
            g.setXLink(self.g_espectro)
        self.g_espectro.setLabel("left", "Hz")
        self.g_nivel.setLabel("left", "dBFS")
        self.g_carriles.setLabel("bottom", "tiempo (s)")
        self.g_carriles.setYRange(0, 4, padding=0)
        self.g_carriles.getAxis("left").setTicks([[(0.5, "C clases"), (1.5, "C marcado"), (2.5, "B eventos"),
                                                   (3.5, "A tramos")]])
        self.mapa = pg.colormap.get("inferno")
        self.g_espectro.setYRange(0, 8000, padding=0)
        self.curva_nivel = pg.PlotDataItem(pen=pg.mkPen("#333333", width=1), autoDownsample=True, clipToView=True)
        self.g_nivel.addItem(self.curva_nivel)
        self.linea_piso = pg.InfiniteLine(angle=0, pen=pg.mkPen("#2c7fb8", width=1))
        self.linea_umbral = pg.InfiniteLine(angle=0, pen=pg.mkPen("#2c7fb8", width=1, style=QtCore.Qt.PenStyle.DashLine))
        self.g_nivel.addItem(self.linea_piso)
        self.g_nivel.addItem(self.linea_umbral)
        self.marcas_avisos = pg.ScatterPlotItem(size=9, symbol="t")
        self.g_nivel.addItem(self.marcas_avisos)
        self.banda_aviso = pg.LinearRegionItem(brush=pg.mkBrush(qcolor("#d7301f", 35)), movable=False,
                                               pen=pg.mkPen("#d7301f", width=2))
        self.banda_aviso.setZValue(5)
        self.banda_aviso.hide()
        self.g_nivel.addItem(self.banda_aviso)
        self.cursores = []
        for g in (self.g_general, self.g_espectro, self.g_nivel, self.g_carriles):
            c = pg.InfiniteLine(angle=90, pen=pg.mkPen("#00a000", width=2))
            c.setZValue(20)
            g.addItem(c)
            self.cursores.append(c)
        self.seleccion = [pg.LinearRegionItem(brush=pg.mkBrush(qcolor("#ffd400", 50)), movable=True)
                          for _ in range(3)]
        for g, s in zip((self.g_espectro, self.g_nivel, self.g_carriles), self.seleccion):
            s.setZValue(10)
            s.hide()
            g.addItem(s)
            s.sigRegionChanged.connect(self._mover_seleccion)
        self.curva_general = pg.PlotDataItem(pen=pg.mkPen("#666666", width=1))
        self.g_general.addItem(self.curva_general)
        self.tramos_general = []
        self.avisos_general = pg.ScatterPlotItem(size=6, symbol="s")
        self.g_general.addItem(self.avisos_general)
        self.vista_general = pg.LinearRegionItem(brush=pg.mkBrush(qcolor("#00a000", 40)))
        self.vista_general.setZValue(10)
        self.g_general.addItem(self.vista_general)
        self.vista_general.sigRegionChanged.connect(self._vista_desde_general)
        self.g_espectro.sigXRangeChanged.connect(self._rango_cambiado)
        self.graficos.scene().sigMouseClicked.connect(self._clic)
        self.items_carriles = []

    def _boton(self, texto, tecla, funcion=None, ayuda="", marcable=False):
        b = QtWidgets.QToolButton()
        b.setText(f"{texto} ({tecla})" if tecla else texto)
        b.setToolTip(ayuda or texto)
        b.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
        b.setCheckable(marcable)
        b.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextOnly)
        b.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
        if funcion is not None:
            b.clicked.connect(lambda _=False: funcion())
        return b

    @staticmethod
    def _grupo(titulo, botones, por_fila=4):
        caja = QtWidgets.QGroupBox(titulo)
        g = QtWidgets.QGridLayout(caja)
        g.setContentsMargins(4, 2, 4, 4)
        g.setSpacing(3)
        for n, b in enumerate(botones):
            g.addWidget(b, n // por_fila, n % por_fila)
        return caja

    def _menu_eventos(self, padre):
        menu = QtWidgets.QMenu(padre)
        for n, c in enumerate(rd.CATEGORIAS_RUIDO, 1):
            accion(menu, f"{NOMBRE_CATEGORIA[c]}\t{n}", lambda n=n: self._evento(n))
        return menu

    def _construir_botones(self):
        b = self._boton
        self.boton_tocar = b("▶ Reproducir", "Espacio", self._espacio)
        self.boton_seguir = b("Seguir: continuo", "P", lambda: self._alternar("seguir"),
                              "Continuo: el cursor se queda fijo y el audio corre. Por páginas: la vista salta", True)
        reproduccion = self._grupo("Reproducción", [
            self.boton_tocar, b("Tramo", "T", self._tocar_tramo, "Reproducir el tramo actual o la selección"),
            b("⏮ Inicio", "Inicio", self._reiniciar, "Volver al tiempo 0"), self.boton_seguir,
            b("◀ Tramo", "←", lambda: self._tramo_vecino(-1)), b("Tramo ▶", "→", lambda: self._tramo_vecino(+1)),
            b("Acercar", "↑", lambda: self._zoom(0.7)), b("Alejar", "↓", lambda: self._zoom(1 / 0.7))])
        self.boton_filtro = b("Pasa-altas", "F", lambda: self._alternar("filtro"), "Con o sin el pasa-altas", True)
        self.boton_48k = b("48 kHz", "G", lambda: self._alternar("frecuencia"), "La original de 48 kHz", True)
        self.boton_norma = b("Normalizar", "N", lambda: self._alternar("normalizacion"),
                             "Normalización por sesión", True)
        escucha = self._grupo("Escucha", [self.boton_filtro, self.boton_48k, self.boton_norma], 3)
        seleccion = self._grupo("Selección", [
            b("Inicio aquí", "[", self._sel_inicio), b("Fin aquí", "]", self._sel_fin),
            b("Quitar", "Esc", self._escape)], 3)
        sujeto = b("Sujeto", "S", None, "Mantener presionado mientras suena, o marcar la selección")
        otra = b("Otra persona", "O", None, "Mantener presionado mientras suena, o marcar la selección")
        for boton, clase in ((sujeto, "habla"), (otra, "otra_persona")):
            boton.pressed.connect(lambda clase=clase: self._empezar_hablante(clase))
            boton.released.connect(lambda clase=clase: self._terminar_hablante(clase))
        nivel_c = self._grupo("Nivel C (habla)", [sujeto, otra, b("Risa", "R", lambda: self._marcar("risa")),
                                                  b("Respiración", "⇧R", lambda: self._marcar("respiracion"))], 2)
        evento = b("Evento de ruido ▾", "1–5", None, "Evento de ruido en la selección")
        evento.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup)
        evento.setMenu(self._menu_eventos(evento))
        nivel_b = self._grupo("Nivel B y edición", [evento, b("Borrar", "Supr", self._borrar),
                                                    b("Deshacer", "Ctrl+Z", self._deshacer),
                                                    b("Teclas", "F1", self._ayuda)], 2)
        nivel_a = self._grupo("Nivel A (tramo actual)", [
            b("Válido", "V", lambda: self._estado_tramo("valido")),
            b("Contaminado", "C", lambda: self._estado_tramo("contaminado")),
            b("Descartado", "D", lambda: self._estado_tramo("descartado")),
            b("Revisado ✓ →", "Enter", self._revisado_y_siguiente),
            b("Tramo nuevo", "A", self._agregar_tramo, "Habla fuera de tarea, con la selección")], 3)
        panel = QtWidgets.QWidget()
        rejilla = QtWidgets.QGridLayout(panel)
        rejilla.setContentsMargins(2, 2, 2, 2)
        rejilla.setSpacing(4)
        rejilla.addWidget(reproduccion, 0, 0)
        rejilla.addWidget(escucha, 1, 0)
        rejilla.addWidget(seleccion, 2, 0)
        rejilla.addWidget(nivel_c, 0, 1)
        rejilla.addWidget(nivel_a, 1, 1, 2, 1)
        rejilla.addWidget(nivel_b, 3, 1)
        rejilla.setRowStretch(4, 1)
        desplazable = QtWidgets.QScrollArea()
        desplazable.setWidget(panel)
        desplazable.setWidgetResizable(True)
        desplazable.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        desplazable.setMinimumWidth(min(panel.sizeHint().width() + 20, 640))
        return desplazable

    def _construir_avisos(self):
        panel = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(panel)
        v.setContentsMargins(0, 0, 0, 0)
        fila = QtWidgets.QHBoxLayout()
        self.filtro_avisos = QtWidgets.QComboBox()
        self.filtro_avisos.addItem("Todos los avisos", None)
        self.filtro_avisos.addItem("Pendientes de veredicto", "pendientes")
        for d, nombre in NOMBRE_DETECTOR.items():
            self.filtro_avisos.addItem(nombre, d)
        self.filtro_avisos.setFocusPolicy(QtCore.Qt.FocusPolicy.ClickFocus)
        self.filtro_avisos.currentIndexChanged.connect(self._llenar_avisos)
        fila.addWidget(self.filtro_avisos)
        fila.addWidget(self._boton("◀", "⇧←", lambda: self._aviso_vecino(-1), "Aviso anterior"))
        fila.addWidget(self._boton("▶", "⇧→", lambda: self._aviso_vecino(+1), "Aviso siguiente"))
        correcto = self._boton("✓ Correcto", "Y", self._correcto, "El aviso es correcto")
        no_es = self._boton("✗ No es así", "X", self._no_es_asi, "El aviso no es lo que dice: elegir qué es")
        correcto.setStyleSheet("color: #1a9850; font-weight: bold")
        no_es.setStyleSheet("color: #4575b4; font-weight: bold")
        fila.addWidget(correcto)
        fila.addWidget(no_es)
        v.addLayout(fila)
        self.etiqueta_aviso = QtWidgets.QLabel()
        self.etiqueta_aviso.setTextFormat(QtCore.Qt.TextFormat.RichText)
        self.etiqueta_aviso.setWordWrap(True)     # sin esto, un detalle largo ensancha la ventana
        v.addWidget(self.etiqueta_aviso)
        self.tabla = QtWidgets.QTableWidget(0, 6)
        self.tabla.setHorizontalHeaderLabels(["inicio (s)", "detector", "zona", "valor", "revisión", "detalle"])
        self.tabla.horizontalHeader().setStretchLastSection(True)
        self.tabla.verticalHeader().hide()
        self.tabla.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.tabla.setFocusPolicy(QtCore.Qt.FocusPolicy.ClickFocus)
        self.tabla.cellClicked.connect(lambda fila, _: self._ir_a_aviso(self.avisos_visibles.index[fila]))
        self.tabla.cellDoubleClicked.connect(lambda fila, _: self._ir_a_aviso(self.avisos_visibles.index[fila], True))
        v.addWidget(self.tabla)
        return panel

    def _pedir_usuario(self):
        if not self.local.get("usuario"):
            nombre, ok = QtWidgets.QInputDialog.getText(
                self, "Quién revisa", "Tu nombre (se guarda en cada cambio; se pide una vez por máquina):")
            self.local["usuario"] = (nombre.strip().lower() or "sin_nombre") if ok else "sin_nombre"
            guardar_local(self.local)
        self.usuario = self.local["usuario"]

    def _sesion_inicial(self, codigo):
        nombres = [c.name for c in self.sesiones]
        if codigo:
            for i, n in enumerate(nombres):
                if n.split("_")[0] == codigo or n == codigo:
                    return i
        if self.local.get("ultima") in nombres:
            return nombres.index(self.local["ultima"])
        for i, c in enumerate(self.sesiones):
            if rd.estado_de(c) in ("sin_revisar", "en_revision"):
                return i
        return 0

    def _etiqueta_sesion(self, carpeta):
        return f"{carpeta.name.split('_')[0]} · {rd.estado_de(carpeta).replace('_', ' ')}   ({carpeta.name[4:]})"

    # ------------------------------------------------------------- abrir sesión y corte
    def _abrir_sesion(self, i):
        self.reproductor.detener()
        if self.rev is not None:
            self.local["posiciones"][self.rev.sesion] = self.cursor_s
            guardar_local(self.local)
        carpeta = self.sesiones[i]
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
        try:
            self.audio = AudioSesion(carpeta, int(self.config["corte_hz"]))
            self.rev = rd.Revision.abrir(carpeta, self.audio.duracion, self.usuario)
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
        self.local["ultima"] = carpeta.name
        guardar_local(self.local)
        self.deshacer.clear()
        self.sel, self.elegido, self.aviso_actual = None, None, None
        self.cursor_s = float(self.local["posiciones"].get(carpeta.name, 0.0))
        self._dibujar_sesion()
        a = max(0.0, self.cursor_s - 2)
        self.g_espectro.setXRange(a, min(self.audio.duracion, a + VISTA_INICIAL_S), padding=0)
        self._actualizar_todo()

    def _cambiar_corte(self, corte):
        corte = int(corte)
        for w in (self.barra_corte, self.caja_corte):
            w.blockSignals(True)
            w.setValue(corte)
            w.blockSignals(False)
        if self.audio is None or corte == self.audio.corte:
            return
        sonaba = self.reproductor.sonando()
        self.reproductor.detener()
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
        try:
            self.audio.cambiar_corte(corte)
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
        self.config["corte_hz"] = corte          # el valor elegido se queda (revisiones/config.json)
        rd.guardar_config(self.config)
        self.aviso_actual = None
        self.statusBar().showMessage(f"Corte de {corte} Hz: avisos y nivel recalculados; queda como el vigente. "
                                     "Los veredictos se emparejan con los avisos nuevos por detector y tiempo.", 6000)
        self._dibujar_sesion()
        self._actualizar_todo()
        if sonaba:
            self._tocar(self.cursor_s)

    def _dibujar_sesion(self):
        a = self.audio
        t = np.arange(len(a.niveles)) * det.HOP / det.SR
        self.curva_nivel.setData(t, a.niveles)
        self.linea_piso.setPos(a.piso)
        self.linea_umbral.setPos(a.piso + det.UMBRAL_ACTIVIDAD_DB)
        self.g_nivel.setYRange(a.piso - 10, max(-3.0, float(np.percentile(a.niveles, 99.9)) + 3), padding=0)
        paso = 100   # vista general: máximo por segundo
        n = len(a.niveles) // paso
        self.curva_general.setData(np.arange(n) + 0.5, a.niveles[:n * paso].reshape(n, paso).max(axis=1))
        self.g_general.setXRange(0, a.duracion, padding=0.002)
        self.g_general.setYRange(a.piso - 5, max(-3.0, float(a.niveles.max())), padding=0)
        self.g_espectro.setLimits(xMin=0, xMax=a.duracion)
        for item in self.tramos_general:
            self.g_general.removeItem(item)
        self.tramos_general = []
        bajo = a.piso - 5
        for tipo, grupo in a.frases.groupby("tipo"):
            barras = pg.BarGraphItem(x0=grupo.inicio_s.to_numpy(), width=(grupo.fin_s - grupo.inicio_s).to_numpy(),
                                     y0=bajo, height=3, brush=COLOR_TIPO.get(tipo, "#999999"), pen=None)
            self.g_general.addItem(barras)
            self.tramos_general.append(barras)
        for item in self.items_espectro.values():
            self.g_espectro.removeItem(item)
        self.items_espectro = {}
        self.dibujado = (0.0, -1.0)
        self._llenar_avisos()

    # ------------------------------------------------------------- vista
    def _rango_cambiado(self):
        a, b = self.g_espectro.viewRange()[0]
        self.vista_general.blockSignals(True)
        self.vista_general.setRegion((a, b))
        self.vista_general.blockSignals(False)
        if self.audio is None:
            return
        self._asegurar_espectro(a, b)
        if a < self.dibujado[0] or b > self.dibujado[1]:
            self._dibujar_carriles()

    def _vista_desde_general(self):
        a, b = self.vista_general.getRegion()
        self.g_espectro.setXRange(a, b, padding=0)

    def _asegurar_espectro(self, a, b):
        """Pone los bloques del espectrograma que cubren la vista (y uno de cada lado), ya calculados si se puede."""
        k0 = max(0, int(a // BLOQUE_S) - 1)
        k1 = min(self.audio.n_bloques - 1, int(b // BLOQUE_S) + 1)
        for k in range(k0, k1 + 1):
            clave = (self.filtrada, k)
            item = self.items_espectro.get(k)
            if item is not None and item.clave == clave:
                continue
            img = self.audio.bloque_espectro(self.filtrada, k)
            if not img.shape[1]:
                continue
            if item is None:
                item = pg.ImageItem(autoDownsample=True)
                item.setColorMap(self.mapa)
                item.setZValue(-10)
                self.g_espectro.addItem(item)
                self.items_espectro[k] = item
            item.setImage(img, levels=(0, 255), autoLevels=False)
            x0 = k * BLOQUE_S + (256 - HOP_ESPECTRO / 2) / 16000   # centro de la primera ventana
            item.setRect(QtCore.QRectF(x0, 0, img.shape[1] * HOP_ESPECTRO / 16000, 8000))
            item.clave = clave

    def _dibujar_carriles(self):
        """Dibuja los carriles para la vista y una vista más de cada lado; mientras la vista no salga de ahí, no se
        redibuja (así el desplazamiento continuo no recalcula nada)."""
        if self.rev is None:
            return
        a, b = self.g_espectro.viewRange()[0]
        ancho = b - a
        for item in self.items_carriles:
            self.g_carriles.removeItem(item)
        self.items_carriles = []
        a, b = a - ancho, b + ancho
        self.dibujado = (a, b)
        minimo = ancho / 40   # ancho mínimo de un elemento para ponerle nombre

        def agregar(item):
            self.g_carriles.addItem(item)
            self.items_carriles.append(item)
            return item

        def texto(x, y, cadena, largo):
            if largo >= minimo:
                t = pg.TextItem(cadena, color="#222222", anchor=(0, 0.5))
                t.setPos(x, y)
                agregar(t)

        def resaltar(reg, clave, alfa=160):
            if self.elegido == clave:
                reg.setBrush(pg.mkBrush(qcolor("#ffd400", alfa)))

        r = self.rev
        for i, t in r.tramos[(r.tramos.fin_s > a) & (r.tramos.inicio_s < b)].iterrows():
            color = COLOR_ESTADO.get(t.estado) or COLOR_TIPO.get(t.tipo, "#999999")
            reg = agregar(self._region(t.inicio_s, t.fin_s, "A", qcolor(color, 200 if int(t.revisado) else 110),
                                       ("A", i)))
            resaltar(reg, ("A", i))
            texto(t.inicio_s, 3.5, f"{t.tipo}{' ✓' if int(t.revisado) else ''}"
                                   f"{'' if t.estado == 'valido' else ' · ' + t.estado}", t.fin_s - t.inicio_s)
        ev = r.eventos
        for i, e in ev[(ev.fin_s.astype(float) > a) & (ev.inicio_s.astype(float) < b)].iterrows():
            reg = agregar(self._region(float(e.inicio_s), float(e.fin_s), "B",
                                       qcolor(COLOR_CATEGORIA.get(e.categoria, "#999999"), 170), ("B", i)))
            resaltar(reg, ("B", i))
            texto(float(e.inicio_s), 2.5, f"{e.categoria} +{float(e.intensidad_db):.0f} dB",
                  float(e.fin_s) - float(e.inicio_s))
        for k, iv in enumerate(r.habla):
            if iv.fin_s > a and iv.inicio_s < b:
                reg = agregar(self._region(iv.inicio_s, iv.fin_s, "C_marcado", qcolor(COLOR_CLASE[iv.clase], 170),
                                           ("habla", k), alto=0.6))
                resaltar(reg, ("habla", k))
        for k, iv in enumerate(r.marcas):
            if iv.fin_s > a and iv.inicio_s < b:
                reg = self._region(iv.inicio_s, iv.fin_s, "C_marcado", qcolor(COLOR_MARCA[iv.clase], 200),
                                   ("marca", k), alto=0.35)
                reg.setSpan(CARRIL["C_marcado"] / 4 + 0.16, CARRIL["C_marcado"] / 4 + 0.24)
                agregar(reg)
                resaltar(reg, ("marca", k), 200)
        clases = r.clases()
        for c in clases[(clases.fin_s > a) & (clases.inicio_s < b)].itertuples():
            color = COLOR_MARCA[c.marca] if c.marca else COLOR_CLASE[c.clase]
            agregar(Region(c.inicio_s, c.fin_s, "C", qcolor(color, 190), False, None))
            texto(c.inicio_s, 0.5, c.clase.replace("_", " ") + (f" · {c.marca}" if c.marca else ""),
                  c.fin_s - c.inicio_s)

    def _region(self, a, b, carril, color, clave, alto=1.0):
        reg = Region(a, b, carril, color, True, clave, alto)
        reg.sigClic.connect(self._elegir)
        reg.sigMenu.connect(self._menu_elemento)
        reg.sigRegionChangeFinished.connect(self._region_movida)
        return reg

    # ------------------------------------------------------------- actualizar paneles
    def _actualizar_todo(self):
        a, b = self.g_espectro.viewRange()[0]
        self._asegurar_espectro(a, b)
        self._dibujar_carriles()
        self._actualizar_cursor()
        self._actualizar_modo()
        self._actualizar_info()

    def _actualizar_modo(self):
        if self.modo == "48k":
            escucha = "original 48 kHz (sin filtro)"
        else:
            escucha = f"16 kHz {'con pasa-altas de ' + str(self.audio.corte) + ' Hz' if self.filtrada else 'SIN filtro'}"
        norma = (f"normalizada por sesión ({self._ganancia_db():+.1f} dB)" if self.normalizar else "sin normalizar")
        self.etiqueta_modo.setText(f"  Escucha: <b>{escucha}</b> · {norma}  ")
        estado = self.rev.estado.get("estado", "sin_revisar").replace("_", " ")
        self.etiqueta_avance.setText(f"  {estado} · tramos revisados {100 * self.rev.avance():.0f} % · "
                                     f"avisos pendientes {self._pendientes()}  ")
        self.combo.setItemText(self.combo.currentIndex(), self._etiqueta_sesion(self.sesiones[self.combo.currentIndex()]))
        for boton, valor in ((self.boton_filtro, self.filtrada and self.modo == "16k"),
                             (self.boton_48k, self.modo == "48k"), (self.boton_norma, self.normalizar),
                             (self.boton_seguir, self.continuo)):
            boton.setChecked(valor)
        self.boton_seguir.setText(f"Seguir: {'continuo' if self.continuo else 'por páginas'} (P)")

    def _ganancia_db(self):
        return float(self.config.get("nivel_objetivo_dbfs", -26.0)) - self.audio.nivel_voz

    def _tramo_actual(self, t=None):
        t = self.cursor_s if t is None else t
        r = self.rev.tramos
        dentro = r[(r.inicio_s <= t) & (r.fin_s > t)]
        return dentro.index[-1] if len(dentro) else None

    def _actualizar_info(self):
        i = self._tramo_actual()
        self._tramo_mostrado = i
        partes = []
        if i is None:
            partes.append(f"<b>{self.cursor_s:.2f} s</b> · fuera de los tramos (hueco)")
        else:
            t = self.rev.tramos.loc[i]
            texto = f" · «{t.texto}»" if t.texto and t.tipo in ("frase", "calibracion") else (
                f" · {t.texto}" if t.texto else "")
            partes.append(f"<b>{t.tipo}</b> {t.estilo}{texto}<br>{t.inicio_s:.2f}–{t.fin_s:.2f} s · estado "
                          f"<b>{t.estado}</b> · {'revisado' if int(t.revisado) else 'sin revisar'}")
            if pd.notna(t.fila_frases):
                d = self.audio.tramos_det[self.audio.tramos_det.fila_frases == int(t.fila_frases)]
                if len(d) and pd.notna(d.iloc[0].snr_estimada_db):
                    partes.append(f"SNR estimada {d.iloc[0].snr_estimada_db:.0f} dB · nivel activo "
                                  f"{d.iloc[0].nivel_activo_dbfs:.0f} dBFS")
            av = self.audio.avisos[(self.audio.avisos.fin_s >= t.inicio_s) & (self.audio.avisos.inicio_s <= t.fin_s)]
            if len(av):
                partes.append("Avisos aquí: " + ", ".join(
                    f"<span style='color:{COLOR_DETECTOR.get(x.detector, '#000')}'>"
                    f"{NOMBRE_DETECTOR.get(x.detector, x.detector)}</span>"
                    for x in av.drop_duplicates("detector").itertuples()))
        if self.sel:
            partes.append(f"Selección: {self.sel[0]:.2f}–{self.sel[1]:.2f} s ({self.sel[1] - self.sel[0]:.2f} s)")
        c = self.rev.clases()
        aqui = c[(c.inicio_s <= self.cursor_s) & (c.fin_s > self.cursor_s)]
        if len(aqui):
            x = aqui.iloc[0]
            partes.append(f"Nivel C aquí: <b>{x.clase.replace('_', ' ')}</b>{' · ' + x.marca if x.marca else ''}")
        partes.append(f"<span style='color:#777'>Piso {self.audio.piso:.1f} dBFS · nivel de voz "
                      f"{self.audio.nivel_voz:.1f} dBFS · revisa: {self.usuario}</span>")
        self.info.setText("<br>".join(partes))

    # ------------------------------------------------------------- avisos y su validación
    def _estado_avisos(self):
        """Estado de revisión de cada aviso: pendiente, correcto, no_es_asi o no_exige (bienvenida y plática)."""
        estados, textos = [], []
        v = self.rev.veredictos
        for x in self.audio.avisos.itertuples():
            i = self.rev.buscar_veredicto(x.detector, x.inicio_s, x.fin_s)
            if i is not None:
                veredicto, que = v.at[i, "veredicto"], v.at[i, "que_es"]
                estados.append(veredicto)
                marca = "✓" if veredicto == "correcto" else "✗"
                nota = f": {v.at[i, 'nota']}" if v.at[i, "nota"] else ""
                textos.append(f"{marca} {NOMBRE_QUE_ES.get(que, que)}{nota}")
            elif x.zona in rd.ZONAS_SIN_VEREDICTO:
                estados.append("no_exige")
                textos.append("no exige")
            else:
                estados.append("pendiente")
                textos.append("pendiente")
        self.estados_avisos = pd.Series(estados, index=self.audio.avisos.index, dtype=object)
        self.textos_avisos = pd.Series(textos, index=self.audio.avisos.index, dtype=object)

    def _pendientes(self):
        return int((self.estados_avisos == "pendiente").sum()) if hasattr(self, "estados_avisos") else 0

    def _llenar_avisos(self):
        if self.audio is None:
            return
        self._estado_avisos()
        d = self.filtro_avisos.currentData()
        av = self.audio.avisos
        if d == "pendientes":
            av = av[self.estados_avisos == "pendiente"]
        elif d is not None:
            av = av[av.detector == d]
        self.avisos_visibles = av
        self.tabla.setUpdatesEnabled(False)
        self.tabla.setRowCount(len(av))
        fila_actual = None
        for fila, (k, x) in enumerate(av.iterrows()):
            valores = (f"{x.inicio_s:.2f}", NOMBRE_DETECTOR.get(x.detector, x.detector), x.zona,
                       "" if pd.isna(x.valor) else f"{x.valor:g}", self.textos_avisos[k], str(x.detalle))
            for col, texto in enumerate(valores):
                item = QtWidgets.QTableWidgetItem(texto)
                if col == 1:
                    item.setForeground(QtGui.QBrush(QtGui.QColor(COLOR_DETECTOR.get(x.detector, "#000000"))))
                if col == 4:
                    item.setForeground(QtGui.QBrush(QtGui.QColor(COLOR_REVISION[self.estados_avisos[k]])))
                self.tabla.setItem(fila, col, item)
            if k == self.aviso_actual:
                fila_actual = fila
        for col in range(5):              # la columna del detalle se estira sola
            self.tabla.resizeColumnToContents(col)
        self.tabla.setUpdatesEnabled(True)
        if fila_actual is not None:
            self.tabla.selectRow(fila_actual)
        a = self.audio.avisos
        colores = [pg.mkBrush(COLOR_DETECTOR.get(x, "#000000")) for x in a.detector]
        orden = {k: n for n, k in enumerate(COLOR_DETECTOR)}
        alto = self.audio.piso + 2
        self.avisos_general.setData(a.inicio_s.to_numpy(), [alto - orden.get(x, 0) for x in a.detector], brush=colores,
                                    pen=None)
        tope = self.g_nivel.viewRange()[1][1] - 2
        tamaños = np.where(self.estados_avisos.to_numpy() == "pendiente", 11, 7)
        self.marcas_avisos.setData(a.inicio_s.to_numpy(), np.full(len(a), tope), brush=colores, pen=None,
                                   size=tamaños)
        self._mostrar_aviso_actual()

    def _mostrar_aviso_actual(self):
        if self.aviso_actual is None or self.aviso_actual not in self.audio.avisos.index:
            self.aviso_actual = None
            self.banda_aviso.hide()
            self.etiqueta_aviso.setText("<span style='color:#777'>Sin aviso elegido: Shift+→ o clic en la tabla. "
                                        "Los de la bienvenida y la plática final no exigen veredicto.</span>")
            return
        x = self.audio.avisos.loc[self.aviso_actual]
        self.banda_aviso.setRegion((x.inicio_s, max(x.fin_s, x.inicio_s + 0.05)))
        self.banda_aviso.show()
        valor = "" if pd.isna(x.valor) else f" ({x.valor:g})"
        self.etiqueta_aviso.setText(
            f"Aviso: <b style='color:{COLOR_DETECTOR.get(x.detector, '#000')}'>"
            f"{NOMBRE_DETECTOR.get(x.detector, x.detector)}</b>{valor} · {x.inicio_s:.2f}–{x.fin_s:.2f} s · "
            f"{x.detalle} · <b style='color:{COLOR_REVISION[self.estados_avisos[self.aviso_actual]]}'>"
            f"{self.textos_avisos[self.aviso_actual]}</b>")

    def _ir_a_aviso(self, k, tocar=False):
        self.aviso_actual = k
        x = self.audio.avisos.loc[k]
        fin = max(x.fin_s, x.inicio_s + 0.5)
        self._mostrar_aviso_actual()
        if k in self.avisos_visibles.index:
            self.tabla.selectRow(self.avisos_visibles.index.get_loc(k))
        if tocar:
            self._ver(x.inicio_s, fin, tocar=False)
            self._tocar(max(0.0, x.inicio_s - 0.5), fin + 0.5)
        else:
            self._ver(x.inicio_s, fin)
        self.setFocus()

    def _aviso_vecino(self, paso):
        av = self.avisos_visibles.sort_values("inicio_s")
        ref = self.audio.avisos.loc[self.aviso_actual].inicio_s if self.aviso_actual is not None else self.cursor_s
        if self.aviso_actual is not None:
            av = av[av.index != self.aviso_actual]
        cand = av[av.inicio_s >= ref] if paso > 0 else av[av.inicio_s <= ref]
        if len(cand):
            self._ir_a_aviso(cand.index[0] if paso > 0 else cand.index[-1])
        else:
            self.statusBar().showMessage("No hay más avisos en esa dirección (con el filtro actual).", 3000)

    def _siguiente_pendiente(self):
        av = self.avisos_visibles.sort_values("inicio_s")
        ref = self.audio.avisos.loc[self.aviso_actual].inicio_s if self.aviso_actual is not None else self.cursor_s
        pend = av[(self.estados_avisos.reindex(av.index) == "pendiente") & (av.inicio_s >= ref)]
        if not len(pend):
            pend = av[self.estados_avisos.reindex(av.index) == "pendiente"]
        if len(pend):
            self._ir_a_aviso(pend.index[0])
        else:
            self.statusBar().showMessage("Sin avisos pendientes de veredicto (con el filtro actual).", 5000)

    def _aviso_vigente(self):
        """El aviso elegido; si no hay, el que esté bajo el cursor."""
        if self.aviso_actual is not None:
            return self.audio.avisos.loc[self.aviso_actual]
        a = self.audio.avisos
        aqui = a[(a.inicio_s - 0.1 <= self.cursor_s) & (a.fin_s + 0.1 >= self.cursor_s)]
        if len(aqui):
            pend = aqui[self.estados_avisos.reindex(aqui.index) == "pendiente"]
            self.aviso_actual = (pend if len(pend) else aqui).index[0]
            return self.audio.avisos.loc[self.aviso_actual]
        self.statusBar().showMessage("Elige un aviso: Shift+→, o clic en la tabla.", 4000)
        return None

    def _intervalo_aviso(self, x):
        """Dónde se aplica lo que se elija: la selección si se cruza con el aviso, y si no, el intervalo del aviso
        (mínimo 0.1 s)."""
        if self.sel and self.sel[0] <= x.fin_s and self.sel[1] >= x.inicio_s:
            return self.sel
        a, b = float(x.inicio_s), float(x.fin_s)
        if b - a < 0.1:
            c = (a + b) / 2
            a, b = max(0.0, c - 0.05), c + 0.05
        return a, b

    def _correcto(self):
        x = self._aviso_vigente()
        if x is None:
            return
        if x.detector == "actividad_sin_voz":
            menu = QtWidgets.QMenu(self)
            menu.addSection("¿Qué ruido es?")
            for c in rd.CATEGORIAS_RUIDO:
                accion(menu, NOMBRE_CATEGORIA[c], lambda c=c: self._veredicto("correcto", c))
            menu.exec(QtGui.QCursor.pos())
        elif x.detector in CATEGORIA_DE_DETECTOR:
            self._veredicto("correcto", CATEGORIA_DE_DETECTOR[x.detector])
        else:
            self._veredicto("correcto", "confirmado")

    def _no_es_asi(self):
        x = self._aviso_vigente()
        if x is None:
            return
        menu = QtWidgets.QMenu(self)
        menu.addSection("¿Qué es en realidad?")
        for que in ("nada", "habla", "otra_persona", "risa", "respiracion"):
            accion(menu, NOMBRE_QUE_ES[que], lambda que=que: self._veredicto("no_es_asi", que))
        ruido = menu.addMenu("Ruido de otro tipo")
        for c in rd.CATEGORIAS_RUIDO:
            accion(ruido, NOMBRE_CATEGORIA[c], lambda c=c: self._veredicto("no_es_asi", c))
        accion(menu, NOMBRE_QUE_ES["otro"], self._veredicto_otro)
        menu.exec(QtGui.QCursor.pos())

    def _veredicto_otro(self):
        nota, ok = QtWidgets.QInputDialog.getText(self, "Otro", "¿Qué es? (se guarda como nota del aviso)")
        if ok and nota.strip():
            self._veredicto("no_es_asi", "otro", nota.strip())

    def _veredicto(self, veredicto, que_es, nota=""):
        x = self._aviso_vigente()
        if x is None:
            return
        a, b = self._intervalo_aviso(x)
        self._antes_de_cambiar()
        if que_es in rd.HABLANTES:
            self.rev.marcar_habla(a, b, que_es, self.usuario)
        elif que_es in rd.MARCAS:
            self.rev.marcar(a, b, que_es, self.usuario)
        elif que_es in rd.CATEGORIAS_RUIDO:
            self.rev.agregar_evento(a, b, que_es, self.audio.nivel_sobre_piso(a, b), self.usuario,
                                    nota=f"aviso {x.detector}")
        self.rev.dar_veredicto(x.detector, x.inicio_s, x.fin_s, self.audio.corte, veredicto, que_es, self.usuario, nota)
        self._poner_seleccion(None, None)
        self._guardar()
        self.statusBar().showMessage(f"Aviso {NOMBRE_DETECTOR.get(x.detector, x.detector)}: "
                                     f"{'correcto' if veredicto == 'correcto' else 'no es así'} · "
                                     f"{NOMBRE_QUE_ES.get(que_es, que_es)}", 4000)
        self._siguiente_pendiente()

    # ------------------------------------------------------------- cursor y selección
    def _actualizar_cursor(self):
        for c in self.cursores:
            c.setPos(self.cursor_s)

    def _poner_cursor(self, t, info=True):
        self.cursor_s = float(min(max(0.0, t), self.audio.duracion))
        self._actualizar_cursor()
        if info:
            self._actualizar_info()

    def _poner_seleccion(self, a, b, info=True):
        if a is None:
            self.sel = None
            for s in self.seleccion:
                s.hide()
        else:
            a, b = sorted((max(0.0, a), min(self.audio.duracion, b)))
            self.sel = (a, b)
            for s in self.seleccion:
                s.blockSignals(True)
                s.setRegion((a, b))
                s.show()
                s.blockSignals(False)
        if info:
            self._actualizar_info()

    def _mover_seleccion(self, region):
        a, b = region.getRegion()
        self.sel = (a, b)
        for s in self.seleccion:
            if s is not region:
                s.blockSignals(True)
                s.setRegion((a, b))
                s.blockSignals(False)

    def _sel_inicio(self):
        self._poner_seleccion(self.cursor_s, self.sel[1] if self.sel else self.cursor_s + 1)

    def _sel_fin(self):
        self._poner_seleccion(self.sel[0] if self.sel else max(0, self.cursor_s - 1), self.cursor_s)

    def _escape(self):
        self._poner_seleccion(None, None)
        self.elegido = None
        self.aviso_actual = None
        self._mostrar_aviso_actual()
        self.tabla.clearSelection()
        self._dibujar_carriles()

    def _clic(self, ev):
        if self.audio is None:
            return
        pos = ev.scenePos()
        if ev.button() == QtCore.Qt.MouseButton.LeftButton and self.g_general.vb.sceneBoundingRect().contains(pos):
            t = self.g_general.vb.mapSceneToView(pos).x()
            ancho = np.diff(self.g_espectro.viewRange()[0])[0]
            self.g_espectro.setXRange(t - ancho / 2, t + ancho / 2, padding=0)
            self._poner_cursor(t)
            if self.reproductor.sonando():
                self._tocar(t)
            return
        if ev.isAccepted():   # clic sobre un elemento de un carril: ya lo atendió
            return
        for g in (self.g_espectro, self.g_nivel, self.g_carriles):
            if g.vb.sceneBoundingRect().contains(pos):
                t = g.vb.mapSceneToView(pos).x()
                if ev.button() == QtCore.Qt.MouseButton.RightButton:
                    self._menu_general(t, ev.screenPos().toPoint())
                elif ev.button() == QtCore.Qt.MouseButton.LeftButton:
                    if ev.modifiers() & QtCore.Qt.KeyboardModifier.ShiftModifier:
                        self._poner_seleccion(self.cursor_s, t)
                    else:
                        self.elegido = None
                        self._poner_cursor(t)
                        if self.reproductor.sonando():
                            self._tocar(t)
                        self._dibujar_carriles()
                return

    def _elegir(self, region):
        self.elegido = region.clave
        a, _ = region.getRegion()
        self._poner_cursor(a)
        self._dibujar_carriles()

    # ------------------------------------------------------------- menús del clic derecho
    def _menu_general(self, t, pos):
        dentro_sel = self.sel is not None and self.sel[0] <= t <= self.sel[1]
        if not dentro_sel:
            self._poner_cursor(t)
        hay = self.sel is not None
        m = QtWidgets.QMenu(self)
        accion(m, "Reproducir desde aquí\tEspacio", lambda: (self._poner_cursor(t), self._tocar(t)))
        accion(m, "Reproducir la selección\tT", self._tocar_tramo, hay)
        m.addSeparator()
        sub = m.addMenu("Marcar la selección como")
        sub.setEnabled(hay)
        accion(sub, "Habla del sujeto\tS", lambda: self._marcar_habla("habla", *self.sel))
        accion(sub, "Otra persona\tO", lambda: self._marcar_habla("otra_persona", *self.sel))
        accion(sub, "Risa\tR", lambda: self._marcar("risa"))
        accion(sub, "Respiración\tShift+R", lambda: self._marcar("respiracion"))
        sub = m.addMenu("Evento de ruido en la selección")
        sub.setEnabled(hay)
        for n, c in enumerate(rd.CATEGORIAS_RUIDO, 1):
            accion(sub, f"{NOMBRE_CATEGORIA[c]}\t{n}", lambda n=n: self._evento(n))
        accion(m, "Tramo nuevo con la selección\tA", self._agregar_tramo, hay)
        accion(m, "Borrar lo marcado del nivel C en la selección\tSupr", self._borrar_seleccion, hay)
        if not hay:
            m.addSection("Para marcar: selecciona con [ ] o Shift+clic")
        m.addSeparator()
        i = self._tramo_actual(t)
        sub = m.addMenu("Tramo bajo el cursor")
        sub.setEnabled(i is not None)
        accion(sub, "Válido\tV", lambda: self._estado_tramo("valido", i))
        accion(sub, "Contaminado\tC", lambda: self._estado_tramo("contaminado", i))
        accion(sub, "Descartado\tD", lambda: self._estado_tramo("descartado", i))
        accion(sub, "Revisado\tEnter", lambda: self._marcar_revisado(i))
        m.exec(pos)

    def _menu_elemento(self, region, pos):
        self._elegir(region)
        tipo, k = region.clave
        a, b = sorted(region.getRegion())
        m = QtWidgets.QMenu(self)
        nombre = {"A": "Tramo", "B": "Evento", "habla": "Habla marcada", "marca": "Marca"}[tipo]
        m.addSection(nombre)
        accion(m, "Reproducir", lambda: self._tocar(a, b))
        accion(m, "Seleccionar su intervalo", lambda: self._poner_seleccion(a, b))
        if tipo == "A":
            accion(m, "Válido\tV", lambda: self._estado_tramo("valido"))
            accion(m, "Contaminado\tC", lambda: self._estado_tramo("contaminado"))
            accion(m, "Descartado\tD", lambda: self._estado_tramo("descartado"))
            accion(m, "Revisado\tEnter", lambda: self._marcar_revisado(k))
        elif tipo == "B":
            sub = m.addMenu("Cambiar la categoría")
            for c in rd.CATEGORIAS_RUIDO:
                accion(sub, NOMBRE_CATEGORIA[c], lambda c=c: self._cambiar_categoria(k, c))
        elif tipo == "habla":
            otra = "otra_persona" if self.rev.habla[k].clase == "habla" else "habla"
            accion(m, f"Cambiar a {'otra persona' if otra == 'otra_persona' else 'habla del sujeto'}",
                   lambda: self._cambiar_hablante(k, otra))
        borrable = not (tipo == "A" and pd.notna(self.rev.tramos.at[k, "fila_frases"]))
        accion(m, "Borrar\tSupr" if borrable else "Borrar (los de frases.csv se descartan con D)", self._borrar,
               borrable)
        m.exec(pos)

    # ------------------------------------------------------------- cambios en la revisión
    def _antes_de_cambiar(self):
        self.deshacer.append(self.rev.copia())
        del self.deshacer[:-50]
        if self.rev.estado.get("estado", "sin_revisar") == "sin_revisar":
            self.rev.cambiar_estado("en_revision", self.usuario)

    def _guardar(self):
        self.rev.guardar(corte_hz=self.audio.corte, normalizacion="sesion" if self.normalizar else "ninguna")
        self._dibujar_carriles()
        self._llenar_avisos()
        self._actualizar_modo()
        self._actualizar_info()

    def _region_movida(self, region):
        a, b = sorted(region.getRegion())
        tipo, k = region.clave
        self._antes_de_cambiar()
        if tipo == "A":
            self.rev.editar_tramo(k, self.usuario, inicio_s=round(a, 3), fin_s=round(b, 3))
        elif tipo == "B":
            self.rev.eventos.at[k, "inicio_s"], self.rev.eventos.at[k, "fin_s"] = round(a, 3), round(b, 3)
            self.rev.eventos.at[k, "intensidad_db"] = round(self.audio.nivel_sobre_piso(a, b), 1)
            self.rev.eventos.at[k, "autor"], self.rev.eventos.at[k, "fecha"] = self.usuario, rd.ahora()
        elif tipo == "habla":
            iv = self.rev.habla[k]
            iv.inicio_s, iv.fin_s, iv.autor, iv.fecha, iv.origen = a, b, self.usuario, rd.ahora(), "manual"
            self.rev._unir_iguales(self.rev.habla)
        elif tipo == "marca":
            iv = self.rev.marcas[k]
            iv.inicio_s, iv.fin_s, iv.autor, iv.fecha = a, b, self.usuario, rd.ahora()
            self.rev._unir_iguales(self.rev.marcas)
        self.elegido = None
        QtCore.QTimer.singleShot(0, self._guardar)   # no borrar la región mientras todavía procesa el arrastre

    def _con_seleccion(self, que):
        if not self.sel or self.sel[1] - self.sel[0] < 0.01:
            self.statusBar().showMessage(f"Para {que}, primero selecciona un intervalo ([ y ], o Shift+clic).", 4000)
            return False
        return True

    def _marcar_habla(self, clase, a, b):
        self._antes_de_cambiar()
        self.rev.marcar_habla(a, b, clase, self.usuario)
        self._guardar()

    def _empezar_hablante(self, clase):
        """S u O (tecla o botón) presionada: mientras suena, empieza a marcar; sin sonido, marca la selección."""
        if self.reproductor.sonando():
            self.tecla_inicio[clase] = self.reproductor.posicion()
        elif self._con_seleccion("marcar habla sin reproducir"):
            self._marcar_habla(clase, *self.sel)

    def _terminar_hablante(self, clase):
        inicio = self.tecla_inicio.pop(clase, None)
        if inicio is not None:
            self._marcar_habla(clase, inicio, self.reproductor.posicion())
            self._poner_seleccion(None, None)

    def _cambiar_hablante(self, k, clase):
        self._antes_de_cambiar()
        iv = self.rev.habla[k]
        iv.clase, iv.autor, iv.fecha, iv.origen = clase, self.usuario, rd.ahora(), "manual"
        self.rev._unir_iguales(self.rev.habla)
        self.elegido = None
        self._guardar()

    def _cambiar_categoria(self, k, categoria):
        self._antes_de_cambiar()
        self.rev.eventos.at[k, "categoria"] = categoria
        self.rev.eventos.at[k, "autor"], self.rev.eventos.at[k, "fecha"] = self.usuario, rd.ahora()
        self._guardar()

    def _marcar(self, marca):
        if self._con_seleccion(f"marcar {marca}"):
            self._antes_de_cambiar()
            self.rev.marcar(*self.sel, marca, self.usuario)
            self._guardar()

    def _evento(self, n):
        if self._con_seleccion("crear un evento"):
            categoria = rd.CATEGORIAS_RUIDO[n - 1]
            self._antes_de_cambiar()
            self.rev.agregar_evento(*self.sel, categoria, self.audio.nivel_sobre_piso(*self.sel), self.usuario)
            self._guardar()
            self.statusBar().showMessage(f"Evento {categoria} agregado.", 3000)

    def _agregar_tramo(self):
        if self._con_seleccion("agregar un tramo"):
            self._antes_de_cambiar()
            self.rev.agregar_tramo(*self.sel, self.usuario)
            self._guardar()

    def _estado_tramo(self, estado, i=None):
        if i is None:
            i = self.elegido[1] if self.elegido is not None and self.elegido[0] == "A" else self._tramo_actual()
        if i is None:
            self.statusBar().showMessage("El cursor no está en ningún tramo.", 3000)
            return
        self._antes_de_cambiar()
        self.rev.editar_tramo(i, self.usuario, estado=estado, revisado=1)
        self._guardar()

    def _marcar_revisado(self, i):
        if i is not None:
            self._antes_de_cambiar()
            self.rev.editar_tramo(i, self.usuario, revisado=1)
            self._guardar()

    def _revisado_y_siguiente(self):
        self._marcar_revisado(self._tramo_actual())
        self._tramo_vecino(+1)

    def _borrar(self):
        if self.elegido is None:
            if self.sel:
                self._borrar_seleccion()
            return
        tipo, k = self.elegido
        if tipo == "A" and pd.notna(self.rev.tramos.at[k, "fila_frases"]):
            self.statusBar().showMessage("Los tramos de frases.csv no se borran: márcalo como descartado (D).", 5000)
            return
        self._antes_de_cambiar()
        if tipo == "B":
            self.rev.eventos = self.rev.eventos.drop(index=k).reset_index(drop=True)
        elif tipo == "habla":
            del self.rev.habla[k]
        elif tipo == "marca":
            del self.rev.marcas[k]
        elif tipo == "A":
            self.rev.tramos = self.rev.tramos.drop(index=k).reset_index(drop=True)
        self.elegido = None
        self._guardar()

    def _borrar_seleccion(self):
        if self._con_seleccion("borrar lo marcado"):
            self._antes_de_cambiar()
            self.rev.borrar_habla(*self.sel)
            self.rev.borrar_marcas(*self.sel)
            self._guardar()

    def _deshacer(self):
        if not self.deshacer:
            self.statusBar().showMessage("No hay nada que deshacer.", 2000)
            return
        self.rev = self.deshacer.pop()
        self.elegido = None
        self._guardar()

    def _terminar(self):
        faltan = []
        if self.rev.avance() < 1:
            faltan.append(f"{100 * (1 - self.rev.avance()):.0f} % de los tramos sin marcar como revisados")
        if self._pendientes():
            faltan.append(f"{self._pendientes()} avisos sin veredicto")
        if faltan:
            r = QtWidgets.QMessageBox.question(self, "Terminar revisión",
                                               "Quedan " + " y ".join(faltan) + ". ¿Terminar de todos modos?")
            if r != QtWidgets.QMessageBox.StandardButton.Yes:
                return
        self._antes_de_cambiar()
        self.rev.cambiar_estado("revisada", self.usuario)
        self._guardar()

    def _aprobar(self):
        if self.rev.estado.get("estado") != "revisada":
            QtWidgets.QMessageBox.information(self, "Visto bueno", "Primero hay que terminar la revisión.")
            return
        quien = [h["quien"] for h in self.rev.estado.get("historial", []) if h["estado"] == "revisada"]
        if quien and quien[-1] == self.usuario:
            r = QtWidgets.QMessageBox.question(self, "Visto bueno", "El visto bueno lo da quien no hizo la primera "
                                               "revisión. ¿Darlo de todos modos?")
            if r != QtWidgets.QMessageBox.StandardButton.Yes:
                return
        self._antes_de_cambiar()
        self.rev.cambiar_estado("aprobada", self.usuario)
        self._guardar()

    # ------------------------------------------------------------- navegación
    def _ver(self, a, b, cursor=None, tocar=True):
        """Muestra [a, b] y pone ahí el cursor; si está sonando, sigue sonando desde ahí."""
        margen = max(1.0, (b - a) * 0.15)
        ancho = max(np.diff(self.g_espectro.viewRange()[0])[0], b - a + 2 * margen) if b - a < 60 else b - a + 2
        if self.continuo and self.reproductor.sonando():
            inicio = a - ancho * CURSOR_FIJO
        else:
            inicio = (a + b) / 2 - ancho / 2
        self.g_espectro.setXRange(inicio, inicio + ancho, padding=0)
        self._poner_cursor(a if cursor is None else cursor)
        if tocar and self.reproductor.sonando():
            self._tocar(self.cursor_s)

    def _tramo_vecino(self, paso):
        r = self.rev.tramos.sort_values("inicio_s")
        if paso > 0:
            sig = r[r.inicio_s > self.cursor_s + 1e-3]
            t = sig.iloc[0] if len(sig) else None
        else:
            ant = r[r.inicio_s < self.cursor_s - 1e-3]
            actual = self._tramo_actual()
            if actual is not None and r.loc[actual].inicio_s < self.cursor_s - 1e-3:
                ant = ant[ant.index != actual] if self.cursor_s - r.loc[actual].inicio_s < 0.5 else ant.loc[[actual]]
            t = ant.iloc[-1] if len(ant) else None
        if t is not None:
            self._ver(t.inicio_s, t.fin_s)

    def _zoom(self, factor):
        a, b = self.g_espectro.viewRange()[0]
        c = self.cursor_s if a <= self.cursor_s <= b else (a + b) / 2
        self.g_espectro.setXRange(c - (c - a) * factor, c + (b - c) * factor, padding=0)

    def _recorrer(self, fraccion):
        a, b = self.g_espectro.viewRange()[0]
        d = (b - a) * fraccion
        self.g_espectro.setXRange(a + d, b + d, padding=0)

    def _reiniciar(self):
        """Volver al tiempo 0 (si está sonando, sigue sonando desde ahí)."""
        a, b = self.g_espectro.viewRange()[0]
        self.g_espectro.setXRange(0, b - a, padding=0)
        self._poner_cursor(0.0)
        if self.reproductor.sonando():
            self._tocar(0.0)

    # ------------------------------------------------------------- reproducción
    def _tocar(self, inicio, fin=None):
        senal, sr = self.audio.senal(self.modo, self.filtrada)
        ganancia = 10 ** (self._ganancia_db() / 20) if self.normalizar else 1.0
        try:
            self.reproductor.tocar(senal, sr, inicio, fin, ganancia)
            self.boton_tocar.setText("⏸ Pausa (Espacio)")
        except Exception as e:   # salida de audio ocupada o no disponible
            self.statusBar().showMessage(f"No se pudo reproducir: {e}", 6000)

    def _seguir_reproduccion(self):
        if self.audio is None:
            return
        if not self.reproductor.sonando():
            if self._sonaba:        # terminó solo: el cursor se queda donde acabó
                self._sonaba = False
                self.boton_tocar.setText("▶ Reproducir (Espacio)")
                self._poner_cursor(self.reproductor.posicion())
            return
        self._sonaba = True
        t = self.reproductor.posicion()
        self._poner_cursor(t, info=False)
        a, b = self.g_espectro.viewRange()[0]
        ancho = b - a
        if self.continuo:
            self.g_espectro.setXRange(t - ancho * CURSOR_FIJO, t + ancho * (1 - CURSOR_FIJO), padding=0)
        elif t > b or t < a:
            self.g_espectro.setXRange(t - ancho * 0.05, t + ancho * 0.95, padding=0)
        if self._tramo_actual() != self._tramo_mostrado:
            self._actualizar_info()
        for inicio in self.tecla_inicio.values():   # marcando con S u O mantenida: mostrar lo que se va marcando
            self._poner_seleccion(inicio, t, info=False)

    def _alternar(self, que):
        sonaba = self.reproductor.sonando()
        t = self.reproductor.posicion() if sonaba else self.cursor_s
        if que == "filtro":
            self.filtrada = not self.filtrada
            if self.modo == "48k":
                self.modo = "16k"
        elif que == "frecuencia":
            self.modo = "16k" if self.modo == "48k" else "48k"
        elif que == "normalizacion":
            self.normalizar = not self.normalizar
        elif que == "seguir":
            self.continuo = not self.continuo
            self.local["continuo"] = self.continuo
            guardar_local(self.local)
        self._actualizar_modo()
        a, b = self.g_espectro.viewRange()[0]
        self._asegurar_espectro(a, b)
        if sonaba and que != "seguir":
            self._tocar(t)

    def _espacio(self):
        if self.reproductor.sonando():
            self.reproductor.detener()
            self.boton_tocar.setText("▶ Reproducir (Espacio)")
            self._poner_cursor(self.reproductor.posicion())
        else:
            self._tocar(self.cursor_s)

    def _tocar_tramo(self):
        if self.sel:
            a, b = self.sel
        else:
            i = self._tramo_actual()
            if i is None:
                return
            a, b = self.rev.tramos.loc[i, ["inicio_s", "fin_s"]]
        self._poner_cursor(a)
        self._tocar(a, b)

    # ------------------------------------------------------------- teclado
    def eventFilter(self, objeto, ev):
        tipo = ev.type()
        if tipo not in (QtCore.QEvent.Type.KeyPress, QtCore.QEvent.Type.KeyRelease) or self.rev is None:
            return False
        if QtWidgets.QApplication.activePopupWidget() is not None or not self.isActiveWindow():
            return False     # un menú abierto o un diálogo: las teclas son suyas
        foco = QtWidgets.QApplication.focusWidget()
        if isinstance(foco, (QtWidgets.QSpinBox, QtWidgets.QLineEdit)):
            return False
        if tipo == QtCore.QEvent.Type.KeyPress:
            return self._tecla(ev)
        return self._soltar(ev)

    def _tecla(self, ev):
        k, mod = ev.key(), ev.modifiers()
        K = QtCore.Qt.Key
        shift = bool(mod & QtCore.Qt.KeyboardModifier.ShiftModifier)
        ctrl = bool(mod & QtCore.Qt.KeyboardModifier.ControlModifier)
        if k in (K.Key_S, K.Key_O) and not ctrl:
            if not ev.isAutoRepeat():
                self._empezar_hablante("habla" if k == K.Key_S else "otra_persona")
            return True
        if ev.isAutoRepeat() and k not in (K.Key_Left, K.Key_Right, K.Key_Up, K.Key_Down):
            return True
        if ctrl:
            if k == K.Key_Z:
                self._deshacer()
            elif k in (K.Key_Left, K.Key_Right):
                self._recorrer(-0.8 if k == K.Key_Left else 0.8)
            else:
                return False
            return True
        acciones = {
            K.Key_Space: self._espacio,
            K.Key_T: self._tocar_tramo,
            K.Key_Home: self._reiniciar,
            K.Key_P: lambda: self._alternar("seguir"),
            K.Key_Left: lambda: self._aviso_vecino(-1) if shift else self._tramo_vecino(-1),
            K.Key_Right: lambda: self._aviso_vecino(+1) if shift else self._tramo_vecino(+1),
            K.Key_Up: lambda: self._zoom(0.7),
            K.Key_Down: lambda: self._zoom(1 / 0.7),
            K.Key_BracketLeft: self._sel_inicio,
            K.Key_BracketRight: self._sel_fin,
            K.Key_Escape: self._escape,
            K.Key_R: lambda: self._marcar("respiracion" if shift else "risa"),
            K.Key_A: self._agregar_tramo,
            K.Key_V: lambda: self._estado_tramo("valido"),
            K.Key_C: lambda: self._estado_tramo("contaminado"),
            K.Key_D: lambda: self._estado_tramo("descartado"),
            K.Key_Return: self._revisado_y_siguiente,
            K.Key_Enter: self._revisado_y_siguiente,
            K.Key_Y: self._correcto,
            K.Key_X: self._no_es_asi,
            K.Key_F: lambda: self._alternar("filtro"),
            K.Key_G: lambda: self._alternar("frecuencia"),
            K.Key_N: lambda: self._alternar("normalizacion"),
            K.Key_Delete: self._borrar,
            K.Key_F1: self._ayuda,
        }
        for n, tecla in enumerate((K.Key_1, K.Key_2, K.Key_3, K.Key_4, K.Key_5), 1):
            acciones[tecla] = (lambda n=n: self._evento(n))
        if k in acciones:
            acciones[k]()
            return True
        return False

    def _soltar(self, ev):
        K = QtCore.Qt.Key
        if ev.isAutoRepeat() or ev.key() not in (K.Key_S, K.Key_O):
            return False
        self._terminar_hablante("habla" if ev.key() == K.Key_S else "otra_persona")
        return True

    def _ayuda(self):
        QtWidgets.QMessageBox.information(
            self, "Teclas", "<pre>" + __doc__.split("Teclas (F1 las muestra en la herramienta):")[1] + "</pre>")

    def closeEvent(self, ev):
        self.reproductor.cerrar()
        if self.rev is not None:
            self.local["posiciones"][self.rev.sesion] = self.cursor_s
            guardar_local(self.local)
        super().closeEvent(ev)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--sesion", help="código o carpeta de la sesión que se abre primero (p. ej. P07)")
    args = parser.parse_args()
    print(det.rutas_datos.describir())
    app = QtWidgets.QApplication(sys.argv)
    ventana = Revisor(args.sesion)
    ventana.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

"""Herramienta de validación de los pedazos de las sesiones de voz (Obj. 3, §4.4, §4.9 y §4.11).

Hecho por Claude con la especificación del autor (2026-12-18; pasado a la validación de pedazos el 2026-12-23).
cortes.py parte cada sesión en pedazos con una clase propuesta (revisiones/<sesión>/cortes.csv). Aquí solo se escucha
cada pedazo y se le da el visto bueno, o se corrige:
  - la clase: voz del participante, voz de otra persona, ruido o descartar;
  - si está contaminado (se oye algo encima: otra voz, un golpe, ruido fuerte);
  - sus límites (arrastrando los bordes del pedazo actual), o partirlo en el cursor, o unirlo con el siguiente.
Con el visto bueno pasa solo al siguiente pedazo sin validar y lo reproduce: no hay que escuchar los silencios entre
pedazos ni esperar a que termine uno para seguir.
Lee el audio de BD_VOZ/<sesión>/ (Datos/BD_VOZ en C:; Avances/rutas_datos.py) y guarda en revisiones/<sesión>/
(cortes.csv y estado.json; solo etiquetas y tiempos) en cada cambio. El corte del pasa-altas que se elige en la barra
se queda en revisiones/config.json para las siguientes sesiones (§4.4); arriba se indica con qué corte se hicieron
los pedazos de la sesión (cortes.json).

Uso:  python Avances/obj3_base_de_datos/revisor_sesiones.py [--sesion P07]

Teclas (F1 las muestra en la herramienta):
  Enter           visto bueno al pedazo (con la clase que tiene) y pasar al siguiente sin validar
  1 2 3 4         clase del pedazo: 1 voz del participante, 2 voz de otra persona, 3 ruido, 4 descartar
                  (queda validado; Enter pasa al siguiente)
  C               contaminado sí o no (también lo valida)
  E               escribir una nota del pedazo
  X               partir el pedazo en el cursor (las dos mitades quedan sin validar)
  U               unir el pedazo con el siguiente del mismo tramo (queda sin validar)
  Espacio         reproducir el pedazo o detener         Shift+Espacio   reproducir desde el cursor, sin parar
  ← →             pedazo anterior o siguiente            Shift+← →       pedazo sin validar anterior o siguiente
  ↑ ↓             acercar o alejar                       Ctrl+← →        recorrer la vista
  P               reproducir al llegar a un pedazo: sí o no
  F               con o sin pasa-altas        G   16 kHz o la original de 48 kHz      N   con o sin normalización
  Esc             detener                     Ctrl+Z   deshacer
Mouse: clic en un pedazo lo elige (y lo reproduce si P está activo); clic en el fondo pone el cursor; arrastrar los
bordes del pedazo actual corrige sus límites (si un vecino comparte el borde, se mueve con él); la rueda acerca o
aleja; clic derecho abre el menú del pedazo; en la vista general, clic lleva ahí; en la tabla, clic va al pedazo.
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
import cortes as ct               # noqa: E402
import detectores as det          # noqa: E402
import revision_datos as rd       # noqa: E402

pg.setConfigOptions(imageAxisOrder="row-major", antialias=False, background="w", foreground="k")

ARCHIVO_LOCAL = det.rutas_datos.LOCAL / "revisor_local.json"   # usuario y preferencias de la máquina: no se versiona
VISTA_INICIAL_S = 20.0
BLOQUE_S = 30                 # el espectrograma se calcula por bloques de 30 s y se guarda en memoria
HOP_ESPECTRO = 160            # 10 ms por columna
REFRESCO_MS = 30

COLOR_TIPO = {"frase": "#4e79a7", "calibracion": "#76b7b2", "lectura": "#59a14f", "secuencia": "#8cd17d",
              "imagen": "#f28e2b", "pregunta": "#e15759", "conductor": "#9c755f", "pregunta_conductor": "#9c755f",
              "silencio_referencia": "#bab0ac", "leer_pregunta": "#d7d3cf", "leer_secuencia": "#d7d3cf"}
COLOR_CLASE = ct.COLORES      # los mismos de la figura de cortes.py
NOMBRE_CLASE = {"voz_participante": "Voz del participante", "voz_otra": "Voz de otra persona", "ruido": "Ruido",
                "descartar": "Descartar"}
CORTO_CLASE = {"voz_participante": "part.", "voz_otra": "otra", "ruido": "ruido", "descartar": "desc."}
CARRIL = {"pedazos": 0, "tramos": 1}   # y inicial de cada carril en el gráfico de abajo (de 0 a 2)
FILTROS_TABLA = (("Todos los pedazos", "todos"), ("Sin validar", "pendientes"), ("Para revisar (⚑)", "revisar"),
                 ("Validados", "validados"), ("Con la clase cambiada", "cambiados"),
                 ("Contaminados", "contaminados"), ("Con límites ajustados", "ajustados"))


def leer_local():
    local = {"usuario": "", "ultima": "", "auto": True}
    if ARCHIVO_LOCAL.exists():
        local.update(json.loads(ARCHIVO_LOCAL.read_text(encoding="utf-8")))
    return local


def guardar_local(local):
    ARCHIVO_LOCAL.parent.mkdir(parents=True, exist_ok=True)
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
    """Audio original, la señal de 16 kHz con el corte de escucha, su nivel y el espectrograma por bloques."""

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
        """Filtro, nivel, piso y umbral de voz con el corte dado (el mismo cálculo de cortes.py)."""
        self.corte = int(corte)
        self.yf = sosfilt(det.filtro(self.corte), self.y16).astype(np.float32)
        self.niveles = det.nivel_db(self.yf)
        self.piso = det.piso_db(self.niveles, self.frases)
        self.nivel_voz = det.nivel_voz_db(self.frases, self.niveles, self.piso)
        zona_voz = np.zeros(len(self.niveles), bool)
        for t in self.frases[self.frases.tipo.isin(ct.TIPOS_VOZ)].itertuples():
            zona_voz[int(t.inicio_s / ct.PASO_S):int(np.ceil(t.fin_s / ct.PASO_S))] = True
        maximo = float(self.niveles[zona_voz].max()) if zona_voz.any() else float(self.niveles.max())
        self.umbral = max(self.piso + ct.UMBRAL_DB, maximo - ct.RANGO_DB)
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
    sigMenu = QtCore.pyqtSignal(object, object, float)

    def __init__(self, a, b, carril, color, movible, clave, borde=None):
        y0 = CARRIL[carril] / 2
        pen = borde if borde is not None else pg.mkPen(QtGui.QColor(color).darker(160), width=1)
        super().__init__(values=(a, b), orientation="vertical", brush=pg.mkBrush(color), pen=pen, movable=movible,
                         span=(y0 + 0.02, y0 + 0.48))
        self.clave = clave
        self.setZValue(1 if movible else 0)

    def mouseClickEvent(self, ev):
        if self.clave is None:          # tramos de frases.csv: el clic es del fondo (cursor o menú)
            ev.ignore()
            return
        if ev.button() == QtCore.Qt.MouseButton.LeftButton:
            ev.accept()
            self.sigClic.emit(self)
        elif ev.button() == QtCore.Qt.MouseButton.RightButton:
            ev.accept()
            t = self.getViewBox().mapSceneToView(ev.scenePos()).x()
            self.sigMenu.emit(self, ev.screenPos().toPoint(), float(t))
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
        self.setWindowTitle("Validación de pedazos de las sesiones de voz")
        self.local = leer_local()
        self.config = rd.leer_config()
        self.sesiones = [c for c in det.sesiones_disponibles()
                         if (rd.CARPETA_REVISIONES / c.name / "cortes.csv").exists()]
        if not self.sesiones:
            raise SystemExit("No hay sesiones con revisiones/<sesión>/cortes.csv: corre cortes.py antes.")
        self.reproductor = Reproductor()
        self.audio = self.val = None
        self.actual = None         # índice (en val.pedazos) del pedazo que se valida
        self.corte_pedazos = None  # corte con que cortes.py hizo los pedazos de la sesión abierta
        self.deshacer = []
        self.cursor_s = 0.0
        self.filtrada, self.modo = True, "16k"
        self.normalizar = self.config.get("normalizacion") == "sesion"
        self.auto = bool(self.local.get("auto", True))
        self.items_espectro = {}   # bloque -> ImageItem
        self.items_carriles = []
        self.barras_general = None
        self.dibujado = (0.0, -1.0)
        self.visibles = []         # índices de los pedazos que muestra la tabla, en orden
        self._sonaba = False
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
        abajo.addWidget(self._construir_tabla())
        abajo.setSizes([600, 340, 560])
        principal = QtWidgets.QSplitter(QtCore.Qt.Orientation.Vertical)
        principal.addWidget(self.graficos)
        principal.addWidget(abajo)
        principal.setSizes([600, 330])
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
        self.boton_aprobar = QtWidgets.QPushButton("Visto bueno de la sesión")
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
        for fila, alto in enumerate((70, 260, 150, 110)):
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
        self.g_carriles.setYRange(0, 2, padding=0)
        self.g_carriles.getAxis("left").setTicks([[(0.5, "pedazos"), (1.5, "tramos")]])
        self.mapa = pg.colormap.get("inferno")
        self.g_espectro.setYRange(0, 8000, padding=0)
        self.curva_nivel = pg.PlotDataItem(pen=pg.mkPen("#333333", width=1), autoDownsample=True, clipToView=True)
        self.g_nivel.addItem(self.curva_nivel)
        self.linea_piso = pg.InfiniteLine(angle=0, pen=pg.mkPen("#2c7fb8", width=1))
        self.linea_umbral = pg.InfiniteLine(angle=0, pen=pg.mkPen("#2c7fb8", width=1, style=QtCore.Qt.PenStyle.DashLine))
        self.g_nivel.addItem(self.linea_piso)
        self.g_nivel.addItem(self.linea_umbral)
        self.bandas = []               # el pedazo actual, marcado en el espectrograma y en el nivel
        for g in (self.g_espectro, self.g_nivel):
            b = pg.LinearRegionItem(brush=pg.mkBrush(qcolor("#ffd400", 30)), movable=False,
                                    pen=pg.mkPen("#ffd400", width=2))
            b.setZValue(5)
            b.hide()
            g.addItem(b)
            self.bandas.append(b)
        self.cursores = []
        for g in (self.g_general, self.g_espectro, self.g_nivel, self.g_carriles):
            c = pg.InfiniteLine(angle=90, pen=pg.mkPen("#00a000", width=2))
            c.setZValue(20)
            g.addItem(c)
            self.cursores.append(c)
        self.curva_general = pg.PlotDataItem(pen=pg.mkPen("#666666", width=1))
        self.g_general.addItem(self.curva_general)
        self.vista_general = pg.LinearRegionItem(brush=pg.mkBrush(qcolor("#00a000", 40)))
        self.vista_general.setZValue(10)
        self.g_general.addItem(self.vista_general)
        self.vista_general.sigRegionChanged.connect(self._vista_desde_general)
        self.g_espectro.sigXRangeChanged.connect(self._rango_cambiado)
        self.graficos.scene().sigMouseClicked.connect(self._clic)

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
    def _grupo(titulo, botones, por_fila=2):
        caja = QtWidgets.QGroupBox(titulo)
        g = QtWidgets.QGridLayout(caja)
        g.setContentsMargins(4, 2, 4, 4)
        g.setSpacing(3)
        for n, b in enumerate(botones):
            g.addWidget(b, n // por_fila, n % por_fila)
        return caja

    def _construir_botones(self):
        b = self._boton
        self.boton_tocar = b("▶ Pedazo", "Espacio", self._espacio, "Reproducir el pedazo, o detener")
        self.boton_auto = b("Al llegar: reproducir", "P", lambda: self._alternar("auto"),
                            "Reproducir el pedazo en cuanto se llega a él", True)
        reproduccion = self._grupo("Reproducción", [
            self.boton_tocar, b("▶ Desde el cursor", "⇧Espacio", self._desde_cursor, "Sin parar al final del pedazo"),
            b("◀ Pedazo", "←", lambda: self._vecino(-1)), b("Pedazo ▶", "→", lambda: self._vecino(+1)),
            b("◀ Sin validar", "⇧←", lambda: self._pendiente(-1)), b("Sin validar ▶", "⇧→", lambda: self._pendiente(+1)),
            b("Acercar", "↑", lambda: self._zoom(0.7)), b("Alejar", "↓", lambda: self._zoom(1 / 0.7)),
            self.boton_auto], 3)
        self.boton_filtro = b("Pasa-altas", "F", lambda: self._alternar("filtro"), "Con o sin el pasa-altas", True)
        self.boton_48k = b("48 kHz", "G", lambda: self._alternar("frecuencia"), "La original de 48 kHz", True)
        self.boton_norma = b("Normalizar", "N", lambda: self._alternar("normalizacion"),
                             "Normalización por sesión", True)
        escucha = self._grupo("Escucha", [self.boton_filtro, self.boton_48k, self.boton_norma], 3)
        botones_clase = []
        for n, c in enumerate(rd.CLASES, 1):
            boton = b(NOMBRE_CLASE[c], str(n), lambda n=n: self._clase(n), f"El pedazo es: {NOMBRE_CLASE[c]}")
            boton.setStyleSheet(f"border-left: 6px solid {COLOR_CLASE[c]}; padding-left: 4px")
            botones_clase.append(boton)
        clase = self._grupo("Clase del pedazo", botones_clase)
        aceptar = b("Visto bueno →", "Enter", self._aceptar, "La clase es correcta: validar y pasar al siguiente")
        aceptar.setStyleSheet("font-weight: bold")
        validacion = self._grupo("Validación", [
            aceptar, b("Contaminado", "C", self._contaminado, "Se oye algo encima (también lo valida)"),
            b("Nota", "E", self._nota), b("Partir en el cursor", "X", self._partir),
            b("Unir con el siguiente", "U", self._unir), b("Deshacer", "Ctrl+Z", self._deshacer),
            b("Teclas", "F1", self._ayuda)])
        panel = QtWidgets.QWidget()
        rejilla = QtWidgets.QGridLayout(panel)
        rejilla.setContentsMargins(2, 2, 2, 2)
        rejilla.setSpacing(4)
        rejilla.addWidget(clase, 0, 0)
        rejilla.addWidget(validacion, 0, 1)
        rejilla.addWidget(reproduccion, 1, 0, 1, 2)
        rejilla.addWidget(escucha, 2, 0, 1, 2)
        rejilla.setRowStretch(3, 1)
        desplazable = QtWidgets.QScrollArea()
        desplazable.setWidget(panel)
        desplazable.setWidgetResizable(True)
        desplazable.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        desplazable.setMinimumWidth(min(panel.sizeHint().width() + 20, 600))
        return desplazable

    def _construir_tabla(self):
        panel = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(panel)
        v.setContentsMargins(0, 0, 0, 0)
        self.filtro_tabla = QtWidgets.QComboBox()
        for texto, clave in FILTROS_TABLA:
            self.filtro_tabla.addItem(texto, clave)
        self.filtro_tabla.setFocusPolicy(QtCore.Qt.FocusPolicy.ClickFocus)
        self.filtro_tabla.currentIndexChanged.connect(self._llenar_tabla)
        v.addWidget(self.filtro_tabla)
        self.tabla = QtWidgets.QTableWidget(0, 9)
        self.tabla.setHorizontalHeaderLabels(["pedazo", "inicio (s)", "dur. (s)", "tipo", "propuesta", "validada",
                                              "cont.", "⚑", "nota"])
        self.tabla.horizontalHeader().setStretchLastSection(True)
        self.tabla.verticalHeader().hide()
        self.tabla.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.tabla.setFocusPolicy(QtCore.Qt.FocusPolicy.ClickFocus)
        self.tabla.cellClicked.connect(lambda fila, _: self._ir(self.visibles[fila]))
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
        carpeta = self.sesiones[i]
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
        try:
            val = rd.Validacion.abrir(carpeta)
            archivo = rd.CARPETA_REVISIONES / carpeta.name / "cortes.json"
            corte = json.loads(archivo.read_text(encoding="utf-8")).get("corte_hz") if archivo.exists() else None
            self.corte_pedazos = int(corte if corte is not None else self.config["corte_hz"])
            self.audio = AudioSesion(carpeta, int(self.config["corte_hz"]))
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
        self.val = val
        for w in (self.barra_corte, self.caja_corte):
            w.blockSignals(True)
            w.setValue(self.audio.corte)
            w.blockSignals(False)
        self.local["ultima"] = carpeta.name
        guardar_local(self.local)
        self.deshacer.clear()
        self._dibujar_sesion()
        primero = self.val.siguiente_pendiente(None)
        self.actual = 0 if primero is None else primero
        p = self.val.pedazos.loc[self.actual]
        self.g_espectro.setXRange(max(0.0, p.inicio_s - 2), max(0.0, p.inicio_s - 2) + VISTA_INICIAL_S, padding=0)
        self._ir(self.actual, tocar=False)
        self._refrescar()

    def _cambiar_corte(self, corte):
        corte = int(corte)
        for w in (self.barra_corte, self.caja_corte):
            w.blockSignals(True)
            w.setValue(corte)
            w.blockSignals(False)
        if self.audio is None or corte == self.audio.corte:
            return
        sonaba = self.reproductor.sonando()
        t = self.reproductor.posicion() if sonaba else self.cursor_s
        fin = self.reproductor.fin / self.reproductor.sr if sonaba else None
        self.reproductor.detener()
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
        try:
            self.audio.cambiar_corte(corte)
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
        self.config["corte_hz"] = corte          # el valor elegido se queda (revisiones/config.json, §4.4)
        rd.guardar_config(self.config)
        self.statusBar().showMessage(f"Corte de {corte} Hz: queda como el vigente. Los pedazos de esta sesión se "
                                     f"cortaron con {self.corte_pedazos} Hz.", 6000)
        self._dibujar_sesion()
        self._refrescar()
        if sonaba:
            self._tocar(t, fin)

    def _dibujar_sesion(self):
        a = self.audio
        t = np.arange(len(a.niveles)) * det.HOP / det.SR
        self.curva_nivel.setData(t, a.niveles)
        self.linea_piso.setPos(a.piso)
        self.linea_umbral.setPos(a.umbral)
        self.g_nivel.setYRange(a.piso - 10, max(-3.0, float(np.percentile(a.niveles, 99.9)) + 3), padding=0)
        paso = 100   # vista general: máximo por segundo
        n = len(a.niveles) // paso
        self.curva_general.setData(np.arange(n) + 0.5, a.niveles[:n * paso].reshape(n, paso).max(axis=1))
        self.g_general.setXRange(0, a.duracion, padding=0.002)
        self.g_general.setYRange(a.piso - 5, max(-3.0, float(a.niveles.max())), padding=0)
        self.g_espectro.setLimits(xMin=0, xMax=a.duracion)
        for item in self.items_espectro.values():
            self.g_espectro.removeItem(item)
        self.items_espectro = {}
        self.dibujado = (0.0, -1.0)

    def _dibujar_general(self):
        """En la vista general, cada pedazo con el color de su clase si ya se validó, y gris si no."""
        if self.barras_general is not None:
            self.g_general.removeItem(self.barras_general)
        p = self.val.pedazos
        colores = [pg.mkBrush(COLOR_CLASE[c]) if c else pg.mkBrush("#cccccc") for c in p.clase]
        self.barras_general = pg.BarGraphItem(x0=p.inicio_s.to_numpy(), width=p.duracion_s.to_numpy(),
                                              y0=self.audio.piso - 5, height=3, brushes=colores, pen=None)
        self.g_general.addItem(self.barras_general)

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
        """Dibuja los tramos y los pedazos para la vista y una vista más de cada lado; mientras la vista no salga de
        ahí, no se redibuja. Solo el pedazo actual se puede arrastrar (así no se mueve otro por accidente)."""
        if self.val is None:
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

        f = self.audio.frases
        for t in f[(f.fin_s > a) & (f.inicio_s < b)].itertuples():
            agregar(Region(t.inicio_s, t.fin_s, "tramos", qcolor(COLOR_TIPO.get(t.tipo, "#999999"), 110), False, None))
            texto(t.inicio_s, 1.5, t.tipo, t.fin_s - t.inicio_s)
        p = self.val.pedazos
        for i, x in p[(p.fin_s > a) & (p.inicio_s < b)].iterrows():
            clase = x.clase or x.clase_propuesta
            validado = x.clase != ""
            es_actual = i == self.actual
            borde = pg.mkPen("#000000", width=3) if es_actual else None
            reg = agregar(Region(x.inicio_s, x.fin_s, "pedazos", qcolor(COLOR_CLASE[clase], 210 if validado else 70),
                                 es_actual, i, borde))
            reg.sigClic.connect(lambda r: self._ir(r.clave))
            reg.sigMenu.connect(lambda r, pos, t: self._menu(r.clave, t, pos))
            if es_actual:
                reg.sigRegionChangeFinished.connect(self._region_movida)
            texto(x.inicio_s, 0.5, f"{x.pieza} {CORTO_CLASE[clase]}{' ✓' if validado else ''}"
                                   f"{' · cont.' if x.contaminado else ''}{' ⚑' if x.revisar else ''}",
                  x.fin_s - x.inicio_s)

    # ------------------------------------------------------------- actualizar paneles
    def _refrescar(self):
        a, b = self.g_espectro.viewRange()[0]
        self._asegurar_espectro(a, b)
        self._dibujar_carriles()
        self._dibujar_general()
        self._actualizar_banda()
        self._llenar_tabla()
        self._actualizar_cursor()
        self._actualizar_modo()
        self._actualizar_info()

    def _actualizar_banda(self):
        if self.actual is None:
            for b in self.bandas:
                b.hide()
            return
        p = self.val.pedazos.loc[self.actual]
        for b in self.bandas:
            b.setRegion((p.inicio_s, p.fin_s))
            b.show()

    def _actualizar_modo(self):
        if self.modo == "48k":
            escucha = "original 48 kHz (sin filtro)"
        else:
            escucha = f"16 kHz {'con pasa-altas de ' + str(self.audio.corte) + ' Hz' if self.filtrada else 'SIN filtro'}"
        norma = (f"normalizada por sesión ({self._ganancia_db():+.1f} dB)" if self.normalizar else "sin normalizar")
        self.etiqueta_modo.setText(f"  Escucha: <b>{escucha}</b> · {norma} · pedazos cortados con "
                                   f"{self.corte_pedazos} Hz  ")
        estado = self.val.estado.get("estado", "sin_revisar").replace("_", " ")
        validados = self.val.validados()
        sin_validar_revisar = int(((self.val.pedazos.revisar == 1) & ~validados).sum())
        self.etiqueta_avance.setText(f"  {estado} · validados {int(validados.sum())} de {len(validados)} "
                                     f"({100 * self.val.avance():.0f} %) · ⚑ sin validar {sin_validar_revisar}  ")
        self.combo.setItemText(self.combo.currentIndex(), self._etiqueta_sesion(self.sesiones[self.combo.currentIndex()]))
        for boton, valor in ((self.boton_filtro, self.filtrada and self.modo == "16k"),
                             (self.boton_48k, self.modo == "48k"), (self.boton_norma, self.normalizar),
                             (self.boton_auto, self.auto)):
            boton.setChecked(valor)
        self.boton_auto.setText(f"Al llegar: {'reproducir' if self.auto else 'no reproducir'} (P)")

    def _ganancia_db(self):
        voz = self.audio.nivel_voz
        return 0.0 if np.isnan(voz) else float(self.config.get("nivel_objetivo_dbfs", -26.0)) - voz

    def _actualizar_info(self):
        partes = []
        if self.actual is not None:
            p = self.val.pedazos.loc[self.actual]
            t = self.audio.frases.loc[p.fila_frases] if p.fila_frases in self.audio.frases.index else None
            texto = "" if t is None or pd.isna(t.get("texto")) or not str(t.get("texto")) else str(t.texto)
            estilo = f" ({p.estilo})" if p.estilo else ""
            partes.append(f"<b>Pedazo {p.pieza}</b> ({self.actual + 1} de {len(self.val.pedazos)}) · "
                          f"<b>{p.tipo}</b>{estilo} · {p.inicio_s:.2f}–{p.fin_s:.2f} s ({p.duracion_s:.2f} s)")
            if texto:
                partes.append(f"«{texto}»")
            if p.clase:
                cambio = "" if p.clase == p.clase_propuesta else \
                    f" <span style='color:#777'>(propuesta: {NOMBRE_CLASE[p.clase_propuesta].lower()})</span>"
                partes.append(f"Validado: <b>{NOMBRE_CLASE[p.clase]}</b>{cambio} · {p.autor} {p.fecha}")
            else:
                partes.append(f"Propuesta: <b>{NOMBRE_CLASE[p.clase_propuesta]}</b> · <span style='color:#d95f02'>"
                              f"sin validar</span> (Enter si es correcta, 1–4 si no)")
            extra = [x for x, si in (("<b>contaminado</b>", p.contaminado), ("⚑ revisar", p.revisar),
                                     ("límites ajustados", p.ajustado)) if si]
            if p.nota:
                extra.append(f"nota: {p.nota}")
            if extra:
                partes.append(" · ".join(extra))
        partes.append(f"<span style='color:#777'>Cursor {self.cursor_s:.2f} s · piso {self.audio.piso:.1f} dBFS · "
                      f"nivel de voz {self.audio.nivel_voz:.1f} dBFS · revisa: {self.usuario}</span>")
        self.info.setText("<br>".join(partes))

    def _llenar_tabla(self):
        if self.val is None:
            return
        p = self.val.pedazos
        filtro = self.filtro_tabla.currentData()
        m = {"todos": np.ones(len(p), bool), "pendientes": p.clase == "", "revisar": p.revisar == 1,
             "validados": p.clase != "", "cambiados": (p.clase != "") & (p.clase != p.clase_propuesta),
             "contaminados": p.contaminado == 1, "ajustados": p.ajustado == 1}[filtro]
        vista = p[m]
        self.visibles = list(vista.index)
        self.tabla.setUpdatesEnabled(False)
        self.tabla.setRowCount(len(vista))
        for fila, (i, x) in enumerate(vista.iterrows()):
            valores = (x.pieza, f"{x.inicio_s:.2f}", f"{x.duracion_s:.2f}", x.tipo, CORTO_CLASE[x.clase_propuesta],
                       CORTO_CLASE.get(x.clase, ""), "sí" if x.contaminado else "", "⚑" if x.revisar else "", x.nota)
            for col, texto in enumerate(valores):
                item = QtWidgets.QTableWidgetItem(texto)
                if col == 4:
                    item.setBackground(QtGui.QBrush(qcolor(COLOR_CLASE[x.clase_propuesta], 60)))
                if col == 5 and x.clase:
                    item.setBackground(QtGui.QBrush(qcolor(COLOR_CLASE[x.clase], 150)))
                self.tabla.setItem(fila, col, item)
        for col in range(8):              # la columna de la nota se estira sola
            self.tabla.resizeColumnToContents(col)
        self.tabla.setUpdatesEnabled(True)
        self._seleccionar_fila()

    def _seleccionar_fila(self):
        self.tabla.blockSignals(True)
        if self.actual in self.visibles:
            fila = self.visibles.index(self.actual)
            self.tabla.selectRow(fila)
            self.tabla.scrollToItem(self.tabla.item(fila, 0), QtWidgets.QAbstractItemView.ScrollHint.PositionAtCenter)
        else:
            self.tabla.clearSelection()
        self.tabla.blockSignals(False)

    # ------------------------------------------------------------- cursor y clic
    def _actualizar_cursor(self):
        for c in self.cursores:
            c.setPos(self.cursor_s)

    def _poner_cursor(self, t, info=True):
        self.cursor_s = float(min(max(0.0, t), self.audio.duracion))
        self._actualizar_cursor()
        if info:
            self._actualizar_info()

    def _clic(self, ev):
        if self.audio is None:
            return
        pos = ev.scenePos()
        if ev.button() == QtCore.Qt.MouseButton.LeftButton and self.g_general.vb.sceneBoundingRect().contains(pos):
            t = self.g_general.vb.mapSceneToView(pos).x()
            ancho = np.diff(self.g_espectro.viewRange()[0])[0]
            self.g_espectro.setXRange(t - ancho / 2, t + ancho / 2, padding=0)
            self._cursor_en(t)
            return
        if ev.isAccepted():   # clic sobre un pedazo: ya lo atendió
            return
        for g in (self.g_espectro, self.g_nivel, self.g_carriles):
            if g.vb.sceneBoundingRect().contains(pos):
                t = g.vb.mapSceneToView(pos).x()
                if ev.button() == QtCore.Qt.MouseButton.RightButton:
                    i = self.val.pedazo_en(t)
                    if i is not None:
                        self._menu(i, t, ev.screenPos().toPoint())
                elif ev.button() == QtCore.Qt.MouseButton.LeftButton:
                    self._cursor_en(t)
                return

    def _cursor_en(self, t):
        """Cursor en t; el pedazo que esté ahí pasa a ser el actual. Si está sonando, sigue desde t (hasta el final
        de ese pedazo, o sin parar si t no cae en ninguno)."""
        self._poner_cursor(t, info=False)
        i = self.val.pedazo_en(t)
        if i is not None and i != self.actual:
            self.actual = i
            self._dibujar_carriles()
            self._actualizar_banda()
            self._seleccionar_fila()
        self._actualizar_info()
        if self.reproductor.sonando():
            self._tocar(t, None if i is None else self.val.pedazos.at[i, "fin_s"])

    def _menu(self, i, t, pos):
        if i != self.actual:
            self._ir(i, tocar=False)
        p = self.val.pedazos.loc[i]
        m = QtWidgets.QMenu(self)
        m.addSection(f"Pedazo {p.pieza}")
        accion(m, "Reproducir el pedazo\tEspacio", lambda: self._tocar(p.inicio_s, p.fin_s))
        accion(m, "Reproducir desde aquí", lambda: (self._poner_cursor(t), self._tocar(t)))
        m.addSeparator()
        accion(m, "Visto bueno y siguiente\tEnter", self._aceptar)
        for n, c in enumerate(rd.CLASES, 1):
            accion(m, f"{NOMBRE_CLASE[c]}\t{n}", lambda n=n: self._clase(n))
        accion(m, f"Contaminado: {'quitar' if p.contaminado else 'marcar'}\tC", self._contaminado)
        accion(m, "Nota…\tE", self._nota)
        m.addSeparator()
        accion(m, "Partir aquí", lambda: self._partir(t))
        accion(m, "Unir con el siguiente\tU", self._unir)
        m.exec(pos)

    # ------------------------------------------------------------- cambios en la validación
    def _antes_de_cambiar(self):
        self.deshacer.append(self.val.copia())
        del self.deshacer[:-50]
        if self.val.estado.get("estado", "sin_revisar") == "sin_revisar":
            self.val.cambiar_estado("en_revision", self.usuario)

    def _guardar(self):
        self.val.guardar(corte_hz=self.audio.corte, normalizacion="sesion" if self.normalizar else "ninguna")
        self._refrescar()

    def _hay_actual(self):
        if self.actual is None:
            self.statusBar().showMessage("No hay pedazo elegido: clic en uno, o ← →.", 3000)
            return False
        return True

    def _aceptar(self):
        """Enter: visto bueno con la clase que tiene, y al siguiente pedazo sin validar."""
        if not self._hay_actual():
            return
        i = self.actual
        self._antes_de_cambiar()
        self.val.validar(i, self.usuario)
        self._guardar()
        siguiente = self.val.siguiente_pendiente(i)
        if siguiente is None:
            self.reproductor.detener()
            self.statusBar().showMessage("Todos los pedazos están validados: falta «Terminar revisión».", 8000)
            return
        if siguiente < i:
            self.statusBar().showMessage("Ya no hay pedazos sin validar después de este: vuelvo al primero que "
                                         "quedó pendiente.", 5000)
        self._ir(siguiente)

    def _clase(self, n):
        if not self._hay_actual():
            return
        clase = rd.CLASES[n - 1]
        self._antes_de_cambiar()
        self.val.validar(self.actual, self.usuario, clase)
        self._guardar()
        self.statusBar().showMessage(f"Pedazo {self.val.pedazos.at[self.actual, 'pieza']}: {NOMBRE_CLASE[clase]}. "
                                     "Enter pasa al siguiente.", 4000)

    def _contaminado(self):
        if not self._hay_actual():
            return
        self._antes_de_cambiar()
        self.val.alternar_contaminado(self.actual, self.usuario)
        self._guardar()

    def _nota(self):
        if not self._hay_actual():
            return
        actual = self.val.pedazos.at[self.actual, "nota"]
        nota, ok = QtWidgets.QInputDialog.getText(self, "Nota del pedazo", "Nota (vacía para quitarla):", text=actual)
        if ok and nota.strip() != actual:
            self._antes_de_cambiar()
            self.val.poner_nota(self.actual, nota.strip(), self.usuario)
            self._guardar()

    def _partir(self, t=None):
        if not self._hay_actual():
            return
        if t is None:
            t = self.reproductor.posicion() if self.reproductor.sonando() else self.cursor_s
        p = self.val.pedazos.loc[self.actual]
        if not p.inicio_s < t < p.fin_s:
            self.statusBar().showMessage("Para partir, pon el cursor dentro del pedazo actual.", 4000)
            return
        self.reproductor.detener()
        self._antes_de_cambiar()
        if self.val.partir(self.actual, t, self.usuario) is None:
            self.deshacer.pop()
            self.statusBar().showMessage(f"Muy cerca de un borde: cada mitad mide al menos {rd.MINIMO_S:g} s.", 4000)
            return
        self._poner_cursor(t, info=False)
        self._guardar()
        self.statusBar().showMessage(f"Partido en {t:.2f} s: las dos mitades quedan sin validar.", 5000)

    def _unir(self):
        if not self._hay_actual():
            return
        self._antes_de_cambiar()
        error = self.val.unir_con_siguiente(self.actual, self.usuario)
        if error:
            self.deshacer.pop()
            self.statusBar().showMessage(f"No se unió: {error}.", 4000)
            return
        self._guardar()

    def _region_movida(self, region):
        a, b = sorted(region.getRegion())
        i = region.clave
        p = self.val.pedazos.loc[i]
        if abs(a - p.inicio_s) < 1e-4 and abs(b - p.fin_s) < 1e-4:
            return
        self._antes_de_cambiar()
        self.val.ajustar(i, a, b, self.usuario)
        QtCore.QTimer.singleShot(0, self._guardar)   # no borrar la región mientras todavía procesa el arrastre

    def _deshacer(self):
        if not self.deshacer:
            self.statusBar().showMessage("No hay nada que deshacer.", 2000)
            return
        self.val = self.deshacer.pop()
        if self.actual is not None:
            self.actual = min(self.actual, len(self.val.pedazos) - 1)
        self._guardar()

    def _terminar(self):
        faltan = int((~self.val.validados()).sum())
        if faltan:
            r = QtWidgets.QMessageBox.question(self, "Terminar revisión", f"Quedan {faltan} pedazos sin validar. "
                                               "¿Terminar de todos modos?")
            if r != QtWidgets.QMessageBox.StandardButton.Yes:
                return
        self._antes_de_cambiar()
        self.val.cambiar_estado("revisada", self.usuario)
        self._guardar()

    def _aprobar(self):
        if self.val.estado.get("estado") != "revisada":
            QtWidgets.QMessageBox.information(self, "Visto bueno de la sesión", "Primero hay que terminar la revisión.")
            return
        quien = [h["quien"] for h in self.val.estado.get("historial", []) if h["estado"] == "revisada"]
        if quien and quien[-1] == self.usuario:
            r = QtWidgets.QMessageBox.question(self, "Visto bueno de la sesión", "El visto bueno lo da quien no hizo "
                                               "la primera revisión. ¿Darlo de todos modos?")
            if r != QtWidgets.QMessageBox.StandardButton.Yes:
                return
        self._antes_de_cambiar()
        self.val.cambiar_estado("aprobada", self.usuario)
        self._guardar()

    # ------------------------------------------------------------- navegación
    def _ir(self, i, tocar=None):
        """Hace actual el pedazo i, lo muestra y, si P está activo (o tocar=True), lo reproduce."""
        if i is None or not 0 <= i < len(self.val.pedazos):
            return
        self.actual = int(i)
        p = self.val.pedazos.loc[self.actual]
        self._ver(p.inicio_s, p.fin_s)
        self._poner_cursor(p.inicio_s, info=False)
        if self.auto if tocar is None else tocar:
            self._tocar(p.inicio_s, p.fin_s)
        else:
            self.reproductor.detener()
        self._dibujar_carriles()
        self._actualizar_banda()
        self._seleccionar_fila()
        self._actualizar_info()

    def _ver(self, a, b):
        """Muestra [a, b] con margen; si ya se ve completo, la vista no se mueve."""
        va, vb = self.g_espectro.viewRange()[0]
        margen = max(1.0, (b - a) * 0.15)
        if va <= a - 0.3 and b + 0.3 <= vb and vb - va < 60:
            return
        ancho = vb - va
        ancho = max(ancho, b - a + 2 * margen) if ancho < 60 else b - a + 2 * margen
        inicio = (a + b) / 2 - ancho / 2
        self.g_espectro.setXRange(inicio, inicio + ancho, padding=0)

    def _vecino(self, paso):
        i = self.actual if self.actual is not None else self.val.pedazo_en(self.cursor_s)
        self._ir(0 if i is None else min(max(i + paso, 0), len(self.val.pedazos) - 1))

    def _pendiente(self, paso):
        pendientes = self.val.pedazos.index[~self.val.validados()]
        ref = -1 if self.actual is None else self.actual
        cand = pendientes[pendientes > ref] if paso > 0 else pendientes[pendientes < ref][::-1]
        if len(cand):
            self._ir(int(cand[0]))
        else:
            self.statusBar().showMessage("No hay pedazos sin validar en esa dirección.", 3000)

    def _zoom(self, factor):
        a, b = self.g_espectro.viewRange()[0]
        c = self.cursor_s if a <= self.cursor_s <= b else (a + b) / 2
        self.g_espectro.setXRange(c - (c - a) * factor, c + (b - c) * factor, padding=0)

    def _recorrer(self, fraccion):
        a, b = self.g_espectro.viewRange()[0]
        d = (b - a) * fraccion
        self.g_espectro.setXRange(a + d, b + d, padding=0)

    # ------------------------------------------------------------- reproducción
    def _tocar(self, inicio, fin=None):
        senal, sr = self.audio.senal(self.modo, self.filtrada)
        ganancia = 10 ** (self._ganancia_db() / 20) if self.normalizar else 1.0
        try:
            self.reproductor.tocar(senal, sr, inicio, fin, ganancia)
            self.boton_tocar.setText("⏸ Detener (Espacio)")
        except Exception as e:   # salida de audio ocupada o no disponible
            self.statusBar().showMessage(f"No se pudo reproducir: {e}", 6000)

    def _detener(self):
        self.reproductor.detener()
        self.boton_tocar.setText("▶ Pedazo (Espacio)")
        self._poner_cursor(self.reproductor.posicion())

    def _seguir_reproduccion(self):
        if self.audio is None:
            return
        if not self.reproductor.sonando():
            if self._sonaba:        # terminó solo: el cursor se queda donde acabó
                self._sonaba = False
                self.boton_tocar.setText("▶ Pedazo (Espacio)")
                self._poner_cursor(self.reproductor.posicion())
            return
        self._sonaba = True
        t = self.reproductor.posicion()
        self._poner_cursor(t, info=False)
        a, b = self.g_espectro.viewRange()[0]
        if t > b or t < a:          # por páginas: la vista salta cuando el cursor sale de ella
            ancho = b - a
            self.g_espectro.setXRange(t - ancho * 0.05, t + ancho * 0.95, padding=0)

    def _alternar(self, que):
        sonaba = self.reproductor.sonando()
        t = self.reproductor.posicion() if sonaba else self.cursor_s
        fin = self.reproductor.fin / self.reproductor.sr if sonaba else None
        if que == "filtro":
            self.filtrada = not self.filtrada
            if self.modo == "48k":
                self.modo = "16k"
        elif que == "frecuencia":
            self.modo = "16k" if self.modo == "48k" else "48k"
        elif que == "normalizacion":
            self.normalizar = not self.normalizar
        elif que == "auto":
            self.auto = not self.auto
            self.local["auto"] = self.auto
            guardar_local(self.local)
        self._actualizar_modo()
        a, b = self.g_espectro.viewRange()[0]
        self._asegurar_espectro(a, b)
        if sonaba and que != "auto":
            self._tocar(t, fin)

    def _espacio(self):
        if self.reproductor.sonando():
            self._detener()
        elif self.actual is not None:
            p = self.val.pedazos.loc[self.actual]
            self._poner_cursor(p.inicio_s)
            self._tocar(p.inicio_s, p.fin_s)

    def _desde_cursor(self):
        if self.reproductor.sonando():
            self._detener()
        else:
            self._tocar(self.cursor_s)

    # ------------------------------------------------------------- teclado
    def eventFilter(self, objeto, ev):
        if ev.type() != QtCore.QEvent.Type.KeyPress or self.val is None:
            return False
        if QtWidgets.QApplication.activePopupWidget() is not None or not self.isActiveWindow():
            return False     # un menú abierto o un diálogo: las teclas son suyas
        foco = QtWidgets.QApplication.focusWidget()
        if isinstance(foco, (QtWidgets.QSpinBox, QtWidgets.QLineEdit)):
            return False
        return self._tecla(ev)

    def _tecla(self, ev):
        k, mod = ev.key(), ev.modifiers()
        K = QtCore.Qt.Key
        shift = bool(mod & QtCore.Qt.KeyboardModifier.ShiftModifier)
        ctrl = bool(mod & QtCore.Qt.KeyboardModifier.ControlModifier)
        flechas = (K.Key_Left, K.Key_Right, K.Key_Up, K.Key_Down)
        if ev.isAutoRepeat() and k not in flechas:
            return True      # mantener Enter o un número no valida pedazos de más
        if ctrl:
            if k == K.Key_Z:
                self._deshacer()
            elif k in (K.Key_Left, K.Key_Right):
                self._recorrer(-0.8 if k == K.Key_Left else 0.8)
            else:
                return False
            return True
        acciones = {
            K.Key_Return: self._aceptar,
            K.Key_Enter: self._aceptar,
            K.Key_1: lambda: self._clase(1),
            K.Key_2: lambda: self._clase(2),
            K.Key_3: lambda: self._clase(3),
            K.Key_4: lambda: self._clase(4),
            K.Key_C: self._contaminado,
            K.Key_E: self._nota,
            K.Key_X: self._partir,
            K.Key_U: self._unir,
            K.Key_Space: self._desde_cursor if shift else self._espacio,
            K.Key_Left: lambda: self._pendiente(-1) if shift else self._vecino(-1),
            K.Key_Right: lambda: self._pendiente(+1) if shift else self._vecino(+1),
            K.Key_Up: lambda: self._zoom(0.7),
            K.Key_Down: lambda: self._zoom(1 / 0.7),
            K.Key_P: lambda: self._alternar("auto"),
            K.Key_F: lambda: self._alternar("filtro"),
            K.Key_G: lambda: self._alternar("frecuencia"),
            K.Key_N: lambda: self._alternar("normalizacion"),
            K.Key_Escape: self._detener,
            K.Key_F1: self._ayuda,
        }
        if k in acciones:
            acciones[k]()
            return True
        return False

    def _ayuda(self):
        QtWidgets.QMessageBox.information(
            self, "Teclas", "<pre>" + __doc__.split("Teclas (F1 las muestra en la herramienta):")[1] + "</pre>")

    def closeEvent(self, ev):
        self.reproductor.cerrar()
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

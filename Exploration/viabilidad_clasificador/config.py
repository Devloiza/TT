"""Configuración del prototipo de viabilidad del clasificador habla/ruido.

PROTOTIPO DE VIABILIDAD (CLAUDE.md, "Prototipos de viabilidad"): vive en la rama
claude/viabilidad-clasificador, nunca se fusiona a main y se borra al terminar.
Sus cifras no son resultados del TT.

Rutas por variable de entorno, para no depender de la máquina:
  TT_DATOS   carpeta con LibriSpeech/ y musan/         (default C:\\Datos\\publicas)
  TT_BD_VOZ  carpeta con las sesiones del Obj. 3       (default ~/Downloads/BD_VOZ)
  TT_SALIDA  tablas, figuras y modelos (sin voz)      (default SALIDAS/viabilidad_clasificador)
  TT_CACHE   copia de la voz propia a 16 kHz          (default ~/Downloads/viabilidad_clasificador_voz)
La voz de participantes nunca va a OneDrive ni a la nube: por eso la caché va en Descargas, no en SALIDAS.
"""
import os
from pathlib import Path

RAIZ_REPO = Path(__file__).resolve().parents[2]
DATOS = Path(os.environ.get("TT_DATOS", r"C:\Datos\publicas"))
BD_VOZ = Path(os.environ.get("TT_BD_VOZ", Path.home() / "Downloads" / "BD_VOZ"))
SALIDA = Path(os.environ.get("TT_SALIDA", RAIZ_REPO / "SALIDAS" / "viabilidad_clasificador"))
CACHE = Path(os.environ.get("TT_CACHE", Path.home() / "Downloads" / "viabilidad_clasificador_voz"))

LIBRI = DATOS / "LibriSpeech"
MUSAN = DATOS / "musan"
if (MUSAN / "musan" / "noise").is_dir():   # así queda al descomprimir musan.tar.gz dentro de musan/
    MUSAN = MUSAN / "musan"


def libri(subconjunto):
    """Carpeta de un subconjunto de LibriSpeech, en cualquiera de los dos acomodos:
    DATOS/LibriSpeech/<sub>/ (todos juntos) o DATOS/<sub>/LibriSpeech/<sub>/ (cada .tar.gz en su carpeta)."""
    for p in (LIBRI / subconjunto, DATOS / subconjunto / "LibriSpeech" / subconjunto):
        if p.is_dir():
            return p
    return LIBRI / subconjunto
GTCRN_CKPT = DATOS / "gtcrn" / "model_trained_on_dns3.tar"
GTCRN_URL = "https://raw.githubusercontent.com/Xiaobin-Rong/gtcrn/main/checkpoints/model_trained_on_dns3.tar"

# Señal: lo mismo que GTCRN (16 kHz, STFT de 512 con salto de 256 y ventana raíz de Hann),
# para comparar cuadro por cuadro: 32 ms de ventana, una decisión cada 16 ms.
FS = 16000
N_FFT = 512
HOP = 256
N_MEL = 64

# Mezclas sintéticas
SEG_S = 4.0                      # duración de cada ejemplo
SNR_ENTRENAMIENTO = (-10.0, 15.0)  # un poco más ancho que el rango del protocolo
SNR_EVALUACION = [-5, 0, 5, 10]    # C4: SNR de entrada de -5 a 10 dB
TIPOS_RUIDO = {"ruido": 0.5, "musica": 0.2, "babble": 0.3}  # probabilidades al entrenar
UMBRAL_ACTIVIDAD_DB = 40.0       # un cuadro es habla si su energía (voz limpia) está a menos de 40 dB del máximo
MARGEN_PISO_DB = 6.0             # voz propia: y además a más de 6 dB sobre la mediana del piso de ruido de su sesión
                                 # (la voz propia trae el ruido del cuarto ~36 dB bajo el pico; sin esto, las pausas quedan como habla)
NIVEL_DBFS = (-55, -15)          # nivel RMS de la mezcla; las sesiones propias tienen el habla entre -50 y -38 dBFS

# Entrenamiento (prueba 1)
LOTE = 64
PASOS = 6000
PASOS_VALIDACION = 500
TASA_APRENDIZAJE = 1e-3
TRABAJADORES = int(os.environ.get("TT_TRABAJADORES", "6"))

# Sesiones propias
TIPOS_VOZ = ["calibracion", "frase", "lectura", "secuencia", "imagen", "pregunta"]
TIPOS_SIN_VOZ = ["silencio_referencia", "leer_pregunta", "leer_secuencia"]
TIPOS_CONDUCTOR = ["conductor", "pregunta_conductor"]  # se excluyen (decisión del autor)
N_PRUEBA_PROPIA = 8              # participantes reservados para evaluar; el resto es el banco de la prueba 4
CURVA_K = [5, 10, 20]            # participantes propios para ajustar en la prueba 4
PASOS_AJUSTE = 1500

SEMILLA = 2026

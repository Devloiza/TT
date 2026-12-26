# Avances — sistema oficial

Código **validado o en uso oficial**, con una subcarpeta por objetivo, con los mismos nombres que [`../Metodologia/`](../Metodologia/README.md). Entra aquí lo de un objetivo cerrado y lo que ya se usa para producir datos del TT, aunque su objetivo siga abierto (decisión del autor, 2026-12-13). Los prototipos viven en [`../Exploration/`](../Exploration/README.md) hasta que se promueven.

La documentación técnica del sistema de adquisición (hardware, pines, protocolo serie, hilos, despliegue y bitácora) está en **[`Documentation.md`](Documentation.md)**. Este archivo solo es el índice de la carpeta.

| Carpeta | Obj. | Estado del objetivo | Metodología |
|:--|:--:|:--|:--|
| [`obj2_dispositivo/`](obj2_dispositivo/) | 2 | 🟢 Cerrado | [`obj2_dispositivo.md`](../Metodologia/obj2_dispositivo.md) |
| [`obj3_base_de_datos/`](obj3_base_de_datos/README.md) | 3 | ⏸️ En pausa (~57 %, desde el 2026-12-26); el programa de sesión ya grabó 28 participantes | [`obj3_base_de_datos.md`](../Metodologia/obj3_base_de_datos.md) |

## Rutas de los datos

[`rutas_datos.py`](rutas_datos.py) dice dónde están los datos pesados (voz, bases públicas, grabaciones del dispositivo y modelos) y lo importan los programas de `obj2_dispositivo/`, `obj3_base_de_datos/` y `Exploration/Clasificador/`. Todo va dentro de `Datos/` (`BD_VOZ/`, `publicas/`, `indices/`, `dispositivo/`, `modelos/`). El lugar principal es C: de cada máquina (`Descargas/Datos/`), y el disco externo `ADR_DD`, que se busca por su nombre, es el respaldo. `python Avances/rutas_datos.py` muestra qué es diferente entre los dos, y `--sincronizar` copia en los dos sentidos después de preguntar, sin borrar nada (decisión del autor, 2026-12-22; detalle en [`CLAUDE.md`](../CLAUDE.md)).

## `obj2_dispositivo/`

Lo que corre en la PC y en la Raspberry Pi.

| Archivo | Qué es | Detalle |
|:--|:--|:--|
| [`monitor_8LR.py`](obj2_dispositivo/monitor_8LR.py) | Programa principal: lee ambas ESP32-S3, sincroniza y produce frames `(512, 8)` a 16 kHz; reproduce un par de mics y graba WAV de 8 canales a `Datos/dispositivo/` de la carpeta de datos. | [`Documentation.md` §4](Documentation.md#4-arquitectura-python-monitor_8lrpy) |
| [`esp32_8micLR.txt`](obj2_dispositivo/esp32_8micLR.txt) | Firmware Arduino Master/Slave (renombrar a `.ino`): 4 mics I2S por placa, ID de canal en los bits [1:0], pulso SYNC. Audio por USB nativo (requiere `USB CDC On Boot = Enabled`) y depuración por la UART a 3 000 000 baud. | [`Documentation.md` §1–3](Documentation.md#1-hardware) |
| [`geometria.json`](obj2_dispositivo/geometria.json) | Posiciones $(x, y, z)$ de los 8 mics. Está junto al monitor porque él lo lee. **Contiene placeholders**: faltan las medidas reales $d_1$–$d_4$ (Obj. 1). | [`Documentation.md` §5](Documentation.md#5-archivo-geometriajson) |
| [`analisis.py`](obj2_dispositivo/analisis.py) | Análisis offline de una grabación WAV de `Datos/dispositivo/` (ajustar `ARCHIVO` y `MIC_ACTIVO` en el script). | — |
| [`listar_audio.py`](obj2_dispositivo/listar_audio.py) | Lista los dispositivos de salida de PyAudio con su índice, para `AUDIO_DEVICE_INDEX`. | [`Documentation.md` §12.7](Documentation.md#127-audio-de-salida-jack-35mm) |

**Punto de extensión pendiente:** el DAS se insertará en `hilo_sincronizador` de `monitor_8LR.py` ([`Documentation.md` §6](Documentation.md#6-punto-de-extensión-das-beamforming)).

## `obj3_base_de_datos/`

Programa de sesión y textos de la adquisición de voz. Índice de archivos en su [`README.md`](obj3_base_de_datos/README.md).

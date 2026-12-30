# Exploration — prototipos y herramientas

Nada en esta carpeta es código de producción. Aquí se prototipa, se diagnostica y se conserva la historia del desarrollo. Lo que funciona y pasa sus verificaciones se **promueve** a [`../Avances/`](../Avances/README.md).

| Carpeta | Estado | Para qué sirve | Documentación |
|:--|:--|:--|:--|
| [`reconstruccion_sept2026/`](reconstruccion_sept2026/) | 📦 Histórico, con herramientas vigentes | Reconstrucción por etapas del sistema de adquisición (transporte puro → 1 mic → 4 mics) que llevó a `v0.1.0`. `transport_check.py` y `diag_raw_dump.py` siguen siendo útiles para depurar problemas de transporte serie. | [`Documentation.md` §10](../Avances/Documentation.md#10-reconstrucción-por-etapas-sept-2026) |
| [`Geometria_estadistica/`](Geometria_estadistica/) | 🟡 En curso (autor) | Recopilación de fuentes e imágenes de especies de escorpiones con *slit sensilla*, de varios géneros y centradas en *Heterometrus*, para hacer estadística sobre las imágenes, como apoyo al Obj. 1 (geometría del arreglo inspirada en las *slit sensilla*). El índice de especies de `Fuentes.md` se completa conforme avanza la recopilación. `patainador.py` es la herramienta para marcar en cada foto el eje del cuerpo, las patas por pares (P1–P4, zona del basitarso) y el círculo; guarda `datos/imagenes.csv` y `datos/puntos.csv` (versionados). Las fotos van en `fotos/<orientación>/`, solo en local. La estadística es del autor (`estadistica_imagenes.py`). `estadistica_error.py` (del autor) dibuja histogramas de D, l/D, (D−l)/D, r/D y la resolución a partir de ese CSV, así que hay que correr antes el exportador. `exportar_error_proyeccion.py` exporta a `SALIDAS/Escorpiones_estadistica/` el CSV del error de proyección del centro sobre el eje, con una figura por foto procesable (foto sola y foto anotada, lado a lado). `graficas_patas.py` dibuja una figura por modo (pares y espejo) en `SALIDAS/geometria/`: mapa de calor con el IC 95 % y esquema del escorpión con los valores medios. | [`Metodologia/obj1_geometria.md`](../Metodologia/obj1_geometria.md); [`Fuentes.md`](Geometria_estadistica/Fuentes.md); uso y teclas en el encabezado de [`patainador.py`](Geometria_estadistica/patainador.py) |
| [`Clasificador/`](Clasificador/) | 🟡 En preparación (autor, con utilidades de Claude) | Clasificador habla/ruido del Obj. 4, preparado en paralelo con el Obj. 3: un flujo que se entrena con las grabaciones que haya en `Datos/BD_VOZ/` de la carpeta de datos (`Avances/rutas_datos.py`) y se reentrena conforme crece la base. Tiene `estadisticas_audios.py`, que dibuja el avance de la base (edad y grupo de edad por sexo, y duración de tramo por tipo de habla) en `SALIDAS/base_de_datos/` (la lectura es del autor y las gráficas, de Claude con su especificación); `senal.py`, la señal a 16 kHz con el pasa-altas (del autor; su gráfica, de Claude); `lectura.py`, la lectura homogénea de cualquier base a partir de su índice, `mezcla.py`, la mezcla de voz y ruido a una SNR dada por el nivel de voz activa, y `registro.py`, el registro de corridas con sus tablas y gráficas por SNR (los tres, de Claude con la especificación del autor), `particion.py`, la partición de la base propia por persona y de MUSAN por archivo y artista, guardada en `particiones/` (la de la propia, del autor; el guardado, algunas correcciones, el reparto de MUSAN y la documentación, de Claude a petición), y `Clasificador.py`, el esqueleto del flujo (del autor). Los modelos irán a `SALIDAS/<tema>/`. | [`Metodologia/obj4_clasificador.md`](../Metodologia/obj4_clasificador.md), [`Clasificador/README.md`](Clasificador/README.md) |
| [`visualizar.py`](visualizar.py) | 📦 Boceto | Grafica posiciones de micrófonos con coordenadas de prueba. Estaba en `Avances/` hasta el 2026-12-13. | — |
| [`Primeros_intentos/`](Primeros_intentos/) | 📦 Histórico | Primeros prototipos de 1, 2 y 4 micrófonos, previos a la reconstrucción. Superados por `Avances/`. | Esta página |

## `Primeros_intentos/`

Se conservan como referencia. **Pueden no funcionar tal cual con el hardware actual**: usan baudios distintos (460 800 o 921 600, contra 3 000 000 del firmware oficial), pines del ESP32-WROOM y versiones previas del protocolo de canal.

| Archivo | Qué era |
|:--|:--|
| `esp32_mic.txt` | Firmware de 1 micrófono (ESP32-WROOM, 921 600 baud). |
| `esp32_micLR.txt` | Firmware de 2 micrófonos en el bus I2S 0 del ESP32-S3 (L/R). |
| `esp32_4micLR.txt` | Firmware de 4 micrófonos con ID de canal en los bits [1:0]; antecesor de `esp32_8micLR.txt`. |
| `monitor.py`, `monitor_LR.py`, `monitor_4LR.py` | Monitores de 1, 2 y 4 micrófonos; antecesores de `monitor_8LR.py`. |
| `inmp441_audio.py`, `inmp144.py` | Captura de 1 micrófono INMP441 a WAV (16 kHz y 8 kHz). |
| `Pruebas.py` | Captura con filtrado en frecuencia (usa `filtros_fourier.py`; importa como paquete, correr desde la raíz del repo). |
| `filtros_fourier.py` | Máscaras de filtros pasa-bajos, pasa-altos, pasa-banda y notch en el dominio de Fourier. |
| `Pruebas2.py` | Explorador de 2 micrófonos: forma de onda, FFT, DAS básico y ángulo estimado en tiempo real. Es el primer intento de beamforming. |

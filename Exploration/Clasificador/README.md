# Clasificador: clasificador habla / ruido (Obj. 4)

Diseño, decisiones y corridas en [`Metodologia/obj4_clasificador.md`](../../Metodologia/obj4_clasificador.md).

En preparación desde el 2026-11-30, en paralelo con el Obj. 3 ([`CONTEXTO.md` §3.2](../../CONTEXTO.md#32-dependencias)). Un flujo que se entrena con las grabaciones que haya y se vuelve a entrenar conforme crece la base. Sus resultados son provisionales hasta que se cierre el Obj. 3.

El código es del autor, salvo las gráficas de `estadisticas_audios.py` y de `senal.py`, el lector `lectura.py`, la mezcla `mezcla.py` y el registro de corridas `registro.py`, que hizo Claude con la especificación del autor; Claude también optimizó y documentó `senal.py` a petición del autor. Claude guía y revisa ([`CLAUDE.md`](../../CLAUDE.md), "Rol de Claude y de los agentes").

| Archivo | Qué es |
|:--|:--|
| [`estadisticas_audios.py`](estadisticas_audios.py) | Avance de la base de datos: lee `sesion.json`, `frases.csv` y la duración de `audio.wav` de cada sesión (sin las P00) y dibuja tres figuras en `SALIDAS/base_de_datos/`: histograma de edad apilado por sexo, participantes por grupo de edad y sexo, y duración de tramo sin revisar por tipo de habla y estilo, que suma el audio total. La lectura es del autor; las gráficas y la corrección de la lectura de tiempos, de Claude a petición del autor |
| [`senal.py`](senal.py) | Paso 1 del clasificador: lee los tramos de una sesión, los pasa a 16 kHz y les aplica el pasa-altas vigente de `revisiones/config.json`; dibuja la frase de calibración y el silencio de referencia en `SALIDAS/clasificador/`. Su `procesamiento()` lo usa `lectura.py` |
| [`lectura.py`](lectura.py) | Lectura homogénea de cualquier base a partir de su índice (`Datos/indices/`): `leer_indice()` junta y filtra los índices, y `leer_audio()` devuelve una fila (archivo completo o pedazo de una sesión) a 16 kHz y con el pasa-altas, con `procesamiento()` de `senal.py`. Hecho por Claude con la especificación del autor |
| [`mezcla.py`](mezcla.py) | Mezcla de voz y ruido a una SNR dada (por omisión, al azar entre −5 y 10 dB, el rango del protocolo): mide la voz por su nivel activo (las ventanas con voz, sin las pausas) y el ruido por su potencia; recorta o repite el ruido al largo de la voz y devuelve la mezcla y sus dos partes escaladas (la voz limpia sirve de referencia). Con `GUARDAR_PRUEBA = True`, su prueba guarda las 40 mezclas en `Datos/local/mezclas_prueba/` (siempre en C:, no se sincroniza), con `mezclas.csv` de qué voz y ruido salió cada una, para escucharlas; cada corrida borra las anteriores. Para el conjunto de prueba, `snr_por_franja()` da 500 SNR por franja de 2.5 dB y `franja_de()` dice la franja de cada SNR. Hecho por Claude con la especificación del autor |
| [`registro.py`](registro.py) | Registro de corridas: guarda las métricas por franja de SNR que calcula el autor (matriz de confusión, exactitud balanceada, F1 por clase, curva PR y AP) con la configuración y el commit en `SALIDAS/clasificador/corridas/<fecha_hora>_<nombre>/`, dibuja métricas contra SNR, curvas PR y matrices por franja, y rehace `resumen.csv`. `comparar()` junta varias corridas en una gráfica y `fila_metodologia()` da la fila de §6. Sin argumentos, rehace el resumen. Hecho por Claude con la especificación del autor |
| [`Clasificador.py`](Clasificador.py) | Esqueleto del flujo completo (señal, espectrograma, etiquetas, red, entrenamiento y evaluación); por ahora solo importa `senal.py` |

No se versionan:

- los datos: las sesiones y las bases públicas se leen de la carpeta de datos ([`rutas_datos.py`](../../Avances/rutas_datos.py)), fuera del repo y de OneDrive ([`obj3_base_de_datos.md` §3.2](../../Metodologia/obj3_base_de_datos.md#32-consentimiento-y-datos-personales));
- los modelos entrenados y las gráficas: van a `SALIDAS/<tema>/` (las figuras de avance, a `SALIDAS/base_de_datos/`).

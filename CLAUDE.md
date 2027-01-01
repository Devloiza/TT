# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Trabajo Terminal (TT) de Ingeniería Biónica — UPIITA-IPN, proyecto `DTA.MI.2026-2.5BM1.LMP.01`: sistema de localización acústica multimicrófono inspirado en el sensado vibracional de escorpiones, para mejorar la inteligibilidad del habla en entornos ruidosos (hipótesis: ≥10% de mejora en STOI/PESQ y ≥3 dB de SNR frente a un arreglo lineal uniforme con DAS convencional, para SNR de entrada entre −5 y 10 dB).

**Fuente de verdad de alcance:** `CONTEXTO.md` (raíz del repo) es el documento base — destila `PROTOCOLO_TT.pdf` en compromisos verificables, el orden de construcción y sus extensiones. **Leerlo antes de cualquier decisión de alcance.** Jerarquía: `PROTOCOLO_TT.pdf` (institucional, no versionado en git) > `CONTEXTO.md` > `Avances/Documentation.md` (bitácora técnica, describe la implementación, no define alcance) > el código.

Distinción que gobierna las prioridades: lo que está en el protocolo es **compromiso** (no negociable); lo demás es **extensión** y no se trabaja antes de cerrar el compromiso que la contiene. `CONTEXTO.md` §0 y §4.

**`CONTEXTO.md` se aplica de forma rígida**, para la sesión principal y para todos los agentes. Sin excepciones "de exploración". La única excepción son los prototipos de viabilidad que pide el autor (`CONTEXTO.md` §0 y la sección de rol, abajo):
- El orden de cierre de §3.2 no se salta: ningún objetivo se cierra antes que los que lo bloquean. Sí se vale **preparar** el siguiente en paralelo (diseño, metodología y código que corre con los datos que haya), y lo que se calcule es provisional (decisión del autor, 2026-11-30): se puede presentar como avance, indicando que es provisional y con qué estado de la dependencia se calculó, y se rehace al cerrarla (decisión del autor, 2026-12-26). P. ej., el DAS se puede programar antes de medir la geometría real, pero nada calculado con los placeholders de `geometria.json` cuenta ni se presenta (Obj. 1, R1).
- Ninguna extensión antes de cerrar el compromiso que la contiene.
- Si una petición contradice `CONTEXTO.md`, se señala con la sección exacta y no se ejecuta hasta que el autor decida. Si la decisión cambia el alcance, primero se actualiza `CONTEXTO.md`.

## Memoria de trabajo de Claude (entre máquinas)

@MEMORIA_CLAUDE.md

`MEMORIA_CLAUDE.md` (raíz del repo) es la memoria de Claude fuera del chat (decisión del autor, 2026-12-31). Guarda el estado de la tarea en curso, el siguiente paso, los pendientes, las decisiones abiertas y la forma de trabajar con el autor. Con ella da lo mismo trabajar desde la PC o desde la laptop.
- **Se lee al iniciar cada conversación.** La línea `@` de arriba la carga sola.
- Claude la actualiza al cerrar cada paso o decisión, sin esperar al final de la sesión, y también antes de que se resuma la conversación.
- **No se versiona** (`.gitignore`): el repo es público, y su contenido cambiaría con cada rama. Llega a la otra máquina por OneDrive, como el resto de la carpeta. Si OneDrive crea una copia en conflicto, se unen las dos y se borra la copia.
- **Es estado, no bitácora.** Lo que se cierra se borra de ahí, porque su registro ya vive en `git log`, en las corridas de `Metodologia/` y en `REGISTRO_IA.md`. Lo que cambia se reescribe en su lugar, sin agregar líneas nuevas. Se mantiene en menos de ~100 líneas, porque se carga en cada conversación.
- Lo que ya está en `CONTEXTO.md`, `Metodologia/` o este archivo se enlaza, no se copia. No lleva datos personales de los participantes.
- La memoria automática de Claude Code (`~/.claude/projects/.../memory/`) es local de cada máquina. Si se contradicen, vale `MEMORIA_CLAUDE.md`.

## Rol de Claude y de los agentes

El TT es trabajo académico del autor. Claude y todos los agentes **corrigen, guían y apoyan, pero no hacen su trabajo**:

- **No entregar código resuelto** del TT (DAS, DOA, clasificador, métricas, base de datos), ni completo ni como "versión de referencia". Tampoco pseudocódigo, salvo que el autor lo pida para algo concreto. La única excepción son los prototipos de viabilidad (ver abajo).
- **Sí se vale:**
  - dar la ecuación, el concepto o la bibliografía que se pida (verificada, nunca inventada);
  - ejemplos genéricos de uso de una librería o API, nunca aplicados al problema del TT;
  - revisar código del autor y explicar cada error y por qué ocurre. El autor lo corrige; Claude lo corrige solo si se lo pide;
  - optimizar código que el autor ya escribió, conservando su estructura.
- **Código nuevo solo con una especificación clara del autor** de qué y cómo lo quiere (p. ej. C++ para Arduino, que no domina). Si la idea no está clara, preguntar en vez de rellenar el diseño.
- **Scripts de diagnóstico y utilidades** que no son parte del TT (p. ej. `listar_audio.py`): misma regla de especificación, aunque esta puede ser breve.
- **Prototipos de viabilidad (excepción acordada el 2026-11-15).** Cuando el autor no sabe hacer algo del TT (p. ej. un modelo o un clasificador) y lo **pide explícitamente**, Claude puede implementarlo completo **solo para comprobar si es viable**. Condiciones:
  - Es para un tema concreto que el autor nombra. No se extiende a otros temas.
  - **Puede adelantarse** al orden de `CONTEXTO.md` §3.2 y a la regla de extensiones. `CONTEXTO.md` §0 lo permite desde el 2026-11-15, y es la única excepción a la aplicación rígida. Por ejemplo, el clasificador se puede probar con bases públicas antes de tener la base propia.
  - Es trabajo de la sesión principal, no de los agentes.
  - Vive en una rama propia, `claude/viabilidad-<tema>`, que **nunca se fusiona** a `main`.
  - Sus resultados y cifras no se presentan como experimentos del autor ni entran en la tesina.
  - Al terminar la prueba **se elimina**: se borra la rama, local y remota. En `REGISTRO_IA.md` se anotan su creación, su conclusión de viabilidad y su eliminación.
  - Después, el autor lo implementa y lo entiende por su cuenta. Claude vuelve a guiar y revisar, sin reutilizar el código del prototipo.
- **No decidir el diseño** (geometría, algoritmo, parámetros): dar opciones con ventajas y desventajas, y que el autor decida. No generar resultados ni cifras que puedan presentarse como experimentos del autor.
- **Tesina:** revisar y marcar con `\sobra`, `\falta`, `\sugerencia` y `\duda` (`Escrito/CODIGOS_REVISION.md`); no redactar contenido por el autor. El escrito real está en `Escrito/tesina/`, sobre la plantilla oficial UPIITA; `Escrito/pruebas/` son pruebas de LaTeX y del revisor, no contenido de la tesina (ver `Escrito/README.md`).
- **Concurso al mejor trabajo escrito:** el agente `evaluador` califica la tesina contra `Escrito/RUBRICA_CONCURSO.md` (167 puntos). Solo lee y reporta; se invoca por aspectos o archivos para no gastar de más, y completo solo como simulacro. Sus correcciones de texto las marca el `redactor`, y lo estructural lo decide el autor.
- **Plantilla UPIITA: contenido sí, forma no.**
  - El texto normal se puede modificar.
  - No se tocan los estilos (`upiita.cls`, `configuracion/`) ni los datos de la universidad.
  - Los títulos y el orden de capítulos siguen el **Anexo 3** de la academia (formato oficial, en `Referencias/`), que coincide con la rúbrica del concurso (decisión del autor, 2026-12-16; `Escrito/PLANTILLA.md`, P32). Cambiarlos es decisión del autor.
  - **Nada se borra sin preguntar.** Lo dudoso se deja marcado con `\duda{...}`, o con `% [DUDA] motivo` en `.sty`, `.cls` y `.bib`.
  - `Escrito/PLANTILLA.md` es el mapa de la plantilla y el registro de sus problemas (P01…). Cada decisión o corrección actualiza ahí el estado del problema.
- La documentación del proyecto (`README.md`, `CONTEXTO.md`, bitácora de `Documentation.md`) sí la puede mantener Claude, reflejando avances que hizo el autor.
- **Consistencia de la documentación:**
  - **Antes de cada commit** que toque documentación o estado, Claude invoca al agente `verificador`.
  - Las correcciones mecánicas que reporte (sincronizar tablas, enlaces, estados ya decididos) Claude las aplica.
  - Las que sean "decisión del autor" (alcance, `CONTEXTO.md`, contenido de la tesina) se consultan antes.
- **`CHANGELOG.md` y versiones** (decisión del autor, 2026-12-31):
  - Antes de abrir cada Pull Request, Claude invoca al agente `versionador`. Este propone las entradas de `[Unreleased]`, que van en la misma rama, y Claude las aplica.
  - Los criterios están en `.claude/agents/versionador.md` y en el encabezado de `CHANGELOG.md`. Entran solo las partes del sistema final. MENOR sube cuando se cierra un objetivo o aparece una capacidad nueva de extremo a extremo; PARCHE, con correcciones y mejoras sin capacidad nueva. `1.0.0` es el sistema completo del protocolo.
  - Cortar una versión y crear su etiqueta es decisión del autor.
- **`REGISTRO_IA.md`** es el control interno de qué hizo el autor y en qué apoyó la IA, por si hay que declararlo; no se incluye en la tesina. Claude agrega una fila cada vez que contribuya a algo del repo y **siempre llena también el aporte del autor**, sin dejarlo por completar (decisión del autor, 2027-01-01: es una bitácora de referencia). Escribe solo lo que observó en la sesión o lo que consta en la documentación. Los commits en que Claude participa llevan `Co-Authored-By: Claude`.

Antecedente: en oct 2026 se eliminó `Exploration/beamforming_algorithms/`, una exploración de DAS/DOA que Claude hizo casi por completo (commit `610d0c6`). Ese caso es el origen de la regla de prototipos de viabilidad: se permiten, pero solo a petición, aislados en su rama y con fecha de eliminación.

## Flujo de trabajo con git

Trabajan dos personas en el repo (Arturo y Atenea; regla acordada el 2026-10-28):

- **Nadie hace commit directo a `main`.** Todo se trabaja en una rama por tarea, con el formato `persona/tarea` (p. ej. `arturo/portada`, `atenea/geometria-estadistica`).
- **Para empezar una tarea:** `git switch main`, `git pull --ff-only` y `git switch -c persona/tarea`.
- **Para integrar:** se sube la rama (`git push -u origin persona/tarea`) y se abre un **Pull Request en GitHub** hacia `main`. Se fusiona desde GitHub, y la otra persona puede revisarlo. Al fusionar, la rama se borra.
- **Claude:**
  - trabaja siempre en la rama de la tarea en curso; si está en `main`, crea la rama antes de cualquier commit;
  - sube su rama, pero abre o fusiona Pull Requests solo cuando el autor lo pide; antes de abrir uno, pasa el `versionador`;
  - nunca hace `push --force` ni reescribe la historia de `main`;
  - si un push se rechaza por cambios de la otra persona, integra con `git pull --rebase` sobre su propia rama y revisa los cambios ajenos antes de seguir.

## Setup y comandos

No hay build system, linter ni suite de tests — es un proyecto de investigación con scripts Python ejecutados directamente.

```powershell
py -3.11 -m venv "$env:USERPROFILE\.venvs\tt"                                    # una vez por máquina
& "$env:USERPROFILE\.venvs\tt\Scripts\python.exe" -m pip install -r requirements.txt
& "$env:USERPROFILE\.venvs\tt\Scripts\Activate.ps1"
```

**Modelo de Claude:** `.claude/settings.json` (versionado) usa el alias `opus`, que toma el Opus más reciente que conoce la versión instalada de Claude Code. Para usar un modelo nuevo basta actualizar la extensión de Claude Code en cada máquina. No se fija una versión concreta (p. ej. `claude-opus-5-6`), porque se quedaría atrás.

En Windows, el venv va **fuera del repo**, uno por máquina. El repo está en OneDrive, y un venv guarda la ruta absoluta de su Python: sincronizado, se rompe en la otra máquina (`No Python at 'C:\Program Files\Python311\python.exe'`, nov 2026). La carpeta `venv/` del repo en Windows es la vieja; no usarla. En la Raspberry Pi no aplica: no usa OneDrive y su venv puede quedarse en `venv/` (`Documentation.md` §12.4).

Ejecutar el sistema completo de adquisición (requiere ambos ESP32-S3 conectados por USB *antes* de arrancar el script):

```bash
python Avances/obj2_dispositivo/monitor_8LR.py
```

Puertos serie por variable de entorno (evita hardcodear por máquina; default Windows `COM7`/`COM5`, los **USB nativos**, VID `303A`; cada placa expone además un COM del CH343, VID `1A86`, que solo lleva la depuración):

```bash
export ESP1_PORT=/dev/ttyACM1   # Linux/Raspberry Pi
export ESP2_PORT=/dev/ttyACM3
```

Otras variables de entorno relevantes de `monitor_8LR.py`: `SKIP_AUDIO=1` (desactiva PyAudio para diagnosticar contención de CPU), `AUDIO_DEVICE_INDEX` (fuerza dispositivo de salida — usar `python Avances/obj2_dispositivo/listar_audio.py` para listarlos), `AUTO_CYCLE_SECONDS` (recorre los 4 pares de mics sin teclado, para demos), `debug=true` como argumento (DEBUG está apagado por defecto).

Comandos en tiempo real del monitor: teclas `1`-`4` cambian el par de mics en escucha, `g` graba un WAV de 8 canales a `Datos/dispositivo/` de la carpeta de datos (ver abajo), `q` sale.

Análisis offline de una grabación (`Datos/dispositivo/*.wav`): `python Avances/obj2_dispositivo/analisis.py` (ajustar `ARCHIVO`/`MIC_ACTIVO` en el propio script).

Resultados generados (gráficas, tablas) van siempre a `SALIDAS/`, **en una subcarpeta por tema** (`SALIDAS/<tema>/`, p. ej. `base_de_datos/`; regla del autor, 2026-12-13), nunca sueltos en su raíz. No se versionan (ver `.gitignore`), solo `SALIDAS/README.md` como marcador, que lista las subcarpetas.

**Datos pesados** (voz, bases públicas, grabaciones del dispositivo y modelos; decisión del autor, 2026-12-22): el lugar principal es C: de cada máquina (`Descargas/Datos/`), con todo, también las bases públicas, para entrenar sin depender del disco mecánico. Todo va dentro de `Datos/` (`BD_VOZ/`, `publicas/` con una carpeta por base, `indices/`, `dispositivo/`, `modelos/`). El disco externo `ADR_DD`, que se busca por su nombre y no por la letra, es el respaldo y el puente entre máquinas, con la misma estructura. La excepción es el estado local y las salidas de prueba de cada máquina (p. ej. `revisor_local.json` y las mezclas de prueba de `mezcla.py`), que se quedan siempre en `Descargas/Datos/local/` y no se sincronizan. Todo programa toma las rutas de `Avances/rutas_datos.py`; `python Avances/rutas_datos.py` muestra qué es diferente entre C: y el disco, y `--sincronizar` además copia en los dos sentidos, después de mostrar lo que hará y preguntar (nunca borra). Antes de regenerar un índice hay que sincronizar: `indice_bases.py` se detiene si el disco tiene índices más nuevos o que faltan en C:. Las grabaciones propias se guardan siempre en WAV (o FLAC), nunca en `.npy`. Nada de esto va al repo ni a OneDrive.

## Arquitectura

### Hardware → firmware → Python

Dos ESP32-S3 (Arduino, `Avances/obj2_dispositivo/esp32_8micLR.txt`), Master y Slave, cada uno lee 4 micrófonos I2S ICS-43434 (2 buses × modo estéreo L/R) y transmite el audio por el **USB nativo** (`Serial`, HW CDC). Por ahí el baud no importa.

- La depuración sale aparte, por `Serial0` (UART0, puerto CH343, a 3,000,000 baud).
- Esto requiere `USB CDC On Boot = Enabled` al flashear **cada** placa. La opción se reinicia, por ejemplo, al cambiar de Board.
- Con la opción desactivada, `Serial` se vuelve la UART0: el audio sale por el CH343, el baud se vuelve crítico y la depuración se mezcla con el audio.
- Esto se corrigió el 2026-11-07. La conclusión de sept 2026 de que comparten la UART era un síntoma. Detalle en `Avances/Documentation.md` §2.1.

Formato del frame por placa: 512 muestras interleaved `[Mic1_s0, Mic2_s0, Mic3_s0, Mic4_s0, Mic1_s1, ...]`, int16, con el **ID de canal codificado en los bits [1:0]** de cada muestra (`0xFFFC` para extraer el audio puro). Esta codificación es lo que permite a Python detectar y corregir desalineamiento del stream.

Al arranque, el Master envía un pulso SYNC (GPIO10, 10 µs) tras 500 ms de espera; el Slave lo espera (timeout 15 s) antes de iniciar I2S, para alinear el muestreo entre ambas placas en hardware.

### Pipeline Python (`Avances/obj2_dispositivo/monitor_8LR.py`)

Arquitectura de hilos productor/consumidor con colas `Queue` de tamaño fijo (política drop-oldest si se llenan):

```
hilo_lector ESP1 ─┐
                   ├─► hilo_sincronizador ─► q_combinada (CHUNK, 8) ─► hilo reproductor (PyAudio)
hilo_lector ESP2 ─┘
```

- `hilo_lector` (uno por placa): lee bytes serie, valida el patrón de canal `[0,1,2,3]` en `N_VERIF_SYNC` grupos consecutivos antes de aceptar sincronización/realineamiento (evita falsos positivos — el ID de canal son solo 2 bits), prueba ambas paridades de byte al buscar offset (un desplazamiento de un número impar de bytes es irrecuperable si solo se prueba una paridad), produce frames `(CHUNK, 4)`.
- `hilo_sincronizador`: empareja frames de ambas placas (descarta ambos si uno no llega en 50 ms) y produce el frame combinado `(CHUNK, 8)` — **este es el único punto de extensión para el DAS** (delay-and-sum beamforming), aún no implementado.
- `reproducir`: extrae el par activo del frame de 8 canales y lo manda a PyAudio.
- Normalización: int16 → float32 `[-1.0, 1.0]` (÷32768); canales deshabilitados se fuerzan a `0.0`.

La búsqueda de offset de realineamiento está vectorizada con `numpy.lib.stride_tricks.sliding_window_view` — un loop de Python por offset candidato fue, en el pasado, lo bastante lento en Raspberry Pi como para retrasar la lectura serial y causar más desalineamiento. Cualquier código nuevo en el pipeline en tiempo real debe mantener ese mismo cuidado de vectorización (ver decisión de arquitectura abajo).

### `geometria.json`

Posiciones físicas (x, y, z en metros) de los 8 micrófonos, necesarias para calcular retardos del DAS. Actualmente son placeholders — las mediciones reales del arreglo (separaciones $d_1$-$d_4$ entre pares LR1-LR4) siguen pendientes (ver `Avances/Documentation.md` sección Pendientes).

### Decisión de arquitectura: Python, no Rust

Se evaluó y descartó (por ahora) reescribir partes en Rust. Decisión: quedarse en Python + NumPy/SciPy vectorizado; no optimizar anticipadamente. Razonamiento completo en `Avances/Documentation.md` sección 14.1 — en resumen: los problemas de rendimiento encontrados hasta ahora fueron bugs de loops no vectorizados (no un límite del lenguaje), el DAS y GCC-PHAT/TDOA son computacionalmente triviales para NumPy, hay ~32 ms de presupuesto por frame a `CHUNK=512`/16 kHz, y la evaluación de métricas (PESQ/STOI/SNR) es offline sin presión de tiempo real. No reabrir esta decisión sin evidencia de un cuello de botella medido.

### `Avances/`

Sistema oficial: código validado o en uso oficial, una subcarpeta por objetivo con los mismos nombres que `Metodologia/` (decisión del autor, 2026-12-13; índice en `Avances/README.md`). Entra lo de un objetivo cerrado y lo que ya produce datos del TT aunque su objetivo siga abierto. `Documentation.md` se queda en la raíz de `Avances/`.

- `obj2_dispositivo/` — Obj. 2 (cerrado): `monitor_8LR.py`, `esp32_8micLR.txt`, `geometria.json` (junto al monitor, que lo lee), `analisis.py` y `listar_audio.py`.
- `obj3_base_de_datos/` — Obj. 3 (en pausa desde el 2026-12-26, ~57 %, para avanzar los Obj. 4 y 5; `CONTEXTO.md` §3.4): textos de la sesión en `textos_prueba/`: listas *Sharvard* (`Lists_SHARVARD.txt`, con las propuestas del autor) y su adaptación a México (`Lists_SHARVARD_MX.txt`, `adaptaciones_SHARVARD_MX.csv`), `calibracion.txt`, `preguntas.txt` (habla libre, solo en pantalla), la lectura continua y `fuentes_imagenes.csv`; además, `configurar_audio.py` (prueba de micrófono una vez por máquina), `presentador_frases.py`, programa de sesión, `espectro_ruido.py`, espectro del ruido del lugar o de una sesión, `f0_participantes.py`, F0 de cada participante para elegir el corte del pasa-altas (diagnóstico), `detectores.py`, avisos para la revisión de las sesiones, `revisor_sesiones.py` (con `revision_datos.py`), herramienta de validación de los pedazos de las sesiones, `indice_bases.py`, índice CSV de cada base (pública o propia) en `Datos/indices/`, y `cortes.py`, cortes automáticos de cada sesión en pedazos para validar (`revisiones/<sesión>/cortes.csv`); los nueve programas los hizo Claude con la especificación del autor. Las revisiones (solo etiquetas y tiempos) se versionan en `revisiones/`. El guion del conductor y el consentimiento son del autor y están en `Referencias/` (locales). No se versionan las imágenes (`image/`, de Pexels) ni la configuración de audio (`config_audio.json`). Las grabaciones se guardan fuera del repo y de OneDrive, en `Datos/BD_VOZ/` de la carpeta de datos (`Avances/rutas_datos.py`). Diseño en `Metodologia/obj3_base_de_datos.md`.

### `Exploration/`

Prototipos y herramientas de diagnóstico; no es código de producción del TT (índice en `Exploration/README.md`):

- `reconstruccion_sept2026/` — reconstrucción incremental por etapas del sistema completo (transporte puro → 1 mic → 4 mics), referencia histórica y herramientas para depurar transporte serie.
- `Primeros_intentos/` — prototipos históricos de 1–4 mics; usan baudios y pines viejos.
- `visualizar.py` — boceto que grafica posiciones de micrófonos de prueba (estaba en `Avances/`).
- `Geometria_estadistica/` — trabajo del autor, en curso: recopilación de fuentes e imágenes de escorpiones con *slit sensilla* de varios géneros, centradas en *Heterometrus*, para hacer estadística sobre imágenes, como apoyo al Obj. 1 (geometría bioinspirada). Los enlaces vacíos del índice de `Fuentes.md` son pendientes de la recopilación, no errores. `patainador.py` es una utilidad de anotación hecha por Claude con la especificación del autor (eje del cuerpo, patas P1–P4 con lado deducido, círculo por ajuste o mínimo, dos CSV en `datos/`); `estadistica_imagenes.py` y el análisis son del autor (Claude lo revisa y corrige a petición); `graficas_patas.py` es la parte visual hecha por Claude con la especificación del autor, y `exportar_error_proyeccion.py` es una utilidad de exportación para un asesor, también de Claude. `estadistica_error.py` (histogramas del error de proyección) es del autor; Claude lo reordenó a petición. Metodología completa en `Metodologia/obj1_geometria.md`. Las fotos (`fotos/`) no se versionan.
- `Clasificador/` — clasificador habla/ruido del Obj. 4, en preparación en paralelo con el Obj. 3 (`CONTEXTO.md` §3.2): un flujo que se entrena con las grabaciones que haya y se reentrena conforme crece la base. El código es del autor, salvo las gráficas de `estadisticas_audios.py` (avance de la base: edad y grupo de edad por sexo, y duración de tramo por tipo de habla, en `SALIDAS/base_de_datos/`), que hizo Claude con la especificación del autor, la gráfica de `senal.py` y su optimización y documentación (también de Claude, a petición del autor), y el lector homogéneo `lectura.py` (cualquier base a partir de su índice, a 16 kHz y con el pasa-altas), también de Claude con la especificación del autor, igual que la mezcla `mezcla.py` (voz y ruido a una SNR dada, por el nivel de voz activa) y el registro de corridas `registro.py` (guarda y grafica por franja de SNR las métricas que calcula el autor). La partición por persona `particion.py` es del autor; Claude escribió su guardado (en `particiones/`, versionado), corrigió y completó `cuotas()` y `personificador()`, generalizó `cuotas()` y `ordenar()` a cualquier estrato y unidad, escribió `repartir()` con el ciclo del autor, hizo el reparto de MUSAN (por archivo y, en la música, por artista) y el conjunto de cada fila del índice (`asignar_conjuntos()`), y la documentó y optimizó, a petición del autor. El `Dataset` `dataset.py` es del autor; Claude optimizó su elección de pedazos, cambió su piso al silencio de referencia y escribió el ruido de sesión y las funciones de medición del `DataLoader` (`medir_cargador()` y `comparar_num_workers()`), a petición del autor. El modelo `modelo.py` (tipo GTCRN) y el ciclo de entrenamiento `entrenar.py` (en curso) son del autor, con la guía de Claude. Claude documentó y optimizó `dataset.py`, `modelo.py` y `entrenar.py`, a petición del autor. El clasificador lee las sesiones y las bases públicas de la carpeta de datos (`Avances/rutas_datos.py`) y guarda los modelos en su `Datos/modelos/`. Metodología en `Metodologia/obj4_clasificador.md`.

### Mapa de documentación

`README.md` (portada: qué es, qué será, estado) → `CONTEXTO.md` (alcance, autoritativo; §3.4 es la tabla de estado y debe mantenerse sincronizada con `README.md` §3) → `Avances/Documentation.md`, `Metodologia/` (metodología por objetivo: procedimiento, ecuaciones, decisiones y corridas; insumo para la tesina, no texto de ella) y READMEs de carpeta (implementación) → código.

## Notas operativas importantes

- Conectar siempre ambos ESP32 por USB *antes* de correr `monitor_8LR.py`.
- Un desalineamiento periódico (~0.2 % de frames, `Realineado offset=...`, cada ~16 s) **no es esperado**. Indica que el audio está saliendo por la UART: una placa tiene `USB CDC On Boot` en *Disabled* o Python abre el COM del CH343. La línea de depuración, cada 500 frames, se mezcla con el audio. Por el USB nativo hay cero realineamientos aun con `DEBUG true`.
- Si aparecen muchos `WARN Desalineamiento`, revisar primero que Python lea los COM nativos y que `USB CDC On Boot` esté en *Enabled*. Solo si se lee por la UART, revisar que el baud coincida. Al final, sospechar de pérdida de bytes por USB.
- En Raspberry Pi: el usuario necesita los grupos `dialout` (puertos serie) y `audio`; cada ESP32-S3 en modo Hardware CDC and JTAG expone dos `/dev/ttyACM*` (usar el de grupo `dialout`, no `plugdev`). Con el hub interno de la placa aparece también el CH343. El de datos es el nativo, VID `303A`; verificar con `ls -l /dev/serial/by-id/`.

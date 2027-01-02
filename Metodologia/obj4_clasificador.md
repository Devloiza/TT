# Obj. 4: Clasificador habla / ruido

> **Objetivo específico 4** ([`CONTEXTO.md` §2.3](../CONTEXTO.md#23-objetivos-específicos-textual-del-protocolo)): elaborar un modelo de clasificación entre señales de habla y ruido a partir de la base de datos propuesta.

**Estado:** en preparación desde el 2026-11-30, en paralelo con el Obj. 3 ([`CONTEXTO.md` §3.2](../CONTEXTO.md#32-dependencias), dependencias parciales). Ya hay lectura y preparación de la señal (`senal.py`, del autor, y `lectura.py`), la mezcla de voz y ruido (`mezcla.py`), el registro de corridas (`registro.py`), la partición de la base propia y de MUSAN (`particion.py`; la de la propia, del autor), el `Dataset` (`dataset.py`, del autor), el modelo (`modelo.py`, del autor), el ciclo de entrenamiento (`entrenar.py`, del autor; en curso: la etapa 1 ya se entrenó 10 épocas, §5) y el esqueleto del flujo (`Clasificador.py`); hubo un prototipo de viabilidad de Claude, ya eliminado (§8). El objetivo no se cierra antes que el Obj. 3. Todo resultado calculado con la base incompleta es **provisional**: se puede presentar como avance, indicando que es provisional y con qué sesiones se calculó, y se rehace con la base final ([`CONTEXTO.md` §3.2](../CONTEXTO.md#32-dependencias), decisión del 2026-12-26). Desde el 2026-12-26, el Obj. 4 es prioridad junto con el Obj. 5, con el Obj. 3 en pausa.

**Autoría:** el diseño, las decisiones y el código son de los autores, salvo lo que Claude hizo con la especificación del autor: el lector `lectura.py`, la mezcla `mezcla.py`, el registro de corridas `registro.py`, las gráficas de `estadisticas_audios.py` y de `senal.py`, la optimización y documentación de `senal.py` y de `particion.py`, y, en `particion.py`, el guardado, las correcciones de `cuotas()` y `personificador()`, la generalización de `cuotas()` y `ordenar()` a cualquier estrato y unidad, `repartir()` con el ciclo del autor, el reparto de MUSAN y el conjunto de cada fila (`asignar_conjuntos()`), y, en `dataset.py`, la optimización de la elección de pedazos, el piso desde el silencio de referencia, el ruido de sesión y las funciones de medición del `DataLoader` (`medir_cargador()` y `comparar_num_workers()`), y la documentación y optimización de `dataset.py`, `modelo.py` y `entrenar.py`, a petición del autor. Claude da opciones, conceptos y bibliografía verificada, y revisa el código (detalle en [`REGISTRO_IA.md`](../REGISTRO_IA.md)).

---

## 1. Compromisos del protocolo que este objetivo atiende

| Compromiso | Qué pide | Cómo se atiende |
|:--|:--|:--|
| Obj. 4 | Un modelo de clasificación entre habla y ruido | Este documento |
| p. 8 | "Esta base se usará para entrenar un modelo de clasificación entre habla y ruido" | El modelo se entrena con la base del Obj. 3 ([`obj3_base_de_datos.md`](obj3_base_de_datos.md)) |
| D7 (p. 7) | Dos estrategias: mezclas sintéticas de **bases públicas** y grabaciones propias **con el dispositivo** | Desde la primera versión se entrena con bases públicas y grabaciones propias (§2, decisión del 2026-12-21). Las grabaciones con el arreglo son compromiso y entran cuando existan |
| Fig. 2 ([`CONTEXTO.md` §3.1](../CONTEXTO.md#31-cadena-de-bloques-del-protocolo-fig-2)) | La clasificación corre en paralelo con la estimación de la dirección y alimenta la integración | Se integra en el Obj. 6 |
| C4 | El sistema se evalúa con SNR de entrada de −5 a 10 dB | Al integrarse (Obj. 6), el clasificador tendrá que funcionar en ese rango |
| Gantt, meta 10 | "Clasificación de voz y ruido", 3 semanas, en TT2 ([`CONTEXTO.md` §3.3](../CONTEXTO.md#33-correspondencia-con-el-gantt-tabla-2-del-protocolo)) | La preparación adelanta trabajo de esa meta |

**Arquitectura (decisión del autor, 2026-12-19), no exigida por el protocolo:** tipo GTCRN ([`CONTEXTO.md` §4.2](../CONTEXTO.md#42-post-filtro-neuronal-de-un-canal-tipo-gtcrn-después-del-beamforming)) con una salida de clasificación por cuadro, implementada y entrenada por el equipo (§4.4). GTCRN es una red de **mejora** de voz; usar su máscara como detector se descartó en el prototipo de viabilidad (§8).

## 2. Idea de trabajo (decisión del autor, 2026-11-30)

- **Un flujo completo que se entrena con lo que haya.** Con dos grabaciones el modelo no sirve, pero muestra que el flujo hace lo que tiene que hacer: lee los datos, entrena, evalúa y guarda. A partir de ahí, lo que falta son datos.
- **Actualizar es volver a entrenar.** Conforme crece la base, se vuelve a correr sin cambiar el código: el flujo lee de la base lo que exista en ese momento.
- **Primera versión, con bases públicas y grabaciones propias (decisión del autor, 2026-12-21; antes, solo propias):** las bases públicas dan el volumen y las sesiones del Obj. 3 (P01 en adelante) ajustan al dominio, las dos estrategias de D7. Razón del autor: sin volumen no se puede comprobar nada; el volumen propio no basta para entrenar ([`CONTEXTO.md` R11](../CONTEXTO.md#5-riesgos-conocidos)).
- **Base pública de voz, por elegir entrenando y comparando** (decisión del autor, 2026-12-21): inglés (LibriSpeech, la del prototipo) contra una base en español que el autor descargará. Sus resultados son provisionales, como todo lo calculado antes de cerrar el Obj. 3. *Reemplazada el 2026-12-29 por el entrenamiento en tres etapas (abajo), que usa las dos.*
- **Entrenamiento en tres etapas** (decisión del autor, 2026-12-29). Cada etapa parte de los pesos de la anterior y va de mucho volumen general a poco volumen del dominio:

  | Etapa | Voz | Ruido | Validación (para detener el entrenamiento) | Qué aprende |
  |:--|:--|:--|:--|:--|
  | 1 | LibriSpeech (inglés) | MUSAN | LibriSpeech `dev` con ruido de validación de MUSAN | qué es habla, con mucho volumen (~100 h) |
  | 2 | MLS (español) y CIEMPIESS (solo entrenamiento) | MUSAN | MLS `dev` con ruido de validación de MUSAN | el español (~935 h) |
  | 3 | base propia: los pedazos del AT2020 y, cuando existan, las re-grabaciones con el arreglo de un subconjunto de frases ([`obj3` §6](obj3_base_de_datos.md#6-habla-con-ruido-re-grabación-en-el-cubículo)) | el de las sesiones y MUSAN | validación de la base propia (hoy, 4 personas) | el español de México y cómo suena por el dispositivo (ajuste fino) |

  La partición de §4.5 es la misma en las tres etapas, así que ninguna voz ni ruido de prueba se ve en ninguna. Razón del autor: aprovechar al máximo las bases públicas y compensar los pocos datos propios (R11). La etapa 3 es la que cumple literalmente el compromiso de entrenar con la base del Obj. 3 (§1); las etapas 1 y 2 son la estrategia de mezclas sintéticas con bases públicas (D7).
  - **Contra el olvido** (que la etapa 3 borre lo aprendido antes, o que memorice a las pocas personas propias): siempre tasa de aprendizaje baja, pocas épocas y detención temprana por la validación propia, más **repaso** (mezclar en cada lote una fracción de voz de las etapas 1 y 2), **congelar** el codificador o las dos cosas. Cuál, por decidir (§8).
  - **Cómo se mide:** durante el desarrollo, el modelo de cada etapa se evalúa en la validación de LibriSpeech (`dev`), la de MLS (`dev`) y la propia, con el ruido de validación de MUSAN y las mismas franjas de SNR (§4.6). Si al afinar baja mucho en LibriSpeech y MLS, olvidó; si la validación propia empeora mientras el entrenamiento mejora, sobreajusta. Las variantes se eligen así, por la validación. La prueba no se usa hasta la evaluación final ([`obj3` §3.3](obj3_base_de_datos.md#33-partición-híbrida)); ahí se reporta el modelo de cada etapa, antes y después de afinar.
  - **Re-grabación:** las re-grabaciones (de un subconjunto fijo de frases, [`obj3` §6](obj3_base_de_datos.md#6-habla-con-ruido-re-grabación-en-el-cubículo)) heredan las etiquetas de su pedazo del AT2020 por alineación en el tiempo y el conjunto de su persona: las de una persona de prueba son de prueba. Mientras no existan, la etapa 3 usa solo los pedazos del AT2020 y sus resultados son provisionales.

## 3. Datos disponibles

Las sesiones están en `Datos/BD_VOZ/<código>_<fecha>/` de la carpeta de datos (`Avances/rutas_datos.py`), fuera del repo y de OneDrive ([`obj3_base_de_datos.md` §3.2](obj3_base_de_datos.md#32-consentimiento-y-datos-personales)). Cada una tiene:

| Archivo | Contenido |
|:--|:--|
| `audio.wav` | Una sola toma continua, 48 kHz y 24 bits, del AT2020 |
| `frases.csv` | Inicio y fin de cada tramo (s, en el reloj del audio), con su `tipo`, su `estilo` y las marcas `marcada`, `interrumpida` y `repetida` ([`obj3_base_de_datos.md` §4.5](obj3_base_de_datos.md#45-programa-de-presentación-avancesobj3_base_de_datospresentador_frasespy)) |
| `sesion.json` | Datos de la persona (código, edad, `grupo_edad`, sexo), lugar, ritmo y eventos |

**Al 2026-12-10:** 28 participantes (P01–P28). Las sesiones P00 son de prueba y no cuentan.

Qué aporta cada parte de la sesión:

- **Voz de la persona:** los tramos `calibracion`, `frase`, `lectura`, `secuencia`, `imagen` y `pregunta`. Un tramo contiene también las pausas dentro del habla, porque `frases.csv` marca el inicio y el fin de la tarea, no de cada palabra.
- **Sin voz de la persona:** el `silencio_referencia` (30 s del ruido del lugar al inicio de cada sesión), los silencios entre frases y los descansos (huecos entre tramos), y los tramos `leer_pregunta` y `leer_secuencia` (la persona lee en silencio).
- **Voz del conductor:** los tramos `conductor` y, mezclada con la del niño, `pregunta_conductor`. Desde el 2026-12-23 va como `voz_fondo` (voz que no es del hablante objetivo), y en `pregunta_conductor` se asigna al validar cada pedazo ([`obj3` §4.11](obj3_base_de_datos.md#411-cortes-automáticos-avancesobj3_base_de_datoscortespy)).
- **Tramos dudosos:** `marcada = 1`, `interrumpida = 1` y `repetida = 1`.

Lo que **todavía no hay:**

- los ruidos por categoría (estacionario, fluctuante, impulsivo, babble, tonal), con el AT2020 y con el arreglo ([`obj3_base_de_datos.md` §5](obj3_base_de_datos.md#5-ruido));
- la re-grabación con el arreglo y las mezclas a SNR controlado ([`obj3_base_de_datos.md` §6](obj3_base_de_datos.md#6-habla-con-ruido-re-grabación-en-el-cubículo));
- la validación de los pedazos de las sesiones: `cortes.py` ya cortó las 28 (2026-12-23, [`obj3` §4.11](obj3_base_de_datos.md#411-cortes-automáticos-avancesobj3_base_de_datoscortespy)), y el revisor ya valida pedazos (2026-12-23, [`obj3` §4.9](obj3_base_de_datos.md#49-herramienta-de-revisión-avancesobj3_base_de_datosrevisor_sesionespy)); falta validar. Reemplaza al etiquetado fino a mano en tres clases ([`obj3_base_de_datos.md` §4.4](obj3_base_de_datos.md#44-procesamiento-y-etiquetas)).

Por eso, en las grabaciones propias la clase "ruido" sale únicamente del ruido del cubículo o del auto durante las sesiones; los ruidos variados vienen, por ahora, de las bases públicas (§2).

**Bases públicas descargadas** (2026-12-22, en `Datos/publicas/` de la carpeta de datos): LibriSpeech (dev-clean, test-clean y train-clean-100, inglés), Multilingual LibriSpeech en español, CIEMPIESS (LDC2015S07, español de México, CC BY-SA 4.0) y MUSAN (ruido, música y voz). Cada base, y también la propia, tiene su índice en `Datos/indices/<base>.csv`, con clase, partición, hablante, sexo, duración y formato por archivo ([`obj3_base_de_datos.md` §4.10](obj3_base_de_datos.md#410-índice-de-las-bases-avancesobj3_base_de_datosindice_basespy)). El clasificador lee de ahí qué archivos usar, con `Exploration/Clasificador/lectura.py` (§5).

## 4. Decisiones pendientes del autor

Cada una con sus opciones. Las decide el autor; al decidir, pasa a §7.

### 4.1 Unidad de clasificación

| Opción | A favor | En contra |
|:--|:--|:--|
| Ventanas cortas (decenas de ms) | Resolución fina; es lo que necesita una decisión cuadro a cuadro en el sistema integrado | Requiere etiquetas finas: con las de `frases.csv`, las pausas dentro de un tramo quedarían como "habla" |
| Segmentos de 1–2 s | Las etiquetas de `frases.csv` alcanzan casi tal cual; menos ejemplos que etiquetar | Un segmento puede mezclar habla y pausa; decisión más lenta |

[`obj3_base_de_datos.md` §4.4](obj3_base_de_datos.md#44-procesamiento-y-etiquetas) ya prevé las dos: las tres clases permiten elegir después sin volver a etiquetar.

**Decisión del autor (2026-12-26):** ventanas cortas, con una probabilidad por cuadro, como ya suponían el modelo (§4.4) y las métricas (§4.6). Las etiquetas finas salen de la regla de energía de §4.3.

### 4.2 Clases

| Opción | A favor | En contra |
|:--|:--|:--|
| Dos clases: habla y ruido | Es lo que pide el Obj. 4 tal como está redactado | La habla con ruido de fondo tiene que caer en una de las dos; hay que definir en cuál |
| Tres clases de [`obj3` §4.4](obj3_base_de_datos.md#44-procesamiento-y-etiquetas) (habla activa, pausa, silencio largo) | Aprovecha el etiquetado del Obj. 3 | No coincide con "habla/ruido"; habría que agruparlas para reportar el Obj. 4 |

**Decisión del autor (2026-12-26):** la voz de fondo (`voz_fondo`) queda como variable de la configuración, para evaluar si vale la pena conservarla en la primera versión o si es mejor descartarla.

### 4.3 Etiquetas de la primera versión

| Opción | A favor | En contra |
|:--|:--|:--|
| Automáticas, de `frases.csv` | Ya existen; crecen solas con cada sesión | Gruesas: las pausas dentro de un tramo quedan como habla |
| Manuales, en tres clases | Finas; son las que pide [`obj3` §4.4](obj3_base_de_datos.md#44-procesamiento-y-etiquetas) | Lentas; la herramienta ya está programada (2026-12-18), pero no hay sesiones revisadas |
| Automáticas ahora, manuales después | El flujo se prueba ya y mejora sin cambiar de estructura | Los resultados con etiquetas gruesas no se comparan directamente con los de etiquetas finas |

**Decisión del autor (2026-12-23):** etiquetas por ventana **automáticas por energía**, con la regla del prototipo (abajo), **en todas las bases**, para que el criterio sea el mismo: las públicas tampoco están libres de pausas. En la base propia se aplican sobre los pedazos validados ([`obj3` §4.11](obj3_base_de_datos.md#411-cortes-automáticos-avancesobj3_base_de_datoscortespy)), no sobre los tramos enteros. La voz del conductor es `voz_fondo`, y los tramos marcados, interrumpidos o repetidos se resuelven al validar sus pedazos.

**Lo que mostró el prototipo de viabilidad (2026-12-19; sus cifras no son del TT):**

- Dentro de un tramo de voz de `frases.csv`, solo cerca de la mitad de los cuadros tiene habla: el resto son pausas y el silencio antes y después de leer.
- Ajustar con la voz propia usando el tramo entero como habla **empeoró** al modelo base, sobre todo con el ruido del lugar: aprende que el silencio del cuarto es habla. Correr los límites o meter errores encima de eso añadió poco daño.
- Ajustar con una etiqueta fina **mejoró** al modelo base. Esa etiqueta fina fue automática: un cuadro es habla si la energía de la voz (grabada de cerca) está a menos de 40 dB de su máximo y a más de 6 dB sobre la mediana del piso de ruido de su sesión, medido en el `silencio_referencia`. Es una opción más para decidir aquí; elegirla es decisión del autor.
- Para cualquier etiqueta automática hace falta que cada tramo de voz sea de la persona (sin conductor ni otras voces) y que cada sesión tenga un silencio de referencia limpio. Eso es lo que revisa el revisor de sesiones del Obj. 3.

### 4.4 Tipo de modelo

**Decidido el 2026-12-19 (§7):** tipo GTCRN con salida de clasificación por cuadro. Se conservan sus bandas ERB, su codificador (convoluciones agrupadas con atención temporal) y sus dos GRU agrupados de doble vía (DPGRNN); en lugar del decodificador y la máscara, una capa de salida da la probabilidad de habla por cuadro. Razón del autor: es más robusta con SNR muy baja.

**Inicialización** (decisión del autor, 2027-01-01): desde cero. La etapa 1 se queda como está (§5) y se pasa a la etapa 2; la comparación con arrancar desde los pesos de DNS3 queda pendiente (§8). Las dos opciones:

| Opción | A favor | En contra |
|:--|:--|:--|
| Con los pesos publicados de GTCRN (DNS3) | En el prototipo fue la versión estable entre semillas y la que mejor resistió el ruido del lugar y el nivel bajo | Son pesos entrenados por terceros: se declara como tal ([`CONTEXTO.md` §4.2](../CONTEXTO.md#42-post-filtro-neuronal-de-un-canal-tipo-gtcrn-después-del-beamforming)). Es la más sensible a etiquetas gruesas (§4.3) |
| Preentrenamiento propio (desde cero, con bases públicas) | Todo el entrenamiento es del equipo, que es lo preferido | En el prototipo, desde cero no superó a la red convolucional-recurrente de referencia y dependió más de la semilla. Necesita volumen (R11) |

Con el entrenamiento en tres etapas (§2, 2026-12-29), la etapa 1 es un preentrenamiento propio con bases públicas.

Sugerencia de Claude, por decidir: conservar una red convolucional-recurrente pequeña como referencia con la misma interfaz, para comparar las dos por STOI en el sistema integrado y no solo por la exactitud del clasificador.

### 4.5 Partición mientras hay pocas personas

La partición final ya está decidida ([`obj3_base_de_datos.md` §3.3](obj3_base_de_datos.md#33-partición-híbrida)): 10 personas de prueba que el modelo no ve hasta la evaluación final, y validación cruzada de 5 grupos con las otras 40. Mientras haya pocas, antes de decidir, las opciones para probar el flujo eran:

| Opción | A favor | En contra |
|:--|:--|:--|
| Dejar una persona fuera cada vez | Nunca mezcla a la misma persona en entrenamiento y prueba | Con 5 personas, pocas corridas y mucha varianza |
| Separar por tramos dentro de cada persona | Más ejemplos de prueba | El modelo ve a la misma persona en los dos lados y el resultado sale optimista |

**Decisión del autor (2026-12-26):** siempre 80 % entrenamiento y 20 % prueba, al azar, con la semilla guardada y un registro de en qué conjunto quedó cada unidad. Es la misma proporción que la final (10 de 50).

**Decisión del autor (2026-12-27):** cómo se reparte cada base.

| Base | Unidad | Reparto |
|:--|:--|:--|
| Propia | persona (todas sus filas van juntas, también el ruido de su sesión) | 80/20 contado en personas, balanceado por sexo y edad ([`obj3` §3.3](obj3_base_de_datos.md#33-partición-híbrida)); cuántas van a prueba sale de la regla de balance según cuántas personas haya |
| LibriSpeech, MLS | hablante | su partición oficial, que no repite voces: `train`, `dev` y `test` son entrenamiento, validación y prueba (2026-12-29) |
| CIEMPIESS | — | solo entrenamiento (abajo), sin las 700 copias de su test que están en la carpeta `train` (`repetido = 1`), para no contarlas dos veces (2026-12-29) |
| MUSAN | archivo; en la música, el artista (2026-12-29) | 80/20 por estrato de clase y fuente (`subconjunto`), con la misma regla de restos mayores |
| Propia, `ruido_lugar` | — | solo entrenamiento (2026-12-29): son dos grabaciones de 32 s, y prueba ya tiene el ruido de los lugares en las sesiones de sus personas |

- **MUSAN (decisión del autor, 2026-12-29):** la música se reparte por artista (lo da `ANNOTATIONS`), para que un mismo artista no quede en entrenamiento y en prueba. Los estratos son clase y fuente, para que cada fuente quede representada en los dos lados, salvo las de un solo artista (rfm). MUSAN usa su propio generador, para que un cambio en las personas no la mueva. El artista sale de la columna `artista` del índice ([`obj3` §4.10](obj3_base_de_datos.md#410-índice-de-las-bases-avancesobj3_base_de_datosindice_basespy)). Son 660 pistas de 77 artistas, y cuatro reglas (decisión del autor, 2026-12-29):
  - **Un artista pertenece a una sola fuente,** la que tiene más pistas suyas, y todas sus pistas siguen esa asignación. Kevin MacLeod (164 pistas en rfm, fma-western-art y hd-classical) queda en rfm; como es el único artista de rfm, va completo a entrenamiento por la regla del +1. John Harrison (12 pistas) queda en fma-western-art.
  - **"Kevin_MacLoad"** (una pista de hd-classical) es una errata de Kevin_MacLeod; el índice ya la corrige.
  - **Las 15 pistas sin anotación** (6 de fma y 9 de jamendo) van a entrenamiento: no se sabe su artista.
  - **Artistas dominantes** (p. ej. Bernd Krueger, 50 de las 75 pistas de hd-classical): se aceptan, y después se revisa qué fracción de pistas de cada fuente quedó en prueba.

- **Regla de balance (2026-12-27): restos mayores.** Los estratos son las combinaciones de sexo y grupo de edad, y se cuentan en personas. Primero se fija el total de prueba, round(0.2 · N). Cada estrato recibe la parte entera de su cuota, 0.2 · nᵢ, y las personas que faltan para llegar al total van a los estratos con mayor parte decimal (empates, por sorteo). Se descartó aplicar round(0.2 · nᵢ) a cada estrato por separado: con estratos de 1 a 3 personas, deja fuera de prueba a los adultos y adultos mayores. Con las 28 personas de hoy quedan 6 en prueba, 3 y 3 por sexo. **Un estrato de una sola persona nunca recibe el +1**, para que el modelo vea cada estrato en entrenamiento. Como su parte entera es 0, esa persona nunca va a prueba. La regla aplica igual al sortear validación. Si un día no alcanzan los estratos con más de una persona para completar el total, prueba queda con menos del 20 %.
- **Validación:** por ahora, un solo grupo: 20 % de las personas que quedan tras sacar prueba (hoy, 4), con la misma regla. La validación cruzada de 5 grupos se hace al final, para no multiplicar por 5 cada entrenamiento mientras el flujo cambia.
- **Sesiones nuevas:** las personas ya repartidas no se mueven; solo se reparten las nuevas, completando lo que le falte a cada grupo de balance. Así, las corridas siguen siendo comparables.
- **Paso a la partición final (decisión del autor, 2026-12-28):** las personas de prueba de ahora se quedan en la prueba final. Al terminar la base, la prueba se completa con personas nuevas hasta las 10, respetando el 5 y 5 por sexo de [`obj3` §3.3](obj3_base_de_datos.md#33-partición-híbrida); los restos mayores por sí solos no lo garantizan.
- **Por revisar si se vuelve relevante:** contar personas no garantiza el 80/20 en horas. Hoy la mediana es 0.16 h de voz por persona, pero hay una con 0.58 h y otra con 0.03 h. Si las horas se desvían mucho, se revisa.

**Decisión del autor (2026-12-27): CIEMPIESS solo entra en entrenamiento**, nunca en prueba. Da más español de México al modelo sin contaminar las métricas. Motivo, para reportarlo en la tesina:

- No tiene identificador de hablante. En `0001M_01ALX_17DIC12`, `01ALX` es la carpeta 01 que extrajo uno de los tres capturistas (ALX, ANG, MAB), no una persona (`docs/README.txt` de la base). Al escucharlo, el autor comprobó que un mismo `01ALX` tiene por lo menos tres voces.
- Son programas de radio (Radio IUS, UNAM) de un conductor con invitados, así que el conductor se repite en todo el corpus.
- Su partición oficial tampoco separa hablantes: los 700 archivos de `test/ciempiess` son copias de archivos de train, de las mismas carpetas y programas ([`obj3` §4.10](obj3_base_de_datos.md#410-índice-de-las-bases-avancesobj3_base_de_datosindice_basespy)).

### 4.6 Métricas del clasificador

Con clases desbalanceadas (hay mucha más voz que silencio en una sesión), la exactitud sola engaña; las opciones habituales son la matriz de confusión, la exactitud balanceada y el F1 por clase. Al integrarse, convendrá reportarlas también por nivel de SNR (C4).

**Decisión del autor (2026-12-26):**

- **Métricas:** matriz de confusión, exactitud balanceada, F1 por clase y curva de precisión contra exhaustividad con su área (AP). Para la curva, la red da una probabilidad por cuadro.
- **Quién las calcula:** el autor, en su evaluación. Claude las guarda, arma las tablas y grafica (`registro.py`, §5).
- **Por SNR:** seis franjas de 2.5 dB, de −5 a 10 dB. En el conjunto de prueba, 500 mezclas por franja (3,000 en total), con la SNR sorteada dentro de cada franja; en entrenamiento, la SNR va al azar de −10 a 15 dB (decisión del autor, 2026-12-29), más amplio que el de evaluación: da margen por el error al estimar la SNR del dispositivo, enseña con voz muy enterrada (donde la arquitectura tipo GTCRN tuvo ventaja en el prototipo, §4.4) y cubre el caso de un lugar tranquilo. La evaluación se queda en el rango comprometido. Más mezclas no agregan hablantes: la variación entre personas depende de cuántas haya en prueba.

### 4.7 Entorno y lugar del código

- **Carpeta:** [`Exploration/Clasificador/`](../Exploration/Clasificador/README.md).
- **Entorno:** solo el venv `tt` del proyecto, sin entornos aparte (decisión del autor, 2026-12-19). Al terminar, se reportan todas las librerías que usa el clasificador.
- **Librería de aprendizaje:** PyTorch (decisión del autor, 2026-12-16, por recomendación de Claude). Se instala aparte, no desde `requirements.txt`: la versión para la GPU de la laptop (RTX serie 50) necesita CUDA 12.8 y su propio índice (`pip install torch --index-url https://download.pytorch.org/whl/cu128`). En una máquina sin GPU basta `pip install torch`. En la laptop quedó `2.11.0+cu128` (2027-01-01): Smart App Control de Windows bloqueó una DLL de la `2.16.0+cu132` (la PC usa la `2.16.0`, sin CUDA); la `2.11.0` sí la acepta y da los mismos números en la prueba de 20 pasos.
- **Salidas:** los modelos entrenados, en `Datos/modelos/` de la carpeta de datos (`Avances/rutas_datos.py`; decisión del autor, 2026-12-22); las gráficas, en `SALIDAS/<tema>/`, que no se versiona; las figuras de avance de la base, en `SALIDAS/base_de_datos/`.

### 4.8 Uso de la salida en el sistema

**Idea del autor (2026-12-19):** clasificar la señal de cada micrófono para saber cuál o cuáles reciben el habla principal y, de ahí, la posición de la persona y la orientación del arreglo. Todos los micrófonos captan voz; quedarse con el más fuerte podría apuntar al ruido. La idea cuenta con la **sombra acústica**: un cuerpo entre micrófonos bloquea el camino directo del sonido hacia los del lado opuesto a la fuente.

Lo que hay que tener en cuenta:

- **Sin sombra, los micrófonos casi no se distinguen por nivel** ([`CONTEXTO.md` R10](../CONTEXTO.md#5-riesgos-conocidos)): con $R = 17$ cm, la diferencia es de ~1 a 3 dB, del orden de la tolerancia entre micrófonos MEMS. En el prototipo, la exactitud del clasificador cambió entre 0.2 y 1 punto por cada dB de SNR, así que sin sombra los canales darían casi la misma salida.
- **La sombra depende de la frecuencia.** Un cuerpo atenúa sobre todo las longitudes de onda comparables o menores que él; las más largas lo rodean por difracción. Por ejemplo, 17 cm es la longitud de onda de unos 2 kHz: un cuerpo de ese tamaño da sombra clara en las frecuencias altas de la voz y poca en las bajas. El tamaño real lo fija la geometría del Obj. 1.
- **Voces como ruido:** si el ruido son otras personas hablando, el clasificador también las marca como habla (fue su falla en el prototipo). Hace falta una regla para el hablante objetivo.

| Opción | Cómo | A favor | En contra |
|:--|:--|:--|:--|
| A. Clasificación por micrófono (idea del autor) | Un clasificador por canal; los canales con más habla dan la dirección | Directa; aprovecha la sombra del cuerpo | Depende de que la sombra dé diferencias mayores que la tolerancia entre micrófonos |
| B. Clasificación en el tiempo y dirección por TDOA | El clasificador decide qué cuadros tienen habla; la dirección se estima por diferencias de tiempo (GCC-PHAT o SRP) solo en esos cuadros | La dirección sale del tiempo de llegada (R10); los cuadros de solo ruido no votan | No resuelve cuadros donde voz y ruido suenan a la vez |
| C. Como B, por tiempo y frecuencia | Una salida por cuadro y frecuencia pondera cada frecuencia del GCC-PHAT | Localiza la voz aunque el ruido sea más fuerte en conjunto | Requiere entrenar una salida por frecuencia |

Las opciones se pueden combinar: A puede apoyarse en la sombra y B dar la dirección fina.

**Medición propuesta antes de decidir:** con el arreglo real y `monitor_8LR.py`, grabar a una persona en un ángulo conocido con ruido desde otro, y comparar entre los 8 canales el nivel por banda y la salida del clasificador. Si las diferencias son sistemáticas y mayores que la variación entre micrófonos, A es viable con la geometría elegida. La misma medición sirve para R10 y el Obj. 1.

## 5. Procedimiento

Por registrar conforme el autor avance: preparación de los datos (ventanas y etiquetas), modelo, entrenamiento y evaluación, con sus ecuaciones.

- **Lectura del audio** (`lectura.py`, hecho por Claude con la especificación del autor, 2026-12-26): una sola función para todas las bases. Lo que cambia entre ellas (ruta, formato, frecuencia y, en la base propia, `inicio_s` y `fin_s` del pedazo) viene del índice, sin un caso por base. `leer_indice()` junta los índices pedidos y los filtra por cualquier columna; `leer_audio()` devuelve la señal a 16 kHz y con el pasa-altas vigente (o sin él), con `procesamiento()` de `senal.py`. Un pedazo de la base propia se lee con 0.1 s de margen a cada lado, alineado a la rejilla de la decimación, y el margen se tira después de remuestrear y filtrar: así sale igual que si se hubiera procesado la sesión completa (diferencia máxima relativa de 4·10⁻⁸ en los 962 pedazos de P08, P13 y P28), a unos 4.5 ms por pedazo.
- **Mezcla de voz y ruido** (`mezcla.py`, hecho por Claude con la especificación del autor, 2026-12-26): mezclas sintéticas de voz y ruido; la evaluación va de −5 a 10 dB, el rango comprometido (protocolo, p. 7; `snr_por_franja()`), y el entrenamiento, de −10 a 15 dB (`snr_aleatoria()`, §4.6, 2026-12-29). La SNR es $10\log_{10}(P_\text{voz}/P_\text{ruido})$ (p. 10); el protocolo no dice cómo se mide cada potencia, y el autor eligió el **nivel de voz activa** (2026-12-26): $P_\text{voz}$ es la potencia media de las ventanas con voz (32 ms cada 10 ms, las de `cortes.py`), no la de todo el archivo, que cuenta las pausas; una ventana tiene voz si está a menos de 40 dB de la más fuerte y, si se conoce el piso de ruido, a más de 6 dB sobre él (la regla de energía de §4.3). $P_\text{ruido}$ es la potencia de todo el segmento de ruido. Así coincide con cómo el protocolo estima la SNR al evaluar, habla activa contra silencio (p. 11). El ruido se recorta al azar, o se repite, al largo de la voz y se escala; si la mezcla pasa de un pico de 0.99, las dos partes se bajan por igual, lo que conserva la SNR. Devuelve la mezcla y sus dos partes escaladas, con la voz limpia como referencia. Prueba con 40 mezclas de voz de LibriSpeech y de la base propia con ruido de MUSAN: error máximo de SNR de 2·10⁻⁶ dB, a unos 4 ms por mezcla sin contar la lectura. Para el conjunto de prueba, `snr_por_franja()` da 500 SNR por franja de 2.5 dB (§4.6) en orden al azar, para que un hablante no quede con una sola franja, y `franja_de()` dice a qué franja pertenece cada SNR. Con `GUARDAR_PRUEBA = True`, la prueba del módulo guarda sus 40 mezclas en `Datos/local/mezclas_prueba/` para escucharlas. Mezclar al vuelo es lo previsto: la lectura da de 660 a 2,300 s de audio por segundo y núcleo, según la base, y una copia a WAV de 16 kHz solo se haría si en la primera época la GPU espera datos más de un tercio del tiempo (decisión del autor, 2026-12-26).
- **Partición** (`particion.py`; la base propia, del autor, 2026-12-28; MUSAN, de Claude a petición del autor, 2026-12-29). Las dos bases que no traen partición se reparten con la regla de §4.5, con el mismo código:
  - **Unidades y estratos.** Cada unidad es una fila de una tabla con su código y las columnas de su estrato. En la propia, la unidad es la persona (`personificador()`: una fila por persona del índice; se detiene si una persona tiene más de un sexo o grupo de edad) y el estrato, (grupo de edad, sexo). En MUSAN (`unidades_musan()`), la unidad es el archivo en ruido y voz de fondo, y el artista en la música; el estrato es (clase, fuente).
  - **Cuotas** (`cuotas()`, del autor; Claude la corrigió y completó): para N unidades y un porcentaje p, el total es $T = \lfloor (pN + 50)/100 \rfloor$, es decir, round(pN/100). Cada estrato i, con $n_i$ unidades, recibe su parte entera $\lfloor p\,n_i/100 \rfloor$; las $T - \sum_i \lfloor p\,n_i/100 \rfloor$ que faltan van, una por estrato, a los de mayor resto $p\,n_i \bmod 100$, sin contar los de una sola unidad; los empates se sortean. Todo en enteros, para que los restos iguales empaten de verdad.
  - **Sorteo** (`ordenar()`, del autor): en cada estrato, los códigos ordenados se barajan con el generador y se toman los primeros $k_i$.
  - **Orden fijo** (`repartir()`, el ciclo del autor sacado a una función para usarlo con las dos bases): cuotas y sorteo de prueba con p = 20 sobre todas las unidades; después, cuotas y sorteo de validación con p = 20 sobre las que quedaron en entrenamiento. Con la misma semilla y las mismas unidades, el resultado es siempre el mismo.
  - **Generadores:** la propia usa `default_rng(888)` y MUSAN `default_rng([888, 1])`, independientes: un cambio en las personas no mueve MUSAN.
  - **Música** (`unidades_musan()`): cada artista pertenece a la fuente donde tiene más pistas (empate: la primera en orden alfabético), y todas sus pistas siguen a esa unidad. Kevin MacLeod (147 pistas en rfm, 16 en fma-western-art y 1 en hd-classical) queda en rfm, que tiene un solo artista: por la regla del +1 va completo a entrenamiento. John Harrison (8 en fma-western-art y 4 en hd-classical) queda en fma-western-art. Las 15 pistas sin anotación no forman unidad y van a entrenamiento.
  - **Guardado** (`guardar_particion()`, de Claude a petición del autor): `Exploration/Clasificador/particiones/particion_<base>.csv`, con solo el código (`hablante` en la propia, `id` en MUSAN) y el conjunto, y `particion_<base>.json`, con fecha, semilla, porcentajes, regla y conteos; el de MUSAN también trae las unidades por conjunto y qué fracción de cada fuente quedó en prueba y en validación (`resumen_musan()`). No se sobreescribe salvo a propósito (`sobreescribir=True`).
  - **Primera partición de la propia** (semilla 888, 28 personas): 18 de entrenamiento, 4 de validación y 6 de prueba (3 y 3 por sexo).
  - **Primera partición de MUSAN** (semilla 888; 2,016 archivos en 1,433 unidades: 1,356 archivos y 77 artistas). Unidades: 917 de entrenamiento, 229 de validación y 287 de prueba. Archivos: 1,358, 317 y 341. En ruido y voz de fondo, cada fuente quedó con 19.5 a 20.2 % en prueba y unos 16 % en validación (20 % del 80 %). En la música, solo 10.5 % de las pistas quedó en prueba y 15.2 % en validación, por dos causas: Kevin MacLeod (164 pistas, 25 % de la música) y las 15 pistas sin artista van a entrenamiento, y el 20 % se cuenta en artistas, no en pistas, y cada artista tiene un número distinto de pistas (de las otras 481 pistas, 14.3 % quedó en prueba). El caso de artista dominante ocurrió en validación: Bernd Krueger (50 de las 75 pistas de hd-classical) quedó ahí, y con él 67 % de esa fuente. Se acepta (regla de §4.5); se revisa si la validación de la música resulta sesgada.
  - **Conjunto de cada fila del índice** (`asignar_conjuntos()`, de Claude a petición del autor, 2026-12-29): lee las particiones guardadas, no vuelve a sortear. La propia toma el conjunto de su persona y las grabaciones `ruido_lugar` van a entrenamiento; MUSAN, el de su archivo; LibriSpeech y MLS, su partición oficial; CIEMPIESS, entrenamiento, sin las copias repetidas. Se detiene si alguna fila queda sin conjunto, p. ej. una persona de una sesión nueva que todavía no se reparte. Resultado (índices al 2026-12-29, sin las 700 copias: 283,816 filas):

    | Base | Entrenamiento | Validación | Prueba |
    |:--|--:|--:|--:|
    | Propia | 3,557 filas, 4.29 h | 789, 0.97 h | 1,081, 1.37 h |
    | MUSAN | 1,358, 73.32 h | 317, 17.42 h | 341, 18.55 h |
    | LibriSpeech | 28,539, 100.59 h | 2,703, 5.39 h | 2,620, 5.40 h |
    | MLS | 220,701, 917.68 h | 2,408, 9.99 h | 2,385, 10.00 h |
    | CIEMPIESS | 17,017, 17.80 h | — | — |

    El ruido de las sesiones va con su persona: 757 pedazos en entrenamiento (más las 2 grabaciones `ruido_lugar`), 156 en validación y 157 en prueba. La validación y la prueba de las bases públicas son mucho más grandes que las de la propia (5 a 10 h en LibriSpeech y MLS, y unas 18 h en MUSAN, contra 1 h); hay que tenerlo en cuenta al mezclar bases en el muestreo.
  - **Falta:** repartir a las personas de sesiones nuevas.
- **Ejemplos de entrenamiento** (`dataset.py`, del autor; decisiones del 2026-12-29 y 2026-12-30): cada ejemplo es la **forma de onda** de una mezcla de L = 8 s a 16 kHz con su etiqueta por cuadro; la STFT va dentro del modelo, para que el entrenamiento y el dispositivo hagan la misma preparación. Los pedazos cortos se **concatenan con pausas al azar**, de la misma persona, hasta llenar L (en la base propia, eso es también la misma sesión, porque cada persona tiene una; en LibriSpeech, un hablante puede tener varios capítulos, pero sus archivos casi nunca se concatenan porque duran más de 8 s): los acompañantes del pedazo se eligen al azar dentro de su grupo (en CIEMPIESS, el grupo es la carpeta, lo más cercano al programa), y cada pausa, también la del inicio, dura de 0.2 a 1.5 s (decisión del autor, 2026-12-30); el ruido de MUSAN es su clase `ruido` más la música sin voz (`con_voz = 0`; el canto haría ambigua la etiqueta), y de cada ruido se leen solo L segundos en un punto al azar; la SNR de validación va de −5 a 10 dB, el rango de evaluación, para que la detención temprana mida lo mismo que se reporta (decisión del autor, 2026-12-30); la etiqueta por cuadro sale de la voz limpia, en la rejilla del modelo (ventana de 512 muestras y avance de 256: 16 ms), con la regla de §4.3; en la base propia, el piso es el de §4.3: la mediana del nivel, en la rejilla del modelo, del `silencio_referencia` de la persona (un pedazo de 30 s en cada una de las 28 sesiones; decisión del autor, 2026-12-30, que reemplaza un piso provisional del mismo día, la mediana de todos sus pedazos de ruido: difieren de −3.9 a +2.5 dB). En 15 pedazos de P05, P13 y P21, usar el piso (el provisional) bajó la fracción de cuadros de habla de 87–96 %, sin piso, a 70–81 %; la SNR de la mezcla también usa el piso, como en la regla de `mezcla.py`; la prueba se arma con el mismo código (parámetro `n_por_franja`): 500 mezclas por franja de 2.5 dB de −5 a 10 dB (3,000) con las SNR fijas de `snr_por_franja()`, y las voces de prueba repartidas parejo (barajadas una vez y recorridas en ciclo, de modo que cada voz aparece casi el mismo número de veces, con la franja al azar; decisión del autor, 2026-12-31); en la etapa 3, el 30 % de los ejemplos (`p_sesion = 0.3`, valor de partida) lleva como ruido el `silencio_referencia` de la misma persona, 8 s al azar de sus 30 s, y el resto, MUSAN. Los silencios cortos entre tramos (1.1 s de mediana) no se usan como ruido hasta que la revisión del Obj. 3 los valide: sin validar pueden traer voz, que quedaría etiquetada como «no habla» (decisión del autor, 2026-12-30); los largos se recortan en una posición al azar. Razón: el clasificador recibirá audio continuo, y los errores que más pesan en STOI están en las transiciones entre habla y pausa; concatenar da más transiciones por ejemplo, permite controlar la proporción de habla y no mezcla cuartos distintos a mitad de un ejemplo. Validación y prueba se arman igual, pero siempre con las mismas combinaciones. L = 8 s es el largo de GTCRN; que rinda más que 4 s es un razonamiento, no una medición (§8).
- **Modelo** (`modelo.py`, del autor; completo desde el 2027-01-01): la parte de GTCRN que se conserva (§4.4), escrita en PyTorch por piezas y con las medidas publicadas [GTCRN, §10], para dejar abierta la opción de arrancar con los pesos DNS3. `Modelo` recibe el audio y da un número por cuadro; tiene 16,857 pesos.
  - `Espectro`: STFT de 512 muestras con avance de 256 y ventana raíz de Hann; da magnitud, parte real y parte imaginaria. Con `center=True` sus cuadros coinciden con los de la etiqueta; solo sobra el último, que se descarta (500 cuadros por ejemplo de 8 s).
  - `bandasERB`: conserva las 65 frecuencias más bajas y junta las otras 192 en 64 bandas ERB (129 en total). No se entrena.
  - `Codificador`: copia de las bandas vecinas (`Vecinas`), dos convoluciones que bajan de 129 a 33 bandas (`BloqueConv`) y tres bloques con dilatación 1, 2 y 5 en el tiempo (`BloqueGT`, con la atención temporal `Atencion`). Tiene 7,944 pesos.
  - `DobleCamino`, dos veces: el bloque de doble vía, con GRU agrupadas (`GRUAgrupada`); recorre las bandas de cada cuadro en los dos sentidos y los cuadros de cada banda solo hacia adelante. Tiene 4,192 pesos cada uno.
  - `Salida`: aplana los 16 canales × 33 bandas de cada cuadro y da un número (529 pesos; decisión del autor, 2027-01-01, frente a promediar las bandas). Sale sin sigmoide: la aplica la función de error al entrenar.
  - Comprobado con datos sintéticos: las formas y el número de pesos son los esperados, las bandas coinciden con los filtros publicados y, en modo de evaluación, cambiar el audio desde la mitad no altera los cuadros anteriores. `comprobar()` repite las pruebas. En la CPU de la PC, 8 s de audio tardan unos 0.17 s; falta medirlo en la Raspberry Pi.
- **Entrenamiento** (`entrenar.py`, del autor; en curso, 2027-01-01): en cada paso toma un lote, mide el error con la entropía cruzada binaria (`BCEWithLogitsLoss`) y corrige los pesos con Adam. La tasa empieza en 0.003 y baja al terminar cada época: $\frac{0.003}{2}\left(1+\cos\frac{\pi k}{T}\right)$ en la época k (desde 0) de T (`CosineAnnealingLR`).
  - **Validación:** `validar()` da el acierto en habla, el acierto en no habla, su promedio, la exactitud balanceada (§4.6), y la AP de «no habla», con todos los cuadros juntos. Se mide cada cierto número de pasos, no en cada uno, sobre ejemplos fijos de validación que se arman una vez y se quedan en memoria; desde el 2027-01-01 son los 2,703 de LibriSpeech. En la CPU de la PC, medir 200 ejemplos tarda ~11 s y un paso, ~2 s; en la GPU de la laptop, medir los 2,703 tarda ~4 s y un paso, ~0.03 s.
  - **Modelo que se conserva:** el de mejor AP de «no habla», en `Datos/modelos/` (decisión del autor, 2027-01-01; antes, el de mejor exactitud balanceada). $AP = \sum_n (R_n - R_{n-1})P_n$, con la precisión $P_n$ y la exhaustividad $R_n$ en cada umbral (`average_precision_score` de scikit-learn). No depende del umbral. Se mide «no habla» por ser la clase minoritaria (~23 % de los cuadros de validación, que es también la AP al azar); como la función mide la clase con etiqueta 1, se invierten la etiqueta y el signo de la salida.
  - **Clases sin pesar** (decisión del autor, 2027-01-01): los cuadros de habla son la mayoría (~84 % en una muestra de 300 ejemplos de la etapa 1), pero no se pesan en la función de error, para que la salida siga siendo la probabilidad de habla; primero se ve cuánto mejora con más entrenamiento.
  - **Dispositivo:** usa la GPU si la hay, y si no, la CPU. Las pruebas cortas van en la PC y el entrenamiento largo, en la laptop.
  - **Pruebas de funcionamiento** (provisionales, no son corridas de §6; LibriSpeech y MUSAN, lotes de 8, 200 ejemplos de validación): la red memoriza un solo lote (error de 0.83 a 0.29 en 25 pasos) y, con lotes distintos, la exactitud balanceada sube de 0.50 a 0.82 en 400 pasos y baja a 0.73 en el 500, el 14 % de una época.
  - **Primera época completa** (laptop, GPU, 2027-01-01; también provisional, y como las que siguen, tampoco es corrida de §6, porque aún no tiene métricas por franja; con los mismos 200 ejemplos de validación): 3,568 pasos en 2 min, con 4 procesos en el `DataLoader`. La pérdida baja de 0.815 a 0.192. La exactitud balanceada llega a 0.897 en el paso 1,750 (habla, 0.943; no habla, 0.851), el modelo guardado, y termina en 0.853 en el 3,500 (0.979 y 0.728). Desde el paso 1,050 varía entre 0.83 y 0.90 sin estabilizarse, casi siempre por el acierto en no habla.
  - **La misma época con los 2,703 ejemplos de validación** (2027-01-01, provisional): los brincos son de la red, no de medir con pocos ejemplos. El mejor es 0.883, otra vez en el paso 1,750 (habla, 0.946; no habla, 0.821), y termina en 0.815. Desde el paso 1,050 varía entre 0.815 y 0.883, mientras que cambiar los 200 ejemplos con que se mide un mismo modelo solo mueve la balanceada ±0.006 (desviación estándar de 2,000 sorteos). El modelo de la primera corrida da 0.889 con los 2,703. En la GPU dos corridas con la misma semilla no salen idénticas. Medir con todos agrega ~45 s por época.
  - **La misma época con tasa 0.001** (2027-01-01, provisional): los brincos no se reducen (de 0.782 a 0.874 desde el paso 1,050) y aprende más lento: pérdida final de 0.206, contra 0.194, y mejor balanceada de 0.874, contra 0.883.
  - **Causa de los brincos** (diagnóstico de Claude, 2027-01-01; tasa 0.001, 800 ejemplos de validación, 19 mediciones del paso 1,050 al 2,450): se mueve el punto de decisión, no la capacidad de separar habla de no habla. Del paso 2,410 al 2,450, cada 10 pasos, la balanceada con el umbral en 0.5 va de 0.808 a 0.876, pero el área bajo la curva ROC se queda entre 0.955 y 0.958, y la balanceada con el mejor umbral, entre 0.890 y 0.895 (umbral elegido con los mismos ejemplos: algo optimista). No es la normalización por lote: recalcular sus promedios con 400 ejemplos no quita los brincos. Por eso la balanceada con umbral 0.5 no es buena para elegir qué modelo guardar.
  - **La misma época eligiendo por la AP** (tasa 0.003; 2027-01-01, provisional): la AP de «no habla» sube de 0.209 a 0.905, que alcanza en el paso 3,150, y en el 3,500 queda en 0.904; cada vez sube más despacio. En el paso 1,750, donde la balanceada es la más alta (0.886), la AP es 0.868: el criterio anterior habría guardado ese modelo. Otra corrida igual, hecha por el autor, llegó a 0.911.
  - **Diez épocas** (`CosineAnnealingLR` por época, de 0.003 a 0.00007; 2027-01-01, provisional; 24 min en la laptop): cada época usa mezclas nuevas (`epoca` del `Dataset`). La mejor AP de «no habla» de cada época fue 0.908, 0.926, 0.930, 0.934, 0.937, 0.942, 0.944, 0.945, 0.946 y 0.947. En las tres últimas sube 0.003 en total: más épocas iguales darían poco. La AP no baja al final, así que no hay señal de sobreajuste. Con la tasa casi en cero desaparecen los brincos: en la última época, la balanceada va de 0.910 a 0.915 (habla, ~0.966; no habla, ~0.86). Modelo: `etapa1_10epocas.pt`.
- **Registro de corridas** (`registro.py`, hecho por Claude con la especificación del autor, 2026-12-26): `guardar()` recibe las métricas por franja que calcula el autor (§4.6) y la configuración de la corrida, y escribe en `SALIDAS/clasificador/corridas/<fecha_hora>_<nombre>/` la configuración con el commit, las tablas (`metricas.csv`, `matrices.csv`, `pr.npz`) y tres figuras: métricas contra SNR, curvas de precisión contra exhaustividad por franja y matrices de confusión por franja. Rehace `resumen.csv` con todas las corridas; `comparar()` pone una métrica de varias corridas en la misma gráfica, y `fila_metodologia()` da la fila de la tabla de §6. Antes de escribir, revisa la forma de lo que recibe, para que una corrida no quede a medias.

## 6. Corridas

Todas provisionales mientras el Obj. 3 no se cierre. Cada una se guarda con `registro.py` (§5), y su fila sale de `fila_metodologia()`.

| Fecha | Datos (sesiones) | Etiquetas | Modelo | Resultado | Nota |
|:--|:--|:--|:--|:--|:--|
| | | | | | |

## 7. Decisiones del autor

| Fecha | Decisión |
|:--|:--|
| 2026-11-15 | Explorar una arquitectura tipo GTCRN, implementada y entrenada por el equipo ([`CONTEXTO.md` §3.4](../CONTEXTO.md#34-dónde-estamos-actualizar-conforme-avance)). Trabajo a 16 kHz y partición híbrida, decididas para la base ([`obj3` §7](obj3_base_de_datos.md#7-decisiones-del-autor)) |
| 2026-11-30 | Preparar el Obj. 4 en paralelo con el Obj. 3: un flujo que se entrena con lo que haya y se reentrena conforme crece la base. La primera versión, solo con grabaciones propias |
| 2026-12-16 | Librería de aprendizaje: PyTorch (§4.7). Pedir un prototipo de viabilidad del clasificador (§8), con bases públicas en inglés primero |
| 2026-12-19 | Entorno: solo el venv `tt`; al terminar, reportar todas las librerías usadas (§4.7) |
| 2026-12-19 | Tipo de modelo: tipo GTCRN con salida de clasificación, con sus GRU agrupados (§4.4), por su robustez con SNR muy baja. Uso de la salida: idea de clasificar por micrófono apoyada en la sombra acústica de un cuerpo (§4.8), por medir |
| 2026-12-21 | La primera versión se entrena con bases públicas y grabaciones propias, no solo con propias (§2). La base pública de voz se elige entrenando y comparando inglés y español |
| 2026-12-23 | Etiquetas por ventana automáticas por energía en todas las bases (§4.3). La base propia entra por pedazos validados ([`obj3` §4.11](obj3_base_de_datos.md#411-cortes-automáticos-avancesobj3_base_de_datoscortespy)), no por tramos |
| 2026-12-26 | Prioridad: los Obj. 4 y 5, con la meta de dejarlos cerca del 90 % en unas 3 semanas; el Obj. 3 queda en pausa con ~57 %. Los resultados provisionales se pueden presentar como avance ([`CONTEXTO.md` §3.2](../CONTEXTO.md#32-dependencias)) |
| 2026-12-26 | SNR de las mezclas por el nivel de voz activa, de −5 a 10 dB (§5). Mezclar al vuelo; copia a WAV de 16 kHz solo si la GPU espera datos más de un tercio del tiempo. Métricas: matriz de confusión, exactitud balanceada, F1 por clase y curva PR con AP, que calcula el autor; se reportan en franjas de 2.5 dB, con 500 mezclas de prueba por franja (§4.6). Unidad de clasificación: el cuadro (§4.1) |
| 2026-12-26 | Partición siempre 80/20, al azar, con la semilla guardada y quién quedó en cada conjunto (§4.5). La voz de fondo queda como variable de la configuración, para evaluar si se conserva en la primera versión (§4.2) |
| 2026-12-27 | Reparto por base (§4.5): la propia por persona, contado en personas y balanceado por sexo y edad con la regla de restos mayores (un estrato de una persona nunca recibe el +1); LibriSpeech y MLS con su partición oficial; MUSAN por archivo dentro de cada categoría. Un solo grupo de validación por ahora, y validación cruzada al final. Las sesiones nuevas no mueven a las personas ya repartidas. CIEMPIESS solo en entrenamiento: no tiene identificador de hablante y su partición oficial repite programas entre train y test |
| 2026-12-28 | Las personas de prueba de ahora se quedan en la prueba final; al terminar la base, se completa hasta 10 respetando el 5 y 5 por sexo (§4.5) |
| 2026-12-29 | Conjunto de cada fila: LibriSpeech y MLS con `train`, `dev` y `test` como entrenamiento, validación y prueba; CIEMPIESS sin las 700 copias repetidas (§4.5) |
| 2026-12-29 | MUSAN: la música por artista (cada artista en una sola fuente, la de más pistas; las pistas sin artista, a entrenamiento; "Kevin_MacLoad" es Kevin_MacLeod; los artistas dominantes se aceptan y se revisa la fracción de pistas); estratos de clase y fuente; generador propio. Las grabaciones `ruido_lugar` de la base propia, solo en entrenamiento (§4.5) |
| 2026-12-29 | Entrenamiento en tres etapas (§2): inglés (LibriSpeech), español (MLS con su partición y CIEMPIESS solo en entrenamiento; validación con MLS `dev`) y ajuste fino con la base propia, con las re-grabaciones con el arreglo cuando existan. Reemplaza elegir una sola base pública de voz. Contra el olvido, tasa baja, pocas épocas y detención temprana, más repaso o congelamiento (por decidir), midiendo antes y después de afinar |
| 2026-12-29 | SNR de entrenamiento de −10 a 15 dB; la evaluación sigue de −5 a 10 dB (§4.6). Sincronizado con [`obj3` §6](obj3_base_de_datos.md#6-habla-con-ruido-re-grabación-en-el-cubículo) |
| 2026-12-29 | Ejemplos de entrenamiento (§5, `dataset.py`): forma de onda de L = 8 s con la STFT dentro del modelo; pedazos cortos concatenados con pausas al azar, de la misma persona y sesión; los largos, recortados al azar; validación y prueba con combinaciones fijas. Criterio del autor: lo que más convenga al sistema final, no la facilidad de programarlo |
| 2026-12-30 | Concatenación (§5): acompañantes al azar dentro del grupo (persona o hablante; en CIEMPIESS, la carpeta), pausas de 0.2 a 1.5 s, también antes del primer pedazo |
| 2026-12-30 | Ruido de MUSAN (§5): la clase `ruido` y la música sin voz (`con_voz = 0`); la música con voz y la sin anotar quedan fuera. SNR de validación de −5 a 10 dB, el rango de evaluación (el de entrenamiento sigue de −10 a 15 dB, §4.6) |
| 2026-12-30 | Etiqueta por cuadro (§5): regla de §4.3 sobre la voz limpia, en la rejilla del modelo (512/256). Piso de la base propia provisional: la mediana del nivel de los pedazos de ruido de cada persona; se cambia al del `silencio_referencia` (`detectores.py`) al retomar el Obj. 3 |
| 2026-12-30 | Piso de la base propia: el `silencio_referencia` de cada persona (§4.3), en lugar del provisional. Ruido de las sesiones en la etapa 3: solo el `silencio_referencia` de la misma persona, en el 30 % de los ejemplos (`p_sesion`); los silencios cortos, hasta que se validen (§5) |
| 2026-12-31 | Prueba por franjas (§5): parámetro `n_por_franja` de `Voces`, 3,000 mezclas con las SNR de `snr_por_franja()`, voces repartidas parejo |
| 2027-01-01 | Salida del modelo (§5): aplanar los canales y las bandas de cada cuadro (529 pesos), no promediar las bandas (17 pesos), para que la capa sepa en qué banda está cada patrón |
| 2027-01-01 | Entrenamiento (§5): no pesar las clases en la función de error, para conservar la probabilidad de habla; primero, ver cuánto mejora con más pasos |
| 2027-01-01 | Entrenamiento (§5): el modelo se elige por la AP de «no habla», no por la exactitud balanceada; el umbral se fija al final, con validación. La etapa 1 sigue con 10 épocas, bajando la tasa de 0.003 a casi cero con `CosineAnnealingLR` |
| 2027-01-01 | La etapa 1 se queda con las 10 épocas desde cero (§5) y sigue la etapa 2, que parte de sus pesos. La comparación con arrancar desde DNS3 queda pendiente (§4.4, §8) |

## 8. Pendientes y limitaciones

- [ ] Las decisiones de §4.
- [x] ~~Elegir la base pública de voz comparando inglés y español al entrenar (§2).~~ Reemplazado el 2026-12-29 por el entrenamiento en tres etapas, que usa las dos.
- [ ] Contra el olvido en la etapa 3 (§2): repaso, congelar el codificador o las dos cosas. Sugerencia de Claude: comparar las variantes por la validación propia y por cuánto bajan en la validación de LibriSpeech y MLS.
- [x] `mezcla.py`: rango de entrenamiento separado del de evaluación (2026-12-29): `snr_aleatoria()` va por omisión de −10 a 15 dB (`SNR_ENTRENAMIENTO_MIN_DB` y `SNR_ENTRENAMIENTO_MAX_DB`), y las franjas siguen de −5 a 10 dB (`SNR_MIN_DB` y `SNR_MAX_DB`).
- [ ] Comparar L = 8 s contra L = 4 s en la etapa 1, cuando el entrenamiento corra (§5): si 4 s rinde igual, entrena más rápido.
- [x] ~~Cambiar el piso provisional de la base propia por el del `silencio_referencia` (§4.3).~~ Hecho el 2026-12-30, con el pedazo de 30 s de cada sesión (§5).
- [ ] Usar también los silencios cortos de las sesiones como ruido de la etapa 3 cuando la revisión del Obj. 3 los valide, y comparar `p_sesion` (§5).
- [ ] Agregar las grabaciones con el arreglo, cuando existan: alinear cada re-grabación con su pedazo del AT2020 para heredar las etiquetas, y darle el conjunto de su persona (§2).
- [x] Conclusión del prototipo de viabilidad (Claude, a petición del autor; 2026-12-16 a 2026-12-19). Vivió en la rama `claude/viabilidad-clasificador`, que no se fusionó a `main` (eliminada el 2026-12-19, ver abajo); sus cifras no son del TT. **Conclusión: viable.**
  - Una red pequeña entrenada con LibriSpeech y MUSAN separa habla de ruido de −5 a 10 dB, se transfiere a la voz propia y funciona en las sesiones reales. Supera con claridad a un detector de energía con los 28 participantes y con 5 semillas de entrenamiento (no es azar).
  - La máscara de GTCRN preentrenada no sirve como detector: en las sesiones marca casi todo como habla.
  - La arquitectura de GTCRN con salida de clasificación iguala a una red convolucional-recurrente de −5 a 10 dB y la supera con SNR muy baja (−15 y −10 dB) y en las sesiones reales. Inicializada con DNS3 es más estable que desde cero.
  - Resiste la reverberación, el nivel de entrada y un pasa-altas de 100 Hz. Falla cuando el ruido son voces de otras personas (también son habla) y con banda telefónica.
  - Etiquetas: lo que mostró va en §4.3.
  - Costo: unos 0.2 ms por cuadro de 16 ms con un hilo de la laptop; en la Raspberry Pi no se midió.
- [ ] Comparar la etapa 1 desde cero con la etapa 1 desde los pesos de DNS3 (§4.4), con los mismos datos, épocas y validación. Pospuesta por decisión del autor (2027-01-01) para avanzar con la etapa 2. Si DNS3 resulta mejor, hay que repetir las etapas que sigan.
- [ ] Etapa 2: cuánto pesa cada persona y cada base en el muestreo. En el entrenamiento de MLS, 2 de las 86 personas tienen el 56 % de los archivos y 10, el 90 % (la mayor, 74,099; la mediana, 222); CIEMPIESS es solo el 7 % de los ejemplos de la etapa (17,017 de 237,718).
- [ ] Al terminar la base, completar la prueba hasta 10 personas con 5 y 5 por sexo, sin mover a las que ya están (§4.5).
- [ ] Medir la sombra acústica con el arreglo (§4.8) y decidir cómo se usa la salida.
- [ ] Regla para el hablante objetivo cuando el ruido son voces (§4.8).
- [ ] Medir el costo en la Raspberry Pi, si el clasificador corre ahí.
- [ ] Al terminar, reportar todas las librerías que usa el clasificador (§4.7), incluido PyTorch, que hoy se instala fuera de `requirements.txt` (scikit-learn, que usa `entrenar.py`, ya está ahí desde el 2027-01-01).
- [x] Prototipo eliminado el 2026-12-19: rama `claude/viabilidad-clasificador` (local y remota), su copia de trabajo, la copia de la voz en Descargas, los modelos entrenados y el entorno `~/.venvs/tt-viab` ([`REGISTRO_IA.md`](../REGISTRO_IA.md)). Quedan, sin versionar, sus tablas y figuras en `SALIDAS/viabilidad_clasificador/` (sin voz).
- **Limitación de la primera versión:** la voz es del AT2020 a 48 kHz, pero en el sistema integrado el clasificador recibirá la señal del arreglo a 16 kHz (Obj. 6). Mientras no haya grabaciones con el arreglo, el modelo no se entrena en ese dominio. Las re-grabaciones entran en la etapa 3 (§2).
- **Limitación de la primera versión:** en las grabaciones propias, el único ruido es el del lugar de grabación (§3); los demás vienen de MUSAN (§2).

## 9. Reproducir

Desde `Exploration/Clasificador/`, con el venv `tt`: `python modelo.py` comprueba la red con datos sintéticos y `python dataset.py` arma los ejemplos de una etapa (necesita los índices de `Datos/indices/` y las bases); `python entrenar.py` entrena la etapa 1 y guarda el mejor modelo en la ruta de la constante `RUTA` (`Datos/modelos/etapa1_10epocas.pt` en la corrida de 10 épocas; hay que cambiarla antes de otra corrida para no reemplazarlo). En la GPU, dos corridas con la misma semilla dan resultados parecidos, no idénticos. Por registrar con la etapa 3: la versión de los datos (qué sesiones).

## 10. Referencias

- X. Rong, T. Sun, X. Zhang, Y. Hu, C. Zhu y J. Lu, "GTCRN: A Speech Enhancement Model Requiring Ultralow Computational Resources", en *ICASSP 2024*, pp. 971–975, doi: 10.1109/ICASSP48485.2024.10448310. Revisado el 2026-11-15 ([`CONTEXTO.md` §4.2](../CONTEXTO.md#42-post-filtro-neuronal-de-un-canal-tipo-gtcrn-después-del-beamforming)).

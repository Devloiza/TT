# Obj. 4: Clasificador habla / ruido

> **Objetivo específico 4** ([`CONTEXTO.md` §2.3](../CONTEXTO.md#23-objetivos-específicos-textual-del-protocolo)): elaborar un modelo de clasificación entre señales de habla y ruido a partir de la base de datos propuesta.

**Estado:** en preparación desde el 2026-11-30, en paralelo con el Obj. 3 ([`CONTEXTO.md` §3.2](../CONTEXTO.md#32-dependencias), dependencias parciales). Todavía sin código. El objetivo no se cierra antes que el Obj. 3. Todo resultado calculado con la base incompleta es **provisional**: no se reporta como resultado del TT y se rehace con la base final.

**Autoría:** el diseño, las decisiones y el código son de los autores. Claude da opciones, conceptos y bibliografía verificada, y revisa el código (detalle en [`REGISTRO_IA.md`](../REGISTRO_IA.md)).

---

## 1. Compromisos del protocolo que este objetivo atiende

| Compromiso | Qué pide | Cómo se atiende |
|:--|:--|:--|
| Obj. 4 | Un modelo de clasificación entre habla y ruido | Este documento |
| p. 8 | "Esta base se usará para entrenar un modelo de clasificación entre habla y ruido" | El modelo se entrena con la base del Obj. 3 ([`obj3_base_de_datos.md`](obj3_base_de_datos.md)) |
| D7 (p. 7) | Dos estrategias: mezclas sintéticas de **bases públicas** y grabaciones propias **con el dispositivo** | La primera versión usa solo grabaciones propias (§2). Las bases públicas y las grabaciones con el arreglo son compromiso y entran después |
| Fig. 2 ([`CONTEXTO.md` §3.1](../CONTEXTO.md#31-cadena-de-bloques-del-protocolo-fig-2)) | La clasificación corre en paralelo con la estimación de la dirección y alimenta la integración | Se integra en el Obj. 6 |
| C4 | El sistema se evalúa con SNR de entrada de −5 a 10 dB | Al integrarse (Obj. 6), el clasificador tendrá que funcionar en ese rango |
| Gantt, meta 10 | "Clasificación de voz y ruido", 3 semanas, en TT2 ([`CONTEXTO.md` §3.3](../CONTEXTO.md#33-correspondencia-con-el-gantt-tabla-2-del-protocolo)) | La preparación adelanta trabajo de esa meta |

**Propuesta del equipo (2026-11-15), no exigida por el protocolo:** explorar una arquitectura tipo GTCRN ([`CONTEXTO.md` §4.2](../CONTEXTO.md#42-post-filtro-neuronal-de-un-canal-tipo-gtcrn-después-del-beamforming)), implementada y entrenada por el equipo. GTCRN es una red de **mejora** de voz. Derivar de su máscara la decisión habla/ruido es una hipótesis por validar.

## 2. Idea de trabajo (decisión del autor, 2026-11-30)

- **Un flujo completo que se entrena con lo que haya.** Con dos grabaciones el modelo no sirve, pero muestra que el flujo hace lo que tiene que hacer: lee los datos, entrena, evalúa y guarda. A partir de ahí, lo que falta son datos.
- **Actualizar es volver a entrenar.** Conforme crece la base, se vuelve a correr sin cambiar el código: el flujo lee de la base lo que exista en ese momento.
- **Primera versión, solo grabaciones propias:** las sesiones del Obj. 3 (P01 en adelante). Las bases públicas entran después; siguen siendo compromiso (D7), y el volumen propio no basta para entrenar ([`CONTEXTO.md` R11](../CONTEXTO.md#5-riesgos-conocidos)).

## 3. Datos disponibles

Las sesiones están en `Descargas/BD_VOZ/<código>_<fecha>/`, fuera del repo y de OneDrive ([`obj3_base_de_datos.md` §3.2](obj3_base_de_datos.md#32-consentimiento-y-datos-personales)). Cada una tiene:

| Archivo | Contenido |
|:--|:--|
| `audio.wav` | Una sola toma continua, 48 kHz y 24 bits, del AT2020 |
| `frases.csv` | Inicio y fin de cada tramo (s, en el reloj del audio), con su `tipo`, su `estilo` y las marcas `marcada`, `interrumpida` y `repetida` ([`obj3_base_de_datos.md` §4.5](obj3_base_de_datos.md#45-programa-de-presentación-explorationprueba_bdpresentador_frasespy)) |
| `sesion.json` | Datos de la persona (código, edad, `grupo_edad`, sexo), lugar, ritmo y eventos |

**Al 2026-12-10:** 28 participantes (P01–P28). Las sesiones P00 son de prueba y no cuentan.

Qué aporta cada parte de la sesión:

- **Voz de la persona:** los tramos `calibracion`, `frase`, `lectura`, `secuencia`, `imagen` y `pregunta`. Un tramo contiene también las pausas dentro del habla, porque `frases.csv` marca el inicio y el fin de la tarea, no de cada palabra.
- **Sin voz de la persona:** el `silencio_referencia` (30 s del ruido del lugar al inicio de cada sesión), los silencios entre frases y los descansos (huecos entre tramos), y los tramos `leer_pregunta` y `leer_secuencia` (la persona lee en silencio).
- **Voz del conductor:** los tramos `conductor` y `pregunta_conductor`. No es ni la persona ni ruido; hay que decidir cómo se trata (§4.3).
- **Tramos dudosos:** `marcada = 1`, `interrumpida = 1` y `repetida = 1`.

Lo que **todavía no hay:**

- los ruidos por categoría (estacionario, fluctuante, impulsivo, babble, tonal), con el AT2020 y con el arreglo ([`obj3_base_de_datos.md` §5](obj3_base_de_datos.md#5-ruido));
- la re-grabación con el arreglo y las mezclas a SNR controlado ([`obj3_base_de_datos.md` §6](obj3_base_de_datos.md#6-habla-con-ruido-re-grabación-en-el-cubículo));
- el etiquetado fino en tres clases (habla activa, pausa dentro del habla y silencio largo; [`obj3_base_de_datos.md` §4.4](obj3_base_de_datos.md#44-procesamiento-y-etiquetas)), cuya herramienta está pendiente.

Por eso, con solo grabaciones propias, la clase "ruido" de la primera versión sale únicamente del ruido del cubículo o del auto durante las sesiones.

## 4. Decisiones pendientes del autor

Cada una con sus opciones. Las decide el autor; al decidir, pasa a §7.

### 4.1 Unidad de clasificación

| Opción | A favor | En contra |
|:--|:--|:--|
| Ventanas cortas (decenas de ms) | Resolución fina; es lo que necesita una decisión cuadro a cuadro en el sistema integrado | Requiere etiquetas finas: con las de `frases.csv`, las pausas dentro de un tramo quedarían como "habla" |
| Segmentos de 1–2 s | Las etiquetas de `frases.csv` alcanzan casi tal cual; menos ejemplos que etiquetar | Un segmento puede mezclar habla y pausa; decisión más lenta |

[`obj3_base_de_datos.md` §4.4](obj3_base_de_datos.md#44-procesamiento-y-etiquetas) ya prevé las dos: las tres clases permiten elegir después sin volver a etiquetar.

### 4.2 Clases

| Opción | A favor | En contra |
|:--|:--|:--|
| Dos clases: habla y ruido | Es lo que pide el Obj. 4 tal como está redactado | La habla con ruido de fondo tiene que caer en una de las dos; hay que definir en cuál |
| Tres clases de [`obj3` §4.4](obj3_base_de_datos.md#44-procesamiento-y-etiquetas) (habla activa, pausa, silencio largo) | Aprovecha el etiquetado del Obj. 3 | No coincide con "habla/ruido"; habría que agruparlas para reportar el Obj. 4 |

### 4.3 Etiquetas de la primera versión

| Opción | A favor | En contra |
|:--|:--|:--|
| Automáticas, de `frases.csv` | Ya existen; crecen solas con cada sesión | Gruesas: las pausas dentro de un tramo quedan como habla |
| Manuales, en tres clases | Finas; son las que pide [`obj3` §4.4](obj3_base_de_datos.md#44-procesamiento-y-etiquetas) | Lentas; falta elegir la herramienta |
| Automáticas ahora, manuales después | El flujo se prueba ya y mejora sin cambiar de estructura | Los resultados con etiquetas gruesas no se comparan directamente con los de etiquetas finas |

También falta decidir qué hacer con la voz del conductor y con los tramos marcados, interrumpidos o repetidos: descartarlos, o usarlos en alguna clase.

### 4.4 Tipo de modelo

| Opción | A favor | En contra |
|:--|:--|:--|
| Derivado de GTCRN (propuesta del 2026-11-15) | Es la propuesta del equipo; la misma red podría servir después como post-filtro ([`CONTEXTO.md` §4.2](../CONTEXTO.md#42-post-filtro-neuronal-de-un-canal-tipo-gtcrn-después-del-beamforming), extensión) | Es una red de mejora, no un clasificador: que su máscara sirva para decidir habla/ruido está por validar. Necesita mucho volumen (R11) |
| Clasificador clásico sobre características (p. ej. coeficientes cepstrales o energías por banda, con un modelo lineal, de árboles o una máquina de vectores de soporte) | Entrena con pocos datos; fácil de interpretar y de explicar en la tesina | Se queda corto con ruidos parecidos a la voz (babble, hablante competidor) |
| Red pequeña sobre el espectrograma (convolucional o recurrente) | Punto medio en capacidad | Necesita más datos que el clásico; más decisiones de entrenamiento |

Las opciones no se excluyen: uno simple puede servir de referencia para el otro.

### 4.5 Partición mientras hay pocas personas

La partición final ya está decidida ([`obj3_base_de_datos.md` §3.3](obj3_base_de_datos.md#33-partición-híbrida)): 10 personas de prueba que el modelo no ve hasta la evaluación final, y validación cruzada de 5 grupos con las otras 40. Mientras haya pocas, falta decidir cómo se prueba el flujo:

| Opción | A favor | En contra |
|:--|:--|:--|
| Dejar una persona fuera cada vez | Nunca mezcla a la misma persona en entrenamiento y prueba | Con 5 personas, pocas corridas y mucha varianza |
| Separar por tramos dentro de cada persona | Más ejemplos de prueba | El modelo ve a la misma persona en los dos lados y el resultado sale optimista |

### 4.6 Métricas del clasificador

Por decidir. Con clases desbalanceadas (hay mucha más voz que silencio en una sesión), la exactitud sola engaña; las opciones habituales son la matriz de confusión, la exactitud balanceada y el F1 por clase. Al integrarse, convendrá reportarlas también por nivel de SNR (C4).

### 4.7 Entorno y lugar del código

- **Carpeta:** [`Exploration/Clasificador/`](../Exploration/Clasificador/README.md).
- **Librería de aprendizaje:** PyTorch (decisión del autor, 2026-12-16, por recomendación de Claude). Se instala aparte, no desde `requirements.txt`: la versión para la GPU de la laptop (RTX serie 50) necesita CUDA 12.8 y su propio índice (`pip install torch --index-url https://download.pytorch.org/whl/cu128`). En una máquina sin GPU basta `pip install torch`.
- **Salidas** (modelos entrenados, gráficas): en `SALIDAS/<tema>/`, que no se versiona; las figuras de avance de la base, en `SALIDAS/base_de_datos/`.

## 5. Procedimiento

Por registrar conforme el autor avance: preparación de los datos (lectura de `frases.csv`, remuestreo a 16 kHz, ventanas y etiquetas), modelo, entrenamiento y evaluación, con sus ecuaciones.

## 6. Corridas

Todas provisionales mientras el Obj. 3 no se cierre.

| Fecha | Datos (sesiones) | Etiquetas | Modelo | Resultado | Nota |
|:--|:--|:--|:--|:--|:--|
| | | | | | |

## 7. Decisiones del autor

| Fecha | Decisión |
|:--|:--|
| 2026-11-15 | Explorar una arquitectura tipo GTCRN, implementada y entrenada por el equipo ([`CONTEXTO.md` §3.4](../CONTEXTO.md#34-dónde-estamos-actualizar-conforme-avance)). Trabajo a 16 kHz y partición híbrida, decididas para la base ([`obj3` §7](obj3_base_de_datos.md#7-decisiones-del-autor)) |
| 2026-11-30 | Preparar el Obj. 4 en paralelo con el Obj. 3: un flujo que se entrena con lo que haya y se reentrena conforme crece la base. La primera versión, solo con grabaciones propias |
| 2026-12-16 | Librería de aprendizaje: PyTorch (§4.7). Pedir un prototipo de viabilidad del clasificador (§8), con bases públicas en inglés primero |

## 8. Pendientes y limitaciones

- [ ] Las decisiones de §4.
- [ ] Agregar las bases públicas (D7) y las grabaciones con el arreglo, cuando existan.
- [ ] Conclusión del prototipo de viabilidad (Claude, a petición del autor, 2026-12-16). Vive en la rama `claude/viabilidad-clasificador`, que no se fusiona a `main` y se borra al terminar; sus cifras no son del TT. Prueba una red pequeña entrenada con LibriSpeech y MUSAN, su transferencia a la voz propia, la máscara de GTCRN preentrenada como detector y cuánta voz propia hace falta para ajustarla. Falta la corrida completa en la laptop con GPU.
- **Limitación de la primera versión:** la voz es del AT2020 a 48 kHz, pero en el sistema integrado el clasificador recibirá la señal del arreglo a 16 kHz (Obj. 6). Mientras no haya grabaciones con el arreglo, el modelo no se entrena en ese dominio.
- **Limitación de la primera versión:** el único ruido es el del lugar de grabación (§3).

## 9. Reproducir

Por registrar cuando haya código: comandos, versión de los datos (qué sesiones) y dónde quedan las salidas.

## 10. Referencias

- X. Rong, T. Sun, X. Zhang, Y. Hu, C. Zhu y J. Lu, "GTCRN: A Speech Enhancement Model Requiring Ultralow Computational Resources", en *ICASSP 2024*, pp. 971–975, doi: 10.1109/ICASSP48485.2024.10448310. Revisado el 2026-11-15 ([`CONTEXTO.md` §4.2](../CONTEXTO.md#42-post-filtro-neuronal-de-un-canal-tipo-gtcrn-después-del-beamforming)).

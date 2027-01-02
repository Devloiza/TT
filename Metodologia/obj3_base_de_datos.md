# Obj. 3: Diseño de la adquisición de la base de datos

> **Objetivo específico 3** ([`CONTEXTO.md` §2.3](../CONTEXTO.md#23-objetivos-específicos-textual-del-protocolo)): recopilar una base de datos de señales de habla, ruido y habla combinada con ruido.

**Estado:** en pausa desde el 2026-12-26 (decisión del autor), con un avance estimado de ~57 %, para avanzar los Obj. 4 y 5 ([`CONTEXTO.md` §3.4](../CONTEXTO.md#34-dónde-estamos-actualizar-conforme-avance)); se retoma después, sin redefinir el objetivo. 28 participantes grabados (P01–P28, al 2026-12-10). Este documento registra **cómo** se va a adquirir la base y las decisiones del autor, con su fecha. El guion de sesión y el formato de metadatos se derivan de aquí.

**Autoría:** el diseño y todas las decisiones son de los autores. Claude propuso opciones y criterios (detalle en [`REGISTRO_IA.md`](../REGISTRO_IA.md)).

---

## 1. Compromisos del protocolo que este diseño atiende

| Compromiso | Qué pide | Cómo se atiende |
|:--|:--|:--|
| Obj. 3 | Habla, ruido y habla con ruido | Las tres secciones de este documento (§4, §5 y §6) |
| D7 (p. 7) | Dos estrategias complementarias: mezclas sintéticas de **bases públicas** y grabaciones propias **con el dispositivo** | Grabaciones propias (fuente con micrófono profesional, re-grabación con el arreglo) más bases públicas para completar categorías de ruido |
| D6 (pp. 7–8) | SNR con sonómetro, por dos mediciones consecutivas (ruido solo y con habla); es una estimación aproximada | §6, subconjunto simultáneo |
| D8 (p. 8) | Al menos una fuente de ruido activa simultánea a la de habla | §6, dos monitores sonando a la vez |
| D10 (p. 11) | STOI y PESQ requieren referencia limpia | La voz se graba limpia y por separado del ruido; se mezcla después |
| C4 | SNR de entrada de −5 a 10 dB | Rejilla de evaluación: −5, 0, 5 y 10 dB |
| C5, C6 y Obj. 7 | Mismo número de micrófonos e idénticas condiciones de entrada | El arreglo lineal se graba solo en la evaluación, en la misma sesión y sala (§6) |
| p. 8 | La base se usa para entrenar el clasificador habla/ruido y para la localización | Partición en §3.3 y etiquetas en §4.4 |

## 2. Equipo y lugares

| Elemento | Elección (2026-11-21) | Ajustes |
|:--|:--|:--|
| Micrófono para la voz y los ruidos fuente | Audio-Technica AT2020 (condensador, cardioide, 20 Hz–20 kHz) | Alimentación fantasma de +48 V desde la interfaz, filtro antipop, de 15 a 20 cm de la boca |
| Interfaz | Behringer UMC202HD (hasta 192 kHz y 24 bits) | Se graba a **48 kHz y 24 bits**. Se baja a **16 kHz** al procesar y se conserva el original. Ganancia fija por sesión, con picos cerca de −12 dBFS |
| Sonómetro | TS-501B, ponderaciones A y C | Siempre en **dB(A)**. Las lecturas son estimaciones aproximadas: no es un instrumento de clase 1 (D6) |
| Reproducción | Dos monitores Edifier MR5 (izquierdo y derecho) | **Siempre por cable** (XLR, TRS o RCA), nunca por Bluetooth, y con la ecualización de la app desactivada |
| Adquisición con el dispositivo | El arreglo de 8 micrófonos a 16 kHz (`Avances/obj2_dispositivo/monitor_8LR.py`) | Puertos nativos y `USB CDC On Boot = Enabled` (`Avances/Documentation.md` §2.1) |
| Lugar principal | Cubículo de la escuela acondicionado | Medir largo, ancho y alto. Estimar la reverberación con un aplauso grabado |
| Lugar alterno para la voz | Interior de un auto **estacionado en un lugar tranquilo y con el motor apagado**, para quien no pueda ir a la escuela | **Sin limpiador de ruido comercial**, porque deja artefactos en la referencia. Se anota el lugar en los metadatos |
| Re-grabaciones con monitores | Siempre en el cubículo | El arreglo va sobre una **base giratoria** con marcas cada 22.5° |

## 3. Participantes, ética y partición

### 3.1 Participantes

- **Total:** 50 personas, mitad hombres y mitad mujeres: 40 de entrenamiento (20 y 20) y 10 de prueba (5 y 5), según la partición de §3.3.
- **Grupos de edad:** niños (menores de 13), adolescentes (13–17), adultos jóvenes (18–30), adultos (31–59) y adultos mayores (60+). No es obligatorio que tengan el mismo tamaño, porque niños y adultos mayores son los más difíciles de conseguir. Sin edad mínima (decisión del 2026-11-27): participa quien ya pueda hablar, a criterio de su madre, padre o tutor.
- **Variante del idioma:** solo español de México. Extenderlo a otros acentos e idiomas queda como trabajo a futuro.
- **Niños:** hacen la sesión de niños (§4.2), automática por edad (menores de 13). Si no se consiguen suficientes, quedan como trabajo a futuro; el protocolo no exige grupos de edad.

### 3.2 Consentimiento y datos personales

- **Consentimiento firmado:**
  - autorización para uso interno;
  - una **casilla aparte** para autorizar la publicación en un artículo.
- **Menores:** firma del padre, madre o tutor, más el asentimiento del menor.
- **Identificación:** cada persona tiene un código (P01, P02…). Su nombre no aparece en los archivos.
- **Almacenamiento:** las grabaciones se guardan solo en computadoras del equipo, fuera del repo y de OneDrive (sin nube; decisión del 2026-11-22), y se respaldan en un disco duro externo. Desde el 2026-12-22, todos los datos van en `Datos/` (las sesiones, en `Datos/BD_VOZ/`); el lugar principal es C: de cada máquina (`Descargas/Datos/`), con todo, también las bases públicas, y el disco externo `ADR_DD` es el respaldo y el puente entre máquinas. Al conectarlo, la sincronización muestra qué es diferente y pregunta antes de copiar; nunca borra ([`Avances/rutas_datos.py`](../Avances/rutas_datos.py); la secuencia de decisiones está en §7).

### 3.3 Partición (híbrida)

- **10 personas de prueba**, balanceadas por sexo (5 y 5) y, en lo posible, por edad. El modelo no las ve hasta la evaluación final.
- **Validación cruzada de 5 grupos** con las otras 40, para ajustar el modelo.
- **Los ruidos** se separan igual, dentro de cada categoría (§5). Excepción (2026-12-29): las dos grabaciones `ruido_lugar` de 32 s van solo a entrenamiento ([`obj4` §4.5](obj4_clasificador.md#45-partición-mientras-hay-pocas-personas)).
- **Las mezclas de prueba** solo usan voces y ruidos de prueba.

## 4. Voz

### 4.1 Sesión de adolescentes y adultos (15–20 min)

| Bloque | Duración | Contenido |
|:--|:--|:--|
| a. Bienvenida y prueba de nivel | 1–2 min | Consentimiento firmado. Decir el código y una frase para ajustar la ganancia (no se usa) |
| b. Silencio de referencia | 30 s | Ruido de fondo de la sesión. También se anota la lectura del sonómetro |
| c. Frases *Sharvard* adaptadas a México | 6–8 min | **6 listas de 10 frases** (decisión del 2026-11-22). **3 fijas para todos**: las de mayor densidad de sonidos que se confunden con ruido (/s/, /f/, /x/ y /tʃ/). **3 al azar**, asignadas de forma balanceada entre participantes. Antes va **1 lista de calibración** que mide el ritmo de lectura de la persona. Después, un programa en Python avanza solo las frases con ese ritmo más un margen, y estandariza los silencios entre frases y entre listas. Texto adaptado: `Avances/obj3_base_de_datos/textos_prueba/Lists_SHARVARD_MX.txt`. Cambios documentados en `adaptaciones_SHARVARD_MX.csv` |
| d. Lectura continua | 1 min | "El viento norte y el sol", en la versión de Coloma, por su mejor distribución fonética (`Avances/obj3_base_de_datos/textos_prueba/El_viento_norte_y_el_sol.txt`). Se lee a su ritmo y el conductor presiona Espacio al terminar |
| e. Secuencias | 1–2 min | Contar del 1 al 20 y decir los días de la semana, cada una primero con voz normal y luego con voz fuerte, sin texto en pantalla (solo la consigna). Cubren los números, sin un bloque aparte |
| f. Habla libre guiada | 5–6 min | §4.3: imágenes (1 min en cada voz) y preguntas (mín. 1 min 30 s en cada voz), con la voz indicada explícitamente |

### 4.2 Sesión de niños

Decisión del 2026-11-27, que reemplaza la propuesta anterior (repetición de frases, contar del 1 al 10, una imagen y una pregunta). El programa la elige solo cuando la edad es menor de 13 años.

- **Inicio:** bloques a y b de §4.1.
- **Imágenes:** 1 min, solo con voz normal, del mismo conjunto que los adultos.
- **Preguntas:** 1 min 30 s como mínimo (§4.3), solo con voz normal. **Las dice el conductor**, personalizadas para cada niño, mientras mantiene presionada la tecla H; en pantalla solo aparece "Escucha la pregunta y contesta con tu voz normal".
- **Sin** calibración, frases, lectura, secuencias ni voz fuerte.

### 4.3 Habla libre guiada

Las preguntas son accesibles para todos los grupos y no piden datos personales sensibles.

Decisión del 2026-11-25, que reemplaza la del 2026-11-22 (imágenes, voz fuerte y plática): el bloque tiene dos partes, imágenes y preguntas, y cada una se hace **primero con voz normal y luego con voz fuerte**. La prueba completa del autor mostró que hablar tanto tiempo cansaba demasiado. Cada voz tiene tiempo fijo en las imágenes. En las preguntas, el 1 min 30 s es un **mínimo** (decisión del 2026-11-30): unas personas contestan muy poco y otras mucho, y el tiempo fijo las cortaba a media frase. Al cubrirlo no se corta la respuesta; aparece un punto verde arriba a la izquierda y el conductor termina las preguntas con Espacio cuando la persona acaba de contestar. Desde las secuencias no hay barra de tiempo en pantalla, para no distraer (decisión del 2026-11-27): el tiempo que queda solo lo ve el conductor. Cada pregunta aparece primero con una barra de 5 s para leerla, que no cuenta en el 1 min 30 s. Antes de cada cambio de voz hay una pantalla de espera que lo explica y sirve de descanso. El conductor decide cuándo pasar a la siguiente imagen o pregunta.

| Parte | Contenido | Voz normal | Voz fuerte |
|:--|:--|:--|:--|
| Imágenes | "Describe en voz alta la imagen: personas, objetos, lugar y qué está pasando". Escenas con varias personas y objetos, de un conjunto de Pexels (`Avances/obj3_base_de_datos/image/`, no versionado; fuentes en `fuentes_imagenes.csv`). Salen en **orden balanceado** entre participantes: primero las menos mostradas. Si la persona termina rápido, el conductor pasa a otra; si describe despacio, se queda en una. La voz fuerte empieza con otra imagen | 1 min | 1 min |
| Preguntas | Banco de **30 preguntas** de `preguntas.txt` (2026-11-22), de temas variados para que cada persona encuentre alguna que le guste: vida diaria, entretenimiento, viajes y cultura, naturaleza y ciencia, ingeniería y tecnología, y gustos. Salen en **orden balanceado** entre participantes, igual que las imágenes, para que se use todo el banco; ninguna es fija. El conductor se salta con Espacio la que no funcione. Por ejemplo "Cuéntame qué hiciste el fin de semana", "¿Cuál es tu comida favorita y cómo se prepara?", "Explícame cómo llegar de aquí a la entrada de la escuela" o "¿Cómo se juega tu juego favorito?" | mín. 1 min 30 s | mín. 1 min 30 s |

**Voz fuerte:** "como si la persona estuviera al otro lado del salón", sin gritar ni acercarse al micrófono. Se pide igual en las secuencias, las imágenes y las preguntas. Las frases y la lectura son solo con voz normal.

**Sin susurro ni voz baja** (decisión del 2026-11-24): tras las primeras pruebas, el autor los consideró inviables porque el lugar no se insonoriza lo suficiente.

**Sin la voz del conductor en la grabación:** las indicaciones y las preguntas **solo se muestran en pantalla**, sin audio ni audífonos (decisión del 2026-11-22, que reemplaza la de las indicaciones pregrabadas). En las preguntas, la consigna pide contestar como si se platicara con el responsable de la prueba, sin leer la pregunta en voz alta (texto del 2026-11-24). **Excepción, la sesión de niños** (§4.2, 2026-11-27): el conductor les dice las preguntas en voz alta, así que su voz queda en la grabación. Esos tramos quedan aparte en `frases.csv` (`pregunta_conductor` y `conductor`, con la tecla H), para separarlos de la voz del niño al etiquetar.

### 4.4 Procesamiento y etiquetas

- **Procesamiento mínimo:** filtro pasa-altas suave (alrededor de 70–80 Hz), recorte de los extremos y normalización.
  - Sin reducción de ruido.
  - Si una grabación queda con ruido de fondo por encima del umbral, se repite.
  - La misma cadena se aplica a todas las grabaciones.
- **Las pausas se conservan** porque son parte del patrón del habla. Se etiquetan en tres clases:
  - **habla activa**;
  - **pausa dentro del habla**;
  - **silencio largo**.

  Así, después se puede decidir si el clasificador trabaja por ventanas cortas o por segmentos de 1–2 s sin volver a etiquetar (decidido el 2026-12-26: ventanas cortas, [`obj4` §4.1](obj4_clasificador.md#41-unidad-de-clasificación)).
- **Etiquetas adicionales por segmento:** tarea (frases, lectura continua, secuencias, imagen o pregunta) y estilo (normal o fuerte). El programa ya las escribe en `frases.csv` para la parte que presenta.
- **Revisión de los tramos** (decisión del 2026-12-13): después de grabar, cada sesión se escucha con una herramienta de revisión, parecida a `patainador.py` pero para audio. Sirve para encontrar lo que se oye de fondo y no se marcó durante la sesión, y para dejar el audio cortado, clasificado y ordenado.
  - **Validación de pedazos** (decisión del autor, 2026-12-23; **reemplaza los niveles A, B y C** de abajo): para un clasificador de habla y ruido basta con saber que un pedazo es voz, entendible, o ruido; no hacen falta clases finas a mano. `cortes.py` (§4.11) corta cada sesión en pedazos de forma automática, y quien revisa solo **valida la clase** de cada uno: voz del participante, voz de otra persona, ruido o descartar, con una casilla de *contaminado* que conserva la reserva de pruebas de robustez. Las etiquetas por ventana salen de la energía, con la misma regla en todas las bases ([`obj4` §4.3](obj4_clasificador.md#43-etiquetas-de-la-primera-versión)). Las revisiones de P01 y P28 con los niveles A, B y C se conservan como historial. Siguen vigentes, de lo de abajo: quién revisa, el filtro, la escucha, el corte, la normalización y dónde se guarda. Lo demás (niveles, clases finas, eventos, marcas y avisos) queda como registro de la decisión anterior.
  - Lo que sirve se queda en la base.
  - Los tramos muy contaminados con ruido no se descartan: se reservan como **pruebas de robustez**.
  - Esto no cambia la regla de arriba: si el ruido de fondo de toda la sesión pasa el umbral, la grabación se repite. La revisión es para el ruido ocasional que no se detectó al grabar.
  - **Quién revisa** (decisión del 2026-12-18, que reemplaza el reparto par/impar del 2026-12-17): Arturo hace la primera revisión de todas las sesiones, porque Atenea no tiene copia de la base y no se le puede dar físicamente (§3.2). Atenea da el visto bueno de cada sesión al regresar de su viaje, como segunda revisión, y también puede editar. Así el criterio de la primera revisión es homogéneo y queda una comparación completa.
  - **Qué se marca** (decisión del 2026-12-17): los tres niveles si es posible, y si no, al menos el C. (A) los tramos de `frases.csv`, con sus límites corregidos, su tipo y su estado; (B) los eventos de ruido; (C) las clases finas, **marcadas a mano**, sin que un detector las proponga. Se avanza poco a poco, para obtener el mejor resultado posible.
  - **Todo el audio cubierto** (decisión del 2026-12-18): el nivel C cubre la grabación completa, y a las tres clases (habla activa, pausa dentro del habla y silencio largo) se suma **habla de otra persona**: la del conductor y la de quien entró al lugar durante la sesión, que se cubrió con la tecla H. Así la voz que no es del sujeto se distingue siempre de la suya.
  - **Plataforma** (decisión del 2026-12-17): PyQt con pyqtgraph, para que el audio y el espectrograma de una sesión completa se muevan con fluidez.
  - **Filtro** (decisión del 2026-12-17): pasa-altas **Butterworth de 2.º orden, causal** (las mismas condiciones que en tiempo real) y aplicado **después de remuestrear a 16 kHz**. El corte se elige con la F0 medida de los participantes (`f0_participantes.py`, §4.7). La herramienta avisa en qué tramos la voz baja cerca del corte, y se puede quitar el filtro para escuchar si le afecta de forma significativa.
  - **Escucha** (2026-12-17): por omisión, a 16 kHz y filtrada (lo que verá la red), con un interruptor para pasar a la original a 48 kHz.
  - **Normalización** (decisión del 2026-12-18): **por sesión, por nivel de voz**: una sola ganancia por sesión, medida en los tramos de voz después del filtro, para que tome lo limpio y deje cada sesión al nivel adecuado. Conserva la diferencia entre voz normal y fuerte. La herramienta tiene un interruptor para comparar con la señal sin normalizar.
  - **Tipos de ruido** (nivel B, 2026-12-17): las mismas categorías de la base (§5): estacionario, fluctuante, impulsivo, *babble* o hablante competidor, y tonal o música.
  - **Estados de tramo** (2026-12-17): válido, contaminado (se reserva para pruebas de robustez) y descartado.
  - **Dónde se guarda** (2026-12-17): las revisiones (solo etiquetas y tiempos, en segundos del `audio.wav` original) van en el repo, un archivo por sesión. El audio nunca entra al repo: se queda en `Datos/BD_VOZ/` de la carpeta de datos (§3.2).
  - **Corte en la herramienta** (decisión del 2026-12-18): se elige con una barra de 60 a 100 Hz, en pasos de 5 Hz, o escribiéndolo con el teclado, y el valor elegido se queda para las siguientes sesiones. Sirve para juzgar con los datos si un corte se come voz o si lo que hay debajo es solo ruido. Como la misma cadena se aplica a todas las grabaciones (arriba), el corte definitivo es uno para toda la base; cada revisión guarda con qué corte se escuchó.
  - **Criterio de las tres clases** (decisión del 2026-12-18, con base en Campione y Véronis, 2002, §9):
    - **habla activa:** toda la voz de la persona, incluidas las pausas llenas ("eh", "mmm") y los errores de lectura;
    - **pausa dentro del habla:** silencio entre palabras de 200 ms a 1 s;
    - **silencio largo:** más de 1 s, además de los huecos entre tramos y los descansos.

    Los silencios de menos de 200 ms no se marcan y quedan como habla: casi no se distinguen del silencio de las oclusivas, y marcarlos a mano saldría inconsistente entre las dos personas que revisan. Si la tesina reporta estadísticas de pausas, hay que declarar este umbral, porque los umbrales sesgan esas comparaciones (mismo artículo).
  - **Risa y respiración** (decisión del 2026-12-18): la risa cuenta como habla, pero se marca aparte para probar después si conviene conservarla o si mete más ruido que beneficio. La respiración audible se marca cuando se escuche. Las dos van como **marca** sobre el intervalo del nivel C, no como evento.
  - **Cómo se llena el nivel C** (decisión del 2026-12-18): quien revisa marca solo dónde habla el sujeto y dónde habla otra persona; la herramienta asigna pausa o silencio largo **por la duración del hueco**, con el criterio de arriba. Los tramos `conductor` de `frases.csv` (tecla H) se cargan desde el inicio como habla de otra persona.
  - **Habla simultánea** (decisión del 2026-12-18): si el sujeto y otra persona hablan a la vez, el intervalo cuenta como habla del sujeto, y la otra voz se marca como evento B de *babble* o hablante competidor.
  - **Habla fuera de tarea** (2026-12-18): si la persona habla fuera de un tramo (p. ej. sigue hablando durante las instrucciones), se agrega un tramo A de tipo `habla_fuera_de_tarea`. Los tramos de `frases.csv` no se borran; si no sirven, se marcan como descartados.
  - **Formato de la revisión** (decisión del 2026-12-18): una carpeta por sesión en `Avances/obj3_base_de_datos/revisiones/<carpeta de la sesión>/`, con `estado.json` (quién revisó, estado de la sesión, con qué corte y normalización se escuchó) y un CSV por nivel: `tramos.csv` (A), `eventos.csv` (B, con la intensidad **medida** en dB sobre el piso del silencio de referencia) y `clases.csv` (C). Cada fila guarda su autor y su fecha, para que la segunda revisión se vea en el historial de git. La identidad de la persona es la de la carpeta, lo que permite respetar la partición (§3.3).
  - **Detectores** (decisión del 2026-12-18): avisos para la revisión, nunca etiquetas: energía sobre el piso en las zonas sin voz de la persona, tonos persistentes que no estaban en el silencio de referencia (p. ej. el zumbido de 60 Hz de P25), golpes y transitorios, saturación, tramos de duración anormal, voz cerca del corte (con la F0 de §4.7) y SNR estimada de cada tramo.
  - **Pendiente:** el corte definitivo (con la barra y la F0 de §4.7; al elegirlo se actualiza el «alrededor de 70–80 Hz» del procesamiento mínimo) y el nivel objetivo de la normalización. Mientras tanto, la herramienta usa 60 Hz y −26 dBFS, provisionales (§4.9).
- **Avance mientras no haya revisión:** se reporta la **duración de tramo** (`fin_s − inicio_s` de `frases.csv`), sin revisar. Es el tiempo bruto de cada tramo, con las pausas entre palabras, no el habla neta. Figura de avance: duración por tipo de habla (leída y espontánea) y por estilo, más el silencio de referencia y el resto de la sesión (instrucciones, conductor y pausas), de modo que sume la duración total del audio.
- **Volumen esperado:** 50 personas × unos 10 min de bloques de voz ≈ 8 h (antes ≈ 12 h). Los 10 min cuentan solo los tramos en que la persona habla (frases, lectura, secuencias, imágenes y preguntas), sin los silencios entre frases, los descansos ni las pantallas de espera; por eso son menos que los bloques c a f de §4.1. Es una estimación con el ritmo de la prueba del 2026-11-25; al acortar el habla libre, el volumen se apoya más en las bases públicas (D7, R11).

### 4.5 Programa de presentación (`Avances/obj3_base_de_datos/presentador_frases.py`)

Hecho por Claude con la especificación del autor (2026-11-22).

- **Flujo:**
  1. **Micrófono:** se configura una vez por máquina con `configurar_audio.py` (prueba de habla) y queda en `config_audio.json`, que no se versiona. El presentador lo lee y no pregunta nada; busca el dispositivo por nombre y API porque los índices cambian al conectar aparatos, y si no aparece avisa. Sin configuración, la elección se hace en la consola: se elige el dispositivo (solo aparecen los que aceptan 48 kHz y 24 bits) y se hace una prueba de nivel de 3 s por canal. Luego se elige el canal: la UMC202HD es un par estéreo (IN 1-2) y hay que usar la entrada donde está el AT2020. Dispositivo, canal y niveles quedan en `sesion.json`.
  2. Datos de la sesión en la consola.
  3. 30 s de silencio de referencia, con una barra «Silencio» que muestra cuánto falta.
  4. **Calibración** con `calibracion.txt`: 10 frases cotidianas propias, que no son de *Sharvard* y no requieren balance. El conductor presiona Espacio al terminar cada frase y se mide el ritmo en segundos por sílaba.
  5. **6 listas** en orden mezclado por persona: las fijas **15, 33 y 3** más 3 aleatorias balanceadas, elegidas entre las menos usadas en `asignaciones.csv`, con semilla según el código.
  6. **Lectura continua y secuencias** (§4.1, bloques d y e): el texto de `textos_prueba/El_viento_norte_y_el_sol.txt`, con la letra ajustada para que quepa completo en pantalla, y luego contar del 1 al 20 y los días de la semana, cada uno en las dos voces. Cada secuencia sale primero con una barra de 5 s para leer qué decir; luego el título del recuadro cambia a «¡Empieza ahora!» (2026-11-27: no quedaba claro cuándo empezar). El conductor puede adelantar ese momento con Espacio. Cada uno a su ritmo: el conductor presiona Espacio al terminar.
  7. **Habla libre guiada** (§4.3): imágenes y preguntas, primero con voz normal y luego con voz fuerte, con tiempo fijo (mínimo, en las preguntas) pero sin barra en pantalla; el tiempo que queda sale en la línea del conductor. Al cubrir el mínimo de las preguntas sale un punto verde arriba a la izquierda, y entonces Espacio termina las preguntas en vez de pasar a la siguiente (2026-11-30). Cada pregunta empieza con una barra de 5 s para leerla. Arriba va la voz que se pide y, debajo, la tarea; después, la imagen o la pregunta. Con Espacio el conductor pasa a la siguiente. Antes de cada cambio de voz, una pantalla de espera lo explica. Una pausa a mitad de una parte la retoma con el tiempo que le quedaba.
- **Instrucciones en recuadro** (decisiones del 2026-11-24 y del 2026-11-25): lo que se lee en voz alta va en **negro, en Arial y sin recuadro**. Las instrucciones y las preguntas, que no se leen, van en un **recuadro azul con título** (INSTRUCCIONES o PREGUNTA), **rojo cuando se pide voz fuerte** (2026-11-27), en Georgia y con la letra más grande que quepa. En las pruebas, las instrucciones en gris se confundían con frases, y el color solo no bastó. En las pantallas de espera se pide **una seña con la mano al terminar de leer**, para que el conductor sepa cuándo continuar sin hablar. La bienvenida lo explica. Los textos dicen qué se pide y cómo hacerlo; están en `INSTRUCCIONES`, dentro del programa, y en `preguntas.txt`.
- **Imágenes y preguntas balanceadas:** las mostradas se suman en las columnas `imagenes` y `preguntas` de `asignaciones.csv`, salvo en P00. El orden de cada participante pone primero las menos usadas, con desempate al azar según el código.
- **Avance automático:** cada frase dura sílabas × ritmo × **1.25**, seguida de **2 s** en blanco. Entre listas hay **5 s** de descanso, con una **barra arriba** que dice «Descanso» y se vacía con el tiempo. Su funcionamiento se muestra antes de la calibración, después del silencio y con la misma duración que un descanso real (5 s), para que no se confunda con algo que hay que leer.
- **Datos de la sesión:**
  - **El código se asigna solo** (P01, P02…), para evitar errores.
  - **P00 es el código de prueba:** se guarda igual que las demás sesiones, no se sobrescribe (cada sesión va en su carpeta con fecha y hora) y no cuenta para el balance de listas. Sus datos se llenan solos y son siempre los mismos (2026-11-25): 25 años, hombre, cubículo y Arturo como conductor; la ganancia y el sonómetro quedan vacíos. Al elegir prueba, el programa pregunta si es de niños; entonces la edad es 8 años y se hace la sesión de niños (§4.2). El grupo de edad siempre se deduce de la edad.
  - Se pide la **edad exacta**, sin edad mínima, y el grupo de edad se deduce de ella. Si es menor de 13, se hace la sesión de niños (§4.2).
- **Mientras se lee,** una barra delgada y discreta arriba indica cuántas frases faltan para el siguiente descanso. Es distinta de la barra grande de descanso.
- **Los errores de lectura se conservan,** porque también ocurren en la realidad. Solo se repite una frase en casos extremos, como un ruido externo fuerte e inesperado.
- **Teclas, solo para el conductor:**
  - **Espacio:** cuenta una vez por pulsación, aunque se deje presionada. En la P00 del 2026-11-23, la repetición automática del teclado saltó las dos secuencias.
  - **P:** pausa de emergencia. La frase interrumpida se repite completa y el evento queda registrado.
  - **R:** repite la frase, el texto o la secuencia actual, o la frase que acaba de terminar. La toma anterior queda en `frases.csv` con `repetida = 1`, para descartarla al etiquetar.
  - **M:** marca una frase dudosa.
  - **H:** se mantiene presionada mientras habla el conductor. Cada tramo queda en `frases.csv` (tipo `conductor`), y en imágenes y preguntas el tiempo del bloque se detiene mientras tanto (2026-11-27).
  - **Esc:** termina la sesión antes.
- **Salida** en `Datos/BD_VOZ/<código>_<fecha>/` de C: (`Descargas/`), con respaldo en el disco externo (`Avances/rutas_datos.py`, fuera del repo y de OneDrive; §3.2):
  - `audio.wav` a 48 kHz y 24 bits, en una sola toma;
  - `frases.csv` con el inicio y el fin de cada frase, texto, secuencia, imagen o pregunta en el reloj del audio, con su tarea (`tipo`: `silencio_referencia`, `calibracion`, `frase`, `lectura`, `secuencia`, `imagen`, `leer_secuencia` y `leer_pregunta` (los 5 s de lectura), `pregunta`, `pregunta_conductor` (niños) o `conductor` (tecla H)) y su `estilo` (normal o fuerte; vacío en los tramos donde no habla la persona). Es la segmentación automática para el etiquetado;
  - `sesion.json` con datos, tipo de sesión (`adultos` o `niños`), ritmo, listas, imágenes y preguntas mostradas, entrada de audio (`entrada`), texto de lectura y secuencias, y eventos (pausas y repeticiones).
- **Precaución con los códigos** (2026-12-18): en las sesiones P02, P03 y P04, el `codigo` de `sesion.json` dice P03, P04 y P05. Las carpetas y `asignaciones.csv` se renumeraron después, y los JSON no. La causa probable, según recuerda el autor y coincide con lo que hacía el programa: una prueba de pantalla (`--sin-audio`) contestada como sesión real el 2026-11-28 se quedó con el P02. Como entonces ningún programa usaba ese campo, se dejó como nota (decisión del autor): la identidad de cada persona es la del nombre de la carpeta. Desde el 2026-12-18, `--sin-audio` guarda siempre como P00. **Corregido el 2026-12-27:** `indice_bases.py` sí tomaba el hablante de ese campo, y en el índice P02 no existía y "P05" juntaba a dos personas. Se corrigieron los tres `sesion.json` (decisión del autor), y desde entonces `indice_bases.py` toma el código de la carpeta y avisa si el JSON dice otro (§4.10).
- **API de audio:** la UMC202HD aparece una vez por API de Windows y se usa **WASAPI**. Si la entrada es otra (MME o DirectSound, que pasan por el mezclador y pueden remuestrear), el programa avisa.
- **Uso:** `python Avances/obj3_base_de_datos/presentador_frases.py`. Opciones: `--listar` (entradas), `--dispositivo N`, `--prueba` (recorrido corto automático), `--sin-audio` (no graba; para probar la pantalla; desde el 2026-12-18 se guarda siempre como P00) y `--ninos` (sesión de prueba P00 de niños, sin preguntarlo). La UMC202HD aparece varias veces. La que reporta 48 kHz (WASAPI) funcionó en la prueba del 2026-11-22.

### 4.6 Espectro del ruido (`Avances/obj3_base_de_datos/espectro_ruido.py`)

Hecho por Claude con la especificación del autor (2026-11-24), para no depender solo del sonómetro. Es un diagnóstico; sus cifras no son resultados.

- **Medir ahora:** graba 30 s por la misma entrada que el programa de sesión, para revisar el lugar antes de empezar. Guarda el audio y la figura en `Datos/BD_VOZ/ruido_<fecha>/` de la carpeta de datos.
- **Abrir una sesión** (`--sesion`): compara el silencio de referencia con cada estilo, por tercio de octava. Guarda la figura en la carpeta de la sesión.
- **En vivo** (`--vivo`): monitoreo en tiempo real. Curva del espectro (último segundo y mediana de 30 s) y mapa de calor de los últimos 30 s con el mismo eje de frecuencia, en tres vistas (completa logarítmica, y lineales de 0 a 1000 Hz y de 0 a 4000 Hz para los armónicos), más el nivel por banda, el pico y los avisos de saturación y de cortes de audio. No graba ni guarda nada.
- **Cálculo** (en los dos primeros modos): densidad espectral por el método de Welch, de 20 Hz a 24 kHz, con la mediana (ruido constante) y la media (incluye ruidos momentáneos). Marca 60 Hz y sus armónicos, los picos que sobresalen y la energía debajo de 80 Hz, que quita el pasa-altas (§4.4).
- **Unidades:** dBFS y diferencias entre voz y ruido, sin pasar a dB SPL, porque la calibración dependería del mismo sonómetro. Solo se comparan mediciones con la misma ganancia.

### 4.7 F0 de los participantes (`Avances/obj3_base_de_datos/f0_participantes.py`)

Hecho por Claude con la especificación del autor (2026-12-17), para elegir con datos el corte del pasa-altas (§4.4). Es un diagnóstico; sus cifras no son resultados.

- **Qué mide:** la frecuencia fundamental (F0) de cada participante, con pYIN (`librosa`), en los tramos con voz de la persona (calibración, frases, lectura, secuencias, imágenes y preguntas), a 16 kHz y **sin** el pasa-altas.
- **Ventanas aceptadas:** sonoras según pYIN, con energía mayor que el piso del silencio de referencia más 10 dB, y fuera del borde inferior del rango de búsqueda (40–700 Hz). En las pruebas del 2026-12-17, sin el umbral de energía, cerca del 40 % de las ventanas "sonoras" quedaban pegadas en 40 Hz, incluso en voces de mujer: eran pausas con ruido grave. Con el umbral desaparecen, y el resultado no cambia entre +6, +10 y +15 dB.
- **Salidas:** en `SALIDAS/filtro_pasa_altas/`, `f0_participantes.csv`, una tabla por participante y estilo (percentiles de F0, porcentaje de ventanas debajo de 60, 70, 80, 90 y 100 Hz, y atenuación del filtro en los percentiles 1 y 5) `f0_participantes.png`, una figura con el rango de F0 de cada participante frente a los cortes, y `f0_tramos_graves.csv`, los tramos con voz debajo de 100 Hz, para ir a escucharlos. La F0 de cada ventana se guarda en `<sesión>/f0_16k.npz`, fuera del repo, para que la herramienta de revisión avise en qué tramos la voz baja cerca del corte.
- **Avisos:** los tramos de voz de más de 5 min se calculan, pero quedan fuera del resumen (en P13, una pregunta de 27 min; en P15, una de 6 min). Las ventanas entre 57 y 63 Hz se cuentan aparte, porque suelen ser zumbido de la red eléctrica: en P25 un zumbido intermitente, 32 dB sobre su vecindad, pasó el umbral de energía. El código se toma del nombre de la carpeta y se avisa si no coincide con `sesion.json` (P02, P03 y P04 dicen P03, P04 y P05).
- **Limitación:** la voz rasposa del final de las frases es grave y de poca energía, y pYIN la detecta mal. Los percentiles bajos pueden quedar optimistas; los tramos cercanos al corte se confirman escuchando.

### 4.8 Detectores para la revisión (`Avances/obj3_base_de_datos/detectores.py`)

Hecho por Claude con la especificación del autor (2026-12-18). Dan avisos para la herramienta de revisión (§4.4), nunca etiquetas; desde la validación de pedazos (2026-12-23) la herramienta ya no los muestra (§4.9), y quedan como diagnóstico y para `cortes.py`, que usa sus funciones de nivel y piso; sus cifras son diagnóstico, no resultados. Trabajan sobre la señal que entra a la base (16 kHz y el pasa-altas causal, con el corte que se indique) y comparan todo con el piso del silencio de referencia de la sesión. Procesan las 28 sesiones en unos 13 s.

- **Qué detectan:** actividad sobre el piso donde la persona no debería hablar (huecos, lectura en silencio, silencio de referencia, y antes del primer tramo y después del último), tonos persistentes que no estaban en el silencio de referencia, golpes, saturación, tramos de duración anormal (las frases y la calibración se comparan dentro de su sesión, porque dependen del ritmo de la persona), voz con la F0 atenuada 2 dB o más por el filtro (con §4.7), SNR estimada baja y códigos que no coinciden.
- **Umbral de voz activa** (decisión del autor, 2026-12-23): 6 dB sobre el piso (antes 10), el del prototipo; es el mismo que usa `cortes.py` (§4.11), para que haya uno solo.
- **Salidas:** en la carpeta de cada sesión, fuera del repo: `avisos_<corte>hz.csv` (inicio, fin, detector, zona, valor y detalle), `tramos_<corte>hz.csv` (nivel y SNR estimada de cada tramo) y `detectores_<corte>hz.npz` (nivel por ventana, zona, piso, nivel de voz para la normalización y tonos recurrentes). El resumen de todas las sesiones va en `SALIDAS/revision_detectores/`.
- **Calibración (2026-12-18):** con la caída del nivel entre 60 y 100 ms, las sílabas cortas daban de 150 a 550 avisos de golpe por sesión. Con un ataque de 12 dB en 20 ms y una caída de 10 dB entre 30 y 50 ms quedan de 8 a 26. Está ajustado por cantidad, no contra golpes verificados: los umbrales se revisan con las primeras sesiones revisadas.
- **Primeros hallazgos (corte de 80 Hz, provisional), para revisar al escuchar:**
  - **Zumbido de 60 Hz** intermitente en varias sesiones del cubículo (P07, P17, P18, P19, P20, P25 y P27, de 1 a 4 min cada una).
  - **Tonos agudos recurrentes** cerca de 3.5 y 4.2–4.3 kHz, y de 750 y 1500 Hz, en muchas sesiones. Parecen chillidos de algún aparato; la fuente está por identificar.
  - **Saturación** en P10, entre 559 y 583 s, fuera de los tramos del protocolo.
  - **Actividad sin voz:** 2563 avisos, de los que 1577 son de la bienvenida y la plática del final; en los huecos entre tramos quedan unos 30 por sesión.
- **Tramos con la F0 atenuada 2 dB o más, según el corte** (insumo para elegirlo, §4.4): 17 con 60 Hz, 62 con 70 Hz, 309 con 80 Hz, 614 con 90 Hz y 762 con 100 Hz. De 70 a 80 Hz se multiplican por 5: con 80 Hz, seis hombres (P05, P07, P16, P17, P22 y P23) tienen de 32 a 83 tramos cada uno; con 70 Hz, solo P05 pasa de 7 (18).

### 4.9 Herramienta de revisión (`Avances/obj3_base_de_datos/revisor_sesiones.py`)

Hecha por Claude con la especificación del autor (2026-12-18), con los criterios de §4.4, y pasada a la validación de pedazos el 2026-12-23. `revision_datos.py` lee y guarda la validación sin interfaz; `revisor_sesiones.py` es la ventana (PyQt6 y pyqtgraph). Formato de los archivos en `Avances/obj3_base_de_datos/revisiones/README.md`. La versión con los niveles A, B y C y la validación de los avisos queda en el historial de git (commit `b22b002`); sus archivos de P01 y P28 se conservan sin tocar.

- **Qué se hace** (especificación del autor, 2026-12-23): se escucha solo el pedazo que propuso `cortes.py` (§4.11). Si su clase es correcta, el visto bueno (Enter) lo valida y pasa al siguiente pedazo sin validar, que empieza a sonar solo; no hay que esperar a que termine uno ni escuchar los silencios entre pedazos. Si no, se corrige: la clase (1 voz del participante, 2 voz de otra persona, 3 ruido, 4 descartar), si está contaminado (C) o sus límites.
- **Límites:** se arrastran los bordes del pedazo actual (solo ese se puede mover, para no mover otro por accidente). Si un vecino comparte el borde, el borde se mueve en los dos; si no, el pedazo no se encima con él. Además, X parte el pedazo en el cursor y U lo une con el siguiente del mismo tramo. Las dos mitades, o el pedazo unido, quedan sin validar y con `ajustado = 1`; la segunda mitad se llama como el original con una letra (`0012b`).
- **Pantalla:** arriba, la sesión (con su estado), el corte, cómo se está escuchando, con qué corte se hicieron los pedazos y el avance (validados y pedazos ⚑ sin validar). Al centro, cuatro gráficas con el mismo eje de tiempo: la sesión completa (nivel, y cada pedazo en gris si no se ha validado o con el color de su clase si ya; un clic lleva ahí), el espectrograma de 0 a 8 kHz, el nivel con el piso y el umbral de voz de `cortes.py`, y dos carriles: los pedazos y los tramos de `frases.csv`. El pedazo actual va resaltado en las tres de abajo. Abajo, los botones (cada uno con su tecla), los datos del pedazo (tipo, texto de la frase, clase propuesta o validada, quién y cuándo, nota) y la tabla de pedazos, filtrable (sin validar, para revisar, validados, con la clase cambiada, contaminados, con límites ajustados); un clic en la tabla lleva al pedazo. El clic derecho abre el menú del pedazo.
- **Escucha:** 16 kHz con el filtro por omisión; F quita el filtro, G pasa a la original de 48 kHz y N activa o quita la normalización por sesión (objetivo menos nivel de voz). Espacio repite el pedazo o lo detiene; Shift+Espacio suena desde el cursor sin parar al final, para oír el contexto. P activa o quita la reproducción automática al llegar a un pedazo.
- **Corte:** como antes (§4.4), el valor elegido en la barra se guarda en `revisiones/config.json` y se queda para las siguientes sesiones; al moverlo se recalculan el filtro, el nivel y el espectrograma. No cambia los pedazos, que se cortaron con el corte de su `cortes.json`.
- **Navegación:** ← → pasan al pedazo anterior o siguiente, y Shift+← → al anterior o siguiente sin validar. Cuando ya no quedan pedazos sin validar después del actual, Enter regresa al primero que quedó pendiente. Mantener presionado Enter o un número no valida pedazos de más (se ignora la repetición del teclado).
- **Guardado:** en cada cambio, con escritura atómica, en `cortes.csv` (`clase`, `contaminado`, límites, `nota`, `ajustado`, y `autor` y `fecha` del último cambio de cada fila) y `estado.json`. El primer cambio pone la sesión «en revisión»; «Terminar revisión» la pasa a «revisada» (avisa si quedan pedazos sin validar), y «Visto bueno de la sesión», a «aprobada»: la segunda revisión de Atenea (pide confirmación si lo da quien hizo la primera). El estado del esquema anterior (P01 y P28) se guarda dentro de `estado.json` como `historial_anterior`, y la validación empieza de cero. El nombre de quien revisa, la última sesión abierta y la preferencia de reproducción automática se guardan en `Descargas/Datos/local/revisor_local.json`, fuera del repo. Ctrl+Z deshace.
- **Detalles propuestos por Claude** (2026-12-23), por confirmar con el uso: las teclas; que 1–4 y C validen sin pasar al siguiente (Enter pasa); partir y unir; la reproducción automática al llegar; y que los avisos de los detectores (§4.8) ya no se muestren ni pidan veredicto.
- **Índice:** al ajustar el inicio de un pedazo, `indice_bases.py` le da un `id` nuevo al regenerar, porque identifica cada pedazo por su archivo y su inicio (§4.10).
- **Commits:** la herramienta no los hace. Quien revisa los hace en su rama (p. ej. `arturo/revisiones`) y los integra con Pull Requests periódicos (2026-12-18).
- **Prueba (2026-12-23):** sin pantalla y con una copia temporal de `revisiones/`. En P28: validar, cambiar la clase, marcar contaminado, mover un borde compartido (el vecino se mueve con él), partir, unir (y rechazar la unión con otro tramo), y guardar y volver a leer idéntico. En la ventana, con P08 (105 pedazos): Enter valida y pasa al siguiente, que suena de su inicio a su fin; 1–4, C, X, U, Ctrl+Z, las flechas, los filtros de la tabla, el cambio de corte y los interruptores funcionan; la sesión completa se valida con Enter y queda «revisada». La salida de audio real abre a 16 kHz y se detiene sola al final del pedazo. Falta el primer uso del autor con una sesión completa.

### 4.10 Índice de las bases (`Avances/obj3_base_de_datos/indice_bases.py`)

Utilidad hecha por Claude con la especificación del autor (2026-12-22). Recorre cada base una sola vez y guarda un CSV por base en `Datos/indices/` de la carpeta de datos, con una fila por archivo ya clasificada. Así, el clasificador filtra lo que quiere probar sin volver a recorrer el disco, y no hace falta una función de lectura para la estructura de cada base.

- **Cuándo se corre:** a mano, al agregar o cambiar una base, y después de grabar sesiones para la base propia (`--base propia`). Cada base se regenera por separado.
- **Bases:** `librispeech` (dev-clean, test-clean y train-clean-100), `mls_es` (Multilingual LibriSpeech, español), `ciempiess` (LDC2015S07), `musan` y `propia` (las sesiones de `Datos/BD_VOZ/`).
- **No se descarta nada:** los archivos cortos o que no se pueden leer se quedan en el índice; los segundos, con el motivo en la columna `error`. Se filtra después, según lo que se quiera probar.
- **`id`:** un código corto por base (`LS`, `MLS`, `CMP`, `MU`, `BV` y un número) que no cambia al regenerar. Los archivos nuevos reciben el siguiente número, y ninguno se reutiliza. El nombre original va en otra columna.
- **Partición:** la que trae cada base (train, dev y test); MUSAN y la base propia no traen; su reparto está en [`obj4` §4.5](obj4_clasificador.md#45-partición-mientras-hay-pocas-personas) y lo guarda `particion.py` (la columna del índice queda vacía).
- **Clases:** `voz`, `voz_fondo` (voz que no es la del hablante objetivo: `speech` de MUSAN y el conductor en las sesiones), `ruido` y `musica`. En la base propia, la clase sale de `cortes.csv` (§4.11): la validada o, mientras no la haya, la propuesta (`voz_participante` → `voz`, `voz_otra` → `voz_fondo`, `ruido` y `descartar`).
- **Base propia** (desde el 2026-12-23): una fila por pedazo de `revisiones/<sesión>/cortes.csv`, con su clase, si ya se validó (`validado`), `contaminado`, `revisar` y la nota de `cortes.py`, más los datos de su tramo de `frases.csv` y de la persona de `sesion.json`; y una fila por grabación `ruido_*`. Sin P00 ni sesiones de prueba. Una sesión sin `cortes.csv` se avisa y no entra. Al pasar de tramos a pedazos, los `id` de `propia` se reiniciaron desde `BV00001` (nadie los había usado).
- **Hablante de la base propia** (desde el 2026-12-27): el código del nombre de la carpeta de la sesión. Si `sesion.json` dice otro, se avisa y gana la carpeta (§4.5, precaución con los códigos).
- **Artista de la música de MUSAN** (desde el 2026-12-29): el intérprete, cuarto campo de `ANNOTATIONS` (en la música clásica, el quinto es el compositor y no se guarda); vacío en las 15 pistas sin anotación. "Kevin_MacLoad" se corrige a Kevin_MacLeod. Sirve para repartir la música por artista ([`obj4` §4.5](obj4_clasificador.md#45-partición-mientras-hay-pocas-personas)).
- **Sexo:** `h` o `m`, como en `sesion.json`. En las bases en inglés, `M` (*male*) pasa a `h` y `F` a `m`.
- **CIEMPIESS:** no trae código de hablante (ALX, ANG y MAB son quienes extrajeron los audios). Los 700 archivos de `test/ciempiess` también están en la carpeta `train`: son la misma grabación, con diferencias de ±14 en int16. Las listas oficiales los ponen en test, así que su copia de train va con `particion = test` y `repetido = 1`.
- **Velocidad:** el disco externo es mecánico (el índice se generó leyendo de él, antes de copiar las bases a C:); leer los encabezados en el orden de las carpetas tarda unos 8 ms por archivo, y en orden aleatorio, unos 28 ms. Al regenerar, solo se leen los archivos nuevos o que cambiaron de tamaño.
- **Primera corrida (2026-12-22):** ningún archivo con error. Las horas coinciden con las que publica cada base. Las bases tardaron, en total, unos 36 min, casi todo en `mls_es`.

  | Base | Filas | Horas | Hablantes |
  |:--|--:|--:|--:|
  | `librispeech` | 33 862 | 111.4 (dev 5.4, test 5.4, train 100.6) | 331 |
  | `mls_es` | 225 494 | 937.7 (dev 10.0, test 10.0, train 917.7) | 126 |
  | `ciempiess` | 17 717 (700 repetidos) | 18.2 (train 17.2, test 1.0) | sin código |
  | `musan` | 2016 | 109.3 (música 42.6, ruido 6.2, voz 60.5) | — |
  | `propia` | 5406 pedazos (2026-12-23; antes 2728 tramos) | 6.6 (voz 4.7, voz_fondo 1.1, ruido 0.8) | 28 |

### 4.11 Cortes automáticos (`Avances/obj3_base_de_datos/cortes.py`)

Hecho por Claude con la especificación del autor (2026-12-23). Corta cada sesión en pedazos, como vienen las bases públicas (CIEMPIESS, LibriSpeech), para que la revisión sea solo validar la clase de cada pedazo (§4.4).

- **Señal:** la misma cadena que la revisión (16 kHz y el pasa-altas de `revisiones/config.json`), con el nivel RMS por ventana de 32 ms cada 10 ms y el piso de `detectores.py` (§4.8): la mediana del nivel en el silencio de referencia.
- **Voz:** dentro de cada tramo de voz o del conductor de `frases.csv`, las ventanas a más de **6 dB** sobre el piso y a menos de **40 dB** del máximo de voz de la sesión (la regla del prototipo, [`obj4` §4.3](obj4_clasificador.md#43-etiquetas-de-la-primera-versión)).
- **Dónde se parte:** un silencio de más de **1 s** abre un pedazo nuevo: es la pausa larga de Campione y Véronis (2002), el mismo criterio de §4.4; las pausas menores quedan dentro. Un pedazo de voz de más de **15 s** se parte en su pausa más larga, hasta que todos midan eso o menos, para validar rápido (cada mitad mide al menos 1 s).
- **Margen:** **0.2 s** a cada lado de cada pedazo de voz, sin salirse del tramo ni encimarse con el vecino. Los pedazos de voz de menos de **0.5 s** se proponen para descartar; no se borran. El margen y el mínimo son propuestas de Claude, sin fuente; el autor los aceptó.
- **Conductor encimado:** los tramos `conductor` (tecla H) que caen dentro de otro tramo se le quitan a ese tramo antes de cortar, para que no salgan pedazos duplicados. En P28 había 7 casos, uno dentro de un `leer_secuencia`.
- **Ruido:** el silencio de referencia y los tramos `leer_*` completos (sin lo que habló el conductor encima), y los silencios que quedan entre dos pedazos de voz de un mismo tramo. Los huecos entre tramos no se usan, porque ahí van las instrucciones.
- **Clase propuesta y marcas:** `voz_participante`, `voz_otra`, `ruido` o `descartar`. Se marca `revisar` en `pregunta_conductor` (quién habla), en los tramos marcados, interrumpidos o repetidos, y en los tramos de voz donde no se encontró voz.
- **Salidas:** `revisiones/<sesión>/cortes.csv` (solo tiempos; formato en [`revisiones/README.md`](../Avances/obj3_base_de_datos/revisiones/README.md)), `cortes.json` con los parámetros, y una figura por sesión en `SALIDAS/cortes/`. No vuelve a cortar una sesión con pedazos ya validados, salvo con `--forzar`.
- **Primera corrida (2026-12-23):** las 28 sesiones en 65 s, sin pedazos encimados. Salen 5404 pedazos: 3435 de voz del participante (4.7 h), 720 de otra persona (1.1 h), 1079 de ruido (0.8 h) y 170 para descartar; 196 marcados para revisar, casi todos `pregunta_conductor` de las sesiones de niños. De la voz, la mediana es de unos 3 s. Validarlo todo a velocidad normal son unas 6.6 h. Antes de cortar todas se probó con P28 y P08, y las figuras llevaron a quitar el conductor encimado y a fijar el máximo de 15 s.

## 5. Ruido

- **Dos versiones de cada ruido,** grabadas en el lugar:
  - **fuente**, con el AT2020, para reproducirla después por el monitor;
  - **de dominio**, con el arreglo, para el clasificador.
- **Por cada muestra se mide y se documenta:**
  - el nivel en dB(A) en el lugar;
  - la distancia aproximada a la fuente;
  - el lugar, la hora y la categoría.

  Así queda registrado el sonido original. Para las pruebas, el nivel se ajusta.
- **Duración:** de 2 a 3 min por muestra, para poder sacar tramos distintos al mezclar.
- **Bases públicas** (MUSAN, DEMAND, ESC-50 o WHAM!; licencias por verificar): solo para completar las categorías que no se consigan grabar.
- **Separación:** entrenamiento y prueba dentro de cada categoría (por ejemplo, 80/20).

Se muestrean todas las categorías:

| Categoría | Ejemplos | Meta |
|:--|:--|:--|
| Estacionario | Ventilador, aire acondicionado, refrigerador, motor en marcha | 8–10 |
| Fluctuante | Calle, tráfico, metro, pasillo de la escuela | 8–10 |
| Impulsivo | Puertas, platos, teclado, pasos, objetos que caen | 8–10 |
| Babble y hablante competidor | Cafetería, salón lleno, una persona hablando desde otra dirección | 10–12 (el caso más difícil) |
| Tonal y música | Alarmas, timbres, música con y sin voz | 6–8 |

## 6. Habla con ruido (re-grabación en el cubículo)

**Montaje:**
- El arreglo va sobre la base giratoria, a la altura del tweeter.
- Un monitor reproduce la voz y el otro el ruido.

**Calibración de cada sesión:**
- **Voz:** el monitor se ajusta para que llegue a unos 60–65 dB(A) a 1 m, el nivel de una conversación normal.
- **Ruido:** cada uno a su nivel documentado.

| Elemento | Diseño |
|:--|:--|
| Ángulos | 16, cada 22.5°, **girando el arreglo**. El monitor solo se mueve para cambiar de distancia. La sala no es perfectamente simétrica: se anota como limitación |
| Distancias | 1, 1.5, 2, 2.5 y 3 m |
| Repeticiones | **5 frases distintas por posición**, sin mover nada (repetición de medición). La **repetición de colocación** (5 veces) se hace solo en una muestra de posiciones, por ejemplo 4 ángulos × 2 distancias, para estimar el error de colocar |
| Voz por posición | Un subconjunto fijo de frases comunes, con las de personas de prueba y las de entrenamiento por separado |
| Ruido por posición | En **posiciones fijas** (0°, 90°, 180° y 270°) y **relativas a la voz** (separadas 45°, 90° y 180°). Cada posición se graba una vez por tipo de ruido y se combina al mezclar |
| Mezcla digital | Voz y ruido grabados **por separado**. El SNR se define con las señales grabadas **en el arreglo**. Para entrenar: valores intermedios aleatorios entre −10 y 15 dB (decisión del autor, 2026-12-29; antes, −5 y 15 dB). Para evaluar: −5, 0, 5 y 10 dB |
| Simultáneo (D6, D8) | Los dos monitores a la vez en unas 10–20 combinaciones. El SNR se estima con el sonómetro: primero ruido solo y luego ruido con voz |
| Arreglo lineal (Obj. 7) | Solo el subconjunto de evaluación, en la **misma sesión y sala** que el bioinspirado |

**Tiempo estimado:** unas 4 h por geometría para la voz (2–3 min por ángulo), más el ruido y la muestra de repetición de colocación.

## 7. Decisiones del autor

| Fecha | Decisión |
|:--|:--|
| 2026-11-08 | Grabar la fuente con un micrófono de mejor calidad y re-grabar con monitores para controlar distancias y señal. El arreglo lineal se graba solo para la evaluación |
| 2026-11-15 | Partición híbrida. Procesamiento mínimo de la voz. Trabajo a 16 kHz |
| 2026-11-21 | Solo español de México. Cubículo como lugar principal y auto con motor apagado como alterno, sin limpiador de ruido. Equipo de §2. Sesión de 15–30 min con lectura y habla libre en estilos indicados explícitamente. Niños con sesión corta (trabajo a futuro si no se consiguen). Mismas frases para todos (publicadas y propias). Pausas etiquetadas en tres clases. Todas las categorías de ruido, grabadas en el lugar con el AT2020 y con el arreglo, y complementadas con bases públicas. Niveles medidos y documentados. Rejilla cada 22.5° con base giratoria y 5 distancias. Ruido en posiciones fijas y relativas. SNR intermedios para entrenar. Mezcla digital más un subconjunto simultáneo |
| 2026-11-22 | 6 listas *Sharvard* adaptadas por sesión: 15, 33 y 3 fijas, más 3 aleatorias balanceadas, en orden mezclado. Adaptaciones mínimas con sonidos parecidos. Calibración con una lista propia y avance automático a ritmo × 1.25, con 2 s entre frases y 5 s entre listas. Sin repetir frases (los errores se conservan). Pausa y marca controladas solo por el conductor. Habla libre: imágenes de Pexels al azar balanceado durante 3 min (el conductor pasa a la siguiente), estilos guiados y dentro de la plática, plática de 5 min al final, e indicaciones en pantalla y pregrabadas por audífonos para no grabar la voz del conductor |
| 2026-11-22 | Indicaciones y preguntas solo en pantalla, sin audios ni audífonos; en la plática la consigna pide imaginar que se platica con el responsable. Lectura continua con la versión de Coloma de «El viento norte y el sol»; las secuencias cubren los números. Sin frases propias: con *Sharvard* basta. Grabaciones solo locales (`Descargas/BD_VOZ/`, fuera de OneDrive) con copia en un disco duro externo |
| 2026-11-24 | Instrucciones en pantalla concisas y explícitas (qué y cómo), en azul; en negro solo lo que se lee en voz alta. Espectro del ruido como complemento del sonómetro, en dBFS. Se quitan el susurro y la voz baja: no son viables porque el lugar no se insonoriza lo suficiente. Quedan voz normal y fuerte, y la plática pasa a 7.5 min |
| 2026-11-25 | Habla libre más corta, porque hablar tanto tiempo cansa: 2 min de imágenes (1 normal y 1 fuerte) y 3 min de preguntas (1:30 y 1:30), en lugar de imágenes, voz fuerte y plática. La voz se indica explícitamente. Números y días, en las dos voces. Siempre normal y luego fuerte, con una pantalla de espera antes de cada cambio. Sin teclas F y N, y un solo banco balanceado de preguntas. Instrucciones más grandes, en otra letra y en un recuadro con título, y seña con la mano al terminar de leerlas |
| 2026-11-27 | Sesión de niños automática para menores de 13 años: imágenes y preguntas que dice el conductor, todo con voz normal, sin frases ni voz fuerte. Sin edad mínima, a criterio de los padres. Pantallas de inicio solo con la voz normal. Sin barra de tiempo desde las secuencias; barra de lectura antes de cada pregunta y de cada secuencia, que luego dice «¡Empieza ahora!». Recuadros en rojo cuando se pide voz fuerte. Tecla H para marcar cuándo habla el conductor. Excepción a «sin la voz del conductor» (2026-11-22): en la sesión de niños, el conductor dice las preguntas en voz alta |
| 2026-11-30 | El tiempo de las preguntas (1 min 30 s en cada voz) es un mínimo: al cubrirlo no se corta la respuesta en curso; un punto verde arriba a la izquierda lo indica y el conductor termina con Espacio. Las imágenes siguen con tiempo fijo |
| 2026-12-13 | Revisión posterior de cada sesión con una herramienta tipo `patainador.py` para audio: cortar, clasificar y ordenar lo que sirve, y reservar los tramos muy contaminados como pruebas de robustez (§4.4). Mientras tanto, el avance se reporta con la duración de tramo sin revisar |
| 2026-12-17 | Revisión repartida: sesiones impares para Arturo y pares para Atenea, con segunda revisión (visto bueno, con edición) de la otra persona. Tres niveles de marca si es posible (tramos, eventos de ruido y tres clases finas), y si no, al menos las tres clases, siempre a mano. Herramienta en PyQt con pyqtgraph |
| 2026-12-17 | Pasa-altas Butterworth de 2.º orden, causal, después de remuestrear a 16 kHz; el corte se elige con la F0 medida, y la herramienta avisa cuando la voz baja cerca del corte y permite quitar el filtro para comparar. Escucha a 16 kHz filtrada, con interruptor a la original de 48 kHz; la normalización se prueba con interruptor antes de elegirla. Ruidos con las categorías de la base (§5). Estados de tramo: válido, contaminado (robustez) y descartado. Revisiones en el repo, un archivo por sesión; el audio nunca entra al repo |
| 2026-12-18 | Corte del pasa-altas elegible en la herramienta con una barra de 60 a 100 Hz (pasos de 5 Hz) o con el teclado; el valor elegido se conserva. Criterio de las tres clases según Campione y Véronis (2002): pausas de 200 ms a 1 s, silencio largo de más de 1 s, y lo menor de 200 ms queda como habla. La risa cuenta como habla, pero se marca aparte para probar si conviene conservarla; la respiración se marca cuando se escuche. Los códigos cruzados de P02–P04 en `sesion.json` se dejan como nota, porque nada los usa |
| 2026-12-18 | La primera revisión de todas las sesiones la hace Arturo, y Atenea da el visto bueno al regresar, porque no tiene copia de la base (reemplaza el reparto par/impar). El nivel C cubre todo el audio y suma la clase «habla de otra persona». Normalización por sesión, por nivel de voz. Formato de la revisión: `estado.json` y un CSV por nivel, con autor y fecha por fila y la intensidad medida de los eventos. Se aprueban los detectores |
| 2026-12-18 | Nivel C: la herramienta asigna pausa y silencio largo por la duración del hueco; la risa y la respiración van como marca; el habla simultánea cuenta como del sujeto, con la otra voz como evento de hablante competidor; los tramos del conductor se cargan como habla de otra persona. Se aprueba la especificación de la herramienta (§4.9) |
| 2026-12-18 | Tras probar la herramienta: seguimiento continuo con el cursor fijo y un interruptor a «por páginas»; validación humana de cada aviso (correcto, o no es así con un menú para decir qué es), sin exigir veredicto a los avisos de la bienvenida y de la plática final; botones y menú del clic derecho para todas las acciones; Inicio regresa al tiempo 0 (el regreso al tramo lo hacen las flechas) |
| 2026-12-22 | El disco externo `ADR_DD` es el lugar principal de las grabaciones y Descargas, su respaldo completo; si el disco no está, se graba en Descargas y se sincroniza después (`Avances/rutas_datos.py`). Las grabaciones propias, siempre en WAV o FLAC. Todo queda dentro de `Datos/` (`BD_VOZ/`, `publicas/` con una carpeta por base, `indices/`), y el estado local del revisor, en `Descargas/Datos/local/`. Índice de las bases en un CSV por base, con `id` corto y estable y el nombre original aparte; sin descartar archivos; la base propia entra por tramo de `frases.csv`, sin las etiquetas del revisor (§4.10). El mismo día, el autor invierte los papeles: C: de cada máquina es el lugar principal, con todo, también las bases públicas (unos 82 GB), y el disco es el respaldo; la sincronización muestra las diferencias y pregunta antes de copiar |
| 2026-12-23 | La revisión pasa a ser una validación de pedazos cortados de forma automática (`cortes.py`, §4.11), en lugar de los niveles A, B y C a mano: basta con saber que un pedazo es voz entendible o ruido. Parámetros del corte: 6 dB sobre el piso y 40 dB bajo el máximo, silencio de más de 1 s (Campione y Véronis), margen de 0.2 s, mínimo de 0.5 s y máximo de 15 s. El umbral de voz activa de los detectores pasa de 10 a 6 dB. El revisor reproducirá solo el pedazo, con visto bueno y paso al siguiente. El índice `propia` pasa a una fila por pedazo |
| 2026-12-26 | El Obj. 3 queda en pausa con ~57 % (habla y ruido grabados), sin redefinirlo, para avanzar los Obj. 4 y 5 en las siguientes ~3 semanas; se retoma después. Lo calculado con la base incompleta se puede presentar como avance provisional ([`CONTEXTO.md` §3.2](../CONTEXTO.md#32-dependencias)) |
| 2026-12-29 | SNR de entrenamiento de las mezclas, de −10 a 15 dB (§6), más amplio que el de evaluación, de −5 a 10 dB: margen por el error al estimar la SNR, voz muy enterrada y el caso de un lugar tranquilo ([`obj4` §4.6](obj4_clasificador.md#46-métricas-del-clasificador)) |

## 8. Pendientes antes de grabar

- [x] ~~**Susurro y voz baja:** decidir si se conservan~~: se quitan (2026-11-24).
- [ ] **Frases comunes:**
  - ~~conseguir el corpus *Sharvard* y su licencia~~: el autor encontró el PDF con las frases (2026-11-21). El dataset está en Edinburgh DataShare con licencia **Creative Commons Attribution 4.0 International**: se puede usar y adaptar citando el artículo y el dataset;
  - elegir listas completas (no frases sueltas, para conservar el balance de cada lista) y anotar cada cambio de vocabulario (original → adaptada);
  - ~~adaptar el vocabulario~~: hecho el 2026-11-22. Son 51 frases en 37 listas, con cambios mínimos y sonidos parecidos (por ejemplo coger → tomar, euro → peso, jersey → suéter, cubo → cubeta). `Lists_SHARVARD.txt` (con las propuestas del autor) se conserva sin cambios;
  - ~~elegir las 3 listas fijas~~: 15, 33 y 3, las de mayor densidad de /s/, /f/, /x/ y /tʃ/, con al menos 3 de cada uno de los últimos tres;
  - ~~especificar el programa de presentación~~: hecho (§4.5);
  - ~~redactar las frases propias~~: descartado (2026-11-22); con *Sharvard* basta.
- [x] **Imágenes para describir:** ~~elegirlas~~: conjunto de Pexels en `Avances/obj3_base_de_datos/image/` (2026-11-22). ~~Llenar la URL y el fotógrafo en `fuentes_imagenes.csv`~~ (hecho por el autor, 2026-11-22). ~~Quedarse con escenas parejas~~: el autor aprobó el conjunto (2026-11-22).
- [x] **Preguntas:** ~~completar el banco~~: 30 en `preguntas.txt` (2026-11-22), aprobadas por el autor. ~~Grabar sus audios~~: descartado (2026-11-22), solo se muestran en pantalla.
- [x] ~~**Audífonos cerrados**~~: innecesarios sin audios (2026-11-22).
- [x] **Lectura continua y secuencias** (bloques d y e de §4.1): en el programa (2026-11-22).
- [ ] **Consentimiento:** formato (adultos y menores) hecho por el autor (2026-11-22), en `Referencias/` (local, no versionado). En revisión con los asesores: 2 ya dieron el visto bueno y falta 1 (2026-11-25). Versión del 2026-11-26: ya sin voz baja ni susurros y con 20 min (adultos y adolescentes) y 10 min (niños).
- [ ] **Guion de sesión** escrito, idéntico para los dos conductores: versión del autor en `Referencias/Guion.pdf` (2026-11-26, local, no versionado), en revisión. El boceto de Claude (2026-11-22) le sirvió de base y se eliminó el 2026-11-26.
- [ ] **Dispositivo listo en la Pi** para grabar el ruido de dominio (§5) y la re-grabación (§6): prueba del aplauso (`CONTEXTO.md` R8) y medición de recursos de la Pi (`Avances/Documentation.md` §13), a la par de la adquisición de voz (2026-11-30).
- [ ] **Prueba piloto completa** con P00 en el cubículo, con el equipo y la duración reales, antes del primer participante.
- [ ] **Metadatos:** definir el formato y la convención de nombres de archivo.
- [ ] **Etiquetado y revisión:** herramienta de revisión de audio tipo `patainador.py` (decidida el 2026-12-13, §4.4), que corte, clasifique y ordene los tramos y aparte los contaminados como pruebas de robustez. Especificación completa (2026-12-18, §4.4), salvo el corte definitivo y el nivel objetivo de la normalización (§4.4, «Pendiente»). Desde el 2026-12-23 la revisión es una validación de pedazos: `cortes.py` (§4.11) cortó las 28 sesiones y la herramienta (§4.9) ya valida pedazos; falta validar las sesiones.
- [ ] **Cubículo:** medirlo y estimar su reverberación. Fijar el umbral de ruido de fondo para aceptar una grabación: el autor propone **≤ 35 dB(A)** (2026-11-22), por confirmar en la prueba piloto.
- [ ] **Base giratoria:** construirla con marcas cada 22.5°.
- [ ] **Reproducción en el cubículo:** fijar los niveles de calibración (voz a 1 m y ruidos).
- [ ] **Evaluación:** definir el subconjunto de frases y de ruidos.
- [x] ~~**Edad mínima** de los niños~~: sin mínimo (2026-11-27).

## 9. Referencias por verificar

- V. Aubanel, M. L. García Lecumberri y M. Cooke, "The Sharvard Corpus: A phonemically-balanced Spanish sentence resource for audiology", *International Journal of Audiology*, vol. 53, núm. 9, pp. 633–638, 2014. Licencia del dataset: CC BY 4.0 (verificada por el autor). **Falta verificar la cita contra el artículo y agregar la cita del dataset (Edinburgh DataShare).** Las grabaciones también pueden entrar al bloque de bases públicas (D7)
- "El viento norte y el sol": texto de ejemplo de la Asociación Fonética Internacional. Se usa la versión de Coloma, con mejor distribución fonética (elección del autor, 2026-11-22): G. Coloma, "Una versión alternativa de 'El viento norte y el sol' en español", *Revista de Investigación Lingüística*, núm. 18, pp. 191–212, 2015. Universidad de Murcia, ISSN 1139-1146. Sin DOI; https://revistas.um.es/ril/article/view/248061. El texto de `textos_prueba/` es el de Coloma tal cual, incluido "obligarlo al transeúnte" (verificado por el autor). Nota: la página de la revista lo fecha el 15-01-2016, pero el número es de 2015.
- Bases de ruido: MUSAN, DEMAND, ESC-50, WHAM! **Verificar las licencias.**
- E. Campione y J. Véronis, "A Large-Scale Multilingual Study of Silent Pause Duration", en *Speech Prosody 2002*, Aix-en-Provence, 2002. Leído por Claude el 2026-12-17 (PDF en sprosig.org); **faltan las páginas (199–202 según índices secundarios) y verificar los datos del congreso.** Analiza unas 6000 pausas en 5.5 h de habla leída (cinco idiomas, español incluido) y espontánea (francés). Propone pausas breves (< 200 ms), medias (200–1000 ms) y largas (> 1000 ms); las largas solo aparecen en el habla espontánea. Advierte que las pausas de menos de 200 ms son muy difíciles de distinguir del silencio de las oclusivas y que los umbrales sesgan las comparaciones de duración de pausas. Insumo para el criterio de las tres clases finas (§4.4).

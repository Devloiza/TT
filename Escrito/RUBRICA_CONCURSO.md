# Rúbrica del concurso al mejor trabajo escrito

Concurso del IPN al **mejor trabajo escrito para titulación de nivel superior 2026**, área de Ingeniería y Ciencias Físico Matemáticas. Original: `Referencias/rubrica-icfm-2026.pdf` (local, no versionado). Esta es su transcripción, para que el agente `evaluador` no tenga que leer el PDF en cada revisión.

Hay hasta cinco evaluadores. Cada uno califica cada aspecto, y el resultado de cada aspecto es el promedio. **Total: 167 puntos.**

## Aspectos y criterios

| # | Aspecto | Criterio de evaluación (textual) | Puntos |
|:--|:--|:--|:--|
| 1 | Título | Expresa de manera clara y concreta el contenido del trabajo, estudio o investigación. | 0–5 |
| 2 | Índice temático | Muestra jerárquicamente los capítulos y subcapítulos que estructuran el trabajo, estudio o investigación (acorde con esta rúbrica, del punto 4 al punto 12). Incluye índice de figuras, tablas, apéndice y/o anexos. | 0–5 |
| 3a | Redacción: claridad en el escrito | Libre de errores gramaticales y ortográficos, redactando en tercera persona. | 0–15 |
| 3b | Redacción: sustento de la información | El trabajo está sustentado, donde corresponda, por citas a información que den soporte y crédito correspondiente a lo que plantea el texto, tablas, figuras y gráficas, cuando no sean de autoría propia. | 0–15 |
| 4 | Introducción | Sintetiza el contenido del documento, las razones que dieron origen al trabajo, el problema a resolver, su importancia, área de interés, el contexto científico o tecnológico en el que se desarrolló, las preguntas de investigación que se pretende contestar, el por qué se eligió la metodología, el marco teórico en que se contextúa el trabajo, las expectativas y los propósitos a alcanzar. | 0–10 |
| 5 | Justificación | Describe el impacto del trabajo y su importancia como aportación científica, tecnológica, sustentable y/o social. | 0–10 |
| 6 | Objetivos | Formula de manera clara y precisa la finalidad del trabajo, en relación con el título del documento, los resultados esperados en relación con las preguntas del trabajo escrito de titulación y las metas pretendidas. | 0–10 |
| 7 | Marco teórico o generalidades | Destaca la delimitación teórica que da sustento al trabajo, lo que justifica la postura conceptual respecto al objeto de estudio, el lenguaje y simbología apropiados. El lenguaje y la simbología de elementos a trabajar deben estar siempre encuadrados en el marco específico para la materia o área en la que se desarrolló el trabajo, así como la construcción correcta de los conceptos que darán soporte al trabajo. | 0–10 |
| 8 | Metodología | Describe en etapas la estrategia elegida para llevar a cabo el trabajo: el planteamiento del problema a resolver; recolección de datos experimentales en el laboratorio, taller, simulación computacional, modelado matemático y reportes de investigación relacionados con el problema; métodos y técnicas utilizadas: diseños experimentales, instrumentación, algoritmos, programas computacionales, modelado y simulación matemático, prototipos tecnológicos, métodos matemáticos, postulados heurísticos, estructuras lógicas y tecnologías computacionales. *(El párrafo sobre Memorias de Experiencia Profesional no aplica a esta modalidad.)* | 0–25 |
| 9 | Exhibición, análisis e interpretación de los resultados | Exhibe los resultados: prototipos tecnológicos, sistemas computacionales, demostraciones matemáticas, pronósticos y descripciones del objeto de estudio, procesos tecnológicos, experimentales y productos finales. Comenta e interpreta los resultados en relación al objetivo propuesto. | 0–25 |
| 10 | Conclusiones | Hace inferencias o deducciones finales relacionados con los resultados y las expectativas originales y hace recomendaciones pertinentes, conclusiones experimentales relacionadas con los objetivos originales. | 0–15 |
| 11 | Apéndice y/o anexo | Proporciona información complementaria: referencias teóricas, demostraciones matemáticas, tablas, fórmulas, programas computacionales, estudios, reportes, normas y/o manuales. | 0–2 |
| 12a | Referencias: correspondencia y actualidad | El listado de las referencias bibliográficas corresponde en su totalidad a fuentes de información utilizadas en el texto. Además incluye referencias actuales. | 0–10 |
| 12b | Referencias: un solo método | El listado de las referencias bibliográficas y las citas se presentan de acuerdo con un solo método para citas y/o referencias, p. ej. IEEE, ISO 690, Harvard, APA, Chicago, etc. | 0–10 |

Dónde pesa más: Metodología y Resultados valen 50 de 167 puntos (30 %); Redacción, 30 (18 %). Apéndices valen 2.

## Dónde está cada aspecto en la tesina

La tesina sigue la estructura del **Anexo 3** de la Academia de Ingeniería Biónica ("Rubros del escrito de Trabajo Terminal", en `Referencias/`), que coincide con los puntos 4 a 12 de esta rúbrica (decisión del autor, 2026-12-16; `PLANTILLA.md`, P32).

| # | Archivo(s) en `Escrito/tesina/` |
|:--|:--|
| 1 | `Principal.tex` (`\title`) |
| 2 | `Principal.toc`, `.lof` y `.lot` (se regeneran al compilar) y la estructura de `\chapter`/`\section` |
| 3a, 3b | Todo el documento |
| 4 | `preliminares/introduccion.tex` (capítulo 1: texto introductorio y planteamiento del problema, estado del arte); `preliminares/resumen.tex`, `abstract.tex` e `hipotesis.tex` como síntesis. Las preguntas de investigación no tienen sección propia en el Anexo 3: dónde van lo decide el autor |
| 5 | `preliminares/introduccion.tex`, sección Justificación |
| 6 | `preliminares/introduccion.tex`, sección Objetivos |
| 7 | `capitulos/marcoreferencia.tex` (capítulo 2, Marco teórico) y `preliminares/nomenclatura.tex`, `glosario.tex` (lenguaje y simbología) |
| 8 | `capitulos/metodologia.tex` (capítulo 3) |
| 9 | `capitulos/resultados.tex` (capítulo 4) |
| 10 | `capitulos/conclusiones.tex` y `recomendaciones.tex` (capítulos 5 y 6) |
| 11 | `apendices/` |
| 12a, 12b | `XBiblioteca.bib` y los `\cite` de todo el documento. Estilo: IEEE en español (el Anexo 3 pide IEEE), con `biblatex` y estilo `ieee`, en `configuracion/upiitatesis.sty` ([P33](PLANTILLA.md#4-registro-de-problemas)) |

## Historial de evaluaciones

Una fila por cada evaluación del agente `evaluador`, para ver el avance. La puntuación es la estimación del agente, no la de un jurado.

| Fecha | Alcance | Commit | Puntos estimados | Notas |
|:--|:--|:--|:--|:--|
| 2026-12-16 | Barrido sin alcance fijo (a fondo: título, resumen, índice, bibliografía) | `cf41978` + cambios sin commit (P32) | 9/167 (rango 6–15) | Primera evaluación tras adoptar el Anexo 3. Solo el título y el resumen son propios. Prioridades: matriz objetivo → pregunta → resultado → conclusión, lugar de las preguntas de investigación, bibliografía real con convenciones IEEE, resumen sin siglas (Anexo 3) |

## Pendientes de la última evaluación (2026-12-16)

**Corregible ya:**
- Resumen (`preliminares/resumen.tex`): sin siglas (el Anexo 3 lo exige), cursivas en *beamforming* y *slit sensilla*, "Palabras clave" en minúscula. Falta mencionar la base de datos y la clasificación habla/ruido, nombrar las *slit sensilla* en el texto y decir "no lineal" (`CONTEXTO.md` §2.5, D1 y D4). Al final, reescribirlo en pasado y con resultados.
- Texto de ejemplo visible en el PDF: dedicatoria, *keywords* del abstract, apéndices en alemán, nomenclatura de otras tesis. La cita de prueba `\cite{AR17}` y las entradas de ejemplo del `.bib` se quitaron el 2026-12-16 (P33).
- Hipótesis: copiar la del protocolo (`CONTEXTO.md` §2.1).

**Para planear antes de escribir:**
1. Matriz de trazabilidad, fuera de la tesina: objetivo → pregunta de investigación → sección de Metodología → figura o tabla de resultado → criterio de `CONTEXTO.md` §2.4 → conclusión. Protege los 50 puntos de Metodología y Resultados. Incluir cómo se mostrará la localización (Obj. 5), porque el título la promete.
2. Bibliografía real en Zotero, verificada, con la mayoría del estado del arte de 2022 en adelante.
3. Un solo formato de crédito en las leyendas ("Tomada de [n]", "Adaptada de [n]", "Elaboración propia").
4. Metodología por etapas y Resultados por objetivo dentro de las secciones del Anexo 3, para que el índice los muestre.

**Decisiones del autor:**
1. Dónde van las preguntas de investigación: sección propia en el capítulo 1, último párrafo de 1.1 Planteamiento del problema, o al inicio de la Hipótesis.
2. Estilo IEEE en español (ver `PLANTILLA.md` §5).
3. Diferencias con el Anexo 3 pendientes de P32: numeración romana desde la carátula, "Capítulo 7 Bibliografía", abreviaturas y simbología por separado.
4. Conservar o quitar el índice alfabético (no lo piden ni el Anexo 3 ni la rúbrica).
5. Evidencia del desempeño de la localización: si se adopta, registrarla en `CONTEXTO.md` como evidencia del Obj. 5, no como criterio nuevo.

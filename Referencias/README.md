# Referencias

Artículos y documentos importantes del proyecto. **Los PDF se quedan locales** (no se versionan, por derechos de autor, tamaño o porque son formatos de trabajo). En git solo está este índice. Si clonas el repositorio, consigue los PDF desde el DOI o el enlace de cada fila.

`PROTOCOLO_TT.pdf` está en la raíz del repositorio y tampoco se versiona.

| Archivo | Referencia | Para qué sirve en el TT | Dónde se usa |
|:--|:--|:--|:--|
| `GTCRN-A-Speech-Enhancement-Model-Requiring-Ultralow-Computational-Resources.pdf` | X. Rong, T. Sun, X. Zhang, Y. Hu, C. Zhu y J. Lu, "GTCRN: A Speech Enhancement Model Requiring Ultralow Computational Resources", en *ICASSP 2024*, pp. 971–975, doi: 10.1109/ICASSP48485.2024.10448310 | Arquitectura propuesta para el clasificador del Obj. 4 y posible post-filtro (extensión). Referencia de metodología para la base: SNR de −5 a 15 dB, referencia con 100 ms de reflexiones tempranas, 16 kHz. Sus resultados muestran el techo de STOI (riesgo R9) | [`CONTEXTO.md`](../CONTEXTO.md) §3.4 (Obj. 4), §4.2 y §5 (R9, R11) |
| `CONSENTIMIENTO INFORMADO PARA LA GRABACIÓN Y USO DE MUESTRAS DE VOZ.pdf` | Formato de consentimiento informado del autor (adultos y menores) | Consentimiento de las sesiones de voz del Obj. 3: actividades, datos que se guardan, uso, publicación opcional y retiro. En revisión con los asesores | [`Metodologia/obj3_base_de_datos.md`](../Metodologia/obj3_base_de_datos.md) §3.2 y §8 |
| `Guion.pdf` | Guion de sesión del conductor, del autor (2026-11-26) | Pasos de cada sesión de voz del Obj. 3, iguales para los dos conductores: preparación, consentimiento, bloques y cierre | [`Metodologia/obj3_base_de_datos.md`](../Metodologia/obj3_base_de_datos.md) §8 |
| `rubrica-icfm-2026.pdf` | IPN, Secretaría Académica, Dirección de Educación Superior: *Formato de evaluación del mejor trabajo escrito para titulación de nivel superior 2026*, área de Ingeniería y Ciencias Físico Matemáticas | Rúbrica del concurso al mejor trabajo escrito (167 puntos); transcrita para el agente `evaluador` | [`Escrito/RUBRICA_CONCURSO.md`](../Escrito/RUBRICA_CONCURSO.md) |
| `ANEXO 3 -ESCRITO.doc` | Academia de Ingeniería Biónica, UPIITA-IPN: *Rubros del escrito de Trabajo Terminal* (formato oficial, entregado por la profesora el 2026-12-16) | Estructura de la tesina: preliminares, capítulos 1 a 7 y anexos; bibliografía en IEEE | [`Escrito/PLANTILLA.md`](../Escrito/PLANTILLA.md), P32; [`Escrito/RUBRICA_CONCURSO.md`](../Escrito/RUBRICA_CONCURSO.md) |
| `ANEXO 1.doc`, `ANEXO 2.doc` | Academia de Ingeniería Biónica: modelos de portada (Anexo 1) y carátula con sinodales (Anexo 2) | Datos de la portada y del acta | [`Escrito/PLANTILLA.md`](../Escrito/PLANTILLA.md) §2 |
| `EJEMPLO-ESCRITO-TT-2024.docx` | Ejemplo de escrito de TT en Word, de la academia | Solo consulta: los autores prefirieron conservar el aspecto de la plantilla UPIITA | — |

Al agregar un artículo: guarda el PDF aquí, añade una fila con la cita completa y verifica el DOI contra el propio PDF.

# Mapa de la plantilla UPIITA (`tesina/`)

Qué hace cada archivo y cada sección de la plantilla oficial (UpiiTeXis 2023), y el **registro de problemas** con su estado. Sirve para decidir con información qué se corrige, qué se conserva y qué se elimina.

**Regla** (decisión del autor, 2026-10-27):
- **Contenido sí:** todo el texto normal se modifica.
- **Forma no:** no se tocan los estilos ni los datos de la universidad.
- **Estructura:** los títulos y el orden de capítulos y preliminares siguen el **Anexo 3** de la Academia de Ingeniería Biónica ("Rubros del escrito de Trabajo Terminal", en `Referencias/`), que coincide con los puntos 4 a 12 de la rúbrica del concurso ([`RUBRICA_CONCURSO.md`](RUBRICA_CONCURSO.md)). Decisión del autor, 2026-12-16 ([P32](#4-registro-de-problemas)); antes no se tocaban los títulos preestablecidos.
- **Nada se borra sin preguntar.** Lo dudoso se marca con `\duda{...}` o con `% [DUDA]` (ver [`CODIGOS_REVISION.md`](CODIGOS_REVISION.md)).

> Los números de línea son del **2026-10-28**, revisados el **2026-12-16** (P32 y P33), y se recorren cuando un archivo cambia. Si no coinciden, busca el nombre del comando.

---

## 1. Cómo se arma el documento

```
Principal.tex ──► upiita.cls                       (clase: tamaño de página, capítulos, secciones, índices, pies de página)
       │      ──► configuracion/upiitatesis.sty    (paquetes, portada, acta, nombres, nomenclatura, bibliografía)
       │      ──► ../revision.sty                  (marcas de revisión; agregado, no es de la plantilla)
       └──► preliminares/*.tex, capitulos/*.tex, apendices/*.tex   (contenido)

Compilación (LaTeX Workshop → latexmk):
  pdflatex ──► biber (XBiblioteca.bib, P33) ──► makeindex (índice alfabético)
           ──► makeindex -s nomencl.ist (nomenclatura; regla en latexmkrc) ──► pdflatex
```

## 2. Orden del documento

Lo que aparece en el PDF, en orden, y de dónde sale.

| Parte del PDF | Comando (`Principal.tex`) | Lo define | Contenido en | ¿Se modifica? |
|:--|:--|:--|:--|:--|
| Portada | `\portada` ([117](tesina/Principal.tex#L117)) | `upiitatesis.sty` | Datos de [`Principal.tex:77-109`](tesina/Principal.tex#L77-L109) | Solo los datos (título, alumnos, asesores, fecha) |
| Acta de firmas | `\acta` ([118](tesina/Principal.tex#L118)) | `upiitatesis.sty` | Mismos datos + jurado | Solo los datos |
| Agradecimientos | `\agradecimientos` ([122](tesina/Principal.tex#L122)) | `upiitatesis.sty` | [`preliminares/agradecimientos.tex`](tesina/preliminares/agradecimientos.tex) | Texto sí (Anexo 3: primero se agradece al IPN) |
| Dedicatoria | `\dedicatoria` ([123](tesina/Principal.tex#L123)) | `upiitatesis.sty` | [`preliminares/dedicatoria.tex`](tesina/preliminares/dedicatoria.tex) | Texto sí (opcional en el Anexo 3) |
| Contenido (índice general) | `\tabladecontenido` ([124](tesina/Principal.tex#L124)) | `upiitatesis.sty` | Automático | No |
| Índice de figuras y de tablas | `\listadefiguras`, `\listadetablas` ([125-126](tesina/Principal.tex#L125-L126)) | `upiitatesis.sty` | Automático | No |
| Nomenclatura (abreviaturas y simbología) | `\include` ([128](tesina/Principal.tex#L128)) | `upiitatesis.sty` (`\nomenclatura`) | [`preliminares/nomenclatura.tex`](tesina/preliminares/nomenclatura.tex) | Entradas sí |
| Glosario | `\include` ([136](tesina/Principal.tex#L136)) | — | [`preliminares/glosario.tex`](tesina/preliminares/glosario.tex) | Texto sí. **Agregado** (P32) |
| Resumen / Abstract | `\include` ([137-138](tesina/Principal.tex#L137-L138)) | — | [`preliminares/resumen.tex`](tesina/preliminares/resumen.tex), [`abstract.tex`](tesina/preliminares/abstract.tex) | Texto sí, con palabras clave y *keywords* |
| Hipótesis | `\include` ([139](tesina/Principal.tex#L139)) | — | [`preliminares/hipotesis.tex`](tesina/preliminares/hipotesis.tex) | Texto sí. **Agregado** (P32) |
| Cap. 1 Introducción (inicia numeración arábiga) | `\mainmatter` + `\media` + `\include` ([143-145](tesina/Principal.tex#L143-L145)) | `upiita.cls` | [`preliminares/introduccion.tex`](tesina/preliminares/introduccion.tex) | Texto sí. Ya no usa `\Introduccion`, que la dejaba sin numerar (P32) |
| Cap. 2 Marco teórico | `\MarcodeReferencia` ([147](tesina/Principal.tex#L147)) | `upiitatesis.sty` (activa numeración de secciones) | [`capitulos/marcoreferencia.tex`](tesina/capitulos/marcoreferencia.tex) | Texto sí. El archivo conserva su nombre porque lo carga la macro |
| Cap. 3 Metodología | `\include` ([150](tesina/Principal.tex#L150)) | — | [`capitulos/metodologia.tex`](tesina/capitulos/metodologia.tex) | Texto sí |
| Cap. 4 Análisis e interpretación de resultados | `\include` ([152](tesina/Principal.tex#L152)) | — | [`capitulos/resultados.tex`](tesina/capitulos/resultados.tex) | Texto sí |
| Cap. 5 Conclusiones | `\include` ([156](tesina/Principal.tex#L156)) | — | [`capitulos/conclusiones.tex`](tesina/capitulos/conclusiones.tex) | Texto sí. Ahora numerado (P32) |
| Cap. 6 Recomendaciones y sugerencias | `\include` ([158](tesina/Principal.tex#L158)) | — | [`capitulos/recomendaciones.tex`](tesina/capitulos/recomendaciones.tex) | Texto sí. **Agregado** (P32) |
| Referencias | `\referencias` ([164](tesina/Principal.tex#L164)) | `upiitatesis.sty` (`biblatex`, IEEE en español, [P33](#4-registro-de-problemas)) | [`XBiblioteca.bib`](tesina/XBiblioteca.bib) | Entradas sí |
| Apéndices (A, B, C…) | `\part` + `\appendix` + `\include` ([168-172](tesina/Principal.tex#L168-L172)) | `upiita.cls` | [`apendices/apendice*.tex`](tesina/apendices/) | Texto sí |
| Anexos | `\part` + `\anexo` + `\include` ([173-177](tesina/Principal.tex#L173-L177)) | `upiita.cls` | [`apendices/anexo*.tex`](tesina/apendices/) | Texto sí |
| Índice alfabético | `\IndiceAlfabetico` ([181](tesina/Principal.tex#L181)) | `upiitatesis.sty` | Entradas `\index{...}` en el texto | Entradas sí |

---

## 3. Archivo por archivo

### 3.1 `Principal.tex` — documento maestro

| Líneas | Qué hace | ¿Se modifica? |
|:--|:--|:--|
| [1-65](tesina/Principal.tex#L1-L65) | Comentarios (1-64): descripción de archivos, créditos y licencia (LPPL / CC-BY-SA); la 65 es el `\typeout` de los créditos | No: la licencia pide conservar la atribución |
| [66](tesina/Principal.tex#L66) | Carga la clase `upiita` (carta, 11 pt) | No |
| [67](tesina/Principal.tex#L67) | `\pagenumbering{arabic}` antes de cargar `hyperref`, para que el visor de PDF muestre los números impresos. **Agregada** ([P08](#4-registro-de-problemas)) | No |
| [68](tesina/Principal.tex#L68) | Carga `configuracion/upiitatesis.sty` | No |
| [69-70](tesina/Principal.tex#L69-L70) | Versión vectorial de la fuente del texto y de la monoespaciada (`lmr`, `lmtt`). **Agregadas** ([P29](#4-registro-de-problemas)) | No |
| [71-74](tesina/Principal.tex#L71-L74) | Declara la combinación de Montserrat que pide la portada (`sbx`) como la negrita que LaTeX ya usaba: mismo aspecto, sin avisos. **Agregadas** ([P15](#4-registro-de-problemas)) | No |
| [75](tesina/Principal.tex#L75) | Carga las marcas de revisión (`../revision.sty`). **Agregada**; para entregar se cambia a `[final]` | Solo la opción `[final]` |
| [77-84](tesina/Principal.tex#L77-L84) | Datos de portada: título, unidad, materia, academia, grado, mes, año | Sí, excepto `\unidad` (dato de la universidad) |
| [86-87](tesina/Principal.tex#L86-L87) | Presidente del jurado y profesor titular (para el acta) | Sí |
| [95-109](tesina/Principal.tex#L95-L109) | Número de alumnos (1-4) y asesores (1-3), con sus nombres. La portada y el acta se acomodan según el número | Sí |
| [111-182](tesina/Principal.tex#L111-L182) | Cuerpo: el orden de la §2 | Solo qué archivos se incluyen |
| [112](tesina/Principal.tex#L112) | Fuerza números romanos en minúscula para las páginas preliminares | No |

### 3.2 `upiita.cls` — clase (forma: no se modifica)

Derivada de la clase estándar `book` de LaTeX.

| Líneas | Qué hace |
|:--|:--|
| [55-147](tesina/upiita.cls#L55-L147) | Opciones de la clase (carta, 11 pt, doble cara, `openright`, español). La opción `latin1` en realidad activa `utf8` ([P17](#4-registro-de-problemas)) |
| [148-168](tesina/upiita.cls#L148-L168) | Carga `babel`, `inputenc` y `fancyhdr`; espaciado y reglas de colocación de figuras |
| [170-212](tesina/upiita.cls#L170-L212) | Estilos de encabezado de página (`headings`, `myheadings`) |
| [213-228](tesina/upiita.cls#L213-L228) | Contadores y numeración (capítulo, sección…) |
| [229-252](tesina/upiita.cls#L229-L252) | `\frontmatter`: numeración romana, encabezado decorado y **pies de página** (UPIITA / IPN / "Ing. Biónica", [P06](#4-registro-de-problemas)) |
| [253-268](tesina/upiita.cls#L253-L268) | `\inicial`, `\media`, `\mainmatter`, `\backmatter`: cuándo se numeran secciones y cuándo empieza la numeración arábiga |
| [269-322](tesina/upiita.cls#L269-L322) | `\part`: páginas de "Apéndices" y "Anexos" |
| [323-377](tesina/upiita.cls#L323-L377) | `\chapter`: aspecto de los títulos de capítulo |
| [378-398](tesina/upiita.cls#L378-L398) | `\section` a `\subparagraph`: aspecto de los títulos (sans serif) |
| [399-461](tesina/upiita.cls#L399-L461) | Listas, `description`, `verse`, `quote` |
| [462-493](tesina/upiita.cls#L462-L493) | Entorno `titlepage` |
| [494-512](tesina/upiita.cls#L494-L512) | `\appendix` y `\anexo`: reinician la numeración y cambian el nombre ("Apéndice" / "Anexo") |
| [513-563](tesina/upiita.cls#L513-L563) | Figuras, tablas y pies de figura (`caption`) |
| [564-572](tesina/upiita.cls#L564-L572) | Comandos de fuente antiguos (`\bf`, `\it`…) |
| [573-654](tesina/upiita.cls#L573-L654) | Índice general, índice de figuras y de tablas |
| [655-681](tesina/upiita.cls#L655-L681) | Bibliografía (la agrega al índice como "Referencias") |
| [682-702](tesina/upiita.cls#L682-L702) | Índice alfabético (a dos columnas) |
| [703-711](tesina/upiita.cls#L703-L711) | Notas al pie |
| [712-726](tesina/upiita.cls#L712-L726) | Nombres ("Contenido", "Lista de Figures"…) y `\today` en inglés ([P11](#4-registro-de-problemas)) |
| [727-730](tesina/upiita.cls#L727-L730) | Parche: quita la palabra "Parte" en las páginas de `\part` |

### 3.3 `configuracion/upiitatesis.sty` — configuración (forma: no se modifica)

| Líneas | Qué hace |
|:--|:--|
| [10-29](tesina/configuracion/upiitatesis.sty#L10-L29) | Interlineado: queda en 1.5. Define el entorno `singlespace` |
| [30-59](tesina/configuracion/upiitatesis.sty#L30-L59), [76-105](tesina/configuracion/upiitatesis.sty#L76-L105) | Paquetes: fuentes (Montserrat, símbolos), formato, `hyperref` ([P08](#4-registro-de-problemas)), figuras y tablas. Carpeta de imágenes: `imagenes/` |
| [60-75](tesina/configuracion/upiitatesis.sty#L60-L75) | Bibliografía: `biblatex` con estilo `ieee` y `biber`; citas y enlaces de DOI y URL en negro, comillas inglesas, "[En línea]. Disponible en:", "Consultado:" y raya corta en los rangos de páginas; sin ISSN, ISBN ni idioma, DOI y URL cortables en cualquier carácter y páginas sin agrupar cifras; revistas con nombre completo, fechas sin día en artículos, congresos y capítulos, títulos entre comillas en minúscula salvo la primera palabra y textos propios del estilo `ieee` en español ("presentado en"). **Agregadas** ([P33](#4-registro-de-problemas)) |
| [106-144](tesina/configuracion/upiitatesis.sty#L106-L144) | Nombres institucionales (`\Ipn`, `\upiita`) y comandos para los datos de portada (`\alumnoa`, `\asesora`, `\grado`…) |
| [158-172](tesina/configuracion/upiitatesis.sty#L158-L172) | `\LogosVL`: columna de logos IPN/UPIITA con líneas verticales (portada y acta) |
| [173-183](tesina/configuracion/upiitatesis.sty#L173-L183) | Márgenes de la portada ([P10](#4-registro-de-problemas)) |
| [184-212](tesina/configuracion/upiitatesis.sty#L184-L212) | Bloques de firma de alumnos y asesores, según cuántos son |
| [213-262](tesina/configuracion/upiitatesis.sty#L213-L262) | `\portada`: IPN, unidad, "UPIITA", título (mayúsculas y minúsculas), grado, alumnos, asesores y fecha; interlineado 1.3 ([P31](#4-registro-de-problemas)) |
| [263-359](tesina/configuracion/upiitatesis.sty#L263-L359) | `\acta`: hoja con firmas de alumnos, asesores, presidente del jurado y profesor titular |
| [360-390](tesina/configuracion/upiitatesis.sty#L360-L390) | `\dedicatoria` y `\agradecimientos` (con `\newgeometry`, [P10](#4-registro-de-problemas); página fija, [P12](#4-registro-de-problemas)) |
| [391-398](tesina/configuracion/upiitatesis.sty#L391-L398) | Redefine `\cleardoublepage`: las páginas en blanco para empezar capítulo en página impar quedan sin encabezado |
| [399-406](tesina/configuracion/upiitatesis.sty#L399-L406) | Punto como separador decimal, activa el índice alfabético y los encabezados |
| [407-432](tesina/configuracion/upiitatesis.sty#L407-L432) | Entornos tipo teorema en español (`teorema`, `definicion`, `ejemplo`…) |
| [433-441](tesina/configuracion/upiitatesis.sty#L433-L441) | Nombres en español: "Contenido", "Índice de tablas", "Figura" ([P11](#4-registro-de-problemas)) |
| [442-458](tesina/configuracion/upiitatesis.sty#L442-L458) | `\tabladecontenido`, `\listadefiguras`, `\listadetablas`, `\IndiceAlfabetico` (los agregan al índice y a los marcadores del PDF) |
| [459-485](tesina/configuracion/upiitatesis.sty#L459-L485) | Nomenclatura: tres grupos, A = acrónimos, B = símbolos, C = variables físicas con unidades |
| [487-491](tesina/configuracion/upiitatesis.sty#L487-L491) | `\Introduccion` y `\MarcodeReferencia` |
| [493-495](tesina/configuracion/upiitatesis.sty#L493-L495) | `\referencias`: `\printbibliography` (P33), solo las obras citadas ([P03](#4-registro-de-problemas)), archivo `XBiblioteca.bib` ([P04](#4-registro-de-problemas)) |
| [497-513](tesina/configuracion/upiitatesis.sty#L497-L513) | `\cambiamargen`: márgenes del cuerpo del documento ([P10](#4-registro-de-problemas)) |
| [515-577](tesina/configuracion/upiitatesis.sty#L515-L577) | Código comentado (márgenes PDF/papel, cesión de derechos, página en blanco) |

### 3.4 Otros archivos de `configuracion/`

| Archivo | ¿Se usa? | Qué es |
|:--|:--|:--|
| `romanidx.sty` | Sí | Parche para que el índice alfabético funcione en español con páginas en números romanos |

Las copias viejas de paquetes estándar (`etoolbox`, `fncychap`, `makeidx`, `montserrat`, `anyfontsize`, `layouts`, `margenes`), `estilodoc.tex` y `texput.log` se eliminaron el 2026-10-28 ([P22](#4-registro-de-problemas)). LaTeX usaba las de la instalación y el PDF sale idéntico sin ellas. Siguen en el historial de git (commit `eafaa96`).

### 3.5 Contenido

Todo el contenido actual es **de ejemplo**, tomado de otras tesis ([P24](#4-registro-de-problemas)).

| Archivo | Títulos (estructura del Anexo 3, P32) | Contenido actual |
|:--|:--|:--|
| `preliminares/resumen.tex`, `abstract.tex` | Resumen / Abstract | Palabras clave de un robot bípedo |
| `preliminares/dedicatoria.tex` | — | "bla bla bla" |
| `preliminares/agradecimientos.tex` | — | Agradecimiento al CONACYT por una beca de maestría |
| `preliminares/glosario.tex`, `hipotesis.tex` | Glosario; Hipótesis (agregados, [P32](#4-registro-de-problemas)) | Vacío; la hipótesis lleva un `\falta` |
| `preliminares/introduccion.tex` | Cap. 1 Introducción: Planteamiento del problema, Estado del arte, Justificación, Objetivos (general y específicos) | Vacío ([P32](#4-registro-de-problemas)) |
| `preliminares/nomenclatura.tex` | — | Acrónimos y símbolos de otras tesis (residuos, catarinas, "angels") |
| `capitulos/marcoreferencia.tex` | Cap. 2 Marco teórico | Vacío ([P32](#4-registro-de-problemas)) |
| `capitulos/metodologia.tex` (antes `diseconceptual.tex`) | Cap. 3 Metodología: Instrumentos, Procedimientos | Vacío ([P32](#4-registro-de-problemas)) |
| `capitulos/resultados.tex` (antes `discusion.tex`) | Cap. 4 Análisis e interpretación de resultados: Análisis, Interpretación | Vacío ([P32](#4-registro-de-problemas)) |
| `capitulos/conclusiones.tex` | Cap. 5 Conclusiones | "una conclusión" (la cita de prueba `\cite{AR17}` se quitó el 2026-12-16, P33) |
| `capitulos/recomendaciones.tex` | Cap. 6 Recomendaciones y sugerencias para investigaciones futuras (antes sección de conclusiones) | Vacío ([P32](#4-registro-de-problemas)) |
| `apendices/apendice1-3.tex` | Apéndice 1-3 | Texto genérico; títulos y frases en alemán |
| `apendices/anexo1-3.tex` | Anexo 1-3 | Texto genérico sobre hojas de datos ([P20](#4-registro-de-problemas)) |

### 3.6 Bibliografía y recursos

| Ruta | Qué es | Notas |
|:--|:--|:--|
| `XBiblioteca.bib` | Bibliografía (formato BibTeX, lo lee `biber`; estilo IEEE de `biblatex`, P33) | Referencias reales del autor (83 al 2026-12-16), exportadas de Zotero con Better BibLaTeX y "Mantener actualizado": no se edita a mano, se corrige en Zotero ([P33](#4-registro-de-problemas)). Las 40 de ejemplo y el molde de [P01](#4-registro-de-problemas) ya no están |
| `logos/` | Logos IPN y UPIITA de la portada y el acta | Necesarios; se versionan |
| `imagenes/` | Carpeta predeterminada de figuras | `img106.jpg` es de ejemplo |
| `latexmkrc` | Regla para generar la nomenclatura al compilar | **Agregado** el 2026-10-27 ([P05](#4-registro-de-problemas)) |
| `adicionales/` | Manuales de LaTeX en PDF y diccionarios ortográficos (`es.zip`, `es_MX.zip`) | Material de consulta, no se compila ([P23](#4-registro-de-problemas)) |
| `Estructura de -libro.jpg` | Imagen de referencia sobre la estructura del documento | No se compila ([P23](#4-registro-de-problemas)) |

---

## 4. Registro de problemas

Estado: **Pendiente** (sin decidir) · **Resuelto** (con fecha y cómo) · **Se conserva** (decidido no cambiar).

Tipo:
- **Error:** rompe algo o da un resultado incorrecto.
- **Aviso:** funciona, pero da problemas o avisos.
- **Forma:** tocarlo cambiaría estilo o títulos; lo decide el autor.
- **Sobrante:** archivo o código que no se usa.
- **Ejemplo:** contenido de otra tesis que se reemplaza.

| ID | Dónde | Problema | Tipo | Estado |
|:--:|:--|:--|:--:|:--|
| P01 | `XBiblioteca.bib`, molde de libro (desapareció el 2026-12-16 con la exportación de Zotero, P33) | Molde `@BOOK{,` vacío. En el original traía 18 caracteres invisibles `DEL` (`0x7F`), uno por campo: eran los "caracteres inválidos", y ya no están (se eliminaron al guardar el archivo el 2026-10-27). Además, BibTeX lo procesaba como referencia real y salía una referencia [3] vacía | Error | **Resuelto** 2026-10-27: molde desactivado y conservado, con cada línea comentada con `%`. `@comment` se descartó porque rompe el lector de bibliografía de LaTeX Workshop. **Ojo:** en un `.bib`, `%` no es comentario para BibTeX; cualquier `@`, aunque esté en una línea con `%`, inicia una entrada |
| P02 | `XBiblioteca.bib`, entrada `TR02` (borrada el 2026-12-16, P33) | A la entrada `TR02` le falta una coma tras `title`: error de BibTeX | Error | **Resuelto** 2026-10-27 por el autor: agregó la coma |
| P03 | [`upiitatesis.sty:485`](tesina/configuracion/upiitatesis.sty#L495) | `\nocite{*}` mete todas las entradas del `.bib` en las referencias, citadas o no | Error | **Resuelto** 2026-10-27: quitado por decisión del autor; solo se listan las obras citadas con `\cite`. Sin ninguna `\cite`, BibTeX avisa "I found no \citation commands" y las referencias salen vacías. Desde P33 compila `biber`, y el aviso es otro, pero el efecto es el mismo. La cita de prueba del autor (`\cite{AR17}`, desde `116301c`) se quitó el 2026-12-16 (P33) |
| P04 | [`upiitatesis.sty:486`](tesina/configuracion/upiitatesis.sty#L495) | `\bibliography{xbiblioteca}` contra `XBiblioteca.bib`: falla en Linux y Overleaf | Error | **Resuelto** 2026-10-27: el `.sty` ahora dice `\bibliography{XBiblioteca}`. Desde [P33](#4-registro-de-problemas) lo carga `\addbibresource{XBiblioteca.bib}`, con el mismo nombre |
| P05 | Compilación | La nomenclatura no se generaba | Error | **Resuelto** 2026-10-27: `latexmkrc` |
| P06 | [`upiita.cls:252`](tesina/upiita.cls#L252) | "Ing. Mecatrónica" fijo en el pie de página | Forma | **Resuelto** 2026-10-28: el pie dice "Ing. Biónica" (solo cambia el texto; tipografía y posición iguales) |
| P07 | [`upiitatesis.sty:478-479`](tesina/configuracion/upiitatesis.sty#L478-L479) | `S\'MBOLOS`, `F\'SICAS`: salen "SḾBOLOS" y "FŚICAS" | Error | **Resuelto** 2026-10-27: `S\'IMBOLOS` y `F\'ISICAS`; el PDF dice "SÍMBOLOS" y "VARIABLES FÍSICAS" |
| P08 | [`upiitatesis.sty:58`](tesina/configuracion/upiitatesis.sty#L58) | `hyperref` se carga antes de unos diez paquetes; opciones `pdftex` y `pdfstartpage=3`; desactiva la numeración de páginas en el visor de PDF | Aviso | **Resuelto** 2026-10-28: `\pagenumbering{arabic}` en `Principal.tex` (el visor muestra i, ii... y 1, 2...) y sin `pdfstartpage=3` (el PDF abre en la portada). El orden de carga de `hyperref` se conserva |
| P09 | `diseconceptual.tex:14` (hoy `metodologia.tex`) | Título con matemáticas: avisos de `hyperref` en los marcadores del PDF | Aviso | **Resuelto** 2026-12-16: el título desapareció con la estructura del Anexo 3 ([P32](#4-registro-de-problemas)). Si un título lleva matemáticas, usar `\texorpdfstring{$M_1$}{M1}` |
| P10 | `upiitatesis.sty` [174-183](tesina/configuracion/upiitatesis.sty#L174-L183), [363](tesina/configuracion/upiitatesis.sty#L363), [379](tesina/configuracion/upiitatesis.sty#L379) (P32), [497-513](tesina/configuracion/upiitatesis.sty#L497-L513) | Márgenes definidos de tres formas. **Diagnóstico 2026-10-28** (valores reales medidos en el PDF): portada y acta usan `\cambiamargen` (izquierdo 50.7 mm en impares y 25.4 mm en pares, texto de 153.9 mm); desde la dedicatoria hasta el final rige el `\newgeometry` de la dedicatoria, que nunca se revierte (30/30 mm, texto de 155.9 mm). El cuerpo es consistente. **Efecto visible:** el encabezado y el pie miden 170 mm (los 17 cm de la línea 159, tomados al activar `fancyhdr`) y sobresalen 14 mm hacia el margen exterior | Forma | **Se conserva** 2026-10-28, por decisión del autor: forma original de la plantilla |
| P11 | `upiita.cls` [713-714](tesina/upiita.cls#L713-L714), [723-726](tesina/upiita.cls#L723-L726); [`upiitatesis.sty:428`](tesina/configuracion/upiitatesis.sty#L438) | Nombres. **Diagnóstico 2026-10-28:** las listas salen bien ("Contenido", "Índice de figuras", "Índice de tablas"); los nombres en inglés de la clase no se usan. `\today` no se usa en ningún archivo. **Queda:** cada figura se rotula "Imagen 3.1" mientras la lista se titula "Índice de figuras" (línea 416) | Forma | **Resuelto** 2026-10-28: `\figurename` pasa a "Figura" (línea 416); el pie dice "Figura 3.1", verificado con una figura de prueba |
| P12 | [`upiitatesis.sty:376`](tesina/configuracion/upiitatesis.sty#L386) | `\setcounter{page}{7}` fijo en agradecimientos | Aviso | **Se conserva** 2026-10-28, por decisión del autor: no cambia nada visible |
| P13 | `upiitatesis.sty` [46-47](tesina/configuracion/upiitatesis.sty#L46-L47), [95](tesina/configuracion/upiitatesis.sty#L95) | `color` y `xcolor` duplicados; `subfigure` obsoleto | Aviso | **Se conserva** 2026-10-28, por decisión del autor: no cambia nada visible |
| P14 | [`Principal.tex:68`](tesina/Principal.tex#L68) | Carga por ruta (`configuracion/upiitatesis`): aviso de nombre de paquete | Aviso | **Se conserva** 2026-10-28, por decisión del autor: no cambia nada visible |
| P15 | Portada | La negrita de Montserrat (`sbx`) no existe y se sustituye | Aviso | **Resuelto** 2026-10-28: `\bf` + `\fontseries{sb}` pide `sbx` (semibold + negrita), que no existe, y LaTeX usaba la negrita. Se declaró `sbx` como esa misma negrita en `Principal.tex`. Probado: 0 avisos y PDF idéntico en las 56 páginas. Se descartó forzar la semibold porque cambia la forma de portada y acta |
| P16 | [`upiitatesis.sty:373`](tesina/configuracion/upiitatesis.sty#L383) | Errata `\marcadorAgradecimients` | Aviso | **Se conserva** 2026-10-28, por decisión del autor: no cambia nada visible |
| P17 | [`upiita.cls:138-143`](tesina/upiita.cls#L138-L143) | La opción `latin1` activa `utf8` | Aviso | **Se conserva** 2026-10-28, por decisión del autor: no cambia nada visible |
| P18 | `\acta` ([`upiitatesis.sty:264-359`](tesina/configuracion/upiitatesis.sty#L264-L359)) | El acta de firmas mide 59 pt más de lo que cabe (54 pt con 2 alumnos y 3 asesores, los datos reales). No se corta nada: la última línea (jurado) invade el margen inferior y queda más baja que en la portada | Forma | **Se conserva** 2026-10-28, por decisión del autor: no se corta nada. Con los datos reales y los ajustes de P31, el exceso es de 40 pt (menos que los 59 pt originales) y todo queda dentro de la hoja |
| P19 | `diseconceptual.tex:1` (hoy `metodologia.tex`), `disedetallado.tex:1` (eliminado en P32) | Declaraban `% !TeX encoding = ISO-8859-1`, pero son UTF-8: TeXstudio y TeXworks los abrirían con caracteres raros (VS Code no lee esa línea) | Error | **Resuelto** 2026-10-27: ahora declaran `UTF-8` |
| P20 | [`anexo2.tex:13`](tesina/apendices/anexo2.tex#L13), [`anexo3.tex:10`](tesina/apendices/anexo3.tex#L10) | `\verb+\+bigskip` imprime literalmente "\bigskip" | Error | **Resuelto** 2026-10-27: `\bigskip`, como en `anexo1.tex` |
| P21 | `Principal.tex`, encabezado (líneas 24 y 31-32 del original, `eafaa96`) | Los comentarios mencionan `config.tex` y `mecatexis.prj`, que no existen | Sobrante | **Resuelto** 2026-10-28: se quitaron las menciones a `config.tex` y `mecatexis.prj`; el bloque de licencia y créditos se conserva |
| P22 | `configuracion/` | Copias de paquetes no usadas, `estilodoc.tex` comentado, `texput.log` | Sobrante | **Resuelto** 2026-10-28: eliminados. Probado: el PDF sale idéntico en las 56 páginas sin ellos; siguen en git (`eafaa96`) |
| P23 | `adicionales/`, `Estructura de -libro.jpg` | Material de consulta que no se compila | Sobrante | **Se conserva** 2026-10-28, por decisión del autor: `adicionales/` se queda local, fuera de git; `Estructura de -libro.jpg` se queda |
| P24 | Contenido (§3.5), `XBiblioteca.bib`, `imagenes/img106.jpg` | Contenido de ejemplo de otras tesis | Ejemplo | Pendiente. `XBiblioteca.bib` ya tiene solo las referencias reales del autor (2026-12-16, [P33](#4-registro-de-problemas)) |
| P25 | `marcoreferencia.tex:1`, `disedetallado.tex`, `implementacion.tex` | Erratas en títulos preestablecidos: "referencíal", "M{l}" (letra L por el número 1), "módulo 2 (M{n})", paréntesis faltante, sección duplicada. Además, numeración con niveles saltados ("4.0.1" en `discusion.tex`, "3.1.0.1" en `implementacion.tex`), porque usan una subsección sin sección | Forma | **Resuelto** 2026-12-16 por [P32](#4-registro-de-problemas): esos títulos se reemplazaron por los del Anexo 3 |
| P26 | `introduccion.tex`, `marcoreferencia.tex`, `disedetallado.tex` | Títulos pensados para Mecatrónica ("Enfoque mecatrónico", "Metodología mecatrónica", "sistema mecatrónico") | Forma | **Resuelto** 2026-12-16 por [P32](#4-registro-de-problemas): esos títulos se reemplazaron por los del Anexo 3 |
| P27 | `apendices/*.tex` | `\stepcounter{chapter}`. **Diagnóstico 2026-10-28:** los títulos llevan el número escrito a mano ("Apéndice 1"); el `\stepcounter` numera las figuras y tablas internas (Apéndice 1 → "Imagen A.1"). **Problema:** los anexos repiten las letras de los apéndices (la figura del Anexo 1 también es "A.1"), así que una referencia "Imagen A.1" es ambigua | Forma | **Se conserva** 2026-10-28, por decisión del autor. Al citar figuras de anexos, conviene nombrar el anexo en el texto para evitar la ambigüedad |
| P28 | [`Principal.tex:77-109`](tesina/Principal.tex#L77-L109) | Datos de ejemplo: nombres ficticios, Mecatrónica, "Mes", "Año" | Ejemplo | **Resuelto** 2026-10-28 por el autor: datos reales de portada y acta (rama `arturo/portada`). `\alumnoc` y `\alumnod` conservan nombres de ejemplo, pero no se imprimen con `\nalumnos{2}` |
| P29 | Fuentes del texto principal | **El texto se genera con fuentes de mapa de bits (Type 3)**, porque la fuente estándar en codificación T1 necesita `cm-super`, que no está instalado. Efectos: el texto se ve borroso con zoom, y al buscar o copiar en el PDF se pierden las ligaduras ("figuras" → "guras", "ficha" → "cha"). Probado: `\rmdefault{lmr}` (más `\ttdefault{lmtt}` para `\verb`) deja el texto vectorial y buscable, sin mover saltos de línea ni páginas y conservando Montserrat en los títulos. `lmodern` completo se descartó porque cambia la fuente de los títulos | Error | **Resuelto** 2026-10-28: `\rmdefault{lmr}` y `\ttdefault{lmtt}` en `Principal.tex`. Verificado: 0 fuentes de mapa de bits, búsqueda y copiado correctos, 56 páginas y Montserrat en los títulos |
| P30 | [`upiitatesis.sty:295`](tesina/configuracion/upiitatesis.sty#L295), [`:310`](tesina/configuracion/upiitatesis.sty#L310) | El acta dice "Presenta:" (singular) con 3 y con 2 alumnos; la portada dice bien "Presentan:". Afecta los datos reales (2 alumnos) | Error | **Resuelto** 2026-10-28: "Presentan:" en los casos de 3 y 2 alumnos del acta |
| P31 | `\portada`, `\acta` ([`upiitatesis.sty:213-359`](tesina/configuracion/upiitatesis.sty#L213-L359)) | Con los datos reales, el título completo del protocolo no cabía: la portada se recorría a la página 2, dejando la 1 en blanco (57 páginas), y las firmas del jurado se salían de la hoja del acta. Además, el autor pidió "UPIITA" en negritas, pegado a la unidad, en lugar de la materia ("Trabajo Terminal I"), y el título respetando mayúsculas y minúsculas | Forma | **Resuelto** 2026-10-28, por decisión del autor: "UPIITA" en negritas tras la unidad; título sin `\MakeUppercase`; interlineado 1.3 solo dentro de la portada y el acta (antes 1.5); se quitó un `\vskip 2em` que solo tenía el caso de 2 alumnos del acta. Probado: portada en la página 1, 56 páginas y firmas dentro de la hoja. `\materia` sigue definido pero ya no se imprime. **Después, a petición del autor:** la fecha también en el acta, al final (`\@mes\ \@anio`), y para que quede a la misma altura que la de la portada (diferencia medida: 1.5 mm), espacio para firmar de 1.5 a 1.2 cm (asesores y caso de 2 alumnos) y espacio antes del jurado de 1.5 a 1 em. Exceso final del acta: 40 pt, sin nada fuera de la hoja |
| P32 | [`Principal.tex:119-158`](tesina/Principal.tex#L119-L158), `preliminares/`, `capitulos/` | La estructura de la plantilla (Introducción sin numerar con "Enfoque mecatrónico" y "Capitulado"; Marco de referencia; Diseño conceptual y detallado; Implementación; Discusión con análisis de costos y de valor; Conclusiones sin numerar) no corresponde al formato oficial de la academia ni a la rúbrica del concurso | Forma | **Resuelto** 2026-12-16, por decisión del autor: estructura del **Anexo 3** de la Academia de Ingeniería Biónica, con el aspecto visual de la plantilla. Preliminares: agradecimientos antes de la dedicatoria; índices; nomenclatura; glosario y resumen, abstract e hipótesis (los dos nuevos en `glosario.tex` e `hipotesis.tex`). Capítulos numerados del 1 al 6: Introducción (planteamiento del problema, estado del arte, justificación, objetivos), Marco teórico, Metodología (instrumentos, procedimientos), Análisis e interpretación de resultados, Conclusiones, Recomendaciones. `diseconceptual.tex` → `metodologia.tex`, `discusion.tex` → `resultados.tex`; `disedetallado.tex` e `implementacion.tex`, que solo tenían títulos de la plantilla, se eliminaron (siguen en git, `eafaa96`). La Introducción se numera con `\mainmatter` + `\media` en `Principal.tex`, sin tocar los estilos. **Compilado** 2026-12-16 (MiKTeX, pasos de `latexmk` a mano): 60 páginas, sin errores ni referencias rotas; capítulos 1 a 6 numerados y con la misma cabecera; preliminares en números romanos; el texto del PDF se extrae con acentos correctos. **Efecto del nuevo orden:** quedaban dos páginas en blanco seguidas entre agradecimientos y dedicatoria, porque `\dedicatoria` empezaba siempre en página par. **Corregido** el mismo día, a petición del autor: `\cleartoevenpage` → `\cleardoublepage` en `\dedicatoria` ([`upiitatesis.sty:366`](tesina/configuracion/upiitatesis.sty#L366)), Verificado: agradecimientos, hoja en blanco, dedicatoria, hoja en blanco y contenido (páginas 5 a 9 del PDF), 60 páginas. Además, los agradecimientos se salían del margen derecho: tomaban los márgenes de la portada, porque los del cuerpo los fija `\dedicatoria`, que antes iba primero. **Corregido**, a petición del autor: `\agradecimientos` aplica el mismo `\newgeometry` que `\dedicatoria` (`upiitatesis.sty`, P10); verificado en el PDF, sin cambios en portada ni acta. Estos dos son los únicos cambios de estilo de P32. **Prueba de Word (Turnitin):** pandoc 3.14 convierte el contenido (sin portada, acta ni nomenclatura, que son macros de la plantilla) a un `.docx` nativo, con citas IEEE (CSL oficial) y acentos correctos; Word lo abre (13 páginas). La única falla fue `\'{\i}`, forma vieja de escribir "í" del texto de ejemplo, que pandoc convierte en "ı́": en el texto propio, escribir los acentos directamente. **Queda del Anexo 3:** la numeración romana se reinicia después de la dedicatoria (el contenido sale como "iii"), mientras que el Anexo 3 cuenta desde la carátula; lo decide el autor. **Queda del Anexo 3, sin cambiar porque está en los estilos:** la bibliografía sale como "Referencias" sin número (el Anexo 3 la llama "Capítulo 7 Bibliografía"), y la nomenclatura junta abreviaturas y simbología en un solo apartado |
| P33 | [`upiitatesis.sty:60-75`](tesina/configuracion/upiitatesis.sty#L60-L75), [`:495`](tesina/configuracion/upiitatesis.sty#L495) | El estilo `ieeetr` escribía las referencias en inglés ("and", "no.", "pp.") y no imprimía DOI, URL ni fecha de consulta; no cumplía la decisión del autor de IEEE en español con Zotero | Forma | **Resuelto** 2026-12-16, por decisión del autor. Se probaron en una copia `ieeetr`, `IEEEtran.bst` (sigue en inglés y sin DOI) y `biblatex` con estilo `ieee`; el autor eligió el último. Cambios: se cargan `csquotes` y `biblatex` (`backend=biber,style=ieee`) con `\addbibresource{XBiblioteca.bib}`, y `\referencias` usa `\printbibliography[heading=bibintoc,title=Referencias]`. Ajustes del autor: enlaces de DOI y URL en negro (`urlcolor=black`); comillas inglesas (`csquotes`, variante `mexican`); en páginas web, "Consultado:" y "[En línea]. Disponible en:" en vez de "visitado" y "dirección:"; raya corta en los rangos de páginas (320–327; el español de `biblatex` usaba guion). Quedan de `biblatex`: "y", "n.º", "págs." y las fechas en español. **Compilado** con `latexmk`, que corre `biber` solo: 60 páginas, sin errores; título "Referencias", su entrada en el índice y su página iguales que antes. **Ojo al cambiar de máquina:** la primera compilación tras el cambio falla con "File 'Principal.bbl' not created by biblatex" si quedan auxiliares de BibTeX; se limpian (LaTeX Workshop: *Clean up auxiliary files*) y se compila otra vez. `biblatex` respetaba las mayúsculas del título tal como estuvieran en Zotero (después cambió; ver abajo). A petición del autor, también las citas en el texto pasan de verde a negro (`citecolor=black`). **Después, con permiso del autor:** se borraron las 40 entradas de ejemplo del `.bib` (quedan el encabezado y el molde de P01) y la cita de prueba `\cite{AR17}`. Mientras no haya ninguna `\cite`, la página de Referencias y su entrada en el índice no salen (58 páginas), y el registro de compilación avisa "Empty bibliography" y "Please (re)run Biber"; los dos avisos desaparecen con la primera cita. **Ojo con Zotero:** si Better BibTeX exporta con sincronización automática a `XBiblioteca.bib`, reescribe el archivo completo, encabezado y molde incluidos. **Prueba con las referencias reales del autor** (83, exportadas de Zotero; copia con `\nocite{*}` en `SALIDAS/tesina_bibliografia/`): compila sin errores. A petición del autor se ocultan ISSN, ISBN e idioma (`\AtEveryBibitem`), los DOI y URL se cortan en cualquier carácter para que no se estiren en líneas justificadas (`biburl*penalty` y `\biburlbigskip=0mu`, que quita el estiramiento junto a "." y "/") y las páginas van sin agrupar cifras (14549 y no 14 549; se redefine `\mkonepagegrouped` del estilo `ieee`). Los errores de datos (revistas con el volumen pegado, URL rotas, tipos de documento, años faltantes, comillas rectas en títulos) se corrigen en Zotero. **Exportación con Better BibLaTeX** ("Mantener actualizado", sin `file`, `abstract`, `keywords` ni `copyright`): compila igual; corrige solo los DOI con prefijo, pero pone en mayúsculas cada palabra de los títulos (también los de español), abrevia algunas revistas de forma dispareja y exporta el día en las fechas. Se ajustan en las opciones de Better BibTeX o en Zotero; lo decide el autor. Desde esta exportación, el `.bib` ya no tiene el encabezado de la plantilla ni el molde de P01. **Decisiones del autor sobre esa exportación** (el autor no encontró en Better BibTeX cómo apagar las mayúsculas ni las abreviaturas, así que se resolvió en el estilo): las revistas salen con su nombre completo (`\clearfield{shortjournal}`); artículos, congresos y capítulos, solo con mes y año (`\clearfield{day}`); y los títulos entre comillas en minúscula salvo la primera palabra, como IEEE, también cuando la entrada no tiene idioma. El estilo `ieee` ya lo hacía, pero solo con el idioma en inglés, y el documento está en español: se redefine su formato `sentencecase` (respeta las palabras protegidas con llaves dobles). Además, el estilo traía "presented at" solo en inglés: se agregaron sus cuatro textos en español. Los errores de datos detectados quedan en una lista local del autor (`SALIDAS/tesina_bibliografia/errores_referencias.md`, no versionada) |

---

## 5. Avance y pendientes

Método acordado para cada problema: Claude explica qué hace la pieza, prueba las opciones en una copia aislada (con imágenes del PDF cuando aplica) y el autor decide. Después se aplica, se compila la tesina real y se actualiza el estado en la §4.

### Sesión 2026-10-27

- Plantilla examinada y movida de `Escrito/TT_UPIITA_2023/` a `Escrito/tesina/`. El `.zip` original se conserva local, fuera de git.
- Herramientas agregadas:
  - `latexmkrc`, para la nomenclatura (P05);
  - carga de las marcas de revisión en `Principal.tex`;
  - marca `\duda`;
  - este mapa;
  - `.gitignore` para los auxiliares de LaTeX, el `.zip` y `adicionales/`.
- **Resueltos: P01, P02 (por el autor), P03, P04, P05, P07, P19, P20.** Con eso no queda ningún problema de tipo Error.
- Hallazgos que conviene recordar:
  - En un `.bib`, `%` no es comentario para BibTeX y cualquier `@` inicia una entrada.
  - LaTeX Workshop no entiende `@comment`.
  - Sin ninguna `\cite`, BibTeX avisa "I found no \citation commands" y las referencias salen vacías (efecto esperado de P03). La cita de prueba del autor (`\cite{AR17}`) se quitó el 2026-12-16; con `biblatex` (P33), sin citas no sale la página de Referencias.
  - Al escribir la bibliografía propia: los autores institucionales van entre llaves dobles, `{{...}}`, y los nombres propios de los títulos se protegen, `{M}éxico`.

### Sesión 2026-10-28

- Primera revisión del agente `verificador`: 8 hallazgos, ninguna contradicción. Se aplicaron los mecánicos: commits en `REGISTRO_IA.md`, líneas del `.bib` en este mapa, `PLANTILLA.md` en el árbol del README y aclaración del `.zip`.
- Diagnosticados en el PDF, con mediciones y pruebas en copias: P10, P11, P18 y P27.
- **Problemas nuevos:** P29 (fuentes de mapa de bits) y P30 ("Presenta:" en el acta). También se amplió P25 con los niveles de numeración saltados.
- **Decisiones del autor:**
  - **Resueltos:** P11 ("Figura"), P29 (fuentes vectoriales) y P30 ("Presentan:").
  - **Se conservan como en el original:** P10, P18 y P27.
- Títulos marcados con `\duda` contra la estructura de `PROTOCOLO_TT.pdf` (P26). P25 lo resuelve el autor al reestructurar.
- Más decisiones del autor:
  - **Resueltos:** P06 ("Ing. Biónica"), P08 (números de página en el visor; abre en la portada), P21 y P22.
  - **Se conservan:** P12 a P14, P16, P17 y P23. P15, que se había conservado, se resolvió después (sin avisos y con el mismo aspecto).
- Datos reales de portada llenados por el autor (P28, en la rama `arturo/portada`). Eso destapó P31 (el título largo no cabía), resuelto el mismo día.
- **Con esto se cerró la revisión de la plantilla.** Lo pendiente (P09, P24, P25, P26) se resuelve al escribir la tesina.

### Sesión 2026-12-16

- **P32, decisión del autor:** la tesina adopta la estructura del Anexo 3 de la academia (formato oficial, que coincide con la rúbrica del concurso) y conserva el aspecto visual de la plantilla. Con eso se resuelven P09, P25 y P26. Se corrigieron dos efectos del nuevo orden en los estilos: la hoja en blanco de más antes de la dedicatoria y los márgenes de los agradecimientos.
- **Turnitin y Word.** La profesora de la materia (también evalúa) prefiere Word nativo para revisar plagio y uso de IA con Turnitin. Comprobado: el texto del PDF de LaTeX se extrae con acentos correctos. Prueba con pandoc 3.14 (`SALIDAS/tesina_word/tesina.docx`): `.docx` nativo, pero **sin plantilla de Word sale sin portada ni formato**, muy distinto del PDF. Al autor no le sirve así si una persona lo va a leer. **Decidido** el 2026-12-18: PDF para leer y `.docx` sin formato solo para Turnitin, donde el formato no importa (pendiente 1).
- **Bibliografía, decisión del autor:** formato **IEEE en español**, con las referencias administradas en **Zotero** y exportadas a BibTeX (`XBiblioteca.bib`; sugerido: complemento Better BibTeX para mantenerlo sincronizado). Aplicado con `biblatex` ([P33](#4-registro-de-problemas)), después de comparar tres estilos en una copia.
- **Primera evaluación del agente `evaluador`:** 9/167 (solo el título y el resumen son propios). Acciones y decisiones en [`RUBRICA_CONCURSO.md`](RUBRICA_CONCURSO.md).
- **Entorno de compilación** (por máquina): MiKTeX; Strawberry Perl, que `latexmk` necesita (LaTeX Workshop compila con `latexmk`); pandoc, solo para la versión Word. En esta PC, Smart App Control de Windows bloqueó una vez una DLL de Perl justo después de instalarlo y después la dejó pasar: si `latexmk` falla con "Can't load ... Normalize.xs.dll", revisar el registro de Integridad de código de Windows antes de desactivar nada.

### Pendientes, en el orden propuesto

1. **¿LaTeX o Word?** **Resuelto** 2026-12-18, por decisión del autor. No se pudo consultar a la profesora antes de las vacaciones, así que se sigue lo que indicaron los asesores: la tesina sigue en LaTeX; se envía el PDF y se ofrece un `.docx` sin formato, generado con pandoc, solo para la revisión de Turnitin. Si la profesora pidiera después Word con formato, la decisión se reabre.
   - **Cuidar en el PDF:** que el texto se extraiga bien (acentos sin separar). Comprobado el 2026-12-16 con la estructura actual; repetirlo antes de cada entrega copiando un párrafo con acentos, eñes y ligaduras ("fi", "fl") a un editor de texto.
   - **El `.docx`:** se genera al entregar, con el procedimiento de abajo; no se le da plantilla ni portada. En el texto propio, escribir los acentos directamente (no `\'{\i}`), porque pandoc los convierte mal.
   - Opciones descartadas: darle al `.docx` formato con una plantilla de Word (`--reference-doc` con `Referencias/EJEMPLO-ESCRITO-TT-2024.docx` y portada hecha en Word), y pasar el original a Word.
   - Otras vías evaluadas: convertir el PDF a Word (se parece a la vista, pero queda en cuadros de texto y ecuaciones como imagen); convertidores comerciales de LaTeX a Word (no probados).
   - Cómo se generó la prueba de pandoc: se juntan los `.tex` en el orden de `Principal.tex`, quitando `\endinput` (pandoc lo toma como fin del documento) y cambiando `\'{\i}` por "í"; se definen las marcas de revisión; y se corre `pandoc -f latex -t docx --top-level-division=chapter --citeproc --bibliography=XBiblioteca.bib --csl=ieee.csl -M lang=es-MX -M reference-section-title=Referencias`. `ieee.csl` es la oficial del repositorio de estilos CSL. No hay script en el repo todavía.
2. **Bibliografía:** resuelta con [P33](#4-registro-de-problemas), y el `.bib` ya es la exportación de Zotero del autor. Quedan del autor: los errores de datos en Zotero, con la lista local `SALIDAS/tesina_bibliografia/errores_referencias.md`.
3. **Inicio de la tesina real.** ← **Retomar aquí** (2026-12-18). Lo que queda lo resuelve el autor al escribir:
   - P24: reemplazar el contenido de ejemplo;
   - P32: decidir si la numeración romana cuenta desde la carátula (Anexo 3), si la bibliografía pasa a "Capítulo 7 Bibliografía" (con `biblatex` basta cambiar el encabezado de `\printbibliography`, pero toca los estilos) y si se separan abreviaturas y simbología.

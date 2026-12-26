# obj3_base_de_datos: programa de sesión y textos de la adquisición de voz (Obj. 3)

Antes era `Exploration/Prueba_BD/`. Pasó a `Avances/` el 2026-12-13 porque ya graba la base real, aunque el Obj. 3 no está cerrado (en pausa desde el 2026-12-26).

Diseño completo en [`Metodologia/obj3_base_de_datos.md`](../../Metodologia/obj3_base_de_datos.md).

| Archivo | Qué es |
|:--|:--|
| `textos_prueba/Lists_SHARVARD.txt` | Las 70 listas de 10 frases del corpus *Sharvard*. Las líneas "a." son propuestas de adaptación del autor |
| `textos_prueba/Lists_SHARVARD_MX.txt` | Versión adaptada al español de México: una frase final por número. Es la que usa el programa |
| `textos_prueba/adaptaciones_SHARVARD_MX.csv` | Registro de las 51 frases adaptadas: original, adaptada y motivo |
| `textos_prueba/calibracion.txt` | 10 frases propias para medir el ritmo de lectura. No son de *Sharvard* |
| `textos_prueba/preguntas.txt` | Indicaciones y banco de 30 preguntas del habla libre (§4.3). Solo se muestran en pantalla |
| `textos_prueba/El_viento_norte_y_el_sol.txt` | Texto de la lectura continua (§4.1, bloque d), versión de Coloma. Lo eligió el autor |
| `textos_prueba/fuentes_imagenes.csv` | Fuente de cada imagen para describir: archivo, URL de Pexels, fotógrafo y licencia |
| `configurar_audio.py` | Prueba de habla (micrófono) una vez por máquina; guarda la elección en `config_audio.json`. Hecho por Claude con la especificación del autor |
| `presentador_frases.py` | Programa de sesión: hecho por Claude con la especificación del autor. Uso y teclas en su encabezado |
| `espectro_ruido.py` | Espectro del ruido: del lugar (30 s antes de una sesión), en tiempo real con mapa de calor (`--vivo`) o de una sesión guardada, comparado con cada estilo de voz. Diagnóstico, hecho por Claude con la especificación del autor |
| `detectores.py` | Avisos para la revisión de las sesiones (diagnóstico; desde el 2026-12-23 el revisor no los muestra, Metodología §4.9), y el nivel y el piso que usan `cortes.py` y el revisor: actividad donde la persona no habla, tonos, golpes, saturación, duraciones anormales, voz cerca del corte, SNR y códigos (Metodología §4.8). Guarda los avisos en la carpeta de cada sesión (fuera del repo) y un resumen en `SALIDAS/revision_detectores/`. Hecho por Claude con la especificación del autor |
| `f0_participantes.py` | Frecuencia fundamental (F0) de cada participante con pYIN, para elegir con datos el corte del pasa-altas (Metodología §4.7). Guarda la F0 por ventana en `<sesión>/f0_16k.npz` (fuera del repo) y la tabla y la figura en `SALIDAS/filtro_pasa_altas/`. Diagnóstico, hecho por Claude con la especificación del autor |
| `revisor_sesiones.py` | Herramienta de validación de los pedazos de `cortes.py` (Metodología §4.9): reproduce solo el pedazo; Enter le da el visto bueno y pasa al siguiente sin validar; 1–4 cambian la clase, C marca contaminado, y los límites se arrastran, o se parte o se une el pedazo. Con el filtro, el corte, la normalización, el espectrograma y el nivel; teclas, botones y menú del clic derecho. Teclas en su encabezado (F1 dentro de la herramienta). Hecho por Claude con la especificación del autor |
| `revision_datos.py` | Datos de la validación, sin interfaz: lee y guarda `cortes.csv` y `estado.json` de `revisiones/`, y valida, ajusta, parte y une pedazos. Lo usa `revisor_sesiones.py`. Hecho por Claude con la especificación del autor |
| `indice_bases.py` | Índice de las bases: un CSV por base (LibriSpeech, Multilingual LibriSpeech, CIEMPIESS, MUSAN y la propia) en `Datos/indices/` de la carpeta de datos, con cada archivo o pedazo ya clasificado (Metodología §4.10). Se corre a mano al agregar o cambiar una base. Hecho por Claude con la especificación del autor |
| `cortes.py` | Cortes automáticos de cada sesión en pedazos para validar su clase (Metodología §4.11): escribe `revisiones/<sesión>/cortes.csv` y una figura por sesión en `SALIDAS/cortes/`. Hecho por Claude con la especificación del autor |
| `revisiones/` | Las revisiones de cada sesión, solo etiquetas y tiempos, y `config.json` con el corte vigente. Formato en su [`README.md`](revisiones/README.md) |

No se versionan:

- `image/`: las imágenes para describir (Pexels, unos 66 MB). Se reconstruyen con `textos_prueba/fuentes_imagenes.csv`. La licencia de Pexels permite usarlas sin dar crédito, pero no redistribuirlas en otras plataformas de fotos;
- `config_audio.json`: los dispositivos de cada máquina;
- `Descargas/Datos/local/revisor_local.json` (siempre en C:, porque es de cada máquina): quién revisa en esa máquina, la última sesión abierta y si el revisor reproduce cada pedazo al llegar a él;
- los índices de `indice_bases.py`, que van a `Datos/indices/`, junto a las grabaciones;
- las grabaciones, que van a `Datos/BD_VOZ/` de C: (`Descargas/Datos/`), con respaldo en el disco externo `ADR_DD` ([`rutas_datos.py`](../rutas_datos.py)), fuera del repo y de OneDrive.

## Atribución y licencia de *Sharvard*

Las frases de `Lists_SHARVARD.txt` y su adaptación `Lists_SHARVARD_MX.txt` provienen del *Sharvard Corpus*. El dataset se distribuye en Edinburgh DataShare con licencia **Creative Commons Attribution 4.0 International (CC BY 4.0)**. Esa licencia permite redistribuir y adaptar, siempre que se cite la fuente y se indiquen los cambios.

- **Artículo:** V. Aubanel, M. L. García Lecumberri y M. Cooke, "The Sharvard Corpus: A phonemically-balanced Spanish sentence resource for audiology", *International Journal of Audiology*, vol. 53, núm. 9, pp. 633–638, 2014.
- **Dataset:** Edinburgh DataShare. *Pendiente: agregar la cita exacta del dataset, con su DOI o identificador, desde su ficha.*
- **Cambios:** `Lists_SHARVARD_MX.txt` es una adaptación hecha para este proyecto. Los cambios están documentados uno por uno en `adaptaciones_SHARVARD_MX.csv`.

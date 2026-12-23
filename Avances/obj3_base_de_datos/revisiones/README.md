# Revisiones de las sesiones de voz

Etiquetas de la revisión de cada sesión (Obj. 3; diseño en [`Metodologia/obj3_base_de_datos.md`](../../../Metodologia/obj3_base_de_datos.md) §4.4 y §4.9). Las escribe [`revisor_sesiones.py`](../revisor_sesiones.py) en cada cambio. Aquí hay **solo etiquetas y tiempos**: el audio nunca entra al repo, se queda en `Datos/BD_VOZ/` de la carpeta de datos ([`rutas_datos.py`](../../rutas_datos.py)).

- `config.json`: corte del pasa-altas y nivel objetivo de la normalización vigentes. Lo cambia la barra de la herramienta y es el mismo para quien revise. Los valores actuales (60 Hz y −26 dBFS) son provisionales hasta que el autor los decida.
- `<carpeta de la sesión>/`, una por sesión revisada, con los tiempos en segundos del `audio.wav` original:

| Archivo | Nivel | Contenido |
|:--|:--|:--|
| `estado.json` | — | Estado de la sesión (`sin_revisar`, `en_revision`, `revisada`, `aprobada`) con su historial (quién y cuándo), y con qué corte y normalización se escuchó |
| `tramos.csv` | A | Tramos de `frases.csv` (`fila_frases`) y los que se agregan (`habla_fuera_de_tarea`, `fila_frases` vacía): límites, `estado` (`valido`, `contaminado`, `descartado`), `revisado` y nota |
| `eventos.csv` | B | Eventos de ruido: categoría (`estacionario`, `fluctuante`, `impulsivo`, `babble_competidor`, `tonal_musica`) e intensidad medida en dB sobre el piso del silencio de referencia |
| `clases.csv` | C | Intervalos continuos que cubren todo el audio: `habla`, `pausa`, `silencio_largo` u `otra_persona`, con marca opcional (`risa`, `respiracion`) y su origen (`manual`, `frases.csv` o `duracion`) |
| `avisos.csv` | — | Veredicto sobre cada aviso de `detectores.py`: detector, intervalo, corte con que se vio, `veredicto` (`correcto`, `no_es_asi`) y `que_es` (`confirmado`, una categoría de ruido, `nada`, `habla`, `otra_persona`, `risa`, `respiracion` u `otro` con nota) |

Cada fila lleva su autor y su fecha. La herramienta no hace commits: quien revisa los hace en su rama (p. ej. `arturo/revisiones`) y los integra con Pull Requests periódicos.

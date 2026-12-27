# SALIDAS

Carpeta de destino para todos los resultados generados por los scripts del
proyecto: gráficas exportadas, tablas y cualquier otro archivo
de salida de una corrida.

No se versiona el contenido de esta carpeta (ver `.gitignore` en la raíz) —
solo este `README.md` como marcador, para que la carpeta siempre exista y
todos los scripts tengan un destino consistente.

Si agregas un script nuevo que genere resultados, que los guarde aquí en
vez de la raíz del proyecto o de `Avances/`.

**Una subcarpeta por tema** (regla del autor, 2026-12-13): cada script guarda
en `SALIDAS/<tema>/`, nunca suelto en la raíz de `SALIDAS/`. Subcarpetas actuales:

| Subcarpeta | Qué guarda | Script |
|:--|:--|:--|
| `base_de_datos/` | Figuras de avance de la base de voz (participantes por edad y grupo de edad, y duración de tramo por tipo de habla) | `Exploration/Clasificador/estadisticas_audios.py` |
| `filtro_pasa_altas/` | F0 de cada participante frente a los cortes candidatos del pasa-altas: tabla, figura y tramos con voz grave para escuchar (Obj. 3, diagnóstico) | `Avances/obj3_base_de_datos/f0_participantes.py` |
| `cortes/` | Figura por sesión con los cortes automáticos: nivel, piso, umbral y pedazos por clase propuesta (Obj. 3, para validar) | `Avances/obj3_base_de_datos/cortes.py` |
| `revision_detectores/` | Resumen de los avisos de los detectores por sesión y por corte del pasa-altas (Obj. 3, diagnóstico para la revisión) | `Avances/obj3_base_de_datos/detectores.py` |
| `Escorpiones_estadistica/` | Error de proyección y figuras para el asesor (Obj. 1) | `Exploration/Geometria_estadistica/exportar_error_proyeccion.py` |
| `geometria/` | Figuras de las patas por modo (pares y espejo), y por especie si se filtra (Obj. 1) | `Exploration/Geometria_estadistica/estadistica_imagenes.py` |
| `tesina_word/` | Versión `.docx` de la tesina para revisión (Turnitin), generada con pandoc; prueba del 2026-12-16, todavía sin script en el repo | Pandoc, a mano (`Escrito/PLANTILLA.md`, P32) |
| `tesina_bibliografia/` | Prueba de cómo salen las referencias de Zotero con `biblatex` (copia de la tesina con `\nocite{*}`; la tesina real no cambia) y lista local de errores de datos para corregir en Zotero (`errores_referencias.md`) | `latexmk`, a mano (`Escrito/PLANTILLA.md`, P33) |
| `clasificador/` | Figuras del clasificador habla/ruido en preparación, p. ej. `senal_<código>.png` (frase y silencio de referencia procesados; Obj. 4); en `corridas/`, una carpeta por corrida con su configuración, métricas por franja de SNR y figuras, más `resumen.csv` | `Exploration/Clasificador/senal.py`, `registro.py` |

# Clasificador: clasificador habla / ruido (Obj. 4)

Diseño, decisiones y corridas en [`Metodologia/obj4_clasificador.md`](../../Metodologia/obj4_clasificador.md).

En preparación desde el 2026-11-30, en paralelo con el Obj. 3 ([`CONTEXTO.md` §3.2](../../CONTEXTO.md#32-dependencias)). Un flujo que se entrena con las grabaciones que haya y se vuelve a entrenar conforme crece la base. Sus resultados son provisionales hasta que se cierre el Obj. 3.

El código es del autor, salvo las gráficas de `estadisticas_audios.py`, que hizo Claude con la especificación del autor. Claude guía y revisa ([`CLAUDE.md`](../../CLAUDE.md), "Rol de Claude y de los agentes").

| Archivo | Qué es |
|:--|:--|
| [`estadisticas_audios.py`](estadisticas_audios.py) | Avance de la base de datos: lee `sesion.json` de cada sesión (sin las P00) y dibuja dos figuras en `SALIDAS/base_de_datos/`: histograma de edad apilado por sexo y participantes por grupo de edad, por sexo. La lectura es del autor; las gráficas, de Claude |

No se versionan:

- los datos: se leen de `Descargas/BD_VOZ/`, fuera del repo y de OneDrive ([`obj3_base_de_datos.md` §3.2](../../Metodologia/obj3_base_de_datos.md#32-consentimiento-y-datos-personales));
- los modelos entrenados y las gráficas: van a `SALIDAS/<tema>/` (las figuras de avance, a `SALIDAS/base_de_datos/`).

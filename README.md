# Sistema de localización acústica multimicrófono bioinspirado en escorpiones

**Trabajo Terminal** · Ingeniería Biónica · UPIITA-IPN · Semestre 2026/2 · Proyecto `DTA.MI.2026-2.5BM1.LMP.01`

> *Sistema de localización acústica multimicrófono basado en mecanismos de detección vibracional de escorpiones para la mejora de la inteligibilidad del habla en entornos acústicamente adversos.*

| | |
|:--|:--|
| **Alumnos** | Deloiza Rodríguez Arturo · Jiménez Jiménez Atenea |
| **Asesores** | Ing. Carlos Ríos Ramírez · Dr. Álvaro Anzueto Ríos · Dr. Carlos Carrizales Velazquez (externo) |
| **Profesora titular** | Dra. Lilia Martínez Pérez |
| **Versión del sistema** | `v0.2.0`: adquisición de 8 micrófonos estable en PC y Raspberry Pi (ver [`CHANGELOG.md`](CHANGELOG.md)) |

---

## Índice

1. [Qué es](#1-qué-es)
2. [Qué será: el sistema completo](#2-qué-será-el-sistema-completo)
3. [Estado actual](#3-estado-actual)
4. [Mapa de documentación](#4-mapa-de-documentación)
5. [Estructura del repositorio](#5-estructura-del-repositorio)
6. [Inicio rápido](#6-inicio-rápido)
7. [Convenciones de trabajo](#7-convenciones-de-trabajo)

---

## 1. Qué es

En ambientes ruidosos (cafeterías, aulas, calles) la voz que interesa llega mezclada con otras fuentes y la inteligibilidad cae. Un **arreglo de micrófonos** puede "escuchar en una dirección": estima de dónde viene la voz y combina los canales para reforzarla frente al ruido (*beamforming*).

Este proyecto diseña ese arreglo **inspirado en las *slit sensilla* del escorpión**, órganos que detectan vibraciones del sustrato y le permiten al escorpión localizar a su presa por **diferencias de tiempo y amplitud** entre sensores distribuidos en sus patas. La adaptación es **funcional, no una réplica**. Lo que se traslada al dominio acústico es el principio de *muestreo espacial diferencial*: 8 micrófonos en **4 pares con separaciones y pesos diferenciados**, en una disposición **no lineal y no uniforme**.

**Hipótesis** (textual en [`CONTEXTO.md` §2.1](CONTEXTO.md#21-hipótesis-textual-del-protocolo)). Con SNR de entrada entre **−5 y 10 dB**, el sistema debe lograr:

| | Criterio comprometido | Contra qué se mide |
|:--:|:--|:--|
| C1 | **≥ 10 %** de mejora en STOI (inteligibilidad) | Señal degradada con ruido |
| C2 | **≥ 10 %** de mejora en PESQ (calidad percibida) | Señal degradada con ruido |
| C3 | **≥ 3 dB** de mejora de SNR | **Arreglo lineal uniforme** de 8 mics con *delay-and-sum* convencional, mismo hardware, mismas condiciones |

Los 8 objetivos específicos, los compromisos de diseño implícitos (D1–D10) y el presupuesto están en [`CONTEXTO.md` §2](CONTEXTO.md#2-el-compromiso).

---

## 2. Qué será: el sistema completo

Cadena de bloques del protocolo (Fig. 2), con el estado de cada bloque:

```
 Arreglo de 8 mics ICS-43434 (4 pares LR, geometría no lineal)    🟡 PCBs listas en bases movibles; faltan las medidas reales
            │
            ▼
 Adquisición: 2× ESP32-S3 (I2S → USB CDC, SYNC por hardware)       🟢 funcionando (PCB)       
            │
            ▼
 Sincronización en Python → frame (512, 8) a 16 kHz                🟢 funcionando (PC y Raspberry Pi)
            │
            ├──────────────────────────────┐
            ▼                              ▼
 Clasificación habla / ruido      Estimación de dirección (DOA)    🟡 en preparación / 🔴 pendiente
            │                              │
            └──────────────┬───────────────┘
                           ▼
            Beamforming (DAS con pesos diferenciados)              🔴 pendiente
                           │
                           ▼
            Señal de salida mejorada
                           │
                           ▼
 Evaluación: PESQ, STOI, mejora de SNR vs. arreglo lineal uniforme  🔴 pendiente
```

Además del sistema, el protocolo compromete:

- **Base de datos propia**: habla, ruido y habla + ruido, que combina mezclas sintéticas de bases públicas con grabaciones hechas con el dispositivo.
- **PCB del sistema de adquisición** (✅ ya implementada).
- **Comparación contra el baseline** (arreglo lineal uniforme) usando **el mismo hardware reconfigurado**.

---

## 3. Estado actual

> Resumen. La tabla detallada y autoritativa es [`CONTEXTO.md` §3.4](CONTEXTO.md#34-dónde-estamos-actualizar-conforme-avance); si difieren, manda `CONTEXTO.md`.

| Obj. | Qué | Estado | Dónde está el detalle |
|:--:|:--|:--|:--|
| 1 | Geometría bioinspirada no uniforme | 🟡 **Parcial**: 4 pares LR definidos; mics en **bases movibles** (la geometría se reconfigura por prueba sin reimprimir). Pendientes: las medidas reales $d_1$–$d_4$ en `geometria.json` (hoy placeholders). El collar no es compromiso. En curso: estadística de la posición de las patas en fotos dorsales (ángulos medios por par; radio a escala con $R = 17$ cm; el máximo es de 20 cm por los cables). | [`Documentation.md` §5](Avances/Documentation.md#5-archivo-geometriajson), [`Metodologia/obj1_geometria.md`](Metodologia/obj1_geometria.md) |
| 2 | Dispositivo de adquisición | 🟢 **Cerrado**: electrónica en **PCB definitiva** (meta 5; sin cambios planeados por ahora): PCB de los ESP32-S3 + PCB acondicionada por micrófono, unidas por cables. 8 mics + SYNC estables en PC y Raspberry Pi 4/5, 0 underruns. | [`Metodologia/obj2_dispositivo.md`](Metodologia/obj2_dispositivo.md), [`Documentation.md` §1–4, §10, §12](Avances/Documentation.md) |
| 3 | Base de datos habla / ruido | ⏸️ **En pausa** (~57 %, desde el 2026-12-26), para avanzar los Obj. 4 y 5; se retoma después. 28 participantes grabados (P01–P28, al 2026-12-10). Faltan el resto de participantes, los ruidos por categoría, la re-grabación con el arreglo y las mezclas. Es la meta más larga de TT1 (10 semanas). | [`Metodologia/obj3_base_de_datos.md`](Metodologia/obj3_base_de_datos.md), [`CONTEXTO.md` D6, D7](CONTEXTO.md#25-compromisos-de-diseño-fáciles-de-perder-de-vista) |
| 4 | Clasificador habla / ruido | 🟡 **En preparación** (2026-11-30); prioridad desde el 2026-12-26. En paralelo con el Obj. 3: un modelo que se entrena con las grabaciones que haya y se reentrena conforme crece la base; no se cierra antes que el Obj. 3. Arquitectura decidida (2026-12-19), no exigida por el protocolo: tipo GTCRN con salida de clasificación (codificador y GRU agrupados), implementada y entrenada por el equipo. Desde la primera versión se entrena con bases públicas (volumen) y grabaciones propias (dominio), las dos estrategias de D7 (2026-12-21). | [`Metodologia/obj4_clasificador.md`](Metodologia/obj4_clasificador.md), [`CONTEXTO.md` §3.4](CONTEXTO.md#34-dónde-estamos-actualizar-conforme-avance) |
| 5 | DOA + beamforming | 🔴 No iniciado; prioridad desde el 2026-12-26. Punto de inserción identificado: `hilo_sincronizador` en `monitor_8LR.py`. Su cierre depende de la geometría medida (Obj. 1); el código se puede preparar antes. | [`Documentation.md` §6](Avances/Documentation.md#6-punto-de-extensión-das-beamforming) |
| 6 | Integración de módulos | 🔴 No iniciado (depende de 4 y 5). | — |
| 7 | Comparación vs. arreglo lineal uniforme | 🔴 No iniciado. | [`CONTEXTO.md` §4.1](CONTEXTO.md#41-beck-et-al-2016-como-referencia-externa) |
| 8 | Evaluación PESQ / STOI / SNR | 🔴 No iniciado (depende del Obj. 7). | — |

### Hitos

| Fecha | Hito | Referencia |
|:--|:--|:--|
| 18/05/2026 | Propuesta del TT | `PROTOCOLO_TT.pdf` |
| 26/06/2026 | Protocolo entregado y firmado | `PROTOCOLO_TT.pdf` |
| 06/09/2026 | **v0.1.0**: adquisición de 8 mics estable, tras reconstruir el sistema por etapas (causa raíz atribuida entonces al baud compartido `Serial`/`Serial0`; superada el 07/11/2026, ver [`Documentation.md` §2.1](Avances/Documentation.md#21-transporte)) | [`Documentation.md` §10](Avances/Documentation.md#10-reconstrucción-por-etapas-sept-2026) |
| 07/09/2026 | **v0.2.0**: despliegue en Raspberry Pi con autoarranque (systemd) y correcciones de sincronización | [`Documentation.md` §12](Avances/Documentation.md#12-despliegue-en-raspberry-pi-sept-2026) |
| 09/2026 | Alcance destilado del protocolo en `CONTEXTO.md`; Beck et al. (2016) verificado como referencia externa | [`CONTEXTO.md`](CONTEXTO.md) |
### Lo que sigue (ruta crítica)

1. **Medir la geometría real** ($d_1$–$d_4$) y registrarla en `Avances/obj2_dispositivo/geometria.json`, verificando que sea no lineal (D1). Sin ella, ningún resultado del DAS vale ([`CONTEXTO.md` R1](CONTEXTO.md#5-riesgos-conocidos)); el código se puede preparar antes ([`CONTEXTO.md` §3.2](CONTEXTO.md#32-dependencias)).
2. **Clasificador (Obj. 4) y DOA con beamforming (Obj. 5)**: son la prioridad desde el 2026-12-26 (decisión del autor), con la meta de dejarlos cerca del 90 % en unas 3 semanas. La base de datos (Obj. 3) queda en pausa con ~57 % (28 participantes de 50) y se retoma después; mientras tanto, los resultados de los Obj. 4 y 5 son provisionales y se presentan como avance ([`CONTEXTO.md` §3.2 y §3.4](CONTEXTO.md#34-dónde-estamos-actualizar-conforme-avance)); del Obj. 5, nada calculado con la geometría placeholder (R1).
3. **Alineación entre las dos ESP32-S3** ([`CONTEXTO.md` R8](CONTEXTO.md#5-riesgos-conocidos)): hacer la prueba del aplauso y cerrarlo **antes de empezar el DAS**. El transporte de cada placa ya es continuo; falta saber si las dos placas siguen alineadas entre sí. En la misma sesión, medir los recursos de la Pi (CPU, temperatura, bajo voltaje y underruns), y solo después el control desde el celular ([`CONTEXTO.md` §4.3](CONTEXTO.md#43-control-de-la-raspberry-pi-sin-computadora), extensión). Las pruebas van a la par de la adquisición, porque el ruido del Obj. 3 se graba también con el dispositivo.

---

## 4. Mapa de documentación

Cada documento responde una pregunta distinta. Si dos se contradicen, gana el de más arriba:

| Nivel | Documento | Responde | Leer cuando… |
|:--:|:--|:--|:--|
| 1 | `PROTOCOLO_TT.pdf` *(no versionado)* | Lo comprometido ante la academia | Hay duda sobre el alcance oficial |
| 2 | [`CONTEXTO.md`](CONTEXTO.md) | **Qué** hay que construir, con qué criterios y en qué orden; compromiso vs. extensión; riesgos | **Antes de cualquier decisión de alcance** |
| 3 | [`Avances/Documentation.md`](Avances/Documentation.md) | **Cómo** está implementado el sistema oficial: hardware, protocolo serie, hilos, despliegue y bitácora | Se trabaja sobre el sistema de adquisición |
| 3 | [`Metodologia/`](Metodologia/README.md) | **Cómo** se hizo cada objetivo: material, procedimiento, ecuaciones, decisiones y resultados de cada corrida (un archivo por objetivo) | Se redacta la tesina o se retoma un análisis |
| 3 | READMEs de carpeta ([`Avances/`](Avances/README.md), [`Exploration/`](Exploration/README.md), [`Escrito/`](Escrito/README.md), [`SALIDAS/`](SALIDAS/README.md)) | Qué hay en cada carpeta y para qué sirve | Se busca un archivo |
| — | [`CHANGELOG.md`](CHANGELOG.md) | Qué cambió entre versiones | Se corta una versión o se busca cuándo cambió algo |
| — | [`CLAUDE.md`](CLAUDE.md) y [`.claude/agents/`](.claude/agents/) | Guía del repo para Claude Code y agentes del proyecto (`buscador`, `evaluador`, `programador`, `redactor`, `verificador`, `versionador`) | Se trabaja con Claude Code |

---

## 5. Estructura del repositorio

```
.
├── README.md                 ← este archivo: qué es, qué será, cómo va
├── CONTEXTO.md               ← fuente de verdad de alcance (destila el protocolo)
├── CHANGELOG.md              ← historial de versiones
├── CLAUDE.md                 ← guía para Claude Code (incluye el rol de la IA)
├── REGISTRO_IA.md            ← control interno de apoyo de IA (no va en la tesina)
├── GUIA_GIT.md               ← comandos de git para trabajar en ramas (copiar y pegar)
├── requirements.txt
├── Avances/                  ← SISTEMA OFICIAL (validado o en uso), una carpeta por objetivo
│   ├── Documentation.md      ← documentación técnica y bitácora
│   ├── obj2_dispositivo/     ← Obj. 2 (cerrado)
│   │   ├── monitor_8LR.py        ← adquisición + sincronización + audio en vivo
│   │   ├── esp32_8micLR.txt      ← firmware Master/Slave (Arduino, renombrar a .ino)
│   │   ├── geometria.json        ← posiciones de los 8 mics (placeholders por ahora)
│   │   └── analisis.py, listar_audio.py
│   └── obj3_base_de_datos/   ← Obj. 3 (en pausa): programa de sesión, textos de la grabación de voz y herramienta de revisión
├── Metodologia/              ← registro de metodología por objetivo (insumo para la tesina)
├── Referencias/              ← índice de artículos clave (los PDF se quedan locales)
├── Exploration/              ← PROTOTIPOS (no producción)
│   ├── reconstruccion_sept2026/  ← reconstrucción por etapas + diagnóstico de transporte
│   ├── Primeros_intentos/        ← primeros prototipos (1–4 mics), históricos
│   ├── Geometria_estadistica/    ← fotos de escorpiones para estadística (apoyo al Obj. 1, en curso)
│   ├── Clasificador/             ← clasificador habla/ruido (Obj. 4, en preparación)
│   └── visualizar.py             ← boceto: grafica posiciones de mics de prueba
├── Escrito/                  ← TESINA (LaTeX)
│   ├── tesina/                   ← el escrito real
│   ├── pruebas/                  ← pruebas de LaTeX y del revisor (no es tesina)
│   ├── revision.sty, CODIGOS_REVISION.md  ← marcas de revisión y su referencia
│   ├── RUBRICA_CONCURSO.md       ← rúbrica del concurso (167 pts) y mapa aspecto → archivo
│   └── PLANTILLA.md              ← mapa de la plantilla y registro de sus problemas
├── SALIDAS/                  ← resultados generados (.png, .csv), no versionados
└── .claude/                  ← agentes y configuración compartida de Claude Code
```

---

## 6. Inicio rápido

### Entorno

En Windows, un venv por máquina, **fuera del repo**. El repo está en OneDrive, y un venv no se puede mover entre máquinas: guarda la ruta absoluta del Python con que se creó. Si OneDrive lo sincroniza, deja de funcionar en la otra máquina (`No Python at '...'`). Lo único compartido es `requirements.txt`.

```powershell
# Windows (PowerShell), una vez por máquina, desde la raíz del repo
py -3.11 -m venv "$env:USERPROFILE\.venvs\tt"
& "$env:USERPROFILE\.venvs\tt\Scripts\python.exe" -m pip install -r requirements.txt
& "$env:USERPROFILE\.venvs\tt\Scripts\Activate.ps1"     # en cada terminal nueva
```

En la Raspberry Pi no aplica: no usa OneDrive y el venv puede quedarse en `venv/`, dentro del repo ([`Documentation.md` §12.4](Avances/Documentation.md#124-entorno-python)).

En VS Code: *Python: Select Interpreter* → `~/.venvs/tt`. La elección se guarda en cada máquina, no en el repo.

### Adquisición en vivo (requiere hardware)

Conectar **ambos** ESP32-S3 por USB **antes** de arrancar:

```bash
python Avances/obj2_dispositivo/monitor_8LR.py                 # teclas: 1–4 par de mics · g grabar · q salir
```

Puertos (`ESP1_PORT`, `ESP2_PORT`), audio (`AUDIO_DEVICE_INDEX`, `SKIP_AUDIO`), modo demo (`AUTO_CYCLE_SECONDS`) y despliegue en Raspberry Pi: [`Documentation.md` §4 y §12](Avances/Documentation.md#4-arquitectura-python-monitor_8lrpy).

### Análisis offline de una grabación

Ajustar `ARCHIVO` y `MIC_ACTIVO` en `Avances/obj2_dispositivo/analisis.py` y correr `python Avances/obj2_dispositivo/analisis.py`.

---

## 7. Convenciones de trabajo

- **Compromiso antes que extensión.** Lo que está en el protocolo se cierra primero; lo demás solo refuerza ([`CONTEXTO.md` §0](CONTEXTO.md#0-regla-de-oro)).
- **`Exploration/` → `Avances/`.** Se prototipa en `Exploration/`; solo lo verificado se promueve a `Avances/`.
- **Resultados a `SALIDAS/<tema>/`**, una subcarpeta por tema; nunca a la raíz, a `Avances/` ni sueltos en `SALIDAS/` ([`SALIDAS/README.md`](SALIDAS/README.md)).
- **Python + NumPy vectorizado**, sin loops de Python por muestra en tiempo real. La decisión de no usar Rust está en [`Documentation.md` §14.1](Avances/Documentation.md#141-python-vs-rust-vs-híbrido-sept-2026).
- **Ramas:** nadie hace commit directo a `main`. Cada tarea va en su rama, `persona/tarea` (p. ej. `arturo/portada`), y entra a `main` por **Pull Request** en GitHub. Para empezar: `git switch main`, `git pull --ff-only` y `git switch -c persona/tarea`. Para integrar: `git push -u origin persona/tarea` y abrir el PR. Comandos para copiar y pegar en [`GUIA_GIT.md`](GUIA_GIT.md); detalle en `CLAUDE.md`, "Flujo de trabajo con git".
- **Commits** en español con prefijo convencional (`feat:`, `fix:`, `docs:`, `perf:`, `chore:`). Cada Pull Request que cambie el sistema trae su entrada en `[Unreleased]` del `CHANGELOG.md`; cortar la versión es decisión del autor.
- **Mantener sincronizados** `CONTEXTO.md` §3.4 y la tabla de la [§3](#3-estado-actual) de este README cuando cambie el estado de un objetivo.

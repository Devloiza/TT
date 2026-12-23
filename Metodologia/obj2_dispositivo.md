# Obj. 2: Dispositivo de adquisición multimicrófono

> **Objetivo específico 2** ([`CONTEXTO.md` §2.3](../CONTEXTO.md#23-objetivos-específicos-textual-del-protocolo)): diseñar un dispositivo de adquisición multimicrófono basado en los mecanismos de detección vibracional propuestos.

**Estado:** 🟢 cerrado ([`CONTEXTO.md` §3.4](../CONTEXTO.md#34-dónde-estamos-actualizar-conforme-avance)). La electrónica está en PCB definitiva y la adquisición de 8 micrófonos está validada de extremo a extremo en PC y en Raspberry Pi 4/5. Quedan pendientes que afectan a objetivos posteriores (§7).

**Qué es este documento:** el resumen de **cómo se resolvió** el objetivo: qué se construyó, por qué, cómo se validó y qué decisiones se tomaron. El detalle de implementación (pines, protocolo, hilos, despliegue) está en [`Avances/Documentation.md`](../Avances/Documentation.md), y aquí se enlaza en vez de repetirse.

**Autoría:** el diseño, el hardware y las pruebas son de los autores. En el firmware, el monitor y la documentación hubo apoyo de Claude desde septiembre de 2026 (detalle en [`REGISTRO_IA.md`](../REGISTRO_IA.md)).

---

## 1. Compromisos del protocolo que este objetivo atiende

| Compromiso | Qué pide | Cómo se atiende |
|:--|:--|:--|
| Obj. 2 | Un dispositivo de adquisición multimicrófono | Dos ESP32-S3 con 8 micrófonos I2S, sincronizados, y un monitor en Python que entrega frames de 8 canales (§3) |
| p. 7 | "Cuatro pares de micrófonos" con separaciones diferenciadas | 4 pares LR (LR1–LR4), uno por bus I2S (§3.1). Las separaciones las fija el Obj. 1 |
| C5 | El arreglo de comparación usa el **mismo número de micrófonos (8)** | Los 8 micrófonos se usan en las dos geometrías |
| D3 | El arreglo lineal de comparación usa **el mismo sistema físico** reconfigurado | Micrófonos en **bases movibles**: se cambia la geometría sin cambiar el hardware ni reimprimir nada |
| D9, Gantt meta 5 | Implementación del sistema de adquisición en PCB | ✅ Cumplida: una PCB para los dos ESP32-S3 y una PCB acondicionada por micrófono, unidas por cables |
| Gantt, metas 1–5 | Diseño, selección de hardware, prototipado, ajustes y PCB ([`CONTEXTO.md` §3.3](../CONTEXTO.md#33-correspondencia-con-el-gantt-tabla-2-del-protocolo)) | §4 |

## 2. Material

| Elemento | Detalle | Referencia |
|:--|:--|:--|
| Microcontroladores | 2 × ESP32-S3 (Master y Slave), con el mismo firmware; el rol se elige con `IS_MASTER`. Cada placa tiene un USB-C con hub interno: USB nativo (VID `303A`) y puente UART CH343 (VID `1A86`) | [`Documentation.md` §1](../Avances/Documentation.md#1-hardware) |
| Micrófonos | 8 × ICS-43434, MEMS con salida digital I2S. Cuatro por placa, dos por bus I2S (canal izquierdo y derecho con el pin L/R) | [`Documentation.md` §1.2](../Avances/Documentation.md#12-conexión-de-micrófonos-ics-43434-i2s) |
| PCB | Una para los dos ESP32-S3 y una acondicionada por micrófono, unidas por cables | [`CONTEXTO.md` D9](../CONTEXTO.md#25-compromisos-de-diseño-fáciles-de-perder-de-vista) |
| Montaje | Bases movibles para los micrófonos; el cableado da unos 20 cm desde el centro (de ahí el radio máximo del Obj. 1) | [`obj1_geometria.md` §8](obj1_geometria.md) |
| Computadora | PC con Windows, o Raspberry Pi 4/5 como equipo dedicado | [`Documentation.md` §12](../Avances/Documentation.md#12-despliegue-en-raspberry-pi-sept-2026) |
| Firmware | Arduino IDE, core `esp32` de Espressif **3.3.11 o superior**, librería `Adafruit_NeoPixel`: [`Avances/obj2_dispositivo/esp32_8micLR.txt`](../Avances/obj2_dispositivo/esp32_8micLR.txt) | [`Documentation.md` §1.4](../Avances/Documentation.md#14-configuración-arduino-ide) |
| Software | Python con `pyserial`, `numpy` y `pyaudio`: [`Avances/obj2_dispositivo/monitor_8LR.py`](../Avances/obj2_dispositivo/monitor_8LR.py) | [`Documentation.md` §4](../Avances/Documentation.md#4-arquitectura-python-monitor_8lrpy) |

_(Por completar por el autor: por qué se eligieron el ESP32-S3 y el ICS-43434, con qué herramienta se diseñaron las PCB y dónde están sus archivos, y el costo frente a los $2,000 de hardware y $1,000 de PCB de [`CONTEXTO.md` §2.6](../CONTEXTO.md#26-presupuesto-comprometido).)_

## 3. Arquitectura

```
[ICS-43434 ×4]──I2S (2 buses)──[ESP32-S3 Master]──USB nativo──┐
        │                              │ SYNC (GPIO10)          ├──► Python: lectores ─► sincronizador ─► frame (512, 8)
[ICS-43434 ×4]──I2S (2 buses)──[ESP32-S3 Slave ]──USB nativo──┘
```

### 3.1 Captura en cada placa

- **I2S:** dos buses por placa (bus 0: mics 1 y 2; bus 1: mics 3 y 4), cada uno en modo estéreo. El ESP32-S3 es maestro del bus y genera los relojes. Lee palabras de 32 bits a **16 kHz** con búferes DMA de 16 × 512.
- **Conversión de cada muestra:** el ICS-43434 entrega el dato justificado a la izquierda en 32 bits. El firmware toma los 16 bits altos y usa los 2 bits bajos para el **número de canal**:

$$x_{16} = \big((x_{32} \gg 16)\ \&\ \texttt{0xFFFC}\big)\ |\ \text{id}, \qquad \text{id} \in \{0, 1, 2, 3\}$$

- **Frame:** 512 muestras por canal, intercaladas `[Mic1_s0, Mic2_s0, Mic3_s0, Mic4_s0, Mic1_s1, …]`, en int16: $512 \times 4 \times 2 = 4096$ bytes, que equivalen a 32 ms de audio.
- **Tasa por placa:** $16\,000 \times 4 \times 2 = 128\,000$ B/s.

Detalle en [`Documentation.md` §2.2–2.4](../Avances/Documentation.md#22-formato-del-frame-de-audio).

### 3.2 Transporte

- El audio sale por `Serial`, el **USB nativo** del ESP32-S3; por ahí el baud no importa. La depuración sale aparte por `Serial0` (UART0, puerto CH343).
- Requisito: `USB CDC On Boot = Enabled` y `USB Mode = Hardware CDC and JTAG` en **cada** placa. Si no, `Serial` se vuelve la UART0 y el audio se mezcla con la depuración.
- **Protecciones (2026-11-07):**
  - el firmware no compila (`#error`) si esa configuración o la versión del core no son las correctas;
  - el monitor rechaza puertos cuyo VID no sea `303A`.

Detalle e historia de la corrección en [`Documentation.md` §2.1](../Avances/Documentation.md#21-transporte).

### 3.3 Sincronización entre placas

- **En hardware, al arranque:** el Master espera 500 ms y envía un pulso de 10 µs por GPIO10. El Slave lo espera (hasta 15 s) antes de iniciar el I2S, así que las dos placas empiezan a muestrear juntas. Un LED indica el rol y si el pulso llegó o hubo timeout ([`Documentation.md` §3.1](../Avances/Documentation.md#31-pulso-sync-al-arranque), §1.3).
- **En software:** el hilo sincronizador empareja un frame de cada placa. Si uno no llega en 50 ms, descarta los dos para no acumular desfase ([`Documentation.md` §3.2](../Avances/Documentation.md#32-sincronización-de-frames-en-python-software)).

### 3.4 Recepción en Python

- **Hilos:** un lector por placa, el sincronizador, el reproductor del par activo, las estadísticas y el teclado. Se comunican por colas de 8 frames que descartan el más antiguo si se llenan ([`Documentation.md` §4.3–4.4](../Avances/Documentation.md#43-arquitectura-de-hilos-pruebas)).
- **Alineación del flujo:** el lector acepta la sincronización solo si los bits de canal forman el patrón `[0, 1, 2, 3]` en **3 grupos consecutivos** (`N_VERIF_SYNC`). Con un solo grupo, 4 muestras de audio calzan por azar con probabilidad $2^{-8} = 1/256$; con tres, $2^{-24} \approx 1/16.7$ millones. La búsqueda prueba las dos paridades de byte, porque un corrimiento de un número impar de bytes no se recupera buscando sobre muestras ya agrupadas. Está vectorizada con NumPy ([`Documentation.md` §4.5](../Avances/Documentation.md#45-proceso-de-sincronización-inicial-del-stream)).
- **Salida:** frames `(512, 8)` en float32, normalizados dividiendo entre 32 768 ([`Documentation.md` §4.6](../Avances/Documentation.md#46-normalización-de-audio)). Es el punto de entrada del DAS (Obj. 5, [`Documentation.md` §6](../Avances/Documentation.md#6-punto-de-extensión-das-beamforming)).
- **Correspondencia** de los 8 micrófonos con los pares LR1–LR4 y la nomenclatura de la PCB: [`Documentation.md` §5.2](../Avances/Documentation.md#52-correspondencia-micrófonospares-del-arreglo).

## 4. Desarrollo

| Periodo | Qué se hizo |
|:--|:--|
| Hasta el 2026-06-25 | Prototipos de 1 micrófono (ESP32-WROOM), 2 y 4 micrófonos (ESP32-S3); el de 4 ya llevaba el número de canal en los bits bajos ([`Exploration/Primeros_intentos/`](../Exploration/README.md#primeros_intentos)). Definición del protocolo de comunicación y pruebas con los micrófonos ([`Documentation.md` §11](../Avances/Documentation.md#11-avances)) |
| Ago–sep 2026 | Cerca de un mes sin lograr una sincronización estable del sistema completo |
| 2026-09-06 | **Reconstrucción por etapas**, cada una con su prueba: transporte puro, 1 micrófono, 4 micrófonos en una placa y sistema completo con SYNC. La última se promovió a los archivos oficiales (`v0.1.0`; [`Documentation.md` §10](../Avances/Documentation.md#10-reconstrucción-por-etapas-sept-2026)) |
| 2026-09-06/07 | Despliegue en Raspberry Pi 4/5, corrección de falsos positivos de sincronización y de la paridad de byte, autoarranque con systemd (`v0.2.0`; [`Documentation.md` §12](../Avances/Documentation.md#12-despliegue-en-raspberry-pi-sept-2026)) |
| Hasta oct 2026 | PCB definitiva (meta 5), registrada como cumplida el 2026-10-07 |
| 2026-11-07 | Causa real del desalineamiento periódico: una placa tenía `USB CDC On Boot` desactivado. Paso al USB nativo y protecciones (§3.2) |
| 2026-11-07/15 | Prueba a 32 kHz y decisión de quedarse en 16 kHz (§6) |

**Lección de método:** la reconstrucción por etapas encontró los errores que la depuración directa del sistema completo no había encontrado en un mes, porque cada etapa se verificaba por separado. Aun así, su conclusión sobre el baud resultó ser un síntoma: la causa era la configuración `USB CDC On Boot` ([`Documentation.md` §10](../Avances/Documentation.md#10-reconstrucción-por-etapas-sept-2026), revisión de nov 2026).

## 5. Validación

| Fecha | Prueba | Resultado |
|:--|:--|:--|
| 2026-09-06 | Etapas 1a, 1b, 2 y 3 de la reconstrucción | Todas OK. Sistema completo: SYNC inmediato en las dos placas y 0 underruns |
| 2026-09-06 | Sistema completo en Raspberry Pi 4/5 | 8 micrófonos + SYNC + audio de salida funcionando |
| 2026-11-07 | `transport_check.py` por USB nativo | Sin huecos durante el flujo a 128, 256 y 512 kB/s en una placa, y a 256 kB/s por placa con las dos a la vez. El único hueco es al arranque (búfer de 16 KB con datos viejos) |
| 2026-11-07 | Sistema completo por los puertos nativos | Cero realineamientos, aun con la depuración activa |
| 2026-11-07 | 32 kHz con `CHUNK = 1024` en PC, ~13 min, sin audio | 25 083 frames sincronizados; 0 descartados, 0 underruns, 0 errores y 0 realineamientos |

El sistema necesita 128 kB/s por placa a 16 kHz, así que el transporte tiene margen de al menos 2× con las dos placas a la vez.

## 6. Decisiones

| Fecha | Decisión |
|:--|:--|
| 2026-09-06 | Reconstruir el sistema por etapas en lugar de seguir depurando el sistema completo |
| 2026-09-08 | Quedarse en Python + NumPy vectorizado, sin Rust, hasta medir un cuello de botella real ([`Documentation.md` §14.1](../Avances/Documentation.md#141-python-vs-rust-vs-híbrido-sept-2026)) |
| 2026-10-07 | PCB definitiva, sin cambios planeados (D9 cumplida; fecha del registro, no de la fabricación) |
| 2026-11-07 | Audio por el USB nativo, con verificación de la configuración en el firmware y del VID en el monitor. El collar deja de ser pendiente: no es compromiso del protocolo |
| 2026-11-15 | **16 kHz y `CHUNK = 512`.** Todo el procesamiento y la evaluación trabajan a 16 kHz (PESQ en banda ancha, GTCRN, los modelos previstos); grabar a 32 kHz solo obligaría a bajar la tasa. La prueba a 32 kHz queda como evidencia de que el transporte lo soportaría |

## 7. Limitaciones y pendientes

Ninguno reabre el Obj. 2, pero afectan a los objetivos posteriores:

- **Alineación entre placas en grabaciones largas** ([`CONTEXTO.md` R8](../CONTEXTO.md#5-riesgos-conocidos)), sin verificar. El SYNC alinea solo el arranque. *Hipótesis por validar (Claude, 2026-11-30):* cada placa genera su propio reloj I2S, así que sus tasas de muestreo podrían separarse poco a poco. Además, al abrir los puertos, cada placa puede entregar hasta 16 KB viejos (unos 4 frames, ~128 ms); si una entrega más que la otra, el sincronizador emparejaría frames de momentos distintos. La continuidad del transporte ya está verificada, pero no prueba la alineación entre placas: cada par que se escucha es de una sola placa. Prueba decidida por el autor (2026-11-30): grabar con `g` unos minutos, con un aplauso al inicio y otro al final, y correlacionar un micrófono de cada placa; si el retardo cambia entre los dos aplausos, hay deriva. **Hay que cerrarlo antes de empezar el DAS (Obj. 5).**
- **Resolución de 14 bits efectivos.** Los 2 bits bajos llevan el número de canal (§3.1). El rango dinámico teórico de cuantización baja de unos 98 dB (16 bits) a unos 86 dB ($6.02N + 1.76$ dB con $N = 14$).
- **Ganancia de cada micrófono sin calibrar.** Hace falta para usar diferencias de amplitud ([`CONTEXTO.md` R10](../CONTEXTO.md#5-riesgos-conocidos)).
- **Pruebas pendientes** ([`Documentation.md` §13](../Avances/Documentation.md#13-pendientes)):
  - [ ] la grabación (`g`) del monitor con los 8 micrófonos, revisando el WAV (desde el 2026-12-22 ya no guarda `.npy`);
  - [ ] una corrida larga en la Raspberry Pi por los puertos nativos.
- **Geometría:** `geometria.json` sigue con placeholders. Es del Obj. 1.

## 8. Reproducir

1. **Flashear cada placa** con [`Avances/obj2_dispositivo/esp32_8micLR.txt`](../Avances/obj2_dispositivo/esp32_8micLR.txt) (renombrado a `.ino`), con `IS_MASTER` en 1 para el Master y 0 para el Slave, y la configuración de [`Documentation.md` §1.4](../Avances/Documentation.md#14-configuración-arduino-ide). Revisarla después de cada cambio de Board, porque se reinicia.
2. **Conectar las dos placas por USB** antes de correr Python.
3. **Correr** `python Avances/obj2_dispositivo/monitor_8LR.py`. Los puertos se dan con `ESP1_PORT` y `ESP2_PORT` (por defecto `COM7` y `COM5`); teclas y opciones en [`Documentation.md` §4.8](../Avances/Documentation.md#48-comandos-en-tiempo-de-ejecución) y en `CLAUDE.md`.
4. **Raspberry Pi:** [`Documentation.md` §12](../Avances/Documentation.md#12-despliegue-en-raspberry-pi-sept-2026).
5. **Diagnóstico del transporte:** `transport_check.py` y `diag_raw_dump.py` en [`Exploration/reconstruccion_sept2026/`](../Exploration/reconstruccion_sept2026/).

## 9. Referencias

_(Por agregar y verificar: hojas de datos del ESP32-S3 y del ICS-43434.)_

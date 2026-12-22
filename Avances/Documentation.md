# Documentación del Sistema de Adquisición — TT

## Contexto general

Este documento sirve como referencia técnica y bitácora de progreso para el Trabajo Terminal:

> **"Sistema de localización acústica multimicrófono basado en mecanismos de detección vibracional de escorpiones para la mejora de la inteligibilidad del habla en entornos acústicamente adversos"**
> UPIITA-IPN — Ingeniería Biónica — Semestre 2026/2
> Proyecto: `DTA.MI.2026-2.5BM1.LMP.01`

El sistema de adquisición está compuesto por **dos ESP32-S3** conectados vía USB a una PC con Python. Cada ESP captura 4 micrófonos ICS-43434 mediante dos buses I2S y transmite los datos en un formato interleaved por USB CDC. Python recibe ambos flujos, los sincroniza y los combina en frames de 8 canales listos para DAS (Delay-and-Sum beamforming).

### Fuente de verdad del proyecto

Todo lo técnico en este repositorio debe estar al servicio de lo que se comprometió en **`PROTOCOLO_TT.pdf`** (raíz del repo, no versionado en git por ser documento institucional) — ese archivo es la referencia autoritativa de alcance, no este documento.

> **Ver `CONTEXTO.md`** (raíz del repo): es el documento base que destila el protocolo en compromisos verificables, criterios de éxito numéricos, compromisos de diseño implícitos, el orden de construcción con sus dependencias, y las extensiones opcionales. Este documento (`Documentation.md`) describe *cómo* está implementado el sistema; `CONTEXTO.md` define *qué* hay que construir y en qué orden.

Lo esencial, para no perderlo de vista:

**Hipótesis:** Un sistema de localización acústica y mejora del habla basado en un arreglo de micrófonos inspirado en las *slit sensilla* de los escorpiones permite incrementar ≥10% las métricas **STOI** y **PESQ** frente a señales degradadas con ruido, y mejorar ≥3 dB la **SNR** respecto a un arreglo lineal uniforme con beamforming delay-and-sum (DAS) convencional — bajo SNR de entrada entre **−5 dB y 10 dB**.

**Objetivo general:** Desarrollar un sistema de adquisición y procesamiento de audio enfocado en localizar la fuente del habla y mejorar su inteligibilidad en entornos acústicamente adversos, basado en el sensado vibracional del escorpión durante su fase de depredación.

**Objetivos específicos:**
1. Adaptar la geometría/muestreo espacial de las slit sensilla a un arreglo multimicrófono **no uniforme** (diferencias de amplitud y tiempo de llegada).
2. Diseñar el dispositivo de adquisición multimicrófono. *(hecho — ver secciones 1-4 y 10)*
3. Recopilar base de datos de habla, ruido y habla+ruido.
4. Elaborar un modelo de clasificación habla/ruido.
5. Implementar estimación de DOA + beamforming inspirado en el mecanismo vibracional.
6. Integrar adquisición + clasificación + localización + procesamiento.
7. **Comparar contra un arreglo lineal uniforme del mismo número de mics (8), con DAS convencional**, mismas condiciones, SNR −5 a 10 dB. **Con el mismo sistema físico de adquisición** (mismas 2 placas ESP32-S3, mismos 8 micrófonos) reconfigurado geométricamente entre el arreglo bioinspirado no uniforme y uno lineal uniforme — solo cambia la disposición física de los mics y el `geometria.json` correspondiente, no el hardware de captura.
8. Evaluar el sistema (SNR, PESQ, STOI) en ese mismo rango de SNR.

La geometría no uniforme (4 pares LR1-LR4 con separaciones diferenciadas $d_1$-$d_4$) ya está reflejada en la estructura de pines/pares de este documento (secciones 1.1, 4.2, 5.2) y en el placeholder de `geometria.json` — falta llenarlo con las mediciones reales (ver Pendientes).

---

## 1. Hardware

### 1.1 Asignación de pines ESP32-S3

Los **dos ESP32-S3 comparten el mismo esquema de pines** (el firmware diferencia Master/Slave solo por la constante `IS_MASTER`).

| GPIO | Bus I2S | Función    | Micrófono(s)       |
|:----:|:-------:|:----------:|:------------------:|
| 4    | Bus 0   | WS (LRCLK) | Mic 1 + Mic 2      |
| 5    | Bus 0   | SCK (BCLK) | Mic 1 + Mic 2      |
| 6    | Bus 0   | SD (DATA)  | Mic 1 + Mic 2      |
| 11   | Bus 1   | WS (LRCLK) | Mic 3 + Mic 4      |
| 12   | Bus 1   | SCK (BCLK) | Mic 3 + Mic 4      |
| 13   | Bus 1   | SD (DATA)  | Mic 3 + Mic 4      |
| 10   | —       | SYNC       | Master→Slave       |
| 38   | —       | NeoPixel   | LED RGB (WS2812)   |

> **Nota:** El pin SYNC (GPIO10) es **salida en el Master** y **entrada en el Slave**. Solo se usa durante el arranque para alinear el inicio de los dos flujos I2S.

### 1.2 Conexión de micrófonos ICS-43434 (I2S)

Cada bus I2S soporta dos micrófonos en modo estéreo usando el pin L/R:

| Micrófono | Bus | L/R pin | Canal I2S |
|:---------:|:---:|:-------:|:---------:|
| Mic 1     | 0   | GND     | Left      |
| Mic 2     | 0   | VCC     | Right     |
| Mic 3     | 1   | GND     | Left      |
| Mic 4     | 1   | VCC     | Right     |

> **Nota:** El mismo esquema aplica en ambas placas. En ESP1 los micrófonos son Mic1–Mic4; en ESP2 son Mic5–Mic8 (Python los distingue por puerto COM, no por el firmware).

### 1.3 Identificación visual de placas (LED RGB)

Durante los primeros 5 segundos del arranque el LED indica el rol:

| Color  | Rol    | Puerto COM (ejemplo) |
|:------:|:------:|:--------------------:|
| Azul   | Master | COM7 (USB nativo)    |
| Rojo   | Slave  | COM5 (USB nativo)    |
| Verde  | —      | Parpadeo al recibir/enviar pulso SYNC |

> **Nota sobre el orden de color:** el LED de esta placa física está cableado en orden **RGB real, no GRB** (a pesar de ser un WS2812/NeoPixel "genérico") — se confirmó porque con `NEO_GRB` declarado en el firmware, rojo y verde salían intercambiados. El firmware ya declara `NEO_RGB` en el constructor de `Adafruit_NeoPixel`, así que los colores de esta tabla son los que deberías ver en la placa. Si vuelves a ver rojo/verde invertidos tras algún cambio, revisa que esa declaración siga en `NEO_RGB`.

> Los puertos COM se deben ajustar en `monitor_8LR.py` según el equipo de desarrollo. Ver sección 4.

### 1.4 Configuración Arduino IDE

| Parámetro       | Valor                         |
|:---------------:|:-----------------------------:|
| Board           | ESP32S3 Dev Module            |
| USB CDC On Boot | Enabled                       |
| USB Mode        | Hardware CDC and JTAG         |
| Flash Size      | 16MB (128Mb)                  |
| PSRAM           | OPI PSRAM                     |

> **Importante:** `USB CDC On Boot: Enabled` es obligatorio. Sin esto el ESP no aparece como puerto COM al conectarse.

---

## 2. Protocolo de comunicación ESP32 a Python

### 2.1 Transporte

> **CORRECCIÓN (7 nov 2026) — vigente.** El audio debe ir por el **USB nativo** del ESP32-S3 (VID:PID `303A:1001`), no por la UART.
>
> - **Configuración que debe tener cada placa al flashear:** `USB CDC On Boot = Enabled` y `USB Mode = Hardware CDC and JTAG`.
>   - Con eso, `Serial` (audio) sale por el USB nativo y `Serial0` (depuración) por la UART0, que llega al PC por el chip CH343 (`1A86:55D3`).
>   - Son **canales independientes**, como en los primeros prototipos.
> - Cada placa usa un solo conector USB-C con un hub interno, así que en el PC aparecen **dos COM por placa**: el nativo y el CH343. Python debe abrir el **nativo** (en el equipo de desarrollo, COM7 para el Master y COM5 para el Slave). Se identifica con `python -m serial.tools.list_ports -v`.
> - **Qué pasó en la reconstrucción:** la conclusión de septiembre de que "`Serial` y `Serial0` comparten la UART" solo es cierta cuando `USB CDC On Boot` está en *Disabled*. En ese caso `Serial` se vuelve la UART0.
>   - Esa opción se reinicia, por ejemplo, al cambiar de Board en Arduino IDE (§10). En noviembre, una de las dos placas la tenía desactivada.
>   - Por eso el audio salía por el CH343 y hacía falta igualar el baud a 3 M.
>   - El ~0.2 % de "desalineamiento esperado" era la línea de depuración que el firmware imprime cada 500 frames (1/500 = 0.2 %, cada ~16 s), mezclada en el mismo canal que el audio.
> - **Verificado el 2026-11-07:**
>   - Con los puertos nativos, cero realineamientos aun con `DEBUG true`.
>   - Con `transport_check.py` por USB nativo: transporte limpio (sin huecos durante el stream) a 128, 256 y 512 kB/s en una placa, y a 256 kB/s en las dos placas a la vez. Equivale a 4 mics por placa a 16, 32 y 64 kHz.
>   - El único hueco que reporta `transport_check.py` es al arranque. Es el búfer de 16 KB (`setTxBufferSize`) con datos viejos que el ESP empezó a enviar antes de que Python abriera el puerto.
> - Por el USB nativo **el baud no importa**. Solo importa si se lee por el CH343 (UART).
>
> **CORRECCIÓN (sept 2026), superada por la de arriba:** Este documento asumía que la transmisión iba por **USB CDC nativo** y que el baud era ignorado por el driver USB. Se comprobó experimentalmente (Etapa 1a de reconstrucción, ver sección 10) que **eso es falso en este hardware**: `Serial` y `Serial0` terminan compartiendo el mismo periférico UART físico, con un reloj real. Si el baud pedido por Python no coincide EXACTAMENTE con el baud de `Serial.begin()`/`Serial0.begin()` en el firmware, se produce corrupción de bits (patrón característico: solo aparecen valores como `0x00`/`0x80`, nunca basura aleatoria completa) o, si el baud es demasiado bajo, un cuello de botella real en la tasa de datos.
>
> **Valor validado y usado en todo el proyecto desde sept 2026: `3,000,000` baud**, en firmware (`Serial.begin(3000000)` y `Serial0.begin(3000000)`) y en Python (`serial.Serial(puerto, 3000000, ...)`) a la vez. Ver `Exploration/reconstruccion_sept2026/transport_check.py` para la prueba de integridad que lo comprobó.

La transmisión de audio se realiza por `Serial` (USB nativo) en el firmware de Arduino. El debug del firmware (mensajes de texto) sale por `Serial0` (UART0, puerto CH343).

- Con `USB CDC On Boot = Enabled` son canales independientes, y el baud que pide Python para el puerto nativo no importa.
- El firmware sigue abriendo ambos a 3,000,000. Para ver la depuración por el CH343 hay que abrir ese puerto a ese baud, por ejemplo con `python -m serial.tools.miniterm COM8 3000000`.

### 2.2 Formato del frame de audio

Cada iteración del `loop()` del firmware genera un **frame** de 512 muestras por canal. La estructura del buffer que se envía por USB es:

```
Frame = CHUNK_SAMPLES × 4 canales × 2 bytes = 512 × 4 × 2 = 4096 bytes
```

El buffer está organizado como muestras **int16 interleaved** en el orden:

```
[Mic1_s0, Mic2_s0, Mic3_s0, Mic4_s0,  Mic1_s1, Mic2_s1, Mic3_s1, Mic4_s1, ...]
```

donde `s0`, `s1`... son las muestras consecutivas en el tiempo.

### 2.3 Codificación de canal en los bits bajos

Cada muestra int16 lleva el **ID de canal codificado en los bits [1:0]**:

| Bits [1:0] | Canal | Posición en frame |
|:----------:|:-----:|:-----------------:|
| `00` (0)   | Mic 1 | Bus0-Left         |
| `01` (1)   | Mic 2 | Bus0-Right        |
| `10` (2)   | Mic 3 | Bus1-Left         |
| `11` (3)   | Mic 4 | Bus1-Right        |

La máscara `0xFFFC` limpia los dos bits bajos para recuperar el audio puro. Python aplica esta máscara con `np.int16(-4)`.

**¿Por qué esta codificación?**
Permite detectar desalineamiento del stream: si los primeros 4 valores del frame no tienen IDs `[0, 1, 2, 3]` en ese orden, el frame está corrido y Python lo realinea buscando el patrón correcto.

### 2.4 Proceso de obtención del dato de audio en el firmware

```
I2S RX (32 bits) → shift right 16 bits → int16 → AND 0xFFFC → OR ID_MIC
```

Los micrófonos ICS-43434 entregan datos justificados a la izquierda en 32 bits. Al hacer `>> 16` se obtienen los 16 bits más significativos como un int16. Los 2 bits menos significativos del resultado se usan para inyectar el ID de canal.

---

## 3. Sincronización hardware entre ESP32s

### 3.1 Pulso SYNC al arranque

Al iniciar, el Master espera 500 ms para que el Slave esté listo y luego envía un pulso de 10 µs en GPIO10. El Slave espera ese pulso (timeout 15 s) antes de comenzar a leer el I2S. Esto alinea el inicio del muestreo en ambas placas.

```
Master:                   Slave:
  delay(500ms)              wait for SYNC pulse
  SYNC_PIN → HIGH           (timeout 15s)
  delay(10µs)
  SYNC_PIN → LOW
  → inicia I2S              → inicia I2S
```

### 3.2 Sincronización de frames en Python (software)

Python alinea los frames de los dos ESP en el **hilo sincronizador** (`hilo_sincronizador`). Si uno de los dos ESP no entrega un frame en 50 ms, ambos se descartan para evitar desfase acumulativo. Este es el punto de extensión donde se implementará el DAS.

---

## 4. Arquitectura Python (`monitor_8LR.py`)

### 4.1 Parámetros configurables

| Constante       | Valor por defecto | Descripción                          |
|:---------------:|:-----------------:|:------------------------------------:|
| `ESP1_PORT`     | `"COM7"`          | Puerto del Master (Mics 1-4). Se puede sobreescribir con la variable de entorno `ESP1_PORT` (ej. `/dev/ttyACM1` en Linux/Raspberry Pi) sin tocar el código — ver sección 12. |
| `ESP2_PORT`     | `"COM5"`          | Puerto del Slave (Mics 5-8). Igual, sobreescribible con `ESP2_PORT`. |
| `ESP_BAUD`      | `3000000`         | Baud del puerto serial. Por el USB nativo no importa. Solo debe coincidir con el firmware si se lee por el CH343 (UART), ver sección 2.1 |
| `ESP_RATE`      | `16000`           | Frecuencia de muestreo en Hz. Decidida el 2026-11-15 (se probó 32 kHz, ver sección 11); debe coincidir con `SAMPLE_RATE` del firmware |
| `CHUNK`         | `512`             | Muestras por frame por canal; debe coincidir con `CHUNK_SAMPLES` del firmware |
| `ESP1_MICS`     | `[True]*4`        | Habilitar/deshabilitar Mics 1-4      |
| `ESP2_MICS`     | `[True]*4`        | Habilitar/deshabilitar Mics 5-8      |
| `PAR_ACTIVO`    | `0`               | Par estéreo a reproducir (0–3)       |
| `GEOMETRIA_FILE`| `geometria.json`, junto al script | Archivo de posiciones de micrófonos  |
| `DEBUG`         | `True`            | Imprime mensajes de diagnóstico      |

### 4.2 Pares de micrófonos disponibles para escuchar

| Índice | Descripción               | Columnas en frame 8ch |
|:------:|:-------------------------:|:---------------------:|
| 0      | Mic1+Mic2  ESP1 Bus0      | cols 0, 1             |
| 1      | Mic3+Mic4  ESP1 Bus1      | cols 2, 3             |
| 2      | Mic5+Mic6  ESP2 Bus0      | cols 4, 5             |
| 3      | Mic7+Mic8  ESP2 Bus1      | cols 6, 7             |

### 4.3 Arquitectura de hilos (PRUEBAS)

```
Hilo lector ESP1 ➡️
                    ➡️ Hilo sincronizador ➡️ q_combinada (CHUNK, 8)
Hilo lector ESP2 ➡️                                     ⬇️
                                                  Hilo reproductor
                                                (escucha par activo)
                                                         ⬇️        
                                             Hilo estadísticas (cada 5 s)
                                            Hilo teclado (comandos 1–4, q)
```

| Hilo               | Función                                                    |
|:------------------:|:----------------------------------------------------------:|
| `hilo_lector`      | Lee bytes del puerto serial, valida alineamiento, produce frames (CHUNK, 4) |
| `hilo_sincronizador` | Empareja frames ESP1+ESP2, produce frames (CHUNK, 8) para DAS |
| `reproducir`       | Toma frames 8ch, extrae par activo, escribe a PyAudio      |
| `stats`            | Imprime contadores de OK/ERR/drops/underruns cada 5 s      |
| `escuchar_teclado` | Cambia `PAR_ACTIVO` con teclas 1–4, cierra con q           |

### 4.4 Colas y flujo de datos

| Cola          | Tipo                       | Tamaño máx | Productor          | Consumidor           |
|:-------------:|:--------------------------:|:----------:|:------------------:|:--------------------:|
| `q_esp1`      | `np.ndarray` (CHUNK, 4)    | 8 frames   | hilo_lector ESP1   | hilo_sincronizador   |
| `q_esp2`      | `np.ndarray` (CHUNK, 4)    | 8 frames   | hilo_lector ESP2   | hilo_sincronizador   |
| `q_combinada` | `np.ndarray` (CHUNK, 8)    | 8 frames   | hilo_sincronizador | hilo reproductor     |

> Si una cola está llena, se descarta el frame más antiguo (política drop-oldest) para mantener latencia baja.

### 4.5 Proceso de sincronización inicial del stream

Al arrancar, Python busca en el stream el **patrón de sincronización** `[0, 1, 2, 3]` en los bits [1:0] de 4 muestras consecutivas. Esto garantiza que los frames de audio empiecen en el offset correcto antes de entrar al bucle de lectura. Timeout: 30 s.

> **Robustez del patrón (sept 2026):** el ID de canal son solo 2 bits (4 valores posibles), así que 4 muestras de audio real pueden calzar con `[0,1,2,3]` **por pura casualidad** (~1/256 por intento) y producir un falso positivo de sincronización — el código quedaba "sincronizado" en un punto que en realidad no era el inicio real de un grupo de canales, y como el error no se detecta hasta el siguiente grupo, esto podía desatar una cascada de desalineamientos consecutivos con offsets erráticos (visto tanto en Windows como, más raramente, en Raspberry Pi — y confirmado porque simplemente reiniciar el script de Python, sin tocar las placas, lo resolvía). **Fix:** tanto `sincronizar()` como el realineamiento en `hilo_lector()` ahora exigen que el patrón se cumpla en **`N_VERIF_SYNC` (3) grupos de 4 muestras consecutivos** antes de aceptarlo (constante ajustable), bajando la probabilidad de falso positivo a ~1/16.7 millones.
>
> **Bug de raíz más grave, encontrado después (sept 2026):** `np.frombuffer(bloque, dtype=np.int16)` reagrupa los bytes en pares FIJOS (0-1, 2-3, 4-5...) desde el byte 0. Si el transporte pierde/agrega un número **impar** de bytes (perfectamente posible — un solo byte, no una muestra completa), el stream se desalinea por un corrimiento impar que ninguna búsqueda dentro de ese array ya reagrupado puede recuperar, sin importar cuánto busque — el reagrupamiento en pares queda fijo desde su creación. Esto explicaba por qué "No se pudo realinear" se repetía frame tras frame de forma persistente en algunos casos (confirmado decodificando a mano un hex real: los bytes tal cual daban un patrón `[2,3,2,2]` sin sentido, pero desplazados 1 byte daban `[2,3,0,1]`, una rotación perfecta y válida de `[0,1,2,3]`). **Fix:** `_buscar_offset_bytes()` prueba ambas paridades de byte (par e impar) por separado, cada una con la verificación de `N_VERIF_SYNC` grupos.
>
> **Nota de performance:** la búsqueda de alineamiento está vectorizada con `numpy.lib.stride_tricks.sliding_window_view` (una sola pasada sobre el bloque) en vez de un loop de Python probando offset por offset — en Raspberry Pi, ese loop era lo bastante lento como para retrasar la lectura del puerto serie y causar aún más desalineamiento (un ciclo vicioso que no se notaba en PC con más CPU disponible).

### 4.6 Normalización de audio

Las muestras int16 se convierten a float32 normalizado `[-1.0, 1.0]` dividiendo entre 32768. Los canales deshabilitados en `ESP1_MICS`/`ESP2_MICS` se fuerzan a `0.0`.

### 4.7 Dependencias Python

```
pip install pyserial pyaudio numpy
```

### 4.8 Comandos en tiempo de ejecución

| Tecla | Acción                         |
|:-----:|:------------------------------:|
| `1`   | Escuchar Mic1+Mic2 (ESP1 Bus0) |
| `2`   | Escuchar Mic3+Mic4 (ESP1 Bus1) |
| `3`   | Escuchar Mic5+Mic6 (ESP2 Bus0) |
| `4`   | Escuchar Mic7+Mic8 (ESP2 Bus1) |
| `q`   | Salir                          |

---

## 5. Archivo `geometria.json`

Este archivo define las posiciones físicas de los 8 micrófonos en el espacio (arreglo). Es necesario para implementar el **DAS (Delay-and-Sum beamforming)** ya que los retardos de compensación dependen de las distancias reales entre micrófonos.

### 5.1 Estructura esperada

```json
{
  "velocidad_sonido": 343,
  "micrófonos": [
    { "id": 1, "x": 0.0, "y": 0.0, "z": 0.0 },
    { "id": 2, "x": 0.0, "y": 0.0, "z": 0.0 },
    ...
    { "id": 8, "x": 0.0, "y": 0.0, "z": 0.0 }
  ]
}
```

> **TODO:** Completar con las mediciones físicas reales del arreglo (separaciones d1–d4 entre pares LR1–LR4 según la geometría inspirada en el escorpión).

### 5.2 Correspondencia micrófonos–pares del arreglo

| ID Mic | Par LR | ESP   | Bus I2S | Canal I2S | Nomenclatura en PCB |
|:------:|:------:|:-----:|:-------:|:---------:| :-: |
| 1      | LR1-L  | ESP1  | Bus 0   | Left      | L2 |
| 2      | LR1-R  | ESP1  | Bus 0   | Right     | L1 |
| 3      | LR2-L  | ESP1  | Bus 1   | Left      | L4 |
| 4      | LR2-R  | ESP1  | Bus 1   | Right     | L3 |
| 5      | LR3-L  | ESP2  | Bus 0   | Left      | R2 |
| 6      | LR3-R  | ESP2  | Bus 0   | Right     | R1 |
| 7      | LR4-L  | ESP2  | Bus 1   | Left      | R4 |
| 8      | LR4-R  | ESP2  | Bus 1   | Right     | R3 |

---

## 6. Punto de extensión: DAS Beamforming

El `hilo_sincronizador` en `monitor_8LR.py` es el **único punto donde se insertará el DAS**. El frame combinado `frame_8ch` de shape `(512, 8)` ya contiene las 8 señales sincronizadas y normalizadas.

```python
# Esquema futuro dentro de hilo_sincronizador:
frame_8ch = np.concatenate([f1, f2], axis=1)   # (512, 8) — ya disponible

# TODO: Implementar aquí
retardos = calcular_retardos(geometria, angulo_doa)   # retardos en muestras
salida   = delay_and_sum(frame_8ch, retardos)          # (512,) señal enfocada
```

Los retardos en muestras para cada micrófono `n` hacia una DOA se calculan como:

```
τ_n = round( (d_n · cos(θ)) / (v_sonido / Fs) )
```

donde `d_n` es la distancia del micrófono al origen del arreglo proyectada en la dirección θ, `v_sonido = 343 m/s` y `Fs = 16000 Hz`.

---

## 7. Notas importantes

- **Orden de arranque:** Primero conectar ambos ESP32 a USB, luego ejecutar el script Python. Si se conectan después de iniciar Python, los puertos COM pueden no estar disponibles o los buffers estarán llenos.
- **Puertos COM:** Los valores `COM7` (ESP1/Master) y `COM5` (ESP2/Slave) son los **USB nativos** en el equipo de desarrollo. Cada placa expone además un COM del CH343 (UART, hoy COM8 y COM6), que **no** se usa para el audio. Se identifican con `python -m serial.tools.list_ports -v`: el nativo es `303A:1001` y el CH343 es `1A86:55D3`.
- **LED:** Si el LED no enciende en los primeros segundos, verificar que la librería `Adafruit_NeoPixel` esté instalada en el Arduino IDE y que GPIO38 sea el correcto para la placa usada.
- **Timeout SYNC:** El Slave tiene un timeout de 15 s esperando el pulso SYNC del Master. Si se supera, arranca sin sincronización (los flujos de ambos ESP pueden estar desfasados hasta ~500 ms).
- **USB CDC On Boot (revisar antes de cada flasheo):** debe estar en `Enabled` en las dos placas.
  - Esta opción se reinicia, por ejemplo, al cambiar de Board, y en nov 2026 se encontró una placa con *Disabled*.
  - **Síntoma:** el audio de esa placa sale por el COM del CH343 en vez del nativo, y aparecen realineamientos periódicos si `DEBUG` está activo.
  - **Protección (desde nov 2026):**
    - `esp32_8micLR.txt` no compila (`#error`) si `USB CDC On Boot` no está en `Enabled`, si `USB Mode` no es `Hardware CDC and JTAG` o si el core es anterior a 3.3.11.
    - `monitor_8LR.py` se niega a abrir un puerto cuyo VID no sea `303A` (USB nativo) y lista los puertos nativos disponibles.
    - El número de COM del nativo no cambia aunque la opción esté mal, porque ese puerto es hardware del chip. Por eso hacen falta las dos verificaciones.
- **UART0 vs USB:** `Serial0` es para debug del firmware y `Serial` para audio.
  - Con `USB CDC On Boot = Enabled` son **transportes independientes** (sección 2.1, corrección de nov 2026).
  - La afirmación de sept 2026 de que "comparten el mismo periférico" solo vale con esa opción desactivada.
- **Baud rate — causa raíz histórica:** durante ~1 mes el sistema no lograba sincronizar por tener `ESP_BAUD=115200` (techo real ~11,520 B/s) cuando el sistema necesita ~128,000 B/s por placa (4 mics) — insuficiente por un factor de >10x. Subir el baud en Python sin subirlo también en el firmware empeoraba las cosas (corrupción de bits, no solo lentitud). Ambos lados deben coincidir exactamente. Ver sección 10.
- **Patrón de desalineamiento: resuelto (nov 2026).** No es "esperado".
  - Era la línea de depuración (`DBG_FMT` cada 500 frames) mezclada en el canal del audio, porque el audio salía por la UART.
  - Por el USB nativo desaparece, aun con `DEBUG true`.
  - Si vuelve a aparecer, revisar primero `USB CDC On Boot` y qué COM está abriendo Python.
  - *Texto original de sept 2026:* con el baud corregido (3,000,000) puede aparecer un desalineamiento ocasional (~1 cada 400-500 frames) que se autocorrige (`Realineado offset=...`) sin underruns. Coincide en tiempo con los prints periódicos de debug (`DBG_FMT` cada 500 frames) que comparten el mismo UART que el audio — sospecha: el print introduce un pequeño estanco que desfasa una muestra. No se ha considerado necesario eliminarlo (tasa de error ~0.2%, sin pérdida de audio real), pero si se busca cero errores, bajar la frecuencia del debug o quitarlo en producción.
- **Latencia:** Con `CHUNK=512` y `Fs=16000`, la latencia teórica por frame es `512/16000 = 32 ms`. Con 8 frames en cola el buffer máximo es `~256 ms`.
- **Descarte de frames:** Cuando las colas se llenan se descarta el frame más antiguo. Underruns frecuentes (`stats_data["underruns"]`) indican que el procesamiento no lleva el ritmo del audio. Bajar `CHUNK` puede ayudar a latencia a costa de más overhead.
- **Alineamiento de frames:** Si se ven muchos `WARN Desalineamiento` en consola, revisar en este orden:
  1. que Python abra el COM **nativo** (`303A`) y que `USB CDC On Boot` esté en `Enabled`;
  2. solo si se lee por la UART, que el baud coincida entre firmware y Python;
  3. después, sospechar de pérdida de bytes.
- **Carpeta `SALIDAS/`:** todo resultado generado (gráficas, tablas, etc.) debe guardarse en `SALIDAS/` (raíz del repo), no en `Avances/` ni en la raíz del proyecto, y dentro de ella en una subcarpeta por tema (`SALIDAS/<tema>/`, desde el 2026-12-13; lista en `SALIDAS/README.md`). No se versiona su contenido (ver `.gitignore`) — solo `SALIDAS/README.md` como marcador. Las grabaciones no: desde el 2026-12-22, `monitor_8LR.py` (comando `g`) guarda un WAV de 8 canales (int16, 16 kHz, sin los bits de canal) en `Datos/dispositivo/` del disco externo `ADR_DD`, o del respaldo de Descargas si no está conectado (`Avances/rutas_datos.py`), y `analisis.py` lo lee de ahí.

---

## 8. Estadísticas en tiempo de ejecución

El hilo de estadísticas imprime cada 5 segundos:

```
[STATS]
  Par activo   : 0 — Mic1+Mic2  ESP1 Bus0  pines 4/5/6
  Colas        : ESP1=N  ESP2=N  Combinada=N
  Sync OK/Drop : X  /  Y
  Underruns    : Z
  ESP1         : OK=A  ERR=B  Realign=C
  ESP2         : OK=A  ERR=B  Realign=C
```

| Contador      | Descripción                                              |
|:-------------:|:--------------------------------------------------------:|
| `sync_ok`     | Frames combinados correctamente de ambos ESP             |
| `sync_drop`   | Frames descartados por timeout de sincronización (>50 ms)|
| `underruns`   | Veces que el reproductor no encontró datos en 100 ms     |
| `espX_ok`     | Frames válidos recibidos del ESPX                        |
| `espX_err`    | Frames con desalineamiento detectado                     |
| `espX_realign`| Frames donde se encontró y corrigió el desalineamiento   |

---

## 9. Diagrama de flujo de datos (resumen)

```
[ICS-43434 x4]──I2S──[ESP32-S3 Master]──USB CDC➡️
                                                 ➡️[Python: hilo_sincronizador]──► frame(512,8)
[ICS-43434 x4]──I2S──[ESP32-S3 Slave ]──USB CDC➡️                   
                                                                    ⬇️
                                                        [TODO: DAS Beamforming]
                                                                    ⬇️
                                                        [PyAudio → salida estéreo]
```

---

## 10. Reconstrucción por etapas (sept 2026)

Tras ~1 mes sin lograr sincronización estable, se decidió abandonar el debugging directo sobre el sistema completo y reconstruir subiendo la complejidad en etapas controladas, cada una con su propia prueba de verificación. Las Etapas 1a, 1b y 2 fueron construcción incremental y ya cumplieron su propósito; sus archivos se movieron a `Exploration/reconstruccion_sept2026/` como referencia histórica. La Etapa 3 (el sistema completo) quedó **promovida a los nombres oficiales del proyecto**: `esp32_8micLR.txt` y `monitor_8LR.py`. Las versiones previas de esos dos archivos (que nunca lograron sincronizar de forma estable) se eliminaron — recuperables desde el historial de git si hiciera falta revisar el intento anterior.

| Etapa | Objetivo | Archivos (ahora en `Exploration/reconstruccion_sept2026/`, salvo Etapa 3) | Resultado |
|:-----:|:---------|:---------|:----------|
| 1a | Transporte USB puro (sin I2S) a la tasa real objetivo (~32,000 B/s) | `esp32_stage1a_transport.txt`, `transport_check.py` | **OK** a 921,600 / 2,000,000 / 3,000,000 baud (coincidiendo firmware↔Python). Reveló la causa raíz del baud (sección 2.1). |
| 1b | I2S real, 1 micrófono, 1 bus | `esp32_stage1b_1mic.txt`, `stage1b_record_plot.py` | **OK** — tasa correcta, señal real (aplausos visibles en la gráfica) |
| 2 | 4 micrófonos, ambos buses I2S, 1 sola placa (sin SYNC) | `esp32_stage2_4mic.txt`, `monitor_stage2_4mic.py` | **OK** — 0 underruns, ~0.2% de frames con desalineamiento autocorregido (ver nota en sección 7) |
| 3 | Dos placas + SYNC (el sistema completo) | **`Avances/obj2_dispositivo/esp32_8micLR.txt`, `Avances/obj2_dispositivo/monitor_8LR.py`** (nombres oficiales) | **OK** — SYNC inmediato (0 intentos) en ambas placas, 0 underruns, ~0.2% de frames con desalineamiento autocorregido, correlacionado en ambas placas a la vez (mismo patrón de la sección 7) |

> **Revisión (nov 2026):** la "causa raíz del baud" de la Etapa 1a fue un síntoma.
>
> - El audio salía por la UART porque `USB CDC On Boot` estaba en *Disabled* en al menos una placa. Probablemente se reinició con los cambios de Board del bug 4 de abajo.
> - El ~0.2 % de las Etapas 2 y 3 era la depuración mezclada en ese mismo canal.
> - Ver la corrección vigente en la sección 2.1.

Herramientas de diagnóstico creadas en el camino, en `Exploration/reconstruccion_sept2026/` (quedan disponibles para depurar problemas futuros de transporte):

- **`diag_raw_dump.py`**: vuelca bytes crudos de un puerto sin ningún parseo — útil para confirmar a simple vista qué canal (`Serial` vs `Serial0`) le está llegando realmente a un COM dado. El firmware `esp32_stage1a_transport.txt` tiene un bloque `#define DIAG_MODE` que manda un ping distinguible por cada canal (portar ese bloque si se necesita repetir el diagnóstico sobre `esp32_8micLR.txt`).
- **`transport_check.py`**: verifica integridad de transporte con un contador incremental uint16 (detecta pérdidas/duplicados/corrupción de forma más rigurosa que enviar audio real, porque el contenido esperado es exacto).

### Otros bugs encontrados y corregidos durante la reconstrucción (no relacionados al baud)

1. **Colores de LED intercambiados** en la versión anterior de `esp32_8micLR.txt`: el Slave se identificaba con verde en vez de rojo, y el parpadeo de "SYNC enviado" del Master salía rojo en vez de verde. `Adafruit_NeoPixel::Color(r,g,b)` siempre recibe los parámetros en orden RGB — la librería reordena internamente según `NEO_GRB`, no hay que invertir los argumentos a mano. Ya corregido en la versión actual.
2. **Bug de observabilidad en el Slave**: el LED de confirmación de SYNC parpadeaba igual (verde) tanto si el pulso llegaba como si había timeout tras 15s — imposible distinguir a simple vista. Se agregó una señal distinta (3 parpadeos rojos) para el caso de timeout (ya en la versión actual).
3. **Bug del core `esp32` v3.3.10**: esa versión del paquete de Espressif rompía el canal USB nativo en modo `Hardware CDC and JTAG` para S3 (aunque `USB CDC On Boot` estuviera Enabled). Corregido actualizando a 3.3.11+.
4. **Selección de Board incorrecta en Arduino IDE**: causaba error de esptool (`This chip is ESP32-S3, not ESP32`). Cambiar Tools → Board a "ESP32S3 Dev Module" resetea TODOS los submenús (USB CDC On Boot, Flash Size, PSRAM, etc.) a sus valores por defecto — hay que re-verificarlos después de cada cambio de Board.

---

## 11. Avances

<!-- Registrar aquí los avances, cambios y observaciones del desarrollo -->

| Fecha      | Descripción del avance | Archivos involucrados |
|:----------:|:----------------------:|:---------------------:|
| _25/06/2026_ | _Creación y definición de los protocolos de comunicación y pruebas con los micrófonos._         | _monitor_8LR.py, esp32_8micLR.txt y Documentation.md_             |
| _06/09/2026_ | _Tras 1 mes sin lograr SYNC, se depuró el error de esptool (Board mal seleccionado), 2 bugs de color de LED, y un bug del core esp32 v3.3.10 que rompía USB nativo en S3. Se decidió reconstruir el sistema por etapas en vez de seguir depurando el sistema completo._ | _esp32_8micLR.txt (ahora esp32_8micLR_OLD.txt), diag_raw_dump.py_ |
| _06/09/2026_ | _Encontrada la causa raíz real: `Serial`/`Serial0` comparten el mismo periférico UART físico en este hardware — el baud debe coincidir exactamente entre firmware y Python. Validado a 3,000,000 baud con Etapas 1a (transporte puro), 1b (1 mic real), 2 (4 mics, 1 placa) y 3 (sistema completo, 2 placas + SYNC) — todas OK. Ver sección 10._ | _esp32_stage1a/1b/2/3, transport_check.py, stage1b_record_plot.py, monitor_stage2/3.py_ |
| _06/09/2026_ | _Cerrado el ciclo de reconstrucción: Etapa 3 promovida a los nombres oficiales `esp32_8micLR.txt`/`monitor_8LR.py`; archivos de las Etapas 1a/1b/2 movidos a `Exploration/reconstruccion_sept2026/`; versiones previas (nunca sincronizaban de forma estable) eliminadas del árbol de trabajo._ | _esp32_8micLR.txt, monitor_8LR.py, Exploration/reconstruccion_sept2026/*_ |
| _06/09/2026_ | _Primer despliegue funcional en Raspberry Pi 4/5: acceso SSH, grupos `dialout`/`audio`, transporte validado a 3,000,000 baud en ambas placas simultáneamente, sistema completo (8 mics + SYNC) corriendo y con audio de salida funcionando. Se corrigió además un bug real de falsos positivos de sincronización (patrón de 2 bits calzando por azar), exigiendo 3 grupos consecutivos (`N_VERIF_SYNC`) para aceptar sync/realineamiento._ | _monitor_8LR.py, Documentation.md_ |
| _07/09/2026_ | _Bug más grave encontrado en la Pi: la búsqueda de realineamiento solo reagrupaba bytes en pares fijos, por lo que un corrimiento de un número IMPAR de bytes era irrecuperable — corregido probando ambas paridades. Preparado el sistema para demo sin supervisión: autoarranque vía `systemd` (con symlinks de `udev` para puertos estables, `DEBUG` apagado por defecto, fix de apagado prematuro por `EOFError` del hilo de teclado bajo systemd, `AUTO_CYCLE_SECONDS` para recorrer los 4 pares de mics sin teclado), y salida de audio por adaptador USB en vez del jack integrado (más limpio). Tag `v0.2.0`._ | _monitor_8LR.py, CHANGELOG.md_ |
| _08/09/2026_ | _Leído `PROTOCOLO_TT.pdf` como fuente de verdad del alcance del TT. Se agregó un resumen de hipótesis/objetivos a este documento (sección "Fuente de verdad del proyecto") y se registró como pendiente el Objetivo 7 (arreglo lineal uniforme de comparación, mismo hardware reconfigurado)._ | _Documentation.md_ |
| _07/10/2026_ | _Reorganizada la documentación: README raíz como portada, README por carpeta, primeros prototipos movidos a `Exploration/Primeros_intentos/`._ | _README.md, CONTEXTO.md_ |
| _21/10/2026_ | _Eliminada la exploración rápida de viabilidad de DAS/DOA en simulación (`Exploration/beamforming_algorithms/`, hecha por Claude) y sus menciones en la documentación. El desarrollo real del beamforming corresponde al autor._ | _CONTEXTO.md, README.md, CLAUDE.md_ |
| _07/11/2026_ | _Encontrada la causa real del desalineamiento periódico (~0.2 %): una placa tenía `USB CDC On Boot` en Disabled, así que el audio salía por la UART (CH343) junto con la depuración que se imprime cada 500 frames. Con `DEBUG false` desaparecía. Leyendo los COM nativos (`303A`, COM7 y COM5) desaparece aun con `DEBUG true`. Transporte nativo verificado con `transport_check.py`: hasta 512 kB/s en una placa y 256 kB/s por placa con las dos en paralelo, sin pérdidas durante el stream. La conclusión de sept 2026 ("`Serial` y `Serial0` comparten la UART") queda corregida en la sección 2.1. Se agregaron verificaciones de la configuración de Arduino IDE (en el firmware) y del VID del puerto (en el monitor)._ | _monitor_8LR.py (puertos por defecto, `puerto_es_nativo`), esp32_8micLR.txt (`#error`), Documentation.md_ |
| _07/11/2026_ | _Prueba a 32 kHz en PC (firmware y monitor a 32 kHz, `CHUNK = 1024`, `SKIP_AUDIO=1`) durante unos 13 min: 25 083 frames sincronizados, 0 descartados, 0 underruns, 0 errores y 0 realineamientos en las dos placas, a unos 256 kB/s por placa. Pendiente: la misma prueba en la Raspberry Pi, con y sin audio. Se versionó para probarlo en la Raspberry Pi._ | _monitor_8LR.py, esp32_8micLR.txt_ |
| _15/11/2026_ | _**Decisión: se queda en 16 kHz y `CHUNK = 512`.** Todo el procesamiento y la evaluación trabajan a 16 kHz: PESQ en banda ancha (P.862.2), la referencia GTCRN y los modelos que se entrenarían. Grabar a 32 kHz solo obligaría a bajar la tasa. La prueba en PC queda como evidencia de que el transporte por USB nativo soporta 32 kHz si algún día hiciera falta. Se canceló la prueba en la Raspberry Pi._ | _esp32_8micLR.txt, monitor_8LR.py, Documentation.md_ |
| _13/12/2026_ | _`Avances/` se organiza por objetivo, con los nombres de `Metodologia/`: el sistema de adquisición pasa a `obj2_dispositivo/` y el programa de sesión de voz (antes `Exploration/Prueba_BD/`) a `obj3_base_de_datos/`. `monitor_8LR.py` ahora busca `geometria.json` junto a sí mismo (antes dependía de la carpeta desde donde se corría). En la Pi: `git pull` y correr `python3 Avances/obj2_dispositivo/monitor_8LR.py`._ | _`Avances/obj2_dispositivo/`, `Avances/obj3_base_de_datos/`_ |
<!-- | _dd/mm/aa_ | _descripción_         | _archivo_             | # FORMATO -->

---

## 12. Despliegue en Raspberry Pi (sept 2026)

El objetivo a mediano plazo es correr el sistema en una Raspberry Pi (4/5) en vez de una PC/laptop, para tener un equipo dedicado y portátil. Validado: **transporte limpio a 3,000,000 baud en ambas placas, simultáneamente**, usando `transport_check.py` desde `Exploration/reconstruccion_sept2026/` — de hecho el driver `cdc_acm` de Linux resultó más confiable a esa tasa que el de una laptop con Windows (ver nota de la sección 7 sobre robustez de baud por host).

### 12.1 Acceso remoto (SSH)

1. En la Pi: `sudo raspi-config` → *Interface Options* → *SSH* → Enable (o `sudo systemctl enable ssh --now`).
2. Conectar la Pi a la misma red (WiFi vía `raspi-config` → *System Options* → *Wireless LAN*, o Ethernet).
3. Encontrar su IP: `hostname -I` en la propia Pi, o `ping raspberrypi.local` desde la PC.
4. Desde Windows (PowerShell trae cliente SSH integrado): `ssh <usuario>@<ip>`.
5. Los nombres de usuario en Linux deben ir en **minúsculas** (`adduser` rechaza mayúsculas por el `NAME_REGEX` por defecto).
6. Recomendado: extensión **Remote-SSH** de VS Code para navegar archivos/editar/terminal integrados.

### 12.2 Permisos de grupo (causa más común de "Permission denied")

Linux restringe el acceso a hardware por grupo — un usuario nuevo (creado con `sudo adduser`) no trae estos grupos por defecto, a diferencia del usuario que se configura durante el flasheo inicial con Raspberry Pi Imager:

| Grupo | Para qué | Comando |
|:-----:|:---------|:--------|
| `dialout` | Acceso a puertos serie (`/dev/ttyACM*`, `/dev/ttyUSB*`) | `sudo usermod -aG dialout <usuario>` |
| `audio`   | Acceso a dispositivos de audio (`/dev/snd/*`)            | `sudo usermod -aG audio <usuario>`   |
| `sudo`    | Ejecutar comandos administrativos                        | `sudo usermod -aG sudo <usuario>`    |

**Importante:** los cambios de grupo no aplican a una sesión ya abierta — hay que cerrar sesión (`exit`) y volver a conectar por SSH para que tomen efecto. Verificar con `groups` o `id`.

### 12.3 Cada ESP32-S3 expone DOS puertos `/dev/ttyACM*`

En modo `Hardware CDC and JTAG`, el mismo USB expone dos interfaces: una para JTAG/depuración (grupo `plugdev`) y otra para datos (grupo `dialout`, la que usa `Serial` en el firmware). Con dos placas conectadas pueden aparecer como `ttyACM0`–`ttyACM3`. Identificar la correcta con:
```
ls -l /dev/ttyACM*
```
La de grupo `dialout` es la de datos — la de `plugdev` no sirve para este proyecto.

> **Nov 2026:** las placas usan un solo USB-C con un hub interno. Por eso cada una expone **también** el puerto del CH343 (UART).
>
> - El de datos es el **nativo**: en `ls -l /dev/serial/by-id/` aparece con nombre de Espressif (VID `303A`). El CH343 aparece con VID `1A86`.
> - Con `USB CDC On Boot = Enabled`, el CH343 solo lleva la depuración (sección 2.1).

### 12.4 Entorno Python

Raspberry Pi OS (Bookworm+) bloquea `pip install` fuera de un venv (PEP 668, error *externally-managed-environment*):
```
python3 -m venv venv
source venv/bin/activate      # repetir en cada sesión/pestaña nueva de tmux
pip install pyserial numpy pyaudio
```
`pyaudio` necesita la librería de sistema `portaudio19-dev` antes de instalarse: `sudo apt install -y portaudio19-dev`.

En la Pi el venv puede quedarse en `venv/`, dentro del repo. La regla de `README.md` §6 de ponerlo fuera del repo (`~/.venvs/tt`) es para las máquinas Windows, cuyo repo sincroniza OneDrive (nov 2026). La Pi no usa OneDrive, y `venv/` no se versiona.

### 12.5 Puertos por variable de entorno (evita editar el código por máquina)

`monitor_8LR.py` lee `ESP1_PORT`/`ESP2_PORT` de variables de entorno si existen (default: `COM7`/`COM5` para Windows, los USB nativos del equipo de desarrollo). En la Pi:
```
export ESP1_PORT=/dev/ttyACM1
export ESP2_PORT=/dev/ttyACM3
```
(Agregar a `~/.bashrc` para no repetirlo cada sesión.) Antes de este cambio, el archivo tenía los puertos de Windows y Raspberry hardcodeados en el mismo bloque — la segunda asignación siempre pisaba a la primera, causando errores de conexión confusos.

### 12.6 Codificación de terminal (UnicodeEncodeError)

Los scripts usan caracteres como `—`, y algunas sesiones SSH usan `latin-1` en vez de `UTF-8`, causando `UnicodeEncodeError` al imprimir. Fix rápido por sesión:
```
export PYTHONIOENCODING=utf-8
```

### 12.7 Audio de salida (jack 3.5mm)

`aplay -l` puede detectar la tarjeta (`bcm2835 Headphones`) sin que realmente suene nada, incluso con el volumen "general" subido en `alsamixer`. La causa fue un **control de mezcla específico** (`PCM` y/o `Headphone`) muteado o en 0, distinto del control "Master":
```
amixer -c 0 scontrols                    # lista los controles reales de la tarjeta 0
amixer -c 0 sset 'PCM' 100% unmute
amixer -c 0 sset 'Headphone' 100% unmute
speaker-test -D hw:0,0 -c2 -t wav        # probar
```
Se intentó también Bluetooth como alternativa; se encontró un conflicto real entre PipeWire y PulseAudio clásico peleando por el mismo adaptador (`RegisterProfile() failed: org.bluez.Error.NotPermitted` — no instalar `pulseaudio`/`pulseaudio-module-bluetooth` si el sistema ya usa PipeWire/WirePlumber nativo), pero no fue necesario resolverlo una vez arreglado el jack analógico.

### 12.8 tmux — sesiones persistentes y en paralelo

Para correr procesos que sobrevivan a una desconexión de SSH (el monitor completo, pruebas de las dos placas a la vez):
```
sudo apt install -y tmux
tmux new -s prueba
# Ctrl+B luego %  → divide en paneles verticales
# Ctrl+B luego flechas → cambia de panel
# Ctrl+B luego D  → se desconecta, deja todo corriendo
tmux attach -t prueba   # para volver a entrar
```

---

## 13. Pendientes

- [x] ~~Decidir si se reemplazan los archivos oficiales~~ — hecho: `esp32_8micLR.txt`/`monitor_8LR.py` ya son la versión reconstruida y validada (Etapa 3). Los archivos de las Etapas 1a/1b/2 se movieron a `Exploration/reconstruccion_sept2026/` y las versiones previas de los archivos oficiales se eliminaron (recuperables vía `git log` si hiciera falta).
- [ ] Probar la función de grabación (`g`) del monitor con los 8 mics conectados y verificar el WAV resultante antes de retomar el trabajo de DAS.
- [ ] Dejar corriendo el sistema completo en la Raspberry Pi por un periodo largo (varios minutos) para confirmar que el fix de falsos positivos de sincronización (sección 4.5/12) realmente elimina las cascadas de desalineamiento intermitentes.
- [ ] Medir y registrar las distancias físicas reales entre micrófonos en el arreglo (d1–d4).
- [ ] Editar `geometria.json` con las coordenadas reales del arreglo.
- [ ] Pregunta abierta: ¿se mantiene la alineación temporal entre las dos ESP32-S3 a lo largo de una grabación larga? Ver `CONTEXTO.md` R8. **Cerrarla antes de empezar el DAS.** La continuidad del transporte ya está verificada (2026-11-07), pero no prueba la alineación entre placas: cada par que se escucha es de una sola placa.
  - Sospecha nueva (nov 2026): al abrir los puertos, cada placa puede entregar primero hasta 16 KB viejos de su búfer de envío (unos 4 frames, ~128 ms). Si una entrega más frames viejos que la otra, el sincronizador emparejaría frames de momentos distintos.
  - Prueba (decidida por el autor, 2026-11-30): grabar con `g` unos minutos, con un aplauso al inicio y otro al final, y correlacionar un mic de cada placa. Si el retardo cambia entre los dos aplausos, hay deriva de reloj. Cubre también la prueba de `g` con los 8 mics.
- [ ] Repetir la prueba larga en la Raspberry Pi leyendo los puertos **nativos** (`303A`), con `USB CDC On Boot = Enabled` en las dos placas (sección 2.1, corrección de nov 2026).
- [ ] Medir los recursos de la Pi con el sistema corriendo, en la misma sesión que la prueba del aplauso (2026-11-30): `htop` (CPU por proceso), `vcgencmd measure_temp`, `vcgencmd get_throttled` (distinto de `0x0` = hubo bajo voltaje o calor) y los contadores `Underruns` y `Realign` del monitor. Es el margen para el control desde el celular (`CONTEXTO.md` §4.3).
- [ ] Versionar el servicio de `systemd` y las reglas de `udev` del autoarranque de la Pi (`v0.2.0`), que hoy solo están en la Pi.
- [x] ~~Decidir la tasa de muestreo~~: 16 kHz y `CHUNK = 512` (2026-11-15, sección 11). El transporte por USB nativo ya no la limita: se verificaron 256 kB/s por placa con las dos en paralelo (equivale a 32 kHz). En la PC, 32 kHz con `CHUNK = 1024` corrió unos 13 min sin errores (sección 11).
- [ ] Implementar `calcular_retardos()` y `delay_and_sum()` en `hilo_sincronizador`.
- [ ] Implementar estimación de DOA (TDOA/GCC-PHAT) sobre `q_combinada`.
- [ ] Implementar algoritmo de clasificación habla/ruido.
- [ ] Evaluar con métricas PESQ, STOI y mejora de SNR.
- [ ] **Objetivo 7 del protocolo:** diseñar/probar una configuración de **arreglo lineal uniforme** (mismas 2 placas ESP32-S3 y mismos 8 mics, geometría física reconfigurada) procesada con DAS convencional, para comparar contra el arreglo bioinspirado no uniforme bajo las mismas condiciones (SNR −5 a 10 dB). Requiere su propio `geometria.json` (o una segunda variante del archivo) con las coordenadas uniformes.
- [x] ~~Diseñar e implementar la PCB definitiva del sistema de adquisición~~ (meta 5 del Gantt, `CONTEXTO.md` D9): hecho. Una PCB para los dos ESP32-S3 y una PCB acondicionada por micrófono, unidas por cables; no se planean cambios por ahora. Los mics están en bases movibles para reconfigurar la geometría por prueba. El collar no es compromiso del protocolo (2026-11-07).

---

## 14. Ideas de mejora / Trabajo a futuro

Decisiones y mejoras consideradas y descartadas o pospuestas (por ahora) — se documentan para no volver a evaluarlas desde cero si la situación cambia.

### 14.1 Python vs. Rust vs. híbrido (sept 2026)

**Pregunta:** ¿vale la pena bocetar en Python y reescribir en Rust las partes lentas, o incluso hacer todo el sistema en Rust, para mejorar el rendimiento?

**Decisión: quedarse en Python + NumPy/SciPy vectorizado para todo, por ahora.** No optimizar nada de forma anticipada — medir primero con datos reales y solo entonces decidir si hace falta una extensión puntual en Rust (vía `PyO3`/`maturin`) para una función específica.

**Razonamiento:**
- La mayoría de los problemas de "Python es lento" en este tipo de pipeline vienen de escribir un loop de Python donde debía ir una operación vectorizada de numpy — exactamente el bug que encontramos y arreglamos en la búsqueda de realineamiento (sección 4.5/10). Numpy/SciPy ya delegan las operaciones pesadas a C/Fortran por debajo.
- El DAS (delay-and-sum) es, según la propia literatura citada en `PROTOCOLO_TT.pdf`, uno de los algoritmos de beamforming **más simples computacionalmente que existen** — alinear y sumar 8 señales es trivial incluso interpretado.
- GCC-PHAT/TDOA para estimar DOA es una FFT por par de micrófonos — numpy ya la delega a una implementación en C optimizada; para ventanas de 512-2048 muestras son microsegundos.
- Con `CHUNK=512` a 16kHz hay **~32ms de presupuesto por frame** en tiempo real — ya se cumple hoy sin que el cómputo sea el cuello de botella (el único que hubo fue un bug de código, no un límite del lenguaje).
- La evaluación de las métricas del protocolo (**PESQ, STOI, SNR**, objetivo 8) se hace **sobre grabaciones, en modo offline/batch** — no hay presión de tiempo real ahí en absoluto, por lo que la velocidad de ejecución del análisis es prácticamente irrelevante para cumplir la hipótesis.

**Cuándo reconsiderar esto:** si en algún momento se busca convertir el sistema en un producto/proyecto más allá de la tesis — muchos más canales, un microcontrolador con mucha menos capacidad que una Raspberry Pi, o garantías de tiempo real más estrictas que las de este protocolo. Ahí las ventajas reales de Rust (sin GIL, sin pausas de recolector de basura, menor uso de memoria, despliegue como binario único sin depender de un entorno Python) sí entran en juego.

### 14.2 Portabilidad de `estadistica_imagenes.py` (nov 2026)

El script de estadística sobre las anotaciones de patas (`Exploration/Geometria_estadistica/`, trabajo del autor) usa rutas con `\` relativas a la raíz del repo y `os.system('cls')`, así que solo funciona en Windows y ejecutado desde la raíz. **Decisión: dejarlo así por ahora**, porque solo se usa en la PC del autor para obtener la geometría a partir de las imágenes recopiladas. Más adelante se valora si conviene hacerlo portable (rutas relativas al propio script, sin depender del sistema operativo).

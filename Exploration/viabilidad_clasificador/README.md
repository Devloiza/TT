# Prototipo de viabilidad: clasificador habla/ruido (Obj. 4)

> **Prototipo de viabilidad** (`CLAUDE.md`, "Prototipos de viabilidad"). Lo hizo Claude a petición del autor (2026-12-16) para saber si el clasificador es viable antes de que el autor lo implemente.
> - Vive solo en la rama `claude/viabilidad-clasificador`. **Nunca se fusiona a `main`** y se borra al terminar, local y remota.
> - Sus cifras **no son resultados del TT** y no entran en la tesina.
> - El clasificador del TT lo implementa el autor en `Exploration/Clasificador/`, sin reutilizar este código.

## Qué responde

| Prueba | Pregunta | Cómo |
|---|---|---|
| 1 | ¿Una red pequeña separa habla de ruido de -5 a 10 dB? | CRNN entrenada con LibriSpeech + MUSAN (mezclas al vuelo, SNR de -10 a 15 dB), evaluada a -5, 0, 5 y 10 dB |
| 2b | ¿Se transfiere a la voz propia (español, AT2020)? | Voz de 8 participantes de prueba + ruido de MUSAN, mismas SNR |
| 2a | ¿Y en las sesiones reales completas? | Etiquetas gruesas de `frases.csv` (voz de la persona contra silencios y lecturas en silencio); sin conductor ni tramos marcados, interrumpidos o repetidos |
| 3 | ¿Sirve un modelo ya entrenado sin entrenar nada? | Ganancia de la máscara de GTCRN (Rong et al., 2024; MIT, `gtcrn.py` y `LICENSE_gtcrn`) como detector; umbral elegido en validación |
| 4 | ¿Cuánta voz propia hace falta para ajustar? | Ajuste fino con 5, 10 y 20 participantes del banco; se evalúa en los 8 de prueba |
| 5 | ¿Una red con la estructura de GTCRN (GRU agrupado de doble vía) clasifica mejor que la CRNN? | `GTCRNClasificador`: ERB, SFE, codificador con GT-Conv y TRA y dos DPGRNN de GTCRN, con una salida por cuadro en lugar del decodificador y la máscara. Desde cero y desde los pesos de DNS3, cada una con ajuste de 5 participantes; mismos datos, pasos y ejemplos que la CRNN (`correr.py gru`, después de `entrenar` y `curva`) |
| Robustez | ¿Funciona, es robusto y la ventaja no es azar? ¿Cuánto importa la calidad de la etiqueta? | `robustez.py todo` (unas 4 h en la RTX 5070). Las 3 redes con 5 semillas cada una y una referencia de energía. Pruebas fijas con la voz de los 28 participantes: SNR de -15 a 20 dB con 5 ruidos (dos no vistos: voces en español de otros participantes y el ruido real del lugar), nivel de -70 a -10 dBFS, reverberación sintética (RT60 de 0 a 0.9 s) y canal (pasa-altas de 100 Hz, banda telefónica). Además, las sesiones completas. Diferencias con IC 95 % por bootstrap jerárquico (semillas y participantes), Wilcoxon por participante y fracción de parejas de semillas ganadas. Ajuste con 5 participantes y 4 calidades de etiqueta (fina, tramo entero, límites ±0.3 s, 10 % con errores), con 3 subconjuntos |

Etiqueta por cuadro (16 ms): habla si la energía de la voz limpia está a menos de 40 dB de su máximo. Métrica principal: exactitud balanceada (promedio de los aciertos en habla y en ruido), más F1 por clase y AUC.

## Datos

| Qué | Dónde (por defecto) | Variable |
|---|---|---|
| LibriSpeech `train-clean-100`, `dev-clean`, `test-clean` (OpenSLR 12, CC BY 4.0) | `C:\Datos\publicas\LibriSpeech\` | `TT_DATOS` |
| MUSAN (OpenSLR 17, CC BY 4.0) | `C:\Datos\publicas\musan\` | `TT_DATOS` |
| Pesos de GTCRN | `C:\Datos\publicas\gtcrn\` (se bajan solos) | `TT_DATOS` |
| Sesiones del Obj. 3 | `~\Downloads\BD_VOZ\` | `TT_BD_VOZ` |
| Salidas (tablas, figuras, modelos; sin voz) | `SALIDAS\viabilidad_clasificador\` | `TT_SALIDA` |
| Copia de la voz propia a 16 kHz | `~\Downloads\viabilidad_clasificador_voz\` | `TT_CACHE` |

`preparar` extrae la voz propia a 16 kHz en `~\Downloads\viabilidad_clasificador_voz\`, fuera del repo y de OneDrive, porque la voz de participantes nunca va a la nube. Esa carpeta no se sube a ningún lado y se borra con el prototipo.

## Cómo correrlo (laptop con la RTX 5070)

```powershell
py -3.11 -m venv "$env:USERPROFILE\.venvs\tt-viab"
$py = "$env:USERPROFILE\.venvs\tt-viab\Scripts\python.exe"
& $py -m pip install -U pip
& $py -m pip install numpy scipy soundfile pandas matplotlib scikit-learn einops
& $py -m pip install torch --index-url https://download.pytorch.org/whl/cu128
& $py -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))"

cd Exploration\viabilidad_clasificador
& $py correr.py todo --rapido     # 3-5 min: comprueba que todo corre (sus cifras no valen)
& $py correr.py todo              # la corrida completa
```

Los pasos también se pueden correr por separado: `preparar`, `entrenar`, `evaluar` y `curva`. `TT_TRABAJADORES` (por defecto 6) fija cuántos procesos generan mezclas; si el uso de la GPU es bajo, súbelo.

## Salidas

- `resumen.md`: tablas principales (lo que hay que revisar).
- `resultados\*.csv`: detalle por SNR, tipo de ruido, participante y modelo.
- `figuras\`: exactitud contra SNR, por tipo de ruido y curva de participantes.
- `modelos\*.pt`: pesos de la CRNN.
- `robustez\resumen_robustez.md`, `robustez\resultados\` y `robustez\figuras\` (7 figuras): el estudio de robustez. Las copias de voz y ruido a 16 kHz que usa van a `~\Downloads\viabilidad_clasificador_voz\robustez\`.

## Observaciones de la prueba de humo (CPU, datos falsos)

- **Nivel.** El habla de las sesiones está entre -50 y -38 dBFS. Con mezclas de -35 a -15 dBFS la CRNN no detectaba habla en P01, así que el nivel de entrenamiento se amplió a -55…-15 dBFS (`NIVEL_DBFS` en `config.py`). El arreglo de micrófonos tendrá otro nivel; vale la pena tenerlo en cuenta en el clasificador del autor.
- **Etiqueta fina de la voz propia (corregida el 2026-12-19).** La voz propia trae el ruido del cuarto unos 36 dB bajo el pico. Con solo la regla de 40 dB bajo el máximo, el 97 % de cada tramo quedaba como habla, pausas incluidas, y el ajuste aprendía que el piso del cuarto es habla. Ahora un cuadro de voz propia es habla si además está 6 dB sobre la mediana del piso de su sesión (`MARGEN_PISO_DB`, piso medido en los silencios de referencia, `pisos.json` en la caché); así queda como habla cerca del 59 %. La corrida anterior del estudio de robustez se guardó en `SALIDAS\viabilidad_clasificador\robustez_v1_etiqueta_sin_piso\` y no vale para la voz propia. La tasa del ajuste es ahora la décima parte de la inicial de cada red (`TASA_AJUSTE`).
- **GTCRN en sesiones.** Su puntaje es la ganancia de la máscara, relativa a la entrada. En las sesiones casi silenciosas apenas atenúa, y marca como habla casi todo, también los silencios. Es una limitación de usarla como detector, no de la base.
- P08, P09 y P10 siguieron un protocolo corto (imagen y entrevista); aportan alrededor de 1 min de voz cada una.

'''
Entrenamiento del clasificador habla / ruido (Obj. 4; obj4_clasificador.md §5). En curso: por ahora, la etapa 1 y hasta
una época.

Cada paso toma un lote de mezclas, mide el error de la red contra la etiqueta de cada cuadro y corrige los pesos. Cada
CADA pasos, la red se mide con voces que nunca entrena (validación) y, si es la mejor hasta ese momento, se guarda.

Código del autor, con la guía de Claude. Claude, a petición del autor, lo documentó y optimizó: pasó el ciclo a
entrenar(), deja los lotes de validación en memoria y agregó los procesos del DataLoader, sin cambiar los resultados.

Uso:
    python entrenar.py                              # con las constantes de abajo
    red.load_state_dict(torch.load(ruta))           # recuperar el modelo guardado en una Modelo() nueva
'''
import time

import torch
from torch import nn
from torch.utils.data import DataLoader, Subset

import dataset
import mezcla
import modelo
from lectura import leer_indice, DATOS
from particion import asignar_conjuntos

SEED = 888
ETAPA = 1
# Bases de voz de cada etapa (obj4 §2). El ruido es MUSAN en las tres; el de sesión, en la 3, va por P_SESION
BASES_VOZ = {1: ['librispeech'],
             2: ['mls_es', 'ciempiess'],
             3: ['propia']}
BASES_RUIDO = ['musan']
SNR_ENTRENAMIENTO = (mezcla.SNR_ENTRENAMIENTO_MIN_DB, mezcla.SNR_ENTRENAMIENTO_MAX_DB)
SNR_VALIDACION = (mezcla.SNR_MIN_DB, mezcla.SNR_MAX_DB)
P_SESION = 0.3

LOTE = 8                    # ejemplos por paso
TASA = 0.003                # tamaño de las correcciones de Adam (lr)
PASOS = 20                  # último paso (se cuentan desde 0)
CADA = 10                   # pasos entre una validación y la siguiente
N_VAL = 200                 # ejemplos de validación, siempre los mismos
PROCESOS = 0                # procesos que preparan los lotes; elegirlo con dataset.comparar_num_workers()
RUTA = DATOS / "modelos" / "etapa1_prueba.pt"


def validar(red:nn.Module, lotes, disp = "cpu") -> tuple:
    '''
    Mide a la red sin corregirla. Una salida mayor que 0 cuenta como habla (probabilidad mayor que 0.5).

    Cada clase se mide por separado porque la mayoría de los cuadros son habla: una red que siempre conteste «habla»
    acertaría casi todo, pero su exactitud balanceada sería 0.5.

    Args:
        red (nn.Module): La red, ya en disp. Al terminar queda en modo de entrenamiento.
        lotes (iterable): Lotes (mezcla, etiqueta, SNR): un DataLoader o una lista.
        disp (torch.device | str, optional): Dónde está la red.

    Returns:
        tuple: (acierto en habla, acierto en no habla, exactitud balanceada), de 0 a 1, con los totales de todos los
            cuadros.
    '''
    contadores = {
        'habla_detectada': 0,
        'total_de_habla': 0,
        'no_habla_detectada': 0,
        'total_de_no_habla': 0
    }

    red.eval()
    with torch.no_grad():
        for m, e, _ in lotes:
            m, e = m.to(disp), e.to(disp)
            dijo = red(m) > 0
            es = e == 1
            # Sin .item() aquí: las cuentas se quedan en la GPU, que así no se detiene en cada lote
            contadores['total_de_habla'] += es.sum()
            contadores['habla_detectada'] += (dijo & es).sum()
            contadores['total_de_no_habla'] += (~es).sum()
            contadores['no_habla_detectada'] += (~dijo & ~es).sum()
    red.train()

    c = {nombre: int(cuenta) for nombre, cuenta in contadores.items()}
    aciertos_habla = c['habla_detectada'] / c['total_de_habla']
    aciertos_no_habla = c['no_habla_detectada'] / c['total_de_no_habla']
    balanceada = (aciertos_habla + aciertos_no_habla) / 2
    return aciertos_habla, aciertos_no_habla, balanceada


def entrenar(red:nn.Module, cargador:DataLoader, lotes_val:list, ruta, pasos:int, cada:int, tasa:float,
             disp = "cpu") -> float:
    '''
    Corrige los pesos de la red, un lote por paso, y guarda en ruta la mejor versión según la exactitud balanceada.

    Imprime un renglón por validación: el paso, la pérdida promedio desde el renglón anterior, los tres números de
    validar() y los segundos que van. Termina en el paso pedido o al acabarse la época, lo que ocurra primero.

    Args:
        red (nn.Module): La red, ya en disp. Queda con los pesos del último paso, no con los mejores.
        cargador (DataLoader): Lotes de entrenamiento.
        lotes_val (list): Lotes de validación, ya armados.
        ruta (Path): Archivo .pt del mejor modelo (solo los pesos). Se reemplaza cada vez que mejora.
        pasos (int): Último paso.
        cada (int): Pasos entre validaciones.
        tasa (float): Tasa de aprendizaje de Adam.
        disp (torch.device | str, optional): Dónde está la red.

    Returns:
        float: La mejor exactitud balanceada.
    '''
    error = nn.BCEWithLogitsLoss()                  # lleva la sigmoide por dentro: la red no la trae
    optimizador = torch.optim.Adam(red.parameters(), lr=tasa)
    ruta.parent.mkdir(parents=True, exist_ok=True)

    mejor = 0
    suma, cuantas = 0, 0                            # para la pérdida promedio entre validaciones
    t0 = time.perf_counter()
    print(f"{'paso':>6} {'pérdida':>8} {'habla':>7} {'no habla':>9} {'balanceada':>11} {'s':>6}")
    for paso, (m, e, _) in enumerate(cargador):
        m, e = m.to(disp, non_blocking=True), e.to(disp, non_blocking=True)
        y = red(m)
        perdida = error(y, e)
        optimizador.zero_grad()
        perdida.backward()
        optimizador.step()
        suma, cuantas = suma + perdida.detach(), cuantas + 1

        if paso % cada == 0:
            habla, no_habla, balanceada = validar(red, lotes_val, disp)
            es_mejor = balanceada > mejor
            if es_mejor:
                mejor = balanceada
                torch.save(red.state_dict(), ruta)
            print(f"{paso:>6} {float(suma / cuantas):>8.3f} {habla:>7.3f} {no_habla:>9.3f} {balanceada:>11.3f} "
                  f"{time.perf_counter() - t0:>6.0f}{'  guardado' if es_mejor else ''}", flush=True)
            suma, cuantas = 0, 0
        if paso == pasos:
            break
    return mejor


if __name__ == "__main__":
    disp = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("Corriendo en:", disp)

    datos = asignar_conjuntos(leer_indice(BASES_VOZ[ETAPA] + BASES_RUIDO))     # solo las bases que se usan
    V = dataset.Voces(datos, SEED, 'entrenamiento', BASES_VOZ[ETAPA], BASES_RUIDO, SNR_ENTRENAMIENTO, P_SESION)
    Eval = dataset.Voces(datos, SEED, 'validacion', BASES_VOZ[ETAPA], BASES_RUIDO, SNR_VALIDACION, P_SESION)

    # La semilla va antes de cada sorteo: los ejemplos de validación, y los pesos iniciales con el orden de los lotes
    torch.manual_seed(SEED)
    pocos = Subset(Eval, torch.randperm(len(Eval))[:N_VAL].tolist())
    cargador = DataLoader(V, batch_size=LOTE, shuffle=True, num_workers=PROCESOS, pin_memory=disp.type == "cuda")
    torch.manual_seed(SEED)
    red = modelo.Modelo().to(disp)

    # La validación siempre usa las mismas mezclas: se arman una vez y se quedan en memoria (~0.5 MB por ejemplo)
    lotes_val = list(DataLoader(pocos, batch_size=LOTE))

    mejor = entrenar(red, cargador, lotes_val, RUTA, PASOS, CADA, TASA, disp)
    print(f"Mejor exactitud balanceada: {mejor:.3f}, en {RUTA}")

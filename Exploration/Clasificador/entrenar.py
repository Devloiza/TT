'''
Entrenamiento del clasificador habla / ruido (Obj. 4; obj4_clasificador.md §5). En curso: por ahora, la etapa 1.

Cada paso toma un lote de mezclas, mide el error de la red contra la etiqueta de cada cuadro y corrige los pesos. Cada
CADA pasos, la red se mide con voces que nunca entrena (validación) y, si su AP de «no habla» es la mejor hasta ese
momento, se guarda.

Código del autor, con la guía de Claude. Claude, a petición del autor, lo documentó y optimizó: pasó el ciclo a
entrenar(), deja los lotes de validación en memoria y agregó los procesos del DataLoader, sin cambiar los resultados.

Uso:
    python entrenar.py                              # con las constantes de abajo
    red.load_state_dict(torch.load(ruta))           # recuperar el modelo guardado en una Modelo() nueva
'''
import time

import torch
from sklearn.metrics import average_precision_score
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
EPOCAS = 10                 # vueltas a todos los ejemplos, cada una con mezclas nuevas
PASOS = 3568                # último paso de cada época (se cuentan desde 0); 3,568 no la recorta
CADA = 350                  # pasos entre una validación y la siguiente
N_VAL = 2703                # ejemplos de validación, siempre los mismos (2,703: todos los de la etapa 1)
PROCESOS = 4                # procesos que preparan los lotes; elegirlo con dataset.comparar_num_workers()
RUTA = DATOS / "modelos" / "etapa1_10epocas.pt"


def validar(red:nn.Module, lotes, disp = "cpu") -> tuple:
    '''
    Mide a la red sin corregirla. Una salida mayor que 0 cuenta como habla (probabilidad mayor que 0.5).

    Cada clase se mide por separado porque la mayoría de los cuadros son habla: una red que siempre conteste «habla»
    acertaría casi todo, pero su exactitud balanceada sería 0.5.

    La balanceada depende del umbral, y por eso brinca entre validaciones aunque la red separe igual de bien. La AP (área
    de la curva de precisión contra exhaustividad) solo depende del orden de las salidas. Se calcula para «no habla», la
    clase minoritaria: como sklearn mide la clase con etiqueta 1, se invierten la etiqueta y el signo de la salida. Al
    azar daría la fracción de cuadros de no habla (~0.23 en la etapa 1), no 0.5.

    Args:
        red (nn.Module): La red, ya en disp. Al terminar queda en modo de entrenamiento.
        lotes (iterable): Lotes (mezcla, etiqueta, SNR): un DataLoader o una lista.
        disp (torch.device | str, optional): Dónde está la red.

    Returns:
        tuple: (acierto en habla, acierto en no habla, exactitud balanceada, AP de no habla), de 0 a 1, con todos los
            cuadros juntos.
    '''
    contadores = {
        'habla_detectada': 0,
        'total_de_habla': 0,
        'no_habla_detectada': 0,
        'total_de_no_habla': 0
    }

    puntuaciones = []                               # todos los cuadros: la AP no se puede promediar entre lotes
    etiquetas = []
    red.eval()
    with torch.no_grad():
        for m, e, _ in lotes:
            m, e = m.to(disp), e.to(disp)
            p = red(m)
            puntuaciones.append(p.flatten().cpu())
            etiquetas.append(e.flatten().cpu())
            dijo = p > 0
            es = e == 1
            contadores['total_de_habla'] += es.sum()
            contadores['habla_detectada'] += (dijo & es).sum()
            contadores['total_de_no_habla'] += (~es).sum()
            contadores['no_habla_detectada'] += (~dijo & ~es).sum()
    red.train()

    puntuaciones = torch.cat(puntuaciones).numpy()
    etiquetas = torch.cat(etiquetas).numpy()
    c = {nombre: int(cuenta) for nombre, cuenta in contadores.items()}
    aciertos_habla = c['habla_detectada'] / c['total_de_habla']
    aciertos_no_habla = c['no_habla_detectada'] / c['total_de_no_habla']
    balanceada = (aciertos_habla + aciertos_no_habla) / 2
    ap = average_precision_score(1 - etiquetas, -puntuaciones)
    return aciertos_habla, aciertos_no_habla, balanceada, ap


def entrenar(red:nn.Module, cargador:DataLoader, lotes_val:list, ruta, pasos:int, cada:int, tasa:float,
             disp = "cpu", epocas=EPOCAS) -> float:
    '''
    Corrige los pesos de la red, un lote por paso, y guarda en ruta la mejor versión según la AP de «no habla».

    Imprime un renglón por validación: el paso, la pérdida promedio desde el renglón anterior, los cuatro números
    de validar(), la tasa y los segundos que van. Cada época termina en el paso pedido o al acabarse los ejemplos, lo que
    ocurra primero; después, la tasa baja siguiendo media onda de coseno, hasta casi cero en la última.

    Args:
        red (nn.Module): La red, ya en disp. Queda con los pesos del último paso, no con los mejores.
        cargador (DataLoader): Lotes de entrenamiento.
        lotes_val (list): Lotes de validación, ya armados.
        ruta (Path): Archivo .pt del mejor modelo (solo los pesos). Se reemplaza cada vez que mejora.
        pasos (int): Último paso de cada época.
        cada (int): Pasos entre validaciones.
        tasa (float): Tasa de aprendizaje de Adam en la primera época.
        disp (torch.device | str, optional): Dónde está la red.
        epocas (int, optional): Vueltas a los ejemplos.

    Returns:
        float: La mejor AP de «no habla».
    '''
    error = nn.BCEWithLogitsLoss()                  # lleva la sigmoide por dentro: la red no la trae
    optimizador = torch.optim.Adam(red.parameters(), lr=tasa)
    agenda = torch.optim.lr_scheduler.CosineAnnealingLR(optimizador, T_max=epocas)
    ruta.parent.mkdir(parents=True, exist_ok=True)

    mejor = 0
    suma, cuantas = 0, 0                            # para la pérdida promedio entre validaciones
    t0 = time.perf_counter()
    print(f"{'epoca':>5} {'paso':>6} {'pérdida':>8} {'habla':>7} {'no habla':>9} {'balanceada':>11} {'AP':>7} {'tasa':>7} {'s':>6}")
    for epoca in range(epocas):
        cargador.dataset.epoca = epoca              # antes de que arranquen los procesos, que reciben una copia
        for paso, (m, e, _) in enumerate(cargador):
            m, e = m.to(disp, non_blocking=True), e.to(disp, non_blocking=True)
            y = red(m)
            perdida = error(y, e)
            optimizador.zero_grad()
            perdida.backward()
            optimizador.step()
            suma, cuantas = suma + perdida.detach(), cuantas + 1

            if paso % cada == 0:
                habla, no_habla, balanceada, ap = validar(red, lotes_val, disp)
                es_mejor = ap > mejor
                if es_mejor:
                    mejor = ap
                    torch.save(red.state_dict(), ruta)
                print(f"{epoca:>5} {paso:>6} {float(suma / cuantas):>8.3f} {habla:>7.3f} {no_habla:>9.3f} {balanceada:>11.3f} "
                    f"{ap:>7.3f} {agenda.get_last_lr()[0]:3.5f} {time.perf_counter() - t0:>6.0f}{'  guardado' if es_mejor else ''}", flush=True)
                suma, cuantas = 0, 0
            if paso == pasos:
                break
        agenda.step()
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

    mejor = entrenar(red, cargador, lotes_val, RUTA, PASOS, CADA, TASA, disp, EPOCAS)
    print(f"Mejor AP de no habla: {mejor:.3f}, en {RUTA}")

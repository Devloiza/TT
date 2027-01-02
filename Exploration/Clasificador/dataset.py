'''
Ejemplos de entrenamiento, validación y prueba del clasificador (Obj. 4, paso 1b; obj4_clasificador.md §5).

Voces es un Dataset de PyTorch: cada ejemplo es una mezcla de voz y ruido de L = 8 s a 16 kHz, con su etiqueta por
cuadro (habla o no habla) y su SNR. Se arma al pedirlo, en cinco pasos: elegir los pedazos de voz, concatenarlos con
pausas, elegir el ruido, etiquetar sobre la voz limpia y mezclar. Todo lo que se sortea sale de un generador propio de
cada ejemplo, hecho con la semilla, la época y el índice: el mismo ejemplo sale igual en cualquier máquina y con
cualquier número de procesos.

Código del autor. Claude, a petición del autor: optimizó la elección de pedazos, cambió el piso al silencio de
referencia, escribió el ruido de sesión (p_sesion), medir_cargador() y comparar_num_workers(), y documentó y optimizó el
archivo conservando su estructura y sus resultados.

Uso:
    datos = asignar_conjuntos(leer_indice(['librispeech', 'musan']))
    V = Voces(datos, 888, 'entrenamiento', ['librispeech'], ['musan'], (-10, 15))
    mezcla_, etiqueta, snr = V[0]                      # tensores de (128000,), (500,) y ()
'''
from particion import asignar_conjuntos
from lectura import leer_indice, leer_audio
from modelo import FS, VENTANA, AVANCE
import mezcla
import senal

import numpy as np
import pandas as pd
import torch
from torch.utils.data import Dataset, DataLoader

PAUSA_S = (0.2, 1.5)        # duración de cada pausa entre pedazos, también la del inicio (obj4 §5)
# Columnas del índice que se usan después de filtrar. Las demás se quitan: en Windows, cada proceso del DataLoader
# recibe una copia de estas tablas
COLUMNAS = ('base', 'id', 'hablante', 'grupo', 'ruta', 'fs', 'duracion_s', 'inicio_s', 'fin_s')


def solo_columnas(tabla:pd.DataFrame) -> pd.DataFrame:
    '''La tabla con las COLUMNAS que tenga (inicio_s y fin_s solo existen en la base propia) y el índice desde 0.'''
    return tabla[[c for c in COLUMNAS if c in tabla]].reset_index(drop=True)


class Voces(Dataset):
    '''
    Mezclas de voz y ruido con su etiqueta por cuadro.

    En entrenamiento y validación hay un ejemplo por pedazo de voz del conjunto: ese pedazo es el ancla, y se completa
    con otros de su grupo. Con n_por_franja se arma la prueba: esa cantidad de mezclas por franja de SNR, con las voces
    repartidas en ciclo para que todas aparezcan casi el mismo número de veces.

    Args:
        datos (pd.DataFrame): Índice de las bases con su columna conjunto (asignar_conjuntos(leer_indice(...))).
        semilla (int): Semilla de todo lo que se sortea.
        conjunto (str): 'entrenamiento', 'validacion' o 'prueba'.
        bases_voz (list): Bases de donde sale la voz.
        bases_ruido (list): Bases de donde sale el ruido: su clase ruido y su música sin voz.
        SNR (tuple): SNR mínima y máxima en dB. No se usa con n_por_franja, que trae las suyas.
        p_sesion (float, optional): Probabilidad de usar como ruido el silencio de referencia de la misma persona. Solo
            tiene efecto en la base propia, la única que lo trae.
        n_por_franja (int, optional): Mezclas por franja de SNR, para la prueba. None: un ejemplo por pedazo.

    Raises:
        ValueError: Si el conjunto se queda sin voces o sin ruidos (p. ej. una base que no se leyó).

    La época (self.epoca) se cambia desde afuera para tener mezclas nuevas en cada vuelta; en validación y prueba se
    deja fija. Los procesos del DataLoader reciben una copia al arrancar: con persistent_workers=True no ven un cambio
    posterior.
    '''
    def __init__(self, datos:pd.DataFrame, semilla:int, conjunto:str, bases_voz:list, bases_ruido:list, SNR:tuple,
                 p_sesion:float = 0.3, n_por_franja:int = None):
        self.L = 8.0                                   # segundos por ejemplo
        self.fs = FS
        self.n = int(self.fs * self.L)                 # muestras por ejemplo
        self.SNR = SNR
        self.p_sesion = p_sesion
        self.semilla = semilla
        self.epoca = 0
        self.n_por_franja = n_por_franja
        self.corte = senal.leer_corte()                # el pasa-altas vigente, leído una sola vez

        ## VOCES, con su grupo de continuidad: la persona, o la carpeta en CIEMPIESS (lo más cercano al programa)
        voces = datos[(datos["conjunto"] == conjunto)
                      & (datos["clase"] == "voz")
                      & (datos["base"].isin(bases_voz))]
        if len(voces) == 0:
            raise ValueError(f"Sin voces, revisar base: conjunto {conjunto}, pedidas {bases_voz}")
        quien = voces["hablante"].where(voces["base"] != "ciempiess", voces["subconjunto"])
        self.voces = solo_columnas(voces.assign(grupo=voces["base"] + ":" + quien))

        # En arreglos, lo que se consulta en cada ejemplo: leer de numpy es más rápido que .iloc
        self.grupos = self.voces.groupby("grupo").indices       # grupo: posiciones de sus pedazos, en orden
        self.grupo_de = self.voces["grupo"].to_numpy()
        self.hablante_de = self.voces["hablante"].to_numpy()
        self.duraciones = self.voces["duracion_s"].to_numpy()

        ## RUIDOS: la música, solo sin voz, porque el canto haría ambigua la etiqueta
        es_ruido = (datos["clase"] == "ruido") | ((datos["clase"] == "musica") & (datos["con_voz"] == "0"))
        self.ruidos = solo_columnas(datos[(datos["conjunto"] == conjunto) & es_ruido & datos["base"].isin(bases_ruido)])
        if len(self.ruidos) == 0:
            raise ValueError(f"Sin ruidos, revisar base: conjunto {conjunto}, pedidas {bases_ruido}")

        ## SILENCIO DE REFERENCIA de cada persona (un pedazo de 30 s por sesión): da su piso (obj4 §4.3) y su ruido de
        ## sesión (§5). Solo la base propia trae la columna tipo; sin ella (etapas 1 y 2) las dos tablas quedan vacías
        es_referencia = (datos["tipo"] == "silencio_referencia") if "tipo" in datos else False
        referencias = solo_columnas(datos[(datos["base"] == "propia")
                                          & (datos["clase"] == "ruido")
                                          & es_referencia
                                          & (datos["hablante"].isin(self.voces["hablante"].unique()))])
        self.pisos = {}
        self.ruido_sesion = {}
        for hablante, filas in referencias.groupby("hablante"):
            niveles = [self.nivel(leer_audio(f, self.corte)) for _, f in filas.iterrows()]
            self.pisos[hablante] = np.median(np.concatenate(niveles))
            self.ruido_sesion[hablante] = filas.iloc[-1]

        ## PRUEBA POR FRANJAS: las SNR fijas y qué voz lleva cada una (barajadas una vez y recorridas en ciclo)
        if n_por_franja is not None:
            rng_prueba = np.random.default_rng([semilla, 2])
            self.snr_fijas = mezcla.snr_por_franja(rng_prueba, n_por_franja)
            perm = rng_prueba.permutation(len(self.voces))
            self.voz_de = perm[np.arange(len(self.snr_fijas)) % len(self.voces)]

    def __len__(self) -> int:
        '''Cuántos ejemplos hay: uno por SNR fija en la prueba por franjas, o uno por pedazo de voz.'''
        return len(self.snr_fijas) if self.n_por_franja is not None else len(self.voces)

    def __getitem__(self, k:int) -> tuple:
        '''
        Arma el ejemplo k.

        Returns:
            tuple: mezcla (128000 muestras), etiqueta por cuadro (500; 1 = habla) y SNR en dB, en float32.
        '''
        rng = np.random.default_rng([self.semilla, self.epoca, k])
        i = int(self.voz_de[k]) if self.n_por_franja is not None else k
        hablante = self.hablante_de[i]

        ## VOZ
        pedazos, pausas = self.elegir_pedazos(i, rng)
        voz = self.armar_voz(pedazos, pausas, rng)

        ## RUIDO
        ruido = leer_audio(self.elegir_ruido(hablante, rng), self.corte)
        snr = float(self.snr_fijas[k]) if self.n_por_franja is not None else mezcla.snr_aleatoria(rng, *self.SNR)

        ## ETIQUETA Y MEZCLA: el piso, si se conoce, cuenta en las dos
        piso = self.pisos.get(hablante)
        etiqueta = self.etiquetar(voz, piso)
        m = mezcla.mezclar(voz, ruido, snr, rng, piso_db=piso)

        return torch.from_numpy(m["mezcla"]), torch.from_numpy(etiqueta), torch.tensor(snr, dtype=torch.float32)

    def elegir_pedazos(self, i:int, rng:np.random.Generator) -> tuple:
        '''
        El pedazo i (el ancla, siempre el primero) y acompañantes al azar de su mismo grupo, hasta llenar L.

        Returns:
            tuple: (pedazos, pausas): las posiciones en self.voces y los segundos de pausa antes de cada uno.
        '''
        grupo = self.grupos[self.grupo_de[i]]
        pausas = [rng.uniform(*PAUSA_S)]
        pedazos = [i]
        total = pausas[0] + self.duraciones[i]
        while total < self.L:
            # Los del grupo que aún no se usan. Las dos listas ya vienen sin repetidos: assume_unique evita ordenarlas
            candidatos = np.setdiff1d(grupo, pedazos, assume_unique=True)
            if len(candidatos) == 0:                   # grupo agotado: lo que falte se completa con silencio
                break
            pedazo = int(rng.choice(candidatos))
            pausas.append(rng.uniform(*PAUSA_S))
            pedazos.append(pedazo)
            total += pausas[-1] + self.duraciones[pedazo]
        return pedazos, pausas

    def armar_voz(self, pedazos:list, pausas:list, rng:np.random.Generator) -> np.ndarray:
        '''
        Concatena pausa, pedazo, pausa, pedazo… y lo deja en L segundos exactos: si sobra, recorta en un punto al azar;
        si falta, completa con silencio al final.
        '''
        partes = []
        for pedazo, pausa in zip(pedazos, pausas):
            partes.append(np.zeros(int(round(pausa * self.fs)), np.float32))
            partes.append(leer_audio(self.voces.iloc[pedazo], self.corte))
        audio = np.concatenate(partes)
        if len(audio) >= self.n:
            inicio = int(rng.integers(0, len(audio) - self.n + 1))
            return audio[inicio:inicio + self.n]
        return np.concatenate([audio, np.zeros(self.n - len(audio), np.float32)])

    def elegir_ruido(self, hablante:str, rng:np.random.Generator) -> pd.Series:
        '''
        La fila del ruido: el silencio de referencia de la misma persona (con probabilidad p_sesion) o uno al azar de
        bases_ruido. Si dura más de L, la fila queda con inicio y fin de un tramo de L segundos en un punto al azar.
        '''
        if hablante in self.ruido_sesion and rng.random() < self.p_sesion:
            fila = self.ruido_sesion[hablante]
        else:
            fila = self.ruidos.iloc[rng.integers(0, len(self.ruidos))]
        if fila["duracion_s"] > self.L:
            # El desplazamiento se suma al inicio que ya traiga la fila: el silencio de referencia es un pedazo dentro
            # de la sesión; MUSAN no trae inicio_s (vacío o sin la columna) y empieza en 0
            inicio = fila.get("inicio_s", np.nan)
            inicio = 0.0 if pd.isna(inicio) else float(inicio)
            fila = fila.copy()
            fila["inicio_s"] = inicio + rng.uniform(0, fila["duracion_s"] - self.L)
            fila["fin_s"] = fila["inicio_s"] + self.L
        return fila

    def etiquetar(self, voz:np.ndarray, piso:float = None) -> np.ndarray:
        '''
        Etiqueta por cuadro de la voz limpia, con la regla de energía de obj4 §4.3: 1 (habla) si el nivel está a menos
        de RANGO_DB del máximo del ejemplo y, si se conoce el piso, a más de UMBRAL_DB sobre él.
        '''
        niveles = self.nivel(voz)
        habla = niveles > niveles.max() - mezcla.RANGO_DB
        if piso is not None:
            habla &= niveles > piso + mezcla.UMBRAL_DB
        return habla.astype(np.float32)

    @staticmethod
    def nivel(x:np.ndarray) -> np.ndarray:
        '''Nivel en dB de cada cuadro, en la misma rejilla que la STFT del modelo.'''
        return mezcla.det.nivel_db(x, VENTANA, AVANCE)


def medir_cargador(V:Dataset, num_workers:int, lotes:int = 20, batch_size:int = 32, semilla:int = 888) -> dict:
    '''
    Cuánto tarda el DataLoader con num_workers procesos (hecha por Claude a petición del autor, 2026-12-30).

    Separa el arranque (hasta el primer lote: en Windows, cada proceso vuelve a importar este archivo, y los procesos
    arrancan uno tras otro) de la preparación en marcha, que es lo que cuenta en una época larga. Mientras arrancan los
    últimos procesos, los primeros ya llenan la cola (prefetch_factor = 2 lotes por proceso): esos lotes ya hechos se
    descartan antes de medir, porque salen sin esperar y harían ver más rápida la preparación.

    Args:
        V (Dataset): El conjunto (Voces, o un Subset de él).
        num_workers (int): Procesos que preparan los ejemplos (0: en el proceso principal).
        lotes (int, optional): Lotes que se miden, después del primero y de los 2·num_workers ya hechos. El conjunto
            necesita al menos (1 + 2·num_workers + lotes)·batch_size ejemplos.
        batch_size (int, optional): Ejemplos por lote.
        semilla (int, optional): Para el orden de los ejemplos.

    Returns:
        dict: num_workers, arranque_s (hasta el primer lote), s_por_lote y ejemplos_s de los lotes medidos.
    '''
    import time
    cargador = DataLoader(V, batch_size=batch_size, shuffle=True, num_workers=num_workers,
                          generator=torch.Generator().manual_seed(semilla))
    t0 = time.perf_counter()
    it = iter(cargador)
    next(it)
    t1 = time.perf_counter()
    for _ in range(2 * num_workers):                         # los que ya esperaban en la cola
        next(it)
    t1b = time.perf_counter()
    for _ in range(lotes):
        next(it)
    t2 = time.perf_counter()
    del it                                                   # cierra los procesos antes de la siguiente medición
    return {"num_workers": num_workers, "arranque_s": t1 - t0, "s_por_lote": (t2 - t1b) / lotes,
            "ejemplos_s": lotes * batch_size / (t2 - t1b)}


def comparar_num_workers(V:Dataset, valores=(0, 2, 4, 8, 12), lotes:int = 20, batch_size:int = 32) -> pd.DataFrame:
    '''
    medir_cargador() con cada número de procesos, en una tabla.
    Se corre dentro de if __name__ == "__main__" (Windows); sirve igual en otra máquina (p. ej. la laptop).
    '''
    filas = []
    for nw in valores:
        r = medir_cargador(V, nw, lotes, batch_size)
        print(f"num_workers={nw:>2}: arranque {r['arranque_s']:5.1f} s; {r['s_por_lote']:.2f} s por lote; "
              f"{r['ejemplos_s']:6.0f} ejemplos/s")
        filas.append(r)
    return pd.DataFrame(filas)


if __name__ == "__main__":
    SEED = 888
    SNR_ENTRENAMIENTO = (mezcla.SNR_ENTRENAMIENTO_MIN_DB, mezcla.SNR_ENTRENAMIENTO_MAX_DB)
    SNR_VALIDACION = (mezcla.SNR_MIN_DB, mezcla.SNR_MAX_DB)
    P_SESION = 0.3

    # Bases de voz de cada etapa (obj4 §2). El ruido es MUSAN en las tres; el de sesión, en la 3, va por p_sesion
    ETAPA = 1
    bases_voz = {1: ['librispeech'],
                 2: ['mls_es', 'ciempiess'],
                 3: ['propia']}
    bases_ruido = ['musan']

    datos = asignar_conjuntos(leer_indice(bases_voz[ETAPA] + bases_ruido))     # solo las bases que se usan
    V = Voces(datos, SEED, 'entrenamiento', bases_voz[ETAPA], bases_ruido, SNR_ENTRENAMIENTO, P_SESION)
    P = Voces(datos, SEED, 'prueba', bases_voz[ETAPA], bases_ruido, SNR_VALIDACION, P_SESION, n_por_franja=500)

    print(f"Etapa {ETAPA}: {len(V)} ejemplos de entrenamiento y {len(P)} de prueba")
    for nombre, t in zip(("mezcla", "etiqueta", "SNR"), V[0]):
        print(f"{nombre:>9}: {tuple(t.shape)}, de {t.min():.2f} a {t.max():.2f}")
    # comparar_num_workers(V)      # velocidad del DataLoader en esta máquina

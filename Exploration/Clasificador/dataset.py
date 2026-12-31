from particion import asignar_conjuntos
from lectura import leer_indice, leer_audio
import mezcla

import numpy as np
import pandas as pd
import torch
from torch.utils.data import Dataset, DataLoader

class Voces(Dataset):
    def __init__(self, datos:pd.DataFrame, semilla:int, conjunto:str, bases_voz:list, bases_ruido:list, SNR:tuple,
                 p_sesion:float = 0.3, n_por_franja: int = None):
        self.L = 8.0
        self.fs = 16000 # Hz
        self.SNR = SNR
        self.p_sesion = p_sesion   # probabilidad de usar como ruido el silencio de referencia de la misma persona
        self.n = int(self.fs * self.L)
        self.voces = datos[(datos["conjunto"] == conjunto)
                            &(datos["clase"]=="voz")
                            &(datos["base"].isin(bases_voz))].reset_index(drop = True)
        if len(self.voces) == 0: raise ValueError(f"Sin voces, revisar base: conjunto {conjunto} pedidas {bases_voz}")
        self.voces["grupo"] = self.voces["base"]+":"+np.where(self.voces['base'] == "ciempiess", self.voces["subconjunto"], self.voces["hablante"])
        
        self.ruidos = datos[(datos["conjunto"] == conjunto)
                            &((datos['clase']=="ruido") 
                            | (datos["clase"]=="musica") & (datos['con_voz']=='0'))
                            &(datos["base"].isin(bases_ruido))].reset_index(drop = True)

        # Piso de cada persona (obj4 §4.3): su silencio de referencia (un pedazo de 30 s por sesión). Solo la base
        # propia trae la columna tipo; sin ella (etapas 1 y 2) no hay personas y la tabla queda vacía.
        es_referencia = (datos["tipo"] == "silencio_referencia") if "tipo" in datos else False
        ruido_persona = datos[(datos["base"] == "propia")
                                   &(datos["clase"] == "ruido")
                                   & es_referencia
                                   &(datos["hablante"].isin(self.voces["hablante"].unique()))].reset_index(drop=True)

        
        self.pisos = {}
        for clave, filas in ruido_persona.groupby("hablante"):
            niveles = []
            for _, f in filas.iterrows():
                ruido = leer_audio(f)
                nivel = mezcla.det.nivel_db(ruido, 512, 256)
                niveles.append(nivel)
            self.pisos[clave] = np.median(np.concatenate(niveles))

        # Ruido de sesión (etapa 3, obj4 §5): el mismo silencio de referencia, una fila por persona
        self.ruido_sesion = {f["hablante"]: f for _, f in ruido_persona.iterrows()}
        
        self.grupos = self.voces.groupby('grupo').indices
        self.duraciones = self.voces['duracion_s'].to_numpy()   # arreglo: leer de numpy es más rápido que .iloc
        self.semilla = semilla
        self.epoca = 0
        self.n_por_franja = n_por_franja
        if n_por_franja is not None:
            rng_prueba = np.random.default_rng([semilla, 2])
            self.snr_fijas = mezcla.snr_por_franja(rng_prueba, n_por_franja)
            perm = rng_prueba.permutation(len(self.voces))
            self.voz_de = perm[np.arange(len(self.snr_fijas))%len(self.voces)]

    def __len__(self):
        return len(self.snr_fijas) if self.n_por_franja is not None else len(self.voces)

    def __getitem__(self, k):
        rng = np.random.default_rng([self.semilla, self.epoca, k])
        
        i = int(self.voz_de[k]) if self.n_por_franja is not None else k

        grupo = self.grupos[self.voces['grupo'].iloc[i]]

        # Arranque: pausa inicial y el ancla, que siempre es el primer pedazo
        pausas = [rng.uniform(0.2, 1.5)]   # Pausa aleatoria de 0.2 a 1.5 s
        pedazos = [i]
        total = pausas[0] + self.duraciones[i]

        # Acompañantes al azar del mismo grupo, sin repetir ninguno, hasta llenar L
        while total < self.L:
            candidatos = np.setdiff1d(grupo, pedazos)   # los del grupo que aún no se usan
            if len(candidatos) == 0:                   # grupo agotado: lo que falte se completa con pausa
                break
            pedazo = int(rng.choice(candidatos))
            pausas.append(rng.uniform(0.2, 1.5))
            pedazos.append(pedazo)
            total += pausas[-1] + self.duraciones[pedazo]

        ## VOZ
        voz = self.armar_voz(pedazos, pausas, rng)

        ## RUIDO: el silencio de referencia de la misma persona (con probabilidad p_sesion) o uno de MUSAN
        hablante = self.voces["hablante"].iloc[i]
        if hablante in self.ruido_sesion and rng.random() < self.p_sesion:
            fila = self.ruido_sesion[hablante]
        else:
            fila = self.ruidos.iloc[rng.integers(0, len(self.ruidos))]

        # Solo L segundos en un punto al azar. El desplazamiento se suma al inicio que ya traiga la fila: el silencio
        # de referencia es un pedazo dentro de la sesión; MUSAN no trae inicio_s (vacío o sin la columna) y empieza en 0
        if fila['duracion_s'] > self.L:
            inicio = fila.get('inicio_s', np.nan)
            inicio = 0.0 if pd.isna(inicio) else float(inicio)
            fila = fila.copy()
            fila['inicio_s'] = inicio + rng.uniform(0, fila['duracion_s']-self.L)
            fila['fin_s'] = fila['inicio_s'] + self.L
        
        ruido = leer_audio(fila)
        snr = float(self.snr_fijas[k]) if self.n_por_franja is not None else mezcla.snr_aleatoria(rng, self.SNR[0], self.SNR[1])

        ## ETIQUETAS
        piso = self.pisos.get(hablante)
        niveles = mezcla.det.nivel_db(voz, 512, 256)

        cerca_del_max = niveles > niveles.max()-mezcla.RANGO_DB

        habla = cerca_del_max & (niveles > piso + mezcla.UMBRAL_DB) if piso is not None else cerca_del_max
        etiqueta = habla.astype(np.float32)

        ## MEZCLA
        m = mezcla.mezclar(voz, ruido, snr, rng, piso_db=piso)   # el piso, si se conoce, también cuenta al medir la SNR

        ## TENSORES
        t_mezcla = torch.from_numpy(m['mezcla'])
        t_etiqueta = torch.from_numpy(etiqueta)
        t_snr = torch.tensor(snr, dtype=torch.float32)

        return t_mezcla, t_etiqueta, t_snr

    def armar_voz(self, pedazos, pausas, rng):
        
        partes = []

        for pe, pa in zip(pedazos, pausas):
            pedazo = leer_audio(self.voces.iloc[pe])
            pausa = np.zeros(int(round(pa*self.fs)), np.float32)
            partes.append(pausa)
            partes.append(pedazo)
        
        audio_armado = np.concatenate(partes)

        if len(audio_armado) >= self.n:
            inicio = int(rng.integers(0, len(audio_armado)-self.n+1))
            audio_armado = audio_armado[inicio:inicio+self.n]
        else:
            audio_armado = np.concatenate([audio_armado, np.zeros(self.n-len(audio_armado), np.float32)])

        return audio_armado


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
    import os
    import time
    # os.system('cls')
    t_ini = time.time()
    SEED = 888
    SNR_ENTRENAMIENTO = (mezcla.SNR_ENTRENAMIENTO_MIN_DB,mezcla.SNR_ENTRENAMIENTO_MAX_DB)
    SNR_VALIDACION = (mezcla.SNR_MIN_DB, mezcla.SNR_MAX_DB)

    # Datos para incializar Voces
    ETAPA = 1
    bases_voz = {1:['librispeech'],
                 2:['mls_es', 'ciempiess'],
                 3:['propia']}
    
    bases_ruido = ['musan']   # en las tres etapas; el ruido de sesión de la etapa 3 va por p_sesion
    P_SESION = 0.3
    
    datos = leer_indice(list(set(bases_voz[ETAPA]+bases_ruido))) # Para leer sólo lo que se usa
    asignados = asignar_conjuntos(datos)
    
    V = Voces(asignados, SEED,'entrenamiento', bases_voz[ETAPA], bases_ruido, SNR_ENTRENAMIENTO, P_SESION)

    P = Voces(asignados, SEED, 'prueba', bases_voz[ETAPA], bases_ruido, SNR_VALIDACION, P_SESION, n_por_franja=500)

    print(len(P))
    # cargador = DataLoader(V, batch_size=32, shuffle=True, num_workers=4, 
    #                       generator=torch.Generator().manual_seed(SEED), persistent_workers=True)
    # c = 0
    # for m,e,s in cargador:
    #     # print(m.shape, e.shape, s.shape)
    #     c+=1
    #     if c > 20: break
    # print(time.time()-t_ini)
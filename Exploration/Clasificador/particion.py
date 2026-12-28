'''
Qué persona o archivo va a entrenamiento, validación y a prueba (Obj. 4, paso 1a; obj4_clasificador.md §4.5).

Base propia: se reparte por persona, contando personas y balanceando por sexo y grupo de edad con la regla de
restos mayores (un estrato de una sola persona nunca recibe el +1). Primero se sortea prueba y, de las personas
que quedan, validación. La tabla se guarda en particiones/ (versionada, solo hablante y conjunto) con sus
parámetros, y no se sobreescribe: las personas ya repartidas no se mueven.

Código del autor; Claude escribió el guardado a petición del autor, corrigió y completó cuotas() y
personificador() a petición, y documentó y optimizó el archivo conservando su estructura.
'''
import datetime
import json
from pathlib import Path

from lectura import leer_indice
import pandas as pd
import numpy as np
from estadisticas_audios import debug


## CONSTANTES IMPORTANES
DEBUG = False

# Dónde se guarda la partición (en el repo: solo códigos y conjunto, sin datos de las personas)
CARPETA_PARTICIONES = Path(__file__).resolve().parent / "particiones"
ARCHIVO_PARTICION = CARPETA_PARTICIONES / "particion_propia.csv"
ARCHIVO_PARAMETROS = CARPETA_PARTICIONES / "particion_propia.json"
REGLA = ("por persona; estratos de sexo y grupo de edad; restos mayores con desempate al azar; "
         "un estrato de una persona no recibe el +1; validación se sortea entre las que quedan tras prueba")

# Porcentaje a cumplir de cada proporción:
# 20% del total para prueba; de las personas que quedan (el 80%), 20% para validación
P_PRUEBA = 20
P_VALIDACION = 20

# Utilidades
SEED = 888
VOZ_FONDO_RUIDO = True


## FUNCIONES AUXILIARES

def seccionador(db:pd.DataFrame, columna:str, dato:str):
    '''
    Etiquetas de las filas de db cuya columna vale dato.

    Args:
        db (pd.DataFrame): Tabla donde se busca.
        columna (str): Columna que se compara.
        dato (str): Valor buscado; si es NaN, se buscan los vacíos.

    Returns:
        pd.Index: Etiquetas de las filas (para usar con loc, no con iloc).
    '''
    if pd.isna(dato):                       # NaN nunca es igual a NaN: los vacíos se buscan con isna()
        return db[db[columna].isna()].index
    return db[db[columna] == dato].index

def etiquetador(datos:pd.DataFrame):
    '''
    Agrupa las filas de cada base por la columna que define su reparto.

    LibriSpeech y MLS, por su partición oficial; MUSAN, por clase; la propia, por hablante; CIEMPIESS, en un
    solo grupo (solo entrenamiento, porque no tiene identificador de hablante).

    Args:
        datos (pd.DataFrame): Índice de las bases (leer_indice()); puede traer solo algunas.

    Returns:
        dict: {base: {columna: {valor: etiquetas de sus filas}}}.
    '''
    pro = "etiquetador"
    bases = datos['base'].unique() # ciempiess sólo para training porque tiene varios hablantes.
    index_bases = {k:None for k in bases}
    keys_base = {
        'ciempiess': ['base'],
        'librispeech': ['particion'],
        'mls_es': ['particion'],
        'musan': ['clase'],
        'propia': ['hablante']
    }
    for b in bases:
        base = datos[datos['base'] == b]
        dic_busqueda = {k:{} for k in keys_base[b]}
        index_bases[b] = dic_busqueda
        for k in list(dic_busqueda.keys()):
            unicos = base[k].unique()
            for u in unicos:
                index_bases[b][k][u] = seccionador(base, k, u)

    if DEBUG:                               # cuántas filas tiene cada grupo, no los índices completos
        for b, columnas in index_bases.items():
            for k, grupos in columnas.items():
                debug(pro, f"{b} / {k}: {len(grupos)} grupos, " +
                           ", ".join(f"{u}: {len(i)}" for u, i in list(grupos.items())[:6]) +
                           (" ..." if len(grupos) > 6 else ""))

    return index_bases

## Funciones para la construcción homogénea del entrenamiento y pruebas
COLUMNAS_PERSONA = ['hablante', 'sexo', 'grupo_edad']

def personificador(datos:pd.DataFrame, dic_etiquetas:dict = None) -> pd.DataFrame:
    '''
    Tabla de una fila por persona de la base propia, que es el nivel en que se estratifica y se sortea.

    Args:
        datos (pd.DataFrame): Índice de las bases (leer_indice()).
        dic_etiquetas (dict, optional): Lo que devuelve etiquetador(datos); si no se da, se calcula.

    Returns:
        pd.DataFrame: hablante, sexo y grupo_edad, ordenada por hablante (para que el sorteo sea reproducible).

    Raises:
        ValueError: Si una persona tiene más de un sexo o grupo de edad en el índice (p. ej. dos carpetas con el
            mismo código, o la misma persona grabada dos veces).
    '''
    pro = "personificador"
    if dic_etiquetas is None:
        dic_etiquetas = etiquetador(datos)
    propia = dic_etiquetas['propia']['hablante']
    personas = [p for p in propia if p != '']             # '' son las grabaciones ruido_lugar, sin persona

    # Seguro: todas las filas de cada persona deben decir lo mismo, porque se toma solo la primera.
    todas = datos.loc[np.concatenate([propia[p] for p in personas]), COLUMNAS_PERSONA]
    distintos = todas.groupby('hablante')[['sexo', 'grupo_edad']].nunique()
    raras = distintos.index[(distintos > 1).any(axis=1)].tolist()
    if raras:
        raise ValueError(f"{pro}: estas personas tienen más de un sexo o grupo de edad en el índice: {raras}")

    tabla = datos.loc[[propia[p][0] for p in personas], COLUMNAS_PERSONA]   # loc: son etiquetas, no posiciones
    tabla = tabla.sort_values('hablante').reset_index(drop=True)

    if DEBUG:
        debug(pro, f"{len(tabla)} personas; por sexo: {tabla['sexo'].value_counts().to_dict()}")
    return tabla

def cuotas(tabla:pd.DataFrame, porcentaje:int, rng:np.random.Generator) -> pd.Series:
    '''
    Cuántas personas de cada estrato van al conjunto que se sortea (regla de restos mayores).

    El total es round(porcentaje · N / 100). Cada estrato recibe la parte entera de su cuota y las personas que
    faltan van a los estratos con mayor resto, sin contar los de una sola persona; los empates se sortean.
    Todo en enteros, para que los restos iguales empaten de verdad.

    Args:
        tabla (pd.DataFrame): Personas entre las que se sortea (hablante, sexo, grupo_edad).
        porcentaje (int): Porcentaje entero del conjunto (p. ej. 20).
        rng (np.random.Generator): Generador único del reparto.

    Returns:
        pd.Series: Cuota por estrato, con índice (grupo_edad, sexo).
    '''
    pro = "cuotas"
    n_i = tabla.groupby(['grupo_edad', 'sexo']).size()
    N = len(tabla)
    total = (porcentaje*N+50)//100 # +50 para redondear al más cercano (5.4 -> 5, 5.6 -> 6)
    base_i = n_i*porcentaje//100
    resto_i = n_i*porcentaje%100
    faltan = int(total - base_i.sum())

    # Candidatos al +1: estratos de más de una persona y con resto (un estrato de una persona nunca va a prueba)
    candidatos = resto_i[(n_i > 1) & (resto_i > 0)]
    oc = {
        'resto': candidatos,
        'rng': rng.random(len(candidatos))   # desempate al azar entre restos iguales
    }
    orden_candidatos = pd.DataFrame(oc).sort_values(by=['resto', 'rng'], ascending=[False, True])
    if faltan > len(orden_candidatos):
        debug(pro, f"AVISO: faltan {faltan} lugares y solo hay {len(orden_candidatos)} candidatos; "
                   f"quedan {total - faltan + len(orden_candidatos)} de {total}")
    cuota_i = base_i.copy()                  # base_i se conserva para el debug
    cuota_i.loc[orden_candidatos.index[:faltan]] += 1

    if DEBUG:
        debug(pro, f"{N} personas, {porcentaje} %: total {total}, partes enteras {base_i.sum()}, faltan {faltan}")
        comprobacion = pd.DataFrame({
                    'n': n_i,
                    'base': base_i,
                    'resto': resto_i,
                    'cuota': cuota_i
                })
        debug(pro + " - comprobación", f"\n{comprobacion}")
        debug(pro + " - orden de candidatos", f"\n{orden_candidatos}")
        debug(pro, f"suma de cuotas: {cuota_i.sum()}")

    return cuota_i

def ordenar(tabla:pd.DataFrame, cuotas:pd.Series, rng:np.random.Generator) -> list:
    '''
    Sortea quiénes van al conjunto: en cada estrato, baraja sus códigos (ya ordenados) y toma los primeros k.

    Args:
        tabla (pd.DataFrame): Personas entre las que se sortea, ordenadas por hablante.
        cuotas (pd.Series): Lo que devuelve cuotas(), con índice (grupo_edad, sexo).
        rng (np.random.Generator): El mismo generador que usó cuotas().

    Returns:
        list: Códigos elegidos.
    '''
    pro = "ordenar"
    elegidos = []
    for (grupo, sexo), k in cuotas.items():
        if k == 0: continue
        codigos =  tabla[(tabla['grupo_edad'] == grupo) & (tabla['sexo'] == sexo)]['hablante'].to_numpy()
        seleccion = rng.permutation(codigos)[:k]
        elegidos.extend(seleccion)
    if DEBUG:
        debug(pro + ' - elegidos', elegidos)
    return elegidos

def particionador(datos:pd.DataFrame, semilla:int = SEED) -> pd.DataFrame:
    '''
    Reparte a las personas de la base propia: primero prueba y, de las que quedan, validación.

    El orden de llamadas al generador es fijo (cuotas y sorteo de prueba, cuotas y sorteo de validación), así que
    la misma semilla y las mismas personas dan siempre la misma tabla.

    Args:
        datos (pd.DataFrame): Índice (leer_indice()); basta con la base propia, las demás se ignoran.
        semilla (int, optional): Semilla del reparto. Por defecto, SEED.

    Returns:
        pd.DataFrame: hablante, sexo, grupo_edad y conjunto (entrenamiento, validacion o prueba).
    '''
    pro = 'particionador'
    tabla = personificador(datos[datos['base'] == 'propia'])   # solo se agrupa la propia, no las 284 mil filas
    tabla['conjunto'] = "entrenamiento"
    label = [(P_PRUEBA, 'prueba'), (P_VALIDACION, 'validacion')]
    rng_g = np.random.default_rng(semilla)
    for (porcentaje, conjunto) in label:
        tabla_m = tabla[tabla['conjunto'] == 'entrenamiento']
        cuotas_ = cuotas(tabla_m, porcentaje, rng_g)
        elegidos = ordenar(tabla_m, cuotas_, rng_g)
        tabla.loc[tabla['hablante'].isin(elegidos), 'conjunto'] = conjunto

    if DEBUG:
        debug(pro + ' - tabla', f"\n{tabla}")

    return tabla

## GUARDAR
def guardar_particion(tabla:pd.DataFrame, semilla:int = SEED, sobreescribir:bool = False) -> Path:
    '''
    Guarda la partición en particiones/: el CSV con hablante y conjunto, y el JSON con cómo se hizo.

    No sobreescribe: las personas ya repartidas no se mueven (obj4 §4.5). Para rehacerla a propósito, pasar
    sobreescribir=True.

    Args:
        tabla (pd.DataFrame): Lo que devuelve particionador().
        semilla (int, optional): La semilla con que se hizo, para el JSON. Por defecto, SEED.
        sobreescribir (bool, optional): Reemplazar una partición que ya existe. Por defecto, False.

    Returns:
        Path: Ruta del CSV.

    Raises:
        FileExistsError: Si ya hay una partición y no se pidió sobreescribir.
    '''
    pro = "guardar_particion"
    if ARCHIVO_PARTICION.exists() and not sobreescribir:
        raise FileExistsError(f"{pro}: ya existe {ARCHIVO_PARTICION.name}; las personas repartidas no se mueven. "
                              "Para rehacerla a propósito, sobreescribir=True.")
    CARPETA_PARTICIONES.mkdir(parents=True, exist_ok=True)

    salida = tabla[['hablante', 'conjunto']].sort_values('hablante')
    salida.to_csv(ARCHIVO_PARTICION, index=False, encoding="utf-8", lineterminator="\n")  # \n: diffs limpios en git

    parametros = {
        "fecha": datetime.datetime.now().isoformat(timespec="seconds"),
        "semilla": int(semilla),
        "p_prueba": P_PRUEBA,
        "p_validacion": P_VALIDACION,
        "regla": REGLA,
        "personas": {k: int(v) for k, v in salida['conjunto'].value_counts().sort_index().items()},
    }
    with open(ARCHIVO_PARAMETROS, "w", encoding="utf-8", newline="\n") as f:
        json.dump(parametros, f, ensure_ascii=False, indent=2)

    leida = pd.read_csv(ARCHIVO_PARTICION, dtype=str)       # comprobación: lo escrito se lee igual
    if not leida.equals(salida.reset_index(drop=True).astype(str)):
        raise RuntimeError(f"{pro}: {ARCHIVO_PARTICION.name} no se leyó igual a como se escribió")

    if DEBUG:
        debug(pro, f"{ARCHIVO_PARTICION} ({parametros['personas']}, semilla {semilla})")
    return ARCHIVO_PARTICION

## MAIN
if __name__ == "__main__":
    import os
    os.system('cls')
    DEBUG = False
    datos = leer_indice(['propia'])     # la partición solo necesita la base propia (0.03 s en vez de 1.1 s)
    tabla = particionador(datos)
    print(tabla['conjunto'].value_counts())
    try:
        guardar_particion(tabla)
    except FileExistsError as e:
        print(e)
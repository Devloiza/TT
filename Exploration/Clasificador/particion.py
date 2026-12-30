'''
Qué persona o archivo va a entrenamiento, validación y a prueba (Obj. 4, paso 1a; obj4_clasificador.md §4.5).

Las dos bases que no traen partición se reparten con la misma regla: unidades agrupadas en estratos, cuotas por
restos mayores (un estrato de una sola unidad nunca recibe el +1) y sorteo reproducible; primero prueba y, de lo
que queda, validación (repartir()).
    - Base propia: la unidad es la persona y los estratos, sexo y grupo de edad (particionador()).
    - MUSAN: la unidad es el archivo, salvo en la música, donde es el artista; los estratos, clase y fuente
      (particionador_musan(), con su propio generador). Cada artista pertenece a la fuente donde tiene más pistas;
      las pistas sin artista van a entrenamiento.
Cada partición se guarda en particiones/ (versionada; solo el código de la unidad o archivo y su conjunto) con sus
parámetros, y no se sobreescribe: lo ya repartido no se mueve. asignar_conjuntos() lleva el conjunto a cada fila del
índice de cualquier base (LibriSpeech y MLS por su partición oficial; CIEMPIESS a entrenamiento, sin sus copias
repetidas), leyendo las particiones guardadas.

Código del autor (personificador, cuotas, ordenar, particionador). Claude, a petición del autor: corrigió y completó
cuotas() y personificador(), escribió el guardado, generalizó cuotas() y ordenar() a cualquier estrato y unidad
(sin cambiar su lógica), escribió repartir() con el ciclo del autor, el reparto de MUSAN (unidades_musan() y
particionador_musan()), el conjunto de cada fila (leer_particion() y asignar_conjuntos()), y documentó y optimizó
el archivo conservando su estructura.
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
COLUMNA_CODIGO = {'propia': 'hablante', 'musan': 'id'}     # qué columna identifica cada fila del CSV guardado
CONTEO = {'propia': 'personas', 'musan': 'archivos'}       # qué se cuenta en el JSON
REGLA = {
    'propia': ("por persona; estratos de sexo y grupo de edad; restos mayores con desempate al azar; "
               "un estrato de una persona no recibe el +1; validación se sortea entre las que quedan tras prueba"),
    'musan': ("por archivo, y en la música por artista (cada artista en la fuente donde tiene más pistas); "
              "estratos de clase y fuente; restos mayores con desempate al azar; un estrato de una unidad no "
              "recibe el +1; las pistas sin artista van a entrenamiento; validación se sortea entre lo que queda "
              "tras prueba; generador propio, default_rng([semilla, 1])"),
}

# Estratos y unidad de cada base
ESTRATO_PERSONA = ('grupo_edad', 'sexo')
ESTRATO_MUSAN = ('clase', 'subconjunto')
FLUJO_MUSAN = 1                     # segundo número del generador de MUSAN: independiente del de las personas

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

def cuotas(tabla:pd.DataFrame, porcentaje:int, rng:np.random.Generator,
           estrato:tuple = ESTRATO_PERSONA) -> pd.Series:
    '''
    Cuántas unidades de cada estrato van al conjunto que se sortea (regla de restos mayores).

    El total es round(porcentaje · N / 100). Cada estrato recibe la parte entera de su cuota y las unidades que
    faltan van a los estratos con mayor resto, sin contar los de una sola unidad; los empates se sortean.
    Todo en enteros, para que los restos iguales empaten de verdad.

    Args:
        tabla (pd.DataFrame): Unidades entre las que se sortea, una por fila, con las columnas del estrato.
        porcentaje (int): Porcentaje entero del conjunto (p. ej. 20).
        rng (np.random.Generator): Generador único del reparto.
        estrato (tuple, optional): Columnas que forman los estratos. Por defecto, (grupo_edad, sexo).

    Returns:
        pd.Series: Cuota por estrato, con índice de las columnas del estrato.
    '''
    pro = "cuotas"
    n_i = tabla.groupby(list(estrato)).size()
    N = len(tabla)
    total = (porcentaje*N+50)//100 # +50 para redondear al más cercano (5.4 -> 5, 5.6 -> 6)
    base_i = n_i*porcentaje//100
    resto_i = n_i*porcentaje%100
    faltan = int(total - base_i.sum())

    # Candidatos al +1: estratos de más de una unidad y con resto (un estrato de una unidad nunca va a prueba)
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
        debug(pro, f"{N} unidades, {porcentaje} %: total {total}, partes enteras {base_i.sum()}, faltan {faltan}")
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

def ordenar(tabla:pd.DataFrame, cuotas:pd.Series, rng:np.random.Generator,
            estrato:tuple = ESTRATO_PERSONA, unidad:str = 'hablante') -> list:
    '''
    Sortea quiénes van al conjunto: en cada estrato, baraja sus códigos (ya ordenados) y toma los primeros k.

    Args:
        tabla (pd.DataFrame): Unidades entre las que se sortea, ordenadas por la columna de la unidad.
        cuotas (pd.Series): Lo que devuelve cuotas(), con índice de las columnas del estrato.
        rng (np.random.Generator): El mismo generador que usó cuotas().
        estrato (tuple, optional): Columnas del estrato, en el mismo orden que en cuotas(). Por defecto,
            (grupo_edad, sexo).
        unidad (str, optional): Columna con el código de cada unidad. Por defecto, hablante.

    Returns:
        list: Códigos elegidos.
    '''
    pro = "ordenar"
    elegidos = []
    for clave, k in cuotas.items():
        if k == 0: continue
        clave = clave if isinstance(clave, tuple) else (clave,)       # un estrato de una sola columna
        mascara = np.logical_and.reduce([tabla[c].to_numpy() == v for c, v in zip(estrato, clave)])
        codigos = tabla.loc[mascara, unidad].to_numpy()
        seleccion = rng.permutation(codigos)[:k]
        elegidos.extend(seleccion)
    if DEBUG:
        debug(pro + ' - elegidos', elegidos)
    return elegidos

def repartir(tabla:pd.DataFrame, rng:np.random.Generator, estrato:tuple = ESTRATO_PERSONA,
             unidad:str = 'hablante') -> pd.DataFrame:
    '''
    Reparte unidades en entrenamiento, validación y prueba: primero prueba y, de lo que queda, validación.

    Es el ciclo del autor de particionador(), sacado aquí para usarlo con las dos bases. El orden de llamadas al
    generador es fijo (cuotas y sorteo de prueba, cuotas y sorteo de validación), así que la misma semilla y las
    mismas unidades dan siempre la misma tabla.

    Args:
        tabla (pd.DataFrame): Unidades, una por fila, ordenadas por la columna de la unidad.
        rng (np.random.Generator): Generador del reparto.
        estrato (tuple, optional): Columnas del estrato. Por defecto, (grupo_edad, sexo).
        unidad (str, optional): Columna con el código de cada unidad. Por defecto, hablante.

    Returns:
        pd.DataFrame: La misma tabla con la columna conjunto (entrenamiento, validacion o prueba).
    '''
    tabla = tabla.copy()
    tabla['conjunto'] = "entrenamiento"
    label = [(P_PRUEBA, 'prueba'), (P_VALIDACION, 'validacion')]
    for (porcentaje, conjunto) in label:
        tabla_m = tabla[tabla['conjunto'] == 'entrenamiento']
        cuotas_ = cuotas(tabla_m, porcentaje, rng, estrato)
        elegidos = ordenar(tabla_m, cuotas_, rng, estrato, unidad)
        tabla.loc[tabla[unidad].isin(elegidos), 'conjunto'] = conjunto
    return tabla

def particionador(datos:pd.DataFrame, semilla:int = SEED) -> pd.DataFrame:
    '''
    Reparte a las personas de la base propia: primero prueba y, de las que quedan, validación.

    Args:
        datos (pd.DataFrame): Índice (leer_indice()); basta con la base propia, las demás se ignoran.
        semilla (int, optional): Semilla del reparto. Por defecto, SEED.

    Returns:
        pd.DataFrame: hablante, sexo, grupo_edad y conjunto (entrenamiento, validacion o prueba).
    '''
    pro = 'particionador'
    tabla = personificador(datos[datos['base'] == 'propia'])   # solo se agrupa la propia, no las 284 mil filas
    rng_g = np.random.default_rng(semilla)
    tabla = repartir(tabla, rng_g)

    if DEBUG:
        debug(pro + ' - tabla', f"\n{tabla}")

    return tabla

## MUSAN
def unidades_musan(datos:pd.DataFrame) -> tuple:
    '''
    Unidades de reparto de MUSAN: cada archivo de ruido y de voz de fondo, y cada artista de la música.

    Cada artista pertenece a una sola fuente, la que tiene más pistas suyas (empate: la primera en orden
    alfabético), y todas sus pistas siguen la asignación de esa unidad; así, un artista que aparece en dos fuentes
    no queda en entrenamiento en una y en prueba en otra. Las pistas sin artista no forman unidad: van a
    entrenamiento.

    Args:
        datos (pd.DataFrame): Índice (leer_indice()); se usan solo las filas de MUSAN.

    Returns:
        tuple:
            pd.DataFrame: Unidades, una por fila (unidad, clase, subconjunto), ordenadas por unidad.
            pd.DataFrame: Archivos (id, clase, subconjunto, artista, unidad); unidad vacía en las pistas sin artista.
    '''
    pro = "unidades_musan"
    archivos = datos.loc[datos['base'] == 'musan', ['id', 'clase', 'subconjunto', 'artista']].copy()
    musica = archivos['clase'] == 'musica'
    con_artista = musica & (archivos['artista'] != '')

    # Fuente principal de cada artista: la de más pistas; sort_values estable para que el empate sea reproducible
    pistas = (archivos[con_artista].groupby(['artista', 'subconjunto']).size().rename('n').reset_index()
              .sort_values(['artista', 'n', 'subconjunto'], ascending=[True, False, True], kind='stable'))
    principal = pistas.drop_duplicates('artista').set_index('artista')['subconjunto']

    archivos['unidad'] = archivos['id']                                   # ruido y voz de fondo: el archivo
    archivos.loc[con_artista, 'unidad'] = 'artista:' + archivos.loc[con_artista, 'artista']
    archivos.loc[musica & ~con_artista, 'unidad'] = ''                     # sin artista: fuera del sorteo

    unidades = archivos.loc[archivos['unidad'] != '', ['unidad', 'clase', 'subconjunto']].drop_duplicates('unidad')
    es_artista = unidades['unidad'].str.startswith('artista:')
    unidades.loc[es_artista, 'subconjunto'] = unidades.loc[es_artista, 'unidad'].str[len('artista:'):].map(principal)
    unidades = unidades.sort_values('unidad').reset_index(drop=True)

    if DEBUG:
        compartidos = pistas.groupby('artista').size()
        debug(pro, f"{len(archivos)} archivos, {len(unidades)} unidades ({es_artista.sum()} artistas); "
                   f"{(musica & ~con_artista).sum()} pistas sin artista; artistas en varias fuentes: "
                   + ", ".join(f"{a} -> {principal[a]}" for a in compartidos[compartidos > 1].index))
    return unidades, archivos

def particionador_musan(datos:pd.DataFrame, semilla:int = SEED) -> pd.DataFrame:
    '''
    Reparte MUSAN con la misma regla que la base propia, con estratos de clase y fuente.

    Usa su propio generador, default_rng([semilla, FLUJO_MUSAN]): cambiar las personas no cambia MUSAN.

    Args:
        datos (pd.DataFrame): Índice (leer_indice()); basta con MUSAN.
        semilla (int, optional): Semilla del reparto. Por defecto, SEED.

    Returns:
        pd.DataFrame: Un archivo por fila (id, clase, subconjunto, artista, unidad, conjunto).
    '''
    pro = "particionador_musan"
    unidades, archivos = unidades_musan(datos)
    rng_m = np.random.default_rng([semilla, FLUJO_MUSAN])
    unidades = repartir(unidades, rng_m, ESTRATO_MUSAN, 'unidad')

    archivos['conjunto'] = archivos['unidad'].map(unidades.set_index('unidad')['conjunto']).fillna('entrenamiento')
    archivos = archivos.sort_values('id').reset_index(drop=True)

    if DEBUG:
        debug(pro, f"unidades: {unidades['conjunto'].value_counts().to_dict()}; "
                   f"archivos: {archivos['conjunto'].value_counts().to_dict()}")
        debug(pro + " - fracción de archivos en prueba por fuente",
              f"\n{archivos.groupby(['clase', 'subconjunto'])['conjunto'].apply(lambda c: (c == 'prueba').mean()).round(3)}")
    return archivos

def resumen_musan(archivos:pd.DataFrame) -> dict:
    '''
    Lo que se revisa del reparto de MUSAN (regla de los artistas dominantes): unidades y archivos por conjunto, y
    qué fracción de los archivos de cada fuente quedó en prueba y en validación.

    Args:
        archivos (pd.DataFrame): Lo que devuelve particionador_musan().

    Returns:
        dict: Para el JSON de la partición.
    '''
    unidades = archivos[archivos['unidad'] != ''].drop_duplicates('unidad')
    fraccion = {}
    for (clase, fuente), g in archivos.groupby(['clase', 'subconjunto']):
        fraccion[f"{clase}/{fuente}"] = {c: round(float((g['conjunto'] == c).mean()), 3) for c in ('prueba', 'validacion')}
    return {
        "unidades": {k: int(v) for k, v in unidades['conjunto'].value_counts().sort_index().items()},
        "pistas_sin_artista": int(((archivos['clase'] == 'musica') & (archivos['unidad'] == '')).sum()),
        "fraccion_por_fuente": fraccion,
    }

## GUARDAR
def rutas_particion(base:str) -> tuple:
    '''Rutas del CSV y del JSON de la partición de una base (particiones/particion_<base>.csv y .json).'''
    return CARPETA_PARTICIONES / f"particion_{base}.csv", CARPETA_PARTICIONES / f"particion_{base}.json"

def guardar_particion(tabla:pd.DataFrame, base:str = 'propia', semilla:int = SEED, sobreescribir:bool = False,
                      extra:dict = None) -> Path:
    '''
    Guarda la partición de una base en particiones/: el CSV con el código y el conjunto, y el JSON con cómo se hizo.

    No sobreescribe: lo ya repartido no se mueve (obj4 §4.5). Para rehacerla a propósito, pasar sobreescribir=True.

    Args:
        tabla (pd.DataFrame): Lo que devuelve particionador() (propia) o particionador_musan() (musan).
        base (str, optional): 'propia' (una fila por persona, por hablante) o 'musan' (una fila por archivo, por id).
            Por defecto, 'propia'.
        semilla (int, optional): La semilla con que se hizo, para el JSON. Por defecto, SEED.
        sobreescribir (bool, optional): Reemplazar una partición que ya existe. Por defecto, False.
        extra (dict, optional): Más campos para el JSON (p. ej. resumen_musan()).

    Returns:
        Path: Ruta del CSV.

    Raises:
        FileExistsError: Si ya hay una partición y no se pidió sobreescribir.
    '''
    pro = "guardar_particion"
    archivo_csv, archivo_json = rutas_particion(base)
    if archivo_csv.exists() and not sobreescribir:
        raise FileExistsError(f"{pro}: ya existe {archivo_csv.name}; lo ya repartido no se mueve. "
                              "Para rehacerla a propósito, sobreescribir=True.")
    CARPETA_PARTICIONES.mkdir(parents=True, exist_ok=True)

    codigo = COLUMNA_CODIGO[base]
    salida = tabla[[codigo, 'conjunto']].sort_values(codigo)
    salida.to_csv(archivo_csv, index=False, encoding="utf-8", lineterminator="\n")  # \n: diffs limpios en git

    parametros = {
        "fecha": datetime.datetime.now().isoformat(timespec="seconds"),
        "semilla": int(semilla),
        "p_prueba": P_PRUEBA,
        "p_validacion": P_VALIDACION,
        "regla": REGLA[base],
        CONTEO[base]: {k: int(v) for k, v in salida['conjunto'].value_counts().sort_index().items()},
        **(extra or {}),
    }
    with open(archivo_json, "w", encoding="utf-8", newline="\n") as f:
        json.dump(parametros, f, ensure_ascii=False, indent=2)

    leida = pd.read_csv(archivo_csv, dtype=str, keep_default_na=False)   # comprobación: lo escrito se lee igual
    if not leida.equals(salida.reset_index(drop=True).astype(str)):
        raise RuntimeError(f"{pro}: {archivo_csv.name} no se leyó igual a como se escribió")

    if DEBUG:
        debug(pro, f"{archivo_csv} ({parametros[CONTEO[base]]}, semilla {semilla})")
    return archivo_csv

## CONJUNTO DE CADA FILA DEL ÍNDICE
OFICIAL = {'train': 'entrenamiento', 'dev': 'validacion', 'test': 'prueba'}   # LibriSpeech y MLS (2026-12-29)

def leer_particion(base:str) -> pd.Series:
    '''
    Partición guardada de una base (no vuelve a sortear).

    Args:
        base (str): 'propia' o 'musan'.

    Returns:
        pd.Series: Conjunto de cada código (hablante en la propia, id en MUSAN).

    Raises:
        FileNotFoundError: Si la base todavía no tiene partición guardada.
    '''
    archivo_csv, _ = rutas_particion(base)
    if not archivo_csv.exists():
        raise FileNotFoundError(f"No existe {archivo_csv.name}: corre particion.py")
    return pd.read_csv(archivo_csv, dtype=str, keep_default_na=False).set_index(COLUMNA_CODIGO[base])['conjunto']

def asignar_conjuntos(datos:pd.DataFrame) -> pd.DataFrame:
    '''
    Conjunto (entrenamiento, validacion o prueba) de cada fila del índice, de cualquier base.

        - Propia: el de su persona en particion_propia.csv; las grabaciones ruido_lugar (sin hablante), entrenamiento.
        - MUSAN: el de su archivo en particion_musan.csv.
        - LibriSpeech y MLS: su partición oficial (train, dev y test -> entrenamiento, validacion y prueba).
        - CIEMPIESS: entrenamiento, sin las 700 copias de su test que están en la carpeta train (repetido = 1),
          para no contarlas dos veces.

    Lee las particiones guardadas: el entrenamiento siempre usa la partición versionada.

    Args:
        datos (pd.DataFrame): Índice (leer_indice()), de las bases que se quieran.

    Returns:
        pd.DataFrame: Copia del índice, sin las copias repetidas de CIEMPIESS, con la columna conjunto.

    Raises:
        ValueError: Si alguna fila se queda sin conjunto (p. ej. una persona de una sesión nueva que todavía no se
            reparte, o un archivo que no está en la partición guardada).
    '''
    pro = "asignar_conjuntos"
    if 'repetido' in datos:                     # la columna solo existe si se leyó CIEMPIESS
        datos = datos[~((datos['base'] == 'ciempiess') & (datos['repetido'] == 1))]
    datos = datos.copy()
    base = datos['base']
    conjunto = pd.Series(np.nan, index=datos.index, dtype=object)

    oficial = base.isin(['librispeech', 'mls_es'])
    conjunto[oficial] = datos.loc[oficial, 'particion'].map(OFICIAL)
    conjunto[base == 'ciempiess'] = 'entrenamiento'

    propia = base == 'propia'
    if propia.any():
        conjunto[propia] = datos.loc[propia, 'hablante'].map(leer_particion('propia'))
        conjunto[propia & (datos['hablante'] == '')] = 'entrenamiento'          # ruido_lugar (2026-12-29)
    musan = base == 'musan'
    if musan.any():
        conjunto[musan] = datos.loc[musan, 'id'].map(leer_particion('musan'))

    faltan = conjunto.isna()
    if faltan.any():
        sin = datos[faltan]
        detalle = "; ".join(f"{b}: {len(g)} filas" + (f" (personas {sorted(g['hablante'].unique())})"
                                                       if b == 'propia' else "")
                            for b, g in sin.groupby('base'))
        raise ValueError(f"{pro}: filas sin conjunto ({detalle}). Si son personas o archivos nuevos, "
                         "hay que repartirlos primero (particion.py)")
    datos['conjunto'] = conjunto

    if DEBUG:
        tabla = datos.groupby(['base', 'conjunto']).agg(filas=('id', 'size'), horas=('duracion_s', 'sum'))
        tabla['horas'] = (tabla['horas'] / 3600).round(2)
        debug(pro, f"\n{tabla.unstack('conjunto')}")
    return datos

## MAIN
if __name__ == "__main__":
    import os
    os.system('cls')
    DEBUG = False
    datos = leer_indice(['propia', 'musan'])    # la partición solo necesita estas dos bases (no las 284 mil filas)

    tabla = particionador(datos)
    print(tabla['conjunto'].value_counts())
    try:
        guardar_particion(tabla, 'propia')
    except FileExistsError as e:
        print(e)

    musan = particionador_musan(datos)
    print(musan['conjunto'].value_counts())
    try:
        guardar_particion(musan, 'musan', extra=resumen_musan(musan))
    except FileExistsError as e:
        print(e)

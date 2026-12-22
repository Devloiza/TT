'''
Avance de la base de datos de voz (Obj. 3), y funciones de lectura que reutiliza el clasificador (Obj. 4).

Lee sesion.json, frases.csv y la duración de audio.wav de cada sesión en BD_VOZ (disco externo ADR_DD o Descargas; sin las P00
ni las carpetas de ruido) y dibuja tres figuras en SALIDAS/base_de_datos/: histograma de edad por sexo,
participantes por grupo de edad y sexo, y duración de tramo por tipo de habla y estilo.

La lectura es del autor; las gráficas y la corrección de la lectura de tiempos, de Claude a petición del autor.
'''
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
from pathlib import Path
import os
import json
import soundfile as sf
import sys

## CONFIGURACIONES INICIALES
DBG = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Avances"))   # para rutas_datos
import rutas_datos  # noqa: E402
CARPETA_AUDIOS = rutas_datos.BD_VOZ            # disco externo ADR_DD, o Descargas si no está conectado
CARPETA_SALIDAS = Path(__file__).resolve().parents[2] / "SALIDAS" / "base_de_datos"

## ESTILO DE LAS GRÁFICAS
SEXOS = {                      # código en sesion.json: (nombre en la leyenda, color)
    'h': ('Hombres', '#1f77b4'),
    'm': ('Mujeres', '#e377c2'),
}
# Mismos grupos que GRUPOS de presentador_frases.py, de menor a mayor edad
ORDEN_GRUPOS = ['niño', 'adolescente', 'adulto joven', 'adulto', 'adulto mayor']
ANCHO_EDAD = 5                 # años por barra del histograma de edad

# Tiempos: tipo en frases.csv -> (barra en la figura, grupo). Los tipos que no están aquí (conductor, leer_pregunta,
# leer_secuencia) caen en RESTO, que se calcula como el audio total menos estos tramos.
CATEGORIAS = {
    'frase': ('Frases Sharvard', 'Leída'),
    'calibracion': ('Calibración', 'Leída'),
    'lectura': ('Lectura continua', 'Leída'),
    'secuencia': ('Secuencias', 'Leída'),
    'imagen': ('Imágenes', 'Espontánea'),
    'pregunta': ('Preguntas', 'Espontánea'),
    'pregunta_conductor': ('Preguntas', 'Espontánea'),  # niños: el conductor dice la pregunta y el niño contesta
    'silencio_referencia': ('Silencio de referencia', 'Sin voz'),
}
RESTO = 'Resto de la sesión'
ESTILOS = {                    # estilo en frases.csv: (nombre en la leyenda, color)
    'normal': ('Voz normal', '#2a9d8f'),
    'fuerte': ('Voz fuerte', '#e9a23b'),
    'sin estilo': (None, '#9e9e9e'),
}
COLOR_SIN_VOZ = {'Silencio de referencia': '#7f7f7f', RESTO: '#c7c7c7'}

## FUNCIONES AUXILIARES

def debug(procedencia:str, texto_debug:str):
    '''
    Función para devolver DEBUG de las cosas con el formato específico.

    Args:
        procedencia (str): Nombre de la función que imprime.
        texto_debug (str): Texto para sacar por terminal (cualquier objeto se convierte a texto).
    '''
    print(f'[DBG: {procedencia}] {texto_debug}')

def encontrar_muestras():
    '''
    Carpetas de sesión válidas: las que tienen un .json, sin las de prueba (P00) ni las de ruido.

    Returns:
        list: Nombres de las carpetas (p. ej. "P28_20261210_150325"), no rutas completas; con rutinador
            se arma la ruta de cada archivo.
    '''
    pro = "encontrar_muestras"

    archivos = list(CARPETA_AUDIOS.glob('**/*.json'))
    archivos = [a.parent.name for a in archivos if "P00" not in str(a) and "ruido" not in str(a)]

    if DBG: 
        debug(pro, f"Primero y último: {archivos[0]} y {archivos[-1]}")
        debug(pro, len(archivos))

    return archivos

def rutinador(carpeta:str, archivo:str):
    '''
    Ruta completa del archivo en la carpeta.

    Args:
        carpeta (str): Carpeta del participante.
        archivo (str): Nombre del archivo de interés.

    Returns:
        Path: Ruta completa del archivo específico del participante.
    '''
    return CARPETA_AUDIOS / f'{carpeta}' / f'{archivo}'

def stats_json(muestras:list):
    '''
    Edad, grupo de edad y sexo de cada participante, de su sesion.json, y sus dos figuras
    (participantes_edad.png y participantes_grupo_edad.png).

    Args:
        muestras (list): Nombres de las carpetas de sesión.
    '''
    pro = "stats_json"

    conteos = {
        'edad': [],
        'grupo_edad': [],
        'sexo': [],
    }

    for m in muestras:
        ruta = rutinador(m, 'sesion.json')
        with open(ruta, encoding='utf-8') as f:
            datos = json.load(f)

        for k in conteos:
            conteos[k].append(datos[k])

    if DBG:
        debug(pro, datos)
        debug(pro, conteos)

    df = pd.DataFrame(conteos)
    graficar_edad(df)
    graficar_grupos(df)

def stats_csv(muestras:list):
    '''
    Duración de tramo (sin revisar) por tipo de habla y estilo, a partir de frases.csv y de la duración de cada audio.

    Args:
        muestras (list): Nombres de las carpetas de sesión.
    '''
    pro = "stats_csv"

    totales = {}   # sesión: duración total del audio, en s
    tramos = []    # un DataFrame de frases.csv por sesión

    for m in muestras:
        totales[m] = sf.info(rutinador(m, 'audio.wav')).duration  # solo el encabezado, sin cargar el audio
        df = pd.read_csv(rutinador(m, 'frases.csv'))
        df['sesion'] = m
        tramos.append(df)

    tramos = pd.concat(tramos, ignore_index=True)
    tramos = tramos[tramos['repetida'] == 0]                       # las tomas repetidas no cuentan
    tramos['duracion'] = tramos['fin_s'] - tramos['inicio_s']
    totales = pd.Series(totales)

    if DBG:
        debug(pro, f'{totales.sum() / 3600:.2f} h de audio en {len(totales)} sesiones')
        debug(pro, tramos.groupby(['tipo', 'estilo'], dropna=False)['duracion'].sum().div(60).round(1))

    graficar_tiempos(tramos, totales)

def leer_tramos(carpeta:str, tramos:pd.DataFrame):
    '''
    Lee del audio de una sesión los tramos indicados. No hace falta para las estadísticas de duración;
    queda para la revisión de audio y el clasificador.

    Args:
        carpeta (str): Carpeta de la sesión.
        tramos (pd.DataFrame): Filas de frases.csv de esa sesión, con inicio_s y fin_s.

    Returns:
        list: Un arreglo de numpy (float64, mono) por tramo, a la frecuencia del archivo (48 kHz), sin
            remuestrear. El tiempo 0 de cada arreglo es su inicio_s en la sesión.
    '''
    audios = []
    with sf.SoundFile(rutinador(carpeta, 'audio.wav')) as f:
        fs = f.samplerate
        for ini, fin in zip(tramos['inicio_s'], tramos['fin_s']):  # un par (inicio, fin) por tramo
            f.seek(round(ini * fs))
            audios.append(f.read(round(fin * fs) - round(ini * fs)))
    return audios

## GRÁFICAS

def _limpiar_eje(ax):
    '''Deja solo lo necesario: ejes izquierdo e inferior, cuadrícula horizontal tenue y conteos enteros.'''
    ax.spines[['top', 'right']].set_visible(False)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.grid(axis='y', color='0.9')
    ax.set_axisbelow(True)

def _etiquetar(ax, barras, centro=False):
    '''Pone el conteo sobre cada barra (o dentro, si están apiladas), salvo en las vacías.'''
    for b in barras:
        alturas = [r.get_height() for r in b]  # en barras apiladas, la altura es la del segmento
        ax.bar_label(b, labels=[f'{v:.0f}' if v else '' for v in alturas], fontsize=8,
                     label_type='center' if centro else 'edge', padding=0 if centro else 1)

def _leyenda_y_guardar(fig, ax, barras, df:pd.DataFrame, archivo:str):
    '''Leyenda con el conteo por sexo (así se ve el balance en cada figura) y guardado en SALIDAS.'''
    nombres = [f'{SEXOS[s][0]} (n = {(df["sexo"] == s).sum()})' for s in SEXOS]
    ax.legend(barras, nombres, frameon=False)
    _limpiar_eje(ax)
    CARPETA_SALIDAS.mkdir(parents=True, exist_ok=True)
    fig.savefig(CARPETA_SALIDAS / archivo, dpi=200)

def graficar_edad(df:pd.DataFrame):
    '''
    Histograma de edad, apilado por sexo para que cada barra ocupe su intervalo completo.

    Args:
        df (pd.DataFrame): Una fila por sesión, con las columnas edad y sexo.
    '''
    fig, ax = plt.subplots(figsize=(7, 4.5), constrained_layout=True)
    inicio = ANCHO_EDAD * (df['edad'].min() // ANCHO_EDAD)  # mismos intervalos para los dos sexos
    intervalos = np.arange(inicio, df['edad'].max() + ANCHO_EDAD + 1, ANCHO_EDAD)
    _, _, barras = ax.hist([df.loc[df['sexo'] == s, 'edad'] for s in SEXOS], bins=intervalos, stacked=True,
                           color=[c for _, c in SEXOS.values()], edgecolor='white', linewidth=1)
    _etiquetar(ax, barras, centro=True)
    ax.set_xticks(intervalos)
    ax.set(xlabel='Edad (años)', ylabel='Participantes')
    _leyenda_y_guardar(fig, ax, barras, df, 'participantes_edad.png')

def graficar_grupos(df:pd.DataFrame):
    '''
    Participantes por grupo de edad, con barras de cada sexo lado a lado. Todos los grupos en orden fijo,
    aunque estén vacíos.

    Args:
        df (pd.DataFrame): Una fila por sesión, con las columnas grupo_edad y sexo.
    '''
    fig, ax = plt.subplots(figsize=(7, 4.5), constrained_layout=True)
    tabla = pd.crosstab(df['grupo_edad'], df['sexo']).reindex(index=ORDEN_GRUPOS, columns=list(SEXOS), fill_value=0)
    x = np.arange(len(ORDEN_GRUPOS))
    ancho = 0.4
    barras = [ax.bar(x + (i - 0.5) * ancho, tabla[s], ancho, color=SEXOS[s][1], edgecolor='white', linewidth=1)
              for i, s in enumerate(SEXOS)]
    _etiquetar(ax, barras)
    ax.set_xticks(x, [g.capitalize() for g in ORDEN_GRUPOS])
    ax.set(xlabel='Grupo de edad', ylabel='Participantes')
    _leyenda_y_guardar(fig, ax, barras, df, 'participantes_grupo_edad.png')


def graficar_tiempos(tramos:pd.DataFrame, totales:pd.Series):
    '''
    Duración de tramo por tipo de habla, apilada por estilo, más el silencio de referencia y el resto de la sesión,
    de modo que las barras sumen la duración total del audio.

    Args:
        tramos (pd.DataFrame): Filas de frases.csv de todas las sesiones, con las columnas tipo, estilo y duracion.
        totales (pd.Series): Duración total del audio de cada sesión, en s.
    '''
    voz = tramos[tramos['tipo'].isin(CATEGORIAS)].copy()
    voz['categoria'] = voz['tipo'].map(lambda t: CATEGORIAS[t][0])
    voz['estilo'] = voz['estilo'].fillna('sin estilo')

    tabla = voz.groupby(['categoria', 'estilo'])['duracion'].sum().unstack(fill_value=0) / 60  # minutos
    tabla.loc[RESTO, 'sin estilo'] = totales.sum() / 60 - tabla.values.sum()  # lo que no es un tramo de arriba
    orden = list(dict.fromkeys(c for c, _ in CATEGORIAS.values())) + [RESTO]
    tabla = tabla.reindex(index=orden, columns=list(ESTILOS), fill_value=0).fillna(0)

    fig, ax = plt.subplots(figsize=(8, 4.8), constrained_layout=True)
    y = np.arange(len(orden))
    izquierda = np.zeros(len(orden))
    for estilo, (nombre, color) in ESTILOS.items():
        ancho = tabla[estilo].values
        colores = [COLOR_SIN_VOZ.get(c, color) for c in orden]  # sin voz: gris, aunque no tengan estilo
        ax.barh(y, ancho, left=izquierda, color=colores, edgecolor='white', linewidth=1,
                label=nombre if estilo != 'sin estilo' else None)
        izquierda += ancho

    total_min = totales.sum() / 60
    for yi, valor in zip(y, izquierda):  # total y porcentaje del audio al final de cada barra
        ax.text(valor + total_min * 0.01, yi, f'{valor:.0f} min ({valor / total_min:.0%})', va='center', fontsize=8)

    # Grupos de tramos: línea entre grupos y nombre a la derecha
    grupos = [dict(CATEGORIAS.values()).get(c, 'Sin voz') for c in orden]
    for i in range(len(orden) - 1):
        if grupos[i] != grupos[i + 1]:
            ax.axhline(i + 0.5, color='0.8', linewidth=1)
    for grupo in dict.fromkeys(grupos):  # nombre arriba a la derecha de cada grupo
        ax.text(1.0, grupos.index(grupo) - 0.45, grupo, transform=ax.get_yaxis_transform(),
                ha='right', va='top', fontsize=9, color='0.4', style='italic')

    ax.set_yticks(y, orden)
    ax.invert_yaxis()
    ax.set_xlim(0, izquierda.max() * 1.18)
    ax.set_xlabel(f'Duración de tramo, sin revisar (min). Audio total: {total_min / 60:.1f} h en {len(totales)} sesiones')
    ax.spines[['top', 'right']].set_visible(False)
    ax.grid(axis='x', color='0.9')
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc='lower right', bbox_to_anchor=(1, 1), ncols=2)  # arriba, fuera de las barras

    CARPETA_SALIDAS.mkdir(parents=True, exist_ok=True)
    fig.savefig(CARPETA_SALIDAS / 'tiempos_por_tipo.png', dpi=200)


## MAIN
if __name__ == '__main__':
    os.system('cls')
    muestras = encontrar_muestras()  # una sola búsqueda para las dos estadísticas
    stats_json(muestras)
    stats_csv(muestras)
    plt.show()

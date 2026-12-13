import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
from pathlib import Path
import os
import json
os.system('cls')

## CONFIGURACIONES INICIALES
DBG = True
CARPETA_AUDIOS = Path.home() / "Downloads" / "BD_VOZ"
CARPETA_SALIDAS = Path(__file__).resolve().parents[2] / "SALIDAS" / "base_de_datos"

## ESTILO DE LAS GRÁFICAS
SEXOS = {                      # código en sesion.json: (nombre en la leyenda, color)
    'h': ('Hombres', '#1f77b4'),
    'm': ('Mujeres', '#e377c2'),
}
# Mismos grupos que GRUPOS de presentador_frases.py, de menor a mayor edad
ORDEN_GRUPOS = ['niño', 'adolescente', 'adulto joven', 'adulto', 'adulto mayor']
ANCHO_EDAD = 5                 # años por barra del histograma de edad

## FUNCIONES AUXILIARES

def debug(procedencia:str, texto_debug:str):
    '''
    Función para devolver DEBUG de las cosas con el formato específico.

    Args:
        texto_debug (str): Texto para sacar por terminal.
    '''
    print(f'[DBG: {procedencia}] {texto_debug}')

def encontrar_muestras():
    '''
    Función para devolver las rutas de los .json para sacar la estadística.

    Returns:
        list: Lista de rutas para las sesion.json
    '''
    pro = "encontrar_muestras"

    archivos = list(CARPETA_AUDIOS.glob('**/*.json'))
    archivos = [a.parent.name for a in archivos if "P00" not in str(a) and "ruido" not in str(a)]

    if DBG: 
        debug(pro, f"Primero y último: {archivos[0]} y {archivos[-1]}")
        debug(pro, len(archivos))

    return archivos

def rutinador(carpeta:str, archivo:str):
    return CARPETA_AUDIOS / f'{carpeta}' / f'{archivo}'

def stats_json():
    muestras = encontrar_muestras()
    pro = "leer_json"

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
    plt.show()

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

def stats_csv():
    muestras = encontrar_muestras()


## MAIN
if __name__ == '__main__':
    stats_json()

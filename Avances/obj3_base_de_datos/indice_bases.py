'''
Índice de las bases de voz y ruido: un CSV por base con cada archivo (o tramo) ya clasificado.

Se corre a mano cuando se agrega o cambia una base (o después de grabar sesiones, para la base propia):
    python Avances/obj3_base_de_datos/indice_bases.py                       # todas las bases
    python Avances/obj3_base_de_datos/indice_bases.py --base mls_es propia  # solo esas
    python Avances/obj3_base_de_datos/indice_bases.py --base musan --releer # vuelve a leer todos los encabezados

Para qué sirve: leer las bases una sola vez. Cada base trae su propia estructura de carpetas y sus propios
archivos de metadatos; aquí se recorren y se guarda, por archivo, una fila con columnas comunes. Después, el
clasificador lee el CSV y filtra (por clase, partición, sexo, duración...) sin volver a recorrer el disco.

Dónde: los índices van en Datos/indices/<base>.csv, junto a los datos (Avances/rutas_datos.py), y se sincronizan
con el disco externo. Las rutas del CSV son relativas a Datos/ (rutas_datos.DATOS), así que valen igual en C:
y en el disco. Si el disco tiene índices más nuevos o que faltan en C: (p. ej. regenerados en otra máquina), el programa se
detiene: hay que sincronizar antes.

Columnas comunes a todas las bases:
    id              código corto y estable: prefijo de la base + número (LS000001, MLS000001, CMP00001, MU0001,
                    BV00001). Al regenerar, cada archivo conserva su id; los nuevos reciben el siguiente número,
                    y un número nunca se reutiliza (contadores.json, junto a los índices)
    nombre_original nombre del archivo en la base, sin extensión (en la base propia, la carpeta de la sesión)
    base            librispeech, mls_es, ciempiess, musan o propia
    particion       train, dev o test, la que trae la base; vacía si no trae (MUSAN, propia)
    subconjunto     la división más fina que da la base (p. ej. dev-clean, 01ALX_TRAIN, free-sound)
    clase           voz, voz_fondo (voz que no es la del hablante objetivo), ruido o musica; en la base propia,
                    también descartar (propuesta de cortes.py o decisión al validar)
    estilo          leida, espontanea o radio; vacío si no aplica o la base no lo dice
    idioma          en, es, o el que diga la base (MUSAN speech)
    hablante        código del hablante en la base; vacío si la base no lo trae (CIEMPIESS). En la propia, el de
                    la carpeta de la sesión; si sesion.json dice otro, se avisa y gana la carpeta
    sexo            h o m (hombre o mujer, como en sesion.json); vacío si la base no lo dice
    ruta            ruta relativa a Datos/, con /
    duracion_s      duración del archivo (en la base propia, del pedazo)
    fs, canales, bits, formato    del encabezado del archivo
    tamano_bytes    tamaño del archivo; al regenerar, si no cambió, se reusa lo leído en vez de releer el encabezado
    error           vacío si el archivo se leyó bien; si no, el motivo (el archivo se queda en el índice)

Columnas propias de algunas bases:
    musan       con_voz (1 si la música tiene voz), fondo (1 si free-sound lo anota como ruido de fondo, 0 si no),
                artista (intérprete de la música, cuarto campo de ANNOTATIONS; vacío si la pista no está anotada)
    ciempiess   textgrid (alineación por palabra, si existe), repetido (1 en la copia de train de un archivo que
                también está en test/ciempiess: es la misma grabación; las listas oficiales la ponen en test)
    propia      una fila por pedazo de revisiones/<sesión>/cortes.csv (cortes.py; desde el 2026-12-23) y una por
                grabación ruido_*: pieza, tipo, esfuerzo (estilo de frases.csv: normal o fuerte), lista, frase,
                inicio_s, fin_s, validado (1 si el autor ya validó la clase), contaminado, revisar, nota,
                marcada, interrumpida, repetida (del tramo de frases.csv), edad y grupo_edad. La clase es la
                validada o, si aún no la hay, la propuesta por cortes.py. Sin las P00 ni las sesiones de prueba;
                una sesión sin cortes.csv se avisa y no entra.

Herramienta auxiliar hecha por Claude con la especificación del autor (2026-12-22).
'''
import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rutas_datos

DATOS = rutas_datos.DATOS
PUBLICAS = rutas_datos.PUBLICAS
INDICES = rutas_datos.INDICES
ARCHIVO_CONTADORES = INDICES / "contadores.json"
HILOS = 4                      # en el disco mecánico, más hilos no aceleraban la lectura de encabezados

COMUNES = ["id", "nombre_original", "base", "particion", "subconjunto", "clase", "estilo", "idioma", "hablante",
           "sexo", "ruta", "duracion_s", "fs", "canales", "bits", "formato", "tamano_bytes", "error"]
TECNICAS = ["duracion_s", "fs", "canales", "bits", "formato"]
BITS = {"PCM_U8": 8, "PCM_S8": 8, "PCM_16": 16, "PCM_24": 24, "PCM_32": 32, "FLOAT": 32, "DOUBLE": 64}
SEXO = {"m": "h", "f": "m"}    # male/female de las bases en inglés -> hombre/mujer
ARTISTA_CORREGIDO = {"Kevin_MacLoad": "Kevin_MacLeod"}   # errata de hd-classical (decisión del autor, 2026-12-29)

# Base propia: estilo de cada tipo de tramo de frases.csv, como en estadisticas_audios.py (los demás, vacío)
ESTILO_PROPIA = {"calibracion": "leida", "frase": "leida", "lectura": "leida", "secuencia": "leida",
                 "imagen": "espontanea", "pregunta": "espontanea", "pregunta_conductor": "espontanea",
                 "conductor": "espontanea"}
# Clase de cortes.csv -> clase del índice
CLASE_PROPIA = {"voz_participante": "voz", "voz_otra": "voz_fondo", "ruido": "ruido", "descartar": "descartar"}
REVISIONES = Path(__file__).resolve().parent / "revisiones"


def _rel(p:Path) -> str:
    return p.relative_to(DATOS).as_posix()


## UNA FUNCIÓN POR BASE: recorre sus carpetas y metadatos, y devuelve una fila (dict) por archivo, sin lo técnico

def _sexos_librispeech(archivo:Path) -> dict:
    sexos = {}
    for linea in archivo.read_text(encoding="utf-8").splitlines():
        if linea.startswith(";") or "|" not in linea:
            continue
        campos = [c.strip() for c in linea.split("|")]
        sexos[campos[0]] = SEXO.get(campos[1].lower(), "")
    return sexos


def filas_librispeech() -> list:
    '''publicas/librispeech/<parte>/LibriSpeech/<parte>/<hablante>/<capítulo>/*.flac; sexo de SPEAKERS.TXT.'''
    filas = []
    for parte in sorted(p for p in (PUBLICAS / "librispeech").iterdir() if p.is_dir()):
        sexos = _sexos_librispeech(parte / "LibriSpeech" / "SPEAKERS.TXT")
        particion = parte.name.split("-")[0]                     # dev-clean -> dev, train-clean-100 -> train
        for a in sorted((parte / "LibriSpeech" / parte.name).rglob("*.flac")):
            hablante = a.parent.parent.name
            filas.append(dict(nombre_original=a.stem, particion=particion, subconjunto=parte.name, clase="voz",
                              estilo="leida", idioma="en", hablante=hablante, sexo=sexos.get(hablante, ""),
                              ruta=_rel(a)))
    return filas


def filas_mls_es() -> list:
    '''publicas/mls_spanish/mls_spanish/<partición>/audio/<hablante>/<libro>/*.flac; sexo de metainfo.txt.'''
    raiz = PUBLICAS / "mls_spanish" / "mls_spanish"
    sexos = {}
    for linea in (raiz / "metainfo.txt").read_text(encoding="utf-8").splitlines()[1:]:
        campos = [c.strip() for c in linea.split("|")]
        if len(campos) > 1:
            sexos.setdefault(campos[0], SEXO.get(campos[1].lower(), ""))
    filas = []
    for particion in ("train", "dev", "test"):
        for a in sorted((raiz / particion / "audio").rglob("*.flac")):
            hablante = a.parent.parent.name
            filas.append(dict(nombre_original=a.stem, particion=particion, subconjunto=a.parent.name, clase="voz",
                              estilo="leida", idioma="es", hablante=hablante, sexo=sexos.get(hablante, ""),
                              ruta=_rel(a)))
    return filas


def filas_ciempiess() -> list:
    '''
    publicas/ciempiess_LDC2015S07/ciempiess/data/{train,test}. La partición sale de las listas oficiales
    (transcriptions/CIEMPIESS_{train,test}.fileids): la carpeta train tiene los 16 717 archivos «primitivos», y 700
    de ellos se repiten en test/ciempiess; esas copias de train van con particion = test y repetido = 1.
    El sexo viene en el nombre (0001M_01ALX_20AGO12) solo en los primitivos; read es un solo hombre (docs/README.txt).
    ALX, ANG y MAB son quienes extrajeron los audios, no hablantes: CIEMPIESS no trae código de hablante.
    '''
    raiz = PUBLICAS / "ciempiess_LDC2015S07" / "ciempiess" / "data"
    listas = raiz / "transcriptions"
    en_test = {Path(l).name for l in (listas / "CIEMPIESS_test.fileids").read_text().split()}
    textgrids = {p.stem: _rel(p) for p in (raiz / "textgrids").rglob("*.TextGrid")}
    estilos = {"ciempiess": "radio", "description": "espontanea", "fm": "radio", "read": "leida"}
    filas = []
    for a in sorted((raiz / "train").rglob("*.wav")) + sorted((raiz / "test").rglob("*.wav")):
        en_train_carpeta = a.relative_to(raiz).parts[0] == "train"
        m = re.match(r"\d{4}([MF])_", a.stem)
        sexo = SEXO[m.group(1).lower()] if m else ("h" if a.parent.name == "read" else "")
        repetido = int(en_train_carpeta and a.stem in en_test)
        filas.append(dict(nombre_original=a.stem, particion="test" if (repetido or not en_train_carpeta) else "train",
                          subconjunto=a.parent.name, clase="voz",
                          estilo="radio" if en_train_carpeta else estilos.get(a.parent.name, ""),
                          idioma="es", hablante="", sexo=sexo, ruta=_rel(a),
                          textgrid=textgrids.get(a.stem, ""), repetido=repetido))
    return filas


def _anotaciones_musan(archivo:Path) -> list:
    if not archivo.exists():
        return []
    return [l.split() for l in archivo.read_text(encoding="utf-8").splitlines() if l.strip()]


def filas_musan() -> list:
    '''
    publicas/musan/musan/<tipo>/<fuente>/*.wav. noise -> ruido, music -> musica, speech -> voz_fondo.
    ANNOTATIONS: music (nombre, géneros, Y/N con voz, ...), speech/librivox (nombre, sexo, idioma) y
    noise/free-sound (lista de «Background noises»). us-gov y sound-bible no traen anotaciones.
    '''
    raiz = PUBLICAS / "musan" / "musan"
    clases = {"noise": "ruido", "music": "musica", "speech": "voz_fondo"}
    filas = []
    for tipo, clase in clases.items():
        for fuente in sorted(p for p in (raiz / tipo).iterdir() if p.is_dir()):
            anot = _anotaciones_musan(fuente / "ANNOTATIONS")
            if tipo == "music":
                extra = {c[0]: {"con_voz": int(c[2] == "Y"),
                                "artista": ARTISTA_CORREGIDO.get(c[3], c[3]) if len(c) > 3 else ""}
                         for c in anot if len(c) > 2}
            elif tipo == "speech":
                extra = {c[0]: {"sexo": SEXO.get(c[1].lower(), ""), "idioma": c[2] if len(c) > 2 else ""}
                         for c in anot if len(c) > 1}
            elif anot:                                           # free-sound: los listados son de fondo
                de_fondo = {c[0] for c in anot if c[0].startswith("noise-")}
                extra = {a.stem: {"fondo": int(a.stem in de_fondo)} for a in fuente.glob("*.wav")}
            else:
                extra = {}
            for a in sorted(fuente.glob("*.wav")):
                fila = dict(nombre_original=a.stem, particion="", subconjunto=fuente.name, clase=clase, estilo="",
                            idioma="en" if fuente.name == "us-gov" else "", hablante="", sexo="", ruta=_rel(a),
                            con_voz="", fondo="", artista="")
                fila.update(extra.get(a.stem, {}))
                filas.append(fila)
    return filas


def filas_propia() -> list:
    '''Datos/BD_VOZ: una fila por pedazo de revisiones/<sesión>/cortes.csv y una por grabación ruido_*/audio.wav.'''
    filas = []
    for ses in sorted(p for p in rutas_datos.BD_VOZ.iterdir() if p.is_dir()):
        wav = ses / "audio.wav"
        if ses.name.startswith("ruido_") and wav.exists():
            filas.append(dict(nombre_original=ses.name, particion="", subconjunto="ruido_lugar", clase="ruido",
                              estilo="", idioma="", hablante="", sexo="", ruta=_rel(wav), tipo="ruido_lugar"))
            continue
        if not re.match(r"P\d+_", ses.name) or ses.name.startswith("P00_") or not wav.exists():
            continue
        info = json.loads((ses / "sesion.json").read_text(encoding="utf-8"))
        if info.get("prueba"):
            continue
        codigo = ses.name.split("_")[0]                  # la carpeta manda: es la que coincide con asignaciones.csv
        if info.get("codigo") != codigo:
            print(f"  AVISO: {ses.name}/sesion.json dice codigo={info.get('codigo')!r}; se usa {codigo}, el de la carpeta")
        archivo_cortes = REVISIONES / ses.name / "cortes.csv"
        if not archivo_cortes.exists():
            print(f"  AVISO: {ses.name} no tiene cortes.csv (corre cortes.py); no entra al índice")
            continue
        tramos = pd.read_csv(ses / "frases.csv", encoding="utf-8", dtype={"lista": str, "frase": str})
        cortes = pd.read_csv(archivo_cortes, dtype={"pieza": str, "clase": str, "nota": str}, keep_default_na=False)
        for c in cortes.itertuples(index=False):
            t = tramos.loc[c.fila_frases]
            validada = c.clase != ""
            filas.append(dict(nombre_original=ses.name, particion="", subconjunto=info.get("tipo_sesion", ""),
                              clase=CLASE_PROPIA.get(c.clase if validada else c.clase_propuesta, ""),
                              estilo=ESTILO_PROPIA.get(c.tipo, ""), idioma="es", hablante=codigo,
                              sexo=info.get("sexo", ""), ruta=_rel(wav), pieza=c.pieza, tipo=c.tipo,
                              esfuerzo=c.estilo, lista="" if pd.isna(t.lista) else t.lista,
                              frase="" if pd.isna(t.frase) else t.frase, inicio_s=c.inicio_s, fin_s=c.fin_s,
                              validado=int(validada), contaminado=c.contaminado, revisar=c.revisar, nota=c.nota,
                              marcada=t.marcada, interrumpida=t.interrumpida, repetida=t.repetida,
                              edad=info.get("edad", ""), grupo_edad=info.get("grupo_edad", "")))
    return filas


# base -> (función, prefijo del id, cifras del número, columnas propias)
BASES = {
    "librispeech": (filas_librispeech, "LS", 6, []),
    "mls_es": (filas_mls_es, "MLS", 6, []),
    "ciempiess": (filas_ciempiess, "CMP", 5, ["textgrid", "repetido"]),
    "musan": (filas_musan, "MU", 4, ["con_voz", "fondo", "artista"]),
    "propia": (filas_propia, "BV", 5, ["pieza", "tipo", "esfuerzo", "lista", "frase", "inicio_s", "fin_s", "validado",
                                       "contaminado", "revisar", "nota", "marcada", "interrumpida", "repetida",
                                       "edad", "grupo_edad"]),
}


## LO COMÚN: ids estables, encabezados y escritura

def _clave(df:pd.DataFrame) -> pd.Series:
    '''Qué identifica una fila entre corridas: la ruta, y en la base propia también el inicio del tramo.'''
    if "inicio_s" not in df:
        return df["ruta"].astype(str)
    inicio = pd.to_numeric(df["inicio_s"], errors="coerce")
    return df["ruta"].astype(str) + "@" + inicio.map(lambda x: "" if pd.isna(x) else f"{x:.3f}")


def _encabezado(ruta:str) -> dict:
    p = DATOS / ruta
    try:
        tam = p.stat().st_size
        i = sf.info(p)
        return dict(duracion_s=round(i.frames / i.samplerate, 4), fs=i.samplerate, canales=i.channels,
                    bits=BITS.get(i.subtype, ""), formato=i.format, tamano_bytes=tam, error="")
    except Exception as e:                                       # el archivo se queda en el índice, con el motivo
        return dict(duracion_s="", fs="", canales="", bits="", formato="", tamano_bytes="",
                    error=f"{type(e).__name__}: {e}".replace("\n", " "))


def _leer_encabezados(rutas:list, viejo:pd.DataFrame, releer:bool) -> dict:
    '''Encabezado de cada ruta. Reusa lo del índice anterior si el archivo no cambió de tamaño.'''
    previos = {}
    if viejo is not None and not releer:
        ok = viejo[viejo["error"].isna() | (viejo["error"] == "")].drop_duplicates("ruta")
        previos = {r["ruta"]: r for r in ok[["ruta", "tamano_bytes"] + TECNICAS].to_dict("records")}
    resultado, pendientes = {}, []
    for r in rutas:
        prev = previos.get(r)
        try:
            igual = prev is not None and int(prev["tamano_bytes"]) == (DATOS / r).stat().st_size
        except (OSError, ValueError, TypeError):
            igual = False
        if igual:
            resultado[r] = {**{k: prev[k] for k in TECNICAS}, "tamano_bytes": int(prev["tamano_bytes"]), "error": ""}
        else:
            pendientes.append(r)
    if pendientes:
        print(f"  Leyendo {len(pendientes)} encabezados ({len(resultado)} se reusan del índice anterior)...")
        t0 = time.time()
        with ThreadPoolExecutor(HILOS) as ex:
            for n, (r, enc) in enumerate(zip(pendientes, ex.map(_encabezado, pendientes)), 1):
                resultado[r] = enc
                if n % 5000 == 0:
                    falta = (time.time() - t0) / n * (len(pendientes) - n)
                    print(f"    {n}/{len(pendientes)}  (faltan ~{falta / 60:.0f} min)")
    return resultado


def _asignar_ids(df:pd.DataFrame, viejo:pd.DataFrame, base:str, prefijo:str, cifras:int) -> pd.Series:
    contadores = json.loads(ARCHIVO_CONTADORES.read_text(encoding="utf-8")) if ARCHIVO_CONTADORES.exists() else {}
    previos = dict(zip(_clave(viejo), viejo["id"])) if viejo is not None else {}
    usados = [int(str(i)[len(prefijo):]) for i in previos.values()]
    siguiente = max([contadores.get(base, 1)] + [u + 1 for u in usados])
    ids = []
    for c in _clave(df):
        if c in previos:
            ids.append(previos[c])
        else:
            ids.append(f"{prefijo}{siguiente:0{cifras}d}")
            siguiente += 1
    contadores[base] = siguiente                                 # nunca se reutiliza un número
    ARCHIVO_CONTADORES.write_text(json.dumps(contadores, indent=2), encoding="utf-8")
    return pd.Series(ids, index=df.index)


def indexar(base:str, releer:bool = False) -> pd.DataFrame:
    '''Genera Datos/indices/<base>.csv y devuelve la tabla.'''
    funcion, prefijo, cifras, propias = BASES[base]
    print(f"\n[{base}] Recorriendo carpetas...")
    t0 = time.time()
    df = pd.DataFrame(funcion())
    if df.empty:
        print("  No se encontraron archivos; no se escribe el índice.")
        return df
    df["base"] = base
    archivo = INDICES / f"{base}.csv"
    viejo = pd.read_csv(archivo, dtype=str, keep_default_na=False) if archivo.exists() else None
    if viejo is not None and viejo.empty:
        viejo = None
    repetidos = _clave(df).duplicated()
    if repetidos.any():
        sys.exit(f"  ERROR: {repetidos.sum()} filas con la misma ruta (y tramo); revisa la función de {base}.")

    enc = _leer_encabezados(sorted(df["ruta"].unique()), viejo, releer)
    tecnico = pd.DataFrame.from_dict(enc, orient="index")
    for col in TECNICAS + ["tamano_bytes", "error"]:
        df[col] = df["ruta"].map(tecnico[col])
    df["duracion_s"] = pd.to_numeric(df["duracion_s"], errors="coerce")   # lo reusado del CSV anterior llega como texto
    for col in ("fs", "canales", "bits", "tamano_bytes"):
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")
    if base == "propia":                                         # duración del tramo, no del audio de la sesión
        tramo = df["inicio_s"].notna()
        df.loc[tramo, "duracion_s"] = (df.loc[tramo, "fin_s"] - df.loc[tramo, "inicio_s"]).round(3)
        for col in ("validado", "contaminado", "revisar", "marcada", "interrumpida", "repetida", "edad"):   # enteros
                                                                # aunque las filas ruido_* vayan vacías
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    INDICES.mkdir(parents=True, exist_ok=True)
    df["id"] = _asignar_ids(df, viejo, base, prefijo, cifras)
    df = df[COMUNES[:11] + propias + COMUNES[11:]]
    temporal = archivo.with_suffix(".csv.tmp")                   # si algo falla a medias, el índice anterior queda
    df.to_csv(temporal, index=False, encoding="utf-8")
    os.replace(temporal, archivo)
    print(f"  Escrito {archivo} ({len(df)} filas, {time.time() - t0:.0f} s)")
    resumen(df)
    return df


def resumen(df:pd.DataFrame):
    '''Archivos (o tramos) y horas por partición y clase, y cuántos no se pudieron leer.'''
    d = df.assign(horas=pd.to_numeric(df["duracion_s"], errors="coerce") / 3600,
                  particion=df["particion"].replace("", "-").fillna("-"))
    tabla = d.groupby(["particion", "clase"]).agg(filas=("id", "size"), horas=("horas", "sum")).round(2)
    print(tabla.to_string())
    errores = (df["error"].fillna("") != "").sum()
    if errores:
        print(f"  AVISO: {errores} archivos no se pudieron leer (columna error).")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Índice CSV de las bases de voz y ruido (Datos/indices/<base>.csv).")
    p.add_argument("--base", nargs="+", choices=list(BASES), default=list(BASES), help="bases a indexar (todas)")
    p.add_argument("--releer", action="store_true", help="leer todos los encabezados, sin reusar el índice anterior")
    a = p.parse_args()
    print(rutas_datos.describir())
    # Con dos máquinas, regenerar un índice sin sincronizar antes puede dar ids distintos a los mismos archivos
    if rutas_datos.DISCO is None:
        print("AVISO: el respaldo no está conectado. Si este índice se regeneró en otra máquina, sincroniza antes.")
    elif any(raiz_destino == rutas_datos.RAIZ
             for *_, raiz_destino, _ in rutas_datos.plan(rutas_datos.DISCO, rutas_datos.RAIZ, ["Datos/indices"])):
        sys.exit("El disco tiene índices más nuevos o que faltan en C:. Sincroniza primero "
                 "(python Avances/rutas_datos.py --sincronizar) y vuelve a correr este programa.")
    for b in a.base:
        indexar(b, a.releer)

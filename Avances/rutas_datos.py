'''
Dónde están los datos pesados del TT (voz, bases públicas, grabaciones del dispositivo y modelos).

Regla (decisión del autor, 2026-12-22):
  - El disco externo ADR_DD es el lugar principal. Se busca por su nombre, no por la letra (D:, E:...).
  - Si no está conectado, todo se lee y se guarda en el respaldo de C: (Descargas), con la misma estructura,
    y el programa lo avisa al arrancar.
  - El respaldo de C: es una copia completa de los datos propios. Se pone al día con este mismo archivo:
        python Avances/rutas_datos.py                 # dice dónde están los datos y qué falta copiar
        python Avances/rutas_datos.py --sincronizar   # copia en los dos sentidos; nunca borra
  - Para otra máquina o ubicación, la variable de entorno TT_DATOS fija la raíz y se salta la búsqueda.

Estructura, igual en el disco y en el respaldo (todo dentro de Datos/; mudanza del 2026-12-22):
    <raíz>/Datos/BD_VOZ/           sesiones de voz (presentador_frases.py) y mediciones de ruido (espectro_ruido.py)
    <raíz>/Datos/publicas/         bases públicas, una carpeta por base (librispeech, mls_spanish,
                                   ciempiess_LDC2015S07, musan), con su estructura interna tal como se descargó
    <raíz>/Datos/indices/          un CSV por base con sus archivos ya clasificados (obj3_base_de_datos/indice_bases.py)
    <raíz>/Datos/dispositivo/      grabaciones del arreglo (monitor_8LR.py, tecla g), en WAV de 8 canales
    <raíz>/Datos/modelos/          modelos entrenados del clasificador
    Descargas/Datos/local/         solo en C: y sin sincronizar: estado de cada máquina (revisor_local.json)

Ningún dato de voz va al repo ni a OneDrive. Utilidad hecha por Claude con la especificación del autor.
'''
import argparse
import hashlib
import os
import shutil
import string
import sys
import time
from pathlib import Path

ETIQUETA_DISCO = "ADR_DD"
RESPALDO = Path.home() / "Downloads"           # raíz en C: (Descargas/Datos/...)

# Qué se copia entre el disco y el respaldo. Las bases públicas no: se pueden volver a descargar y ocupan
# más de 100 GB; con --publicas también se copian.
PROPIOS = ("Datos/BD_VOZ", "Datos/indices", "Datos/dispositivo", "Datos/modelos")
PUBLICAS_REL = "Datos/publicas"
OMITIR = {"_reemplazados", "revisor_local.json"}   # historial de reemplazos y estado local de cada máquina
TOLERANCIA_S = 2.0                                  # diferencia de fecha que no cuenta como cambio


def _etiqueta_windows(letra:str):
    '''Nombre del volumen en la letra dada, o None si no hay disco ahí.'''
    import ctypes
    buf = ctypes.create_unicode_buffer(261)
    ok = ctypes.windll.kernel32.GetVolumeInformationW(f"{letra}:\\", buf, 261, None, None, None, None, 0)
    return buf.value if ok else None


def buscar_disco(etiqueta:str = ETIQUETA_DISCO):
    '''
    Raíz del disco externo, buscada por su nombre de volumen.

    Args:
        etiqueta (str, optional): Nombre del volumen. Por defecto, ADR_DD.

    Returns:
        Path | None: Raíz del disco (p. ej. D:\\), o None si no está conectado.
    '''
    if sys.platform == "win32":
        import ctypes
        k32 = ctypes.windll.kernel32
        k32.SetErrorMode(1)                            # sin ventanas de error por lectores de tarjeta vacíos
        mascara = k32.GetLogicalDrives()
        for i, letra in enumerate(string.ascii_uppercase):
            if mascara >> i & 1 and _etiqueta_windows(letra) == etiqueta:
                return Path(f"{letra}:\\")
        return None
    # Linux (Raspberry Pi) y macOS: puntos de montaje habituales
    candidatos = [Path("/media") / etiqueta, Path("/mnt") / etiqueta, Path("/Volumes") / etiqueta]
    for base in (Path("/media"), Path("/run/media")):
        if base.is_dir():
            candidatos += [d / etiqueta for d in base.iterdir() if d.is_dir()]
    return next((c for c in candidatos if c.is_dir()), None)


def _raiz():
    if os.environ.get("TT_DATOS"):
        return Path(os.environ["TT_DATOS"]), "TT_DATOS"
    disco = buscar_disco()
    return (disco, "disco") if disco else (RESPALDO, "respaldo")


DISCO = buscar_disco()
RAIZ, ORIGEN = _raiz()
EN_DISCO = ORIGEN == "disco"

DATOS = RAIZ / "Datos"                # raíz de las rutas relativas de los índices
BD_VOZ = DATOS / "BD_VOZ"
PUBLICAS = RAIZ / PUBLICAS_REL
INDICES = DATOS / "indices"
DISPOSITIVO = DATOS / "dispositivo"
MODELOS = DATOS / "modelos"
LOCAL = RESPALDO / "Datos" / "local"  # estado local de cada máquina (p. ej. revisor_local.json): siempre en C:


def describir() -> str:
    '''Una línea que dice de dónde se leen y dónde se guardan los datos, para imprimirla al arrancar.'''
    if ORIGEN == "disco":
        return f"Datos en el disco {ETIQUETA_DISCO} ({RAIZ})"
    if ORIGEN == "TT_DATOS":
        return f"Datos en {RAIZ} (variable TT_DATOS)"
    return (f"AVISO: no se encontró el disco {ETIQUETA_DISCO}; los datos se leen y guardan en el respaldo {RAIZ}. "
            f"Al conectar el disco, corre: python Avances/rutas_datos.py --sincronizar")


## SINCRONIZACIÓN ENTRE EL DISCO Y EL RESPALDO

def _archivos(raiz:Path, rel:str) -> dict:
    base = raiz / rel
    if not base.is_dir():
        return {}
    return {p.relative_to(raiz): p.stat() for p in base.rglob("*")
            if p.is_file() and not OMITIR.intersection(p.relative_to(raiz).parts) and not p.name.endswith(".copiando")}


def _hash(p:Path) -> str:
    m = hashlib.blake2b()
    with open(p, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 22), b""):
            m.update(bloque)
    return m.hexdigest()


def _copiar(origen:Path, destino:Path, raiz_destino:Path, sello:str):
    '''Copia verificada. Si el destino existía, lo guarda antes en <raíz>/_reemplazados/<sello>/.'''
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        guardado = raiz_destino / "_reemplazados" / sello / destino.relative_to(raiz_destino)
        guardado.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(destino, guardado)
    temporal = destino.with_name(destino.name + ".copiando")   # si se desconecta a medias, no queda un archivo cortado
    shutil.copy2(origen, temporal)
    if _hash(origen) != _hash(temporal):
        temporal.unlink()
        raise OSError(f"La copia de {origen} no coincide; no se reemplazó {destino}")
    os.replace(temporal, destino)


def plan(a:Path, b:Path, carpetas) -> list:
    '''
    Qué hay que copiar para que a y b tengan lo mismo.

    Un archivo que falta de un lado se copia; si está en los dos y difiere en tamaño o fecha, gana el más nuevo.

    Returns:
        list: Tuplas (origen, destino, raíz del destino, motivo).
    '''
    tareas = []
    for rel in carpetas:
        fa, fb = _archivos(a, rel), _archivos(b, rel)
        for k in sorted(set(fa) | set(fb)):
            if k not in fb:
                tareas.append((a / k, b / k, b, "falta"))
            elif k not in fa:
                tareas.append((b / k, a / k, a, "falta"))
            elif fa[k].st_size != fb[k].st_size or abs(fa[k].st_mtime - fb[k].st_mtime) > TOLERANCIA_S:
                nuevo_a = fa[k].st_mtime >= fb[k].st_mtime
                tareas.append((a / k, b / k, b, "más nuevo") if nuevo_a else (b / k, a / k, a, "más nuevo"))
    return tareas


def sincronizar(ejecutar:bool = False, publicas:bool = False):
    '''
    Pone al día el disco y el respaldo en los dos sentidos, sin borrar nada.

    Args:
        ejecutar (bool, optional): Si es False, solo muestra lo que copiaría.
        publicas (bool, optional): Copiar también las bases públicas.
    '''
    if DISCO is None:
        sys.exit(f"No se encontró el disco {ETIQUETA_DISCO}: no hay nada que sincronizar.")
    carpetas = PROPIOS + ((PUBLICAS_REL,) if publicas else ())
    tareas = plan(DISCO, RESPALDO, carpetas)
    if not tareas:
        print("El disco y el respaldo tienen lo mismo.")
        return
    total = sum(o.stat().st_size for o, *_ in tareas)
    for o, d, _, motivo in tareas:
        print(f"  {motivo:9s}  {o}  ->  {d}")
    print(f"{len(tareas)} archivos, {total / 1e9:.2f} GB")
    if not ejecutar:
        print("No se copió nada. Para copiar: python Avances/rutas_datos.py --sincronizar")
        return
    sello = time.strftime("%Y%m%d_%H%M%S")
    for i, (o, d, raiz_d, _) in enumerate(tareas, 1):
        _copiar(o, d, raiz_d, sello)
        print(f"  [{i}/{len(tareas)}] {d}")
    print("Listo: copias verificadas. Lo reemplazado quedó en _reemplazados/ de cada lado.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Dónde están los datos del TT y sincronización disco/respaldo.")
    p.add_argument("--sincronizar", action="store_true", help="copiar lo que falte (sin esto, solo lo muestra)")
    p.add_argument("--publicas", action="store_true", help="incluir las bases públicas")
    a = p.parse_args()
    print(describir())
    print(f"  BD_VOZ:      {BD_VOZ}\n  Públicas:    {PUBLICAS}\n  Índices:     {INDICES}\n"
          f"  Dispositivo: {DISPOSITIVO}\n  Modelos:     {MODELOS}")
    if DISCO is not None:
        sincronizar(ejecutar=a.sincronizar, publicas=a.publicas)

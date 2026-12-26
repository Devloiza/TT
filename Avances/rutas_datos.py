'''
Dónde están los datos pesados del TT (voz, bases públicas, grabaciones del dispositivo y modelos).

Regla (decisión del autor, 2026-12-22, el mismo día que cambió la anterior, en la que el disco era el principal):
  - El lugar principal es C: de cada máquina (Descargas/Datos/): ahí se lee y se guarda todo, también las bases
    públicas, para entrenar sin depender del disco mecánico.
  - El disco externo ADR_DD es el respaldo y el puente entre máquinas. Se busca por su nombre, no por la letra.
    Cada vez que se conecta, se sincroniza con este mismo archivo:
        python Avances/rutas_datos.py                 # qué hay de cada lado y qué es diferente; no copia nada
        python Avances/rutas_datos.py --sincronizar   # lo mismo y, si confirmas, copia en los dos sentidos
  - La sincronización nunca borra. Antes de copiar muestra qué falta de cada lado y qué archivos se reemplazarían
    (gana el más nuevo; el reemplazado se guarda en _reemplazados/), y pregunta.
  - Para otra máquina o ubicación, la variable de entorno TT_DATOS fija la raíz principal.

Estructura, igual en C: y en el disco (todo dentro de Datos/; mudanza del 2026-12-22):
    <raíz>/Datos/BD_VOZ/           sesiones de voz (presentador_frases.py) y mediciones de ruido (espectro_ruido.py)
    <raíz>/Datos/publicas/         bases públicas, una carpeta por base (librispeech, mls_spanish,
                                   ciempiess_LDC2015S07, musan), con su estructura interna tal como se descargó
    <raíz>/Datos/indices/          un CSV por base con sus archivos ya clasificados (obj3_base_de_datos/indice_bases.py)
    <raíz>/Datos/dispositivo/      grabaciones del arreglo (monitor_8LR.py, tecla g), en WAV de 8 canales
    <raíz>/Datos/modelos/          modelos entrenados del clasificador
    Descargas/Datos/local/         solo en C: y sin sincronizar: estado de cada máquina (revisor_local.json) y salidas
                                   de prueba que se regeneran (mezclas_prueba/ de mezcla.py)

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
PRINCIPAL = Path.home() / "Downloads"          # raíz en C: de cada máquina (Descargas/Datos/...)

# Qué se sincroniza entre C: y el disco: todo lo de Datos/ salvo local/ (estado y pruebas de cada máquina)
PUBLICAS_REL = "Datos/publicas"
CARPETAS = ("Datos/BD_VOZ", "Datos/indices", "Datos/dispositivo", "Datos/modelos", PUBLICAS_REL)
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
    return PRINCIPAL, "principal"


DISCO = buscar_disco()                 # el respaldo; None si no está conectado
RAIZ, ORIGEN = _raiz()

DATOS = RAIZ / "Datos"                # raíz de las rutas relativas de los índices
BD_VOZ = DATOS / "BD_VOZ"
PUBLICAS = RAIZ / PUBLICAS_REL
INDICES = DATOS / "indices"
DISPOSITIVO = DATOS / "dispositivo"
MODELOS = DATOS / "modelos"
LOCAL = PRINCIPAL / "Datos" / "local" # estado local de cada máquina (p. ej. revisor_local.json) y pruebas: siempre en C:


def describir() -> str:
    '''Una línea que dice de dónde se leen y dónde se guardan los datos, para imprimirla al arrancar.'''
    donde = f"Datos en {RAIZ}" + (" (variable TT_DATOS)" if ORIGEN == "TT_DATOS" else "")
    if DISCO is None:
        return f"{donde}. El respaldo ({ETIQUETA_DISCO}) no está conectado: sincroniza cuando lo conectes."
    return f"{donde}. Respaldo {ETIQUETA_DISCO} conectado en {DISCO}: python Avances/rutas_datos.py --sincronizar"


## SINCRONIZACIÓN ENTRE C: Y EL DISCO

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


def _resumen(tareas:list, raiz_c:Path):
    """Qué falta de cada lado, por carpeta, y la lista completa de lo que se reemplazaría."""
    grupos = {}
    for o, d, raiz_d, motivo in tareas:
        rel = d.relative_to(raiz_d)
        carpeta = "/".join(rel.parts[:3]) if rel.parts[1] == "publicas" else "/".join(rel.parts[:2])
        sentido = "disco -> C:" if raiz_d == raiz_c else "C: -> disco"
        g = grupos.setdefault((carpeta, sentido, motivo), [0, 0])
        g[0] += 1
        g[1] += o.stat().st_size
    print(f"  {'carpeta':38s} {'sentido':12s} {'motivo':10s} {'archivos':>9s} {'GB':>8s}")
    for (carpeta, sentido, motivo), (n, b) in sorted(grupos.items()):
        print(f"  {carpeta:38s} {sentido:12s} {motivo:10s} {n:9d} {b / 1e9:8.2f}")
    reemplazos = [t for t in tareas if t[3] == "más nuevo"]
    if reemplazos:
        print(f"\n  Se reemplazarían {len(reemplazos)} archivos que existen de los dos lados pero difieren"
              " (gana el más nuevo; el otro se guarda en _reemplazados/):")
        for o, d, _, _ in reemplazos:
            print(f"    {o}  ->  {d}")


def sincronizar(ejecutar:bool = False):
    """
    Compara C: con el disco y, si se pide y se confirma, los pone al día en los dos sentidos, sin borrar nada.

    Siempre muestra primero qué falta de cada lado y qué se reemplazaría. Dos archivos se consideran iguales si
    tienen el mismo tamaño y fecha (diferencia de hasta TOLERANCIA_S); las copias se verifican con blake2b.

    Args:
        ejecutar (bool, optional): Si es True, pregunta y copia. Si es False, solo muestra las diferencias.
    """
    if DISCO is None:
        sys.exit(f"No se encontró el disco {ETIQUETA_DISCO}: no hay nada que comparar.")
    print(f"Comparando {RAIZ} con el disco {DISCO} (puede tardar un minuto)...")
    tareas = plan(DISCO, RAIZ, CARPETAS)
    if not tareas:
        print("C: y el disco tienen lo mismo.")
        return
    total = sum(o.stat().st_size for o, *_ in tareas)
    _resumen(tareas, RAIZ)
    print(f"\n  Total: {len(tareas)} archivos, {total / 1e9:.2f} GB")
    if not ejecutar:
        print("No se copió nada. Para copiar: python Avances/rutas_datos.py --sincronizar")
        return
    libre = {r: shutil.disk_usage(r).free for r in (RAIZ.anchor, DISCO.anchor)}
    for raiz, nombre in ((RAIZ, "C:"), (DISCO, "el disco")):
        falta = sum(o.stat().st_size for o, _, rd, _ in tareas if rd == raiz)
        if falta > libre[raiz.anchor]:
            sys.exit(f"No cabe: hay que copiar {falta / 1e9:.1f} GB a {nombre} y hay {libre[raiz.anchor] / 1e9:.1f} GB libres.")
    if input("¿Copiar? [s/N] ").strip().lower() not in ("s", "si", "sí"):
        print("No se copió nada.")
        return
    sello = time.strftime("%Y%m%d_%H%M%S")
    t0, hecho = time.time(), 0
    for i, (o, d, raiz_d, _) in enumerate(tareas, 1):
        hecho += o.stat().st_size
        _copiar(o, d, raiz_d, sello)
        if i % 1000 == 0 or i == len(tareas):
            falta_min = (time.time() - t0) / hecho * (total - hecho) / 60
            print(f"  [{i}/{len(tareas)}] {hecho / 1e9:.1f} de {total / 1e9:.1f} GB (faltan ~{falta_min:.0f} min)",
                  flush=True)
    print("Listo: copias verificadas. Lo reemplazado quedó en _reemplazados/ de cada lado.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Dónde están los datos del TT y sincronización entre C: y el disco.")
    p.add_argument("--sincronizar", action="store_true", help="copiar lo que falte, después de confirmar")
    a = p.parse_args()
    print(describir())
    print(f"  BD_VOZ:      {BD_VOZ}\n  Públicas:    {PUBLICAS}\n  Índices:     {INDICES}\n"
          f"  Dispositivo: {DISPOSITIVO}\n  Modelos:     {MODELOS}")
    if DISCO is not None:
        sincronizar(ejecutar=a.sincronizar)

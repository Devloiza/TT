import torch
from torch import nn
import mezcla
from lectura import leer_indice, DATOS
from particion import asignar_conjuntos
import dataset
from torch.utils.data import Dataset, DataLoader, Subset
import modelo

def validar(red, cargador, disp = "cpu"):
    
    contadores = {
        'habla_detectada': 0,
        'total_de_habla': 0,
        'no_habla_detectada': 0,
        'total_de_no_habla': 0
    }

    red.eval()
    with torch.no_grad():
        for m,e,s in cargador:
            m, e = m.to(disp), e.to(disp)
            dijo = red(m) > 0
            es = e == 1
            contadores['total_de_habla'] += es.sum().item()
            contadores['habla_detectada'] += (dijo & es).sum().item()
            contadores['total_de_no_habla'] += (~es).sum().item()
            contadores['no_habla_detectada'] += (~dijo & ~es).sum().item()
    red.train()

    aciertos_habla = contadores['habla_detectada']/contadores['total_de_habla']
    aciertos_no_habla = contadores['no_habla_detectada']/contadores['total_de_no_habla']
    balanceada = (aciertos_habla+aciertos_no_habla)/2
    return aciertos_habla, aciertos_no_habla, balanceada

if __name__ == "__main__":
    import os
    os.system('cls')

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

    disp = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("Corriendo en:", disp)

    datos = asignar_conjuntos(leer_indice(bases_voz[ETAPA] + bases_ruido))     # solo las bases que se usan
    V = dataset.Voces(datos, SEED, 'entrenamiento', bases_voz[ETAPA], bases_ruido, SNR_ENTRENAMIENTO, P_SESION)
    Eval = dataset.Voces(datos, SEED, 'validacion', bases_voz[ETAPA], bases_ruido, SNR_VALIDACION, P_SESION)
    torch.manual_seed(SEED)
    pocos = Subset(Eval, torch.randperm(len(Eval))[:200].tolist())

    cargador = DataLoader(V, batch_size=8, shuffle=True)
    cargador_val = DataLoader(pocos, batch_size=8)
    torch.manual_seed(SEED)
    red = modelo.Modelo().to(disp)
    error = nn.BCEWithLogitsLoss()
    optimizador = torch.optim.Adam(red.parameters(), lr=0.003)    # de regreso al modo de entrenamiento

    ruta = DATOS / "modelos" / "etapa1_prueba.pt"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    PASOS = 20
    CADA = 10
    mejor = 0

    print('antes  ', validar(red, cargador_val, disp))
    for paso, (m, e, s) in enumerate(cargador):
        m, e = m.to(disp), e.to(disp)
        y = red(m)
        perdida = error(y, e)
        optimizador.zero_grad()
        perdida.backward()
        optimizador.step()
        
        if paso%CADA == 0:
            ah, anh, b = validar(red, cargador_val, disp)
            if b > mejor:
                mejor = b
                torch.save(red.state_dict(),ruta)
            print(paso, (ah, anh, b))
        if paso%50 == 0:
            print(paso, perdida.item())
        if paso == PASOS: break

    
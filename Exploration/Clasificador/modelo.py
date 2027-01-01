'''
Modelo del clasificador habla / ruido (Obj. 4, paso 2; obj4_clasificador.md §4.4 y §5).

Red tipo GTCRN con salida de clasificación: recibe el audio a 16 kHz y da un número por cuadro de 16 ms. Conserva el
codificador y las GRU agrupadas de doble vía de GTCRN, con sus medidas publicadas (Rong et al., 2024; obj4 §10), y
cambia su decodificador y su máscara por una capa de salida. Las piezas, en orden, con la forma de lo que sale de
cada una (B = lote, T = cuadros: 500 en 8 s):

    audio                        (B, 128000)
    Espectro                     (B, 3, T, 257)     magnitud, parte real y parte imaginaria de la STFT
    bandasERB                    (B, 3, T, 129)     junta las frecuencias altas en bandas ERB
    Codificador                  (B, 16, T, 33)     Vecinas, dos BloqueConv y tres BloqueGT (con Atencion)
    DobleCamino, dos veces       (B, 16, T, 33)     GRUAgrupada por frecuencia y luego por tiempo
    Salida                       (B, T)             positivo apunta a habla; la probabilidad es su sigmoide

Ninguna pieza ve el futuro, salvo la ventana de la STFT, que llega 16 ms después del centro de su cuadro. Eso vale en
modo de evaluación (eval()): al entrenar, BatchNorm2d promedia todos los cuadros del lote.

Código del autor, con la guía de Claude. Claude, a petición del autor, lo documentó, juntó las medidas en constantes y
reunió las pruebas del autor en comprobar(), sin cambiar la red.

Uso:
    red = Modelo().eval()
    probabilidad = torch.sigmoid(red(audio))         # audio: (B, muestras)
'''
import numpy as np
import torch
from torch import nn

FS = 16000                  # Hz
VENTANA = 512               # muestras por cuadro (32 ms)
AVANCE = 256                # muestras entre cuadros (16 ms); las etiquetas de dataset.py usan la misma rejilla
RESOLUCION = FS / VENTANA   # Hz entre frecuencias de la STFT (31.25)
BAJAS = 65                  # frecuencias bajas que se conservan tal cual (de 0 a 2000 Hz)
ALTAS = 64                  # bandas ERB en que se juntan las demás


def erb(limites:tuple = (BAJAS * RESOLUCION, FS / 2), b:int = ALTAS) -> np.ndarray:
    '''
    Filtros triangulares con centros equiespaciados en la escala ERB, E = 21.4·log10(1 + 0.00437·f), que separa las
    frecuencias como el oído: bandas más anchas mientras más agudas.

    Cada filtro vale 1 en su centro y baja en línea recta hasta 0 en los centros vecinos, así que en cada frecuencia los
    filtros suman 1.

    Args:
        limites (tuple, optional): Centro de la primera y de la última banda, en Hz.
        b (int, optional): Número de bandas.

    Returns:
        np.ndarray: (b, frecuencias): el peso de cada frecuencia de la STFT en cada banda.
    '''
    E = 21.4 * np.log10(1 + 0.00437 * np.array(limites))
    centros = np.linspace(E[0], E[1], b)
    f = (10 ** (centros / 21.4) - 1) / 0.00437          # de ERB a Hz
    r = np.round(f / RESOLUCION)                        # la frecuencia de la STFT más cercana a cada centro
    k = np.arange(r[0], r[-1] + 1)
    return np.stack([np.interp(k, r, fila) for fila in np.eye(b)])


class Espectro(nn.Module):
    '''
    STFT con ventana raíz de Hann: (B, muestras) -> (B, 3, T, 257), con magnitud, parte real y parte imaginaria.

    Con center=True el cuadro t queda centrado en la muestra t·AVANCE, igual que su etiqueta. Solo sobra el último, que
    se descarta: de 8 s salen 500 cuadros y no 501.
    '''
    def __init__(self):
        super().__init__()
        # Buffer: va con el modelo (a la GPU y al guardarlo), pero no se entrena
        self.register_buffer("ventana", torch.hann_window(VENTANA).sqrt())

    def forward(self, x):
        X = torch.stft(x, n_fft=VENTANA, hop_length=AVANCE, win_length=VENTANA, window=self.ventana, center=True,
                       return_complex=True)
        X = X[:, :, :-1]
        return torch.stack([X.abs(), X.real, X.imag], dim=1).transpose(2, 3)


class bandasERB(nn.Module):
    '''
    Resume las frecuencias: (B, 3, T, 257) -> (B, 3, T, 129). Las 65 más bajas pasan sin cambio y las otras 192 se
    juntan en 64 bandas ERB. No se entrena.
    '''
    def __init__(self):
        super().__init__()
        self.register_buffer("matriz", torch.from_numpy(erb()).float())

    def forward(self, a):
        A = a[..., :BAJAS]
        B = a[..., BAJAS:] @ self.matriz.T
        return torch.cat([A, B], dim=-1)


class BloqueConv(nn.Module):
    '''
    Convolución, normalización y PReLU. Mira 5 frecuencias de un solo cuadro y avanza de 2 en 2: deja la mitad de las
    bandas (129 -> 65 -> 33).

    Args:
        entrada (int): Canales que entran.
        salida (int): Canales que salen.
        groups (int, optional): En cuántos grupos independientes se separan los canales.
    '''
    def __init__(self, entrada:int, salida:int, groups:int = 1):
        super().__init__()
        self.conv = nn.Conv2d(entrada, salida, kernel_size=(1, 5), stride=(1, 2), padding=(0, 2), groups=groups)
        self.norm = nn.BatchNorm2d(salida)
        self.act = nn.PReLU()

    def forward(self, x):
        x = self.conv(x)
        x = self.norm(x)
        return self.act(x)


class Vecinas(nn.Module):
    '''
    Pone junto a cada banda la anterior y la siguiente: (B, C, T, F) -> (B, 3C, T, F). En las orillas, la que falta
    es 0. No se entrena.
    '''
    def __init__(self):
        super().__init__()
        self.u = nn.Unfold(kernel_size=(1, 3), padding=(0, 1))

    def forward(self, x):
        B, C, T, F = x.shape
        return self.u(x).reshape(B, 3 * C, T, F)        # Unfold aplana T y F; aquí se separan otra vez


class Atencion(nn.Module):
    '''
    Atención temporal: multiplica cada canal de cada cuadro por un número entre 0 y 1, según la energía que ha habido
    hasta ese cuadro. No cambia la forma.
    '''
    def __init__(self, canales:int):
        super().__init__()
        self.g = nn.GRU(canales, 2 * canales, batch_first=True)
        self.l = nn.Linear(2 * canales, canales)
        self.s = nn.Sigmoid()

    def forward(self, x):
        r = (x ** 2).mean(dim=-1).transpose(1, 2)       # energía: (B, T, C)
        r, _ = self.g(r)
        w = self.s(self.l(r)).transpose(1, 2)           # (B, C, T)
        return x * w[..., None]                         # el mismo número para todas las bandas del cuadro


class BloqueGT(nn.Module):
    '''
    Bloque temporal agrupado: (B, 2·canales, T, F) -> la misma forma.

    Parte los canales en dos mitades. La primera pasa por Vecinas, tres convoluciones y Atencion; la segunda queda
    intacta. Al final se intercalan, para que al siguiente bloque le toque una mezcla de las dos.

    La convolución de en medio ve 3 cuadros separados por la dilatación: el actual y dos anteriores. Los ceros se
    agregan solo al principio del tiempo, para que no vea el futuro.

    Args:
        dilatacion (int): Cuadros de separación entre los 3 que ve.
        canales (int, optional): Canales de cada mitad.
    '''
    def __init__(self, dilatacion:int, canales:int = 8):
        super().__init__()
        ventana = 3                                     # cuadros que ve la segunda convolución
        self.ceros = (ventana - 1) * dilatacion
        self.vecinas = Vecinas()

        # Capa 1: mezcla los canales
        entrada, salida = 3 * canales, 2 * canales
        self.conv1 = nn.Conv2d(entrada, salida, kernel_size=1)
        self.norm1 = nn.BatchNorm2d(salida)
        self.act1 = nn.PReLU()

        # Capa 2: mira el pasado, cada canal por separado (groups)
        entrada, salida = 2 * canales, 2 * canales
        self.conv2 = nn.Conv2d(entrada, salida, kernel_size=(ventana, 3), padding=(0, 1), dilation=(dilatacion, 1),
                               groups=entrada)
        self.norm2 = nn.BatchNorm2d(salida)
        self.act2 = nn.PReLU()

        # Capa 3: vuelve a mezclar los canales
        entrada, salida = 2 * canales, canales
        self.conv3 = nn.Conv2d(entrada, salida, kernel_size=1)
        self.norm3 = nn.BatchNorm2d(salida)
        self.atencion = Atencion(canales)

    def forward(self, X):
        x, intacta = X.chunk(2, dim=1)
        x = self.vecinas(x)
        x = self.act1(self.norm1(self.conv1(x)))
        x = nn.functional.pad(x, (0, 0, self.ceros, 0))
        x = self.act2(self.norm2(self.conv2(x)))
        x = self.norm3(self.conv3(x))
        x = self.atencion(x)
        return torch.stack([x, intacta], dim=2).reshape(X.shape)        # intercala los canales de las dos mitades


class Codificador(nn.Module):
    '''
    Codificador de GTCRN: (B, 3, T, 129) -> (B, 16, T, 33). Los tres BloqueGT, con dilatación 1, 2 y 5, alcanzan en
    conjunto 16 cuadros hacia atrás (0.26 s), sin contar la memoria de Atencion.
    '''
    def __init__(self):
        super().__init__()
        self.vecinas = Vecinas()
        self.conv1 = BloqueConv(9, 16)
        self.conv2 = BloqueConv(16, 16, groups=2)
        self.b1 = BloqueGT(1)
        self.b2 = BloqueGT(2)
        self.b5 = BloqueGT(5)

    def forward(self, x):
        x = self.vecinas(x)
        x = self.conv1(x)
        x = self.conv2(x)
        x = self.b1(x)
        x = self.b2(x)
        return self.b5(x)


class GRUAgrupada(nn.Module):
    '''
    Dos GRU chicas, una para cada mitad de los datos: (secuencias, pasos, entrada) -> (secuencias, pasos, salida).
    Cuesta cerca de la mitad de los pesos que una sola.

    Args:
        entrada (int): Datos por paso.
        salida (int): Datos que salen por paso; el doble si es bidireccional.
        bidireccional (bool, optional): Recorrer la secuencia en los dos sentidos. Nunca en el tiempo: vería el futuro.
    '''
    def __init__(self, entrada:int, salida:int, bidireccional:bool = False):
        super().__init__()
        self.g1 = nn.GRU(entrada // 2, salida // 2, batch_first=True, bidirectional=bidireccional)
        self.g2 = nn.GRU(entrada // 2, salida // 2, batch_first=True, bidirectional=bidireccional)

    def forward(self, x):
        a, b = x.chunk(2, dim=-1)
        a, _ = self.g1(a)
        b, _ = self.g2(b)
        return torch.cat([a, b], dim=-1)


class DobleCamino(nn.Module):
    '''
    Bloque de doble vía (DPGRNN): (B, canales, T, bandas) -> la misma forma.

    Primero recorre las bandas de cada cuadro (en los dos sentidos) y después los cuadros de cada banda (solo hacia
    adelante). Cada camino calcula en y los cambios y los suma a x, que se conserva.
    '''
    def __init__(self, canales:int = 16, bandas:int = 33):
        super().__init__()
        self.gru_f = GRUAgrupada(canales, canales // 2, bidireccional=True)
        self.lin_f = nn.Linear(canales, canales)
        self.norm_f = nn.LayerNorm((bandas, canales))
        self.gru_t = GRUAgrupada(canales, canales)
        self.lin_t = nn.Linear(canales, canales)
        self.norm_t = nn.LayerNorm((bandas, canales))

    def forward(self, x):
        B, C, T, F = x.shape
        x = x.permute(0, 2, 3, 1)                       # (B, T, F, C)

        # Por frecuencia: cada cuadro es una secuencia de F bandas
        y = x.reshape(B * T, F, C)
        y = self.lin_f(self.gru_f(y))
        y = self.norm_f(y.reshape(B, T, F, C))
        x = x + y

        # Por tiempo: cada banda es una secuencia de T cuadros
        y = x.transpose(1, 2).reshape(B * F, T, C)
        y = self.lin_t(self.gru_t(y))
        y = self.norm_t(y.reshape(B, F, T, C).transpose(1, 2))
        x = x + y

        return x.permute(0, 3, 1, 2)


class Salida(nn.Module):
    '''
    Un número por cuadro: (B, canales, T, bandas) -> (B, T). Aplana los canales y las bandas de cada cuadro, para que la
    capa sepa en qué banda está cada patrón (decisión del autor, 2027-01-01).

    Sale sin sigmoide: la función de error la aplica por dentro al entrenar, que es más estable.
    '''
    def __init__(self, canales:int = 16, bandas:int = 33):
        super().__init__()
        self.lin = nn.Linear(canales * bandas, 1)

    def forward(self, x):
        x = x.permute(0, 2, 3, 1).flatten(2)            # (B, T, bandas·canales)
        return self.lin(x).squeeze(-1)


class Modelo(nn.Module):
    '''La red completa: audio (B, muestras) -> un número por cuadro (B, T). Tiene 16,857 pesos.'''
    def __init__(self):
        super().__init__()
        self.e = Espectro()
        self.b = bandasERB()
        self.c = Codificador()
        self.d1 = DobleCamino()
        self.d2 = DobleCamino()
        self.s = Salida()

    def forward(self, x):
        x = self.e(x)
        x = self.b(x)
        x = self.c(x)
        x = self.d1(x)
        x = self.d2(x)
        return self.s(x)


def contar_pesos(pieza:nn.Module) -> int:
    '''Cuántos pesos se entrenan en una pieza.'''
    return sum(p.numel() for p in pieza.parameters())


def comprobar():
    '''
    Las pruebas del autor, pieza por pieza, con datos inventados: formas, número de pesos, que nada vea el futuro y que
    todos los pesos aprendan. Se detiene en la primera que falle (AssertionError).
    '''
    def revisar(nombre, pieza, entrada, forma, pesos):
        salida = pieza(entrada)
        assert salida.shape == forma, f"{nombre}: salió {tuple(salida.shape)} y se esperaba {forma}"
        assert contar_pesos(pieza) == pesos, f"{nombre}: {contar_pesos(pieza)} pesos y se esperaban {pesos}"
        print(f"{nombre:<24}{str(tuple(salida.shape)):<22}{pesos:>6} pesos")

    audio = torch.randn(2, 8 * FS)
    q = torch.randn(2, 16, 500, 33)
    revisar("Espectro", Espectro(), audio, (2, 3, 500, 257), 0)
    revisar("bandasERB", bandasERB(), torch.randn(2, 3, 500, 257), (2, 3, 500, 129), 0)
    revisar("Vecinas", Vecinas(), torch.randn(2, 3, 500, 129), (2, 9, 500, 129), 0)
    revisar("BloqueConv", BloqueConv(9, 16), torch.randn(2, 9, 500, 129), (2, 16, 500, 65), 769)
    revisar("BloqueConv, groups=2", BloqueConv(16, 16, groups=2), torch.randn(2, 16, 500, 65), (2, 16, 500, 33), 689)
    revisar("Atencion", Atencion(8), torch.randn(2, 8, 500, 33), (2, 8, 500, 33), 1384)
    for d in (1, 2, 5):
        revisar(f"BloqueGT, dilatación {d}", BloqueGT(d), q, (2, 16, 500, 33), 2162)
    revisar("Codificador", Codificador(), torch.randn(2, 3, 500, 129), (2, 16, 500, 33), 7944)
    revisar("GRUAgrupada, frecuencia", GRUAgrupada(16, 8, True), torch.randn(1000, 33, 16), (1000, 33, 16), 672)
    revisar("GRUAgrupada, tiempo", GRUAgrupada(16, 16), torch.randn(66, 500, 16), (66, 500, 16), 864)
    revisar("DobleCamino", DobleCamino(), q, (2, 16, 500, 33), 4192)
    revisar("Salida", Salida(), q, (2, 500), 529)
    red = Modelo()
    revisar("Modelo", red, audio, (2, 500), 16857)

    # Un tono cae en su banda: los de menos de 2000 Hz pasan sin cambio y los demás van a su banda ERB
    t = torch.arange(8 * FS) / FS
    for hz, banda in ((1000, 32), (3000, 83), (6000, 115)):
        y = bandasERB()(Espectro()(torch.sin(2 * torch.pi * hz * t)[None]))
        assert y[0, 0, 250].argmax() == banda, f"El tono de {hz} Hz no cayó en la banda {banda}"

    # Vecinas: cada banda vale su número, así que se ve de dónde salió cada copia
    v = Vecinas()(torch.arange(129.).expand(2, 3, 500, 129))
    assert v[0, :, 7, 50].tolist() == [49, 50, 51] * 3 and v[0, :, 7, 0].tolist() == [0, 0, 1] * 3

    # BloqueGT: la mitad intacta queda en los canales 1, 3, 5…
    assert torch.equal(BloqueGT(5)(q)[:, 1::2], q[:, 8:])

    # Atencion: el cuadro 101 recuerda lo que pasó en el 100
    a, w = Atencion(8), q[:, :8]
    w2 = w.clone()
    w2[:, :, 100] += 1
    assert (a(w) - a(w2))[:, :, 101].abs().max() > 0

    # DobleCamino: si los dos caminos no aportan nada, la salida es la entrada
    d = DobleCamino()
    for n in (d.norm_f, d.norm_t):
        nn.init.zeros_(n.weight)
        nn.init.zeros_(n.bias)
    assert torch.equal(d(q), q)

    # Todos los pesos reciben gradiente, o sea que pueden aprender
    red(audio).pow(2).mean().backward()
    assert all(p.grad is not None for p in red.parameters())

    # Nada ve el futuro: al cambiar el audio desde la mitad (cuadro 250), los cuadros anteriores no cambian
    red.eval()
    audio2 = audio.clone()
    audio2[:, 4 * FS:] += torch.randn(4 * FS)
    with torch.no_grad():
        cambio = (red(audio) - red(audio2)).abs().amax(0)
    assert cambio[:250].max() == 0 and cambio[250] > 0
    print("Todo bien: tonos, memoria, gradientes y sin ver el futuro")


if __name__ == "__main__":
    comprobar()

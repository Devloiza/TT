import torch
from torch import nn
import numpy as np

def erb(limites:tuple = (2031.25, 8000)):
    b = 64
    f1 = np.array(limites)
    E = 21.4*np.log10(1+0.00437*f1)
    centros = np.linspace(E[0], E[1], b)
    f = (10**(centros/21.4)-1)/0.00437
    r = np.round(f/31.25)

    k = np.arange(np.min(r), np.max(r)+1)
    bandas = np.eye(b)
    filas = []
    for i in range(b):
        filas.append(np.interp(k, r, bandas[i]))

    return np.stack(filas)

class Espectro(nn.Module):
    def __init__(self):
        super().__init__()
        self.register_buffer("ventana", torch.hann_window(512).sqrt())

    def forward(self, x):
        X = torch.stft(x, n_fft=512, hop_length=256, win_length=512,
                                       window=self.ventana, center = True, return_complex=True)
        X = X[:,:,:-1]
        return torch.stack([X.abs(), X.real, X.imag], dim=1).transpose(2,3)

class bandasERB(nn.Module):
    def  __init__(self):
        super().__init__()
        matriz = torch.from_numpy(erb()).float()
        self.register_buffer("matriz", matriz)

    def forward(self,a):
        A = a[..., :65]
        B = a[..., 65:]@self.matriz.T
        return torch.cat([A,B], dim=-1)

class BloqueConv(nn.Module):
    def __init__(self, entrada, salida, groups = 1):
        super().__init__()
        self.conv = nn.Conv2d(entrada, salida, kernel_size=(1,5), stride=(1,2), padding=(0,2), groups=groups)
        self.norm = nn.BatchNorm2d(salida)
        self.act = nn.PReLU()

    def forward(self, x):
        x = self.conv(x)
        x = self.norm(x)
        x = self.act(x)
        return(x)

class Vecinas(nn.Module):
    def __init__(self):
        super().__init__()
        self.u = nn.Unfold(kernel_size=(1,3), padding=(0,1))

    def forward(self, x):
        u = self.u(x)
        B,C,T,F = x.shape
        return u.reshape(B,3*C,T,F)

class Atencion(nn.Module):
    def __init__(self, canales):
        super().__init__()
        self.g = nn.GRU(canales, 2*canales, batch_first=True)
        self.l = nn.Linear(2*canales, canales)
        self.s = nn.Sigmoid()

    def forward(self, x):
        r = (x**2).mean(dim=-1).transpose(1,2)
        salida, ultimo = self.g(r)
        w = self.l(salida)
        w = self.s(w).transpose(1,2)
        w = w[..., None]
        return(x*w)

class BloqueGT(nn.Module):
    def __init__(self, dilatacion, canales = 8):
        super().__init__()
        self.canales = canales
        self.ventana = 3
        self.dilatacion = dilatacion
        self.vecinas = Vecinas()
        
        # Capa 1
        entrada, salida = 3*canales, 2*canales
        self.conv1 = nn.Conv2d(entrada, salida, kernel_size=1)
        self.norm1 = nn.BatchNorm2d(salida)
        self.act1 = nn.PReLU()
        
        # Capa 2
        entrada, salida = 2*canales, 2*canales
        self.conv2 = nn.Conv2d(entrada, salida, kernel_size=(3,3), padding=(0,1), dilation=(dilatacion, 1), groups=2*canales)
        self.norm2 = nn.BatchNorm2d(salida)
        self.act2 = nn.PReLU()

        # Capa 3
        entrada, salida = 2*canales, canales
        self.conv3 = nn.Conv2d(entrada, salida, kernel_size=1)
        self.norm3 = nn.BatchNorm2d(salida)
        self.atencion = Atencion(canales)
    
    def forward(self, X):
        B,C,T,F = X.shape
        a,b = X.chunk(2, dim = 1)
        x = self.vecinas(a)
        x = self.conv1(x)
        x = self.norm1(x)
        x = self.act1(x)
        x = nn.functional.pad(x,(0,0,(self.ventana-1)*self.dilatacion,0))
        x = self.conv2(x)
        x = self.norm2(x)
        x = self.act2(x)
        x = self.conv3(x)
        x = self.norm3(x)
        x = self.atencion(x)
        
        y = torch.stack([x,b], dim = 2)
        return y.reshape(B,C,T,F)

class Codificador(nn.Module):
    def __init__(self):
        super().__init__()
        self.vecinas = Vecinas()
        self.conv1 = BloqueConv(9,16)
        self.conv2 = BloqueConv(16,16,groups=2)
        self.b1 = BloqueGT(1)
        self.b2 = BloqueGT(2)
        self.b5 = BloqueGT(5)

    def forward(self, x):
        x = self.vecinas(x)
        x = self.conv1(x)
        x = self.conv2(x)
        x = self.b1(x)
        x = self.b2(x)
        x = self.b5(x)
        return x

class GRUAgrupada(nn.Module):
    def __init__(self, entrada, salida, bidireccional = False):
        super().__init__()
        self.g1 = nn.GRU(entrada//2, salida//2, batch_first=True, bidirectional=bidireccional)
        self.g2 = nn.GRU(entrada//2, salida//2, batch_first=True, bidirectional=bidireccional)

    def forward(self, x):
        a,b = x.chunk(2, dim = -1)
        a, _ = self.g1(a)
        b, _ = self.g2(b)
        return torch.cat([a,b], dim = -1)

if __name__ == "__main__":
    import os
    os.system('cls')
    m = Espectro()
    bandas = bandasERB()
    c = Codificador()
    audio = torch.randn(2, 128000)
    print(c(bandas(m(audio))).shape)                 # (2, 16, 500, 33)
    print(sum(p.numel() for p in c.parameters()))    # 7944

    g1 = GRUAgrupada(16, 8, bidireccional=True)
    print(g1(torch.randn(1000, 33, 16)).shape, sum(p.numel() for p in g1.parameters()))
    g2 = GRUAgrupada(16, 16)
    print(g2(torch.randn(66, 500, 16)).shape, sum(p.numel() for p in g2.parameters()))
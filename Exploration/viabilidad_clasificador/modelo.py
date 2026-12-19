"""Modelos: red pequeña convolucional-recurrente (prueba 1) y GTCRN preentrenado como detector (prueba 3).

PROTOTIPO DE VIABILIDAD: rama claude/viabilidad-clasificador, no se fusiona a main.
"""
import urllib.request

import numpy as np
import torch
import torch.nn as nn

import config as C


def ventana(device):
    return torch.hann_window(C.N_FFT, device=device).pow(0.5)   # la de GTCRN


def stft(x):
    """x: (B, N) -> complejo (B, F, T), mismo encuadre que GTCRN (center=True)."""
    return torch.stft(x, C.N_FFT, C.HOP, C.N_FFT, ventana(x.device), return_complex=True)


def banco_mel(n_mel=C.N_MEL, n_fft=C.N_FFT, fs=C.FS):
    """Filtros triangulares en escala mel (HTK), (n_mel, n_fft//2+1)."""
    mel = lambda f: 2595 * np.log10(1 + f / 700)
    hz = lambda m: 700 * (10 ** (m / 2595) - 1)
    puntos = hz(np.linspace(mel(0), mel(fs / 2), n_mel + 2))
    freqs = np.linspace(0, fs / 2, n_fft // 2 + 1)
    fb = np.zeros((n_mel, len(freqs)), np.float32)
    for i in range(n_mel):
        a, b, c = puntos[i:i + 3]
        fb[i] = np.clip(np.minimum((freqs - a) / (b - a), (c - freqs) / (c - b)), 0, None)
    return torch.from_numpy(fb)


class CRNN(nn.Module):
    """log-mel (64) -> 3 bloques convolucionales -> GRU unidireccional -> probabilidad de habla por cuadro.
    Las convoluciones ven 1 cuadro hacia adelante cada una (3 en total, 48 ms); el GRU solo ve el pasado."""

    def __init__(self):
        super().__init__()
        self.register_buffer("mel", banco_mel())
        self.norm = nn.BatchNorm2d(1)
        bloques, c_in = [], 1
        for c_out in (16, 32, 32):
            bloques += [nn.Conv2d(c_in, c_out, 3, padding=1), nn.BatchNorm2d(c_out), nn.ReLU(), nn.MaxPool2d((1, 2))]
            c_in = c_out
        self.conv = nn.Sequential(*bloques)
        self.gru = nn.GRU(32 * (C.N_MEL // 8), 64, batch_first=True)
        self.salida = nn.Linear(64, 1)

    def caracteristicas(self, x):
        p = stft(x).abs() ** 2                       # (B, F, T)
        m = torch.einsum("mf,bft->btm", self.mel, p)  # (B, T, M)
        return torch.log(m + 1e-8)

    def forward(self, x):
        """x: (B, N) audio a 16 kHz -> logits (B, T)."""
        f = self.norm(self.caracteristicas(x).unsqueeze(1))   # (B, 1, T, M)
        h = self.conv(f)                                       # (B, 32, T, M/8)
        h = h.permute(0, 2, 1, 3).flatten(2)                   # (B, T, 256)
        h, _ = self.gru(h)
        return self.salida(h).squeeze(-1)


class GTCRNClasificador(nn.Module):
    """Clasificador con la estructura de GTCRN (Rong et al., 2024): bandas ERB, SFE, codificador con GT-Conv
    y atención temporal (TRA) y dos DPGRNN (GRU agrupado de doble vía: intra-cuadro bidireccional sobre las
    33 bandas, inter-cuadro unidireccional en el tiempo). En lugar del decodificador y la máscara, una salida
    por cuadro (16 canales x 33 bandas -> 64 -> 1). Causal, como GTCRN: solo ve el pasado.
    preentrenado=True copia los pesos de DNS3 en todo lo que comparte con GTCRN."""

    def __init__(self, preentrenado=False):
        super().__init__()
        from gtcrn import DPGRNN, ERB, SFE, Encoder
        self.erb = ERB(65, 64)
        self.sfe = SFE(3, 1)
        self.encoder = Encoder()
        self.dpgrnn1 = DPGRNN(16, 33, 16)
        self.dpgrnn2 = DPGRNN(16, 33, 16)
        self.salida = nn.Sequential(nn.Linear(16 * 33, 64), nn.ReLU(), nn.Linear(64, 1))
        if preentrenado:
            estado = cargar_gtcrn("cpu").state_dict()
            propio = {k: v for k, v in estado.items() if k.split(".")[0] in ("erb", "sfe", "encoder", "dpgrnn1", "dpgrnn2")}
            faltan = self.load_state_dict(propio, strict=False).missing_keys
            assert all(k.startswith("salida") for k in faltan), faltan

    def forward(self, x):
        """x: (B, N) audio a 16 kHz -> logits (B, T), mismo encuadre que la CRNN."""
        X = stft(x)                                                   # (B, F, T)
        mag = (X.real ** 2 + X.imag ** 2 + 1e-12).sqrt()
        f = torch.stack([mag, X.real, X.imag], dim=1).transpose(2, 3)  # (B, 3, T, 257)
        f = self.sfe(self.erb.bm(f))                                  # (B, 9, T, 129)
        f, _ = self.encoder(f)                                        # (B, 16, T, 33)
        f = self.dpgrnn2(self.dpgrnn1(f))                             # (B, 16, T, 33)
        f = f.permute(0, 2, 1, 3).flatten(2)                          # (B, T, 528)
        return self.salida(f).squeeze(-1)


def parametros(m):
    return sum(p.numel() for p in m.parameters() if p.requires_grad)

# ---------------------------------------------------------------- GTCRN (prueba 3)

def cargar_gtcrn(device):
    """GTCRN de Rong et al. (2024), pesos públicos entrenados con DNS3 (licencia MIT; gtcrn.py es del autor original)."""
    from gtcrn import GTCRN
    if not C.GTCRN_CKPT.exists():
        C.GTCRN_CKPT.parent.mkdir(parents=True, exist_ok=True)
        print(f"Descargando pesos de GTCRN a {C.GTCRN_CKPT}")
        urllib.request.urlretrieve(C.GTCRN_URL, C.GTCRN_CKPT)
    m = GTCRN().to(device).eval()
    estado = torch.load(C.GTCRN_CKPT, map_location=device, weights_only=True)
    m.load_state_dict(estado["model"] if "model" in estado else estado)
    return m


@torch.no_grad()
def puntaje_gtcrn(m, x):
    """Puntaje por cuadro a partir de la máscara de GTCRN: ganancia (dB) entre la señal mejorada y la
    ruidosa. Donde solo hay ruido, GTCRN atenúa mucho (ganancia muy negativa); donde hay habla, poco.
    Hipótesis del equipo por validar: que esto sirva para decidir habla/ruido."""
    X = stft(x)                                               # (B, F, T)
    Y = m(torch.view_as_real(X))                              # (B, F, T, 2)
    e_x = (X.abs() ** 2).sum(1)
    e_y = (Y ** 2).sum(-1).sum(1)
    g = 10 * torch.log10((e_y + 1e-10) / (e_x + 1e-10))      # (B, T)
    return nn.functional.avg_pool1d(g.unsqueeze(1), 3, 1, 1, count_include_pad=False).squeeze(1)

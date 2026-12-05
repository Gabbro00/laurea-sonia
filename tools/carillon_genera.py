"""Carillon originale a tempo di valzer per l'invito di laurea.
Composizione e sintesi originali (nessun campione esterno)."""
import numpy as np
from scipy.signal import fftconvolve, butter, sosfilt
import wave, sys

SR = 44100
BPM = 88
BEAT = 60 / BPM
rng = np.random.default_rng(7)

def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)

def tine(midi, vel, dur):
    """Lamella di carillon: fondamentale + parziali metalliche + 'tic' d'attacco."""
    f = mtof(midi) * 2 ** (rng.uniform(-2, 2) / 1200)
    n = int(SR * dur)
    t = np.arange(n) / SR
    # decadimento più lungo per le note gravi
    tau = 1.6 * (440 / max(f, 200)) ** 0.35
    env = np.exp(-t / tau)
    att = np.minimum(1, t / 0.002)
    sig = np.sin(2 * np.pi * f * t) * env
    sig += 0.22 * np.sin(2 * np.pi * f * 2.0 * t + 0.3) * np.exp(-t / (tau * 0.35))
    sig += 0.10 * np.sin(2 * np.pi * f * 4.16 * t + 1.1) * np.exp(-t / 0.12)
    sig += 0.05 * np.sin(2 * np.pi * f * 6.9 * t) * np.exp(-t / 0.05)
    click = rng.normal(0, 1, n) * np.exp(-t / 0.0025) * 0.04
    return (sig * att + click) * vel

# accordi: (radice midi, minore?)
CH = {'C': (48, False), 'Am': (45, True), 'F': (53, False), 'G': (43 + 12, False),
      'Dm': (50, True), 'Em': (52, True), 'G7': (43 + 12, False)}

def arp(ch):
    r, mi = CH[ch]
    third = 15 if mi else 16
    return [r, r + 7, r + third, r + 7, r + 12, r + 7]

# melodia: lista di battute, ognuna (accordo, [(midi, durata in quarti), ...])
A = [('C', [(79, 2), (76, 1)]), ('Am', [(81, 1), (79, 1), (76, 1)]),
     ('F', [(77, 2), (81, 1)]), ('G', [(79, 3)]),
     ('C', [(84, 2), (83, 1)]), ('Am', [(81, 1), (79, 1), (81, 1)]),
     ('G7', [(77, 1), (76, 1), (74, 1)]), ('C', [(72, 3)])]
A2 = A[:4] + [('C', [(88, 2), (86, 1)]), ('F', [(84, 1), (81, 1), (77, 1)]),
              ('G', [(79, 2), (74, 1)]), ('C', [(84, 3)])]
B = [('Am', [(88, 2), (84, 1)]), ('Em', [(83, 2), (79, 1)]),
     ('F', [(81, 2), (84, 1)]), ('C', [(79, 3)]),
     ('Dm', [(77, 1), (81, 1), (86, 1)]), ('C', [(88, 1), (84, 1), (79, 1)]),
     ('G', [(81, 1), (83, 1), (86, 1)]), ('G', [(79, 3)])]
INTRO = [('C', []), ('C', [])]
SONG = INTRO + A + A2 + B + A2

bar_len = 3 * BEAT
total = len(SONG) * bar_len + 4.0
L = np.zeros(int(SR * total) + SR)
R = np.zeros_like(L)

def add(midi, vel, t0, dur=3.2):
    s = tine(midi, vel, dur)
    i = int(SR * max(0, t0 + rng.normal(0, 0.004)))
    pan = np.clip((midi - 48) / 48, 0, 1) * 0.6 + 0.2   # gravi a sinistra, acuti a destra
    L[i:i + len(s)] += s * np.cos(pan * np.pi / 2)
    R[i:i + len(s)] += s * np.sin(pan * np.pi / 2)

t = 0.0
for k, (ch, mel) in enumerate(SONG):
    # accompagnamento: arpeggio di crome
    for j, m in enumerate(arp(ch)):
        add(m, (0.20 if j == 0 else 0.11) * rng.uniform(0.9, 1.05), t + j * BEAT / 2, 2.6)
    # melodia
    tt = t
    for m, d in mel:
        add(m, 0.42 * rng.uniform(0.92, 1.05), tt, 3.4)
        tt += d * BEAT
    t += bar_len
# accordo finale
for m in (60, 67, 76, 84):
    add(m, 0.3, t, 4.0)

# riverbero: risposta all'impulso sintetica (rumore che decade, filtrato)
ir_len = int(SR * 2.4)
ti = np.arange(ir_len) / SR
sos = butter(2, 3500, 'low', fs=SR, output='sos')
irL = sosfilt(sos, rng.normal(0, 1, ir_len)) * np.exp(-ti / 0.55)
irR = sosfilt(sos, rng.normal(0, 1, ir_len)) * np.exp(-ti / 0.55)
irL /= np.sqrt(np.sum(irL ** 2)); irR /= np.sqrt(np.sum(irR ** 2))
wetL = fftconvolve(L, irL)[:len(L)]
wetR = fftconvolve(R, irR)[:len(R)]
outL = L * 0.8 + wetL * 0.35
outR = R * 0.8 + wetR * 0.35

end = int(SR * (t + 4.0))
out = np.stack([outL[:end], outR[:end]], axis=1)
# tono più morbido
out = sosfilt(butter(1, 7000, 'low', fs=SR, output='sos'), out, axis=0)
# dissolvenze
fi = int(SR * 0.05); fo = int(SR * 2.5)
out[:fi] *= np.linspace(0, 1, fi)[:, None]
out[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 2
out /= np.max(np.abs(out)) / 0.89

pcm = (out * 32767).astype('<i2')
with wave.open(sys.argv[1], 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print('durata', round(len(out) / SR, 1), 's')

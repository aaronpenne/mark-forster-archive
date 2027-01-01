"""The sound: a soft pen under each stroke, and nothing else."""
import wave
import numpy as np
from scipy.signal import butter, sosfilt

RATE = 44100
band = lambda x, kind, f, order=2: sosfilt(butter(order, f, kind, fs=RATE, output='sos'), x, axis=0)


def pen(marks, total):
    """Friction that swells and fades with the speed of the pen, and a faint touch as it lands."""
    rng = np.random.default_rng(1); n = int(total * RATE); env, touch = np.zeros(n), np.zeros(n)
    for m in marks:
        i, k = int(m['t'] * RATE), max(1500, int(m['d'] * RATE)); k = min(k, n - i)
        if k < 100: continue
        u = np.arange(k) / RATE; turns = max(1, round(m['d'] * 11)); knots = rng.uniform(.35, 1, turns + 2)
        env[i:i + k] = np.maximum(env[i:i + k], np.interp(u, np.linspace(0, k / RATE, turns + 2), knots) * (1 if m['kind'] == 'ink' else .7))
        j = min(1800, n - i); touch[i:i + j] += np.sin(6.28 * 150 * np.arange(j) / RATE) * np.exp(-np.arange(j) / 350) * np.minimum(1, np.arange(j) / 90) * rng.uniform(.5, 1)
    env = band(env, 'lowpass', 16, 1); x = rng.normal(0, 1, n); x = band(band(x, 'highpass', 450, 1), 'lowpass', 1700)
    x /= x.std(); return x * env + touch * .5


def write(path, marks, total):
    p = pen(marks, total); p *= 10 ** (-42 / 20) / np.sqrt((p[np.abs(p) > 1e-4] ** 2).mean())
    with wave.open(path, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes((np.clip(p, -1, 1) * 32767).astype('<i2').tobytes())

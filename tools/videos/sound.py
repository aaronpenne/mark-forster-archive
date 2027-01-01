"""The sound: a soft pen under each stroke, over a slow, quiet piano. The piano notes in piano/ are recordings of a real one."""
import os, subprocess, wave
import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

HERE, RATE = os.path.dirname(os.path.abspath(__file__)), 44100
NAMES = {0: 'C', 3: 'D%23', 6: 'F%23', 9: 'A'}
# One bar each, as MIDI notes: the bass, the chord played one note at a time, and a note or two of tune.
BARS = [(41, (57, 60, 64), (67,)), (40, (55, 60, 64), (72, 67)), (38, (57, 60, 65), (64,)), (45, (55, 60, 64), (69,)),
        (46, (57, 62, 65), (72,)), (45, (57, 60, 65), (69, 67)), (43, (58, 62, 65), (69,)), (36, (55, 60, 65), (67, 64))]
LAST = (41, (53, 60, 67, 69), ())
band = lambda x, kind, f, order=2: sosfilt(butter(order, f, kind, fs=RATE, output='sos'), x, axis=0)


def sample(note, cache={}):
    """A recorded note, moved by a semitone at most."""
    if note not in cache:
        near = min((n for n in range(21, 109) if n % 12 in NAMES), key=lambda n: abs(n - note))
        raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', f'{HERE}/piano/{NAMES[near % 12].replace("%23", "s")}{near // 12 - 1}.ogg', '-f', 'f32le', '-ac', '2', '-ar', str(RATE), '-'], capture_output=True, check=True).stdout
        x = np.frombuffer(raw, '<f4').reshape(-1, 2); at = np.arange(0, len(x) - 1, 2 ** ((note - near) / 12))
        cache[note] = np.stack([np.interp(at, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1)
    return cache[note]


def piano(total):
    rng, o = np.random.default_rng(4), np.zeros((int((total + 8) * RATE), 2)); n = max(2, round((total - 5) / 4.2)); bar = (total - 5) / n
    def play(note, t, vol, length):
        x = sample(note); m = min(len(x), int(length * RATE)); i = int((t + abs(rng.normal(0, .018))) * RATE); m = min(m, len(o) - i)
        o[i:i + m] += x[:m] * (vol * rng.uniform(.88, 1.1) * np.minimum(1, np.arange(m)[::-1] / (.7 * RATE)))[:, None]
    for b in range(n + 1):
        bass, chord, tune = BARS[b % 8] if b < n else LAST; t = .3 + b * bar; beat = bar / 4
        play(bass, t, .8, bar * 1.3 if b < n else 6)
        for j, c in enumerate(chord): play(c, t + (beat * (.5 + j * (1 if b % 2 else .5)) if b < n else .12 * (j + 1)), .55, bar * 1.1 if b < n else 6)
        for j, c in enumerate(tune): play(c, t + beat * (2.5 + j), .62, bar)
    o = band(o, 'lowpass', 3200); tail = rng.normal(0, 1, (int(2.6 * RATE), 2)) * np.exp(-np.arange(int(2.6 * RATE)) / (.55 * RATE))[:, None]
    tail = band(tail, 'bandpass', (200, 2500)); tail /= np.sqrt((tail ** 2).sum(0)); o = o + .35 * fftconvolve(o, tail, axes=0)[:len(o)]
    o = o[:int(total * RATE)]; s = np.arange(len(o)) / RATE; return o * (np.minimum(1, s / 1.2) * np.clip((total - s) / 2.5, 0, 1))[:, None]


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
    p, m = pen(marks, total), piano(total); loud = lambda a: np.sqrt((a ** 2).mean())
    p *= 10 ** (-45 / 20) / loud(p[np.abs(p) > 1e-4]); m *= 10 ** (-33 / 20) / loud(m); o = np.clip(m + p[:, None], -1, 1)
    with wave.open(path, 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(RATE); w.writeframes((o * 32767).astype('<i2').tobytes())

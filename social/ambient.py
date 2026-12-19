#!/usr/bin/env python3
"""Generate an original, copyright-free ambient music bed (stereo WAV).

Warm pad chords + a few soft bell notes + reverb, all synthesised from scratch.
Each lesson id picks its own key, progression and melody, so tracks vary.

Usage: python3 social/ambient.py <seed> <seconds> <out.wav>
"""
import sys
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, fftconvolve

SR = 44100

# progressions as scale degrees in a major key (I, vi, IV, V, iii, ii)
CHORDS = {
    "I": [0, 4, 7, 11], "ii": [2, 5, 9, 12], "iii": [4, 7, 11, 14],
    "IV": [5, 9, 12, 16], "V": [7, 11, 14, 17], "vi": [9, 12, 16, 19],
}
PROGRESSIONS = [
    ["I", "vi", "IV"], ["IV", "I", "V"], ["vi", "IV", "I"],
    ["I", "iii", "IV"], ["ii", "V", "I"], ["I", "IV", "vi"],
]
PENTATONIC = [0, 2, 4, 7, 9, 12, 14, 16]
KEYS = [-5, -3, -2, 0, 2, 3]          # semitones from C3 (G2 … D#3)


def hz(semis_from_c3):
    return 130.81 * 2 ** (semis_from_c3 / 12)


def pad_voice(f, n, rng):
    t = np.arange(n) / SR
    out = np.zeros(n)
    for det in (-4, 0, 4):           # cents, gentle chorus
        ff = f * 2 ** (det / 1200)
        ph = rng.uniform(0, 2 * np.pi)
        lfo = 1 + 0.002 * np.sin(2 * np.pi * rng.uniform(0.1, 0.25) * t)
        out += np.sin(2 * np.pi * ff * lfo * t + ph)
        out += 0.25 * np.sin(4 * np.pi * ff * t + ph)      # soft 2nd harmonic
    return out


def envelope(n, attack, release):
    e = np.ones(n)
    a, r = int(attack * SR), int(release * SR)
    e[:a] = np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    e[-r:] *= np.cos(np.linspace(0, np.pi / 2, r)) ** 2
    return e


def bell(f, n):
    t = np.arange(n) / SR
    env = np.exp(-t * 2.2) * (1 - np.exp(-t * 200))
    return env * (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * f * 2.01 * t) + 0.1 * np.sin(2 * np.pi * f * 3.98 * t))


def reverb(x, rng, seconds=3.0):
    n = int(seconds * SR)
    t = np.arange(n) / SR
    ir = rng.standard_normal((2, n)) * np.exp(-t * 2.3)
    ir[:, : int(0.02 * SR)] = 0
    wet = np.stack([fftconvolve(x, ir[c])[: len(x)] for c in range(2)])
    return wet / (np.abs(wet).max() + 1e-9)


def generate(seed, seconds):
    rng = np.random.default_rng(seed)
    key = KEYS[seed % len(KEYS)]
    prog = PROGRESSIONS[(seed // len(KEYS)) % len(PROGRESSIONS)]
    total = int(seconds * SR)
    # Longer pieces (story videos) cycle the progression so chords keep changing every ~3 s.
    prog = prog * max(1, round(seconds / (3 * len(prog))))
    seg = total // len(prog)
    overlap = int(1.5 * SR)
    pad = np.zeros(total + overlap)
    for i, name in enumerate(prog):
        start = i * seg
        n = seg + overlap
        chord = np.zeros(n)
        for deg in CHORDS[name]:
            chord += pad_voice(hz(key + deg), n, rng)
        chord += 0.6 * pad_voice(hz(key + CHORDS[name][0] - 12), n, rng)   # bass
        pad[start:start + n] += chord * envelope(n, 1.2, 1.5)
    pad = pad[:total]
    pad = sosfilt(butter(2, 1400, "low", fs=SR, output="sos"), pad)

    mel = np.zeros(total)
    n_bells = max(5, round(seconds * 5 / 12))
    times = np.sort(rng.uniform(1.5, seconds - 2.5, size=n_bells))
    notes = rng.choice(PENTATONIC, size=n_bells)
    for tt, deg in zip(times, notes):
        s = int(tt * SR)
        n = min(int(3 * SR), total - s)
        mel[s:s + n] += bell(hz(key + 24 + deg), n)

    pad /= np.abs(pad).max() + 1e-9
    mel /= np.abs(mel).max() + 1e-9
    dry = 0.8 * pad + 0.35 * mel
    wet = reverb(dry, rng)
    pan = np.array([[1.0], [0.92]])
    mix = 0.55 * dry * pan + 0.6 * wet
    mix *= envelope(total, 1.5, 2.0)
    mix /= np.abs(mix).max() + 1e-9
    return (mix * 0.5).T.astype(np.float32)      # peak ≈ -6 dBFS


if __name__ == "__main__":
    seed, secs, out = int(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
    wavfile.write(out, SR, generate(seed, secs))
    print(out)

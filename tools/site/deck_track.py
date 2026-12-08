# OUTIL DU SITE : compose la piste de la platine du site (clips/deck.m4a) et sa forme d onde.
#   python tools/site/deck_track.py deck.wav deck.json ; puis ffmpeg -i deck.wav -c:a aac -b:a 72k site/clips/deck.m4a
#   (wf.json, utilisé par site.js et make_og.py, se calcule depuis deck.wav : voir la session du 08/12)
# Piste de démo originale pour la platine du site : 125 BPM, La mineur (8A), 88 mesures, 8 parties = 8 pads.
import numpy as np, wave, json, sys
SR = 44100; BPM = 125; BEAT = 60 / BPM; BAR = 4 * BEAT
PARTS = [9, 8, 12, 14, 8, 11, 13, 13]           # mesures par pad A..H
NB = sum(PARTS); N = int(NB * BAR * SR) + SR
out = np.zeros(N); rng = np.random.default_rng(7)
def at(b): return int(b * BEAT * SR)
def add(sig, start, g=1.0):
    e = min(N, start + len(sig)); out[start:e] += g * sig[:e - start]
t = lambda d: np.arange(int(d * SR)) / SR
def kick():
    x = t(.32); f = 48 + 110 * np.exp(-x * 28); ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-x * 9) * 1.0
def hat(o=False):
    x = t(.18 if o else .05); n = rng.standard_normal(len(x)); n = np.diff(n, prepend=0); n = np.diff(n, prepend=0)
    return n * np.exp(-x * (18 if o else 70)) * .12
def clap():
    x = t(.22); n = rng.standard_normal(len(x)); n = n - np.convolve(n, np.ones(8) / 8, 'same')
    env = np.exp(-x * 22) + .6 * np.exp(-((x - .012) * 300) ** 2) + .5 * np.exp(-((x - .024) * 300) ** 2)
    return n * env * .35
def note(freq, dur, kind='saw', cut=1.0):
    x = t(dur); ph = (freq * x) % 1
    s = (2 * ph - 1) if kind == 'saw' else np.sin(2 * np.pi * freq * x) if kind == 'sine' else (np.abs(4 * ph - 2) - 1)
    if kind == 'saw':   # filtre passe-bas simple
        k = max(1, int(30 / cut)); s = np.convolve(s, np.ones(k) / k, 'same')
    a = np.minimum(1, x / .005); r = np.minimum(1, (dur - x) / .03).clip(0, 1)
    return s * a * r
hz = lambda m: 440 * 2 ** ((m - 69) / 12)
PROG = [45, 41, 36, 43]                            # La, Fa, Do, Sol (basses)
CH = [[57, 60, 64], [53, 57, 60], [52, 55, 60], [55, 59, 62]]
starts = np.cumsum([0] + PARTS)
def part_of(bar): return int(np.searchsorted(starts, bar, side='right') - 1)
for bar in range(NB):
    p = part_of(bar); b0 = bar * 4; root = PROG[(bar // 2) % 4]; chord = CH[(bar // 2) % 4]
    fade = 1 - (bar - starts[7]) / PARTS[7] * .8 if p == 7 else 1
    kick_on = p in (0, 1, 2, 3, 5, 6, 7) and not (p == 5 and bar - starts[5] < 3)
    for k in range(4):
        if kick_on: add(kick(), at(b0 + k), .9 * fade)
        add(hat(), at(b0 + k + .5), (.6 if p in (0, 7) else 1) * fade)
        if p in (2, 3, 6): add(hat(), at(b0 + k + .25), .35); add(hat(), at(b0 + k + .75), .35)
        if p in (2, 3, 6) and k in (1, 3): add(clap(), at(b0 + k))
        if p in (1, 2, 3, 5, 6):
            add(note(hz(root), BEAT * .42, 'saw', .6 if p == 1 else 1), at(b0 + k + .5), .28)
    if p in (2, 3, 6):          # arpège
        for k in range(8):
            m = chord[k % 3] + (12 if k >= 4 else 0)
            add(note(hz(m + 12), BEAT * .4, 'tri'), at(b0 + k * .5), .07 if p != 3 else .09)
    if p in (3, 4, 6):          # nappe
        for m in chord: add(note(hz(m), BAR * .98, 'sine'), at(b0), .05 if p != 4 else .08)
    if p == 4:
        for k in range(8): add(note(hz(chord[k % 3] + 12), BEAT * .45, 'sine'), at(b0 + k * .5), .06)
    if p == 5 and bar - starts[5] >= PARTS[5] - 4:   # montée
        x = t(BAR); n = rng.standard_normal(len(x)); prog = (bar - (starts[6] - 4) + x / BAR) / 4
        add(n * prog * .08, at(b0))
out = out[:int(NB * BAR * SR)]
out = np.tanh(out * 1.2) * .89
pcm = (out * 32767).astype(np.int16)
with wave.open(sys.argv[1], 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
# forme d'onde : 220 colonnes, crête et énergie
cols = 220; seg = len(out) // cols
pk = [float(np.abs(out[i*seg:(i+1)*seg]).max()) for i in range(cols)]
rm = [float(np.sqrt((out[i*seg:(i+1)*seg] ** 2).mean())) for i in range(cols)]
m = max(pk); json.dump({"peak": [round(v / m * 99) for v in pk], "rms": [round(v / m * 99) for v in rm],
  "bars": NB, "parts": PARTS, "dur": round(NB * BAR, 2)}, open(sys.argv[2], 'w'))
print(NB, NB * BAR)

"""OUTIL DE DÉVELOPPEMENT : voix off, musique et bruitages des vidéos 1.4.5 (V01).

Voix : Kokoro (modèle libre Apache-2.0, kokoro-onnx), voix « af_heart », débit 1,08. Les fichiers du
modèle (~330 Mo) sont pris dans ~/.cache/djsync_voice (téléchargés depuis les releases GitHub de
kokoro-onnx s'ils manquent). Chaque réplique est synthétisée une fois et gardée en cache.
Musique : deep house de synthèse (aucune licence), baissée sous la voix. Bruitages : clic, pop, souffle,
ding, discrets (−24 dB environ sous la voix) et baissés encore quand la voix parle.

    python tools/tour_voice.py mix video.mp4 video.mp4.voice.json out.mp4 [--music-offset s] [--no-music]
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

SR = 24000
CACHE = Path.home() / ".cache" / "djsync_voice"
VOICE, SPEED = "af_heart", 1.08
# 1.4.5 (V01 v4) : moteur de la voix. « kokoro » (hors ligne) ou « edge » (voix neuronales Microsoft Edge, en
# ligne, horodatage exact de chaque mot ; VOICE = « en-US-AndrewNeural »…, SPEED = débit, 1.0 = normal)
ENGINE = "kokoro"
RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
_kokoro: Any = None


def _model() -> Any:
    global _kokoro
    if _kokoro is None:
        from kokoro_onnx import Kokoro

        CACHE.mkdir(parents=True, exist_ok=True)
        for name in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
            if not (CACHE / name).is_file():
                urllib.request.urlretrieve(RELEASE + name, CACHE / name)
        _kokoro = Kokoro(str(CACHE / "kokoro-v1.0.onnx"), str(CACHE / "voices-v1.0.bin"))
    return _kokoro


def line(text: str) -> Tuple[Path, float]:
    """Réplique synthétisée (wav mono 24 kHz, silences coupés) et sa durée."""
    import soundfile as sf

    h = hashlib.md5(f"{ENGINE}|{VOICE}|{SPEED}|{text}".encode()).hexdigest()[:16] if ENGINE != "kokoro" else \
        hashlib.md5(f"{VOICE}|{SPEED}|{text}".encode()).hexdigest()[:16]
    path = CACHE / "lines" / f"{h}.wav"
    if not path.is_file() and ENGINE == "edge":
        _edge_line(text, path)
    elif not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        a, _sr = _model().create(text, voice=VOICE, speed=SPEED, lang="en-us")
        nz = np.where(np.abs(a) > 0.01)[0]
        if nz.size:
            a = a[max(nz[0] - 200, 0):nz[-1] + 500]
        sf.write(str(path), a, SR)
    info = sf.info(str(path))
    return path, info.frames / info.samplerate


def voice_len(key: str, text: str) -> float:
    return line(text)[1]


def _edge_line(text: str, path: Path) -> None:
    """Voix Edge : audio et instants des mots (WordBoundary), silences de début et de fin coupés ; les mots
    sont gardés dans <réplique>.words.json, recalés sur les mots du texte."""
    import asyncio

    import os

    import certifi
    import soundfile as sf

    bundle = os.environ.get("DJSYNC_CA_BUNDLE") or os.environ.get("SSL_CERT_FILE")
    if bundle and Path(bundle).is_file():             # proxy d'entreprise : son certificat (lu à l'import d'edge_tts)
        certifi.where = lambda: bundle
    import edge_tts
    rate = f"{int(round((SPEED - 1) * 100)):+d}%"
    mp3, marks = bytearray(), []

    async def run() -> None:
        com = edge_tts.Communicate(text, VOICE, rate=rate, boundary="WordBoundary")
        async for ch in com.stream():
            if ch["type"] == "audio":
                mp3.extend(ch["data"])
            elif ch["type"] == "WordBoundary":
                marks.append((ch["text"], ch["offset"] / 1e7, (ch["offset"] + ch["duration"]) / 1e7))

    asyncio.run(run())
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = path.with_suffix(".mp3")
    raw.write_bytes(bytes(mp3))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-ac", "1", "-ar", str(SR), str(path)], check=True)
    raw.unlink()
    a, _sr = sf.read(str(path), dtype="float32")
    nz = np.where(np.abs(a) > 0.01)[0]
    lead = max(nz[0] - 200, 0) if nz.size else 0
    if nz.size:
        a = a[lead:nz[-1] + 500]
    sf.write(str(path), a, SR)
    shift = lead / SR
    words = text.split()
    out: List[Tuple[str, float, float]] = []
    j = 0
    for w in words:                                   # un mot du texte = un ou plusieurs repères Edge
        clean = "".join(c for c in w if c.isalnum()).lower()
        if j >= len(marks):
            break
        s0, e0 = marks[j][1], marks[j][2]
        got = "".join(c for c in marks[j][0] if c.isalnum()).lower()
        j += 1
        while j < len(marks) and len(got) < len(clean) and clean.startswith(got):
            got += "".join(c for c in marks[j][0] if c.isalnum()).lower()
            e0 = marks[j][2]
            j += 1
        out.append((w, round(max(0.0, s0 - shift), 3), round(max(0.0, e0 - shift), 3)))
    if len(out) == len(words):
        path.with_suffix(".words.json").write_text(json.dumps(out), encoding="utf-8")


# ============================================================================ horodatage des mots (V01 v3)
_STOP = ",;:.!?—"


def _weight(word: str) -> float:
    """Poids d'un mot dans le temps parlé : nombre de phonèmes (Kokoro), à défaut de lettres."""
    clean = "".join(c for c in word if c.isalnum() or c in "'-")
    if not clean:
        return 0.5
    try:
        n = len([c for c in _model().tokenizer.phonemize(clean, "en-us") if c not in "ˈˌ "])
    except Exception:  # noqa: BLE001
        n = len(clean)
    return max(1.0, float(n)) + 1.5


def _pauses(a: np.ndarray, min_len: float = 0.06) -> List[Tuple[float, float]]:
    """Silences à l'intérieur de la réplique : (début, fin) en secondes."""
    hop = int(0.01 * SR)
    rms = np.array([float(np.sqrt(np.mean(a[i:i + hop] ** 2))) for i in range(0, max(0, a.size - hop), hop)])
    if rms.size == 0:
        return []
    quiet = rms < max(0.006, float(np.percentile(rms, 90)) * 0.06)
    out, start = [], None
    for i, q in enumerate(quiet):
        if q and start is None:
            start = i
        elif not q and start is not None:
            if (i - start) * 0.01 >= min_len and start > 3:
                out.append((start * 0.01, i * 0.01))
            start = None
    return out


def word_times(text: str) -> List[Tuple[str, float, float]]:
    """Mots de la réplique avec leur début et leur fin (s, depuis le début de l'audio). Le modèle Kokoro ne
    donne pas l'horodatage : les pauses de l'audio calent les fins de proposition (virgule, point), le reste
    est réparti selon le nombre de phonèmes de chaque mot. Gardé en cache à côté de la réplique."""
    import soundfile as sf

    path, dur = line(text)
    cache = path.with_suffix(".words.json")
    if cache.is_file():
        return [tuple(w) for w in json.loads(cache.read_text(encoding="utf-8"))]
    words = text.split()
    chunks: List[List[int]] = [[]]
    for i, w in enumerate(words):
        chunks[-1].append(i)
        if w[-1] in _STOP and i < len(words) - 1:
            chunks.append([])
    a, _sr = sf.read(str(path), dtype="float32")
    gaps = _pauses(a)
    bounds: List[Tuple[float, float]]
    bounds: List[Tuple[float, float]] = [(0.0, dur)]
    if len(chunks) > 1:
        cw = [sum(_weight(words[i]) for i in c) for c in chunks]
        total = sum(cw)
        want = [dur * sum(cw[:k + 1]) / total for k in range(len(chunks) - 1)]
        # chaque fin de proposition prend une pause (dans l'ordre), au plus près de sa place attendue ; les
        # longues pauses sont préférées ; sans pause convenable, la place attendue (pénalité)
        K, G = len(want), len(gaps)
        INF = float("inf")
        best: Dict[Tuple[int, int], Tuple[float, Any]] = {}

        def cost(k: int, j: int) -> float:
            if j < 0:
                return 0.6
            g = gaps[j]
            return abs((g[0] + g[1]) / 2 - want[k]) - 1.5 * min(0.3, g[1] - g[0])

        def solve(k: int, last: int) -> Tuple[float, List[int]]:
            if k == K:
                return 0.0, []
            if (k, last) in best:
                return best[(k, last)]
            opts = [(cost(k, -1) + solve(k + 1, last)[0], [-1] + solve(k + 1, last)[1])]
            for j in range(last + 1, G):
                c, rest = solve(k + 1, j)
                opts.append((cost(k, j) + c, [j] + rest))
            best[(k, last)] = min(opts, key=lambda o: o[0]) if opts else (INF, [])
            return best[(k, last)]

        picks = solve(0, -1)[1]
        edges = [0.0]
        for k, j in enumerate(picks):
            edges += [gaps[j][0], gaps[j][1]] if j >= 0 else [want[k], want[k]]
        edges.append(dur)
        bounds = [(edges[2 * k], edges[2 * k + 1]) for k in range(len(chunks))]
    out: List[Tuple[str, float, float]] = []
    for c, (s, e) in zip(chunks, bounds):
        ws = [_weight(words[i]) for i in c]
        t, total = s, sum(ws)
        for i, w in zip(c, ws):
            d = (e - s) * w / total
            out.append((words[i], round(t, 3), round(t + d, 3)))
            t += d
    cache.write_text(json.dumps(out), encoding="utf-8")
    return out


# ============================================================================ sons de synthèse
_rng = np.random.default_rng(11)


def _f(m: float) -> float:
    return 440 * 2 ** ((m - 69) / 12)


def music(seconds: float, bpm: float = 120.0) -> np.ndarray:
    """Deep house instrumentale : kick, charleston, basse, nappe (La mineur, 4 accords)."""
    from scipy.signal import lfilter

    n = int(seconds * SR)
    out = np.zeros(n, np.float32)
    beat = 60 / bpm

    def add(sig: np.ndarray, start: float, g: float) -> None:
        s = int(start * SR)
        e = min(n, s + len(sig))
        if s < n:
            out[s:e] += g * sig[:e - s]

    kt = np.arange(int(0.35 * SR)) / SR
    kick = np.sin(2 * np.pi * (45 * kt + (110 / 12) * (1 - np.exp(-kt * 12)))) * np.exp(-kt * 7)
    hl = int(0.05 * SR)
    hat = np.diff(_rng.standard_normal(hl), prepend=0) * np.exp(-np.arange(hl) / SR * 70)
    chords = [[57, 60, 64, 67], [53, 57, 60, 64], [55, 59, 62, 65], [52, 55, 59, 64]]
    roots = [45, 41, 43, 40]
    for b in range(int(seconds / beat) + 1):
        st, bar = b * beat, (b // 4) % 4
        section = (b // 64) % 4                       # intro légère toutes les 64 mesures
        add(kick, st, 0.85 if section else 0.6)
        add(hat, st + beat / 2, 0.2)
        if b % 2 and section:
            add(hat * 0.6, st + beat * 0.75, 0.1)
        bt = np.arange(int(beat * 0.45 * SR)) / SR
        fr = _f(roots[bar])
        bass = (np.sin(2 * np.pi * fr * bt) + 0.3 * np.sin(4 * np.pi * fr * bt)) * np.minimum(1, bt * 200) * np.exp(-bt * 4)
        add(bass, st + beat / 2, 0.3)
        if b % 4 == 0:
            pt = np.arange(int(4 * beat * SR)) / SR
            pad = sum(np.sin(2 * np.pi * _f(m) * pt + 0.4 * np.sin(2 * np.pi * 0.3 * pt)) for m in chords[bar]) / 4
            add(pad * np.minimum(1, pt / 0.4) * np.minimum(1, (4 * beat - pt) / 0.6), st, 0.2)
    return lfilter([0.35], [1, -0.65], out).astype(np.float32)


def _whoosh() -> np.ndarray:
    n = int(0.6 * SR)
    x = _rng.standard_normal(n)
    c = np.linspace(0.03, 0.45, n) ** 1.5
    y = np.zeros(n)
    for i in range(1, n):
        y[i] = y[i - 1] + c[i] * (x[i] - y[i - 1])
    return (y * np.sin(np.linspace(0, np.pi, n)) ** 2).astype(np.float32)


def _click() -> np.ndarray:
    t = np.arange(int(0.025 * SR)) / SR
    return ((np.sin(2 * np.pi * 1900 * t) + 0.3 * _rng.standard_normal(t.size)) * np.exp(-t * 260)).astype(np.float32)


def _pop() -> np.ndarray:
    t = np.arange(int(0.1 * SR)) / SR
    fr = 520 + 700 * np.exp(-t * 40)
    return (np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t * 32)).astype(np.float32)


def _ding() -> np.ndarray:
    t = np.arange(int(0.8 * SR)) / SR
    a = np.sin(2 * np.pi * _f(84) * t) * np.exp(-t * 5)
    b = np.sin(2 * np.pi * _f(91) * t) * np.exp(-t * 4)
    b[:int(0.08 * SR)] = 0
    return ((a + b) / 2).astype(np.float32)


SFX = {"click": (_click, 0.10), "pop": (_pop, 0.07), "whoosh": (_whoosh, 0.10), "ding": (_ding, 0.09)}


def _norm(x: np.ndarray, peak: float) -> np.ndarray:
    m = float(np.max(np.abs(x))) if x.size else 0.0
    return x / m * peak if m > 0 else x


def soundtrack(events: List[Dict[str, Any]], duration: float, with_music: bool = True,
               music_offset: float = 0.0) -> np.ndarray:
    import soundfile as sf

    n = int(duration * SR) + SR
    vo = np.zeros(n, np.float32)
    fx = np.zeros(n, np.float32)
    for e in events:
        s = int(e["t"] * SR)
        if e["kind"] == "sfx":
            fn, g = SFX.get(e["text"], (None, 0))
            if fn is not None:
                sig = fn() * g
                fx[s:s + sig.size] += sig[:max(0, n - s)]
        elif e["kind"] == "say":
            a, _sr = sf.read(str(line(e["text"])[0]), dtype="float32")
            vo[s:s + a.size] += a[:max(0, n - s)]
    vo = _norm(vo, 0.85)
    env = np.convolve(np.abs(vo), np.ones(int(0.05 * SR)) / int(0.05 * SR), mode="same")
    talking = np.convolve((env > 0.01).astype(np.float32), np.ones(int(0.25 * SR)) / int(0.25 * SR), mode="same")
    fx *= 1 - 0.55 * talking
    mix = vo + fx
    if with_music:
        m = music(duration + music_offset + 2)[int(music_offset * SR):][:n]
        m = np.pad(m, (0, n - m.size))
        m = _norm(m, 0.22) * (1 - 0.6 * talking)
        fade = np.ones(n, np.float32)
        k = int(1.5 * SR)
        fade[:k] = np.linspace(0, 1, k)
        end = int(duration * SR)
        fade[max(0, end - 2 * k):end] = np.linspace(1, 0, end - max(0, end - 2 * k))
        fade[end:] = 0
        mix = mix + m * fade
    return np.tanh(mix * 1.05) / np.tanh(1.05)


def mix(video: Path, events_path: Path, out: Path, with_music: bool = True, music_offset: float = 0.0) -> None:
    import soundfile as sf

    data = json.loads(Path(events_path).read_text(encoding="utf-8"))
    audio = soundtrack(data["events"], data["duration"], with_music, music_offset)
    wav = Path(out).with_suffix(".audio.wav")
    sf.write(str(wav), audio[:int(data["duration"] * SR)], SR)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(wav), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                    "-ar", "48000", "-shortest", str(out)], check=True)
    wav.unlink()


def srt(events_path: Path, out: Path) -> None:
    """Sous-titres YouTube depuis les répliques."""
    data = json.loads(Path(events_path).read_text(encoding="utf-8"))

    def ts(x: float) -> str:
        ms = int(round(x * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"

    rows, k = [], 0
    for e in data["events"]:
        if e["kind"] != "say":
            continue
        k += 1
        d = line(e["text"])[1]
        rows.append(f"{k}\n{ts(e['t'])} --> {ts(e['t'] + d)}\n{e['text']}\n")
    Path(out).write_text("\n".join(rows), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) >= 5 and sys.argv[1] == "mix":
        offset = float(sys.argv[sys.argv.index("--music-offset") + 1]) if "--music-offset" in sys.argv else 0.0
        mix(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]), "--no-music" not in sys.argv, offset)
    else:
        print(__doc__)

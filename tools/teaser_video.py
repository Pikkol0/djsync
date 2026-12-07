"""OUTIL DE DÉVELOPPEMENT : pub portrait de DJSync (1080 x 1920, ~60 s), « le principe en 60 s » (V01,
version 2) : interface dessinée et simplifiée (tools/idea_video.py), voix off Kokoro, musique et bruitages de
synthèse (tools/tour_voice.py). Aucun réseau ; seule la voix demande le modèle Kokoro (en cache).

    python tools/teaser_video.py out/ [--fps 30] [--landscape]

Sortie : out/djsync-ad.mp4 (portrait) ou out/djsync-idea.mp4 (--landscape, 1920 x 1080).
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ACCENT = "#B79CFF"            # violet du logo et du README (thème de base)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--landscape", action="store_true")
    args = ap.parse_args()
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QWidget

    import idea_video
    import tour_voice
    import video_kit as vk

    qapp = QApplication.instance() or QApplication([])
    holder = QWidget()
    args.out.mkdir(parents=True, exist_ok=True)
    name = "djsync-idea" if args.landscape else "djsync-ad"
    silent = args.out / f"{name}-video.mp4"
    canvas = (1920, 1080) if args.landscape else (1080, 1920)
    s = vk.Studio(holder, str(silent), args.fps, ACCENT, canvas, (0, 0, *canvas), canvas,
                  portrait=not args.landscape, voice_len=tour_voice.voice_len)
    try:
        idea_video.run(s)
    finally:
        s.close()
    final = args.out / f"{name}.mp4"
    tour_voice.mix(silent, Path(str(silent) + ".voice.json"), final)
    print(f"{name}: {final} ({s.n / args.fps:.1f} s)")
    del qapp
    return 0


if __name__ == "__main__":
    sys.exit(main())

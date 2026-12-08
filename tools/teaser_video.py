"""OUTIL DE DÉVELOPPEMENT : pub portrait de DJSync (1080 x 1920, V01 version 3) : 14 plans dessinés
(tools/ad_video.py), voix off Kokoro, sous-titres dynamiques sous l'animation, musique et bruitages de synthèse
(tools/tour_voice.py). Aucun réseau ; seule la voix demande le modèle Kokoro (en cache).

    python tools/teaser_video.py out/ [--fps 30]

Sortie : out/djsync-ad.mp4 et out/djsync-ad.srt.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ACCENT = "#B79CFF"            # violet du logo et du README (thème de base)
SPEED = 1.0                   # débit de la voix de la pub (un peu plus posé que la visite)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--fps", type=int, default=30)
    args = ap.parse_args()
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QWidget

    import ad_video
    import tour_voice
    import video_kit as vk

    tour_voice.SPEED = SPEED
    qapp = QApplication.instance() or QApplication([])
    holder = QWidget()
    args.out.mkdir(parents=True, exist_ok=True)
    silent = args.out / "djsync-ad-video.mp4"
    canvas = (1080, 1920)
    s = vk.Studio(holder, str(silent), args.fps, ACCENT, canvas, (0, 0, *canvas), canvas, portrait=True,
                  voice_len=tour_voice.voice_len, band=ad_video.PORTRAIT_BAND, band_font=68, band_rows=1,
                  words=tour_voice.word_times)
    try:
        ad_video.run_ad(s)
    finally:
        s.close()
    final = args.out / "djsync-ad.mp4"
    events = Path(str(silent) + ".voice.json")
    tour_voice.mix(silent, events, final)
    tour_voice.srt(events, args.out / "djsync-ad.srt")
    silent.unlink()
    print(f"ad: {final} ({s.n / args.fps:.1f} s)")
    del qapp
    return 0


if __name__ == "__main__":
    sys.exit(main())

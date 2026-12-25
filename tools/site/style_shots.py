"""OUTIL DU SITE (1.5.1) : captures de la rubrique « Dans l'app », en 2 560 x 1 600 pour pouvoir zoomer.

    python tools/site/style_shots.py [--out site/shots] [--lang en|fr]

Trois pages (Accueil, Bibliothèque, Grille et cues) et la Bibliothèque dans les quatre styles, chacun dans une autre
couleur. Données de démo de tools/tour_demo.py (artistes et titres inventés), sans réseau ni écran. À relancer quand
l'apparence de ces pages change. Une image par processus et par style : le style se choisit au démarrage."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("DJSYNC_AUDIO_NULL", "1")
os.environ.setdefault("DJSYNC_NO_USAGE", "1")
os.environ["QT_SCALE_FACTOR"] = "2"

SIZE = (1280, 800)
# nom du fichier : (style, teinte du fond, luminosité, couleur)
LOOKS = {"pages": ("ios", "ios", "dark", "violet"),
         "classic": ("vibe", "default", "dark", "hot_pink"),
         "liquid": ("ios", "#050A0B", "dark", "#183E3F"),        # presque noir, reflet vert (choix de l'auteur)
         "pro": ("recoredbox", "rekordbox", "dark", "rekordbox_blue"),
         "analog": ("vintage", "vintage", "dark", "amber")}


def shoot(look: str, lang: str, out: Path) -> None:
    import readme_screenshots as rs
    import tour_demo

    tour_demo.THEMES["shot"] = (LOOKS[look][1], LOOKS[look][2], LOOKS[look][3])
    tour_demo.STYLES["shot"] = LOOKS[look][0]
    build = tour_demo.build_app

    def with_look(base, size, **kw):
        return build(base, size, **{**kw, "theme": "shot"})

    tour_demo.build_app = with_look
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    qapp = QApplication.instance() or QApplication([])
    shots = rs.shoot(lang, Path(tempfile.gettempdir()) / "djsync_readme_demo")
    out.mkdir(parents=True, exist_ok=True)
    for name, img in shots.items():
        if look != "pages" and name != "library":
            continue
        target = out / f"{name if look == 'pages' else 'style-' + look}{'-fr' if lang == 'fr' else ''}.webp"
        img.save(str(target), "WEBP", 82)
        small = target.with_name(target.stem + "-s.webp")                 # affichée dans la page ; la grande au zoom
        img.scaledToWidth(1000, Qt.SmoothTransformation).save(str(small), "WEBP", 82)
        print(target, img.width(), img.height(), target.stat().st_size // 1024, "Ko", flush=True)
    del qapp


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "site" / "shots")
    ap.add_argument("--lang", choices=("en", "fr"))
    ap.add_argument("--look", choices=tuple(LOOKS))
    args = ap.parse_args()
    if args.look:
        shoot(args.look, args.lang or "en", args.out)
        return 0
    for lang in ([args.lang] if args.lang else ["en", "fr"]):
        for look in LOOKS:
            subprocess.run([sys.executable, __file__, "--out", str(args.out), "--lang", lang, "--look", look], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""OUTIL DE DÉVELOPPEMENT : captures du README et du site, sur les données de démonstration des vidéos
(tools/tour_demo.py : artistes et titres inventés). Aucun réseau, aucun écran (Qt « offscreen »).

    python tools/readme_screenshots.py [--out docs/captures] [--site site]

Écrit, en anglais et en français : home, library, grid (PNG, 1280 x 800) dans --out. Le site les reprend
depuis docs/captures au build (.github/workflows/pages.yml) ; --site garde l'ancienne sortie
(library.png, grid.jpg, grid-fr.jpg) si besoin. La première fois, les données de démo sont construites (~4 min, en cache).
À relancer à chaque version qui change l'apparence des pages montrées.
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("DJSYNC_AUDIO_NULL", "1")
os.environ.setdefault("DJSYNC_NO_USAGE", "1")

SIZE = (1280, 800)


def pump(seconds: float, until=None) -> None:
    from PySide6.QtWidgets import QApplication

    end = time.time() + seconds
    while time.time() < end:
        QApplication.instance().processEvents()
        if until is not None and until():
            return
        time.sleep(0.02)


def shoot(lang: str, base: Path) -> dict:
    """Une fenêtre par langue ; renvoie {nom: QImage}."""
    import tour_demo
    from djsync.i18n import set_language
    from djsync.ui.views.library_view import ALL

    set_language(lang)
    app, _ctx = tour_demo.build_app(base, SIZE, zoom=100, theme="liquid", lang=lang)   # 1.5.0 : style Liquid, comme une installation neuve
    shots = {}
    pump(2.5)
    lib = app.views["library"]
    app.show_view("library")
    pump(1.0)
    peak = next(p for p in app.ctrl.playlists if p.name == "Peak time")
    lib.nav.setCurrentItem(lib._items[f"p{peak.playlist_id}"])
    pump(1.5)
    row = next(r for r in lib.table.all_rows() if getattr(r.data, "title", None) == "Night Engine")
    lib._play(row.iid)
    pump(3.0)
    shots["library"] = app.grab().toImage()

    lib.nav.setCurrentItem(lib._items[ALL])
    pump(1.0)
    row = next(r for r in lib.table.all_rows() if getattr(r.data, "title", None) == "Tidal Room (Live)")
    lib._play(row.iid)
    pump(1.5)
    app.player_bar.grid_btn.click()
    pump(12, lambda: app.grid_editor is not None and app.grid_editor.isVisible()
         and getattr(app.grid_editor, "_wave_state", "ready") != "loading")
    pump(2.0)
    shots["grid"] = app.grab().toImage()
    app.grid_editor.close()
    pump(0.5)
    app.show_view("home")                    # en dernier : la bulle « bibliothèque ouverte » a disparu
    pump(1.5)
    shots["home"] = app.grab().toImage()
    app.close()
    pump(0.5)
    return shots


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "docs" / "captures")
    ap.add_argument("--site", type=Path, default=None)  # 1.4.5 : le site prend docs/captures au build (pages.yml)
    args = ap.parse_args()
    from PySide6.QtWidgets import QApplication

    qapp = QApplication.instance() or QApplication([])
    args.out.mkdir(parents=True, exist_ok=True)
    base = Path(tempfile.gettempdir()) / "djsync_readme_demo"
    for lang in ("en", "fr"):
        suffix = "" if lang == "en" else "-fr"
        for name, img in shoot(lang, base).items():
            img.save(str(args.out / f"{name}{suffix}.png"))
            if args.site and name == "grid":
                img.save(str(args.site / f"grid{suffix}.jpg"), "JPG", 88)
            if args.site and name == "library" and lang == "en":
                img.save(str(args.site / "library.png"))
    print(f"captures: {args.out}")
    del qapp
    return 0


if __name__ == "__main__":
    sys.exit(main())

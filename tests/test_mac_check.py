"""Vérifications sur un vrai macOS (branche ci/ jetable, pas pour main) : rendu des quatre styles, écran de
démarrage, clé exFAT, collage avec Cmd, corbeille, analyse à plusieurs processus."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from .qt_util import pump
from .test_v122 import demo, usb  # noqa: F401
from .test_v150_rc3 import STYLES, _library, _use, quiet  # noqa: F401

OUT = Path(os.environ.get("MAC_OUT", "/tmp/mac_out"))
OUT.mkdir(parents=True, exist_ok=True)
pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="macOS")


def test_styles(quiet):  # noqa: F811
    from PySide6.QtGui import QFontInfo
    from PySide6.QtWidgets import QApplication, QLabel

    print("PLATFORM", QApplication.platformName())
    quiet.resize(1280, 760)
    for style in STYLES:
        _use(quiet, style)
        lib = _library(quiet)
        lib.table.select([lib.table.displayed_rows()[0].iid])
        pump(quiet, 0.8, lambda: False)
        lbl = next(x for x in quiet.findChildren(QLabel) if x.isVisible() and x.text())
        print("STYLE", style, "font asked:", lbl.font().families(), "| real:", QFontInfo(lbl.font()).family())
        quiet.grab().save(str(OUT / f"{style}-library.png"))
        for view in ("home", "settings"):
            quiet.show_view(view)
            pump(quiet, 0.8, lambda: False)
            quiet.grab().save(str(OUT / f"{style}-{view}.png"))
    assert not quiet.errors


def test_splash_bar(quiet):  # noqa: F811
    from PySide6.QtWidgets import QApplication

    from djsync.ui import splash, startup

    s = splash.Splash(QApplication.instance())
    for step, pc in ((startup.STEP_MODULES, 10), (startup.STEP_LIBRARY, 60)):
        s.set_step(step, pc)
        s.widget.grab().save(str(OUT / f"splash-{pc}.png"))
        print("SPLASH", pc, s.step_text(), "visible", s.widget.isVisible())
        assert s.widget.isVisible()
    s.close()
    assert s.widget is None or not s.widget.isVisible()


def test_accessible_names_seen_by_qt(quiet):  # noqa: F811
    """Ce que VoiceOver lit : l'interface d'accessibilité de Qt, pas seulement la propriété."""
    from PySide6.QtGui import QAccessible
    from PySide6.QtWidgets import QAbstractButton

    from djsync.ui.widgets import name_icon_buttons

    n, bad = 0, []
    for view in ("home", "library", "settings"):
        quiet.show_view(view)
        pump(quiet, 0.6, lambda: False)
        name_icon_buttons(quiet)
        for b in quiet.findChildren(QAbstractButton):
            if not b.isVisible() or b.text().strip() or b.metaObject().className() == "QLineEditIconButton":   # loupe de Qt
                continue
            iface = QAccessible.queryAccessibleInterface(b)
            name = iface.text(QAccessible.Name) if iface else ""
            n += 1
            if not name:
                bad.append((view, type(b).__name__, b.objectName(), b.toolTip()))
    print("ACCESS icon buttons", n, "without a name:", bad)
    assert n and not bad


def test_paste_links_with_cmd(quiet, monkeypatch):  # noqa: F811
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from djsync.core import spotify as S
    from djsync.models import SpotifyPlaylist, SpotifyTrack

    monkeypatch.setattr(S, "fetch_spotify", lambda url, session=None, timeout=15: SpotifyPlaylist(
        name="x", tracks=[SpotifyTrack(title="T" + url[-3:], artists=("A",))]))
    text = "\n".join(f"https://open.spotify.com/track/{i:022d}" for i in range(120))
    subprocess.run(["pbcopy"], input=text.encode(), check=True)          # presse-papiers du système
    quiet.ctrl.spotify_links.delay = 0.0
    quiet.show_view("import")
    view = quiet.views["import"]
    view.url.setFocus()
    pump(quiet, 0.5, lambda: False)
    QTest.keyClick(view.url, Qt.Key_V, Qt.ControlModifier)               # Qt : Control = touche Cmd sur Mac
    pump(quiet, 0.5, lambda: False)
    view.analyse()
    assert pump(quiet, 15, lambda: view.playlist is not None and len(view.playlist.tracks) == 120)
    print("PASTE 120 links read")


def test_exfat_key(monkeypatch):
    from djsync.core import durable, trash
    from djsync.db.pdb import PdbDatabase
    from djsync.ui.controller import eject_volume
    from .audio_fixture import song, write_wav
    from .test_pdb_sync import make_usb, open_lib, pdb_of

    img = Path("/tmp/exfat_check.dmg")
    img.unlink(missing_ok=True)
    subprocess.run(["hdiutil", "create", "-size", "300m", "-fs", "ExFAT", "-volname", "DJKEY", str(img)], check=True)
    subprocess.run(["hdiutil", "attach", str(img)], check=True)
    root = Path("/Volumes/DJKEY")
    info = subprocess.run(["diskutil", "info", str(root)], capture_output=True, text=True).stdout
    print("EXFAT", [x.strip() for x in info.splitlines() if "Personality" in x or "Bundle" in x])
    assert "exfat" in info.lower()
    fallback = []
    real = os.fsync
    monkeypatch.setattr(os, "fsync", lambda fd: (fallback.append(1), real(fd))[1])
    make_usb(root)
    paths = []
    with open_lib(root, analyze=True) as lib:
        for i in range(5):                                               # 5 arrivées, analysées
            d = root / "Contents" / f"Artiste {i}"
            d.mkdir(parents=True)
            f = write_wav(d / f"Été {i}.wav", song(120 + i, 0.2, 20, ["C", "G"], [False, False]))
            t = lib.add_track(f, f"Été {i}", f"Artiste {i}", "Album", None, [1])
            paths.append(t.path)
        track = lib.list_tracks()[0]
        beats = [(k % 4 + 1, 12500, 300 + k * 480) for k in range(40)]
        lib.save_beat_grid(track.content_id, beats)                      # grille modifiée
        assert lib.pdb_state == "ok"
    print("EXFAT plain fsync calls", len(fallback))
    victim = root / "poubelle.wav"
    victim.write_bytes(b"RIFF")
    trash._system(victim)
    assert not victim.exists()
    assert eject_volume(str(root)) and not root.exists()                 # éjection de DJSync
    print("EXFAT ejected by DJSync")
    subprocess.run(["hdiutil", "attach", str(img)], check=True)
    chk = subprocess.run(["diskutil", "verifyVolume", str(root)], capture_output=True, text=True)
    print("EXFAT verify", chk.returncode, chk.stdout.strip().splitlines()[-2:])
    subprocess.run(["diskutil", "mount", "DJKEY"], check=False)
    assert chk.returncode == 0
    with open_lib(root) as lib:
        tracks = lib.list_tracks()
        assert len(tracks) == 5 and all(t.is_analysed for t in tracks)
        grid = lib.beat_grid(track.content_id)
        assert [tuple(b)[:3] for b in getattr(grid, "beats", grid)][:40] == beats
    pdb = pdb_of(root)
    assert isinstance(pdb, PdbDatabase) and all(pdb.has_track(p) for p in paths)
    print("EXFAT reopened: 5 tracks, grid and export.pdb ok")
    subprocess.run(["hdiutil", "detach", str(root), "-force"], check=False)


def test_trash_put_back(tmp_path):
    """Corbeille du Finder : le fichier y est, et le système garde de quoi le remettre."""
    from djsync.core import trash

    f = Path.home() / "Music" / f"djsync-check-{int(time.time())}.wav"
    f.parent.mkdir(exist_ok=True)
    f.write_bytes(b"RIFF")
    trash._system(f)
    there = (Path.home() / ".Trash" / f.name).exists()
    ds = Path.home() / ".Trash" / ".DS_Store"
    time.sleep(3)
    raw = ds.read_bytes() if ds.exists() else b""
    print("TRASH in ~/.Trash:", there, "| put-back data:", f.name.encode("utf-16-be") in raw and b"ptbL" in raw)
    assert not f.exists() and there

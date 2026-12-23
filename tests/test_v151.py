"""1.5.1 : B162, B164, B165, B166, C354, C355."""
from __future__ import annotations

import platform
import struct
import sys
from pathlib import Path

import pytest

from .qt_util import pump
from .test_v122 import demo, usb  # noqa: F401
from .test_ui_v024 import demo_grid  # noqa: F401
from .test_v150_rc3 import STYLES, _library, _use, quiet  # noqa: F401
from .test_v150_rc7 import run_page  # noqa: F401


ROOT = Path(__file__).resolve().parent.parent


def _text(name):
    return (ROOT / name).read_text(encoding="utf-8")


# ------------------------------------------------------------------ B164
def test_b164_points_are_converted_on_a_mac_only(monkeypatch):
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtWidgets import QApplication

    from djsync.ui import theme

    QApplication.instance() or QApplication([])
    screen = type("Screen", (), {"logicalDotsPerInchY": lambda self: 72.0})()      # un vrai Mac : 72 par pouce
    monkeypatch.setattr(QGuiApplication, "primaryScreen", staticmethod(lambda: screen))
    monkeypatch.setattr(sys, "platform", "win32")
    assert theme.pt_scale() == 1.0 and theme.font_pt(2) == (theme.base_pt() + 2) * theme.zoom()
    monkeypatch.setattr(sys, "platform", "darwin")
    assert theme.pt_scale() == pytest.approx(96 / 72)                              # même hauteur en pixels que sous Windows
    assert theme.font_pt(2) == pytest.approx((theme.base_pt() + 2) * theme.zoom() * 96 / 72)


def test_b164_every_kind_of_text_takes_the_app_font():
    """Mesuré sur macOS : au démarrage, QLabel et QPushButton restaient à 13 pt, QHeaderView à 11 pt…"""
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication

    from djsync.ui import theme

    app = QApplication.instance() or QApplication([])
    before = QFont(app.font())
    system = QFont(before)
    system.setPointSizeF(before.pointSizeF() + 5)
    try:
        for name in ("QLabel", "QHeaderView", "QMenu"):                             # comme Qt au lancement sur Mac
            app.setFont(system, name)
        assert app.font("QLabel").pointSizeF() != before.pointSizeF()
        assert theme.same_font_everywhere(app) == 3
        assert all(app.font(n).pointSizeF() == before.pointSizeF() for n in theme.SYSTEM_FONT_CLASSES)
        assert theme.same_font_everywhere(app) == 0                                  # rien à refaire
        src = Path(theme.__file__).read_text(encoding="utf-8").split("def apply(app")[1]
        assert src.index("app.setStyleSheet(") < src.index("same_font_everywhere(app)")     # Qt les reprend à la feuille
    finally:
        app.setFont(before)


# ------------------------------------------------------------------ B165
def test_b165_the_screen_is_shown_before_the_modules_load(monkeypatch):
    from PySide6.QtCore import QElapsedTimer
    from PySide6.QtWidgets import QApplication

    from djsync.ui import launcher, macos, splash, startup

    app = QApplication.instance() or QApplication([])
    src = Path(launcher.__file__).read_text(encoding="utf-8")
    assert src.index("splash.show(app)") < src.index("startup.load_modules(") < src.index("from .app import DJSyncApp")
    screen = splash.Splash(app)
    monkeypatch.setattr(startup, "_qt_screen", screen)
    monkeypatch.setattr(startup, "_last", (0, 0))
    try:
        clock = QElapsedTimer()
        clock.start()
        assert macos.wait_shown(screen.widget) >= macos.SHOW_MIN_MS and clock.elapsed() < 2000
        monkeypatch.setattr(startup.sys, "platform", "win32")
        startup.load_modules(30, 64)                                                 # Windows, Linux : rien ne change
        startup.building(1, 2)
        assert screen.percent == 0
        monkeypatch.setattr(startup.sys, "platform", "darwin")
        monkeypatch.setattr(macos, "flush", lambda: True)
        startup.load_modules(30, 64)
        assert screen.percent == 64
        busy = []
        monkeypatch.setattr(type(app), "processEvents", lambda *a: busy.append(1), raising=False)
        startup.building(1, 2)
        assert screen.percent == 80 and not busy                                     # fenêtre en construction : pas d'évènement
    finally:
        screen.close()


def test_b165_heavy_modules_exist_and_load_in_this_order():
    import subprocess

    from djsync.ui.startup import HEAVY

    code = "import importlib\nfor n in %r: importlib.import_module(n)\nimport djsync.ui.app" % (HEAVY,)
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=240)
    assert done.returncode == 0, done.stderr[-2000:]


# ------------------------------------------------------------------ B162
def test_b162_player_glass_follows_the_list(quiet, monkeypatch):  # noqa: F811
    """Le fond du lecteur est refait à chaque pas de défilement (avant : ≈ 8 fois par seconde), et seulement la bande
    située derrière lui (avant : la page entière)."""
    from djsync.ui import glass, motion

    quiet.resize(1280, 520)
    _use(quiet, "ios")
    monkeypatch.setattr(motion, "light", lambda: False)
    lib = _library(quiet)
    box = quiet.player_bar.box
    shared = box.shared
    assert pump(quiet, 3, lambda: box in shared.strips)
    strip, at = shared.strips[box]
    assert strip.height() / glass.BACKDROP_SCALE < quiet.stack.height() / 2          # une bande, pas la page
    assert at.y() > 0
    shared._timer.stop()                                                             # sans la copie périodique
    sb = lib.table.verticalScrollBar()
    assert pump(quiet, 2, lambda: sb.maximum() > 0)
    pump(quiet, 0.5, lambda: False)
    n, seen = shared.renders, shared.strips[box][0].cacheKey()
    sb.setValue(sb.maximum() if sb.value() == 0 else 0)
    assert shared.renders > n and shared.strips[box][0].cacheKey() != seen           # tout de suite, avant le dessin
    n = shared.renders
    for _ in range(3):                                                               # même image d'écran : pas une par pas
        shared._since.restart()
        sb.setValue(sb.value() + (1 if sb.value() < sb.maximum() // 2 else -1))
    assert shared.renders - n <= 1
    assert pump(quiet, 1, lambda: shared.renders > n and not shared.dirty)           # puis la dernière position
    monkeypatch.setattr(motion, "light", lambda: True)
    pump(quiet, 0.1, lambda: False)
    n = shared.renders
    sb.setValue(0 if sb.value() else sb.maximum())
    pump(quiet, 0.1, lambda: False)
    assert shared.renders == n and not quiet.errors                                  # mode léger : figé, comme avant


# ------------------------------------------------------------------ C354, B166
def test_c354_each_mac_gets_its_own_file(monkeypatch):
    from djsync.core import updates

    monkeypatch.setattr(sys, "platform", "darwin")
    for machine, name in (("arm64", "DJSync-macOS.dmg"), ("x86_64", "DJSync-macOS-Intel.dmg")):
        monkeypatch.setattr(platform, "machine", lambda m=machine: m)
        assert updates.asset_name() == name
        assert name in _text(".github/workflows/windows.yml") and name in _text("packaging/release_notes.py")
    monkeypatch.setattr(sys, "platform", "win32")
    assert updates.asset_name() == "DJSync.exe"


def test_c354_only_the_intel_mac_leaves_qt_6_12():
    assert "PySide6-Essentials==6.12.0" in _text("packaging/constraints.txt")
    assert "PySide6-Essentials==6.7.3" in _text("packaging/constraints-macos-intel.txt")
    assert "constraints-macos-intel.txt" in _text(".github/workflows/tests.yml")
    assert "widgetAdded.connect" not in _text("djsync/ui/app.py")                    # signal absent de Qt 6.7


def test_b166_announced_macos_version():
    assert 'MACOS_MIN = "14.0" if _platform.machine() == "arm64" else "11.0"' in _text("packaging/DJSync.spec")
    for name in ("README.md", "README.fr.md", "docs/INSTALL.md", "docs/INSTALL.fr.md", "packaging/release_notes.py",
                 "site/index.html", "site/guide.html"):
        text = _text(name)
        assert "14" in text and "macOS 11+ Apple" not in text and "**macOS** 11+ (Apple" not in text, name
        assert "macOS 11 or later** on Apple" not in text and "macOS 11 ou plus récent** sur puce" not in text, name


def _macho(cpu, command):
    return struct.pack("<IiiIIIII", 0xFEEDFACF, cpu, 0, 2, 1, len(command), 0, 0) + command


def test_b166_oldest_macos_read_from_the_files(tmp_path):
    sys.path.insert(0, str(ROOT / "packaging"))
    try:
        from check_macos_min import check, min_versions
    finally:
        sys.path.pop(0)
    build = struct.pack("<IIIIII", 0x32, 24, 1, 14 << 16, 15 << 16, 0)               # LC_BUILD_VERSION, macOS 14.0
    old = struct.pack("<IIII", 0x24, 16, (10 << 16) | (13 << 8), 0)                  # LC_VERSION_MIN_MACOSX, 10.13
    arm, intel = _macho(0x0100000C, build), _macho(0x01000007, old)
    (tmp_path / "arm").write_bytes(arm)
    (tmp_path / "intel").write_bytes(intel)
    fat = struct.pack(">II", 0xCAFEBABE, 2)
    fat += struct.pack(">iiIII", 0x01000007, 0, 48, len(intel), 0)
    fat += struct.pack(">iiIII", 0x0100000C, 0, 48 + len(intel), len(arm), 0) + intel + arm
    (tmp_path / "both").write_bytes(fat)
    (tmp_path / "text").write_text("no" * 40)
    assert min_versions(tmp_path / "both") == {"x86_64": (10, 13), "arm64": (14, 0)}
    assert min_versions(tmp_path / "text") == {}
    count, bad, _top = check(tmp_path, (14, 0), "arm64")
    assert count == 3 and len(bad) == 1 and "intel: no arm64 code" in bad[0]
    count, bad, _top = check(tmp_path, (11, 0), "arm64")
    assert any("arm: needs macOS 14.0" in b for b in bad)


# ------------------------------------------------------------------ C355
def test_c355_the_next_track_waits_when_the_setting_is_off(run_page, monkeypatch):  # noqa: F811
    app, run, _calls = run_page
    settings = app.ctrl.settings
    assert settings.prep_autoplay and run.play_box.isChecked()              # activé par défaut
    plays = []
    monkeypatch.setattr(type(app.grid_editor), "_play", lambda self: plays.append(self.track))
    monkeypatch.setattr(app.ctrl, "save_settings_quiet", lambda *a, **k: None)
    app.show_view("settings")                                                 # le réglage des Paramètres suit
    switch = app.views["settings"].prep_play_var
    ed = app.grid_editor
    run.play_box.setChecked(False)
    assert settings.prep_autoplay is False and not switch.isChecked()
    ed.go_to(0)
    run.loaded(ed)
    assert not plays and ed.cursor_ms >= 0
    run.validate(ed)
    assert pump(app, 8, lambda: app.grid_editor is not ed and app.grid_editor.beats)
    pump(app, 0.3, lambda: False)
    assert not plays and not run.play_box.isChecked()                        # retenu d'un son à l'autre
    switch.setChecked(True)
    assert settings.prep_autoplay
    run.loaded(app.grid_editor)
    assert len(plays) == 1 and not app.errors

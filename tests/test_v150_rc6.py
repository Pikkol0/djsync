"""1.5.0-rc.6 : retours de la rc.5.

B152 micro-fenêtres (widget rendu visible avant d'avoir un parent) ; B153 cadre Windows et icône refaits seulement
s'ils changent, voile dans la nouvelle couleur ; B154 pastilles de fond en mini-fenêtres ; B155 « Star DJSync on
GitHub » coupé ; C324 plus de lecture au survol des lignes ; C325 Liquid plus petit et plus fin ; C326 mosaïque de 4
vraies pochettes ; C327 verre plus transparent, flou sans grain ; C328 aide des réglages en infobulle ; C329 styles
en petit sur une ligne ; C330 couleurs et fonds dépliés, famille Néon.
"""
from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QApplication, QDialog, QWidget

from .qt_util import pump
from .test_v122 import demo, usb  # noqa: F401  (fixtures)
from .test_v150_rc3 import _library, _use, quiet  # noqa: F401


class _WindowSpy(QObject):
    """Note toute fenêtre de premier niveau montrée à l'écran (hors fenêtre principale, dialogues et rendus hors
    écran)."""

    def __init__(self, main):
        super().__init__()
        self.main = main
        self.seen = []

    def eventFilter(self, obj, ev):  # noqa: N802
        if ev.type() == QEvent.Show and isinstance(obj, QWidget) and obj.isWindow() and obj is not self.main \
                and not obj.testAttribute(Qt.WA_DontShowOnScreen) and not isinstance(obj, QDialog) \
                and not obj.windowFlags() & (Qt.Popup | Qt.ToolTip) & ~Qt.Window:
            self.seen.append(f"{type(obj).__name__}:{obj.objectName()}")
        return False


# ------------------------------------------------------------------ B152
def test_b152_no_flash_window_when_changing_look_or_opening_pages(quiet):  # noqa: F811
    w = quiet
    w.resize(1280, 760)
    w.show()
    spy = _WindowSpy(w)
    QApplication.instance().installEventFilter(spy)
    try:
        for style in ("vibe", "ios", "vintage"):
            _use(w, style)
            w.show_view("settings")
            view = w.views["settings"]
            view.show_section("appearance")
            pump(w, 0.5, lambda: False)
        view.accent_picker.pick("teal")
        pump(w, 1, lambda: False)
        view = w.views["settings"]
        view.bg_picker.pick("navy")
        pump(w, 1, lambda: False)
        _library(w)
        w._welcome()
        pump(w, 0.5, lambda: False)
    finally:
        QApplication.instance().removeEventFilter(spy)
    assert spy.seen == []


# ------------------------------------------------------------------ B153
def test_b153_window_chrome_and_icon_only_when_they_change(quiet, monkeypatch):  # noqa: F811
    from djsync.ui import glass

    calls = []
    monkeypatch.setattr(glass, "apply_window_chrome", lambda *a: calls.append(a[1:]) or True)
    w = quiet
    w._chrome_applied = None
    _use(w, "ios")
    n = len(calls)
    assert n >= 1
    w.views["settings"]
    w.ctrl.settings.theme = "teal"
    w.rebuild_ui()                                         # même style, même luminosité : rien à refaire
    assert len(calls) == n
    _use(w, "vibe")
    assert len(calls) == n + 1


def test_b153_veil_painted_in_the_new_colour(quiet):  # noqa: F811
    from djsync.ui import theme

    w = quiet
    w.resize(1280, 760)
    w.show()
    pump(w, 0.5, lambda: False)
    seen = []
    orig = w._build

    def spy(*a, **k):
        seen.append(w._veil_w.isVisible() and theme.ACCENT)
        return orig(*a, **k)

    w._build = spy
    w.ctrl.settings.theme = "teal"
    w.rebuild_ui()
    assert seen and seen[0] == theme.ACCENT


# ------------------------------------------------------------------ B154, C330
def test_b154_c330_pickers_unfolded_neon_and_window_chips(quiet):  # noqa: F811
    from djsync.ui.palettes import FAMILIES, PALETTES

    w = quiet
    w.resize(1280, 760)
    _use(w, "ios")
    w.show_view("settings")
    view = w.views["settings"]
    view.show_section("appearance")
    acc, bg = view.accent_picker, view.bg_picker
    for picker in (acc, bg):
        assert not picker.drawer.isHidden() and picker.all_btn.isHidden()
    assert list(FAMILIES)[0] == "neon" and all(k in PALETTES for k in FAMILIES["neon"])
    keys = set(acc.buttons)
    assert {k for fam in FAMILIES.values() for k in fam} <= keys
    names = [b.accessibleName() for b in acc.buttons.values()]
    assert len(names) == len(set(names))
    chip = next(iter(bg.buttons.values()))
    assert chip.iconSize().width() > chip.iconSize().height()        # mini-fenêtre
    from djsync.ui import theme
    from djsync.ui.settings_kit import window_chip

    a = window_chip(30, theme.background_colors("navy", "dark"), False).toImage()
    b = window_chip(30, theme.background_colors("prune", "dark"), False).toImage()
    assert a.pixelColor(10, 30) != b.pixelColor(10, 30)              # volets de teintes différentes
    bg.pick("navy")
    assert pump(w, 5, lambda: w.ctrl.settings.background == "navy")
    assert not w.errors


# ------------------------------------------------------------------ B155
def test_b155_star_button_not_cut(quiet):  # noqa: F811
    w = quiet
    w.resize(1280, 760)
    w.show()
    w._welcome()
    page = w._welcome_page
    assert pump(w, 3, lambda: getattr(page, "star_btn", None) is not None)
    star = page.star_btn
    assert star.width() >= star.fontMetrics().horizontalAdvance(star.text())


# ------------------------------------------------------------------ C324
def test_c324_no_hover_play_in_the_library(quiet):  # noqa: F811
    lib = _library(quiet)
    assert not lib.table.hover_play and lib.table.play_rect(0) is None


# ------------------------------------------------------------------ C325
def test_c325_liquid_smaller_and_finer(quiet):  # noqa: F811
    from djsync.ui import theme

    _use(quiet, "ios")
    assert theme.base_pt() == 9.5 and theme.row_factor() == 2.2 and theme.nav_icon() == 18
    sheet = theme.stylesheet()
    assert "font-weight: 800" not in sheet


# ------------------------------------------------------------------ C326
class _FakeLoader:
    def __init__(self, real):
        self.real = real

    def load_pil_or_none(self, ref, size, on_done):
        from PIL import Image

        on_done(Image.new("RGB", (size, size), (200, 30, 30)) if ref in self.real else None)


@pytest.mark.parametrize("real,kind", [((1, 3, 5, 7, 9), "mosaic"), ((2, 4), "cover"), ((), "gradient")])
def test_c326_mosaic_uses_only_real_covers(quiet, real, kind):  # noqa: F811
    from djsync.ui.playlist_art import PlaylistArt

    art = PlaylistArt(lambda: None)
    art.show_mosaic(list(range(10)), _FakeLoader(set(real)), ("k", real))
    assert art.kind == kind
    if kind == "mosaic":                                 # pas de case grise : les 4 coins sont rouges
        img = art.pixmap().toImage()
        s = img.width()
        for x, y in ((s // 4, s // 4), (3 * s // 4, s // 4), (s // 4, 3 * s // 4), (3 * s // 4, 3 * s // 4)):
            assert img.pixelColor(x, y).red() > 150


# ------------------------------------------------------------------ C327
def test_c327_glass_more_transparent_and_smooth_blur(quiet):  # noqa: F811
    from PySide6.QtGui import QColor, QPixmap

    from djsync.ui.glass import blurred

    pm = QPixmap(240, 120)
    pm.fill(QColor("#000000"))
    out = blurred(pm, 3)
    assert out.size() == pm.size()
    _use(quiet, "ios")
    bar = quiet.player_bar
    assert bar.box.tint_top.alpha() <= 105 and bar.box.tint_bottom.alpha() <= 135


# ------------------------------------------------------------------ C328
def test_c328_settings_help_is_a_tooltip(quiet):  # noqa: F811
    from djsync.ui.settings_kit import SettingRow

    w = quiet
    w.resize(1280, 760)
    w.show()
    w.show_view("settings")
    view = w.views["settings"]
    view.show_section("appearance")
    rows = view.findChildren(SettingRow)
    assert rows
    with_help = [r for r in rows if r.help.text()]
    assert with_help
    for r in with_help:
        assert r.help.isHidden() and r.info is None and r.toolTip() == r.help.text()


# ------------------------------------------------------------------ C329
def test_c329_styles_small_on_one_line(quiet):  # noqa: F811
    w = quiet
    w.resize(1280, 760)
    w.show()
    w.show_view("settings")
    view = w.views["settings"]
    view.show_section("appearance")
    tiles = list(view.style_tiles.values())
    assert pump(w, 3, lambda: all(t.isVisible() for t in tiles))
    assert len({t.y() for t in tiles}) == 1 and all(t.compact for t in tiles)
    assert max(t.height() for t in tiles) < 140

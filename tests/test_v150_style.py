"""1.5.0, étape 2 (style) : C267 (reCOREdbox / Vibe, logo), C268 (logo animé), C269 (retours visuels brefs),
C272 (premier lancement en pleine page)."""
from __future__ import annotations

import pytest

from .qt_util import pump
from .test_v122 import demo, usb  # noqa: F401  (fixtures)


@pytest.fixture
def motion_on():
    from djsync.ui import motion

    motion.force(True)
    yield motion
    motion.force(None)


def _library(demo):  # noqa: F811
    lib = demo.views["library"]
    demo.show_view("library")
    assert pump(demo, 10, lambda: bool(lib.all_tracks) and bool(lib.table.displayed_rows()))
    return lib


# ------------------------------------------------------------------ C267 : deux styles
def test_c267_styles_colors_and_sheet():
    from djsync.settings import Settings
    from djsync.ui import theme

    assert Settings().ui_style == "recoredbox"
    s = Settings()
    s.ui_style = "bizarre"
    assert s.normalize().ui_style == "recoredbox"
    try:
        theme.apply_style("recoredbox")
        # 1.5.0-rc.2 (C290) : le gris neutre est un fond à part (« neutral »), le style ne change plus le fond
        assert theme.background_colors("neutral", "dark") == theme.RECOREDBOX_DARK
        assert theme.background_colors("default", "dark") == theme.TINTS["default"]
        assert theme.background_colors("navy", "dark") == theme.TINTS["navy"]          # autres fonds inchangés
        theme.apply_background("neutral", "dark")
        theme.apply_palette("violet")
        sheet = theme.stylesheet()
        assert f"border-radius: {theme.px(2)}px;" in sheet and theme.SELECT != theme.ACCENT_DIM   # C295 : angles droits
        assert theme.contrast(theme.SELECT_TEXT, theme.SELECT) >= 4.5                   # texte lisible sélectionné
        assert theme.contrast(theme.DIM, theme.BG) >= 4.5
        theme.apply_style("core")                                                       # rc.3 : Core redevient Vibe
        assert theme.CURRENT_STYLE == "vibe"
        theme.apply_background("default", "dark")
        theme.apply_palette("violet")
        assert theme.BG == "#0E0E10" and theme.SELECT == theme.ACCENT_DIM          # rc.3 (C301) : comme en 1.4.5
    finally:
        theme.apply_style("recoredbox")
        theme.apply_background("default", "dark")
        theme.apply_palette(theme.DEFAULT_THEME)


def test_c267_every_accent_keeps_a_readable_selection():
    from djsync.ui import theme
    from djsync.ui.palettes import PALETTES

    try:
        theme.apply_style("recoredbox")
        theme.apply_background("default", "dark")
        for name in PALETTES:
            theme.apply_palette(name)
            assert theme.contrast(theme.SELECT_TEXT, theme.SELECT) >= 3.0, name          # rc.3 : sélection pleine
    finally:
        theme.apply_palette(theme.DEFAULT_THEME)


def test_c267_logo_is_a_fixed_violet_tile():
    """Option C (auteur, 10/12) : logo fixe violet #7C5CE0, barres blanches, quelle que soit la couleur choisie."""
    from djsync.ui.logo import BRAND, bar_color, logo_image
    from djsync.ui.palettes import DEFAULT_THEME, PALETTES, RETIRED
    from djsync.ui.theme import contrast

    assert BRAND == PALETTES[DEFAULT_THEME] == "#7C5CE0" and contrast("#FFFFFF", BRAND) >= 4.5
    assert RETIRED["amethyst"] == "violet"                                # couleur remplacée : réglage repris
    assert logo_image(64, "#F5FF3D").tobytes() == logo_image(64, "#2FBF5B").tobytes() == logo_image(64).tobytes()
    img = logo_image(100, "#7C5CE0").convert("RGB")
    assert img.getpixel((6, 50)) == (0x7C, 0x5C, 0xE0)           # bord gauche : la tuile à l'accent
    r, g, b = img.getpixel((56, 50))                              # une barre : claire
    assert min(r, g, b) > 200
    assert bar_color("#7C5CE0") == bar_color("#F5FF3D") == "#FFFFFF"     # logo de l'app : toujours blanches


def test_c267_color_swatches_are_plain_squares():
    """Décision de l'auteur (10/12) : pour choisir une couleur, de simples carrés de la couleur, pas des logos."""
    from djsync.ui.logo import swatch_image

    img = swatch_image(100, "#F5FF3D").convert("RGBA")
    assert img.getpixel((50, 50))[:3] == img.getpixel((20, 80))[:3] == (0xF5, 0xFF, 0x3D)
    framed = swatch_image(100, "#F5FF3D", "#0B0F1A").convert("RGB")
    assert framed.getpixel((8, 50)) == (0x0B, 0x0F, 0x1A) and framed.getpixel((50, 50)) == (0xF5, 0xFF, 0x3D)


def test_c267_settings_style_tiles_restyle_the_app(demo):  # noqa: F811
    from djsync.ui import theme

    v = demo.views["settings"]
    assert set(v.style_tiles) == {"recoredbox", "vibe", "ios", "vintage"} and v.style_tiles["recoredbox"].isChecked()
    try:
        v.style_tiles["vibe"].click()
        assert demo.ctrl.settings.ui_style == "vibe"
        assert pump(demo, 3, lambda: theme.CURRENT_STYLE == "vibe")
        assert theme.CURRENT_BACKGROUND == demo.ctrl.settings.background          # rc.2 (C290) : fond inchangé
        assert demo.views["settings"].style_tiles["vibe"].isChecked()                 # vues reconstruites
    finally:
        demo.views["settings"]._style_changed("recoredbox")
        assert pump(demo, 3, lambda: theme.CURRENT_STYLE == "recoredbox")
    assert not demo.errors


# ------------------------------------------------------------------ C268 : logo animé
def test_c268_wave_passes_through_the_bars():
    from djsync.ui.logo import WAVE_PERIOD, wave_scales

    assert wave_scales(0.0) == [1.0] * 6 or wave_scales(0.0)[0] == pytest.approx(1.0)
    peak = wave_scales(0.32)
    assert peak[0] == pytest.approx(1.35, abs=0.01) and peak[-1] == pytest.approx(1.0)   # la 1re d'abord
    late = wave_scales(0.32 + 5 * 0.08)
    assert late[5] == pytest.approx(1.35, abs=0.01)                                     # puis la dernière
    assert wave_scales(WAVE_PERIOD - 0.1) == [1.0] * 6                                  # 1,2 s de repos
    assert all(s <= 1.35 for t in range(40) for s in wave_scales(t * 0.05))


def test_c268_animated_logo_runs_only_when_allowed(qtbot=None):
    from PySide6.QtWidgets import QApplication

    from djsync.ui import motion
    from djsync.ui.logo import AnimatedLogo

    QApplication.instance() or QApplication([])
    w = AnimatedLogo(40, "#7C5CE0")
    motion.force(False)
    try:
        w.start()
        assert not w.running() and w.scales() is None                     # mode léger / animations réduites
        motion.force(True)
        w.start()
        assert w.running() and w.scales() is not None
        w.grab()                                                            # se dessine sans erreur
        w.stop()
        assert not w.running()
    finally:
        motion.force(None)


def test_c268_splash_animates_and_stops(motion_on):
    from PySide6.QtWidgets import QApplication

    from djsync.ui import splash

    app = QApplication.instance() or QApplication([])
    s = splash.Splash(app)
    try:
        assert s.timer is not None and s.timer.isActive()
        rest = s.frame(None).toImage()
        moving = s.frame([1.35] * 6).toImage()
        assert rest != moving
    finally:
        s.close()
    assert s.widget is None and s.timer is None


def test_c268_light_mode_keeps_everything_still(monkeypatch):
    from djsync.ui import motion

    motion.force(None)
    monkeypatch.setattr(motion, "_system", True)
    motion.set_light(True)
    try:
        assert not motion.enabled()
    finally:
        motion.set_light(False)
    assert motion.enabled()


# ------------------------------------------------------------------ C269 : retours visuels brefs
def test_c269_changed_row_flashes(demo, motion_on):  # noqa: F811
    import dataclasses

    from djsync.ui.views.library_view import track_marks

    lib = _library(demo)
    before = track_marks(lib.all_tracks)
    x = lib.all_tracks[0]
    lib.all_tracks[0] = dataclasses.replace(x, title=x.title + " (fixed)", bpm=128.0)
    lib._flash_changed(before)
    iid = str(x.content_id)
    assert lib.table.flash_level(iid) > 0.5
    assert all(lib.table.flash_level(str(y.content_id)) == 0 for y in lib.all_tracks[1:])
    lib.table.grab()                                                       # le flash se peint
    assert pump(demo, 2, lambda: lib.table.flash_level(iid) == 0)         # 400 ms, puis plus rien
    assert not demo.errors


def test_c269_nothing_moves_without_motion(demo):  # noqa: F811
    from djsync.ui import motion

    lib = _library(demo)
    motion.force(False)
    try:
        assert not lib.table.flash([lib.table.all_rows()[0].iid])
        assert not lib.blink_playlists([lib.playlists[0].playlist_id])
        assert not motion.flash_text(lib, "#FF0000", "#FFFFFF")
    finally:
        motion.force(None)


def test_c269_target_playlist_blinks_once(demo, motion_on):  # noqa: F811
    lib = _library(demo)
    p = next(p for p in lib.playlists if not p.is_folder)
    assert lib.blink_playlists([p.playlist_id])
    from PySide6.QtCore import Qt

    def brush():                              # relu à chaque fois : la liste peut être refaite pendant l'attente (CI macOS)
        return lib._items[f"p{p.playlist_id}"].background(0).style()

    assert pump(demo, 1, lambda: brush() != Qt.NoBrush)
    assert pump(demo, 2, lambda: brush() == Qt.NoBrush)   # une fois, puis le fond d'origine
    assert not demo.errors


def test_c269_counter_flash_and_gauge_glide(demo, motion_on):  # noqa: F811
    from PySide6.QtWidgets import QLabel, QProgressBar

    from djsync.ui import theme

    lbl = QLabel("3", demo)
    lbl.show()
    assert motion_on.flash_text(lbl, theme.ACCENT, theme.DIM)
    assert pump(demo, 0.2, lambda: "color" in lbl.styleSheet())
    assert pump(demo, 2, lambda: lbl.styleSheet() == "")                   # le thème reprend la main
    bar = QProgressBar(demo)
    bar.setRange(0, 1000)
    bar.show()
    bar.setValue(200)
    assert motion_on.glide(bar, 800)
    assert pump(demo, 2, lambda: bar.value() == 800)
    lbl.deleteLater()
    bar.deleteLater()


def test_c269_check_draws_after_a_safe_eject(demo, motion_on):  # noqa: F811
    from djsync.ui import motion

    empty = motion.check_pixmap(16, "#FFFFFF", 0.0).toImage()
    half = motion.check_pixmap(16, "#FFFFFF", 0.5).toImage()
    full = motion.check_pixmap(16, "#FFFFFF", 1.0).toImage()
    assert empty != half != full
    demo.ctrl.message("ok", "ready")
    demo.ctrl._emit("ejected", None)
    anim = demo.toast_icon.property("_check_anim")
    assert anim is not None
    assert pump(demo, 2, lambda: anim.state() == anim.State.Stopped)
    assert not demo.errors


# ------------------------------------------------------------------ C272 : premier lancement en pleine page
def test_c272_full_page_quick_and_custom_paths(demo, monkeypatch):  # noqa: F811
    from djsync.i18n import t
    from djsync.ui.welcome import CUSTOM, QUICK, WelcomeDialog

    monkeypatch.setattr(demo.ctrl.settings, "save", lambda *a, **k: None)
    w = WelcomeDialog(demo, demo.ctrl)
    assert w.parent() is demo and w.geometry() == demo.rect() and demo.startup_dialog_open()
    assert w.keys() == ["lang", "path", *QUICK, "ready"]
    assert w.progress_text() == t("welcome.progress", i=1, n=5, left=4)       # rc.2 (C290, C294) ; rc.5 : + Couleurs
    assert not w.back_btn.isEnabled()
    w.next_btn.click()
    assert w.current_key() == "path"
    w.path_buttons["custom"].click()
    assert w.keys() == ["lang", "path", *CUSTOM, "ready"]
    assert w.progress_text() == t("welcome.progress", i=2, n=7, left=5)      # rc.3 (C303) ; rc.5 (C317) : + Couleurs
    w.next_btn.click()
    assert w.current_key() == "appearance" and set(w.style_tiles) == {"recoredbox", "vibe", "ios", "vintage"}
    w.back_btn.click()
    assert w.current_key() == "path"
    w.path_buttons["quick"].click()
    w.next_btn.click()
    assert w.current_key() == "appearance" and set(w.style_tiles) == {"recoredbox", "vibe", "ios", "vintage"}
    w.next_btn.click()
    assert w.current_key() == "colors" and w.color_buttons                    # 1.5.0-rc.5 (C317) : page à part
    w.next_btn.click()
    assert w.current_key() == "ready" and w.start_btn is not None and not w.skip_btn.isVisible()
    w.start_btn.click()
    assert demo.ctrl.settings.welcome_done and not w.winfo_exists() and not demo.startup_dialog_open()
    assert not demo.errors


def test_c272_skip_page_keeps_the_default(demo, monkeypatch):  # noqa: F811
    from djsync.ui import theme
    from djsync.ui.welcome import WelcomeDialog

    s = demo.ctrl.settings
    monkeypatch.setattr(s, "save", lambda *a, **k: None)
    w = WelcomeDialog(demo, demo.ctrl)
    w.go("style")
    w.style_tiles["vibe"].click()
    assert s.ui_style == "vibe" and pump(demo, 2, lambda: theme.CURRENT_STYLE == "vibe")
    w.skip_page_btn.click()                                     # la valeur par défaut revient, page suivante
    assert s.ui_style == "ios" and w.current_key() == "colors"    # parcours Rapide ; rc.4 (C306) : Liquid ; rc.5 : Couleurs
    assert pump(demo, 2, lambda: theme.CURRENT_STYLE == "ios")
    w.close()
    assert not demo.errors


def test_c272_skip_all_goes_home_without_tour(demo, monkeypatch):  # noqa: F811
    from djsync.ui import tour
    from djsync.ui.welcome import WelcomeDialog

    monkeypatch.setattr(tour, "OFFER_AT_START", True)
    started = []
    monkeypatch.setattr(tour, "start", lambda win: started.append(win))
    s = demo.ctrl.settings
    monkeypatch.setattr(s, "save", lambda *a, **k: None)
    s.tour_state = ""
    demo.show_view("library")
    w = WelcomeDialog(demo, demo.ctrl)
    w._path = "custom"
    w.go("quality")
    w.skip_btn.click()
    assert s.zoom == 100 and s.welcome_done and s.tour_state == "later"
    assert demo._current == "home"
    pump(demo, 0.5, lambda: False)
    assert started == [] and not w.winfo_exists()
    assert not demo.errors

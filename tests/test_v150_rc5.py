"""1.5.0-rc.5 : retours de la rc.4 (B149, B150, B151), Liquid d'après le moodboard rc.5 (C314, C320), Paramètres
(C316, C323), animations (C315), premier accueil (C317), en-tête de playlist (C319), états vides (C321), vu-mètre
d'Analog (C322)."""
from __future__ import annotations

import pytest

from .qt_util import pump
from .test_v122 import demo, usb  # noqa: F401  (fixtures)
from .test_v150_rc3 import STYLES, _library, _use, quiet  # noqa: F401


@pytest.fixture
def anim():
    from djsync.ui import motion

    motion.force(True)
    motion.set_level("all")
    yield motion
    motion.force(None)
    motion.set_level("all")


# ------------------------------------------------------------------ B149 : haut de l'Accueil en Liquid
def test_b149_home_top_has_no_opaque_background_under_the_glass(quiet):  # noqa: F811
    quiet.resize(1280, 760)
    _use(quiet, "ios")
    quiet.show_view("home")
    home = quiet.views["home"]
    bar = next(b for b in quiet._sticky.bars.values() if b._page is home)
    assert home.top.parentWidget() is bar
    assert home.top.property("liquidClear") is True                     # plus de fond noir (QWidget { BG })
    assert pump(quiet, 2, lambda: bar.isVisible())
    img = bar.grab().toImage()
    from PySide6.QtGui import QColor

    from djsync.ui import theme

    c = QColor(img.pixel(img.width() - 4, img.height() // 2))
    assert c.name().upper() != theme.BG.upper()                        # le fondu passe à travers le verre
    assert not quiet.errors


# ------------------------------------------------------------------ B150 : flash dans la Bibliothèque
@pytest.mark.parametrize("style", STYLES)
def test_b150_changed_row_flashes_in_the_library(quiet, anim, style):  # noqa: F811
    from djsync.ui.views.library_view import track_marks

    quiet.resize(1280, 760)
    _use(quiet, style)
    lib = _library(quiet)
    before = track_marks(lib.all_tracks)
    first = lib.all_tracks[0]
    before[first.content_id] = ("autre",) + tuple(before[first.content_id][1:])
    lib._flash_changed(before)
    assert lib.table.flash_level(str(first.content_id)) > 0
    lib.table.viewport().repaint()


def test_b150_rows_not_yet_loaded_flash_when_they_arrive(anim):
    from PySide6.QtWidgets import QApplication

    from djsync.ui.table import Column, Row, TrackTable

    QApplication.instance() or QApplication([])
    tbl = TrackTable(None, [Column("title", "T", 160)])
    tbl.resize(400, 300)
    tbl.set_rows([Row("1", {"title": "a"})])
    assert tbl.flash(["2"])                                       # pas encore là : attendu
    assert tbl.flash_level("2") == 0
    tbl.set_rows([Row("1", {"title": "a"}), Row("2", {"title": "b"})])
    assert tbl.flash_level("2") > 0


def test_c315_added_row_glides_in_then_flashes(anim):
    from PySide6.QtWidgets import QApplication

    from djsync.ui.table import Column, Row, TrackTable

    QApplication.instance() or QApplication([])
    tbl = TrackTable(None, [Column("title", "T", 160)])
    tbl.resize(400, 300)
    tbl.set_rows([Row("1", {"title": "a"}), Row("2", {"title": "b"})])
    tbl.flash([], arrived=["2"])
    assert tbl.arrive_level("2") > 0 and tbl.flash_level("2") == 0
    anim.set_level("essential")                                   # sans « Toutes » : flash seul
    tbl.flash([], arrived=["1"])
    assert tbl.arrive_level("1") == 0 and tbl.flash_level("1") > 0


# ------------------------------------------------------------------ B151 : couleur d'accent et fond
def test_b151_accent_picker_has_every_colour_once_and_other(quiet):  # noqa: F811
    from djsync.ui.palettes import FAMILIES, PALETTES

    quiet.resize(1280, 760)
    _use(quiet, "vibe")
    view = quiet.views["settings"]
    quiet.show_view("settings")
    view.show_section("appearance")
    picker = view.accent_picker
    names = [b.accessibleName() for b in picker.buttons.values()]
    assert len(names) == len(set(names))                           # plus de « Violet » en double
    assert not picker.drawer.isHidden()                             # rc.6 (C330) : déplié d'office
    keys = {k for k, _b in picker._extra}
    assert set(k for fam in FAMILIES.values() for k in fam) <= keys and set(PALETTES) <= keys
    picker.pick("teal")
    assert pump(quiet, 5, lambda: quiet.ctrl.settings.theme == "teal")
    view = quiet.views["settings"]
    assert pump(quiet, 5, lambda: view.accent_picker.current == "teal")


def test_b151_free_colour_for_accent_and_background(quiet, monkeypatch):  # noqa: F811
    from djsync.ui import settings_kit, theme

    _use(quiet, "vibe")
    quiet.show_view("settings")
    view = quiet.views["settings"]
    view.show_section("appearance")
    monkeypatch.setattr(settings_kit, "pick_free_color", lambda *_a: "#12AB34")
    view.accent_picker.other_btn.click()
    assert pump(quiet, 5, lambda: quiet.ctrl.settings.theme == "#12AB34" and theme.ACCENT)
    assert theme.accent_name("#12AB34").endswith("(#12AB34)")
    view = quiet.views["settings"]
    assert pump(quiet, 5, lambda: hasattr(view, "bg_picker"))
    view.bg_picker.other_btn.click()
    assert pump(quiet, 5, lambda: quiet.ctrl.settings.background == "#12AB34")
    assert theme.CURRENT_BACKGROUND == "#12AB34" and theme.luminance(theme.BG) <= 0.031
    assert set(theme.TINTS) <= {k for k, _b in quiet.views["settings"].bg_picker._extra}
    assert not quiet.errors


# ------------------------------------------------------------------ C314 : Liquid façon moodboard
def test_c314_liquid_material(quiet):  # noqa: F811
    from djsync.ui import liquid, theme

    _use(quiet, "ios")
    assert theme.TINTS["ios"][:2] == ("#121212", "#181818") and theme.STYLE_LOOKS["ios"][2] == "violet"
    c = theme.liquid_colors()
    css = theme.stylesheet()
    assert 'kind="tab"' in css and "font-weight: 700" in css and c["fade"] != theme.BG    # rc.6 (C325) : plus fin
    assert theme.nav_active_icon() == theme.TEXT and theme.play_icon() == theme.BG
    assert isinstance(quiet._sticky.fade, liquid.Fade)
    assert pump(quiet, 2, lambda: quiet.stack.currentWidget().property("liquidClear") in (None, True))
    from djsync.i18n import en, fr

    for cat in (en.STRINGS, fr.STRINGS):                              # le nom de l'app copiée n'apparaît pas
        assert "spotify" not in (cat["style.ios_tip"] + cat["style.ios_line"]).lower()
    assert not quiet.errors


def test_c314_fade_painted_at_the_top_of_every_page(quiet):  # noqa: F811
    from PySide6.QtGui import QColor

    from djsync.ui import theme

    quiet.resize(1280, 760)
    _use(quiet, "ios")
    for key in ("home", "library", "settings", "downloads"):
        quiet.show_view(key)
        pump(quiet, 0.3, lambda: False)
        img = quiet.stack.grab().toImage()

        def blue(y):                                            # moyenne sur la ligne (boutons et textes compris)
            xs = range(10, img.width() - 10, 15)
            return sum(QColor(img.pixel(x, y)).blue() for x in xs) / len(xs)

        assert blue(3) > blue(img.height() - 140) + 8, key                   # violet en haut, noir plus bas
    _use(quiet, "recoredbox")
    assert quiet.__dict__.get("_sticky") is None or not theme.is_ios()


# ------------------------------------------------------------------ C320 : lecteur teinté par la pochette
def test_c320_player_tinted_by_cover_in_liquid_only(quiet):  # noqa: F811
    from PIL import Image

    from djsync.ui import motion
    from djsync.ui.player_bar import dominant_color

    assert dominant_color(Image.new("RGB", (40, 40), (200, 30, 30))) == "#C81E1E"
    assert dominant_color(None) is None
    _use(quiet, "ios")
    bar = quiet.player_bar
    plain = bar.box.tint_top.name()
    bar.cover_color = "#FF2000"
    assert bar.apply_cover_tint() and bar.box.tint_top.name() != plain
    motion.set_light(True)
    try:
        assert not bar.apply_cover_tint() and bar.box.tint_top.name() == plain    # coupé en mode léger
    finally:
        motion.set_light(False)
    _use(quiet, "vibe")
    quiet.player_bar.cover_color = "#FF2000"
    assert not quiet.player_bar.apply_cover_tint()


# ------------------------------------------------------------------ C316, C323 : Paramètres
def test_c316_appearance_section_and_accessibility(quiet):  # noqa: F811
    from djsync.ui.settings_kit import StyleGrid

    quiet.show_view("settings")
    view = quiet.views["settings"]
    assert [b.objectName() for b in view.section_cards("appearance")] == ["card_colors"]
    assert [b.objectName() for b in view.section_cards("general")][:4] == [
        "card_interface", "card_size", "card_help", "card_motion"]                    # rc.7 (C348)
    assert isinstance(view.style_grid, StyleGrid) and tuple(view.style_tiles) == STYLES
    assert view.style_grid.cols == 4                                # rc.6 (C329) : 4 petites miniatures en ligne
    view.show_section("appearance")
    pump(quiet, 0.3, lambda: False)
    sizes = {(t.width(), t.height()) for t in view.style_tiles.values()}
    assert len(sizes) == 1                                                             # même taille
    assert view.section_of(view.brightness_menu) == "appearance"
    assert view.section_of(view.motion_menu) == "general"


def test_c323_rows_segments_and_switches(quiet):  # noqa: F811
    from djsync.ui.settings_kit import Segmented, SettingRow
    from djsync.ui.widgets import Switch

    quiet.show_view("settings")
    view = quiet.views["settings"]
    for name in ("lang_menu", "sidebar_menu", "light_menu", "tempo_grid", "wave_style", "notation",
                 "watch_target", "keep", "merge_undo", "report_menu", "brightness_menu", "motion_menu"):
        assert isinstance(getattr(view, name), Segmented), name
    assert all(isinstance(b, Switch) for b in view.reanalyse_vars.values())
    rows = [w for w in view.findChildren(SettingRow)]
    assert rows and all(r.title.text() for r in rows)
    light_row = next(r for r in rows if view.light_menu in r.right.findChildren(Segmented))
    assert light_row.help.text()                                    # aide sous le titre
    # même lecture qu'une liste déroulante : l'enregistrement automatique suit
    s = quiet.ctrl.settings
    view.notation.setCurrentIndex(view.notation.findText(view._notation_labels["camelot"]))
    assert pump(quiet, 3, lambda: s.key_notation == "camelot")
    view.light_menu.setCurrentText(view._light_labels["on"])
    assert pump(quiet, 3, lambda: s.light_mode == "on")
    view.brightness_menu.setCurrentText(view._brightness_labels["dark"])
    assert s.light_mode == "on"                     # la luminosité ne touche plus le mode léger (même nom avant)


def test_c323_narrow_row_puts_the_title_above(quiet):  # noqa: F811
    from djsync.ui.settings_kit import SettingRow
    from PySide6.QtWidgets import QBoxLayout

    row = SettingRow("Titre", [], "Aide")
    row.resize(300, 80)
    row._apply(row.width() < 560)
    assert row._box.direction() == QBoxLayout.TopToBottom
    row._apply(False)
    assert row._box.direction() == QBoxLayout.LeftToRight


# ------------------------------------------------------------------ C315 : animations
def test_c315_motion_levels_and_setting(quiet, monkeypatch):  # noqa: F811
    from djsync.ui import motion

    monkeypatch.setattr(motion, "_system", True)
    motion.force(None)
    motion.set_level("all")
    assert motion.enabled() and motion.rich()
    motion.set_level("essential")
    assert motion.enabled() and not motion.rich()
    motion.set_level("none")
    assert not motion.enabled() and not motion.rich()
    motion.set_level("all")
    quiet.show_view("settings")
    view = quiet.views["settings"]
    view.motion_menu.setCurrentText(view._motion_labels["essential"])
    assert quiet.ctrl.settings.animations == "essential" and motion.level() == "essential"
    view.motion_menu.setCurrentText(view._motion_labels["all"])
    assert motion.level() == "all"


def test_c315_hover_play_on_rows_and_live_card(quiet, anim):  # noqa: F811
    lib = _library(quiet)
    assert not lib.table.hover_play                                # rc.6 (C324) : retiré de la Bibliothèque
    lib.table.hover_play = True                                    # le mécanisme reste (tableau générique)
    assert lib.table.play_rect(0) is not None
    anim.set_level("essential")
    assert lib.table.play_rect(0) is None                          # agrément : seulement avec « Toutes »
    anim.set_level("all")
    played = []
    lib.table.on_double = played.append
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    r = lib.table.play_rect(0)
    QTest.mouseClick(lib.table.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(r.center()))
    assert played == [lib.table.displayed_rows()[0].iid]
    home = quiet.views["home"]
    assert home.live_card.hover_play is not None


def test_c315_selection_actions_slide_and_playlists_panel_glides(quiet, anim):  # noqa: F811
    quiet.resize(1280, 760)
    lib = _library(quiet)
    lib.table.select([lib.table.displayed_rows()[0].iid])
    assert pump(quiet, 2, lambda: lib.sel_btn.property("_slide_anim") is not None)
    lib.fold_playlists(True)
    assert lib.playlists_folded
    lib.fold_playlists(False)
    assert not lib.playlists_folded and getattr(lib, "_nav_anim", None) is not None


# ------------------------------------------------------------------ C317 : premier accueil
@pytest.mark.parametrize("style", ["ios", "recoredbox"])
def test_c317_style_page_big_2x2_without_scrolling(quiet, style):  # noqa: F811
    from djsync.ui.welcome import CUSTOM, QUICK, WelcomeDialog

    assert QUICK == ("appearance", "colors") and CUSTOM[:2] == QUICK
    quiet.resize(1280, 720)
    _use(quiet, style)
    w = WelcomeDialog(quiet, quiet.ctrl, step=1)
    try:
        for key in ("appearance", "colors"):
            w.go(key)
            pump(quiet, 0.3, lambda: False)
            assert w.scroll.verticalScrollBar().maximum() == 0, key           # aucune page ne défile
        w.go("appearance")
        pump(quiet, 0.3, lambda: False)
        tiles = list(w.style_tiles.values())
        assert len(tiles) == 4 and min(t.width() for t in tiles) > 0.38 * quiet.width()   # grandes miniatures
        assert max(t.height() for t in tiles) - min(t.height() for t in tiles) <= 2              # même taille
        assert len({t.width() for t in tiles}) <= 2
        w.go("colors")
        assert w.color_buttons and w.colors_box.isHidden()
        w.more_colors.click()
        assert not w.colors_box.isHidden()
    finally:
        w.close()


# ------------------------------------------------------------------ C319 : image de l'en-tête de playlist
def test_c319_mosaic_gradient_and_own_photo(quiet, tmp_path):  # noqa: F811
    from PIL import Image

    from djsync.ui.playlist_art import images_dir

    quiet.resize(1280, 760)
    _use(quiet, "ios")
    lib = _library(quiet)
    assert lib.art.isVisible() and lib.art.kind == "gradient"                  # Tous les sons : dégradé
    pl = next(p for p in lib.playlists if not p.is_folder and p.track_count)
    lib._goto(f"p{pl.playlist_id}")
    assert pump(quiet, 5, lambda: len(lib.table.displayed_rows()) == pl.track_count)
    pump(quiet, 0.5, lambda: False)
    assert lib.art.kind in ("gradient", "cover", "mosaic")       # rc.6 (C326) : selon les vraies pochettes
    photo = tmp_path / "photo.png"
    Image.new("RGB", (800, 500), (10, 200, 120)).save(photo)
    assert lib.change_art(str(photo))
    name = quiet.ctrl.settings.playlist_images[lib._art_key()]
    assert (images_dir() / name).is_file() and lib.art.kind == "photo"
    root = str(quiet.ctrl.drive.root)
    assert not str(images_dir()).startswith(root)                               # jamais sur la clé
    lib.art.show_mosaic([None] * 4, lib.loader, ("test", 4))      # rc.6 (C326) : aucune pochette -> dégradé
    assert pump(quiet, 5, lambda: lib.art.kind == "gradient")
    lib.art._key = None
    lib.reset_art()
    assert lib._art_key() not in quiet.ctrl.settings.playlist_images and not (images_dir() / name).exists()
    _use(quiet, "recoredbox")
    assert not quiet.views["library"].art.isVisible()


# ------------------------------------------------------------------ C321 : états vides
@pytest.mark.parametrize("style", STYLES)
def test_c321_empty_states_drawn_with_the_useful_button(quiet, style):  # noqa: F811
    from djsync.ui.empty_state import EmptyArt
    from djsync.ui.table import Column, TrackTable

    _use(quiet, style)
    tbl = TrackTable(None, [Column("title", "T", 160)])
    tbl.resize(500, 400)
    hits = []
    tbl.set_empty("playlist", "Titre", "Phrase", actions=[("Rechercher", lambda: hits.append(1))])
    tbl.set_rows([])
    tbl.show()
    e = tbl._empty
    assert e.isVisible() and e.title.text() == "Titre" and len(e.buttons) == 1
    assert e.art.kind() == {"vibe": "line", "ios": "glass", "recoredbox": "square", "vintage": "lcd"}[style]
    e.buttons[0].click()
    assert hits == [1]
    assert isinstance(e.art, EmptyArt)
    tbl.close()


def test_c321_library_empty_playlist_and_no_drive(quiet):  # noqa: F811
    from djsync.i18n import t

    lib = _library(quiet)
    lib._empty_no_drive()
    assert lib.table._empty_title == t("empty.no_drive_title") and lib.table._empty_actions
    view = quiet.views["search"]
    view._show_results([])
    assert view.table._empty.isVisible() or view.table._empty_title == t("empty.search_title")
    assert [a[0] for a in view.table._empty_actions] == [t("empty.search_hq"), t("empty.search_slsk")]


# ------------------------------------------------------------------ C322 : vu-mètre d'Analog
def test_c322_vu_meter_in_analog_only(quiet, anim):  # noqa: F811
    from djsync.audio.player import peak_levels

    import struct

    data = struct.pack("<4h", 16384, -32768, -8192, 1000)
    left, right = peak_levels(data)
    assert abs(left - 0.5) < 0.01 and abs(right - 1.0) < 0.01
    _use(quiet, "vibe")
    assert quiet.player_bar.vu is None and not quiet.ctrl.player.meter
    _use(quiet, "vintage")
    vu = quiet.player_bar.vu
    assert vu is not None and quiet.ctrl.player.meter
    vu.tick((0.9, 0.3))
    assert vu.level[0] > vu.level[1] > 0 and vu.peak[0] >= 0.9
    vu.tick((0.0, 0.0))
    assert vu.peak[0] >= 0.9                                       # crête maintenue
    assert vu.segment_color(13, 14) != vu.segment_color(0, 14)
    anim.force(False)                                              # Aucune / mode léger : figé
    vu.tick((1.0, 1.0))
    assert vu.level == [0.0, 0.0] and not vu._timer.isActive()


# ------------------------------------------------------------------ mesures permanentes (B148, C310)
def test_rc5_measures_stay_under_their_limits(quiet):  # noqa: F811
    """Les mesures de la rc.4 restent sous leur seuil avec le Liquid de la rc.5 (fondu, conteneurs transparents)."""
    from .qt_util import SLOW
    from .test_v150_rc4 import _repaint_ms

    quiet.resize(1600, 900)
    _use(quiet, "ios")
    lib = _library(quiet)
    t = lib.table
    cells = t.model().rowCount() * sum(1 for i in range(t.model().columnCount()) if not t.isColumnHidden(i))
    ms = _repaint_ms(t) * 80 / max(1, cells)
    print(f"rc.5 Liquid: {ms:.1f} ms / 80 cells")
    assert ms < 16 * SLOW

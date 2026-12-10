"""1.5.0-rc.2 : retours de la rc.1 ; trois styles (C297 reCOREdbox, C298 Core, C299 macOS). B141 (icônes après mise à jour), B142 (question de la bibliothèque du PC après
l'accueil), B143 (son amené à l'écran), C288 (aperçu réel des styles), C289 (changement d'apparence rapide, voile),
C290 (page Apparence, choix indépendants, fond « Gris neutre »), C291 (zoom : exemple et sans gel), C292 (qualité :
tout déplié, qualités réelles), C293 (exemple de chaque forme d'onde), C294 (dernière page de l'accueil),
C295 (reCOREdbox façon Rekordbox), C296 (tuile Transférer et synchroniser)."""
from __future__ import annotations

from pathlib import Path

import pytest

from .qt_util import pump
from .test_v122 import demo, usb  # noqa: F401  (fixtures)

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def quiet(demo, monkeypatch):  # noqa: F811
    monkeypatch.setattr(demo.ctrl.settings, "save", lambda *a, **k: None)
    return demo


# ------------------------------------------------------------------ B141
def test_b141_app_icon_png_is_the_new_logo():
    from PIL import Image

    im = Image.open(ROOT / "packaging" / "djsync_icon.png").convert("RGB")
    assert im.size == (1024, 1024)
    assert im.getpixel((512, 128)) == (0x7C, 0x5C, 0xE0)                 # tuile violette du logo fixe (C267)


def test_b141_icons_refreshed_once_per_version(quiet, monkeypatch):
    from djsync import full_version
    from djsync.core import shortcut

    assert shortcut.refresh_icons(("x",), platform="linux") is False
    calls = []
    monkeypatch.setattr(shortcut, "refresh_icons", lambda paths=(), platform=None: calls.append(paths) or True)
    s = quiet.ctrl.settings
    s.icons_version = "0.0.1"
    quiet.ctrl._refresh_system_icons()
    assert s.icons_version == full_version() and pump(quiet, 3, lambda: len(calls) == 1)
    quiet.ctrl._refresh_system_icons()
    pump(quiet, 0.3, lambda: False)
    assert len(calls) == 1
    assert not quiet.errors


def test_b141_windows_shortcut_is_recreated(tmp_path, monkeypatch):
    from djsync.core import shortcut

    dest = tmp_path / "DJSync.lnk"
    dest.write_text("old")
    ran = []
    monkeypatch.setattr(shortcut.subprocess, "run", lambda *a, **k: ran.append(a))
    exe = tmp_path / "DJSync.exe"
    exe.write_text("x")
    shortcut.create(dest, exe, platform="win32")
    assert not dest.exists() and ran                     # l'ancien raccourci part, le nouveau est écrit à neuf


# ------------------------------------------------------------------ B142
def test_b142_local_offer_waits_for_the_welcome(quiet):
    from djsync.ui.welcome import WelcomeDialog

    shown = []
    quiet._show_local_offer = lambda local, host: shown.append(host)
    w = WelcomeDialog(quiet, quiet.ctrl)
    quiet._local_offer(object(), "PC")
    pump(quiet, 1.2, lambda: False)
    assert shown == [] and [n for n, _f in quiet._startup_queue] == ["local_offer"]
    w.close()
    assert pump(quiet, 3, lambda: shown == ["PC"])
    assert not quiet.errors


# ------------------------------------------------------------------ B143
def test_b143_reveal_selects_and_scrolls(quiet):
    lib = quiet.views["library"]
    quiet.show_view("library")
    assert pump(quiet, 10, lambda: bool(lib.table.displayed_rows()))
    last = lib.table.displayed_rows()[-1]
    quiet.show_view("home")
    quiet.player_bar._shown_track = type("T", (), {"content_id": int(last.iid)})()
    quiet.player_bar._title_clicked(None)
    assert quiet.current == "library"
    assert pump(quiet, 3, lambda: [r.iid for r in lib.table.selected_rows()] == [last.iid])
    r = lib.table._index_of(last.iid)
    assert pump(quiet, 3, lambda: lib._row_visible(r))
    assert not quiet.errors


# ------------------------------------------------------------------ C289, C291 : reconstruction rapide
def test_c289_restyle_rebuilds_only_the_shown_view(quiet):
    quiet.show_view("library")
    old = quiet.views["library"]
    quiet.ctrl.settings.theme = "aqua"
    quiet.ctrl._emit("restyle")
    assert pump(quiet, 3, lambda: quiet.views.get("library") is not old and quiet.views.get("library") is not None)
    assert quiet.views.is_built("library") and not quiet.views.is_built("settings")
    assert "settings" in quiet.views and list(quiet.views)[0] == "home"
    quiet.show_view("settings")
    assert quiet.views.is_built("settings") and quiet.current == "settings"
    assert not getattr(quiet, "_veil_w").isVisible()
    assert not quiet.errors


def test_c291_zoom_goes_through_the_fast_rebuild(quiet):
    quiet.show_view("home")
    quiet.ctrl.settings.zoom = 120
    quiet.ctrl._emit("restyle")
    assert pump(quiet, 3, lambda: getattr(quiet, "_built_zoom", 0) == 120)
    from djsync.ui import theme

    assert theme.zoom() == pytest.approx(1.2) and not quiet.views.is_built("settings")
    assert not quiet.errors


# ------------------------------------------------------------------ C290, C297 : page Apparence, couleurs par style
def test_c290_c297_backgrounds_defaults_and_migration():
    from djsync.settings import Settings
    from djsync.ui import theme

    s = Settings()
    assert (s.ui_style, s.background, s.brightness, s.theme) == ("recoredbox", "rekordbox", "dark", "rekordbox_blue")
    assert theme.background_colors("neutral", "dark") == theme.RECOREDBOX_DARK
    for style in theme.STYLES:                                   # le style ne change pas les couleurs d'un fond
        assert theme.background_colors("default", "dark", style) == theme.TINTS["default"]
    s = Settings()
    s.background, s.settings_version, s.ui_style = "default", 2, "recoredbox"
    assert s.normalize().background == "neutral" and s.settings_version >= 3
    s = Settings()
    s.background, s.settings_version = "navy", 2
    assert s.normalize().background == "navy"
    s = Settings()
    s.ui_style = "vibe"                                          # Vibe (look générique) devient Core
    assert s.normalize().ui_style == "core"


def _look(s):
    return (s.ui_style, s.theme, s.background, s.brightness, s.zoom, s.waveform_style, s.language)


def test_c297_each_style_proposes_and_remembers_its_colours():
    from djsync.settings import Settings
    from djsync.ui import looks, theme

    s = Settings()
    assert looks.switch(s, "core") and (s.background, s.theme) == ("core", "violet")
    s.theme = "aqua"                                             # retouche dans Core
    assert looks.switch(s, "macos") and (s.background, s.theme) == ("macos", "apple_blue")
    assert looks.switch(s, "core") and s.theme == "aqua"         # retrouvée en revenant
    assert looks.switch(s, "vintage") and (s.background, s.theme) == ("vintage", "amber")
    assert looks.switch(s, "recoredbox") and s.theme == "rekordbox_blue"
    assert not looks.switch(s, "recoredbox") and not looks.switch(s, "nope")
    looks.reset(s)
    assert s.style_looks == {} and s.ui_style == theme.DEFAULT_STYLE


def test_c290_appearance_page_without_scrolling(quiet):
    from djsync.ui.welcome import CUSTOM, QUICK, WelcomeDialog

    s = quiet.ctrl.settings
    quiet.resize(1280, 690)
    w = WelcomeDialog(quiet, quiet.ctrl)
    assert QUICK == ("appearance",) and w.keys() == ["lang", "path", "appearance", "ready"]
    w.go("background")                                           # anciens noms : la page qui les contient
    assert w.current_key() == "appearance"
    assert set(w.style_tiles) == {"recoredbox", "core", "macos", "vintage"} and w.theme_tiles and w.color_buttons
    assert w.color_buttons["violet"].text() and w.color_buttons["rekordbox_blue"].text()
    assert w.bg_menu.itemIcon(0) is not None and not w.bg_menu.itemIcon(0).isNull()
    assert not w.more_colors.isChecked() and w.colors_box.isHidden()          # « Toutes les couleurs » replié
    pump(quiet, 0.3, lambda: False)
    assert w.scroll.verticalScrollBar().maximum() == 0                       # tient sans défiler
    w.more_colors.click()
    assert not w.colors_box.isHidden()
    before = _look(s)
    w.style_tiles["core"].click()                                 # le style propose ses couleurs, rien d'autre
    after = _look(s)
    assert after[0] == "core" and after[1:3] == ("violet", "core") and after[3:] == before[3:]
    w._pick_color("aqua")
    assert s.theme == "aqua" and s.ui_style == "core" and s.background == "core"
    w._pick_tint(w._bg_labels["navy"])
    assert s.background == "navy" and s.theme == "aqua" and s.ui_style == "core"
    w._pick_brightness(w._bright_labels["light"])
    assert s.brightness == "light" and s.background == "navy" and s.theme == "aqua"
    w.close()
    w = WelcomeDialog(quiet, quiet.ctrl)
    w._path = "custom"
    assert w.keys() == ["lang", "path", *CUSTOM, "ready"]
    for style in ("core", "macos", "vintage", "recoredbox"):     # aucun style ne fait défiler une page
        w._pick_style(style)
        for key in CUSTOM + ("ready",):
            w.go(key)
            pump(quiet, 0.2, lambda: False)
            assert w.scroll.verticalScrollBar().maximum() == 0, (style, key)
    w.go("appearance")
    w.skip_page_btn.click()                                       # « Passer » : apparence par défaut, page suivante
    assert (s.ui_style, s.theme, s.background, s.brightness) == ("recoredbox", "rekordbox_blue", "rekordbox", "dark")
    assert w.current_key() == "size"
    w.close()
    assert not quiet.errors


def test_c290_settings_colors_card(quiet):
    v = quiet.views["settings"]
    quiet.show_view("settings")
    assert v._featured["violet"].text() and "rekordbox_blue" in v._featured
    assert v.bg_menu.count() == len(__import__("djsync.ui.theme", fromlist=["TINTS"]).TINTS)
    assert not v.bg_menu.itemIcon(0).isNull() and not v.wave_style.itemIcon(0).isNull()
    s = quiet.ctrl.settings
    before = _look(s)
    v._style_changed("macos")
    assert _look(s)[0] == "macos" and _look(s)[4:] == before[4:]
    assert not quiet.errors


# ------------------------------------------------------------------ C288, C291, C293 : aperçus
def test_c288_previews_differ_by_style_and_zoom(quiet):
    from djsync.ui import previews, theme

    previews.clear_cache()
    state = theme.snapshot()
    rec = previews.screen_preview("recoredbox", 400, 240).toImage()
    vibe = previews.screen_preview("core", 400, 240).toImage()
    mac = previews.screen_preview("macos", 400, 240).toImage()
    assert mac != vibe and mac != rec
    assert theme.snapshot() == state                              # l'aperçu ne change pas le thème en cours
    assert rec.size() == vibe.size() and rec != vibe
    big = previews.screen_preview("recoredbox", 400, 240, zoom_percent=150).toImage()
    assert big != rec
    waves = [previews.wave_preview(k, 120, 30).toImage() for k in ("blue", "rgb", "3band")]
    assert waves[0] != waves[1] and waves[1] != waves[2] and waves[0] != waves[2]
    assert not quiet.errors


def test_c291_welcome_zoom_preview_then_applied(quiet, monkeypatch):
    from djsync.ui import welcome as wmod
    from djsync.ui.welcome import WelcomeDialog

    monkeypatch.setattr(wmod, "ZOOM_APPLY_MS", 50)
    s = quiet.ctrl.settings
    w = WelcomeDialog(quiet, quiet.ctrl)
    w._path = "custom"
    w.go("size")
    first = w.zoom_preview.pixmap().toImage()
    w._zoom(1)
    w._zoom(1)
    assert s.zoom == 100 and w.zoom_lbl.text() == "120 %"         # l'exemple suit, l'app pas encore
    assert w.zoom_preview.pixmap().toImage() != first
    assert pump(quiet, 3, lambda: s.zoom == 120)
    w.close()
    assert not quiet.errors


# ------------------------------------------------------------------ C292, C293, C294 : pages de l'accueil
def test_c292_c293_c294_welcome_pages(quiet):
    from djsync.ui.welcome import WelcomeDialog

    w = WelcomeDialog(quiet, quiet.ctrl)
    w._path = "custom"
    w.go("quality")
    assert w.more_toggle.isChecked() and not w.more_box.isHidden() and w.quality_table is not None
    w.go("waveform")
    assert set(w.wave_buttons) == {"blue", "rgb", "3band"}
    w.wave_buttons["blue"].click()
    assert quiet.ctrl.settings.waveform_style == "blue" and w.wave_buttons["blue"].isChecked()
    assert not w.wave_buttons["3band"].isChecked()
    w.go("light")                                                  # Raccourci, Aide, Mode léger : la dernière page
    assert w.current_key() == "ready"
    assert w.shortcut is not None and w.tooltips_box is not None and w.light_menu is not None
    assert w.start_btn is not None
    w.light_menu.setCurrentText(w._light_labels["on"])
    assert quiet.ctrl.settings.light_mode == "on"
    w.close()
    assert not quiet.errors


# ------------------------------------------------------------------ C295 : reCOREdbox façon Rekordbox
def test_c295_same_colours_different_shape():
    from djsync.ui import theme

    state = theme.snapshot()
    try:
        theme.use(style="recoredbox", background="neutral", brightness="dark", palette="violet", zoom_percent=100)
        rec, rec_pt = theme.stylesheet(), theme.font_pt()
        theme.use(style="core")
        vibe, vibe_pt = theme.stylesheet(), theme.font_pt()
        theme.use(style="macos")
        mac = theme.stylesheet()
        assert rec != vibe and rec_pt < vibe_pt and mac not in (rec, vibe)
        assert 'QFrame[role="panel"] { border-radius: 0; }' in rec and 'QFrame[role="panel"] { border-radius: 0; }' not in vibe
        assert "font-family: 'Archivo'" in vibe and "QProgressBar::chunk" in vibe            # Core : titres, vu-mètres
        assert f"border-radius: {theme.px(12)}px" in mac and "rgba(255, 255, 255" in mac   # macOS : arrondis, verre
        assert "border-left: 3px solid" in rec                 # trait d'accent sur l'entrée active du volet
        assert theme.FONT_DIR.joinpath("Inter-Regular.ttf").is_file()
        assert theme.FONT_DIR.joinpath("OFL-Inter.txt").is_file()
        assert theme.FONT_DIR.joinpath("Archivo-Bold.ttf").is_file() and theme.FONT_DIR.joinpath("OFL-Archivo.txt").is_file()
    finally:
        theme.restore(state)


def test_c295_table_dense_with_column_lines(quiet):
    from djsync.ui import theme
    from djsync.ui.table import _cell_colors

    lib = quiet.views["library"]
    quiet.show_view("library")
    assert pump(quiet, 10, lambda: bool(lib.table.displayed_rows()))

    assert theme.is_recoredbox()
    assert _cell_colors()[3] is not None                          # trait entre les colonnes
    rec_h = lib.table.verticalHeader().defaultSectionSize()
    quiet.ctrl.settings.ui_style = "macos"
    quiet.restyle()
    lib = quiet.views["library"]
    assert pump(quiet, 10, lambda: bool(lib.table.displayed_rows()))
    assert lib.table.verticalHeader().defaultSectionSize() > rec_h
    assert _cell_colors()[3] is None
    quiet.ctrl.settings.ui_style = "recoredbox"
    quiet.restyle()
    assert not quiet.errors


def test_c295_font_shipped_in_the_build():
    spec = (ROOT / "packaging" / "DJSync.spec").read_text(encoding="utf-8")
    assert '("../djsync/ui/fonts", "djsync/ui/fonts")' in spec
    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    assert "Inter" in notices and "OFL-1.1" in notices


# ------------------------------------------------------------------ C296
def test_c296_transfer_tile_next_to_live(quiet):
    home = quiet.views["home"]
    quiet.show_view("home")
    opened = []
    quiet.open_transfer = lambda precheck=(), sync_from=None: opened.append(sync_from)
    assert home.transfer_card.property("kind") == home.live_card.property("kind") == "live_tile"
    assert home.big_tiles.isAncestorOf(home.live_card) and home.big_tiles.isAncestorOf(home.transfer_card)
    home.transfer_card.click()
    assert opened == [None]
    assert not quiet.errors


# ------------------------------------------------------------------ C298, C299
def test_c298_core_header_upper_and_square_key(quiet):
    from djsync.ui import looks

    looks.switch(quiet.ctrl.settings, "core")
    quiet.restyle()
    lib = quiet.views["library"]
    quiet.show_view("library")
    assert pump(quiet, 10, lambda: bool(lib.table.displayed_rows()))
    from PySide6.QtCore import Qt

    title = next(str(lib.table.model().headerData(i, Qt.Horizontal)) for i, c in enumerate(lib.table.columns)
                 if c.key == "title")
    assert title == title.upper()
    assert not quiet.errors


def test_c299_window_chrome_only_on_windows_11(monkeypatch):
    from djsync.ui import glass

    monkeypatch.setattr(glass, "windows_build", lambda: 0)
    assert glass.apply_window_chrome(object(), "macos", True) is False


def test_c300_vintage_sheet():
    from djsync.ui import theme

    state = theme.snapshot()
    try:
        theme.use(style="vintage", background="vintage", brightness="dark", palette="amber", zoom_percent=100)
        sheet = theme.stylesheet()
        assert "ridge" in sheet and "qradialgradient" in sheet and "#E4E2DC" in sheet     # cadres, boutons ronds, alu
        assert theme.row_factor() == 1.85
    finally:
        theme.restore(state)

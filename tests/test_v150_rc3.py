"""1.5.0-rc.3 : quatre styles d'après le moodboard validé (C297 reCOREdbox, C299 iOS, C300 Vintage, C301 Vibe) et
retours de la rc.2 (B144 accueil au premier lancement, C302 clic sur le titre retiré, C303 page Taille retirée).

Règle des styles (auteur, 10/12) : un style change la matière, pas l'emplacement ni le fonctionnement d'une
fonction. `test_same_functions_in_every_style` passe les mêmes actions dans chaque style et compare la place des
commandes à celle de reCOREdbox.
"""
from __future__ import annotations

import pytest

from .qt_util import pump
from .test_v122 import demo, usb  # noqa: F401  (fixtures)

STYLES = ("recoredbox", "vibe", "ios", "vintage")


@pytest.fixture
def quiet(demo, monkeypatch):  # noqa: F811
    monkeypatch.setattr(demo.ctrl.settings, "save", lambda *a, **k: None)
    return demo


def _use(window, style):
    from djsync.ui import looks, theme

    looks.switch(window.ctrl.settings, style)
    window.restyle()
    assert pump(window, 3, lambda: theme.CURRENT_STYLE == style)


def _library(window):
    lib = window.views["library"]
    window.show_view("library")
    assert pump(window, 10, lambda: bool(lib.all_tracks) and bool(lib.table.displayed_rows()))
    return lib


def _select_first(window, lib):
    """1.5.0-rc.4 : premier son sélectionné, actions de la sélection montrées. Sur la CI macOS (lente), un
    rechargement de la liste juste après son premier affichage pouvait retirer la sélection : on resélectionne."""
    for _ in range(3):
        lib.table.select([lib.table.displayed_rows()[0].iid])
        if pump(window, 2, lambda: lib.sel_btn.isVisible() and lib.add_btn.isVisible()):
            return lib.table.displayed_rows()[0]
    raise AssertionError("selection not shown")


def _signature_selected(window, lib):
    """Signature prise avec un son sélectionné (actions de la sélection montrées avant et après la mesure)."""
    for _ in range(4):
        _select_first(window, lib)
        pump(window, 0.2, lambda: False)
        sig = _signature(window)
        if lib.sel_btn.isVisible() and lib.add_btn.isVisible():
            return sig
    raise AssertionError("selection lost")


def _order(widgets, axis="x"):
    """Noms des commandes visibles, dans l'ordre où elles apparaissent (de gauche à droite, ou de haut en bas)."""
    shown = [(name, w) for name, w in widgets if w is not None and w.isVisible()]
    pos = {name: (w.mapTo(w.window(), w.rect().topLeft())) for name, w in shown}
    return [name for name, _w in sorted(shown, key=lambda nw: getattr(pos[nw[0]], axis)())]


def _signature(window):
    """Place des fonctions principales : entrées du volet, commandes de la Bibliothèque, boutons du lecteur."""
    lib = window.views["library"]
    nav = _order(list(window._nav.items()), "y")
    tools = _order([(n, getattr(lib, n, None)) for n in ("sel_btn", "add_btn", "import_btn", "sug_btn", "cols_btn",
                                                           "view_btn", "transfer_btn", "tools_btn", "delete_btn")])
    bar = window.player_bar
    player = _order([(n, getattr(bar, n)) for n in ("cover", "title", "prev_btn", "play_btn", "next_btn", "stop_btn",
                                                      "grid_btn", "more_btn", "volume")])
    left_of_table = lib.nav.mapTo(window, lib.nav.rect().topLeft()).x() < lib.table.mapTo(window, lib.table.rect().topLeft()).x()
    return nav, tools, player, left_of_table


# ------------------------------------------------------------------ toutes les fonctions, dans chaque style
@pytest.mark.parametrize("style", STYLES)
def test_same_functions_in_every_style(quiet, style):
    from djsync.ui import theme

    quiet.resize(1280, 760)
    _use(quiet, "recoredbox")
    lib = _library(quiet)
    reference = _signature_selected(quiet, lib)
    _use(quiet, style)
    # volet : chaque entrée mène à sa page
    for key in ("home", "search", "library", "downloads", "settings"):
        quiet._nav[key].click()
        assert pump(quiet, 3, lambda: quiet.current == key or (key == "search" and quiet.current in ("search", "hq",
                                                                                                         "import")))
        assert quiet._nav[key].isChecked()
    # Bibliothèque : filtre, playlist, sélection, lecture
    lib = _library(quiet)
    n = len(lib.table.displayed_rows())
    from PySide6.QtTest import QTest

    QTest.keyClicks(lib.filter, "Daft")                               # comme au clavier
    assert pump(quiet, 3, lambda: 0 < len(lib.table.displayed_rows()) < n)
    lib.filter.clear()
    lib._filter_changed()
    assert pump(quiet, 3, lambda: len(lib.table.displayed_rows()) == n)
    pl = next(p for p in lib.playlists if not p.is_folder and p.track_count)
    lib._goto(f"p{pl.playlist_id}")
    assert pump(quiet, 5, lambda: len(lib.table.displayed_rows()) == pl.track_count)
    lib._goto("all")
    assert pump(quiet, 5, lambda: len(lib.table.displayed_rows()) == n)
    first = lib.table.displayed_rows()[0]
    assert _signature_selected(quiet, lib) == reference, style      # mêmes commandes, au même endroit
    lib._play(first.iid)
    assert pump(quiet, 5, lambda: "playing" in (lib.table.row(first.iid).tags or ()))
    quiet.ctrl.player.stop()
    # lecteur : les boutons sont là et répondent
    bar = quiet.player_bar
    assert bar.play_btn.width() == theme.px(theme.play_size()) and bar.volume.isVisible()
    # Paramètres : les quatre styles, le style en cours coché
    quiet.show_view("settings")
    tiles = quiet.views["settings"].style_tiles
    assert tuple(tiles) == STYLES and tiles[style].isChecked()
    assert not quiet.errors


# ------------------------------------------------------------------ socle
def test_four_styles_and_migration():
    from djsync.settings import Settings
    from djsync.ui import theme

    assert theme.STYLES == STYLES and theme.DEFAULT_STYLE == "recoredbox"
    assert theme.STYLE_LOOKS["vibe"] == ("default", "dark", "violet")                    # C301 : couleurs de la 1.4.5
    assert theme.STYLE_LOOKS["ios"] == ("ios", "dark", "violet")      # rc.5 : violet
    s = Settings()
    s.ui_style, s.background = "macos", "macos"
    s.style_looks = {"core": ["core", "dark", "aqua"], "macos": ["macos", "oled", "apple_blue"], "x": ["a", "b", "c"]}
    s.normalize()
    assert (s.ui_style, s.background) == ("ios", "ios")
    assert s.style_looks == {"vibe": ["default", "dark", "aqua"], "ios": ["ios", "oled", "apple_blue"]}
    s = Settings()
    s.ui_style, s.background = "core", "core"
    s.normalize()
    assert (s.ui_style, s.background) == ("vibe", "default")
    assert theme.apply_style("macos") == "ios" and theme.apply_style("core") == "vibe"
    theme.apply_style(theme.DEFAULT_STYLE)


def test_c301_vibe_is_the_base_sheet():
    """Vibe = la feuille de base seule (celle de la 1.4.5), police du système, lignes de 2 hauteurs de texte."""
    from djsync.ui import theme

    state = theme.snapshot()
    try:
        theme.use(style="vibe", background="default", brightness="dark", palette="violet", zoom_percent=100)
        sheet = theme.stylesheet()
        assert "Archivo" not in sheet and "qradialgradient" not in sheet and "rgba(" not in sheet
        assert theme.font_pt() == theme.BASE_PT and theme.row_factor() == 2.0 and theme.gap(10) == 10
        assert theme.STYLE_FONTS.get("vibe") is None and theme.nav_active_icon() == theme.ACCENT
    finally:
        theme.restore(state)


def test_c297_recoredbox_like_rekordbox(quiet):
    from djsync.ui import theme
    from djsync.ui.palettes import PALETTES
    from djsync.ui.table import _cell_colors

    assert PALETTES["rekordbox_blue"] == "#1F6FE5" and theme.TINTS["rekordbox"][0] == "#0E0E0E"
    _use(quiet, "recoredbox")
    assert theme.SELECT == theme.ACCENT and theme.contrast(theme.SELECT_TEXT, theme.SELECT) >= 4.5   # sélection pleine
    assert theme.font_pt() == pytest.approx(8.25)                                     # 11 px
    assert theme.row_height(13) == 17 and theme.loaded_color() == theme.LOADED == "#3DCB4A"
    assert theme.folder_color() == "#E8A33D" and theme.nav_active_icon() == theme.ON_ACCENT
    assert theme.STYLE_FONTS["recoredbox"][:2] == ("Arial", "Helvetica")
    lib = _library(quiet)
    assert lib.table.verticalHeader().defaultSectionSize() <= theme.px(19)
    assert _cell_colors()[3] is not None                                              # traits de colonnes
    first = lib.table.displayed_rows()[0]
    lib._play(first.iid)
    assert pump(quiet, 5, lambda: "playing" in (lib.table.row(first.iid).tags or ()))
    from PySide6.QtCore import Qt

    idx = lib.table.model().index(0, 0)
    row0 = lib.table._shown[0]
    if row0 == first.iid:
        assert lib.table.model().data(idx, Qt.ForegroundRole).name().upper() == theme.LOADED     # son chargé en vert
    quiet.ctrl.player.stop()
    assert not quiet.errors


def test_c299_liquidj_floating_glass_player_and_lists(quiet):
    """LiquiDJ (clé « ios ») : capsule de verre flottante (contenu flouté derrière), place gardée en bas des pages,
    table de la Bibliothèque qui défile dessous avec une marge de fin de liste ; listes en encart."""
    from djsync.i18n import t
    from djsync.ui import theme
    from djsync.ui.table import _cell_colors, _cell_extras

    assert t("style.ios") == "Liquid"                                # 1.5.0-rc.4 (C307) : nom affiché
    _use(quiet, "ios")
    bar = quiet.player_bar
    assert pump(quiet, 3, lambda: bar.box.source is quiet.stack and bar.box._backdrop is not None)
    assert quiet._outer.indexOf(bar) == -1                                          # hors de la mise en page
    g = bar.geometry()
    central = bar.parentWidget()
    assert g.bottom() < central.height() - 1 and g.left() > quiet.sidebar.width()   # détachée des bords, sur les pages
    assert bar.isVisible() and bar.mapTo(central, bar.rect().topLeft()).y() > 0
    space = quiet._float_space
    assert space > g.height()
    home = quiet.views["home"]
    quiet.show_view("home")
    # 1.5.0-rc.4 (C304) : l'Accueil défile sous la capsule (marge de fin de page) au lieu de lui laisser la place
    assert pump(quiet, 2, lambda: home.scroll.widget().layout().contentsMargins().bottom() >= space)
    lib = _library(quiet)
    assert lib.table.bottom_inset == space
    sb = lib.table.verticalScrollBar()
    sb.setValue(sb.maximum())                                                        # fin de liste : la dernière
    pump(quiet, 0.2, lambda: False)                                                  # ligne remonte au-dessus
    last = lib.table.displayed_rows()[-1]
    rect = lib.table.visualRect(lib.table.model().index(len(lib.table.displayed_rows()) - 1, 0))
    bottom = lib.table.viewport().mapTo(central, rect.bottomLeft()).y()
    assert last is not None and bottom <= g.top()
    hover, sel, alt, grid = _cell_colors()
    assert grid is None and alt.name().upper() == theme.BG.upper()                  # pas de traits ni d'alternance
    assert _cell_extras()[1] is None                    # 1.5.0-rc.5 (C314) : lignes éclairées au survol, sans séparateurs
    _use(quiet, "recoredbox")
    assert quiet._outer.indexOf(quiet.player_bar) >= 0 and quiet.player_bar.box.source is None
    assert not quiet.errors


def test_c299_liquidj_menus_and_tooltips_in_glass(quiet):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QMenu

    from djsync.ui import theme
    from djsync.ui.glass import blurred

    _use(quiet, "ios")
    assert "rgba(" in theme.stylesheet().rsplit("QMenu {", 1)[1].split("}", 1)[0]       # verre translucide
    menu = QMenu(quiet)
    menu.addAction("x")
    menu.ensurePolished()                                       # comme QMenu.popup, avant la création de la fenêtre
    assert menu.testAttribute(Qt.WA_TranslucentBackground)
    _use(quiet, "vibe")
    other = QMenu(quiet)
    other.addAction("x")
    other.ensurePolished()
    assert not other.testAttribute(Qt.WA_TranslucentBackground)
    from PySide6.QtGui import QPixmap

    pm = QPixmap(60, 20)
    pm.fill(Qt.white)
    assert blurred(pm).size() == pm.size()
    assert not quiet.errors


def test_c300_vintage_metal_lcd_ball(quiet):
    from pathlib import Path

    from djsync.ui import theme

    _use(quiet, "vintage")
    sheet = theme.stylesheet()
    assert "metal_" in sheet and Path(theme.metal_image(theme.BG)).is_file()          # métal brossé
    assert 'QFrame[role="lcd"] QLabel' in sheet and theme.LCD_GREEN in sheet           # afficheur LCD
    assert "qradialgradient(cx:0.5" in sheet                                           # bille de verre
    bar = quiet.player_bar
    lcd = bar.title.parentWidget()
    assert lcd.property("role") == "lcd" and lcd.isAncestorOf(bar.artist)
    assert bar.play_btn.width() == theme.px(40)
    _use(quiet, "vibe")                                                                 # le cadre ne dessine rien ailleurs
    assert 'QFrame[role="lcd"]' not in theme.stylesheet()
    assert not quiet.errors


def test_colour_is_kept_per_style(quiet):
    from djsync.ui import looks

    s = quiet.ctrl.settings
    for style in STYLES:
        looks.switch(s, style)
        s.theme = "hot_pink" if style == "ios" else s.theme
    looks.switch(s, "recoredbox")
    assert s.theme == "rekordbox_blue"
    looks.switch(s, "ios")
    assert s.theme == "hot_pink"


# ------------------------------------------------------------------ retours de la rc.2
def test_c303_no_size_page_in_welcome(quiet):
    from djsync.ui.welcome import CUSTOM, WelcomeDialog

    assert "size" not in CUSTOM
    w = WelcomeDialog(quiet, quiet.ctrl)
    w._path = "custom"
    assert w.keys() == ["lang", "path", "appearance", "colors", "quality", "waveform", "ready"]   # rc.5 (C317)
    w.close()
    assert not quiet.errors


def test_b144_startup_queue_never_stuck(quiet):
    shown = []

    def broken():
        raise RuntimeError("boom")

    quiet._startup_queue[:] = []
    quiet.queue_startup("welcome", broken)
    quiet.queue_startup("local_offer", lambda: shown.append("offer"))
    assert pump(quiet, 3, lambda: shown == ["offer"])                      # l'échec de l'accueil ne bloque rien
    from djsync.ui.welcome import WelcomeDialog

    w = WelcomeDialog(quiet, quiet.ctrl)
    w.hide()                                                               # accueil caché : ne compte plus
    assert not quiet.startup_dialog_open()
    w.close()

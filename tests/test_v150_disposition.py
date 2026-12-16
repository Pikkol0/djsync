"""1.5.0, étape 1 (disposition) : C275, C276, C278, C279, C282."""
from __future__ import annotations

from types import SimpleNamespace

from .qt_util import pump
from .test_v122 import demo, usb  # noqa: F401  (fixtures)


def _library(demo):  # noqa: F811
    """Bibliothèque affichée et remplie (lue en arrière-plan : plus lent sur la CI)."""
    lib = demo.views["library"]
    demo.show_view("library")
    assert pump(demo, 10, lambda: bool(lib.all_tracks) and bool(lib.table.displayed_rows()))
    return lib


# ------------------------------------------------------------------ C275 : Accueil allégé, Mode live
def test_c275_home_without_action_tiles_and_diagnostic_button(demo):  # noqa: F811
    from PySide6.QtWidgets import QPushButton

    from djsync.i18n import t

    home = demo.views["home"]
    demo.show_view("home")
    assert not hasattr(home, "actions_title") and list(home.actions) == ["live", "transfer", "prepare"]   # rc.2 (C296)
    texts = [b.text() for b in home.findChildren(QPushButton)]
    assert t("diag.button") not in texts
    assert home.todo_row is not None and home.omnibar is not None                # restent : recherche, À régler
    card = home.live_card
    assert card.property("kind") == "live_tile" and t("home.act_live") in card.text()
    opened = []
    demo.open_live = lambda: opened.append(True)
    card.click()
    assert opened == [True]


def test_c275_live_entry_in_search_is_highlighted_not_red(demo):  # noqa: F811
    from djsync.i18n import t
    from djsync.ui import theme

    search = demo.views["search"]
    btn = search.live_btn
    assert btn.property("kind") == "live" and btn.text() == t("home.act_live")
    sheet = demo.qapp.styleSheet()
    rule = sheet[sheet.index('QPushButton[kind="live"]'):]
    rule = rule[:rule.index("}")]
    assert theme.ACCENT in rule and theme.ERR not in rule


def test_c275_c276_texts_translated():
    from djsync.i18n import en, fr

    for key in ("nav.switch_to", "nav.switch_tip", "home.live_card_sub", "lib.selection_count_one",
                "lib.selection_count_many", "lib.selection_clear", "lib.playlists_fold", "lib.playlists_unfold"):
        assert en.STRINGS[key] and fr.STRINGS[key] and en.STRINGS[key] != fr.STRINGS[key]
    assert fr.STRINGS["nav.switch_to"].format(name="Cet ordinateur") == "Passer à Cet ordinateur"


# ------------------------------------------------------------------ C276 : basculer en un clic
def test_c276_switch_to_other_library_in_one_click(demo, monkeypatch):  # noqa: F811
    from djsync.i18n import t

    ctrl = demo.ctrl
    other = SimpleNamespace(root="/other", db_path="/other/PIONEER/rekordbox/exportLibrary.db", label="SECOND",
                            is_local=False)
    local = SimpleNamespace(root="/pc", db_path="/pc/master.db", label="", is_local=True)
    monkeypatch.setattr(ctrl, "drives", list(ctrl.drives) + [other])
    monkeypatch.setattr(ctrl, "local", local)
    called = []
    monkeypatch.setattr(ctrl, "connect", lambda d, remember=True: called.append(d))
    demo._drive_changed()
    sw = demo.lib_switch
    names = [b.text() for b in sw.buttons]
    assert names == [t("nav.switch_to", name="SECOND"), t("nav.switch_to", name=t("local.name"))]
    assert sw.isVisibleTo(demo)
    sw.buttons[1].click()
    assert called == [local]
    # la bibliothèque active n'est jamais proposée
    assert all("DEMO" not in n for n in names)
    # volet replié : pas de lignes (la carte reste un anneau)
    sw.refresh(compact=True)
    assert not sw.isVisibleTo(demo)


def test_c276_no_other_library_no_line(demo):  # noqa: F811
    demo._drive_changed()
    assert demo.lib_switch.buttons == [] and not demo.lib_switch.isVisibleTo(demo)


# ------------------------------------------------------------------ C278 : panneau des playlists
def test_c278_playlists_panel_folds_and_remembers(demo):  # noqa: F811
    lib = _library(demo)
    s = demo.ctrl.settings
    assert lib.nav_panel.isVisible() and not lib.unfold_nav_btn.isVisible()
    lib.fold_nav_btn.click()
    assert not lib.nav_panel.isVisible() and lib.unfold_nav_btn.isVisible() and s.playlists_folded
    lib.unfold_nav_btn.click()
    assert lib.nav_panel.isVisible() and not s.playlists_folded
    lib.split.setSizes([300, 700])
    lib._nav_keep_width()
    assert s.playlists_width == lib.split.sizes()[0] > 0
    assert lib._nav_width() == s.playlists_width


# ------------------------------------------------------------------ C279 : actions avec une sélection
def test_c279_track_actions_only_with_a_selection(demo):  # noqa: F811
    from djsync.i18n import t

    lib = _library(demo)
    lib.table.clearSelection()
    lib._refresh_buttons()
    for w in (lib.add_btn, lib.delete_btn, lib.move_btn, lib.remove_btn, lib.up_btn, lib.down_btn, lib.sel_btn):
        assert w.property("fitWanted") is False
    assert lib.filter.isVisible() and lib.cols_btn.property("fitWanted") is not False     # restent toujours
    iids = [r.iid for r in lib.table.displayed_rows()][:2]
    lib.table.select(iids)
    lib._refresh_buttons()
    assert lib.add_btn.property("fitWanted") and lib.delete_btn.property("fitWanted")
    assert lib.sel_btn.text() == t("lib.selection_count_many", n=2)
    lib.sel_btn.click()
    assert not lib.table.selected_iids() and lib.add_btn.property("fitWanted") is False


# ------------------------------------------------------------------ C282 : titre du lecteur
def test_c282_player_title_reveals_track(demo):  # noqa: F811
    """1.5.0-rc.3 (C302) : le clic sur le titre du lecteur est retiré (retour LEC-4 de la rc.2) ; « Afficher dans
    la bibliothèque » reste dans le menu du son."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    lib = _library(demo)
    bar = demo.player_bar
    track = lib.all_tracks[0]
    bar._show_track_info(track)
    assert bar.title.toolTip() == "" and bar.title.cursor().shape() != Qt.PointingHandCursor
    demo.show_view("home")
    QTest.mouseClick(bar.title, Qt.LeftButton)
    pump(demo, 0.3, lambda: False)
    assert demo.current == "home"
    bar._show_in_library(track)                                    # le menu du son, lui, l'affiche toujours
    assert pump(demo, 3, lambda: demo.current == "library")
    assert lib.table.selected_iids() == [str(track.content_id)]


def test_c282_reveal_stays_in_open_playlist(demo):  # noqa: F811
    lib = _library(demo)
    db = demo.ctrl.library
    made = db.create_playlist("C282")
    db.add_to_playlist(made.playlist_id, [x.content_id for x in lib.all_tracks[:3]])
    lib.reload()
    assert pump(demo, 10, lambda: any(p.playlist_id == made.playlist_id for p in lib.playlists))
    pl = next(p for p in lib.playlists if p.playlist_id == made.playlist_id)
    lib._goto(f"p{pl.playlist_id}")
    assert pump(demo, 10, lambda: len(lib.table.displayed_rows()) == 3)
    rows = lib.table.displayed_rows()
    cid = rows[-1].data.content_id
    lib.reveal(cid)
    assert lib.current == f"p{pl.playlist_id}" and lib.table.selected_iids() == [str(cid)]

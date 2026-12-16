"""1.5.0-rc.7 : propositions de l'analyse de l'app, validées sur maquettes (B157, B158, C341 à C349)."""
from __future__ import annotations

import pytest

from djsync.i18n import en, fr, set_language, t

from .qt_util import pump
from .test_ui_v024 import demo_grid  # noqa: F401
from .test_v122 import demo, usb  # noqa: F401  (fixtures)
from .test_v150_rc3 import STYLES, _use, quiet  # noqa: F401


# ------------------------------------------------------------------ textes
def test_b158_plurals_follow_the_number():
    try:
        set_language("fr")
        assert t("transfer.n_checked", n=0) == "0 playlist cochée"
        assert t("transfer.n_checked", n=1) == "1 playlist cochée"
        assert t("transfer.n_checked", n=3) == "3 playlists cochées"
        assert "1 son dans" in t("live.tidied", n=1, name="X")
        set_language("en")
        assert "(s)" not in t("live.found", n=1) and "(s)" not in t("live.found", n=4)
    finally:
        set_language("en")


def test_c342_styles_described_without_another_brand():
    for cat in (en.STRINGS, fr.STRINGS):
        for k, v in cat.items():
            if k.startswith("style.") or k == "settings.style_tip":
                assert "rekordbox" not in v.lower() and "ipad" not in v.lower(), k
        assert not [k for k, v in cat.items() if "niformis" in v]


# ------------------------------------------------------------------ Accueil, volet, lecteur
@pytest.mark.parametrize("style", STYLES)
def test_c341_c345_home_cards_sidebar_and_one_line_player(quiet, style):  # noqa: F811
    from PySide6.QtWidgets import QPushButton

    _use(quiet, style)
    quiet.resize(1280, 800)
    quiet.show_view("home")
    home = quiet.views["home"]
    assert pump(quiet, 6, lambda: home.cards.findChild(QPushButton, "home_eject") is not None)
    out = home.cards.findChild(QPushButton, "home_eject")
    assert out.text() == t("action.eject")
    xs = {home.cards_lay.itemAt(i).widget().x() for i in range(home.cards_lay.count())}
    assert len(xs) == 1                                                  # l'une au-dessus de l'autre
    assert quiet.eject_text_btn.isVisibleTo(quiet) != quiet.eject_btn.isVisibleTo(quiet)
    bar = quiet.player_bar
    assert bar.idle and bar.idle_line.isVisibleTo(bar) and bar.sizeHint().height() < bar.full_height()
    assert not quiet.errors


def test_c345_full_player_from_the_first_listen(demo_grid):  # noqa: F811
    from djsync.audio.player import NowPlaying

    bar = demo_grid.player_bar
    bar._set_idle(True)
    bar._show_meta(NowPlaying(path="/x.mp3", title="Coastline", artist="Ayo Lagos"), 100.0)
    assert not bar.idle and bar.full.isVisibleTo(bar) and bar.title.text() == "Coastline"


# ------------------------------------------------------------------ Grille et cues
def test_b157_leaving_offers_to_save(demo_grid, monkeypatch):  # noqa: F811
    from djsync.ui.dialogs import ConfirmDialog

    app = demo_grid
    app.show_view("library")
    lib = app.views["library"]
    assert pump(app, 4, lambda: lib.table.total == 11)
    target = next(r.data for r in lib.table.all_rows() if r.data.title == "Grid Test")
    app.open_grid_editor(target)
    ed = app.grid_editor
    assert pump(app, 4, lambda: bool(ed.beats))
    assert not ed.unsaved_lbl.isVisibleTo(ed)
    ed._shift(10)
    assert ed.unsaved_lbl.isVisibleTo(ed) and ed.close() is False
    dlg = app.findChildren(ConfirmDialog)[-1]
    assert dlg.other_btn.text() == t("grid.leave_confirm")
    dlg.close()                                                          # Rester
    assert app.grid_editor is ed
    saved = []
    monkeypatch.setattr(ed, "_save", lambda: saved.append(ed._leave_after_save))
    ed.close()
    app.findChildren(ConfirmDialog)[-1]._ok()                            # Enregistrer, puis quitter
    assert saved == [True]
    ed._leaving = True
    ed.close()


# ------------------------------------------------------------------ Rechercher
def test_c344_search_start_page_and_actions_with_a_selection(demo_grid):  # noqa: F811
    app = demo_grid
    s = app.ctrl.settings
    s.recent_searches = []
    view = app.views["search"]
    from djsync.ui.views.search_view import RECENT_MAX, remember_search

    for q in ("kali", "kalimba", "kalimba road", "coastline"):
        remember_search(s, q)
    assert s.recent_searches == ["coastline", "kalimba road"]            # pas les textes tapés en route
    for i in range(10):
        remember_search(s, f"{i} son")
    assert len(s.recent_searches) == RECENT_MAX
    app.show_view("search")
    assert view.start_box.isVisibleTo(view) and not view.table.isVisibleTo(view) and not view.sel_bar.isVisibleTo(view)
    view.start_box.clear()
    assert s.recent_searches == [] and not view.start_box.recent_box.isVisibleTo(view)


# ------------------------------------------------------------------ Diagnostic
def test_c347_one_button_checks_everything(demo_grid):  # noqa: F811
    from djsync.ui.check_page import STEPS, CheckPage
    from djsync.ui.diag_tabs import DiagTabs

    app = demo_grid
    app.ctrl.settings.diag_tab = ""
    app.ctrl.settings.diag_last = {}
    app.ctrl.diag_counts.clear()
    app.open_diagnostic()
    page = app.stack.currentWidget()
    assert isinstance(page, CheckPage) and app._nav["diagnostic"].isChecked()
    assert list(page.findChild(DiagTabs).buttons) == ["check", "uniformize"]
    page.start()
    assert pump(app, 20, lambda: not page.check.running)
    counts = page.counts()
    assert all(counts[k] is not None for k in STEPS) and page.results.isVisibleTo(page)
    for k in STEPS:
        assert page.rows[k]["num"].text() == str(counts[k]) and page.rows[k]["see"].isEnabled() == bool(counts[k])
        assert app.ctrl.diag_ready(k)                                    # « Voir » ouvre l'outil déjà calculé
    app.open_diagnostic("quality")                                       # Voir
    detail = app.stack.currentWidget()
    assert set(detail.findChild(DiagTabs).buttons) == {"check", "missing", "dup", "quality", "uniformize"}
    assert pump(app, 10, lambda: not detail._loading)
    assert app.ctrl.diag_counts["quality"] == counts["quality"]          # même nombre que l'outil
    detail.close()
    assert app.stack.currentWidget() is page and not app.errors


def test_c347_stops_when_the_library_changes(demo_grid):  # noqa: F811
    from djsync.ui.check_page import LibraryCheck

    done = []
    ctrl = demo_grid.ctrl
    check = LibraryCheck(ctrl, lambda *_a: None, done.append)
    check.start()
    check.lib = object()                                                 # une autre bibliothèque entre-temps
    assert pump(demo_grid, 10, lambda: done == [False]) and not check.running


def test_c343_six_fields_before_and_after(demo_grid):  # noqa: F811
    from PySide6.QtWidgets import QLabel

    from djsync.ui.uniformize_page import FIELDS, FIELD_KEYS

    app = demo_grid
    app.open_uniformize(app.ctrl.library.list_tracks()[:2], "test")
    page = app.uniformize_page
    page.filter.setCurrentIndex(page.filter.count() - 1)                 # tous
    assert pump(app, 5, lambda: bool(page.blocks))
    blk = next(iter(page.blocks.values()))
    texts = [w.text() for w in blk.findChildren(QLabel)]
    assert all(t(FIELD_KEYS[f]) in texts for f in FIELDS) and texts.count(t("uni.now")) == 2
    assert blk.cover_now.width() == blk.cover_new.width()
    assert blk.search_box.isHidden()
    blk.open_search()
    assert not blk.search_box.isHidden()
    page._leaving = True
    page.close()

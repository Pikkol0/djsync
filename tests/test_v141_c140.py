"""1.4.1 (C140, D19) : entrée « Diagnostic » du volet, socle du volet (zone des entrées qui
défile, cartes en une ligne quand la hauteur manque, Aide et Réduire sur une ligne)."""
from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from djsync.i18n import t  # noqa: E402

from .qt_util import pump  # noqa: E402
from .test_ui_v024 import _app  # noqa: E402


@pytest.fixture
def demo(tmp_path, monkeypatch):
    from .qt_util import close_window

    window = _app(tmp_path, monkeypatch)
    yield window
    close_window(window)


def _tasks(win, n=2):
    reg = win.ctrl.tasks
    a = reg.start("analysis", "nav.analysing", icon="wave", order=0, linger=0, total=40, can_pause=True,
                  pause=lambda: None, resume=lambda: None, can_stop=True, stop=lambda: None)
    a.progress(12, 40, detail="Daft Punk - One More Time")
    if n > 1:
        d = reg.start("downloads", "nav.downloading", icon="download", order=1, linger=0, total=2,
                      can_pause=True, pause=lambda: None, resume=lambda: None, can_stop=True, stop=lambda: None,
                      show_title="always")
        d.progress(1, 2)
    return reg


def _crushed(win):
    """Libellés ou boutons du volet plus petits que ce qu'il leur faut (texte coupé, carte écrasée)."""
    from PySide6.QtWidgets import QAbstractButton, QLabel

    bar, out = win.sidebar, []
    for kind in (QLabel, QAbstractButton):
        for w in bar.findChildren(kind):
            if not w.isVisibleTo(bar) or w.width() <= 0:
                continue
            need = w.heightForWidth(w.width()) if w.hasHeightForWidth() else w.minimumSizeHint().height()
            if w.height() + 1 < need:
                out.append((type(w).__name__, w.text()[:20], w.height(), need))
            bottom = w.mapTo(bar, w.rect().bottomLeft()).y()
            if bottom > bar.height() and not win.nav_inner.isAncestorOf(w):
                out.append(("out", w.text()[:20]))
    return out


# ------------------------------------------------------------------ entrée du volet
def test_c140_diagnostic_entry_opens_the_check_and_stays_checked(demo):
    from djsync.ui.check_page import CheckPage

    nav = demo._nav
    keys = list(nav)
    assert keys.index("diagnostic") == keys.index("downloads") + 1          # place prévue par D10
    demo.ctrl.settings.diag_tab = "one"
    nav["diagnostic"].click()
    assert pump(demo, 3, lambda: isinstance(demo.stack.currentWidget(), CheckPage))
    assert nav["diagnostic"].isChecked() and not nav["home"].isChecked()
    assert pump(demo, 5, lambda: demo.diag_total() is not None)             # compteurs connus à l'ouverture
    assert f"({demo.diag_total()})" in nav["diagnostic"].text()
    demo.open_diagnostic("dup")                                              # autre onglet : entrée toujours cochée
    assert pump(demo, 3, lambda: type(demo.stack.currentWidget()).__name__ == "DuplicatesDialog")
    assert nav["diagnostic"].isChecked()
    demo.show_view("library")
    assert not nav["diagnostic"].isChecked() and nav["library"].isChecked()
    assert not demo.errors


def test_c140_no_number_before_anything_is_counted(demo):
    demo.ctrl.diag_counts.clear()
    demo._badge()
    assert demo._nav["diagnostic"].text() == t("nav.diagnostic")


def test_c140_shortcuts_unchanged(demo):
    # 1.4.2 (C182) : raccourcis attachés aux pages (plus à leur position) ; volet court de 6 entrées
    from djsync.ui.app import NAV, SHORTCUT_KEYS, TABS

    assert [k for k, *_ in NAV] == ["home", "search", "library", "live", "downloads", "diagnostic", "settings"]
    assert SHORTCUT_KEYS["library"] == 3 and SHORTCUT_KEYS["diagnostic"] == 5
    assert set(SHORTCUT_KEYS) == {k for k, *_ in TABS} | {"diagnostic"}
    assert sorted(SHORTCUT_KEYS.values()) == list(range(1, 10))


def test_c140_collapsed_one_icon_no_menu(demo):
    demo.ctrl.settings.sidebar_compact = "on"
    demo._compact = None
    demo._update_compact()
    pump(demo, 0.2)
    b = demo._nav["diagnostic"]
    assert b.text() == "" and b.toolTip().startswith(t("nav.diagnostic")) and b.menu() is None
    b.click()
    assert pump(demo, 3, lambda: type(demo.stack.currentWidget()).__name__ in
                ("CheckPage", "MissingFilesDialog", "DuplicatesDialog", "QualityPage"))
    demo.ctrl.settings.sidebar_compact = "auto"


# ------------------------------------------------------------------ socle du volet (TAC-5)
@pytest.mark.parametrize("size, zoom, compact", [((1366, 697), 100, "off"), ((1366, 697), 125, "off"),
                                                 ((1366, 697), 125, "on"), ((1920, 1009), 200, "off"),
                                                 ((1920, 1009), 200, "on")])
def test_c140_sidebar_never_crushed(demo, size, zoom, compact):
    try:
        demo.ctrl.settings.zoom = zoom
        demo.ctrl.settings.sidebar_compact = compact
        demo.restyle()
        demo.resize(*size)
        _tasks(demo, 2)
        demo.open_diagnostic("check")
        pump(demo, 0.6)
        assert _crushed(demo) == [], (size, zoom, compact)
        if compact == "off" and zoom >= 125:
            assert demo.card_lines                                            # cartes en une ligne
            assert demo.an_box.cards["analysis"].line.isVisible()
            assert "12 / 40" in demo.an_box.cards["analysis"].line.full_text
            assert "Daft Punk" in demo.an_box.cards["analysis"].toolTip()     # détail dans la bulle
            assert demo.an_box.cards["analysis"].pause.isVisible()            # ⏸ ⏹ gardés
        # l'entrée cochée reste visible dans la zone qui défile
        b = demo._nav["diagnostic"]
        top = b.mapTo(demo.nav_area.viewport(), b.rect().topLeft()).y()
        assert 0 <= top and top + b.height() <= demo.nav_area.viewport().height() + 1
    finally:
        demo.ctrl.settings.zoom = 100
        demo.ctrl.settings.sidebar_compact = "auto"
        demo.restyle()


def test_c140_whole_cards_when_there_is_room(demo):
    demo.resize(1280, 800)
    _tasks(demo, 2)
    pump(demo, 0.6)
    assert not demo.card_lines
    assert demo.an_label.isVisible() and demo.an_bar.isVisible() and demo.usb_bar.isVisible()
    demo.resize(1366, 520)                    # fenêtre basse (1.4.2, C182 : volet court, le seuil a baissé)
    pump(demo, 0.6)
    assert demo.card_lines and not demo.an_bar.isVisible() and demo.usb_line.isVisible()
    demo.resize(1280, 800)
    pump(demo, 0.6)
    assert not demo.card_lines and demo.an_bar.isVisible()


def test_c140_help_and_collapse_on_one_line(demo):
    demo.ctrl.settings.sidebar_compact = "off"
    demo._compact = None
    demo._update_compact()
    pump(demo, 0.2)
    h, f = demo.help_btn, demo.fold_btn
    assert abs(h.mapTo(demo.sidebar, h.rect().center()).y() - f.mapTo(demo.sidebar, f.rect().center()).y()) <= 2
    assert f.text() == "" and f.toolTip() == t("nav.collapse")
    demo.ctrl.settings.sidebar_compact = "auto"

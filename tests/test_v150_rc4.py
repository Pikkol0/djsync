"""1.5.0-rc.4 : retours de la rc.3 (B145, C304 à C307, C309), CI de la rc.3 (B146), défilement (B148), interface
instantanée (C310), démarrage (C311), site (B147)."""
from __future__ import annotations

import time
from pathlib import Path

import pytest

from .qt_util import SLOW, pump
from .test_v122 import demo, usb  # noqa: F401  (fixtures)
from .test_v150_rc3 import STYLES, _library, _use, quiet  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]


# ------------------------------------------------------------------ B148 : dessin des cases
def _repaint_ms(table, n=30):
    vp = table.viewport()
    for _ in range(3):
        vp.repaint()
    a = time.perf_counter()
    for _ in range(n):
        vp.repaint()
    return (time.perf_counter() - a) * 1000 / n


@pytest.mark.parametrize("style", STYLES)
def test_b148_cells_drawn_without_asking_the_model(quiet, style, monkeypatch):  # noqa: F811
    """Le tableau dessine ses cases sans passer par data() (≈ 9 appels par case et par image en 1.5.0-rc.3)."""
    from djsync.ui import table as table_mod

    quiet.resize(1600, 900)
    _use(quiet, style)
    lib = _library(quiet)
    calls = []
    real = table_mod._Model.data

    def spy(self, index, role=0):
        calls.append(role)
        return real(self, index, role)

    monkeypatch.setattr(table_mod._Model, "data", spy)
    lib.table.viewport().repaint()
    assert calls == []
    rows = lib.table.displayed_rows()
    assert rows and lib.table.model().index(0, lib.table.column_index("title")).data() == rows[0].values["title"]


def test_b148_drawing_a_frame_is_fast(quiet):  # noqa: F811
    """Objectif < 8 ms par image pour 80 cases (≈ 40 ms en 1.5.0-rc.3, mesuré dans le cloud) : mesure dans chaque
    style, ramenée à 80 cases ; la limite du test garde de la marge pour les machines de la CI."""
    quiet.resize(1600, 900)
    worst = 0.0
    for style in STYLES:
        _use(quiet, style)
        lib = _library(quiet)
        t = lib.table
        cells = t.model().rowCount() * sum(1 for i in range(t.model().columnCount()) if not t.isColumnHidden(i))
        ms = _repaint_ms(t) * 80 / max(1, cells)
        print(f"B148 {style}: {ms:.1f} ms / 80 cells")
        worst = max(worst, ms)
    assert worst < 16 * SLOW


def test_b148_shine_redraws_only_metal_cells():
    from PySide6.QtWidgets import QApplication

    from djsync.ui import shine, theme
    from djsync.ui.table import Column, Row, TrackTable

    QApplication.instance() or QApplication([])
    tbl = TrackTable(None, [Column("t", "T", 160), Column("q", "Q", 120)])
    tbl.set_rows([Row(str(i), {"t": f"son {i}", "q": "FLAC", "q__color": theme.GOLD}) for i in range(12)])
    tbl.resize(400, 300)
    tbl.show()
    try:
        assert tbl.has_shine() and tbl.shine_columns() == [1]
        updates = []
        tbl.viewport().update = lambda *a: updates.append(a)                     # type: ignore[method-assign]
        clock = shine.Clock.get()
        real_time = shine.time.monotonic
        shine.time.monotonic = lambda: 0.0                                        # reflet sur la 1re ligne
        monkey_active = clock._active
        clock._active = lambda v: v is tbl                                         # type: ignore[method-assign]
        try:
            clock._tick()
        finally:
            clock._active = monkey_active                                         # type: ignore[method-assign]
            shine.time.monotonic = real_time
        assert updates and all(a[0] == tbl.columnViewportPosition(1) and a[2] == tbl.columnWidth(1) for a in updates)
    finally:
        tbl.close()


# ------------------------------------------------------------------ B145 : bouton d'analyse de chaque ligne
@pytest.mark.parametrize("style", STYLES)
def test_b145_row_button_stays_inside_its_row(style):
    from PySide6.QtCore import QRect

    from djsync.ui import theme
    from djsync.ui.table import _ButtonDelegate

    state = theme.snapshot() if hasattr(theme, "snapshot") else None
    old = theme.CURRENT_STYLE
    try:
        theme.CURRENT_STYLE = style
        h = theme.row_height(13)
        rect = QRect(100, 40, 60, h)
        box = _ButtonDelegate.box_rect(rect)
        assert rect.top() <= box.top() and box.bottom() <= rect.top() + rect.height()
        assert box.height() <= max(8, h - 2)
    finally:
        theme.CURRENT_STYLE = old
        if state is not None:
            theme.restore(state)


def test_b145_analyse_button_of_the_analysis_list_fits_the_row(quiet):  # noqa: F811
    """La liste d'analyse (Téléchargements) dans les 4 styles : chaque bouton « Analyser » reste dans sa ligne."""
    from djsync.ui import theme
    from djsync.ui.table import Row, _ButtonDelegate

    quiet.resize(1400, 800)
    for style in STYLES:
        _use(quiet, style)
        t = quiet.views["downloads"].an_table
        t.set_rows([Row(str(i), {"title": f"son {i}", "an": "1"}) for i in range(3)])
        t.apply_metrics()
        pad = theme.px(6)
        for r in range(2):
            rect = t.visualRect(t.model().index(r, t.column_index("an")))
            box = _ButtonDelegate.box_rect(rect.adjusted(pad, 0, -pad, 0))
            assert box.top() >= rect.top() and box.bottom() <= rect.bottom() + 1, (style, rect, box)


# ------------------------------------------------------------------ B146 : CI de la rc.3
def test_b146_liquid_font_close_to_sf_pro_off_mac_and_windows():
    from djsync.ui import theme

    fonts = theme.STYLE_FONTS["ios"]
    assert fonts[:3] == ("Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI")
    assert "Inter" in fonts and "Liberation Sans" in fonts and "DejaVu Sans" not in fonts


def test_b146_flash_shows_the_accent_at_once(demo):  # noqa: F811
    from PySide6.QtWidgets import QLabel

    from djsync.ui import motion, theme

    motion.force(True)
    try:
        lbl = QLabel("3", demo)
        assert motion.flash_text(lbl, theme.ACCENT, theme.DIM)
        assert "color" in lbl.styleSheet()                         # sans attendre la première image
        assert pump(demo, 2, lambda: lbl.styleSheet() == "")
    finally:
        motion.force(None)


def test_b146_windows_tests_see_the_system_fonts():
    import os
    import sys

    if sys.platform == "win32":
        assert os.environ.get("QT_QPA_FONTDIR", "").lower().endswith("fonts")


# ------------------------------------------------------------------ C310 : couleur, fond et zoom plus rapides
def test_c310_colour_and_zoom_changes_are_quick(quiet):  # noqa: F811
    """Mesure (≈ 350 ms en 1.5.0-rc.3 dans le cloud, ≈ 150 ms en rc.4) ; la limite du test garde de la marge pour la
    CI. Mesure sur un vrai PC : scénario C310 de docs/TESTS-1.5.0.fr.md."""
    from PySide6.QtWidgets import QApplication

    s = quiet.ctrl.settings
    quiet.resize(1400, 850)
    _use(quiet, "recoredbox")
    _library(quiet)
    times = []
    for theme_name, zoom in (("teal", 100), ("violet", 100), ("violet", 110), ("violet", 100)):
        s.theme, s.zoom = theme_name, zoom
        a = time.perf_counter()
        quiet.restyle()
        QApplication.processEvents()
        times.append((time.perf_counter() - a) * 1000)
    print("C310", [round(x) for x in times])
    assert max(times[1:]) < 600 * SLOW
    assert quiet.current == "library" and not quiet.errors


def test_c310_filters_live_again_after_a_rebuild_and_glass_filter_only_in_liquid(quiet):  # noqa: F811
    from djsync.ui import zoom

    _use(quiet, "recoredbox")
    assert not quiet._popup_glass_on and not quiet._filters_off
    _use(quiet, "ios")
    assert quiet._popup_glass_on and not quiet._filters_off
    assert zoom._AppFilter._instance is not None
    _use(quiet, "vintage")
    assert not quiet._popup_glass_on


# ------------------------------------------------------------------ C304, C305 : Liquid
def test_c304_lists_of_every_page_scroll_under_the_player(quiet):  # noqa: F811
    """Les listes qui touchent le bas de leur page défilent sous la capsule, avec une marge de fin de liste ;
    une page dont le bas n'est pas une liste (Recherche : boutons sous le tableau) garde la place de la capsule."""
    quiet.resize(1280, 760)
    _use(quiet, "ios")
    space = quiet._float_space
    for key in ("home", "settings", "downloads", "search"):
        quiet.show_view(key)
        page = quiet.stack.currentWidget()
        assert pump(quiet, 3, lambda: page.property("liquidUnder") is not None), key
    home = quiet.views["home"]
    assert home.scroll.widget().layout().contentsMargins().bottom() >= space
    settings = quiet.views["settings"]
    assert settings.area.property("liquidInset") and settings.sections.property("liquidInset")
    assert quiet.views["downloads"].an_table.bottom_inset == space
    search = quiet.stack.currentWidget()
    assert search.property("liquidUnder") == 0 and search.layout().contentsMargins().bottom() >= space
    # 1.5.0-rc.7 (C339) : pas de défilement quand toute la liste tient au-dessus du lecteur ; sinon la dernière remonte
    sections = settings.sections
    sb = sections.verticalScrollBar()
    quiet.show_view("settings")

    def last_bottom():
        rect = sections.visualRect(sections.model().index(sections.model().rowCount() - 1, 0))
        return sections.viewport().mapTo(quiet.centralWidget(), rect.bottomLeft()).y()

    for h in (760, 500, 760):
        quiet.resize(1280, h)
        pump(quiet, 0.4, lambda: False)
        sb.setValue(sb.maximum())
        assert last_bottom() <= quiet.player_bar.geometry().top(), h
        assert sb.maximum() == 0 or h == 500, h                 # rc.7 (C348) : 6 sections, souvent rien à défiler
    _use(quiet, "recoredbox")
    assert quiet.views["home"].scroll.widget().layout().contentsMargins().bottom() < space
    assert not quiet.errors


def test_c305_home_top_stays_in_glass_while_the_page_scrolls(quiet):  # noqa: F811
    from djsync.ui import glass

    quiet.resize(1280, 520)
    _use(quiet, "ios")
    quiet.show_view("home")
    home = quiet.views["home"]
    bars = quiet._sticky.bars
    assert pump(quiet, 3, lambda: any(b.isVisible() for b in bars.values()))
    bar = next(b for b in bars.values() if b._page is home)
    assert home.top.parentWidget() is bar and home.omnibar.isVisible()          # même fonction, même endroit
    top = bar.mapTo(quiet, bar.rect().topLeft()).y()
    sb = home.scroll.verticalScrollBar()
    assert pump(quiet, 2, lambda: sb.maximum() > 0)
    sb.setValue(sb.maximum())
    pump(quiet, 0.3, lambda: False)
    assert bar.mapTo(quiet, bar.rect().topLeft()).y() == top                     # collé en haut
    assert bar.shared is quiet.player_bar.box.shared                             # une seule image floutée
    shared = bar.shared
    assert pump(quiet, 2, lambda: shared.pixmap is not None)
    n = shared.renders
    pump(quiet, 0.6, lambda: False)
    assert shared.renders - n <= 1                                               # rien ne bouge : pas recopiée
    before = sb.value()
    sb.setValue(sb.maximum() if before == 0 else 0)
    assert sb.value() != before
    assert pump(quiet, 1, lambda: shared.renders > n)                            # la page bouge : recopiée
    quiet.show_view("library")
    assert pump(quiet, 1, lambda: not bar.isVisible())
    assert glass.BACKDROP_SCALE < 1
    _use(quiet, "vibe")
    assert home.__class__ is not None and not quiet.errors


# ------------------------------------------------------------------ B147 : site en deux jobs
def test_b147_pages_built_then_deployed_in_two_jobs():
    import re

    wf = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
    jobs = wf.split("\njobs:\n", 1)[1]
    names = re.findall(r"^  ([a-z]+):$", jobs, re.M)
    assert names == ["build", "deploy"]
    build, deploy = jobs.split("\n  deploy:\n", 1)
    assert "actions/upload-pages-artifact" in build and "deploy-pages" not in build
    assert "needs: build" in deploy and "actions/deploy-pages@v4" in deploy and "name: github-pages" in deploy


# ------------------------------------------------------------------ C311 : un seul écran de démarrage
def test_c311_launcher_draws_the_screen_and_listens_to_the_app():
    import re

    from djsync.ui import startup

    src = (ROOT / "packaging" / "launcher" / "launcher.c").read_text(encoding="utf-8")
    steps = dict(re.findall(r"#define (STEP_[A-Z]+) (\d+)", src))
    assert {k: int(v) for k, v in steps.items()} == {"STEP_CHECK": startup.STEP_CHECK,
                                                    "STEP_UPDATE": startup.STEP_UPDATE,
                                                    "STEP_START": startup.STEP_START,
                                                    "STEP_MODULES": startup.STEP_MODULES,
                                                    "STEP_LIBRARY": startup.STEP_LIBRARY}
    assert "#define WM_DJ_PROGRESS (WM_APP + 1)" in src and "#define WM_DJ_READY (WM_APP + 2)" in src
    assert startup.WM_DJ_PROGRESS == 0x8001 and startup.WM_DJ_READY == 0x8002
    assert 'L"DJSYNC_SPLASH_HWND"' in src and "MsgWaitForMultipleObjects(1, &pi.hProcess" in src
    assert "data\\\\splash.txt" in src and "read_look(base)" in src
    main = src[src.index("int WINAPI wWinMain"):]
    assert main.index("splash_open(version)") < main.index("extract(self")             # l'écran, dès le clic
    assert main.index("splash_open(version)") < main.index("CreateProcessW(exe, cmd")
    assert "PROGRESS_CLASSW" not in src                                                 # plus de petite fenêtre grise
    spec = (ROOT / "packaging" / "DJSync.spec").read_text(encoding="utf-8")
    assert "Splash(" not in spec and "splash.binaries" not in spec                      # Tcl/Tk retiré


def test_c311_app_reports_its_steps_and_closes_the_launcher_screen(monkeypatch):
    from djsync.ui import startup

    posted = []
    monkeypatch.setattr(startup, "launcher_window", lambda: 1234)
    monkeypatch.setattr(startup, "_post", lambda msg, w, l: posted.append((msg, w, l)) or True)

    class Screen:
        steps = []

        def set_step(self, step, pct):
            self.steps.append((step, pct))

    scr = Screen()
    startup.attach(scr)
    startup.report(startup.STEP_MODULES, 30)
    startup.report(startup.STEP_LIBRARY, 140)
    startup.ready()
    startup.attach(None)
    assert posted == [(startup.WM_DJ_PROGRESS, 30, startup.STEP_MODULES),
                      (startup.WM_DJ_PROGRESS, 100, startup.STEP_LIBRARY), (startup.WM_DJ_READY, 0, 0)]
    assert scr.steps == [(startup.STEP_MODULES, 30), (startup.STEP_LIBRARY, 100)]


def test_c311_launch_shows_the_qt_screen_only_without_the_launcher():
    import inspect

    from djsync.ui import launcher

    src = inspect.getsource(launcher.main)
    assert "None if startup.launcher_window() else splash.show(app)" in src
    assert src.index("startup.report(startup.STEP_MODULES, 10)") < src.index("from PySide6.QtWidgets import")


def test_c311_qt_screen_has_the_bar_and_the_step():
    from PySide6.QtWidgets import QApplication

    from djsync.i18n import set_language, t
    from djsync.ui import splash, startup

    app = QApplication.instance() or QApplication([])
    set_language("en")
    s = splash.Splash(app)
    try:
        empty = s.frame(None).toImage()
        s.set_step(startup.STEP_LIBRARY, 60)
        assert s.step_text() in (t("startup.library"), "Opening the library…")
        half = s.frame(None).toImage()
        assert empty != half
        x = int(40 + (splash.WIDTH - 80) * 0.3 * s.ratio)
        assert half.pixelColor(int(x), int(190 * s.ratio)) != empty.pixelColor(int(x), int(190 * s.ratio))
    finally:
        s.close()


def test_c311_colours_for_the_next_screen(tmp_path):
    from djsync.ui import startup, theme

    assert startup.write_look(tmp_path)
    text = (tmp_path / "splash.txt").read_text(encoding="utf-8")
    assert f"accent={theme.ACCENT}" in text and f"bg={theme.BG}" in text and "lang=" in text
    assert not startup.write_look(tmp_path)                       # inchangé : pas réécrit

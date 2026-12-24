"""1.5.0-rc.7 : B156 fenêtres éclair au démarrage, C332 Liquid plus fin, C336 cues posés directement, C331 / C333
« Préparer les nouveaux sons »."""
from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QApplication, QWidget

from .demo_fixture import make_demo_usb
from .qt_util import close_window, make_window, pump
from .test_ui_v024 import demo_grid  # noqa: F401  (fixture)
from .test_v122 import demo, usb  # noqa: F401  (fixtures)
from .test_v150_rc3 import _library, _use, quiet  # noqa: F401  (fixture)

ROOT = Path(__file__).resolve().parents[1]


# ------------------------------------------------------------------ B156
class _Spy(QObject):
    def __init__(self):
        super().__init__()
        self.seen = []

    def eventFilter(self, obj, ev):  # noqa: N802
        if ev.type() in (QEvent.Show, QEvent.WinIdChange) and isinstance(obj, QWidget) and obj.isWindow():
            self.seen.append(f"{type(obj).__name__}:{obj.objectName()}")
        return False


@pytest.mark.parametrize("style", ["ios", "recoredbox"])
def test_b156_only_the_main_window_opens_at_startup(tmp_path, monkeypatch, style):
    from djsync.db import UsbDrive
    from djsync.settings import Settings
    from djsync.ui import previews
    from djsync.ui.app import qt_app

    from .test_ui_v020 import FakeService

    usb = make_demo_usb(tmp_path)
    monkeypatch.setenv("DJSYNC_HOME", str(tmp_path / "home"))
    import djsync.ui.controller as controller

    monkeypatch.setattr(controller, "find_usb_drives", lambda: [UsbDrive(root=usb, label="DEMO")])
    monkeypatch.setattr(controller, "MusicService", FakeService)
    qt_app()
    previews.clear_cache()                                   # aperçus des styles refaits, comme au vrai lancement
    spy = _Spy()
    QApplication.instance().installEventFilter(spy)
    window = None
    try:
        settings = Settings()
        settings.ui_style, settings.maximized, settings.welcome_done = style, True, True
        settings.light_mode = "off"
        window = make_window(settings, monkeypatch)
        assert pump(window, 8, lambda: window.ctrl.has_library)
        pump(window, 1.5, lambda: False)
    finally:
        QApplication.instance().removeEventFilter(spy)
        if window is not None:
            close_window(window)
    assert set(spy.seen) <= {"DJSyncApp:"}, spy.seen


def test_b156_no_console_on_windows(monkeypatch):
    """Tout programme lancé par l'app peut l'être sous Windows sans ouvrir de console."""
    allowed = {"reveal.py", "usb.py", "motion.py", "portable.py"}       # Explorateur, ou Mac / Linux seulement
    mac = {"diskutil", "gio", "osascript", "hdiutil", "ditto", "/bin/sh", "/usr/bin/caffeinate"}
    bad = []
    for path in (ROOT / "djsync").rglob("*.py"):
        if path.name in allowed or path.name == "selftest.py":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                    and node.func.attr in ("run", "Popen", "check_output") \
                    and getattr(node.func.value, "id", "") == "subprocess":
                first = node.args[0] if node.args else None
                name = getattr(first.elts[0], "value", "") if isinstance(first, ast.List) and first.elts else ""
                if name not in mac and not any(k.arg == "creationflags" for k in node.keywords):
                    bad.append(f"{path.name}:{node.lineno}")
    assert bad == []
    import platform

    from djsync.ui import launcher

    real = platform._syscmd_ver
    monkeypatch.setattr(platform, "_syscmd_ver", real)
    monkeypatch.setattr(sys, "platform", "win32")
    launcher._no_ver_console()
    assert platform._syscmd_ver() == ("", "", "") and platform._syscmd_ver is not real


# ------------------------------------------------------------------ C335
def test_c335_this_computer_can_stay_out_of_the_usage_signal(demo_grid, monkeypatch):  # noqa: F811
    app = demo_grid
    s = app.ctrl.settings
    monkeypatch.setattr(s, "save", lambda *a, **k: None)
    assert s.count_usage
    app.show_view("settings")
    view = app.views["settings"]
    view.usage_var.setChecked(False)
    assert pump(app, 3, lambda: not s.count_usage) and not app.errors


# ------------------------------------------------------------------ C332
def test_c332_liquid_player_is_lower_only_there(demo_grid):  # noqa: F811
    from djsync.ui import looks, theme

    def height(style):
        looks.switch(demo_grid.ctrl.settings, style)
        demo_grid.restyle()
        assert pump(demo_grid, 3, lambda: theme.CURRENT_STYLE == style)
        return demo_grid.player_bar.full_height()

    demo_grid.ctrl.settings.save = lambda *a, **k: None
    vibe, ios = height("vibe"), height("ios")
    assert theme.base_pt() == 9.0 and theme.row_factor() == 2.0
    assert ios <= vibe * 0.8 and demo_grid.player_bar.cover.height() == theme.px(46)


# ------------------------------------------------------------------ C331, C333, C336
def test_strong_passage_and_tracks_to_prepare(monkeypatch):
    import numpy as np

    from djsync.ui import prep_run

    beats = [(i % 4 + 1, 12000, i * 500) for i in range(400)]             # 120 BPM, une mesure = 2 s
    h = np.full(200 * prep_run.COLS_PER_S, 0.3)
    h[60 * prep_run.COLS_PER_S:100 * prep_run.COLS_PER_S] = 1.0           # drop de 60 à 100 s
    assert 58000 <= prep_run.strong_ms(h, beats) <= 62000
    assert prep_run.strong_ms(h[:100], beats) == 0 and prep_run.strong_ms([0] * 9000, beats) == 0

    class X:
        def __init__(self, i, done=True):
            self.content_id, self.is_analysed = i, done

    tracks = [X(3), X(1), X(2, False), X(4)]
    assert [x.content_id for x in prep_run.to_prepare(tracks, {1})] == [3, 4]
    monkeypatch.setattr(prep_run, "is_doubtful", lambda x: x.content_id == 4)
    assert [x.content_id for x in prep_run.to_prepare(tracks, {1}, doubtful=True)] == [4]


@pytest.fixture
def run_page(demo_grid, monkeypatch):  # noqa: F811
    """File de trois passages sur le son analysé de la démo (écritures remplacées)."""
    app = demo_grid
    ctrl = app.ctrl
    monkeypatch.setattr(ctrl.settings, "save", lambda *a, **k: None)
    ctrl.settings.prep_cues = False
    track = next(x for x in ctrl.library.list_tracks() if x.is_analysed)
    calls = []

    def save(cid, beats, cues, ok=None, err=None):
        calls.append(("save", beats, cues))
        ok(None)

    monkeypatch.setattr(ctrl, "save_grid_and_cues", save)
    monkeypatch.setattr(ctrl, "mark_grid_checked", lambda cid, ok=None, quiet=False: (calls.append(("ok", quiet)), ok(None)))
    from djsync.ui.prep_run import PrepRun

    run = PrepRun(app, [track, track, track], "Set", cues=False)
    run.start()
    assert pump(app, 8, lambda: app.grid_editor is not None and app.grid_editor.beats)
    yield app, run, calls
    ctrl.player.stop()


def test_c331_validate_skip_finish_and_back_to_the_first_page(run_page):
    app, run, calls = run_page
    ed = app.grid_editor
    assert run.count_lbl.text() == "1 / 3" and ed.run is run
    run.validate(ed)                                              # rien de changé : seulement marquée
    assert calls == [("ok", True)] and run.index == 1 and run.checked == 1
    assert pump(app, 8, lambda: app.grid_editor is not ed and app.grid_editor.beats)
    ed = app.grid_editor
    ed._shift(10)
    run.validate(ed)                                              # corrigée : enregistrée puis marquée
    assert [c[0] for c in calls] == ["ok", "save", "ok"] and calls[1][1] is not None
    assert pump(app, 8, lambda: app.grid_editor is not ed and app.grid_editor.beats)
    run.skip(app.grid_editor)
    pump(app, 0.3, lambda: app.grid_editor is None)
    assert app.grid_editor is None and (run.checked, run.skipped) == (2, 1)
    assert app.stack.currentWidget() is app.views["home"] and not app.errors


def test_c331_enter_while_cues_are_searched_waits_for_them(run_page, monkeypatch):
    app, run, calls = run_page
    ed = app.grid_editor
    ed.cues = [c for c in ed.cues if not c.slot]
    ed.original_cues = list(ed.cues)
    pending = []
    monkeypatch.setattr(ed.ctrl.dispatcher, "submit", lambda w, on_ok=None, on_err=None, pool="": pool == "tools" and pending.append(on_ok))
    run.cues = True
    run._suggest(ed)
    run.validate(ed)
    assert pending and not calls                                  # pas encore enregistré
    bars = [b[2] for b in ed.beats if b[0] == 1]
    found, pending[:] = pending[0], []
    found(([bars[0], bars[2]], True))
    assert calls[0][0] == "save" and [c.ms for c in calls[0][2] if c.slot] == [bars[0], bars[2]]


def test_c336_suggested_cues_follow_the_grid_and_can_be_removed(run_page):
    from djsync.analysis.cues import Cue

    app, run, _calls = run_page
    ed = app.grid_editor
    panel = ed.cue_panel
    ed.cues = [Cue(1, ed.beats[1][2])]
    ed.original_cues = list(ed.cues)
    bars = [b[2] for b in ed.beats if b[0] == 1]
    panel.add_suggested([Cue(2, bars[1]), Cue(3, bars[2])])
    assert not panel.unsuggest_btn.isHidden() and ed.cues_dirty() and not ed.is_dirty()   # en préparation
    ed._shift(10)
    assert panel.cue(2).ms == bars[1] + 10 and panel.cue(1).ms == ed.original[1][2]
    panel.cue(3).ms += 500                                        # déplacé à la main : ne suit plus la grille
    moved = panel.cue(3).ms
    ed._shift(10)
    assert panel.cue(2).ms == bars[1] + 20 and panel.cue(3).ms == moved
    panel.remove_suggested()
    assert [c.slot for c in ed.cues] == [1] and panel.unsuggest_btn.isHidden()


def test_c331_dialog_counts_and_entries(demo_grid, monkeypatch):  # noqa: F811
    from djsync.ui.prep_run import PrepareDialog

    app = demo_grid
    monkeypatch.setattr(app.ctrl.settings, "save", lambda *a, **k: None)
    app.views["home"].prepare_card.click()
    dlg = next(w for w in app.findChildren(PrepareDialog))
    assert pump(app, 8, lambda: dlg.tracks)
    assert dlg.ok_btn.isEnabled() and dlg.scope.count() >= 2
    dlg.cues_box.setChecked(False)
    dlg.start()
    assert pump(app, 8, lambda: app.grid_editor is not None and app.grid_editor.beats)
    assert app.grid_editor.run is app.prep_run and not app.errors
    app.ctrl.player.stop()


def test_c331_cues_on_all_remaining_tracks(demo_grid, monkeypatch):  # noqa: F811
    from djsync.ui.prep_run import cue_all

    app = demo_grid
    lib = app.ctrl.library
    track = next(x for x in lib.list_tracks() if x.is_analysed)
    lib.save_track_cues(track.content_id, [])
    cue_all(app.ctrl, [track.content_id])
    assert pump(app, 20, lambda: any(c.slot for c in lib.track_cues(track.content_id)))
    before = [(c.slot, c.ms) for c in lib.track_cues(track.content_id)]
    cue_all(app.ctrl, [track.content_id])                        # déjà des hot cues : rien
    pump(app, 2, lambda: False)
    assert [(c.slot, c.ms) for c in lib.track_cues(track.content_id)] == before and not app.errors


# ------------------------------------------------------------------ C339 : verre très transparent (Liquid)
def test_c339_clear_glass_everywhere_in_liquid(quiet):  # noqa: F811
    from djsync.ui import liquid, theme

    quiet.resize(1280, 760)
    _use(quiet, "ios")
    box = quiet.player_bar.box
    assert box.tint_top.alpha() <= 40 and box.tint_bottom.alpha() <= 70 and box.lens > 0
    quiet.show_view("home")
    assert pump(quiet, 3, lambda: box._backdrop is not None)
    pump(quiet, 0.3, lambda: False)
    box.grab()
    first = box._comp
    assert first is not None
    box.repaint()
    assert box._comp is first                                   # image du verre gardée tant que rien ne bouge
    # le fond est le même sous le volet et sous les pages : pas de raccord, et jamais le fond uni
    img = quiet.centralWidget().grab().toImage()
    assert img.pixelColor(2, 400).name().upper() != theme.BG.upper()
    assert quiet.sidebar.property("liquidWatched")
    css = theme.stylesheet()
    panel = css.rsplit('QFrame[role="panel"], QFrame[role="tile"] {', 1)[1].split("}", 1)[0]
    assert "rgba(" in panel and "border-top-color" in panel
    assert theme.contrast(theme.accent_text(), theme.mix(theme.BG, theme.ACCENT, 0.45)) >= 3
    assert liquid.wallpaper(300, 200) is liquid.wallpaper(300, 200)
    _use(quiet, "vibe")
    assert theme.accent_text() == theme.ACCENT and quiet.player_bar.box.source is None
    assert not quiet.errors


def test_c339_menu_shows_the_blurred_window_behind(quiet):  # noqa: F811
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QMenu

    quiet.resize(1280, 760)
    _use(quiet, "ios")
    quiet.show()
    menu = QMenu(quiet)
    menu.addAction("Lire")
    sub = menu.addMenu("Playlists")
    sub.addAction("Warm-up")
    menu.popup(quiet.mapToGlobal(QPoint(500, 300)))
    pump(quiet, 0.3, lambda: False)
    try:
        assert menu._djsync_behind is not None and menu._djsync_behind.size() == menu.size()
        sub.popup(quiet.mapToGlobal(QPoint(700, 320)))
        pump(quiet, 0.2, lambda: False)
        assert sub._djsync_behind is not None
        menu.grab()
    finally:
        sub.close()
        menu.close()
    assert not quiet.errors


def test_c339_scrolling_stays_smooth(quiet):  # noqa: F811
    """Une image complète de la Bibliothèque en Liquid (fond, verre, 1 écran de lignes) : marge large pour la CI."""
    import time

    quiet.resize(1600, 900)
    _use(quiet, "ios")
    lib = _library(quiet)
    pump(quiet, 0.5, lambda: False)
    lib.table.viewport().repaint()
    t0 = time.perf_counter()
    for _ in range(10):
        lib.table.viewport().repaint()
        quiet.player_bar.box.repaint()
    ms = (time.perf_counter() - t0) * 100
    print(f"C339 {ms:.1f} ms / image")
    assert ms < 80


# ------------------------------------------------------------------ C270 : soutenir le projet
def test_c270_support_link_in_settings_help_and_repository(quiet, monkeypatch):  # noqa: F811
    from PySide6.QtWidgets import QPushButton

    from djsync.credits import SPONSOR_URL
    from djsync.i18n import t

    assert "github: Pikkol0" in (ROOT / ".github" / "FUNDING.yml").read_text("utf-8")
    for name in ("README.md", "README.fr.md"):
        assert SPONSOR_URL in (ROOT / name).read_text("utf-8")
    from PySide6.QtGui import QDesktopServices

    monkeypatch.setattr(QDesktopServices, "openUrl", lambda *a: True)
    opened = []
    quiet.ctrl.on("open_url", opened.append)
    quiet.show_view("settings")
    view = quiet.views["settings"]
    b = next(b for b in view.findChildren(QPushButton) if b.text() == t("about.support"))
    b.click()
    assert opened == [SPONSOR_URL]


def test_c339_page_top_has_no_band_until_the_page_scrolls(quiet):  # noqa: F811
    """Retour de l'auteur : le bandeau du haut s'arrêtait avant le volet. Rien au repos ; puis jusqu'au bord du volet."""
    from djsync.ui import theme
    from djsync.ui.liquid import SIDE_INSET

    quiet.resize(1280, 520)
    _use(quiet, "ios")
    quiet.show_view("home")
    home = quiet.views["home"]
    assert pump(quiet, 3, lambda: any(b.isVisible() for b in quiet._sticky.bars.values()))
    bar = next(b for b in quiet._sticky.bars.values() if b._page is home)
    assert bar.edge == 0
    assert bar.x() == quiet.sidebar.width() - theme.px(SIDE_INSET)
    sb = home.scroll.verticalScrollBar()
    assert pump(quiet, 2, lambda: sb.maximum() > 40)
    sb.setValue(sb.maximum())
    assert bar.edge == 1
    sb.setValue(0)
    assert bar.edge == 0 and not quiet.errors


# ------------------------------------------------------------------ C340 : trois tuiles sur une ligne, Mode live visible
@pytest.mark.parametrize("style", ["ios", "vibe", "recoredbox", "vintage"])
def test_c340_live_mode_in_sight_as_soon_as_the_app_opens(quiet, style):  # noqa: F811
    _use(quiet, style)
    quiet.show_view("home")
    home = quiet.views["home"]
    central = quiet.centralWidget()
    tiles = (home.transfer_card, home.prepare_card, home.live_card)

    def y(w, bottom=False):
        return w.mapTo(central, w.rect().bottomLeft() if bottom else w.rect().topLeft()).y()

    for size in ((1280, 800), (1280, 690), (860, 560), (760, 500), (1280, 800)):
        quiet.resize(*size)
        assert pump(quiet, 3, lambda: y(home.live_card, True) <= y(quiet.player_bar)), (style, size)
        pump(quiet, 0.2, lambda: False)                          # rien ne revient en arrière ensuite
        assert y(home.live_card, True) <= y(quiet.player_bar), (style, size)
        assert len({y(t) for t in tiles}) == 1 and len({t.x() for t in tiles}) == 3, (style, size)
        assert home.scroll.horizontalScrollBar().maximum() == 0
    assert y(home.live_card) > y(home.cards)                     # fenêtre normale : sous les bibliothèques
    for size in ((1280, 800), (1280, 700)):                      # tout l'Accueil sans défiler
        quiet.resize(*size)
        assert pump(quiet, 3, lambda: home.scroll.verticalScrollBar().maximum() == 0), (style, size)
        assert y(home.todo_row, True) <= y(quiet.player_bar), (style, size)
    assert not quiet.errors


def test_c339_pages_opened_on_demand_have_the_same_background(quiet):  # noqa: F811
    """Diagnostic, Transfert, Mode live… : ces pages gardaient l'ancien fond noir à côté du volet de verre."""
    from djsync.ui import theme

    quiet.resize(1280, 800)
    _use(quiet, "ios")
    for open_page in (lambda: quiet.open_diagnostic("missing"), quiet.open_transfer, quiet.open_live):
        open_page()
        pump(quiet, 0.5, lambda: False)
        img = quiet.stack.grab().toImage()
        c = img.pixelColor(img.width() // 2, 8)
        assert c.name().upper() != theme.BG.upper() and c.blue() > c.green() + 20
    css = theme.stylesheet()
    assert "QTreeView::indicator" in css                         # cases des listes : même dessin que les autres cases


# ------------------------------------------------------------------ B159
@pytest.mark.parametrize("key", ["search", "hq", "import"])
def test_b159_selection_buttons_stay_above_the_floating_player(quiet, key):  # noqa: F811
    """La barre d'actions arrive après le premier affichage (liste vide qui touche le bas) : la place du lecteur
    doit déjà être gardée. Rechercher : même cas quand la recherche part de l'Accueil (tableau montré d'emblée)."""
    _use(quiet, "ios")
    page = quiet.views[key]
    if key == "search":
        page.start_box.hide()
        page.table.show()
    quiet.show_view(key)
    assert pump(quiet, 3, lambda: page.property("liquidUnder") is not None)
    page.sel_bar.show()
    pump(quiet, 0.3, lambda: False)
    bar = quiet.player_bar
    low = page.sel_bar.mapTo(quiet, page.sel_bar.rect().bottomLeft()).y()
    top = bar.mapTo(quiet, bar.rect().topLeft()).y()
    assert low < top, f"{key}: buttons end at {low}, player starts at {top}"


# ------------------------------------------------------------------ B160
@pytest.mark.parametrize("tint", ["default", "navy"])
def test_b160_liquid_oled_background_is_true_black(tint):
    """Liquid sur fond OLED : derrière le verre, le fond doit rester noir pur (pas de fondu ni de halos de la
    couleur choisie) ; en sombre, le fondu et les halos restent."""
    from PySide6.QtGui import QColor

    from djsync.ui import liquid, theme

    QApplication.instance() or QApplication([])
    old = (theme.CURRENT_BACKGROUND, theme.CURRENT_BRIGHTNESS, theme.ACCENT)
    try:
        theme.ACCENT = "#8B6CF0"
        theme.apply_background(tint, "oled")
        liquid._WALL.clear()
        img = liquid.wallpaper(400, 600).toImage()
        worst = max(max(QColor(img.pixel(x, y)).getRgb()[:3]) for x in range(0, 400, 20) for y in range(0, 600, 20))
        assert worst <= 12, f"OLED Liquid background not black: max channel {worst}"
        assert theme.liquid_colors()["fade"] == theme.BG
        theme.apply_background(tint, "dark")
        liquid._WALL.clear()
        img = liquid.wallpaper(400, 600).toImage()
        assert QColor(img.pixel(200, 5)).getRgb()[:3] != QColor(theme.BG).getRgb()[:3]     # fondu coloré en sombre
    finally:
        theme.apply_background(old[0], old[1])
        theme.ACCENT = old[2]
        liquid._WALL.clear()


# ------------------------------------------------------------------ C352
@pytest.fixture
def density_reset():
    from djsync.ui import text_density

    yield text_density
    text_density.set_level("all")


def test_c352_levels_hide_only_marked_texts(density_reset):
    from PySide6.QtWidgets import QLabel, QVBoxLayout

    td = density_reset
    QApplication.instance() or QApplication([])
    root = QWidget()
    lay = QVBoxLayout(root)
    title, helped, figure, own = QLabel("Title"), td.help_text(QLabel("How it works")), td.metric(QLabel("57 tracks")), \
        td.help_text(QLabel("hidden by the page"))
    for w in (title, helped, figure, own):
        lay.addWidget(w)
    root.show()
    own.hide()                                                   # la page cache ce texte elle-même
    expected = {"all": (True, True), "essential": (False, True), "minimal": (False, False)}       # C353 : 3 niveaux
    for level, (h, m) in expected.items():
        td.set_level(level)
        QApplication.processEvents()
        assert title.isVisible(), level                          # jamais touché
        assert (helped.isVisible(), figure.isVisible()) == (h, m), level
        assert not own.isVisible(), level                        # reste caché, même au niveau « Tout »
    td.set_level("minimal")
    figure.show()                                                # la page réaffiche un chiffre : il reste caché
    QApplication.processEvents()
    assert not figure.isVisible()
    late = td.metric(QLabel("6 results"))                        # texte créé après le choix du niveau
    lay.addWidget(late)
    QApplication.processEvents()
    assert not late.isVisible()
    td.set_level("all")
    QApplication.processEvents()
    assert figure.isVisible() and late.isVisible() and helped.isVisible() and not own.isVisible()
    root.close()


def test_c352_settings_choice_applies_at_once(quiet, density_reset):  # noqa: F811
    from djsync.settings import Settings

    assert Settings(text_density="bogus").normalize().text_density == "all"
    view = quiet.views["settings"] if "settings" in quiet.views else None
    quiet.show_view("settings")
    view = quiet.views["settings"]
    labels = view._density_labels
    assert list(labels) == ["all", "essential", "minimal"]
    home = quiet.views["home"]
    quiet.show_view("home")
    pump(quiet, 1, lambda: home.live_card.sub_lbl.isVisible())
    assert home.live_card.sub_lbl.isVisible() and home.live_card.title_lbl.isVisible()
    view.density_menu.setCurrentText(labels["essential"])
    pump(quiet, 0.3, lambda: False)
    assert quiet.ctrl.settings.text_density == "essential"
    assert not home.live_card.sub_lbl.isVisible() and home.live_card.title_lbl.isVisible()
    view.density_menu.setCurrentText(labels["all"])
    pump(quiet, 0.3, lambda: False)
    assert home.live_card.sub_lbl.isVisible()
    assert not quiet.errors


def test_c352_welcome_offers_the_choice(quiet, density_reset):  # noqa: F811
    from djsync.ui.welcome import WelcomeDialog

    w = WelcomeDialog(quiet, quiet.ctrl)
    w.go("ready")
    assert w.density_menu.count() == 3
    w.density_menu.setCurrentText(w._density_labels["minimal"])
    assert quiet.ctrl.settings.text_density == "minimal" and density_reset.level() == "minimal"
    w.close()


# ------------------------------------------------------------------ C353
def test_c353_three_levels_and_details(density_reset):
    """Complet, Essentiel (chiffres et détails, sans aide), Minimaliste (ni aide, ni chiffres, ni détails) ; les
    réglages de C352 sont convertis."""
    from PySide6.QtWidgets import QLabel, QProgressBar, QVBoxLayout

    from djsync.settings import Settings

    td = density_reset
    assert td.LEVELS == ("all", "essential", "minimal")
    assert Settings(text_density="metrics").normalize().text_density == "essential"
    assert Settings(text_density="help").normalize().text_density == "all"
    assert Settings(text_density=3).normalize().text_density == "all"
    assert td.normalize("metrics") == "essential" and td.normalize("bogus") == "all"
    QApplication.instance() or QApplication([])
    root = QWidget()
    lay = QVBoxLayout(root)
    helped, figure, bar = td.help_text(QLabel("How it works")), td.metric(QLabel("57 tracks")), td.detail(QProgressBar())
    for w in (helped, figure, bar):
        lay.addWidget(w)
    root.show()
    calls = []
    td.on_change(lambda: calls.append(td.level()))
    for level, want in {"all": (1, 1, 1), "essential": (0, 1, 1), "minimal": (0, 0, 0)}.items():
        td.set_level(level)
        QApplication.processEvents()
        assert (helped.isVisible(), figure.isVisible(), bar.isVisible()) == tuple(map(bool, want)), level
    assert calls[-3:] == ["all", "essential", "minimal"]
    root.close()


def test_c353_minimal_home_and_library(quiet, density_reset):  # noqa: F811
    """Minimaliste : plus de compteurs de sons et de playlists ni de jauge sur l'accueil, plus de compteurs dans
    l'arbre de la Bibliothèque ; l'alerte « sons à analyser » reste."""
    td = density_reset
    quiet.show_view("home")
    home = quiet.views["home"]
    pump(quiet, 1, lambda: home.findChild(QWidget, "home_info") is not None)
    info = home.findChild(QWidget, "home_info")
    assert info is not None and info.isVisible()
    td.set_level("minimal")
    pump(quiet, 0.3, lambda: False)
    info = home.findChild(QWidget, "home_info")
    assert info is not None and not info.isVisible()
    warn = home.findChild(QWidget, "home_unanalysed")
    assert warn is None or warn.isVisible()
    assert not quiet.usb_bar.isVisible()
    quiet.show_view("library")
    nav = quiet.views["library"].nav
    pump(quiet, 0.5, lambda: False)
    assert nav.isColumnHidden(1)
    td.set_level("essential")
    pump(quiet, 0.3, lambda: False)
    assert not nav.isColumnHidden(1)
    td.set_level("all")
    assert not quiet.errors


# ------------------------------------------------------------------ B161
def test_b161_message_stays_above_the_page_shown_after_it(quiet):  # noqa: F811
    """Le message « 16 téléchargements ajoutés » restait sous la page Téléchargements ouverte ensuite : en Liquid,
    les boutons de la liste d'analyse passaient par-dessus."""
    _use(quiet, "ios")
    quiet.show_view("home")
    quiet._message("info", "16 downloads queued")
    quiet.show_view("downloads")
    pump(quiet, 0.5, lambda: False)
    kids = [c for c in quiet.stack.children() if isinstance(c, QWidget)]
    assert kids.index(quiet.toast) > kids.index(quiet.stack.currentWidget())

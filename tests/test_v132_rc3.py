"""1.3.2-rc.3 : tests de la rc.2 (auteur, 04/11) et signalements de testeurs."""
from __future__ import annotations

from .test_v122 import demo, usb  # noqa: F401
from .qt_util import pump


def _tracks(demo, n=3):  # noqa: F811
    lib = demo.views["library"]
    demo.show_view("library")
    assert pump(demo, 4, lambda: lib.table.total > n - 1)
    return [r.data for r in lib.table.all_rows() if r.data is not None][:n]


# ------------------------------------------------------------------ B49 : introuvables pas « en échec »
def test_find_missing_names_the_absent_drive(tmp_path):
    from pathlib import Path, PureWindowsPath

    from djsync.models import LibraryTrack
    from djsync.ui.ctrl.diagnostic import missing_map, missing_reason
    from djsync.ui.ctrl.library_ops import missing_summary

    here = tmp_path / "a.m4a"
    here.write_bytes(b"x")
    gone = tmp_path / "b.m4a"
    other = Path("/Volumes/NO_SUCH_DRIVE_DJSYNC/Contents/c.m4a")
    paths = {1: here, 2: gone, 3: other}

    class Lib:
        def absolute_path(self, x):
            return paths[x.content_id]

    tracks = [LibraryTrack(content_id=i, title=str(i), artist="", album=None, duration_seconds=1, bpm=0,
                           file_type="m4a", source_url=None, date_added="", is_analysed=False, path=str(p))
              for i, p in paths.items()]
    found = missing_map(Lib(), tracks)
    assert found == {2: "", 3: "NO_SUCH_DRIVE_DJSYNC"}
    assert missing_reason(Lib(), tracks[0]) is None and missing_reason(Lib(), tracks[1]) == ""
    from djsync.i18n import set_language

    set_language("fr")
    try:
        text = missing_summary({2: "", 3: "E:", 4: "E:"})
        assert text.startswith("3 fichiers introuvables") and "2 sur E: (pas branché)" in text
    finally:
        set_language("en")
    assert PureWindowsPath("E:/x").drive == "E:"


def test_analyse_all_leaves_out_missing_files(demo):  # noqa: F811
    """« Tout analyser » / bouton Analyser : un fichier introuvable est mis à part, pas compté en échec."""
    tracks = _tracks(demo)
    ctrl = demo.ctrl
    gone = ctrl.library.absolute_path(tracks[0])
    gone.unlink()
    results = []
    ctrl.analyze([tracks[0].content_id], force=True, on_done=lambda r: results.append(r))
    assert pump(demo, 10, lambda: results)
    ok_n, skipped, failed = results[0]
    assert failed == 0 and ok_n == 0
    assert ctrl.analysis_results.get(tracks[0].content_id) == "missing"
    assert tracks[0].content_id in ctrl.missing_files
    down = demo.views["downloads"]
    text, tags = down._state(tracks[0])
    assert "dup" in tags and ("introuvable" in text or "not found" in text)
    assert not demo.errors


# ------------------------------------------------------------------ C124 : pastille et entrée « Introuvables »
def test_library_marks_missing_files(demo):  # noqa: F811
    from djsync.ui.views.library_view import MISS

    tracks = _tracks(demo)
    lib = demo.views["library"]
    ctrl = demo.ctrl
    ctrl.library.absolute_path(tracks[1]).unlink()
    ctrl.__dict__.pop("_missing_checked", None)
    ctrl.check_missing_files(lib.all_tracks)
    assert pump(demo, 6, lambda: tracks[1].content_id in ctrl.missing_files)
    pump(demo, 0.3)
    row = lib.table.row(str(tracks[1].content_id))
    assert row is not None and "missing" in row.tags and row.values.get("_tip")
    assert lib._items[MISS].text(1) == "1"
    assert tracks[1].content_id not in [x.content_id for x in lib._unanalysed()]
    lib._goto(MISS)
    assert [r.data.content_id for r in lib.table.all_rows()] == [tracks[1].content_id]
    assert lib.miss_btn.isVisibleTo(lib)
    assert not demo.errors


# ------------------------------------------------------------------ B41 : versions lisibles comparées
def test_unreadable_reference_does_not_stop_the_group(monkeypatch):
    """Groupe de 4 : la meilleure version (référence d'avant) est introuvable ; les deux lisibles sont
    quand même comparées entre elles, les autres ont leur raison."""
    from types import SimpleNamespace

    from djsync.analysis import fingerprint
    from djsync.core import duplicates

    def track(cid, bitrate):
        return SimpleNamespace(content_id=cid, title="Chargé", artist="Kaaris", duration_seconds=200,
                               bitrate=bitrate, file_type="m4a", is_analysed=True, date_added="", path="")

    best, gone2, a, b = track(1, 320), track(2, 256), track(3, 128), track(4, 128)
    monkeypatch.setattr(fingerprint, "is_usable", lambda fp: fp is not None)
    same = SimpleNamespace(verdict="same", share=0.98, shift_ms=0.0)
    monkeypatch.setattr(fingerprint, "compare", lambda *a_, **k: same)
    prints = {1: None, 2: None, 3: "fp3", 4: "fp4"}
    reasons = {}
    groups, matches = duplicates.refine_by_audio([[best, gone2, a, b]], lambda x: prints[x.content_id],
                                                 reasons=reasons)
    assert len(groups) == 1 and len(groups[0]) == 4
    assert sorted([matches[3] == "reference", matches[4] == "reference"]) == [False, True]
    assert same in (matches[3], matches[4])
    assert matches[1] is None and matches[2] is None
    assert reasons == {1: "unreadable", 2: "unreadable"}
    reasons = {}
    prints = {1: None, 2: None, 3: None, 4: "fp4"}
    groups, matches = duplicates.refine_by_audio([[best, gone2, a, b]], lambda x: prints[x.content_id],
                                                 reasons=reasons)
    assert all(matches[i] is None for i in (1, 2, 3, 4)) and reasons[4] == "alone"


# ------------------------------------------------------------------ B50 : fluidité de Grille et cues
def test_frame_meter_reports_gaps(monkeypatch, caplog):
    import logging

    from djsync.ui import cursor

    now = {"t": 100.0}
    monkeypatch.setattr(cursor.time, "perf_counter", lambda: now["t"])
    m = cursor.FrameMeter("beat grid")
    with caplog.at_level(logging.INFO, logger="djsync.ui.cursor"):
        for k in range(700):
            m.frame(4.0, 1.0, 6.0)
            now["t"] += 0.09 if k % 60 == 59 else 1 / 60       # un trou de 90 ms par seconde
    text = caplog.text
    assert "worst gap 90 ms" in text and "gap(s) over 50 ms" in text and "6.0 ms work per frame" in text


def test_overview_static_layer_is_reused(demo):  # noqa: F811
    """La vue d'ensemble garde la forme d'onde en mémoire : redessiner pour le curseur ne la refait pas."""
    from types import SimpleNamespace

    from djsync.ui.grid_overview import GridOverview

    ov = GridOverview()
    ov.resize(600, 60)
    ed = SimpleNamespace(wave=None, detail=[(0.5, "#3366ff")] * 100, duration_ms=60000, cues=[], view_s=8.0,
                         start_ms=0.0, cursor_ms=1000.0)
    ov.editor = ed
    first = ov._static_layer(600, 60)
    ed.cursor_ms, ed.start_ms = 5000.0, 2000.0
    assert ov._static_layer(600, 60) is first                 # même image : seul le curseur bouge
    ov.grab()                                                 # paintEvent sans erreur
    ed.detail = [(0.9, "#3366ff")] * 120
    assert ov._static_layer(600, 60) is not first             # nouvelles données : image refaite
    ov.deleteLater()


def test_player_reserve_absorbs_a_100ms_hiccup():
    import sys

    from djsync.audio import player as P

    if sys.platform != "darwin":
        assert P.BUFFER_MS * (P.PERIODS or 3) == 120


# ------------------------------------------------------------------ B51 : molette dans les Paramètres
def test_wheel_scrolls_the_settings_instead_of_changing_a_value(demo):  # noqa: F811
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QApplication, QComboBox

    view = demo.views["settings"]
    demo.show_view("settings")
    view.show_section("download")            # 1.5.0-rc.5 (C323) : Général n'a plus de liste (segments)
    pump(demo, 0.5)
    combos = [c for c in view.area.findChildren(QComboBox) if c.isVisibleTo(view) and c.count() > 1]
    assert combos
    combo = combos[0]
    assert combo.property("_wheel_guard")
    before = combo.currentIndex()
    bar = view.area.verticalScrollBar()
    bar.setValue(0)
    ev = QWheelEvent(QPointF(5, 5), QPointF(combo.mapToGlobal(QPoint(5, 5))), QPoint(0, 0), QPoint(0, -120),
                     Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    QApplication.sendEvent(combo, ev)
    pump(demo, 0.2)
    assert combo.currentIndex() == before                  # la valeur ne change pas
    assert bar.value() > 0 or bar.maximum() == 0           # la page a défilé
    combo.setFocus()
    pump(demo, 0.1)
    if combo.hasFocus():                                   # cliqué : la molette change la valeur, comme avant
        QApplication.sendEvent(combo, QWheelEvent(QPointF(5, 5), QPointF(combo.mapToGlobal(QPoint(5, 5))),
                                                  QPoint(0, 0), QPoint(0, -120), Qt.NoButton, Qt.NoModifier,
                                                  Qt.NoScrollPhase, False))
        assert combo.currentIndex() != before
    assert not demo.errors


# ------------------------------------------------------------------ C123 : premier lancement agrandi
def test_first_launch_opens_maximized(monkeypatch, tmp_path):
    from djsync.settings import Settings
    from djsync.ui.app import DJSyncApp

    monkeypatch.setenv("DJSYNC_HOME", str(tmp_path / "home"))
    first = DJSyncApp(Settings())
    assert first._start_maximized
    first.deleteLater()
    s = Settings()
    s.geometry, s.maximized = "AdnQywADAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=", False
    again = DJSyncApp(s)
    assert not again._start_maximized                     # ensuite : comme on l'a laissée
    again.deleteLater()


# ------------------------------------------------------------------ C127 : Diagnostic sur le dernier onglet
def test_diagnostic_reopens_on_the_last_tab(demo, monkeypatch):  # noqa: F811
    opened = []
    import djsync.ui.duplicates_dialog as dd
    import djsync.ui.missing_dialog as md

    monkeypatch.setattr(dd, "DuplicatesDialog", lambda *a: opened.append("dup"))
    monkeypatch.setattr(md, "MissingFilesDialog", lambda *a: opened.append("missing"))
    monkeypatch.setattr(demo, "reopen_dialog_page", lambda cls: None)
    demo.ctrl.settings.diag_tab = "missing"                # 1.4.1 (C140) : par défaut « Un son », voir test_v141_c140
    demo.open_diagnostic()
    assert opened[-1] == "missing"
    demo.open_diagnostic("dup")
    assert demo.ctrl.settings.diag_tab == "dup"
    demo.open_diagnostic()                                 # bouton « Diagnostic » : là où on était
    assert opened[-1] == "dup"
    demo.open_diagnostic("missing")                        # un lien précis garde son onglet
    assert opened[-1] == "missing"


# ------------------------------------------------------------------ C128 : accueil plus lisible
def test_welcome_has_a_size_hierarchy_and_centred_thanks(demo):  # noqa: F811
    from PySide6.QtWidgets import QLabel

    from djsync.ui.welcome import WelcomeDialog

    d = WelcomeDialog(demo, demo.ctrl)
    d._step = 1                                   # 1.4.2 (A2-11) : bienvenue et langue sur le premier écran
    d._build()
    roles = {lbl.property("role") for lbl in d.findChildren(QLabel)}
    assert {"title", "h2"} <= roles
    assert not hasattr(d, "thanks_lbl")           # 1.4.5 : remerciements seulement dans Paramètres
    texts = " ".join(lbl.text() for lbl in d.findChildren(QLabel))
    assert "Rekordbox" in texts and "Tazyh" not in texts
    d.close()
    assert not demo.errors


# ------------------------------------------------------------------ C126 : retirer en lot
def test_missing_files_can_be_removed_in_bulk_even_on_an_absent_drive(demo, monkeypatch):  # noqa: F811
    from PySide6.QtWidgets import QPushButton

    from djsync.ui import dialogs
    from djsync.ui.ctrl.diagnostic import MissingItem
    from djsync.ui.missing_dialog import MissingFilesDialog

    tracks = _tracks(demo)
    monkeypatch.setattr(demo.ctrl, "find_missing", lambda ok: None)
    removed, confirms = [], []
    monkeypatch.setattr(demo.ctrl, "remove_missing", lambda ids, ok=None, err=None: (removed.append(list(ids)),
                                                                                       ok and ok()))

    class Confirm:
        def __init__(self, parent, title, msg, go, **kw):
            confirms.append(kw.get("detail", ""))
            go()

    monkeypatch.setattr(dialogs, "ConfirmDialog", Confirm)
    d = MissingFilesDialog(demo, demo.ctrl)
    items = [MissingItem(tracks[0], "/x/a.m4a"),
             MissingItem(tracks[1], "E:/Contents/b.m4a", offline=True, volume="E:"),
             MissingItem(tracks[2], "E:/Contents/c.m4a", offline=True, volume="E:")]
    d._loaded(items)
    assert not d.remove_checked_btn.isEnabled()
    labels = [b.text() for b in d.findChildren(QPushButton)]
    assert any("E:" in x for x in labels)
    d._check(lambda it: it.offline and it.volume == "E:")      # « Cocher ceux de E: »
    assert d.remove_checked_btn.isEnabled() and "2" in d.remove_checked_btn.text()
    d._remove_checked()
    assert removed == [[tracks[1].content_id, tracks[2].content_id]]
    assert confirms and "E:" in confirms[0]                    # avertissement : disque débranché
    assert [i.track.content_id for i in d.items] == [tracks[0].content_id]
    d.close()
    assert not demo.errors

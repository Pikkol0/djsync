"""1.3.2 : accueil (C54), hors playlist (C56), réglages par défaut (C57), boutons de ligne (C58),
premiers pas (C68), raccourci système (C70), version sur l'Accueil (C73), écoute depuis la recherche (C74),
page Analyser (C76)."""
import json
import sys
from pathlib import Path

import pytest

from .test_v122 import demo, usb  # noqa: F401
from .qt_util import find, pump


# ------------------------------------------------------------------ C57
def test_reset_to_defaults_keeps_state_and_optionally_choices(tmp_path):
    from djsync.settings import Settings

    s = Settings()
    s.language, s.contents_dir, s.geometry = "fr", "Musique", "10,10,800,600"
    s.welcome_done = True
    default = Settings.fresh()                       # 1.5.0-rc.4 (C306) : valeurs d'une installation neuve (Liquid)
    changed = [f for f in ("theme", "accent", "volume") if hasattr(s, f)]
    for f in changed:
        v = getattr(s, f)
        setattr(s, f, (v + 1) if isinstance(v, int) and not isinstance(v, bool) else ("lime" if isinstance(v, str) else v))
    old = s.reset_to_defaults(keep_choices=True)
    assert s.language == "fr" and s.contents_dir == "Musique"         # choix gardés
    assert s.geometry == "10,10,800,600" and s.welcome_done is True   # état jamais touché
    for f in changed:
        assert getattr(s, f) == getattr(default, f)
    s.restore(old)                                                    # Annuler
    assert s.language == "fr" and s.geometry == "10,10,800,600"
    s.reset_to_defaults(keep_choices=False)
    assert s.language == default.language and s.contents_dir == default.contents_dir
    assert s.geometry == "10,10,800,600"


# ------------------------------------------------------------------ C54
def test_first_run_only_without_a_settings_file(tmp_path):
    from djsync.settings import Settings

    fresh = Settings.load(tmp_path / "none.json")
    assert fresh.first_run is True and fresh.welcome_done is False
    assert (fresh.ui_style, fresh.background, fresh.theme) == ("ios", "ios", "violet")    # 1.5.0-rc.4 (C306) ; rc.5 : violet
    old = tmp_path / "old.json"
    old.write_text(json.dumps({"language": "fr"}), encoding="utf-8")   # mise à jour d'une version d'avant
    upd = Settings.load(old)
    assert upd.first_run is False and upd.welcome_done is True
    assert upd.ui_style == "recoredbox"                               # C306 : installation neuve seulement


def test_welcome_two_steps_and_done(demo, monkeypatch):  # noqa: F811
    from djsync.ui.welcome import WelcomeDialog

    monkeypatch.setattr(demo.ctrl.settings, "save", lambda *a, **k: None)
    w = WelcomeDialog(demo, demo.ctrl)
    assert w._step == 1
    w._choose(demo.ctrl.settings.language)                      # même langue : étape 2
    assert w._step == 2 and hasattr(w, "shortcut")
    w._finish()
    assert demo.ctrl.settings.welcome_done is True
    assert not demo.errors


# ------------------------------------------------------------------ C68
def test_help_opens_on_first_steps(demo):  # noqa: F811
    from djsync.ui.help_dialog import HelpDialog

    h = HelpDialog(demo, start=True)
    assert h.tabs.currentIndex() == 0 and h.tabs.count() >= 2
    h.close()


# ------------------------------------------------------------------ C70
@pytest.mark.skipif(sys.platform == "win32", reason="raccourci .desktop (Linux)")
def test_linux_shortcut_created_and_removed(tmp_path):
    from djsync.core import shortcut

    exe = tmp_path / "DJSync"
    exe.write_text("#!/bin/sh\n")
    dest = shortcut.location("linux", home=tmp_path)
    assert dest.name == "djsync.desktop"
    shortcut.create(dest=dest, exe=exe, platform="linux")
    text = dest.read_text(encoding="utf-8")
    assert f'Exec="{exe}"' in text and "Name=DJSync" in text
    assert shortcut.remove(dest, "linux") is True and not dest.exists()


def test_shortcut_needs_the_downloaded_program(monkeypatch):
    from djsync.core import shortcut

    monkeypatch.delenv("DJSYNC_LAUNCHER", raising=False)
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    assert shortcut.target() is None                            # depuis les sources : rien à pointer
    with pytest.raises(OSError):
        shortcut.create(dest=Path("/nonexistent/x.desktop"), platform="linux")
    assert shortcut.location("win32").name == "DJSync.lnk"
    assert shortcut.location("darwin", home=Path("/h")) == Path("/h/Applications/DJSync.app")


# ------------------------------------------------------------------ C73
def test_version_on_home_opens_about(demo):  # noqa: F811
    from djsync import full_version

    home = demo.views["home"]
    assert full_version() in home.version_btn.text()
    home._open_about()
    assert pump(demo, 2, lambda: demo.stack.currentWidget() is demo.views["settings"])
    assert not demo.errors


# ------------------------------------------------------------------ C74
def test_announce_shows_the_track_while_it_loads():
    from djsync.audio.player import LOADING, AudioPlayer, NowPlaying

    states = []
    p = AudioPlayer(lambda fn: fn(), lambda kind, payload: states.append((kind, payload)) if kind == "state" else None)
    p.announce(NowPlaying("Titre", "Artiste", ""))
    assert p.state == LOADING and p.meta.title == "Titre"
    p.stop()


# ------------------------------------------------------------------ C58
def test_action_columns_are_buttons(demo):  # noqa: F811
    from djsync.ui.table import ICON_COLUMNS, _ButtonDelegate

    assert {"dl", "grid", "an"} <= set(ICON_COLUMNS)
    lib = demo.views["library"]
    demo.show_view("library")
    assert pump(demo, 4, lambda: lib.table.total > 0)
    keys = [c.key for c in lib.table.columns]
    assert "grid" in keys or "an" in keys
    assert any(isinstance(lib.table.itemDelegateForColumn(i), _ButtonDelegate) for i in range(len(keys)))
    assert not demo.errors


# ------------------------------------------------------------------ C56
def test_tracks_outside_any_playlist(demo):  # noqa: F811
    lib = demo.views["library"]
    demo.show_view("library")
    assert pump(demo, 4, lambda: lib.table.total > 0)
    ids = [r.data.content_id for r in lib.table.all_rows() if r.data is not None]
    got = []
    demo.ctrl.orphan_ids(ids, got.append)
    assert pump(demo, 4, lambda: bool(got))
    orphans = got[0]
    assert orphans <= set(ids)
    in_lists = demo.ctrl.library.playlists_of(ids)
    assert orphans == {cid for cid in ids if not in_lists.get(cid)}
    from djsync.ui.views.library_view import ORPH

    assert ORPH in lib._items
    assert not demo.errors


# ------------------------------------------------------------------ C76
def test_analysis_page_lists_tracks_and_starts(demo, monkeypatch):  # noqa: F811
    from djsync.ui.analysis_dialog import AnalysisDialog

    lib = demo.views["library"]
    demo.show_view("library")
    assert pump(demo, 4, lambda: lib.table.total > 1)
    tracks = [r.data for r in lib.table.all_rows() if r.data is not None][:3]
    started = []
    monkeypatch.setattr(demo.ctrl, "analyze", lambda ids, force=False: started.append((list(ids), force)))
    d = AnalysisDialog(demo, demo.ctrl, tracks)
    assert d.list.count() == len(tracks)
    d.force.setChecked(True)                                    # analyser à nouveau : tous concernés
    first = d.list.item(0)
    from PySide6.QtCore import Qt

    first.setCheckState(Qt.Unchecked)                           # retirer un son de la liste
    assert len(d._todo()) == len(tracks) - 1
    d._start()
    pump(demo, 4, lambda: bool(started))        # 1.4.1 (C131) : sons de Rekordbox comptés avant le lancement
    assert started and len(started[0][0]) == len(tracks) - 1 and started[0][1] is True
    assert not d.start_btn.isVisible() or d.start_btn.isHidden()
    d.close()
    assert not demo.errors


# ------------------------------------------------------------------ C80
def _dup_page(demo, monkeypatch, refine):  # noqa: F811
    from djsync.ui.duplicates_dialog import DuplicatesDialog

    monkeypatch.setattr(demo.ctrl, "refine_duplicate_group", lambda g, ok: None)    # vérification à la main
    dup = DuplicatesDialog(demo.views["home"], demo.ctrl)
    assert pump(demo, 4, lambda: len(dup.groups) == 1)
    return dup


def test_same_title_different_audio_stays_greyed_and_never_deleted(demo, monkeypatch):  # noqa: F811
    dup = _dup_page(demo, monkeypatch, None)
    group = list(dup.groups[0])
    lib = demo.views["library"]
    demo.show_view("library")
    assert pump(demo, 4, lambda: lib.table.total > 2)
    stranger = next(r.data for r in lib.table.all_rows()
                    if r.data is not None and r.data.content_id not in {x.content_id for x in group})
    dup.groups[0] = group + [stranger]                       # 3 sons au même titre, dont un son différent
    dup._refined(dup.groups[0], [group])
    assert [x.content_id for x in dup.groups[0]] == [x.content_id for x in group]
    assert dup.apart[0] == [stranger]                        # gardé, grisé
    dup._select(0)
    deleted = []
    monkeypatch.setattr(demo.ctrl, "schedule_duplicates_merge", lambda keep, others, *a, **k: deleted.append(others) or 1)
    dup._apply()
    assert deleted and stranger.content_id not in deleted[0]  # jamais supprimé par la fusion
    dup.close()
    assert not demo.errors


def test_group_without_real_duplicate_goes_to_the_same_titles_section(demo, monkeypatch):  # noqa: F811
    dup = _dup_page(demo, monkeypatch, None)
    group = dup.groups[0]
    dup._refined(group, [])                                  # aucun son identique
    assert dup.groups == [] and dup.same_titles == [group]
    assert dup.list.count() == 2                             # titre de section + le groupe
    assert not (dup.list.item(0).flags() & __import__("PySide6.QtCore", fromlist=["Qt"]).Qt.ItemIsSelectable)
    dup._select(1)
    assert dup._same_index == 0 and not dup.apply_btn.isEnabled()
    dup._set_apart(group[0], group[1:])                      # « pas un doublon » : la section se vide
    assert dup.same_titles == [] and len(demo.ctrl.duplicate_ignores.entries) == 1
    assert demo.ctrl.diag_counts.get("dup") == 0
    dup.close()
    assert not demo.errors


# ------------------------------------------------------------------ C84
def test_progress_bar_and_verify_a_group_first(demo, monkeypatch):  # noqa: F811
    from djsync.ui.duplicates_dialog import DuplicatesDialog

    asked = []
    monkeypatch.setattr(demo.ctrl, "refine_duplicate_group", lambda g, ok: asked.append(g))
    dup = DuplicatesDialog(demo.views["home"], demo.ctrl)
    assert pump(demo, 4, lambda: len(dup.groups) == 1)
    assert dup.bar.isVisible() and dup.bar.maximum() == 1 and dup.bar.value() == 0
    g = dup.groups[0]
    a, b, c = list(g), [g[0], g[0]], [g[1], g[0]]             # trois groupes en attente
    dup.groups, dup.verified, dup.apart, dup._refining = [a, b, c], [False] * 3, [[], [], []], None
    dup._select(0)
    dup.verify_now(2)                                         # clic droit ▸ Vérifier ce groupe maintenant
    assert asked[-1] == c                                     # passé devant le groupe affiché
    dup._refined(c, [c])
    assert asked[-1] == a                                     # puis le groupe affiché
    assert dup.bar.maximum() == 3 and dup.bar.value() == 1
    dup._refined(a, [a])
    dup._refined(b, [b])
    assert not dup.bar.isVisible()                            # tout vérifié : la barre disparaît
    dup.close()
    assert not demo.errors


# ------------------------------------------------------------------ C82
def _merge_page(demo, monkeypatch):  # noqa: F811
    from djsync.ui.duplicates_dialog import DuplicatesDialog

    monkeypatch.setattr(demo.ctrl, "refine_duplicate_group", lambda g, ok: ok([g]))
    dup = DuplicatesDialog(demo.views["home"], demo.ctrl)
    assert pump(demo, 4, lambda: len(dup.groups) == 1 and all(dup.verified))
    return dup


def test_merge_without_confirmation_and_undo_changes_nothing(demo, monkeypatch):  # noqa: F811
    from djsync.ui.dialogs import ConfirmDialog

    demo.ctrl.settings.merge_undo_s = 5
    written = []
    monkeypatch.setattr(demo.ctrl, "resolve_duplicates", lambda *a, **k: written.append(a))
    dup = _merge_page(demo, monkeypatch)
    before = demo.ctrl.library.list_tracks()
    dup._apply()
    assert find(demo, ConfirmDialog) is None                  # plus de fenêtre
    assert dup.groups == [] and dup.undo_btn.isVisible()      # le groupe quitte la liste tout de suite
    assert len(demo.ctrl.pending_merges) == 1
    dup._undo_last()                                          # Annuler
    assert dup.groups and len(dup.groups[0]) == 2 and not demo.ctrl.pending_merges
    pump(demo, 6)                                             # le délai passe : rien n'est écrit
    assert written == [] and len(demo.ctrl.library.list_tracks()) == len(before)
    dup.close()
    assert not demo.errors


def test_merge_is_written_after_the_delay(demo, monkeypatch):  # noqa: F811
    demo.ctrl.settings.merge_undo_s = 5
    dup = _merge_page(demo, monkeypatch)
    n = len(demo.ctrl.library.list_tracks())
    dup._apply()
    assert len(demo.ctrl.library.list_tracks()) == n          # rien avant le délai
    assert pump(demo, 10, lambda: len(demo.ctrl.library.list_tracks()) == n - 1 and not dup._pending)
    assert not demo.ctrl.pending_merges and not dup.undo_btn.isVisible()
    dup.close()
    assert not demo.errors


def test_pending_merge_applied_before_closing(demo, monkeypatch):  # noqa: F811
    demo.ctrl.settings.merge_undo_s = 30
    dup = _merge_page(demo, monkeypatch)
    n = len(demo.ctrl.library.list_tracks())
    dup._apply()
    assert demo.ctrl.flush_merges() == 1                      # fermeture / changement de clé
    assert len(demo.ctrl.library.list_tracks()) == n - 1 and not demo.ctrl.pending_merges
    dup.close()
    assert not demo.errors


# ------------------------------------------------------------------ C79
def test_duplicates_show_cue_preview_and_open_cues(demo, monkeypatch):  # noqa: F811
    from djsync.analysis.cues import Cue

    monkeypatch.setattr(demo.ctrl, "refine_duplicate_group", lambda g, ok: ok([g]))
    from djsync.ui.duplicates_dialog import DuplicatesDialog

    dup = DuplicatesDialog(demo.views["home"], demo.ctrl)
    assert pump(demo, 4, lambda: len(dup.groups) == 1 and all(dup.verified))
    a, b = dup.groups[0][:2]
    cues = [Cue(1, 4000, name="Drop"), Cue(2, 20000, 24000, 8), Cue(0, 30000)]
    monkeypatch.setattr(demo.ctrl, "load_group_cues",
                        lambda g, ok: ok({x.content_id: (cues if x.content_id == b.content_id else []) for x in g}))
    dup._select(0)
    assert pump(demo, 4, lambda: dup._cue_strips and all(s.loaded for s in dup._cue_strips.values()))
    strip = dup._cue_strips[b.content_id]
    assert [c.slot for c in strip.cues] == [1, 2, 0]
    loop = strip.cues[1]
    assert strip.marker_at(strip._x(22000)) is loop                    # la boucle est un segment
    assert "8" in strip.describe(loop) and "0:20" in strip.describe(loop)
    assert strip.marker_at(strip._x(4000)).name == "Drop"
    assert not dup._cue_strips[a.content_id].cues
    # par défaut la version qui a des cues est la source : résumé et mise en avant
    assert dup.cues_from() == b.content_id or dup.keep_index() == dup.groups[0].index(b)
    assert strip.highlight and "2" in dup.cues_summary.text() and "1" in dup.cues_summary.text()
    strip.grab()                                                       # dessin sans erreur
    # bouton « Cues » : Grille et cues du bon son, Retour = Doublons
    opened = []
    demo.ctrl.on("open_grid", lambda x: opened.append(x.content_id))
    monkeypatch.setattr(type(b), "is_analysed", property(lambda self: True), raising=False)
    dup._open_cues(b)
    assert opened and opened[-1] == b.content_id
    if demo.grid_editor is not None:
        demo._go_back(demo._grid_return)
    dup.close()
    assert not demo.errors



# ------------------------------------------------------------------ C88 + C70
def test_uninstall_also_removes_the_shortcut(demo, monkeypatch, tmp_path):  # noqa: F811
    from djsync.core import shortcut

    lnk = tmp_path / "DJSync.lnk"
    lnk.write_text("x")
    monkeypatch.setattr(shortcut, "exists", lambda *a, **k: lnk.exists())
    monkeypatch.setattr(shortcut, "location", lambda *a, **k: lnk)
    paths, _b = demo.ctrl.computer_uninstall_plan()
    assert lnk in paths                                   # affiché dans la liste de la fenêtre
    removed = []
    monkeypatch.setattr(shortcut, "remove", lambda *a, **k: removed.append(1) or True)
    demo.ctrl._remove_shortcut()
    assert removed == [1]

"""« Préparer les nouveaux sons » (1.5.0-rc.7, C331, C333) : grilles et cues vérifiés à la chaîne.

Une file de sons ouverte dans « Grille et cues », l'un après l'autre : chaque son joue depuis un passage fort, des cues
sont proposés sur les pads libres, on corrige au besoin (tous les outils de la page), puis Entrée enregistre, marque la
grille vérifiée et passe au suivant. On peut quitter à tout moment : un son validé ne revient plus, les autres si.

`PrepareDialog` choisit la portée (playlist, ou toute la bibliothèque) et les sons (tous ceux pas encore vérifiés, ou
seulement les grilles douteuses) ; `PrepRun` mène la file et tient la barre du haut de la page.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Sequence

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QCheckBox, QComboBox, QProgressBar, QWidget

from ..i18n import plural, t
from . import theme
from .dialogs import BaseDialog, ConfirmDialog
from .widgets import button, hbox, label, vbox
from .text_density import metric  # 1.5.0-rc.7 (C352)

log = logging.getLogger(__name__)
LISTEN_S = 8                      # passage fort : la fenêtre de 8 s la plus énergique
COLS_PER_S = 150                  # forme d'onde détaillée des fichiers d'analyse


def read_pool(lib: Any) -> str:
    from .ctrl.library_ops import _read_pool

    return _read_pool(lib)


# ------------------------------------------------------------------ choix des sons (sans interface)
def is_doubtful(track: Any) -> bool:
    """Grille douteuse selon l'analyse : 1er temps incertain, ou tempo qui change."""
    from .tempo_grids import TempoGridService as S

    return S.downbeat_pending(track) or S.pending(track, False)


def to_prepare(tracks: Sequence[Any], checked: Any, doubtful: bool = False) -> List[Any]:
    """Sons analysés dont la grille n'a pas encore été vérifiée, dans l'ordre donné."""
    return [x for x in tracks if x.is_analysed and x.content_id not in checked and (not doubtful or is_doubtful(x))]


def strong_ms(heights: Any, beats: Sequence[Any]) -> int:
    """Début de mesure du premier passage fort : la première fenêtre de `LISTEN_S` s presque aussi énergique que la
    plus énergique du son."""
    import numpy as np

    bars = [b[2] for b in beats if b[0] == 1] or [b[2] for b in beats] or [0]
    h = np.asarray(heights, dtype=np.float64)
    n = LISTEN_S * COLS_PER_S
    if len(h) <= n:
        return int(bars[0])
    total = np.concatenate(([0.0], np.cumsum(h * h)))
    win = total[n:] - total[:-n]
    if win.max() <= 0:
        return int(bars[0])
    at = int(np.argmax(win >= 0.92 * win.max())) * 1000.0 / COLS_PER_S
    return int(min(bars, key=lambda b: abs(b - at)))


# ------------------------------------------------------------------ la file
class PrepRun:
    """Les sons à préparer, un par un, dans « Grille et cues » (`GridEditor.run`)."""

    def __init__(self, win: Any, tracks: Sequence[Any], scope: str, cues: bool = True) -> None:
        self.win, self.ctrl, self.lib = win, win.ctrl, win.ctrl.library
        self.tracks = list(tracks)
        self.scope, self.cues = scope, cues
        self.index = 0
        self.checked = 0
        self.skipped = 0
        self._listening = False            # cues du son ouvert en cours de recherche
        self._wanted = False               # Entrée pressée pendant cette recherche : valider dès la fin
        self._busy = False

    @property
    def track(self) -> Any:
        return self.tracks[self.index]

    def start(self) -> None:
        self._open()

    def _open(self) -> None:
        self._listening = self._wanted = self._busy = False
        self.win.open_grid_editor(self.track, run=self)

    # ---------------------------------------------------------------- barre du haut de la page
    def strip(self, ed: Any) -> QWidget:
        box = QWidget()
        box.setObjectName("prep_strip")
        box.setProperty("role", "row")
        col = vbox(box, spacing=theme.px(4))
        row = hbox(spacing=theme.px(8))
        self.count_lbl = label(t("prep.count", i=self.index + 1, n=len(self.tracks)), "h2")
        row.addWidget(self.count_lbl)
        row.addWidget(label(self.scope, "dim"))
        row.addStretch(1)
        self.cues_box = QCheckBox(t("prep.cues"))
        self.cues_box.setToolTip(t("prep.cues_tip"))
        self.cues_box.setChecked(self.cues)
        self.cues_box.toggled.connect(lambda on: self._set_cues(ed, on))
        self.play_box = QCheckBox(t("prep.autoplay"))            # 1.5.1 (C355)
        self.play_box.setToolTip(t("prep.autoplay_tip"))
        self.play_box.setChecked(bool(self.ctrl.settings.prep_autoplay))
        self.play_box.toggled.connect(self._set_autoplay)
        self.all_btn = button(t("prep.cues_all"), lambda: self.ask_cues_for_rest(ed), tooltip=t("prep.cues_all_tip"))
        self.all_btn.setEnabled(self.index + 1 < len(self.tracks))
        row.addWidget(self.all_btn)
        row.addWidget(button(t("prep.skip"), lambda: self.skip(ed), icon="next", tooltip=t("prep.skip_tip")))
        self.ok_btn = button(t("prep.validate"), lambda: self.validate(ed), kind="primary", icon="check",
                             tooltip=t("prep.validate_tip"))
        row.addWidget(self.ok_btn)
        col.addLayout(row)
        bar = QProgressBar()
        bar.setRange(0, len(self.tracks))
        bar.setValue(self.index)
        bar.setTextVisible(False)
        opts = hbox(spacing=theme.px(14))                        # 1.5.1 (C355) : choix du mode à côté de l'avancement
        opts.addWidget(self.cues_box)
        opts.addWidget(self.play_box)
        opts.addWidget(bar, 1)
        col.addLayout(opts)
        for key, fn in ((Qt.Key_Return, self._enter), (Qt.Key_Enter, self._enter), (Qt.Key_PageDown, self.skip)):
            sc = QShortcut(QKeySequence(key), ed)
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(lambda f=fn: f(ed))
        return box

    def _enter(self, ed: Any) -> None:
        if ed.bpm_entry.hasFocus():                          # Entrée dans le champ BPM : l'appliquer, comme d'habitude
            ed._apply_bpm()
            ed.canvas.setFocus()
            return
        self.validate(ed)

    def _set_cues(self, ed: Any, on: bool) -> None:
        self.cues = on
        s = self.ctrl.settings
        if s.prep_cues != on:
            s.prep_cues = on
            self.ctrl.save_settings_quiet()
        if on:
            self._suggest(ed)
        else:
            ed.cue_panel.remove_suggested()

    def _set_autoplay(self, on: bool) -> None:
        """1.5.1 (C355) : même réglage que dans les Paramètres ; vaut dès le son suivant."""
        s = self.ctrl.settings
        if s.prep_autoplay != on:
            s.prep_autoplay = on
            self.ctrl.save_settings_quiet()
            self.ctrl._emit("prep_autoplay", on)

    # ---------------------------------------------------------------- son ouvert
    def loaded(self, ed: Any) -> None:
        """Grille et cues du son lus : lecture depuis un passage fort (réglable, C355), cues proposés."""
        ed.canvas.setFocus()
        at = float(ed._downbeat_service_call("downbeat_at", -1.0)) * 1000.0 if ed._db_pending else -1.0
        if at >= 0:
            ms = int(min((b[2] for b in ed.beats if b[0] == 1), key=lambda b: abs(b - at), default=ed.beats[0][2]))
        else:
            ms = strong_ms([h for h, _c in ed.detail], ed.beats)
        if not ed.ctrl.file_missing(ed.track):
            ed.ctrl.player.stop()
            if self.ctrl.settings.prep_autoplay:
                ed.play_from(ms)
            else:                                            # 1.5.1 (C355) : curseur posé au même endroit, Espace lance
                ed.go_to(ms)
            if self.cues:
                self._suggest(ed)
            nxt = self.tracks[self.index + 1] if self.index + 1 < len(self.tracks) else None
            if nxt is not None and ed.wave_style == "3band":       # forme d'onde du suivant prête d'avance
                QTimer.singleShot(1500, lambda: self.ctrl.library is self.lib
                                  and self.ctrl.load_grid_wave(nxt, lambda _w: None))
        else:
            ed.go_to(ms)

    def _suggest(self, ed: Any) -> None:
        if self._listening or not ed.beats or any(c.slot for c in ed.cues):      # déjà des hot cues : rien
            return
        self._listening = True

        def then() -> None:
            self._listening = False
            if not self.cues:                                # case décochée pendant la recherche
                ed.cue_panel.remove_suggested()
            if self._wanted:
                self._wanted = False
                self._busy = False
                self.validate(ed)

        ed.cue_panel.suggest(quiet=True, then=then)

    # ---------------------------------------------------------------- valider, passer, finir
    def validate(self, ed: Any) -> None:
        """Enregistre ce qui a changé, marque la grille vérifiée, puis son suivant."""
        if self._busy or not ed.beats:
            return
        self._busy = True
        self.ok_btn.setEnabled(False)
        if self._listening:                                  # cues encore cherchés : validé dès qu'ils sont posés
            self._wanted = True
            self.ok_btn.setText(t("cue.suggest_running"))
            return
        if ed.beats != ed.original or ed.cues_dirty() or ed.seg_tools.dirty():
            ed._save()                                       # -> saved() ou failed()
        else:
            self.saved(ed)

    def idle(self) -> None:
        """Enregistrement impossible ou refusé : on reste sur ce son."""
        self._busy = False
        try:
            self.ok_btn.setEnabled(True)
            self.ok_btn.setText(t("prep.validate"))
        except RuntimeError:
            pass

    def saved(self, ed: Any) -> None:
        def done(_r: Any) -> None:
            self.checked += 1
            ed._grid_marked = True
            ed._downbeat_resolved()
            if ed.winfo_exists():                            # page quittée entre-temps : la file s'arrête là
                self._next(ed)

        self.ctrl.mark_grid_checked(ed.track.content_id, done, quiet=True)

    def skip(self, ed: Any) -> None:
        if self._busy:
            return

        def go() -> None:
            self.skipped += 1
            self._next(ed)

        if ed.is_dirty():
            ConfirmDialog(ed, t("grid.leave_title"), t("grid.leave_msg"), go, confirm_text=t("grid.leave_confirm"),
                          danger=True)
        else:
            go()

    def _next(self, ed: Any) -> None:
        ed._leaving = True
        if self.index + 1 < len(self.tracks) and self.ctrl.library is self.lib:
            self.index += 1
            self._open()
            return
        self.ctrl.player.stop()
        self.ctrl.message("ok", plural("prep.done_one", "prep.done_many", self.checked)
                          + (" " + t("prep.done_skipped", n=self.skipped) if self.skipped else ""))
        ed.close()

    # ---------------------------------------------------------------- cues sur tous les sons restants
    def ask_cues_for_rest(self, ed: Any) -> None:
        rest = [x.content_id for x in self.tracks[self.index + 1:]]
        ConfirmDialog(ed, t("prep.cues_all"), t("prep.cues_all_msg", n=len(rest)), lambda: cue_all(self.ctrl, rest),
                      confirm_text=t("prep.cues_all_ok"), detail=t("prep.cues_all_detail"))


def cue_all(ctrl: Any, ids: Sequence[int]) -> None:
    """Pose les cues proposés sur ces sons, en tâche de fond ; un son qui a déjà un hot cue n'est pas touché. Tout est
    écrit à la fin, en une fois ; arrêté avant la fin, rien n'est écrit."""
    lib = ctrl.library
    if lib is None or not ids:
        return
    stop = {"asked": False}

    def stop_now() -> None:
        stop["asked"] = True
        ctrl.tasks.mark_stopping("prep_cues")

    task = ctrl.tasks.start("prep_cues", "task.prep_cues", total=len(ids), icon="grid", can_stop=True, stop=stop_now)

    def halted() -> bool:
        return stop["asked"] or ctrl.library is not lib

    def read() -> List[Any]:                                 # base et fichiers d'analyse : dans la file de la base
        jobs = []
        for cid in ids:
            if halted():
                return []
            try:
                if not any(c.slot for c in lib.track_cues(cid)):
                    jobs.append((cid, str(lib.absolute_path(lib.get_track(cid))), list(lib.beat_grid(cid).beats)))
            except Exception as exc:  # noqa: BLE001 - un son illisible n'arrête pas les autres
                log.info("Cues not suggested for %s: %s", cid, exc)
        return jobs

    def listen(jobs: List[Any]) -> None:
        def work() -> Dict[int, List[Any]]:
            from ..analysis.cues import suggest_cues
            from ..analysis.sections import propose_for_file

            found: Dict[int, List[Any]] = {}
            for i, (cid, path, beats) in enumerate(jobs):
                if halted():
                    return {}
                try:
                    positions, _clear = propose_for_file(path, beats, ctrl.settings.ffmpeg_location or None)
                    new = suggest_cues(beats, [], positions=positions)
                    if new:
                        found[cid] = new
                except Exception as exc:  # noqa: BLE001
                    log.info("Cues not suggested for %s: %s", cid, exc)
                task.progress(i + 1, len(jobs))
            return {} if halted() else found

        ctrl.dispatcher.submit(work, write, failed, pool="tools")

    def write(found: Dict[int, List[Any]]) -> None:
        task.finish()
        if not found:
            ctrl.message("info", t("prep.cues_none"))
            return
        if ctrl.library is not lib:
            return

        def run(library: Any) -> int:
            n = 0
            with library.batch():
                for cid, new in found.items():
                    now = list(library.track_cues(cid))
                    if any(c.slot for c in now):              # posés entre-temps
                        continue
                    library.save_track_cues(cid, now + new)
                    n += 1
            return n

        ctrl._write(run, lambda n: ctrl.message("ok", plural("prep.cues_done_one", "prep.cues_done_many", int(n))))

    def failed(exc: BaseException) -> None:
        task.fail(str(exc))
        ctrl._on_error(exc)

    ctrl.dispatcher.submit(read, listen, failed, pool=read_pool(lib))


# ------------------------------------------------------------------ choix de départ
class PrepareDialog(BaseDialog):
    """Quelle playlist, quels sons, cues proposés ou non ; le nombre de sons s'affiche avant de commencer."""

    def __init__(self, win: Any, controller: Any, playlist_id: Optional[int] = None,
                 ids: Optional[Sequence[int]] = None, doubtful: bool = False) -> None:
        super().__init__(win, t("prep.title"), 480)
        self.win, self.ctrl, self.lib = win, controller, controller.library
        self.ids = [int(i) for i in ids] if ids is not None else None
        self._token = 0
        self.tracks: List[Any] = []
        self.heading(t("prep.title"), t("prep.sub"))
        self.scope = QComboBox()
        self.scope.setObjectName("prep_scope")
        if self.ids is None:
            self.scope.addItem(t("prep.whole_library"), None)
            self.body.addWidget(label(t("prep.scope"), "dim"))
            self.body.addWidget(self.scope)
        else:
            self.scope.hide()
        self.body.addWidget(label(t("prep.which"), "dim"))
        self.kind = QComboBox()
        self.kind.addItems([t("prep.kind_all"), t("prep.kind_doubtful")])
        self.kind.setCurrentIndex(1 if doubtful else 0)
        self.body.addWidget(self.kind)
        self.cues_box = QCheckBox(t("prep.cues"))
        self.cues_box.setToolTip(t("prep.cues_tip"))
        self.cues_box.setChecked(bool(controller.settings.prep_cues))
        self.body.addWidget(self.cues_box)
        self.count = metric(label(t("prep.counting"), "dim", wrap=True))
        self.body.addWidget(self.count)
        self.ok_btn = self.footer(t("prep.start"), self.start)
        self.ok_btn.setEnabled(False)
        self.kind.currentIndexChanged.connect(lambda _i: self.refresh())
        self.show_dialog()
        if self.ids is None:
            controller.dispatcher.submit(self.lib.list_playlists, lambda ps: self._playlists(ps, playlist_id),
                                         controller._on_error, pool=read_pool(self.lib))
        else:
            self.refresh()

    def _playlists(self, playlists: Sequence[Any], current: Optional[int]) -> None:
        if not self.winfo_exists():
            return
        by_id = {p.playlist_id: p for p in playlists}

        def path(p: Any) -> str:
            names, seen = [p.name], {p.playlist_id}
            while p.parent_id in by_id and p.parent_id not in seen:
                p = by_id[p.parent_id]
                seen.add(p.playlist_id)
                names.append(p.name)
            return " / ".join(reversed(names))

        for name, p in sorted(((path(p), p) for p in playlists if not p.is_folder), key=lambda x: x[0].casefold()):
            self.scope.addItem(f"{name}  ({p.track_count})", p.playlist_id)
        at = self.scope.findData(current) if current is not None else 0
        self.scope.setCurrentIndex(max(0, at))
        self.scope.currentIndexChanged.connect(lambda _i: self.refresh())
        self.refresh()

    def refresh(self) -> None:
        self._token += 1
        token, lib, pid, ids = self._token, self.lib, self.scope.currentData(), self.ids
        doubtful = self.kind.currentIndex() == 1
        self.ok_btn.setEnabled(False)
        self.count.setText(t("prep.counting"))

        def work() -> Any:
            from ..db import grid_marks

            if pid is not None:
                tracks = lib.get_playlist_tracks(pid)
            else:
                tracks = lib.list_tracks()
                if ids is not None:
                    by_id = {x.content_id: x for x in tracks}
                    tracks = [by_id[i] for i in ids if i in by_id]
                else:                                        # toute la bibliothèque : les derniers ajoutés d'abord
                    tracks = sorted(tracks, key=lambda x: (str(x.date_added or ""), x.content_id), reverse=True)
            seen: set = set()                                # un son deux fois dans la playlist : une seule fois ici
            tracks = [x for x in tracks if not (x.content_id in seen or seen.add(x.content_id))]
            todo = to_prepare(tracks, grid_marks.load(lib.backup_dir), doubtful)
            return todo, sum(1 for x in tracks if not x.is_analysed)

        def ok(result: Any) -> None:
            if token != self._token or not self.winfo_exists():
                return
            self.tracks, raw = result
            parts = [plural("prep.n_one", "prep.n_many", len(self.tracks)) if self.tracks else t("prep.none")]
            if raw:
                parts.append(plural("prep.raw_one", "prep.raw_many", raw))
            self.count.setText(" ".join(parts))
            self.ok_btn.setEnabled(bool(self.tracks))

        self.ctrl.dispatcher.submit(work, ok, self.ctrl._on_error, pool=read_pool(self.lib))

    def start(self) -> None:
        if not self.tracks or self.ctrl.library is not self.lib:
            self.close()
            return
        name = self.scope.currentText().rsplit("  (", 1)[0] if self.ids is None else ""
        s = self.ctrl.settings
        s.prep_cues = self.cues_box.isChecked()
        self.ctrl.save_settings_quiet()
        run = self.win.prep_run = PrepRun(self.win, self.tracks, name, cues=s.prep_cues)
        self.close()
        run.start()

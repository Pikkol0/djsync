"""Onglet « Fichiers introuvables » du Diagnostic (1.3.1, C43).

Liste les sons de la bibliothèque dont le fichier n'existe plus (supprimé, renommé, dossier déplacé,
disque non branché) et propose pour chacun :
* Remplacer par une version identique déjà dans la bibliothèque (elle prend sa place dans les
  playlists ; ses hot cues sont repris si elle n'en a pas) : 1.4.1-rc.2 (B100, B101, C196), une carte
  par version, comme dans Doublons (écouter, remplacer), dans un détail qui défile ;
* Relier au fichier du même nom trouvé ailleurs (dossier déplacé) : même son, rien d'autre ne change ;
* Retélécharger une version propre (comme « Mauvaise qualité ») ;
* Retirer l'entrée de la bibliothèque (et de ses playlists).
Sur l'ordinateur, un son dont le disque n'est pas branché est signalé : rien n'est proposé par défaut.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QListWidget, QListWidgetItem, QRadioButton, QScrollArea, QWidget,
)

from ..core.duplicates import split_display
from ..i18n import plural, t
from ..models import Candidate, format_duration
from . import theme
from .text_density import detail as secondary, metric  # 1.5.0-rc.7 (C353)
from .dialogs import BaseDialog
from .diag_tabs import add_tabs
from .duplicates_dialog import _drop_layout
from .widgets import button, hbox, icon_button, label, panel, vbox

REPLACE, RELINK, DOWNLOAD, REMOVE = 0, 1, 2, 3
ALT = 100


class MissingFilesDialog(BaseDialog):
    as_page = True
    modal = False

    def __init__(self, parent: Any, controller: Any) -> None:
        super().__init__(parent, t("diagtab.missing"), 900, 560)
        self.ctrl = controller
        self.items: List[Any] = []
        self.index = -1
        self._busy = False
        self._choice = QButtonGroup(self)
        self._alts: dict = {}                      # content_id -> [Candidate] (None : recherche en cours)
        self._alt_box: Optional[Any] = None
        add_tabs(self, controller, "missing")

        head = hbox()
        head.addWidget(label(t("missing.title"), "title"))
        head.addStretch(1)
        self.count = metric(label(t("missing.searching"), "dim"))           # 1.5.0-rc.7 (C353)
        head.addWidget(self.count)
        self.body.addLayout(head)

        main = hbox(spacing=theme.px(10))
        self.left_box = QWidget()                    # 1.4.2 (A2-16) : masqué quand il n'y a rien
        left = vbox(self.left_box, spacing=theme.px(4))
        # 1.3.2-rc.3 (C126) : cocher pour retirer en lot (tout, ou tous ceux d'un disque absent)
        self.check_row = hbox(spacing=theme.px(4))
        left.addLayout(self.check_row)
        self.list = QListWidget()
        self.list.setFixedWidth(theme.px(280))
        self.list.currentRowChanged.connect(self._select)
        self.list.itemChanged.connect(lambda _i: self._refresh_actions())
        left.addWidget(self.list, 1)
        main.addWidget(self.left_box)
        self.detail = panel()
        self.detail_lay = vbox(self.detail, margins=theme.px(10), spacing=theme.px(6))
        self.detail_lay.addWidget(label(t("missing.searching_sub"), "faint", wrap=True))
        self.detail_lay.addStretch(1)
        # 1.4.1-rc.2 (B101) : le détail défile (cartes des versions tassées sinon), comme dans Doublons
        self.detail_scroll = QScrollArea()
        self.detail_scroll.setWidgetResizable(True)
        self.detail_scroll.setFrameShape(QFrame.NoFrame)
        self.detail_scroll.setWidget(self.detail)
        main.addWidget(self.detail_scroll, 1)
        self.body.addLayout(main, 1)

        bar = hbox()
        self.remove_all_btn = button(t("missing.remove_all"), self._remove_all, kind="flat", icon="trash")
        self.remove_all_btn.setToolTip(t("missing.remove_all_tip"))
        bar.addWidget(self.remove_all_btn)
        self.remove_checked_btn = button(t("missing.remove_checked", n=0), self._remove_checked, kind="flat",
                                         icon="trash")                                     # C126
        bar.addWidget(self.remove_checked_btn)
        # 1.4.1-rc.2 (C195) : retirer d'un coup les introuvables qui ne sont dans aucune playlist
        self.remove_orphans_btn = button(t("missing.remove_orphans", n=0), self._remove_orphans, kind="flat",
                                         icon="trash")
        self.remove_orphans_btn.setToolTip(t("missing.remove_orphans_tip"))
        bar.addWidget(self.remove_orphans_btn)
        bar.addStretch(1)
        self.skip_btn = button(t("missing.skip"), self._skip, icon="next")
        self.apply_btn = button(t("missing.apply"), self._apply, kind="primary", icon="check")
        bar.addWidget(self.skip_btn)
        bar.addWidget(self.apply_btn)
        self.body.addLayout(bar)
        self._refresh_actions()
        self.show_dialog()
        from .diag_tabs import watch_library

        watch_library(self, controller, "missing")                 # 1.4.2 (B108) : changement de bibliothèque
        if controller.diag_ready("missing"):                  # 1.4.2 (B103) : rien à l'ouverture par défaut
            self.analyse_now()
        else:
            self._idle()

    def _idle(self) -> None:
        from .diag_tabs import idle_panel, show_idle

        self._is_idle = True
        self.count.setText("")
        self._clear_detail()
        self._show_empty(True)
        show_idle(self, idle_panel(self, self.ctrl, "missing", self.analyse_now), [self.detail_scroll])

    def analyse_now(self) -> None:
        """1.4.2 (B103) : « Analyser maintenant » (ou ouverture avec le réglage coché)."""
        from .diag_tabs import show_idle

        self._is_idle = False
        show_idle(self, None, [self.detail_scroll])
        self.ctrl.diag_mark_run("missing")
        self.count.setText(t("missing.searching"))
        self._clear_detail()
        self.detail_lay.addWidget(label(t("missing.searching_sub"), "faint", wrap=True))
        self.detail_lay.addStretch(1)
        self.ctrl.find_missing(self._loaded)

    # ------------------------------------------------------------------ liste
    def _loaded(self, items: List[Any]) -> None:
        if not self.winfo_exists():
            return
        self.items = items
        self._fill_list()
        self._select(0 if items else -1)

    def _show_empty(self, empty: bool) -> None:
        """1.4.2 (A2-16) : sans fichier introuvable, ni liste vide à gauche ni boutons « Retirer… 0 »."""
        self.left_box.setVisible(not empty)
        for b in (self.remove_all_btn, self.remove_checked_btn, self.remove_orphans_btn, self.skip_btn,
                  self.apply_btn):
            b.setVisible(not empty)

    def _fill_list(self) -> None:
        self.list.blockSignals(True)
        self.list.clear()
        n = len(self.items)
        text = plural("missing.count_one", "missing.count_many", n) if n else t("missing.none_short")
        gone: dict = {}                                     # 1.3.2-rc.2 (B40) : regroupés par disque absent
        for it in self.items:
            if it.offline:
                gone[it.volume or "?"] = gone.get(it.volume or "?", 0) + 1
        for vol, k in sorted(gone.items()):
            text += "  ·  " + t("missing.offline_group", n=k, drive=vol)
        self.count.setText(text)
        for it in self.items:
            title, artist = split_display(it.track.title, it.track.artist)
            extra = "  ·  " + t("missing.offline_short", drive=it.volume or "?") if it.offline else ""
            if getattr(it, "versions", None):                 # 1.4.1 (C173) : « Version existante »
                extra += "  ·  " + plural("missing.version_one", "missing.version_many", len(it.versions))
            if not it.playlists:                              # 1.4.1-rc.2 (C195)
                extra += "  ·  " + t("dup.in_no_playlist")
            item = QListWidgetItem(f"{title}\n{artist or '—'}{extra}")
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)          # C126
            item.setCheckState(Qt.Unchecked)
            if it.offline:
                item.setForeground(Qt.gray)
            self.list.addItem(item)
        self.list.blockSignals(False)
        self._fill_check_row(sorted(gone))
        self._show_empty(not self.items)

    def _fill_check_row(self, drives: List[str]) -> None:
        """1.3.2-rc.3 (C126) : « Tout cocher », puis « Cocher ceux de E: » par disque absent."""
        _drop_layout(self.check_row)
        if not self.items:
            return
        self.check_row.addWidget(button(t("missing.check_all"), lambda: self._check(lambda it: True), kind="flat"))
        for vol in drives:
            self.check_row.addWidget(button(t("missing.check_drive", drive=vol),
                                            lambda v=vol: self._check(lambda it: it.offline and (it.volume or "?") == v),
                                            kind="flat"))
        self.check_row.addStretch(1)

    def _check(self, pick: Any) -> None:
        self.list.blockSignals(True)
        for k, it in enumerate(self.items):
            row = self.list.item(k)
            if row is not None and pick(it):
                row.setCheckState(Qt.Checked)
        self.list.blockSignals(False)
        self._refresh_actions()

    def checked(self) -> List[Any]:
        return [it for k, it in enumerate(self.items)
                if self.list.item(k) is not None and self.list.item(k).checkState() == Qt.Checked]

    @property
    def current(self) -> Optional[Any]:
        return self.items[self.index] if 0 <= self.index < len(self.items) else None

    def _clear_detail(self) -> None:
        for b in list(self._choice.buttons()):
            self._choice.removeButton(b)
        while self.detail_lay.count():
            item = self.detail_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()                                    # 1.4.2 (B103) : rien ne reste en dessous
                w.deleteLater()
            elif item.layout() is not None:
                _drop_layout(item.layout())
        self._alt_box = None

    def _select(self, i: int) -> None:
        self.index = i
        if 0 <= i < self.list.count() and self.list.currentRow() != i:
            self.list.blockSignals(True)
            self.list.setCurrentRow(i)
            self.list.blockSignals(False)
        self._clear_detail()
        it = self.current
        if it is None:                       # 1.5.0-rc.5 (C321) : Diagnostic propre, coche dessinée selon le style
            from .empty_state import EmptyState

            self.clean_state = EmptyState()
            self.clean_state.set("check", t("empty.diag_clean_title"), t("missing.none_sub"))
            self.detail_lay.addSpacing(theme.px(24))
            self.detail_lay.addWidget(self.clean_state)
            self.detail_lay.addStretch(1)
            self._refresh_actions()
            return
        x = it.track
        title, artist = split_display(x.title, x.artist)
        self.detail_lay.addWidget(label(title, "h2"))
        self.detail_lay.addWidget(label(f"{artist or '—'}  ·  {format_duration(x.duration_seconds)}"
                                        + (f"  ·  {x.bpm:.0f} BPM" if x.bpm else ""), "dim"))
        path = secondary(label(t("missing.expected", path=it.path), "faint", wrap=True))   # C353
        path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.detail_lay.addWidget(path)
        where = label(t("dup.in_playlists", names=", ".join(it.playlists)) if it.playlists
                      else t("dup.in_no_playlist"), "dim" if it.playlists else "warn", wrap=True)
        self.detail_lay.addWidget(secondary(where) if it.playlists else where)    # C353 : « dans aucune » reste                  # 1.4.1-rc.2 (C195) : mis en valeur
        if it.offline:
            self.detail_lay.addWidget(label(t("missing.offline", drive=it.volume or "?"), "warn", wrap=True))
        self._show_versions(it)
        self.detail_lay.addSpacing(theme.px(6))
        self.detail_lay.addWidget(label(t("missing.what"), "dim"))
        default = None                # 1.4.1-rc.2 (B100) : « Remplacer » passe par les cartes des versions
        if it.found is not None:
            r = self._radio(t("missing.relink", path=str(it.found)), RELINK * 1000)
            r.setToolTip(t("missing.relink_tip"))
            if it.sure:                                          # 1.5.1 (B169) : même nom seulement : à vérifier d'abord
                default = default or r
            else:
                r.setToolTip(t("missing.relink_unsure_tip"))
        dl = self._radio(t("missing.download"), DOWNLOAD * 1000)
        dl.toggled.connect(lambda on: on and self._search_alternatives())
        rm = self._radio(t("missing.remove"), REMOVE * 1000)
        rm.setToolTip(t("missing.remove_tip"))
        self._alt_box = vbox(spacing=theme.px(4))
        self.detail_lay.addLayout(self._alt_box)
        if default is not None and not it.offline:
            default.setChecked(True)
        self.detail_lay.addStretch(1)
        self.detail_scroll.verticalScrollBar().setValue(0)
        self._refresh_actions()

    def _radio(self, text: str, cid: int) -> QRadioButton:
        r = QRadioButton(text)
        self._choice.addButton(r, cid)
        r.toggled.connect(lambda _on: self._refresh_actions())
        self.detail_lay.addWidget(r)
        return r

    # ------------------------------------------------------------ retéléchargement
    def _search_alternatives(self) -> None:
        it = self.current
        if it is None or self._alt_box is None:
            return
        cid = it.track.content_id
        if cid in self._alts:
            self._show_alts(cid)
            return
        self._alts[cid] = None
        self._show_alts(cid)

        def done(found: List[Candidate]) -> None:
            self._alts[cid] = found
            if self.winfo_exists() and self.current is it:
                self._show_alts(cid)

        self.ctrl.find_alternatives(it.track, done)

    def _show_alts(self, cid: int) -> None:
        box = self._alt_box
        if box is None:
            return
        while box.count():
            w = box.takeAt(0).widget()
            if w is not None:
                for r in [w, *w.findChildren(QRadioButton)]:
                    if isinstance(r, QRadioButton):
                        self._alt_group().removeButton(r)
                w.deleteLater()
        found = self._alts.get(cid)
        if found is None:
            box.addWidget(label(t("diag.alt_searching"), "faint"))
            return
        if not found:
            box.addWidget(label(t("diag.alt_none"), "faint", wrap=True))
            return
        group = self._alt_group()
        for k, c in enumerate(found):
            from . import levels

            exp, _lvl = levels.expected_download(c.track.source, getattr(self.ctrl.settings, "download_quality", "") or "original")
            r = QRadioButton(f"   {c.track.title} — {c.track.artist}  ·  {format_duration(c.track.duration_seconds)}"
                             f"  ·  {exp}")                                  # C42 : qualité attendue
            r.setToolTip(levels.expected_tip(getattr(self.ctrl.settings, "download_quality", "") or "original"))
            group.addButton(r, ALT + k)
            r.toggled.connect(lambda _on: self._refresh_actions())
            line = QFrame()                                   # 1.4.1-rc.2 (C196) : écouter avant de choisir
            row = hbox(line, spacing=theme.px(4))
            row.addWidget(r, 1)
            row.addWidget(icon_button("play", lambda tr=c.track: self.ctrl.preview(tr), t("action.listen")))
            box.addWidget(line)
            if k == 0:
                r.setChecked(True)
        self._refresh_actions()

    def _alt_group(self) -> QButtonGroup:
        if not hasattr(self, "_alts_group"):
            self._alts_group = QButtonGroup(self)
        return self._alts_group

    # ------------------------------------------------------------------ actions
    def _choice_id(self) -> int:
        return self._choice.checkedId()

    def _refresh_actions(self) -> None:
        it = self.current
        cid = self._choice_id()
        ok = it is not None and not self._busy and cid >= 0
        if ok and cid // 1000 == DOWNLOAD:
            found = self._alts.get(it.track.content_id)
            ok = bool(found) and self._alt_group().checkedId() >= ALT
        self.apply_btn.setEnabled(bool(ok))
        self.skip_btn.setEnabled(it is not None and not self._busy)
        self.remove_all_btn.setEnabled(not self._busy and any(not i.offline for i in self.items))
        n = len(self.checked()) if hasattr(self, "remove_checked_btn") else 0
        if hasattr(self, "remove_checked_btn"):                              # C126
            self.remove_checked_btn.setText(t("missing.remove_checked", n=n))
            self.remove_checked_btn.setEnabled(not self._busy and n > 0)
        if hasattr(self, "remove_orphans_btn"):                              # 1.4.1-rc.2 (C195)
            k = len(self.orphans())
            self.remove_orphans_btn.setText(t("missing.remove_orphans", n=k))
            self.remove_orphans_btn.setEnabled(not self._busy and k > 0)

    def orphans(self) -> List[Any]:
        """Introuvables dans aucune playlist, hors disque absent (rebrancher le disque les retrouverait)."""
        return [i for i in self.items if not i.playlists and not i.offline]

    def _skip(self) -> None:
        if self.current is None:
            return
        self._select(min(self.index + 1, len(self.items) - 1) if self.index + 1 < len(self.items) else self.index)

    def _done_current(self) -> None:
        if not self.winfo_exists():
            return
        self._busy = False
        if 0 <= self.index < len(self.items):
            del self.items[self.index]
        self.ctrl.set_diag_count("missing", len(self.items))
        self._fill_list()
        self._select(min(self.index, len(self.items) - 1))

    def _failed(self, exc: Any) -> None:
        self._busy = False
        self.ctrl._on_error(exc)
        if self.winfo_exists():
            self._refresh_actions()

    def _apply(self) -> None:
        it = self.current
        cid = self._choice_id()
        if it is None or cid < 0 or self._busy:
            return
        kind, k = divmod(cid, 1000)
        x = it.track
        if kind == DOWNLOAD:
            found = self._alts.get(x.content_id) or []
            j = self._alt_group().checkedId() - ALT
            if not 0 <= j < len(found):
                return
            if self.ctrl.replace_with_download(found[j].track, [x]) is not None:
                self.ctrl.message("info", t("missing.download_queued", title=found[j].track.title))
                self._done_current()
            return
        self._busy = True
        self._refresh_actions()
        done = lambda _r=None: self._done_current()      # noqa: E731
        if kind == REPLACE:
            self.ctrl.replace_missing(x.content_id, it.candidates[k].content_id, done, self._failed)
        elif kind == RELINK and it.found is not None:
            self.ctrl.relink_missing(x.content_id, Path(it.found), done, self._failed)
        elif kind == REMOVE:
            self.ctrl.remove_missing([x.content_id], done, self._failed)
        else:
            self._busy = False

    def _remove_checked(self) -> None:
        """1.3.2-rc.3 (C126) : retirer en une fois les sons cochés, y compris ceux d'un disque absent
        (avec un avertissement : rebrancher le disque ne les fera pas revenir)."""
        from .dialogs import ConfirmDialog

        picked = self.checked()
        if not picked or self._busy:
            return
        ids = [i.track.content_id for i in picked]
        offline: dict = {}
        for i in picked:
            if i.offline:
                offline[i.volume or "?"] = offline.get(i.volume or "?", 0) + 1
        detail = t("missing.remove_all_detail")
        if offline:
            drives = ", ".join(t("missing.offline_group", n=k, drive=v) for v, k in sorted(offline.items()))
            detail = t("missing.remove_offline_detail", drives=drives) + "\n" + detail

        def go() -> None:
            self._busy = True
            self._refresh_actions()
            gone = set(ids)

            def done(_r: Any = None) -> None:
                if not self.winfo_exists():
                    return
                self._busy = False
                self.items = [i for i in self.items if i.track.content_id not in gone]
                self.ctrl.set_diag_count("missing", len(self.items))
                self._fill_list()
                self._select(0 if self.items else -1)

            self.ctrl.remove_missing(ids, done, self._failed)

        ConfirmDialog(self, t("missing.remove_checked", n=len(ids)),
                      plural("missing.remove_all_one", "missing.remove_all_many", len(ids)),
                      go, confirm_text=t("action.delete"), danger=True, detail=detail)

    def _remove_orphans(self) -> None:
        """1.4.1-rc.2 (C195) : retirer d'un coup les introuvables qui ne sont dans aucune playlist."""
        from .dialogs import ConfirmDialog

        ids = [i.track.content_id for i in self.orphans()]
        if not ids or self._busy:
            return

        def go() -> None:
            self._busy = True
            self._refresh_actions()
            gone = set(ids)

            def done(_r: Any = None) -> None:
                if not self.winfo_exists():
                    return
                self._busy = False
                self.items = [i for i in self.items if i.track.content_id not in gone]
                self.ctrl.set_diag_count("missing", len(self.items))
                self._fill_list()
                self._select(0 if self.items else -1)

            self.ctrl.remove_missing(ids, done, self._failed)

        self.orphans_dialog = ConfirmDialog(
            self, t("missing.remove_orphans", n=len(ids)),
            plural("missing.remove_orphans_one", "missing.remove_orphans_many", len(ids)),
            go, confirm_text=t("action.delete"), danger=True, detail=t("missing.remove_all_detail"))

    def _remove_all(self) -> None:
        from .dialogs import ConfirmDialog

        ids = [i.track.content_id for i in self.items if not i.offline]
        if not ids:
            return

        def go() -> None:
            self._busy = True
            self._refresh_actions()

            def done(_r: Any = None) -> None:
                if not self.winfo_exists():
                    return
                self._busy = False
                self.items = [i for i in self.items if i.offline]
                self.ctrl.set_diag_count("missing", len(self.items))
                self._fill_list()
                self._select(0 if self.items else -1)

            self.ctrl.remove_missing(ids, done, self._failed)

        detail = t("missing.remove_all_detail")
        with_version = [i for i in self.items if not i.offline and getattr(i, "versions", None)]
        if with_version:                                   # 1.4.1 (C173) : ces lignes ont une version existante
            names = ", ".join(split_display(i.track.title, i.track.artist)[0] for i in with_version[:5])
            more = len(with_version) - 5
            detail = t("missing.remove_all_versions", n=len(with_version), names=names + ("…" if more > 0 else "")) \
                + "\n" + detail
        ConfirmDialog(self, t("missing.remove_all"), plural("missing.remove_all_one", "missing.remove_all_many", len(ids)),
                      go, confirm_text=t("missing.remove_all"), danger=True, detail=detail)

    # ------------------------------------------------------------------ 1.4.1 (C173) : version existante
    def _show_versions(self, it: Any) -> None:
        """Versions présentes du même son : titre, artiste, format, durée, playlists ; « Fusionner avec
        celle-ci » (toujours avec confirmation, jamais en lot ni automatiquement)."""
        versions = list(getattr(it, "versions", None) or [])
        if not versions:
            return
        self.detail_lay.addSpacing(theme.px(4))
        self.detail_lay.addWidget(label(plural("missing.version_one", "missing.version_many", len(versions)), "accent"))
        self._version_rows = {}
        for v in versions:
            box = panel(role="banner")                        # 1.4.1-rc.2 (B101) : carte comme dans Doublons
            lay = hbox(box, margins=theme.px(8), spacing=theme.px(6))
            text = vbox(spacing=theme.px(2))
            vt, va = split_display(v.title, v.artist)
            fmt = Path(v.path or "").suffix.lstrip(".").upper() or "?"
            text.addWidget(label(f"{vt} — {va or '—'}", wrap=True))
            text.addWidget(label(f"{fmt}  ·  {format_duration(v.duration_seconds)}"
                                 + (f"  ·  {v.bpm:.0f} BPM" if getattr(v, "bpm", 0) else ""), "dim"))
            pls = label(t("missing.version_playlists_loading"), "faint", wrap=True)
            text.addWidget(pls)
            lay.addLayout(text, 1)
            play = button(t("action.listen"), lambda x=v: self.ctrl.play_queue([x], 0), kind="flat", icon="play")
            play.setEnabled(not self.ctrl.file_missing(v))       # 1.4.1-rc.2 (C196)
            lay.addWidget(play, 0, Qt.AlignVCenter)
            merge = button(t("missing.merge_with"), lambda x=v: self.merge_with(x), icon="duplicates")
            merge.setToolTip(t("missing.replace_tip"))
            lay.addWidget(merge, 0, Qt.AlignVCenter)
            self.detail_lay.addWidget(box)
            self._version_rows[v.content_id] = pls

        def show(found: dict) -> None:
            if not self.winfo_exists():
                return
            for cid, names in found.items():
                w = self._version_rows.get(cid)
                if w is not None:
                    w.setText(t("dup.in_playlists", names=", ".join(names)) if names else t("dup.in_no_playlist"))

        self.ctrl.track_playlists([v.content_id for v in versions], show)

    def merge_with(self, version: Any) -> None:
        """Fusion de l'entrée introuvable avec une version présente, par la fusion de Doublons (inchangée) :
        playlists reportées, hot cues reportés si la version gardée n'en a pas ; confirmation qui nomme les deux."""
        from .dialogs import ConfirmDialog

        it = self.current
        if it is None or self._busy:
            return
        mt, ma = split_display(it.track.title, it.track.artist)
        vt, va = split_display(version.title, version.artist)

        def go() -> None:
            self._busy = True
            self._refresh_actions()
            self.ctrl.replace_missing(it.track.content_id, version.content_id, lambda _r=None: self._done_current(),
                                      self._failed)

        self.merge_dialog = ConfirmDialog(
            self, t("missing.merge_title"),
            t("missing.merge_message", missing=f"{mt} — {ma or '—'}", kept=f"{vt} — {va or '—'}"),
            go, confirm_text=t("missing.merge_with"), detail=t("missing.merge_detail"))
        self._merge_preview(self.merge_dialog, it.track, version)

    def _merge_preview(self, dlg: Any, missing: Any, version: Any) -> None:
        """1.4.3 (C199) : aperçu « style GitHub » dans la confirmation (playlists et cues, gardé / ajouté /
        retiré), rempli dès que les playlists et les cues des deux versions sont lus."""
        from PySide6.QtCore import Qt

        from ..core import merge_preview

        box = label(t("merge.loading"), "dim", wrap=True)
        box.setTextFormat(Qt.RichText)
        box.setObjectName("merge_preview")
        try:
            dlg.body.insertWidget(max(0, dlg.body.count() - 1), box)
        except (AttributeError, RuntimeError):
            return
        dlg.merge_preview = box
        got: dict = {}

        def fill() -> None:
            if "pl" not in got or "cues" not in got:
                return
            lines = merge_preview.build(version, [missing], got["pl"], got["cues"], cues_from=missing.content_id,
                                        files_deleted=False, cues_if_none=True)
            try:
                box.setText(merge_preview.to_html(lines, theme.GOOD, theme.ERR, theme.DIM, theme.TEXT))
            except RuntimeError:                   # fenêtre fermée entre-temps
                return

        def pl(found: dict) -> None:
            got["pl"] = dict(found)
            fill()

        def cues(found: dict) -> None:
            got["cues"] = dict(found)
            fill()

        self.ctrl.track_playlists([missing.content_id, version.content_id], pl)
        self.ctrl.load_group_cues([missing, version], cues)

"""1.5.0-rc.7 (C347) : Diagnostic ▸ « Vérifier la bibliothèque » : un bouton lance les trois vérifications
(fichiers introuvables, doublons, qualité), un seul résultat, une ligne par problème ; « Voir » ouvre l'outil.

Même page pour une clé et pour la bibliothèque de l'ordinateur : la bibliothèque vérifiée se choisit en haut.
Rien n'est modifié ici, et rien n'est calculé à l'ouverture (sauf réglage « Vérifier à l'ouverture »).
"""
from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QProgressBar, QWidget

from ..i18n import date_text, plural, t
from . import theme
from .dialogs import BaseDialog
from .widgets import button, hbox, icon_label, label, panel, vbox
from .text_density import help_text, metric  # 1.5.0-rc.7 (C352)

log = logging.getLogger(__name__)

STEPS = ("missing", "dup", "quality")
ICONS = {"missing": "warn", "dup": "duplicates", "quality": "wave"}


class LibraryCheck:
    """Les trois vérifications l'une après l'autre, sur la bibliothèque ouverte au départ ; les nombres vont dans
    `diag_counts` (Accueil, volet, onglets) et sont retenus avec leur date, comme ceux de chaque outil."""

    def __init__(self, ctrl: Any, on_step: Callable[[str, int, int], None], on_done: Callable[[bool], None]) -> None:
        self.ctrl, self.on_step, self.on_done = ctrl, on_step, on_done
        self.lib: Any = None
        self.running = False

    def start(self) -> None:
        if self.running or self.ctrl.library is None:
            return
        self.running, self.lib = True, self.ctrl.library
        self.on_step("missing", 0, 0)
        self.ctrl.find_missing(self._missing)

    def _same(self) -> bool:
        """Faux si la bibliothèque a changé entre-temps : la vérification s'arrête là."""
        if self.running and self.ctrl.library is self.lib:
            return True
        self.stop()
        return False

    def stop(self) -> None:
        if self.running:
            self.running = False
            self.on_done(False)

    def _missing(self, _items: List[Any]) -> None:                 # compté par find_missing
        if not self._same():
            return
        self.ctrl.diag_mark_run("missing")
        self.on_step("dup", 0, 0)
        self.ctrl.find_duplicates(self._dups, err=lambda _e: self.stop())

    def _dups(self, groups: List[Any]) -> None:
        if not self._same():
            return
        self.ctrl.set_diag_count("dup", len(groups))
        self.ctrl.diag_mark_run("dup")
        self.on_step("quality", 0, 0)
        self.ctrl.quality_scan(self._quality, lambda i, n: self.running and self.on_step("quality", i, n))

    def _quality(self, rows: List[Any]) -> None:
        if not self._same():
            return
        ignored = set(self.ctrl.settings.diag_ignored)
        from .quality_page import ignore_key

        keep = [w for w in rows if ignore_key(w.track) not in ignored]
        under = int(self.ctrl.settings.improve_threshold or 256)
        self.ctrl.set_diag_count("quality", sum(1 for w in keep if w.flags(under)))
        self.ctrl.diag_mark_run("quality")
        self.running = False
        self.on_done(True)


class LibraryPicker(QComboBox):
    """Bibliothèque vérifiée : celles qui sont branchées ou trouvées sur l'ordinateur ; en choisir une l'ouvre."""

    def __init__(self, ctrl: Any) -> None:
        super().__init__()
        self.ctrl = ctrl
        self._libs: List[Any] = []
        self.refresh()
        self.activated.connect(self._picked)

    def refresh(self, *_a: Any) -> None:
        from .library_switch import library_key, library_name

        libs = list(getattr(self.ctrl, "drives", []) or [])
        local = getattr(self.ctrl, "local", None)
        if local is not None:
            libs.append(local)
        active = getattr(self.ctrl, "drive", None)
        if active is not None and library_key(active) not in [library_key(d) for d in libs]:
            libs.insert(0, active)
        self._libs = libs
        self.blockSignals(True)
        self.clear()
        for d in libs:
            name = library_name(d)
            self.addItem(name if getattr(d, "is_local", False) else f"{name} ({t('home.kind_usb')})")
        if active is not None:
            self.setCurrentIndex([library_key(d) for d in libs].index(library_key(active)))
        self.blockSignals(False)

    def _picked(self, i: int) -> None:
        from .library_switch import library_key

        active = getattr(self.ctrl, "drive", None)
        if 0 <= i < len(self._libs) and (active is None or library_key(self._libs[i]) != library_key(active)):
            self.ctrl.connect(self._libs[i])


class CheckPage(BaseDialog):
    as_page = True
    modal = False
    back_keeps_page = True

    def __init__(self, parent: Any, controller: Any) -> None:
        super().__init__(parent, t("diagtab.check"), 900, 560)
        from .diag_tabs import add_tabs

        self.ctrl = controller
        self.check = LibraryCheck(controller, self._step, self._done)
        add_tabs(self, controller, "check")
        head = hbox(spacing=theme.px(8))
        head.addWidget(label(t("diagtab.check"), "title"))
        head.addStretch(1)
        head.addWidget(label(t("check.library"), "dim"))
        self.picker = LibraryPicker(controller)
        head.addWidget(self.picker)
        self.again_btn = button(t("check.again"), self.start, icon="refresh")
        head.addWidget(self.again_btn)
        self.body.addLayout(head)
        self.sub = metric(label("", "dim", wrap=True))
        self.body.addWidget(self.sub)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(theme.px(4))
        self.bar.hide()
        self.body.addWidget(self.bar)

        # avant la première vérification : un seul bouton
        self.first = panel()
        fv = vbox(self.first, margins=theme.px(28), spacing=theme.px(10))
        fv.addWidget(icon_label("diagnostic", 36, theme.ACCENT), 0, Qt.AlignHCenter)
        self.first_title = label("", "h2")
        fv.addWidget(self.first_title, 0, Qt.AlignHCenter)
        fv.addWidget(help_text(label(t("check.intro"), "dim")), 0, Qt.AlignHCenter)
        self.start_btn = button(t("check.start"), self.start, kind="primary", icon="check")
        self.start_btn.setObjectName("check_start")
        fv.addWidget(self.start_btn, 0, Qt.AlignHCenter)
        self.body.addWidget(self.first)

        self.results = QWidget()
        rv = vbox(self.results, spacing=theme.px(10))
        self.rows: Dict[str, Dict[str, Any]] = {}
        for key in STEPS:
            rv.addWidget(self._row(key))
        self.body.addWidget(self.results)
        self.body.addStretch(1)
        controller.on("diag_counts", self.refresh)
        controller.on("drive", self._library_changed)
        controller.on("drives", self.picker.refresh)
        self.refresh()
        self.show_dialog()
        if controller.diag_auto():
            self.start()

    def _row(self, key: str) -> QWidget:
        box = panel()
        lay = hbox(box, margins=theme.px(14), spacing=theme.px(14))
        lay.addWidget(icon_label(ICONS[key], 24, theme.ACCENT))
        num = label("", "title")
        num.setMinimumWidth(theme.px(52))
        num.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        lay.addWidget(num)
        text = vbox(spacing=theme.px(1))
        text.addWidget(label(t(f"check.{key}"), "h2"))
        text.addWidget(help_text(label(t(f"check.{key}_sub"), "dim", wrap=True)))
        lay.addLayout(text, 1)
        see = button(t("check.see"), lambda: self.window().open_diagnostic(key), icon="go")
        see.setObjectName(f"check_see_{key}")
        lay.addWidget(see)
        self.rows[key] = {"box": box, "num": num, "see": see}
        return box

    # ------------------------------------------------------------------ état
    def counts(self) -> Dict[str, Optional[int]]:
        counts = self.ctrl.diag_counts
        return {k: counts.get(k) for k in STEPS}

    def refresh(self, *_a: Any) -> None:
        try:
            if not self.winfo_exists():
                return
        except RuntimeError:
            return
        counts = self.counts()
        running = self.check.running
        # une partie déjà comptée (ancienne vérification d'un seul outil) suffit à montrer le résultat
        known = running or any(v is not None for v in counts.values())
        self.first.setVisible(not known)
        self.results.setVisible(known)
        self.again_btn.setVisible(known)
        self.again_btn.setEnabled(not running)
        for key, w in self.rows.items():
            n = counts[key]
            w["num"].setText("…" if n is None and running else "—" if n is None else str(n))
            w["see"].setText(t("check.nothing") if n == 0 else t("check.see"))
            w["see"].setEnabled(n != 0)
        if running:
            return
        dates = [last[1] for last in (self.ctrl.diag_last(k) for k in STEPS) if last is not None]
        if known and dates:
            self.sub.setText(t("check.done_on", date=date_text(min(dates))))
        self.sub.setVisible(known)
        total = self._library_size()
        self.first_title.setText(plural("check.todo_one", "check.todo_many", total) if total else t("diag.idle_never"))

    def _library_size(self) -> int:
        tracks = getattr(getattr(self.window(), "views", {}).get("library"), "all_tracks", None)
        return len(tracks or [])

    def _library_changed(self, *_a: Any) -> None:
        self.check.stop()
        self.picker.refresh()
        self.refresh()

    # ------------------------------------------------------------------ vérification
    def start(self) -> None:
        self.check.start()
        self.refresh()

    def _step(self, step: str, i: int, n: int) -> None:
        if not self.winfo_exists():
            return
        self.sub.show()
        self.sub.setText(t("check.step", i=STEPS.index(step) + 1, n=len(STEPS), what=t(f"check.{step}")))
        self.bar.show()
        self.bar.setRange(0, 300)
        self.bar.setValue(STEPS.index(step) * 100 + (int(i * 100 / n) if n else 0))

    def _done(self, _complete: bool) -> None:
        if self.winfo_exists():
            self.bar.hide()
            self.refresh()

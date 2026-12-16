"""Aide (F1 ou bouton « Aide ») : premiers pas et raccourcis clavier.

1.4.2 (A2-7) : l'onglet « Guide rapide » (interface d'avant la 1.4.1) est retiré : les Premiers pas et la visite
guidée le remplacent."""
from __future__ import annotations

from typing import Any, List, Tuple

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QScrollArea, QTabWidget, QWidget

from .. import full_version
from ..i18n import t
from . import theme
from .dialogs import BaseDialog
from .widgets import label, vbox

SHORTCUTS: List[Tuple[str, str]] = [
    ("Ctrl + K", "help.sc_omnibar"),
    ("Ctrl + 1 … 9", "help.sc_tabs"),
    ("Ctrl + F", "help.sc_filter"),
    ("Space", "help.sc_play"),
    ("Ctrl + →", "help.sc_next"),
    ("Ctrl + ←", "help.sc_previous"),
    ("Enter", "help.sc_enter"),
    ("Delete", "help.sc_delete"),
    ("Ctrl + A", "help.sc_select_all"),
    ("Ctrl + ,", "help.sc_settings"),
    ("F1", "help.sc_help"),
]
# 1.4.3 (A2-23) : raccourcis des pages Grille et cues, et Uniformiser
GRID_SHORTCUTS: List[Tuple[str, str]] = [
    ("1 … 8", "help.sc_grid_pads"),
    ("0", "help.sc_grid_exit_loop"),
    ("← / →", "help.sc_grid_shift"),
    ("Esc", "help.sc_grid_close"),
]
UNI_SHORTCUTS: List[Tuple[str, str]] = [
    ("Enter", "help.sc_uni_validate"),
    ("I", "help.sc_uni_ignore"),
    ("F", "help.sc_uni_search"),
    ("Space", "help.sc_uni_listen"),
    ("↑ / ↓", "help.sc_uni_move"),
    ("Ctrl + Z", "help.sc_uni_undo"),
]
# 1.4.2 (A2-6) : noms des touches traduits (« Entrée », « Suppr »)
KEY_NAMES = {"Space": "help.key_space", "Enter": "help.key_enter", "Delete": "help.key_delete", "Esc": "help.key_esc"}


IDEAS_URL = "https://github.com/Pikkol0/djsync/discussions/categories/ideas"


def _open_support() -> None:
    """1.5.0-rc.7 (C270) : page GitHub Sponsors."""
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices

    from ..credits import SPONSOR_URL

    QDesktopServices.openUrl(QUrl(SPONSOR_URL))


def _open_ideas() -> None:
    """1.4.5 (C250) : « Proposer une idée » : GitHub Discussions, catégorie Idées (votes)."""
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices

    QDesktopServices.openUrl(QUrl(IDEAS_URL))


def _scroll(inner: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(inner)
    return area


class HelpDialog(BaseDialog):
    modal = False

    def __init__(self, parent: Any, start: bool = False) -> None:
        super().__init__(parent, t("help.title"), 720, 680)
        self.heading(t("help.title"), f"DJSync {full_version()}")
        tabs = QTabWidget()
        self.tabs = tabs

        first = QWidget()                                   # 1.3.2 (C68) : premiers pas
        lay = vbox(first, margins=theme.px(8), spacing=theme.px(4))
        lay.addWidget(label(t("start.intro"), "dim", wrap=True))
        from .widgets import button

        # 1.4.2 (C178) : la visite guidée, relancée d'ici à tout moment
        self.tour_btn = button(t("tour.from_help"), self._tour, icon="go", kind="primary")
        lay.addWidget(self.tour_btn, 0, Qt.AlignLeft)
        for k in range(1, 7):
            title = label(t(f"start.s{k}_title"))
            title.setStyleSheet("font-weight:600;")
            lay.addSpacing(theme.px(6))
            lay.addWidget(title)
            lay.addWidget(label(t(f"start.s{k}"), "dim", wrap=True))
        # 1.4.5 (C250) : idées des utilisateurs (GitHub Discussions, votes) ; (C243) : signal d'usage, dit clairement
        for key in ("help.ideas", "help.usage", "help.support"):
            title = label(t(key + "_title"))
            title.setStyleSheet("font-weight:600;")
            lay.addSpacing(theme.px(10))
            lay.addWidget(title)
            lay.addWidget(label(t(key), "dim", wrap=True))
            if key == "help.ideas":
                self.ideas_btn = button(t("help.ideas_button"), _open_ideas, icon="go", kind="flat")
                lay.addWidget(self.ideas_btn, 0, Qt.AlignLeft)
            elif key == "help.support":                      # 1.5.0-rc.7 (C270)
                self.support_btn = button(t("about.support"), _open_support, icon="go", kind="flat")
                lay.addWidget(self.support_btn, 0, Qt.AlignLeft)
        lay.addStretch(1)                                   # 1.3.2-rc.2 (C68) : FAQ retirée
        tabs.addTab(_scroll(first), t("start.tab"))

        sc = QWidget()
        grid = QGridLayout(sc)
        grid.setHorizontalSpacing(theme.px(16))
        i = 0
        for title, items in ((None, SHORTCUTS), ("help.sc_grid_section", GRID_SHORTCUTS),
                             ("help.sc_uni_section", UNI_SHORTCUTS)):
            if title:
                head = label(t(title))
                head.setStyleSheet("font-weight: 600;")
                grid.addWidget(head, i, 0, 1, 2)
                i += 1
            for keys, key in items:
                k = label(t(KEY_NAMES[keys]) if keys in KEY_NAMES else keys, "accent")
                k.setStyleSheet("font-family: monospace;")
                grid.addWidget(k, i, 0, Qt.AlignTop)
                grid.addWidget(label(t(key), "dim", wrap=True), i, 1)  # 1.4.2 (A2-3) : plus de défilement horizontal
                i += 1
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(i, 1)
        tabs.addTab(_scroll(sc), t("help.shortcuts"))

        tabs.setCurrentIndex(0 if start else 1)
        self.body.addWidget(tabs, 1)
        self.footer(t("action.close"), self.close, show_cancel=False, stretch=False)
        self.show_dialog()


    def _tour(self) -> None:
        win = self.parent().window() if self.parent() is not None else None
        self.close()
        if win is not None and hasattr(win, "_nav"):
            from .tour import start

            start(win)


class TextDialog(BaseDialog):
    """Texte long en lecture seule (licence, composants tiers) : 1.2.0-rc.4, C19."""
    modal = False

    def __init__(self, parent: Any, title: str, text: str) -> None:
        from PySide6.QtWidgets import QPlainTextEdit

        super().__init__(parent, title, 720, 620)
        self.heading(title)
        view = QPlainTextEdit()
        view.setReadOnly(True)
        view.setPlainText(text)
        self.body.addWidget(view, 1)
        self.footer(t("action.close"), self.close, show_cancel=False, stretch=False)
        self.show_dialog()

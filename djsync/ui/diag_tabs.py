"""Diagnostic en onglets : Vérifier la bibliothèque (1.5.0, C347) · Fichiers introuvables · Doublons · Qualité ·
Corriger les infos. Les trois du milieu ne se montrent que depuis l'un d'eux.

1.4.1 (C140) : quand la largeur manque (zoom, fenêtre étroite), les onglets autres que celui ouvert ne gardent que
leur icône et leur compteur, nom dans la bulle ; jamais de texte coupé.

Chaque onglet reste l'outil existant (page de la fenêtre principale) ; la barre d'onglets, en haut de
chacun, passe de l'un à l'autre sans revenir à la vue d'origine (le bouton Retour y ramène). Le
nombre de sons concernés s'affiche quand il est connu (`controller.diag_counts`).
"""
from __future__ import annotations

import logging

from typing import Any, Dict, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton, QWidget

from ..i18n import t
from . import theme
from .widgets import hbox
from .text_density import help_text  # 1.5.0-rc.7 (C352)

log = logging.getLogger(__name__)

# 1.4.1 (C140, D19) : premier onglet « Un son » (sans compteur) ; (C135) « Mauvaise qualité » et « Améliorer »
# (1.4.0, C47) ne font plus qu'un onglet « Qualité »
# 1.5.0-rc.7 (C346, C347) : « Un son » retiré (tout est dans la Bibliothèque) ; « Vérifier la bibliothèque » en premier
TABS = ("check", "missing", "dup", "quality", "uniformize")
DETAILS = ("missing", "dup", "quality")     # ouverts par « Voir » : leurs onglets ne se montrent que sur ces pages
ICONS = {"check": "diagnostic", "missing": "warn", "dup": "duplicates", "quality": "wave", "uniformize": "tag"}
ALIASES = {"improve": "quality"}            # ancien onglet mémorisé (réglage diag_tab)


class DiagTabs(QWidget):
    """Barre d'onglets du Diagnostic, placée en haut de chaque page d'outil."""

    def __init__(self, page: Any, controller: Any, current: str) -> None:
        super().__init__(page)
        from .icons import qicon

        self.page, self.ctrl, self.current = page, controller, current
        row = hbox(self, spacing=theme.px(4))
        self.buttons: Dict[str, QPushButton] = {}
        shown = TABS if current in DETAILS else tuple(k for k in TABS if k not in DETAILS)
        for key in shown:
            b = QPushButton()
            b.setCheckable(True)
            b.setChecked(key == current)
            b.setProperty("kind", "tab")
            b.setIcon(qicon(ICONS[key], 16, (theme.nav_active_icon() if theme.is_vintage() else theme.ACCENT) if key == current else theme.DIM))
            b.clicked.connect(lambda _c=False, k=key: self._go(k))
            row.addWidget(b)
            self.buttons[key] = b
        row.addStretch(1)
        self.short = False
        self.shorts: set = set()
        self.refresh()
        controller.on("diag_counts", self.refresh)

    def refresh(self) -> None:
        try:
            counts = self.ctrl.diag_counts
        except Exception:  # noqa: BLE001
            log.debug("Handled error in refresh", exc_info=True)  # 1.4.3 (A3-4)
            counts = {}
        self._full: Dict[str, str] = {}
        for key, b in self.buttons.items():
            n = counts.get(key)
            self._full[key] = t(f"diagtab.{key}") + (f"  ({n})" if n is not None else "")
        try:
            self._apply()
        except RuntimeError:              # page détruite
            return

    def _text(self, key: str, short: bool) -> str:
        if not short or key == self.current:
            return self._full[key]
        n = self.ctrl.diag_counts.get(key) if hasattr(self.ctrl, "diag_counts") else None
        return f"{n}" if n is not None else ""

    def _width(self, b: QPushButton, text: str) -> int:
        old = b.text()
        b.setText(text)
        w = b.sizeHint().width()
        b.setText(old)
        return w

    def _apply(self) -> None:
        """Onglets raccourcis un à un, le plus long d'abord, juste assez pour tenir dans la largeur. La décision
        ne dépend que de la largeur : aucun aller-retour."""
        avail = self.width()
        shorts: set = set()
        if self.isVisible() and avail > 0:
            full = {k: self._width(b, self._text(k, False)) for k, b in self.buttons.items()}
            brief = {k: self._width(b, self._text(k, True)) for k, b in self.buttons.items()}
            total = sum(full.values()) + self.layout().spacing() * len(self.buttons)
            for k in sorted((k for k in self.buttons if k != self.current), key=lambda k: brief[k] - full[k]):
                if total <= avail:
                    break
                shorts.add(k)
                total -= full[k] - brief[k]
        self.short = bool(shorts)
        self.shorts = shorts
        for key, b in self.buttons.items():
            text = self._text(key, key in shorts)
            if b.text() != text:
                b.setText(text)
            b.setToolTip(self._full[key] if key in shorts else "")
            # 1.5.0-rc.7 : l'onglet coché est en gras, plus large que ce que Qt annonce (dernière lettre coupée en Pro)
            b.setMinimumWidth(b.sizeHint().width() + (theme.px(8) if key == self.current else 0))               # jamais écrasé (texte coupé)

    def resizeEvent(self, e: Any) -> None:  # noqa: N802 (API Qt)
        super().resizeEvent(e)
        if getattr(self, "_full", None):
            self._apply()

    def showEvent(self, e: Any) -> None:  # noqa: N802
        super().showEvent(e)
        if getattr(self, "_full", None):
            self._apply()

    def _go(self, key: str) -> None:
        if key == self.current:
            self.buttons[key].setChecked(True)
            return
        if key in self.buttons:
            self.buttons[key].setChecked(False)
        self.buttons[self.current].setChecked(True)
        app = self.page.window()
        if hasattr(app, "open_diagnostic"):
            app.open_diagnostic(key, from_page=self.page)


def add_tabs(dialog: Any, controller: Any, current: str) -> Optional[DiagTabs]:
    """Ajoute la barre en haut d'une page d'outil (seulement affichée comme page de la fenêtre)."""
    if getattr(dialog, "_host", None) is None:
        return None
    tabs = DiagTabs(dialog, controller, current)
    dialog.body.insertWidget(1, tabs)
    return tabs


def idle_panel(page: Any, controller: Any, tab: str, start: Any) -> QWidget:
    """1.4.2 (B103) : onglet ouvert sans calcul : derniers chiffres et leur date, « Analyser maintenant »,
    et le rappel du réglage qui recalcule à chaque ouverture."""
    from ..i18n import date_text
    from .widgets import button, icon_label, label, panel, vbox

    box = panel()
    row = hbox(box, margins=theme.px(16), spacing=theme.px(14))          # 1.5.0-rc.7 (B158) : compact, sur une ligne
    row.addWidget(icon_label(ICONS.get(tab, "diagnostic"), 28, theme.ACCENT))
    text = vbox(spacing=theme.px(2))
    last = controller.diag_last(tab)
    if last is not None:
        text.addWidget(label(t("diag.idle_last", n=last[0], date=date_text(last[1])), "h2"))
    else:
        text.addWidget(label(t("diag.idle_never"), "h2"))
    text.addWidget(help_text(label(t("diag.idle_why"), "dim", wrap=True)))

    def open_setting() -> None:
        win = page.window()
        if hasattr(win, "_open_settings_section"):
            win._open_settings_section("diag_auto")           # 1.4.4 (C225) : réglage dans Avancé

    text.addWidget(button(t("diag.idle_setting"), open_setting, kind="flat", icon="settings"), 0, Qt.AlignLeft)
    row.addLayout(text, 1)
    go = button(t("diag.analyse_now"), start, kind="primary", icon="check")
    go.setObjectName("diag_analyse_now")
    row.addWidget(go)
    page.analyse_now_btn = go
    return box


def show_idle(page: Any, box: Optional[QWidget], tools: Any) -> None:
    """1.5.0-rc.7 (B158) : avant la vérification, seulement le panneau `box`, en haut de la page ; `tools` (listes,
    détail, boutons) revient avec `box=None`."""
    old, page._idle_box = getattr(page, "_idle_box", None), box
    if old is not None:
        old.hide()
        old.deleteLater()
    end = getattr(page, "_idle_end", None)
    if end is None:
        end = page._idle_end = QWidget()
        page.body.addWidget(end, 1)
    for w in tools:
        w.setVisible(box is None)
    end.setVisible(box is not None)
    if box is not None:
        page.body.insertWidget(page.body.indexOf(end), box)


def watch_library(page: Any, controller: Any, tab: str) -> None:
    """1.4.2 (B108) : au changement de bibliothèque, l'onglet ne garde pas les résultats de la précédente : retour
    au panneau « Analyser maintenant » avec les derniers chiffres de la nouvelle (ou nouveau calcul si le réglage
    « Analyser à l'ouverture » est coché, comme à l'ouverture)."""
    state = {"key": controller._diag_key() if hasattr(controller, "_diag_key") else None}

    def changed(*_a: Any) -> None:
        try:
            if not page.winfo_exists() or getattr(controller, "library", None) is None:
                return
        except RuntimeError:                       # page détruite
            return
        key = controller._diag_key() if hasattr(controller, "_diag_key") else id(controller.library)
        if key == state["key"]:
            return
        state["key"] = key
        if controller.diag_ready(tab):
            page.analyse_now()
        else:
            page._idle()

    controller.on("drive", changed)

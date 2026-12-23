"""1.5.0 (C275, C276) : petits éléments de disposition partagés.

- `LibrarySwitch` (C276) : sous la carte « Bibliothèque active » du volet, une ligne par autre bibliothèque
  détectée (« Passer à Cet ordinateur », « Passer à KEY »…) : un clic pour basculer, depuis n'importe quelle page.
- `live_button` (C275) : entrée « Mode live » mise en évidence (couleur d'accent, jamais rouge).
"""
from __future__ import annotations

import logging
from typing import Any, Callable, List, Optional

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QPushButton, QSizePolicy, QWidget

from ..i18n import t
from . import theme
from .icons import qicon
from .widgets import vbox

log = logging.getLogger(__name__)


def library_name(drive: Any) -> str:
    """Nom affiché d'une bibliothèque (celle de l'ordinateur suit la langue, B06)."""
    if getattr(drive, "is_local", False):
        return t("local.name")
    return getattr(drive, "label", "") or str(getattr(drive, "root", drive))


def library_key(drive: Any) -> str:
    return str(getattr(drive, "db_path", "") or getattr(drive, "root", drive))


class _ElidedButton(QPushButton):
    """Bouton plat sur une ligne, texte coupé par « … » à la largeur du volet (texte entier dans la bulle)."""

    def __init__(self, text: str, parent: Any = None) -> None:
        super().__init__(parent)
        self.full_text = text
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setToolTip(text)
        self._elide()

    def _elide(self) -> None:
        room = max(1, self.width() - self.iconSize().width() - theme.px(20))
        QPushButton.setText(self, self.fontMetrics().elidedText(self.full_text, Qt.ElideRight, room))

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(theme.px(20), super().minimumSizeHint().height())

    def resizeEvent(self, e: Any) -> None:  # noqa: N802
        super().resizeEvent(e)
        self._elide()

    def text(self) -> str:  # noqa: D401 - texte entier (tests, accessibilité)
        return self.full_text


class LibrarySwitch(QWidget):
    """C276 : les autres bibliothèques détectées, une ligne chacune, juste sous la carte de la bibliothèque active."""

    def __init__(self, ctrl: Any, parent: Any = None) -> None:
        super().__init__(parent)
        self.ctrl = ctrl
        self.setObjectName("librarySwitch")
        self._lay = vbox(self, spacing=theme.px(1))
        self.buttons: List[QPushButton] = []
        self._shown: Optional[tuple] = None

    def others(self) -> List[Any]:
        """Bibliothèques détectées autres que l'active : les clés, puis celle de l'ordinateur."""
        libs: List[Any] = list(getattr(self.ctrl, "drives", []) or [])
        local = getattr(self.ctrl, "local", None)
        if local is not None:
            libs.append(local)
        active = getattr(self.ctrl, "drive", None)
        key = library_key(active) if active is not None else None
        busy = getattr(self.ctrl, "is_ejecting", lambda _d: False)               # 1.5.1 (B167)
        return [d for d in libs if library_key(d) != key and not busy(d)]

    def refresh(self, compact: bool = False) -> None:
        try:
            others = [] if compact else self.others()
        except Exception:  # noqa: BLE001
            log.debug("Handled error in LibrarySwitch.refresh", exc_info=True)
            others = []
        sig = tuple((library_key(d), library_name(d), bool(getattr(d, "is_local", False))) for d in others)
        if sig == self._shown:
            self.setVisible(bool(others))
            return
        self._shown = sig
        for b in self.buttons:
            self._lay.removeWidget(b)
            b.deleteLater()
        self.buttons = []
        for d in others:
            b = _ElidedButton(t("nav.switch_to", name=library_name(d)))
            b.setProperty("kind", "flat")
            b.setObjectName("switch_library")
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.TabFocus)
            b.setIcon(qicon("computer" if getattr(d, "is_local", False) else "usb", 14, theme.DIM))
            b.setIconSize(QSize(theme.px(14), theme.px(14)))
            b.setToolTip(t("nav.switch_tip", name=library_name(d)))
            b.setAccessibleName(b.full_text)
            b.setStyleSheet("text-align: left;")
            b.clicked.connect(lambda _c=False, drive=d: self._switch(drive))
            self._lay.addWidget(b)
            self.buttons.append(b)
        self.setVisible(bool(others))

    def _switch(self, drive: Any) -> None:
        self.ctrl.connect(drive)


def live_button(command: Callable[[], None], text: str = "", tooltip: str = "") -> QPushButton:
    """C275 : bouton « Mode live » en évidence : fond teinté et bord à la couleur d'accent (pas de rouge)."""
    from .widgets import button

    b = button(text or t("live.button"), command, icon="play", tooltip=tooltip or t("live.button_tip"))
    b.setProperty("kind", "live")
    b.setIcon(qicon("play", 16, theme.ACCENT))
    b.setObjectName("live_entry")
    return b

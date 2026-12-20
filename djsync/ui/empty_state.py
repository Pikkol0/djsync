"""1.5.0-rc.5 (C321) : états vides dessinés par le code (aucune image), une phrase et le bouton utile.

Le dessin suit le style : trait fin (Classic), disque de verre (Liquid), carré net (Pro), afficheur LCD (Analog).
Utilisés par les tableaux (`TrackTable.set_empty`, playlist vide, recherche sans résultat, clé absente) et par le
Diagnostic (fichiers introuvables : « Rien à régler » avec une coche).
"""
from __future__ import annotations

from typing import Any, Callable, List, Optional, Sequence, Tuple

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QLabel, QWidget

from . import theme

ART = 72                                                   # taille du dessin (pixels à 100 %)


class EmptyArt(QWidget):
    """Dessin d'un état vide : l'icône `icon` dans une forme propre au style."""

    def __init__(self, icon: str = "", parent: Any = None) -> None:
        super().__init__(parent)
        self.icon = icon
        self.setFixedSize(theme.px(ART), theme.px(ART))
        self.setAttribute(Qt.WA_TranslucentBackground, True)

    def set_icon(self, icon: str) -> None:
        self.icon = icon
        self.update()

    def kind(self) -> str:
        return {"ios": "glass", "recoredbox": "square", "vintage": "lcd"}.get(theme.CURRENT_STYLE, "line")

    def paintEvent(self, _e: Any) -> None:  # noqa: N802
        from .icons import qicon

        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = float(self.width())
        r = QRectF(2, 2, s - 4, s - 4)
        kind = self.kind()
        icon_color = theme.ACCENT
        if kind == "glass":                                    # disque de verre, reflet en haut
            g = QRadialGradient(r.center().x(), r.top() + r.height() * 0.3, r.width() * 0.75)
            g.setColorAt(0, QColor(255, 255, 255, 46))
            g.setColorAt(1, QColor(255, 255, 255, 10))
            p.setBrush(g)
            p.setPen(QPen(QColor(255, 255, 255, 60), 1))
            p.drawEllipse(r)
            p.setPen(QPen(QColor(theme.ACCENT), 2))
            p.setBrush(Qt.NoBrush)
            p.drawArc(r.adjusted(5, 5, -5, -5), 40 * 16, 100 * 16)
            icon_color = theme.TEXT
        elif kind == "square":                                 # carré net, comme Rekordbox
            p.setPen(QPen(QColor(theme.mix(theme.SURFACE, theme.TEXT, 0.25)), 1))
            p.setBrush(QColor(theme.mix(theme.SURFACE, theme.TEXT, 0.04)))
            p.drawRect(r.adjusted(4, 4, -4, -4))
        elif kind == "lcd":                                    # afficheur LCD vert
            p.setPen(QPen(QColor("#0B0E0C"), 2))
            g = QLinearGradient(r.topLeft(), r.bottomLeft())
            g.setColorAt(0, QColor("#16241A"))
            g.setColorAt(1, QColor("#0D1610"))
            p.setBrush(g)
            p.drawRoundedRect(r.adjusted(2, 8, -2, -8), 4, 4)
            icon_color = theme.LCD_GREEN
        else:                                                  # trait fin (Classic)
            p.setPen(QPen(QColor(theme.mix(theme.FAINT, theme.ACCENT, 0.5)), 1.4))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(r.adjusted(3, 3, -3, -3))
        if self.icon:
            k = int(s * 0.42)
            p.drawPixmap(int((s - k) / 2), int((s - k) / 2), qicon(self.icon, max(12, k), icon_color).pixmap(k, k))
        p.end()


class EmptyState(QWidget):
    """Dessin, titre, phrase et boutons utiles (le premier en principal)."""

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        from .widgets import hbox, vbox

        self.setObjectName("emptyState")
        self.setStyleSheet("#emptyState, #emptyState QLabel { background: transparent; }")
        lay = vbox(self, spacing=theme.px(8))
        self.art = EmptyArt()
        row = hbox()
        row.addStretch(1)
        row.addWidget(self.art)
        row.addStretch(1)
        lay.addLayout(row)
        self.title = QLabel()
        self.title.setAlignment(Qt.AlignCenter)
        self.title.setWordWrap(True)
        self.title.setProperty("role", "empty_title")
        lay.addWidget(self.title)
        self.sub = QLabel()
        self.sub.setAlignment(Qt.AlignCenter)
        self.sub.setWordWrap(True)
        self.sub.setProperty("role", "dim")
        from .text_density import help_text                 # 1.5.0-rc.7 (C352) : le titre reste, la phrase est de l'aide

        help_text(self.sub)
        lay.addWidget(self.sub)
        self.buttons_row = hbox(spacing=theme.px(8))
        lay.addSpacing(theme.px(4))
        lay.addLayout(self.buttons_row)
        self.buttons: List[Any] = []

    def set(self, icon: str, title: str, sub: str = "",
            actions: Optional[Sequence[Tuple[str, Callable[[], None]]]] = None) -> None:
        from .widgets import button

        self.art.set_icon(icon)
        self.art.setVisible(bool(icon))
        self.title.setText(title)
        self.title.setVisible(bool(title))
        self.sub.setText(sub)
        self.sub.setVisible(bool(sub))
        key = tuple((text, id(fn)) for text, fn in (actions or ()))
        if key == getattr(self, "_actions_key", None):
            return                                           # mêmes boutons : rien à refaire
        self._actions_key = key
        for b in self.buttons:
            self.buttons_row.removeWidget(b)
            b.hide()
            b.setParent(None)
            b.deleteLater()
        self.buttons = []
        while self.buttons_row.count():
            self.buttons_row.takeAt(0)
        if actions:
            self.buttons_row.addStretch(1)
            for i, (text, fn) in enumerate(actions):
                b = button(text, fn, kind="primary" if i == 0 else "")
                self.buttons_row.addWidget(b)
                self.buttons.append(b)
            self.buttons_row.addStretch(1)

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.layout().sizeHint()

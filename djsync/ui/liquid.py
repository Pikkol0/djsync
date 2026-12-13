"""1.5.0-rc.4 : style Liquid (clé « ios ») : listes sous le lecteur flottant (C304) et haut de page collé en verre (C305).

1.5.0-rc.5 (C314) : fondu de la couleur choisie en haut de toutes les pages (`Fade`, dessiné par la pile des pages) ;
les simples conteneurs des pages deviennent transparents (`clear_backgrounds`) pour qu'on le voie ; le haut collé
en verre est plus léger (la couleur passe à travers). B149 : le bloc titre + recherche de l'Accueil, posé dans la
barre en verre, peignait son propre fond (noir) : il est transparent.

Service tenu par la fenêtre (règle A3-10 : pas de nouveau mixin) ; rien n'est actif dans les autres styles.

C304 : les listes de chaque page (tableaux, listes, pages qui défilent) vont jusqu'en bas et défilent sous la capsule
du lecteur, avec une marge de fin de liste (la dernière ligne remonte au-dessus) ; une page sans liste qui touche le
bas garde, comme en rc.3, la place de la capsule.

C305 : sur les pages qui défilent (Accueil, Paramètres), le haut de page (titre, recherche, boutons) reste collé en
haut, dans une barre en verre ; la page défile dessous. La barre est posée sur la page (enfant de la zone centrale,
comme le lecteur) : elle n'entre pas dans l'image floutée de la page, partagée avec le lecteur (glass._Shared).
Mêmes fonctions au même endroit : la barre occupe la place qu'avait le haut de la page.
"""
from __future__ import annotations

import logging
import math
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QAbstractItemView, QAbstractScrollArea, QScrollArea, QWidget

from . import theme

log = logging.getLogger(__name__)


# ------------------------------------------------------------------ C304 : listes sous le lecteur
def _top_level_areas(page: QWidget) -> List[QAbstractScrollArea]:
    """Zones qui défilent de la page, sans celles contenues dans une autre (ni les listes des menus déroulants)."""
    out = []
    win = page.window()
    for a in page.findChildren(QAbstractScrollArea):
        try:
            if not a.isVisibleTo(page) or a.window() is not win:
                continue
            p, nested = a.parentWidget(), False
            while p is not None and p is not page:
                if isinstance(p, QAbstractScrollArea):
                    nested = True
                    break
                p = p.parentWidget()
            if not nested:
                out.append(a)
        except RuntimeError:
            continue
    return out


def bottom_areas(page: QWidget, slack: int = 6) -> List[QAbstractScrollArea]:
    """Zones qui défilent et touchent le bas de la page (à la marge de la page près)."""
    lay = page.layout()
    bottom_margin = lay.contentsMargins().bottom() if lay is not None else 0
    limit = page.height() - bottom_margin - theme.px(slack)
    out = []
    for a in _top_level_areas(page):
        try:
            if a.mapTo(page, a.rect().bottomLeft()).y() >= limit and a.height() > theme.px(60):
                out.append(a)
        except RuntimeError:
            continue
    return out


def inset_bottom(area: QAbstractScrollArea, space: int) -> bool:
    """Marge de fin de liste de `space` pixels : le contenu défile sous le lecteur, la fin remonte au-dessus."""
    if area.property("liquidInset"):
        return True
    if hasattr(area, "set_bottom_inset"):                         # TrackTable
        area.set_bottom_inset(space)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    elif isinstance(area, QScrollArea):
        w = area.widget()
        lay = w.layout() if w is not None else None
        if lay is None:
            return False
        m = lay.contentsMargins()
        lay.setContentsMargins(m.left(), m.top(), m.right(), m.bottom() + space)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    elif isinstance(area, QAbstractItemView):
        sb = area.verticalScrollBar()
        state = {"busy": False}

        def extend(lo: int, hi: int) -> None:
            if state["busy"] or hi <= 0 and area.model() is not None and area.model().rowCount() == 0:
                return
            if area.verticalScrollMode() == QAbstractItemView.ScrollPerItem:
                row = max(1, area.sizeHintForRow(0)) if area.model() is not None and area.model().rowCount() else 20
                extra = int(math.ceil(space / row))
            else:
                extra = space
            state["busy"] = True
            try:
                sb.setRange(lo, hi + extra)
            finally:
                state["busy"] = False

        sb.rangeChanged.connect(extend)
        extend(sb.minimum(), sb.maximum())
    else:
        return False
    area.setProperty("liquidInset", True)
    return True


class _OnFirstShow(QObject):
    def __init__(self, page: QWidget, fn: Any) -> None:
        super().__init__(page)
        self.fn = fn

    def eventFilter(self, obj: Any, e: Any) -> bool:  # noqa: N802 (API Qt)
        if e.type() == QEvent.Show:
            obj.removeEventFilter(self)
            QTimer.singleShot(0, self.fn)
        return False


def reserve(page: QWidget, space: int) -> None:
    """C304 : au premier affichage de la page (tailles connues), ses listes qui touchent le bas défilent sous le
    lecteur ; sans liste en bas, la page garde la place du lecteur."""
    def decide() -> None:
        try:
            areas = bottom_areas(page)
            done = [a for a in areas if inset_bottom(a, space)]
            if not done:
                lay = page.layout()
                if lay is not None:
                    m = lay.contentsMargins()
                    lay.setContentsMargins(m.left(), m.top(), m.right(), m.bottom() + space)
            page.setProperty("liquidUnder", len(done))
        except RuntimeError:
            pass

    if page.isVisible():
        QTimer.singleShot(0, decide)
    else:
        page.installEventFilter(_OnFirstShow(page, decide))


# ------------------------------------------------------------------ C314 : fondu et conteneurs transparents
CLEAR_CLASSES = ("QWidget", "QStackedWidget", "QScrollArea", "QSplitter", "QFrame")


def clear_backgrounds(root: QWidget) -> int:
    """Conteneurs simples de `root` (et `root` lui-même) transparents en Liquid (propriété `liquidClear`, règle de la
    feuille de style) : le fondu de la page se voit à travers. Les vues des tableaux et listes, les cartes (rôle) et
    les fenêtres gardent leur fond. Renvoie le nombre de widgets changés."""
    n = 0
    try:
        widgets = [root] + root.findChildren(QWidget)
    except RuntimeError:
        return 0
    for w in widgets:
        try:
            if w.property("liquidClear") or w.isWindow():
                continue
            name = w.metaObject().className()
            if name not in CLEAR_CLASSES or (name == "QFrame" and w.property("role")):
                continue
            if isinstance(w.parentWidget(), QAbstractItemView):          # zone d'un tableau ou d'une liste
                continue
            w.setProperty("liquidClear", True)
            st = w.style()
            st.unpolish(w)
            st.polish(w)
            n += 1
        except RuntimeError:
            continue
    return n


class Fade(QObject):
    """Fondu de la couleur choisie en haut des pages (dessiné par la pile des pages, sous les pages)."""

    def __init__(self, stack: QWidget) -> None:
        super().__init__(stack)
        self.stack = stack
        stack.installEventFilter(self)

    def eventFilter(self, obj: Any, e: Any) -> bool:  # noqa: N802 (API Qt)
        if e.type() == QEvent.Paint and theme.is_ios():
            paint_fade(obj, e.rect())
        return False


def paint_fade(widget: QWidget, rect: Any = None) -> None:
    from PySide6.QtGui import QLinearGradient, QPainter

    h = min(theme.fade_height(), widget.height())
    if rect is not None and rect.top() > h:
        return
    p = QPainter(widget)
    g = QLinearGradient(0, 0, 0, h)
    top = QColor(theme.liquid_colors()["fade"])
    g.setColorAt(0, top)
    end = QColor(theme.BG)
    g.setColorAt(1, end)
    p.fillRect(0, 0, widget.width(), h, g)
    p.end()


# ------------------------------------------------------------------ C305 : haut de page collé en verre
class StickyTops(QObject):
    """Barres du haut des pages, collées et en verre (Liquid) ; une par page qui en propose une (`sticky_top()`)."""

    def __init__(self, window: Any, central: QWidget, stack: Any) -> None:
        super().__init__(central)
        self.window, self.central, self.stack = window, central, stack
        self.bars: Dict[int, Any] = {}           # id(page) -> barre
        self.pages: Dict[int, Any] = {}
        stack.currentChanged.connect(lambda *_a: self.place())
        stack.currentChanged.connect(lambda *_a: QTimer.singleShot(0, self.clear_current))     # C314
        central.installEventFilter(self)
        stack.installEventFilter(self)
        self.fade = Fade(stack)                                   # 1.5.0-rc.5 (C314)
        QTimer.singleShot(0, self.clear_current)

    def clear_current(self) -> None:
        """C314 : conteneurs de la page affichée transparents (nouveaux widgets compris)."""
        try:
            page = self.stack.currentWidget()
        except RuntimeError:
            return
        if page is not None:
            clear_backgrounds(page)

    def eventFilter(self, obj: Any, e: Any) -> bool:  # noqa: N802 (API Qt)
        if e.type() == QEvent.Resize:
            self.place()
        return False

    def adopt(self, page: Any) -> Optional[Any]:
        """La page fournit son haut (`sticky_top()` -> (widget du haut, zone qui défile, widgets à pousser, marges
        (gauche, haut, droite) de la barre dans la page)) ; le widget passe dans une barre en verre posée sur la page,
        la zone défile dessous."""
        if page is None or id(page) in self.bars or not hasattr(page, "sticky_top"):
            return None
        try:
            top, area, pushed, margins = page.sticky_top()
        except Exception:  # noqa: BLE001 - une page sans haut collé reste telle quelle
            log.debug("sticky_top", exc_info=True)
            return None
        if top is None or area is None:
            return None
        from .glass import glass_frame
        from .widgets import vbox

        bar = glass_frame(self.central)
        bar.setObjectName("liquidTop")
        bar.setStyleSheet("#liquidTop { background: transparent; border: 0; }")
        inner = vbox(bar, margins=0)
        # 1.5.0-rc.5 (C314) : barre sur toute la largeur de la page, contenu aligné sur celui de la page (maquette)
        left, top_m, right = tuple(margins)
        inner.setContentsMargins(left, top_m + theme.px(10), right, theme.px(16))
        inner.addWidget(top)                    # retiré de la page (Qt le sort de son ancienne mise en page)
        top.show()
        clear_backgrounds(top)                  # 1.5.0-rc.5 (B149) : plus de fond noir sous le verre
        bar.set_source(self.stack, radius=0)
        bar.hairline = True
        dark = theme.luminance(theme.BG) < 0.5
        # 1.5.0-rc.5 (C314) : verre léger (maquette : voile de 18 %), la couleur du haut de page passe à travers
        bar.tint_top = QColor(theme.mix(theme.BG, theme.TEXT, 0.05 if dark else 0.02))
        bar.tint_bottom = QColor(theme.BG)
        bar.tint_top.setAlpha(50 if dark else 115)               # 1.5.0-rc.6 (C327) : verre plus transparent
        bar.tint_bottom.setAlpha(70 if dark else 140)
        bar.rim = QColor(255, 255, 255, 30) if dark else QColor(0, 0, 0, 20)
        bar._page = page                                           # type: ignore[attr-defined]
        bar._area = area                                           # type: ignore[attr-defined]
        bar._pushed = list(pushed or [])                           # type: ignore[attr-defined]
        bar._inset = 0                                             # type: ignore[attr-defined]
        bar._margins = tuple(margins)                              # type: ignore[attr-defined]
        bar.installEventFilter(self)
        self.bars[id(page)] = bar
        self.pages[id(page)] = page
        page.destroyed.connect(lambda *_a, k=id(page): self._forget(k))
        page.setProperty("liquidTop", True)
        QTimer.singleShot(0, self.place)
        return bar

    def _forget(self, key: int) -> None:
        bar = self.bars.pop(key, None)
        self.pages.pop(key, None)
        if bar is not None:
            try:
                bar.hide()
                bar.deleteLater()
            except RuntimeError:
                pass

    def _set_inset(self, bar: Any, inset: int) -> None:
        if inset == bar._inset:
            return
        delta = inset - bar._inset
        bar._inset = inset
        area = bar._area
        targets = []
        if isinstance(area, QScrollArea) and area.widget() is not None and area.widget().layout() is not None:
            targets.append(area.widget().layout())
        for w in bar._pushed:
            if w is not None and w.layout() is not None:
                targets.append(w.layout())
        for lay in targets:
            m = lay.contentsMargins()
            lay.setContentsMargins(m.left(), m.top() + delta, m.right(), m.bottom())

    def place(self) -> None:
        current = self.stack.currentWidget()
        for key, bar in list(self.bars.items()):
            page = self.pages.get(key)
            try:
                on = page is current and page.isVisible()
                if not on:
                    bar.hide()
                    continue
                at = page.mapTo(self.central, page.rect().topLeft())
                width = page.width()                      # 1.5.0-rc.5 (C314) : toute la largeur de la page
                lay = bar.layout()
                height = lay.heightForWidth(width) if lay.hasHeightForWidth() else bar.sizeHint().height()
                bar.setGeometry(at.x(), at.y(), width, height)
                self._set_inset(bar, height + theme.gap(8) - bar._margins[1])
                bar.show()
                bar.raise_()
                player = getattr(self.window, "player_bar", None)
                if player is not None:
                    player.raise_()
            except RuntimeError:
                continue

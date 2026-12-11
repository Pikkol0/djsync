"""1.5.0-rc.5 : briques des Paramètres et du premier accueil, d'après la maquette validée (moodboard rc.5).

- `Segmented` (C323) : choix de 2 à 5 options en segments (pilules côte à côte). Même interface qu'une liste
  déroulante (currentText, setCurrentText, currentData, currentIndexChanged…) : le reste du code n'a pas changé.
- `SettingRow` (C323) : une ligne de réglage : titre à gauche, aide sous le titre, réglage juste à côté ; titre
  au-dessus du réglage quand la page est étroite.
- `SwatchPicker` (B151) : pastilles principales, tiroir « Toutes les couleurs » (toute la liste d'avant, rangée par
  famille), bouton « Autre… » (couleur libre), nom de la couleur choisie ; une seule pastille par couleur. Sert à la
  couleur d'accent et au fond (même sélecteur).
- `StyleGrid` (C316, C317) : les quatre styles en grandes miniatures 2 × 2, sélection par contour.

Un style change la matière (couleurs, formes) de ces briques, jamais leur place ni leur fonctionnement.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractButton, QBoxLayout, QFrame, QGridLayout, QLabel, QPushButton, QSizePolicy, QToolButton, QWidget,
)

from ..i18n import t
from . import theme
from .widgets import FlowLayout, InfoDot, hbox, label, vbox

HELP_MAX = 200            # au-delà, l'aide sous le titre garde sa première phrase ; le reste est derrière ⓘ
TITLE_COL = 220           # largeur de la colonne des titres (pixels à 100 %)
NARROW = 560              # en dessous, le titre passe au-dessus du réglage


# ------------------------------------------------------------------ C323 : segments
class Segmented(QWidget):
    """Choix exclusif en segments ; interface d'une liste déroulante (QComboBox) pour le reste du code."""

    currentIndexChanged = Signal(int)
    currentTextChanged = Signal(str)
    activated = Signal(int)

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self.setObjectName("segments")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setProperty("role", "segments")
        self._items: List[Tuple[str, Any, Optional[QIcon]]] = []
        self._buttons: List[QPushButton] = []
        self._index = -1
        self._icon_size = QSize(theme.px(14), theme.px(14))
        self._lay = hbox(self, spacing=theme.px(3))
        self._lay.setContentsMargins(theme.px(3), theme.px(3), theme.px(3), theme.px(3))
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)

    # ---- interface d'une liste déroulante
    def addItem(self, *args: Any) -> None:  # noqa: N802
        icon: Optional[QIcon] = None
        if args and isinstance(args[0], QIcon):
            icon, args = args[0], args[1:]
        text = str(args[0]) if args else ""
        data = args[1] if len(args) > 1 else None
        self._items.append((text, data, icon))
        b = QPushButton(text)
        b.setCheckable(True)
        b.setProperty("kind", "segment")
        b.setCursor(Qt.PointingHandCursor)
        b.setFocusPolicy(Qt.TabFocus)
        if icon is not None:
            b.setIcon(icon)
            b.setIconSize(self._icon_size)
        i = len(self._buttons)
        b.clicked.connect(lambda _c=False, k=i: self._clicked(k))
        self._buttons.append(b)
        self._lay.addWidget(b)
        if self._index < 0:
            self._set(0, emit=False)
        self.updateGeometry()

    def addItems(self, texts: Sequence[str]) -> None:  # noqa: N802
        for x in texts:
            self.addItem(x)

    def clear(self) -> None:
        for b in self._buttons:
            self._lay.removeWidget(b)
            b.deleteLater()
        self._items, self._buttons, self._index = [], [], -1

    def count(self) -> int:
        return len(self._items)

    def itemText(self, i: int) -> str:  # noqa: N802
        return self._items[i][0] if 0 <= i < len(self._items) else ""

    def itemData(self, i: int) -> Any:  # noqa: N802
        return self._items[i][1] if 0 <= i < len(self._items) else None

    def itemIcon(self, i: int) -> QIcon:  # noqa: N802
        icon = self._items[i][2] if 0 <= i < len(self._items) else None
        return icon if icon is not None else QIcon()

    def setItemIcon(self, i: int, icon: QIcon) -> None:  # noqa: N802
        if 0 <= i < len(self._items):
            text, data, _old = self._items[i]
            self._items[i] = (text, data, icon)
            self._buttons[i].setIcon(icon)
            self._buttons[i].setIconSize(self._icon_size)

    def setItemToolTip(self, i: int, tip: str) -> None:  # noqa: N802
        if 0 <= i < len(self._buttons):
            self._buttons[i].setToolTip(tip)

    def setIconSize(self, size: QSize) -> None:  # noqa: N802
        self._icon_size = QSize(size)
        for b in self._buttons:
            b.setIconSize(self._icon_size)

    def findText(self, text: str) -> int:  # noqa: N802
        return next((i for i, it in enumerate(self._items) if it[0] == text), -1)

    def findData(self, data: Any) -> int:  # noqa: N802
        return next((i for i, it in enumerate(self._items) if it[1] == data), -1)

    def currentIndex(self) -> int:  # noqa: N802
        return self._index

    def currentText(self) -> str:  # noqa: N802
        return self.itemText(self._index)

    def currentData(self) -> Any:  # noqa: N802
        return self.itemData(self._index)

    def setCurrentIndex(self, i: int) -> None:  # noqa: N802
        if 0 <= i < len(self._items) and i != self._index:
            self._set(i, emit=True)
        elif 0 <= i < len(self._items):
            self._buttons[i].setChecked(True)

    def setCurrentText(self, text: str) -> None:  # noqa: N802
        i = self.findText(text)
        if i >= 0:
            self.setCurrentIndex(i)

    def buttons(self) -> List[QPushButton]:
        return list(self._buttons)

    # ---- interne
    def _clicked(self, i: int) -> None:
        if i != self._index:
            self._set(i, emit=True)
        else:
            self._buttons[i].setChecked(True)
        self.activated.emit(i)

    def _set(self, i: int, emit: bool) -> None:
        self._index = i
        for k, b in enumerate(self._buttons):
            b.setChecked(k == i)
        if emit and not self.signalsBlocked():
            self.currentIndexChanged.emit(i)
            self.currentTextChanged.emit(self.itemText(i))


# ------------------------------------------------------------------ C323 : ligne de réglage
def split_help(text: str) -> Tuple[str, str]:
    """(aide affichée sous le titre, texte complet derrière ⓘ s'il est long)."""
    text = (text or "").strip()
    if len(text) <= HELP_MAX:
        return text, ""
    cut = text.find(". ")
    first = text[: cut + 1] if 0 < cut < HELP_MAX else text[:HELP_MAX].rsplit(" ", 1)[0] + "…"
    return first, text


class SettingRow(QFrame):
    """Titre (et aide) à gauche, réglage(s) juste à côté ; titre au-dessus du réglage quand la ligne est étroite.
    `grow` : le premier réglage prend la largeur libre (champ de chemin, grille)."""

    def __init__(self, title: str, controls: Sequence[Any], help_text: str = "", grow: bool = False,
                 separator: bool = True, stacked: bool = False) -> None:
        super().__init__()
        self.stacked = stacked                 # 1.5.0-rc.6 (C330) : titre toujours au-dessus (grands sélecteurs)
        self.setProperty("role", "setting_row")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setProperty("separator", "true" if separator else "false")
        self._box = QBoxLayout(QBoxLayout.LeftToRight, self)
        self._box.setContentsMargins(0, theme.px(12), 0, theme.px(12))
        self._box.setSpacing(theme.px(24))
        left = QWidget()
        left.setProperty("role", "row")
        lv = vbox(left, spacing=theme.px(3))
        head = hbox(spacing=theme.px(6))
        self.title = QLabel(title)
        self.title.setProperty("role", "row_title")
        self.title.setWordWrap(True)
        head.addWidget(self.title, 1)
        # 1.5.0-rc.6 (C328) : plus d'aide sous le titre ni de ⓘ : l'aide entière est l'infobulle de la ligne (Qt la
        # montre au survol de tout ce qui n'a pas sa propre bulle). Le texte reste lu par la recherche des Paramètres.
        self.info = None
        help_text = (help_text or "").strip()
        if help_text:
            self.setToolTip(help_text)
        lv.addLayout(head)
        self.help = QLabel(help_text, left)                      # B152 : parent donné tout de suite (pas de fenêtre)
        self.help.setProperty("role", "row_help")
        self.help.setWordWrap(True)
        self.help.hide()
        lv.addWidget(self.help)
        lv.addStretch(1)
        self.left = left
        self._box.addWidget(left, 0)
        right = QWidget()
        right.setProperty("role", "row")
        self.right = right
        rl = hbox(right, spacing=theme.px(10))
        for i, c in enumerate(controls):
            if c is None:
                continue
            if isinstance(c, (QBoxLayout, FlowLayout, QGridLayout)) or c.__class__.__name__.endswith("Layout"):
                rl.addLayout(c, 1 if grow and i == 0 else 0)
            else:
                rl.addWidget(c, 1 if grow and i == 0 else 0, Qt.AlignVCenter if not grow else Qt.Alignment())
        if not grow:
            rl.addStretch(1)
        self._box.addWidget(right, 1)
        self._narrow: Optional[bool] = None
        self._apply(stacked)

    def _apply(self, narrow: bool) -> None:
        if narrow == self._narrow:
            return
        self._narrow = narrow
        self._box.setDirection(QBoxLayout.TopToBottom if narrow else QBoxLayout.LeftToRight)
        self._box.setSpacing(theme.px(6 if narrow else 24))
        if narrow:
            self.left.setMinimumWidth(0)
            self.left.setMaximumWidth(16777215)
        else:
            self.left.setFixedWidth(theme.px(TITLE_COL))

    def _wide_need(self) -> int:
        return theme.px(TITLE_COL) + theme.px(24) + self.right.minimumSizeHint().width()

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        """Largeur minimale de la disposition étroite (titre au-dessus) : la page peut toujours rétrécir."""
        base = super().minimumSizeHint()
        return QSize(max(theme.px(100), self.right.minimumSizeHint().width()), base.height())

    def resizeEvent(self, e: Any) -> None:  # noqa: N802
        super().resizeEvent(e)
        self._apply(self.stacked or self.width() < max(theme.px(NARROW), self._wide_need()))


# ------------------------------------------------------------------ B151 : pastilles, tiroir et « Autre… »
def round_swatch(size: int, color: str, ring: str = "", inner: str = "") -> QPixmap:
    """Pastille ronde nette (x2) ; `ring` : contour de sélection ; `inner` : second disque (fond sous l'accent)."""
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2.0)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    pad = 2.5 if ring else 1.0
    r = QRectF(pad, pad, size - 2 * pad, size - 2 * pad)
    p.setPen(QPen(QColor(255, 255, 255, 110) if theme.luminance(theme.BG) < 0.5 else QColor(0, 0, 0, 70), 1))
    p.setBrush(QColor(color))
    p.drawEllipse(r)
    if inner:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(inner))
        k = size * 0.3
        p.drawEllipse(r.adjusted(k, k, -k, -k))
    if ring:
        p.setPen(QPen(QColor(ring), 2))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QRectF(1, 1, size - 2, size - 2))
    p.end()
    return pm


class SwatchPicker(QWidget):
    """Pastilles principales + « Toutes les couleurs » (tiroir) + « Autre… » + nom de la couleur choisie.
    `featured` : [(clé, couleur, nom)] ; `families` : [(titre, [(clé, couleur, nom)])] ; `on_pick(clé)` ;
    `other` : ouvre le choix d'une couleur libre et renvoie « #RRGGBB » (ou "")."""

    def __init__(self, featured: Sequence[Tuple[str, str, str]], families: Sequence[Tuple[str, Sequence[Tuple[str, str, str]]]],
                 current: str, on_pick: Callable[[str], None], all_text: str, other: Callable[[], str],
                 name_of: Callable[[str], str], color_of: Callable[[str], str], size: int = 30,
                 inner_of: Optional[Callable[[str], str]] = None, unfolded: bool = True,
                 chip: Optional[Callable[[str, int, bool], QPixmap]] = None) -> None:
        super().__init__()
        # 1.5.0-rc.6 (C330) : `unfolded` : toutes les couleurs (ou tous les fonds) affichées d'office, par famille, sans
        # pastilles « principales » ni tiroir ; B154 : `chip(clé, taille, choisie)` dessine la pastille (fonds : mini-fenêtre)
        self.unfolded = unfolded
        self._chip = chip
        self.setProperty("role", "row")
        self.on_pick, self._other, self._name_of, self._color_of = on_pick, other, name_of, color_of
        self._inner_of = inner_of
        self.current = current
        self.size = theme.px(size)
        self.buttons: Dict[str, QToolButton] = {}            # une seule pastille par couleur (B151)
        self.drawer_buttons: Dict[str, QToolButton] = {}
        lay = vbox(self, spacing=theme.px(10))
        top = FlowLayout(spacing=theme.px(10))
        seen = set()
        for key, color, name in ([] if unfolded else featured):
            if key in seen:
                continue
            seen.add(key)
            top.addWidget(self._swatch(key, color, name, self.size))
        self.all_btn = QPushButton(all_text)
        self.all_btn.setCheckable(True)
        self.all_btn.setProperty("kind", "pill")
        self.all_btn.setCursor(Qt.PointingHandCursor)
        self.all_btn.toggled.connect(self.show_all)
        self._all_text = all_text
        top.addWidget(self.all_btn)
        self.other_btn = QPushButton(t("settings.color_other"))
        self.other_btn.setProperty("kind", "pill_outline")
        self.other_btn.setCursor(Qt.PointingHandCursor)
        self.other_btn.setToolTip(t("settings.color_other_tip"))
        self.other_btn.clicked.connect(self._pick_other)
        top.addWidget(self.other_btn)
        self.name_lbl = label(name_of(current), "dim")
        self.name_lbl.setMinimumHeight(self.size + theme.px(6))
        self.name_lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        top.addWidget(self.name_lbl)
        lay.addLayout(top)
        self.drawer = QFrame()
        self.drawer.setProperty("role", "drawer")
        grid = QGridLayout(self.drawer)
        m = theme.px(14)
        grid.setContentsMargins(m, m, m, m)
        grid.setHorizontalSpacing(theme.px(16))
        grid.setVerticalSpacing(theme.px(6))
        self.family_boxes: List[Any] = []
        for col, (title, items) in enumerate(families):
            cell = vbox(spacing=theme.px(8))
            cap = label(title, "section")
            cell.addWidget(cap)
            if unfolded and len(families) == 1:
                cap.hide()                     # C330 : une seule famille (fonds) : pas de titre en double
            flow = FlowLayout(spacing=theme.px(6))
            for key, color, name in items:
                b = self._swatch(key, color, name, theme.px(26 if unfolded else 24), in_drawer=True)
                flow.addWidget(b)
            cell.addLayout(flow)
            if unfolded:                       # C330 : une famille par rangée (titre puis pastilles, toute la largeur)
                grid.addLayout(cell, col, 0)
            else:
                cell.addStretch(1)
                grid.addLayout(cell, 0, col)
                grid.setColumnStretch(col, 1)
            self.family_boxes.append(cell)
        if unfolded:
            self.all_btn.hide()
            for key, b in self.drawer_buttons.items():         # toute la liste = les pastilles du sélecteur
                self.buttons.setdefault(key, b)
            lay.addWidget(self.drawer)
        else:
            self.drawer.hide()
            lay.addWidget(self.drawer)
        self._refresh()

    def _swatch(self, key: str, color: str, name: str, size: int, in_drawer: bool = False) -> QToolButton:
        b = QToolButton()
        b.setProperty("kind", "swatch")
        b.setAutoRaise(True)
        b.setCheckable(True)
        b.setCursor(Qt.PointingHandCursor)
        b.setToolTip(name)
        b.setAccessibleName(name)
        w = int(size * 1.5) if self._chip else size                 # B154 : mini-fenêtre plus large que haute
        b.setIconSize(QSize(w, size))
        b.setFixedSize(w + theme.px(6), size + theme.px(6))
        b._swatch = (color, size)                                         # type: ignore[attr-defined]
        b.clicked.connect(lambda _c=False, k=key: self.pick(k))
        if not in_drawer:
            self.buttons.setdefault(key, b)         # pastilles principales (une par couleur)
        else:                                       # tiroir : toute la liste (même état coché qu'en tête)
            self.drawer_buttons.setdefault(key, b)
        self._extra = getattr(self, "_extra", [])
        self._extra.append((key, b))
        return b

    def _refresh(self) -> None:
        for key, b in getattr(self, "_extra", []):
            color, size = b._swatch                                       # type: ignore[attr-defined]
            on = key == self.current
            inner = self._inner_of(key) if self._inner_of else ""
            if self._chip is not None:
                b.setIcon(QIcon(self._chip(key, size, on)))
            else:
                b.setIcon(QIcon(round_swatch(size, color, theme.TEXT if on else "", inner)))
            b.setChecked(on)
        self.name_lbl.setText(self._name_of(self.current))
        self.other_btn.setChecked(theme.is_hex(self.current))

    def show_all(self, shown: bool) -> None:
        self.drawer.setVisible(bool(shown))
        self.all_btn.blockSignals(True)
        self.all_btn.setChecked(bool(shown))
        self.all_btn.blockSignals(False)
        self.all_btn.setText(self._all_text + ("  ▴" if shown else "  ▾"))
        if shown:
            from . import motion

            motion.slide_in(self.drawer, dy=-theme.px(8))

    def drawer_open(self) -> bool:
        return not self.drawer.isHidden()

    def pick(self, key: str) -> None:
        self.current = key
        self._refresh()
        self.on_pick(key)

    def _pick_other(self) -> None:
        color = self._other()
        if color:
            self.pick(color.upper())

    def set_current(self, key: str) -> None:
        self.current = key
        self._refresh()


def pick_free_color(parent: Any, start: str) -> str:
    """« Autre… » : choix d'une couleur libre (sélecteur de Qt) ; "" si annulé."""
    from PySide6.QtWidgets import QColorDialog

    c = QColorDialog.getColor(QColor(start), parent, t("settings.color_other_title"))
    return c.name().upper() if c.isValid() else ""


def accent_picker(current: str, on_pick: Callable[[str], None], parent: Any = None, unfolded: bool = True) -> SwatchPicker:
    """B151 : sélecteur de la couleur d'accent : couleur proposée par le style + principales, toutes les couleurs de la
    1.4.5 par famille (Vives, Profondes, Douces, couleurs des styles), « Autre… »."""
    from .palettes import FAMILIES, FEATURED, PALETTES, STYLE_COLORS

    style_color = theme.STYLE_LOOKS.get(theme.CURRENT_STYLE, ("", "", ""))[2]
    keys = ([style_color] if style_color and style_color not in FEATURED else []) + list(FEATURED)
    featured = [(k, PALETTES[k], t(f"theme.{k}")) for k in keys]
    families = [(t(f"theme.family_{fam}").upper(), [(k, PALETTES[k], t(f"theme.{k}")) for k in names])
                for fam, names in list(FAMILIES.items()) + [("styles", STYLE_COLORS)]]
    return SwatchPicker(featured, families, current, on_pick, t("settings.colors_all"),
                        lambda: pick_free_color(parent, theme.accent_color(current)), theme.accent_name,
                        theme.accent_color, unfolded=unfolded)


FEATURED_BACKGROUNDS = ("default", "neutral", "navy", "graphite", "prune")


def background_picker(current: str, brightness: str, on_pick: Callable[[str], None], parent: Any = None,
                      unfolded: bool = True) -> SwatchPicker:
    """B151 : sélecteur du fond, le même que celui de la couleur : fonds principaux (dont celui du style), « Tous les
    fonds » (toute la liste d'avant), « Autre… » (couleur libre, assombrie pour rester un fond)."""
    style_tint = theme.STYLE_LOOKS.get(theme.CURRENT_STYLE, ("", "", ""))[0]
    keys = ([style_tint] if style_tint and style_tint not in FEATURED_BACKGROUNDS else []) + list(FEATURED_BACKGROUNDS)

    def color_of(k: str) -> str:
        return theme.background_colors(k, brightness)[0]

    def inner_of(k: str) -> str:
        return theme.background_colors(k, brightness)[1]

    featured = [(k, color_of(k), t(f"settings.background_{k}")) for k in keys]
    all_items = [(k, color_of(k), t(f"settings.background_{k}")) for k in theme.TINTS]
    families = [(t("settings.backgrounds_family").upper(), all_items)]
    start = current if theme.is_hex(current) else color_of(current)
    return SwatchPicker(featured, families, current, on_pick, t("settings.backgrounds_all"),
                        lambda: pick_free_color(parent, start), theme.background_name, color_of, inner_of=inner_of,
                        unfolded=unfolded,
                        chip=lambda k, size, on: window_chip(size, theme.background_colors(k, brightness), on))


def window_chip(size: int, colors: Sequence[str], selected: bool) -> QPixmap:
    """1.5.0-rc.6 (B154) : pastille d'un fond = mini-fenêtre (volet, page, carte, trait de la couleur d'accent) au
    contour bien visible sur un fond sombre comme sur un fond clair ; contour de la couleur d'accent si choisie.
    `colors` : (BG, SURFACE, ELEV, BORDER, TEXT, …) du fond, comme `theme.background_colors`."""
    w, h = int(size * 1.5), size
    pm = QPixmap(w * 2, h * 2)
    pm.setDevicePixelRatio(2.0)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    bg, surface = colors[0], colors[1]
    text = colors[4] if len(colors) > 4 else theme.TEXT
    dark = theme.luminance(bg) < 0.5
    # volet : la teinte du fond, rendue plus franche, pour distinguer d'un coup d'œil des fonds presque noirs ou blancs
    base = QColor(bg)
    hue, sat = base.hsvHueF(), base.hsvSaturationF()
    if hue < 0 or sat < 0.015:
        side = theme.mix(bg, "#000000", 0.45) if dark else theme.mix(bg, "#000000", 0.12)
    else:
        side = QColor.fromHsvF(hue, min(1.0, 0.35 + sat), 0.42 if dark else 0.78).name()
    r = QRectF(1.5, 1.5, w - 3, h - 3)
    rad = max(3.0, h * 0.18)
    clip = QPainterPath()
    clip.addRoundedRect(r, rad, rad)
    p.setClipPath(clip)
    p.fillRect(r, QColor(bg))
    p.fillRect(QRectF(r.left(), r.top(), r.width() * 0.28, r.height()), QColor(side))
    card = QRectF(r.left() + r.width() * 0.36, r.top() + r.height() * 0.24, r.width() * 0.56, r.height() * 0.52)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(surface))
    p.drawRoundedRect(card, 2, 2)
    p.setBrush(QColor(theme.ACCENT))
    p.drawRoundedRect(QRectF(card.left() + 2, card.top() + 3, card.width() * 0.5, 2.5), 1, 1)
    p.setBrush(QColor(text))
    p.drawRoundedRect(QRectF(card.left() + 2, card.top() + 8, card.width() * 0.7, 1.5), 1, 1)
    p.setClipping(False)
    ring = QColor(theme.ACCENT) if selected else QColor(theme.mix(theme.BG, theme.TEXT, 0.45))
    p.setPen(QPen(ring, 2.2 if selected else 1.2))
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(r, rad, rad)
    p.end()
    return pm


# ------------------------------------------------------------------ C316, C317 : styles en 2 × 2
class StyleTile(QToolButton):
    """Miniature d'un style (vrai écran dessiné), nom et une ligne de description ; sélection par contour."""

    def __init__(self, key: str, width: int, look: Any = None, big: bool = False, compact: bool = False) -> None:
        super().__init__()
        self.compact = compact                 # 1.5.0-rc.6 (C329) : nom seul (la description est dans la bulle)
        from .previews import screen_preview

        self.key = key
        self.setCheckable(True)
        self.setProperty("kind", "style_tile")
        self.setCursor(Qt.PointingHandCursor)
        self.setToolButtonStyle(Qt.ToolButtonIconOnly)
        self.setToolTip(t(f"style.{key}_tip"))
        self.setAccessibleName(t(f"style.{key}"))
        h = int(width * 330 / 560)
        self._pm = screen_preview(key, 560, 330, out_width=width, look=look)
        self.setIcon(self._pm)
        self.setIconSize(QSize(width, h))
        self.name = t(f"style.{key}")
        self.line = t(f"style.{key}_line")
        self.big = big
        pol = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding if big else QSizePolicy.Preferred)
        pol.setHeightForWidth(not big)                 # Paramètres : la miniature occupe toute la largeur de la tuile
        self.setSizePolicy(pol)

    def _chrome(self) -> Tuple[int, int]:
        return theme.px(10 if self.big else 8), theme.px(48 if self.big else 26 if self.compact else 40)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return not self.big

    def heightForWidth(self, w: int) -> int:  # noqa: N802
        pad, text_h = self._chrome()
        return int((w - 2 * pad) * 330 / 560) + 2 * pad + text_h

    def text(self) -> str:  # noqa: D401 - lisible par les tests et la recherche des Paramètres
        return self.name

    def sizeHint(self) -> QSize:  # noqa: N802
        s = self.iconSize()
        pad, text_h = self._chrome()
        return QSize(s.width() + 2 * pad, s.height() + 2 * pad + text_h)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(theme.px(120), theme.px(110))

    def paintEvent(self, _e: Any) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        radius = theme.px(2 if theme.is_recoredbox() else 14 if self.big else 10)
        hover = self.underMouse()
        card = QColor(theme.mix(theme.SURFACE, theme.TEXT, 0.06 if hover else 0.0))
        p.setPen(Qt.NoPen)
        p.setBrush(card)
        p.drawRoundedRect(r, radius, radius)
        pad, text_h = self._chrome()
        img = QRectF(r.left() + pad, r.top() + pad, r.width() - 2 * pad, r.height() - 2 * pad - text_h)
        pm = self._pm
        if not pm.isNull() and img.width() > 4 and img.height() > 4:
            ratio = pm.width() / max(1, pm.height())
            w, h = img.width(), img.width() / ratio
            if h > img.height():
                h, w = img.height(), img.height() * ratio
            target = QRectF(img.left() + (img.width() - w) / 2, img.top(), w, h)
            from PySide6.QtGui import QPainterPath

            clip = QPainterPath()
            clip.addRoundedRect(target, theme.px(6), theme.px(6))
            p.save()
            p.setClipPath(clip)
            p.drawPixmap(target, pm, QRectF(pm.rect()))
            p.restore()
        f = self.font()
        f.setBold(True)
        f.setPointSizeF(theme.font_pt(3 if self.big else 1))
        p.setFont(f)
        p.setPen(QColor(theme.TEXT))
        y = img.bottom() + theme.px(6)
        p.drawText(QRectF(r.left() + pad, y, r.width() - 2 * pad, theme.px(22 if self.big else 18)),
                   Qt.AlignLeft | Qt.AlignVCenter, self.name)
        if not self.compact:
            f.setBold(False)
            f.setPointSizeF(theme.font_pt(-1 if self.big else -1.5))
            p.setFont(f)
            p.setPen(QColor(theme.DIM))
            p.drawText(QRectF(r.left() + pad, y + theme.px(22 if self.big else 18), r.width() - 2 * pad,
                              theme.px(22 if self.big else 18)), Qt.AlignLeft | Qt.AlignVCenter | Qt.TextSingleLine,
                       p.fontMetrics().elidedText(self.line, Qt.ElideRight, int(r.width() - 2 * pad)))
        if self.isChecked() or self.hasFocus():
            p.setPen(QPen(QColor(theme.ACCENT if self.isChecked() else theme.DIM), theme.px(2) if self.isChecked() else 1))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r, radius, radius)
        p.end()

    def enterEvent(self, e: Any) -> None:  # noqa: N802
        super().enterEvent(e)
        self.update()

    def leaveEvent(self, e: Any) -> None:  # noqa: N802
        super().leaveEvent(e)
        self.update()


class StyleGrid(QWidget):
    """Les quatre styles en 2 × 2 (C316 : Paramètres ; C317 : premier accueil, en grand)."""

    def __init__(self, current: str, on_pick: Callable[[str], None], looks: Optional[Dict[str, Any]] = None,
                 width: int = 240, big: bool = False, cols: int = 2) -> None:
        super().__init__()
        self.setProperty("role", "row")
        self.cols = cols
        if cols > 2:                           # 1.5.0-rc.6 (C329) : petites miniatures en ligne, à la ligne si étroit
            flow = FlowLayout(self, spacing=theme.px(12))
            flow.setContentsMargins(0, 0, 0, 0)
            self.tiles = {}
            for key in theme.STYLES:
                tile = StyleTile(key, width, look=(looks or {}).get(key), compact=True)
                tile.setChecked(key == current)
                tile.clicked.connect(lambda _c=False, k=key: on_pick(k))
                tile.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
                tile.setFixedSize(tile.sizeHint())
                flow.addWidget(tile)
                self.tiles[key] = tile
            return
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        gap = theme.px(24 if big else 14)
        grid.setHorizontalSpacing(gap)
        grid.setVerticalSpacing(gap)
        self.tiles: Dict[str, StyleTile] = {}
        for i, key in enumerate(theme.STYLES):
            tile = StyleTile(key, width, look=(looks or {}).get(key), big=big)
            tile.setChecked(key == current)
            tile.clicked.connect(lambda _c=False, k=key: on_pick(k))
            grid.addWidget(tile, i // 2, i % 2)
            self.tiles[key] = tile
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

    def set_current(self, key: str) -> None:
        for k, b in self.tiles.items():
            b.setChecked(k == key)


def is_choice_widget(w: Any) -> bool:
    """Liste déroulante ou segments (lecture commune : autosave, recherche des Paramètres)."""
    from PySide6.QtWidgets import QComboBox

    return isinstance(w, (QComboBox, Segmented))


__all__ = ["Segmented", "SettingRow", "SwatchPicker", "StyleGrid", "StyleTile", "accent_picker", "window_chip",
           "background_picker", "round_swatch", "split_help", "is_choice_widget", "QAbstractButton"]

"""TrackTable : tableau Qt (QTableView + modèle maison), sans fioriture.

Tri par clic sur l'en-tête (croissant, décroissant, ordre d'origine), filtre texte + filtre
« métier » (`row_filter`), réordonnancement par glisser-déposer ou Haut/Bas, glisser des lignes
vers un autre widget (playlists), colonnes cliquables (cases, téléchargement), menu contextuel,
colonnes secondaires masquées quand la place manque. La colonne « key » est une pastille à la couleur
Camelot de la tonalité ; la colonne « dl » une icône de téléchargement ; le titre en cours de lecture
porte une icône. Aucune logique métier : les vues fournissent des `Row`.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from PySide6.QtCore import (
    QAbstractTableModel, QByteArray, QItemSelection, QItemSelectionModel, QItemSelectionRange, QMimeData, QModelIndex,
    QPoint, Qt,
)
from PySide6.QtCore import QRectF, QSize, QTimer
from PySide6.QtGui import QColor, QDrag, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QHeaderView, QLabel, QMenu, QStyle, QStyledItemDelegate, QStyleOptionViewItem,
    QTableView, QToolTip, QWidget,
)

from ..i18n import t
from . import theme
from .shine import ShineDelegate, kind_of

MIME_IDS = "application/x-djsync-ids"
MenuEntry = Optional[Tuple[Any, ...]]      # (texte, action[, icône]) ; None = séparateur
ICON_COLUMNS = {"dl": ("download", "action.download"), "grid": ("grid", "lib.edit_grid"),   # colonnes-boutons
                "an": ("wave", "analysis.analyse_one")}                                    # 1.3.2 (C58)
ALIGN = {"w": Qt.AlignLeft | Qt.AlignVCenter, "e": Qt.AlignRight | Qt.AlignVCenter, "center": Qt.AlignCenter}


@dataclass
class Column:
    key: str
    title: str
    width: int = 120
    anchor: str = "w"
    stretch: bool = False
    sortable: bool = True
    sort: Optional[Callable[["Row"], Any]] = None   # clé de tri (défaut : la valeur affichée)
    min_width: int = 40
    on_header: Optional[Callable[[], None]] = None  # clic sur l'en-tête (ex. tout cocher)
    priority: int = 0                                # 0 = toujours visible ; plus grand = masqué d'abord
    tip: str = ""                                    # 1.4.0-rc.4 (C152) : bulle de l'en-tête


@dataclass
class Row:
    iid: str
    values: Dict[str, Any]
    tags: Tuple[str, ...] = ()
    data: Any = None

    def search_text(self) -> str:
        return " ".join(str(v) for v in self.values.values()).lower()


_DOTS: Dict[Tuple[str, int], Any] = {}

# 1.5.0-rc.4 (B148) : rôles et états en entiers. Qt passe le rôle à data() en entier ; le comparer à une énumération
# de PySide6 coûtait ≈ 2,5 µs par comparaison (≈ 50 % du dessin d'une image) : comparaisons d'entiers seulement.
R_DISPLAY = Qt.DisplayRole.value
R_DECORATION = Qt.DecorationRole.value
R_TOOLTIP = Qt.ToolTipRole.value
R_ALIGN = Qt.TextAlignmentRole.value
R_BACKGROUND = Qt.BackgroundRole.value
R_FOREGROUND = Qt.ForegroundRole.value
_HANDLED_ROLES = frozenset((R_DISPLAY, R_DECORATION, R_TOOLTIP, R_ALIGN, R_BACKGROUND, R_FOREGROUND))
S_SELECTED = QStyle.State_Selected.value
S_HOVER = QStyle.State_MouseOver.value
F_ALTERNATE = QStyleOptionViewItem.Alternate.value
ALIGN_INT = {k: int(v.value) for k, v in {"w": Qt.AlignLeft | Qt.AlignVCenter, "e": Qt.AlignRight | Qt.AlignVCenter,
                                          "center": Qt.AlignCenter}.items()}
_A_RIGHT = Qt.AlignRight.value
_A_HCENTER = Qt.AlignHCenter.value
TEXT_MARGIN = 3                   # marge du texte dans la cellule (comme Fusion : PM_FocusFrameHMargin + 1)
_TAG_COLORS = (("err", "ERR"), ("dup", "WARN"), ("playing", None), ("ok", "ACCENT"), ("dim", "DIM"),
               ("missing", "DIM"))


def _dot(color: str, size: int) -> Any:
    """Petite pastille ronde (colonne « Couleur »), gardée en mémoire."""
    key = (color, size)
    if key not in _DOTS:
        from PySide6.QtGui import QIcon, QPixmap

        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawEllipse(0, 0, size, size)
        p.end()
        _DOTS[key] = QIcon(pm)
    return _DOTS[key]


class _KeepOpenMenu(QMenu):
    """Menu des colonnes : cocher une colonne ne ferme pas le menu (on en coche souvent plusieurs)."""

    def mouseReleaseEvent(self, e: Any) -> None:     # noqa: N802
        act = self.actionAt(e.position().toPoint()) if hasattr(e, "position") else self.actionAt(e.pos())
        if act is not None and act.isCheckable() and act.isEnabled():
            act.trigger()
            return
        super().mouseReleaseEvent(e)


def _sort_value(row: Row, col: Column) -> Tuple[int, Any]:
    value = col.sort(row) if col.sort else row.values.get(col.key)
    if value is None or value == "":
        return (1, 0)  # les vides vont toujours à la fin
    return (0, value.lower() if isinstance(value, str) else value)


def _rounded(img: Any, radius: int) -> Any:
    """Coins arrondis (masque alpha) pour les vignettes."""
    from PIL import Image, ImageDraw

    img = img.convert("RGBA")
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, img.width - 1, img.height - 1), radius=radius * 2, fill=255)
    img.putalpha(mask)
    return img


def camelot_sort(row: Row) -> Any:
    code = row.values.get("key") or ""
    try:
        return (int(code[:-1]), code[-1])
    except (ValueError, IndexError):
        return None


# ------------------------------------------------------------ 1.4.4 (B118) : cellules peintes sans feuille de style
# Avant : règles QTableView::item (marge, survol, sélection) dans la feuille de style : chaque cellule passait par le
# style à feuille à chaque image (défilement saccadé, surtout toutes colonnes). Maintenant : fond (survol, sélection,
# lignes alternées, fond d'album) et marge peints par un délégué commun ; couleurs gardées en cache.
_CELL_COLORS: Dict[Tuple[str, ...], Tuple[QColor, QColor, QColor]] = {}
_QCOLORS: Dict[str, QColor] = {}
_STATE_OFF = None


def _qcolor(hexa: str) -> QColor:
    """QColor gardée en cache (data() est appelée pour chaque cellule peinte)."""
    c = _QCOLORS.get(hexa)
    if c is None:
        if len(_QCOLORS) > 512:
            _QCOLORS.clear()
        c = _QCOLORS[hexa] = QColor(hexa)
    return c


def _cell_colors() -> Tuple[QColor, Any, QColor, Any]:
    """(survol, sélection, ligne alternée, trait de colonne ou None) du thème courant. 1.5.0-rc.2 (C295) :
    reCOREdbox, lignes alternées un peu plus claires et un trait fin entre les colonnes (comme Rekordbox).
    1.5.0-rc.3 : iOS (C299), pas de ligne alternée ni de trait vertical (séparateurs en retrait, `_cell_extras`) ;
    Vintage (C300), sélection en dégradé brillant de la couleur choisie (QBrush)."""
    style = theme.CURRENT_STYLE
    key = (theme.SURFACE, theme.TEXT, theme.SELECT, theme.BG, theme.ACCENT, style)
    c = _CELL_COLORS.get(key)
    if c is None:
        _CELL_COLORS.clear()
        if style == "recoredbox":
            rc = theme.rec_colors()
            c = (QColor(theme.mix(theme.SURFACE, theme.TEXT, 0.06)), QColor(theme.SELECT), QColor(rc["alt"]),
                 QColor(rc["grid"]))
        elif style == "ios":                                     # 1.5.0-rc.5 (C314) : lignes sur le fond, éclairées
            dark = theme.luminance(theme.BG) < 0.5           # 1.5.0-rc.7 (C339) : lignes sur le verre
            sel = QColor(theme.ACCENT)
            sel.setAlpha(105 if dark else 70)
            c = (QColor(255, 255, 255, 26) if dark else QColor(255, 255, 255, 150), sel, QColor(0, 0, 0, 0), None)
        elif style == "vintage":
            from PySide6.QtGui import QBrush, QGradient, QLinearGradient

            g = QLinearGradient(0, 0, 0, 1)
            g.setCoordinateMode(QGradient.ObjectMode)
            g.setColorAt(0, QColor(theme.mix(theme.ACCENT, "#FFFFFF", 0.3)))
            g.setColorAt(0.5, QColor(theme.mix(theme.ACCENT, "#FFFFFF", 0.06)))
            g.setColorAt(0.51, QColor(theme.ACCENT))
            g.setColorAt(1, QColor(theme.mix(theme.ACCENT, "#000000", 0.22)))
            c = (QColor(theme.mix(theme.SURFACE, theme.TEXT, 0.06)), QBrush(g),
                 QColor(theme.mix(theme.SURFACE, theme.TEXT, 0.035)), None)
        else:                                                    # Vibe (C301) : comme en 1.4.5
            c = (QColor(theme.mix(theme.SURFACE, theme.TEXT, 0.045)), QColor(theme.SELECT),
                 QColor(theme.mix(theme.SURFACE, theme.BG, 0.35)), None)
        _CELL_COLORS[key] = c
    return c


_EXTRAS: Dict[Any, Any] = {}


def _cell_extras() -> Tuple[Any, Any]:
    """1.5.0-rc.3 : (texte d'une ligne sélectionnée ou None, séparateur iOS ou None)."""
    key = (theme.CURRENT_STYLE, theme.SELECT_TEXT, theme.TEXT, theme.SURFACE, theme.ACCENT)
    e = _EXTRAS.get(key)
    if e is None:
        _EXTRAS.clear()
        if theme.CURRENT_STYLE == "vintage":
            sel_text = QColor(theme.on_color(theme.ACCENT))
        elif theme.SELECT_TEXT and theme.SELECT_TEXT != theme.TEXT:
            sel_text = QColor(theme.SELECT_TEXT)                       # reCOREdbox : blanc sur la sélection pleine
        else:
            sel_text = None
        sep = None                     # 1.5.0-rc.5 (C314) : Liquid sans séparateurs (lignes éclairées au survol)
        e = _EXTRAS[key] = (sel_text, sep)
    return e


def paint_background(painter: QPainter, option: Any, index: QModelIndex, row: Optional["Row"] = None) -> bool:
    """1.5.0-rc.4 (B148) : fond de la cellule (sélection, survol, fond de ligne, ligne alternée, trait de colonne,
    séparateur iOS) ; rend True si la ligne est sélectionnée. Sans copie d'option ni appel au modèle."""
    hover_c, sel_c, alt_c, grid_c = _cell_colors()
    st = option.state.value
    r = option.rect
    selected = bool(st & S_SELECTED)
    if selected:
        painter.fillRect(r, sel_c)
    elif st & S_HOVER:
        painter.fillRect(r, hover_c)
    else:
        if row is None:
            bg = index.data(Qt.BackgroundRole)
        else:
            bg = _qcolor(theme.ELEV) if "album" in row.tags else None      # 1.4.1 (C147)
        if bg is not None:
            painter.fillRect(r, bg)
        elif option.features.value & F_ALTERNATE:
            painter.fillRect(r, alt_c)
    if grid_c is not None:                                   # 1.5.0-rc.2 (C295) : trait de colonne
        painter.fillRect(r.right(), r.top(), 1, r.height(), grid_c)
    sep_c = _cell_extras()[1]
    if sep_c is not None and not selected:                   # 1.5.0-rc.3 (C299) : séparateur en retrait (iOS)
        inset = theme.px(14) if index.column() == 0 else 0
        painter.fillRect(r.left() + inset, r.bottom(), r.width() - inset, 1, sep_c)
    return selected


def cell_option(painter: QPainter, option: Any, index: QModelIndex) -> Any:
    """Peint le fond de la cellule (sélection, survol de la ligne, fond de la ligne, ligne alternée) et rend
    une copie de l'option sans ces états, réduite de la marge (6 px) : le style ne peint plus que le contenu.
    1.5.0-rc.4 (B148) : les cases du tableau n'en ont plus besoin (dessin direct, `_draw_cell`)."""
    global _STATE_OFF
    if _STATE_OFF is None:
        _STATE_OFF = ~(QStyle.State_Selected | QStyle.State_MouseOver | QStyle.State_HasFocus)
    selected = paint_background(painter, option, index)
    sel_text = _cell_extras()[0]
    opt = QStyleOptionViewItem(option)
    if selected and sel_text is not None:                    # 1.5.0-rc.3 (C297) : texte lisible sur la sélection
        from PySide6.QtGui import QPalette

        opt.palette.setColor(QPalette.Text, sel_text)
        opt.palette.setColor(QPalette.HighlightedText, sel_text)
    opt.state = option.state & _STATE_OFF
    opt.features = opt.features & ~QStyleOptionViewItem.Alternate
    pad = theme.px(6)
    opt.rect = option.rect.adjusted(pad, 0, -pad, 0)
    return opt


def _row_at(table: "TrackTable", r: int) -> Optional["Row"]:
    try:
        return table._rows.get(table._shown[r])
    except IndexError:
        return None


def _draw_text(table: "TrackTable", painter: QPainter, x: int, y: int, w: int, h: int, text: str, align: int,
               color: Any, kind: Optional[str] = None, row_index: int = 0) -> None:
    """Texte d'une cellule, raccourci (« … ») à la largeur, en cache par (texte, largeur)."""
    if not text or w <= 0:
        return
    cache = table._elided
    key = (text, w)
    shown = cache.get(key)
    if shown is None:
        if len(cache) > 6000:
            cache.clear()
        shown = cache[key] = table._fm.elidedText(text, Qt.ElideRight, w)
    if kind is not None:                                     # 1.4.1 (C141) : or / argent en dégradé, reflet
        import time as _time

        from .shine import brush, reflection

        font = table._bold_font
        fm = table._bold_fm
        shown = fm.elidedText(text, Qt.ElideRight, w)
        tw = fm.horizontalAdvance(shown)
        tx = x if not align & (_A_RIGHT | _A_HCENTER) else (x + w - tw if align & _A_RIGHT else x + (w - tw) / 2)
        box = QRectF(tx, y, max(1, tw), h)
        painter.setFont(font)
        painter.setPen(QPen(brush(kind, box, reflection(_time.monotonic(), row_index)), 1))
        painter.drawText(box.adjusted(-1, 0, 40, 0), int(Qt.AlignVCenter | Qt.AlignLeft), shown)
        painter.setFont(table._font)
        return
    painter.setPen(color)
    painter.drawText(x, y, w, h, align, shown)


def _draw_cell(table: "TrackTable", painter: QPainter, option: Any, index: QModelIndex, *, text: Any = None,
               deco: Any = False, deco_size: int = 0) -> Tuple[bool, Any]:
    """1.5.0-rc.4 (B148) : case dessinée directement (fond, icône, texte), sans QStyleOptionViewItem copiée, sans
    feuille de style et sans les ≈ 9 appels à data() par case de QStyledItemDelegate. Rend (sélectionnée, rangée).
    `text` / `deco` : valeurs imposées par un délégué (None / False : celles de la rangée)."""
    r, c = index.row(), index.column()
    row = _row_at(table, r)
    selected = paint_background(painter, option, index, row)
    if row is None:
        return selected, row
    col = table.columns[c]
    rect = option.rect
    pad = table._pad
    x, y, w, h = rect.x() + pad + TEXT_MARGIN, rect.y(), rect.width() - 2 * (pad + TEXT_MARGIN), rect.height()
    if deco is False:
        deco = table._decoration(row, col)
    if deco is not None:
        size = deco_size or (table._cover_px if (col.key == "title" and table.show_covers) else table._icon_px)
        if hasattr(deco, "paint"):                                  # QIcon
            deco.paint(painter, x, y + (h - size) // 2, size, size)
        else:                                                       # QPixmap (pastille, pochette)
            dpr = deco.devicePixelRatio() or 1.0
            pw, ph = int(deco.width() / dpr), int(deco.height() / dpr)
            if pw > size or ph > size:
                pw = ph = size
            painter.drawPixmap(x, y + (h - ph) // 2, pw, ph, deco)
            size = pw
        x += size + 2 * TEXT_MARGIN
        w -= size + 2 * TEXT_MARGIN
    if text is None:
        text = table._text(row, col)
    if text:
        fg = table._foreground(row, col)
        kind = kind_of(fg) if fg is not None and fg.rgb() in table._metal_rgb else None
        if fg is None:
            sel_text = _cell_extras()[0] if selected else None
            fg = sel_text if sel_text is not None else table._text_color
        _draw_text(table, painter, x, y, w, h, text, ALIGN_INT.get(col.anchor, ALIGN_INT["w"]), fg, kind, r)
    return selected, row


class _CellMixin:
    """Délégués du tableau : le fond est déjà peint par `cell_option` (jamais repeint par le style)."""

    def initStyleOption(self, option: Any, index: QModelIndex) -> None:  # noqa: N802 (API Qt)
        super().initStyleOption(option, index)          # type: ignore[misc]
        option.backgroundBrush = Qt.NoBrush


class _RowDelegate(_CellMixin, ShineDelegate):
    """Délégué par défaut (1.4.4, B118) : fond commun, puis texte (or / argent, C141).
    1.5.0-rc.4 (B148) : dessin direct de la case (`_draw_cell`)."""

    def __init__(self, table: "TrackTable") -> None:
        super().__init__(table)
        self.table = table

    def paint(self, painter: Any, option: Any, index: Any) -> None:
        _draw_cell(self.table, painter, option, index)


class _Model(QAbstractTableModel):
    def __init__(self, table: "TrackTable") -> None:
        super().__init__()
        self.table = table

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:          # noqa: N802 (API Qt)
        return 0 if parent.isValid() else len(self.table._shown)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:       # noqa: N802
        return 0 if parent.isValid() else len(self.table.columns)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = 0) -> Any:  # noqa: N802
        if role.__class__ is not int:                            # 1.5.0-rc.4 (C310) : rôles en entiers
            role = role.value
        if role not in _HANDLED_ROLES or orientation != Qt.Horizontal or not 0 <= section < len(self.table.columns):
            return None
        col = self.table.columns[section]
        if col.key == "chk" and col.on_header:                   # 1.4.0-rc.4 (C148) : case « tout cocher »
            if role == R_TOOLTIP:
                return t("table.check_all")
            if role == R_DISPLAY:
                return ""
        if role == R_TOOLTIP and col.tip:
            return col.tip
        if role == R_DISPLAY:
            mark = ""
            if col.key == self.table._sort_key:
                mark = " ▼" if self.table._sort_desc else " ▲"
            return col.title + mark
        if role == R_ALIGN:
            return ALIGN_INT.get(col.anchor, ALIGN_INT["w"])
        return None

    def data(self, index: QModelIndex, role: int = 0) -> Any:
        """1.5.0-rc.4 (B148) : rôles comparés en entiers, sortie immédiate pour les rôles non gérés ; le tableau ne
        s'en sert plus pour se dessiner (dessin direct), seulement pour les bulles, l'accessibilité et les tests."""
        if role.__class__ is not int:
            role = role.value
        if role not in _HANDLED_ROLES or not index.isValid():
            return None
        table = self.table
        row = _row_at(table, index.row())
        if row is None:
            return None
        col = table.columns[index.column()]
        if role == R_DISPLAY:
            return table._text(row, col)
        if role == R_ALIGN:
            return ALIGN_INT.get(col.anchor, ALIGN_INT["w"])
        if role == R_DECORATION:
            return table._decoration(row, col)
        if role == R_BACKGROUND:
            return _qcolor(theme.ELEV) if "album" in row.tags else None     # 1.4.1 (C147) : un album se repère
        if role == R_FOREGROUND:
            return table._foreground(row, col)
        values = row.values                                       # bulles
        if col.key in ICON_COLUMNS and values.get(col.key):
            return t(ICON_COLUMNS[col.key][1])
        if values.get(col.key + "__tip"):                         # 1.4.0 (C103) : bulle d'une cellule
            return values[col.key + "__tip"]
        if values.get("_tip"):                                    # 1.3.2-rc.3 (C124) : bulle de ligne
            return values["_tip"]
        return None

    _FLAGS = Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsDragEnabled

    def flags(self, index: QModelIndex) -> Qt.ItemFlags:
        return self._FLAGS                                        # 1.5.0-rc.4 (B148) : calculé une fois

    def refresh(self) -> None:
        self.beginResetModel()
        self.endResetModel()


class _CoverDelegate(_RowDelegate):
    """Colonne « title » avec pochette : icône à la taille de la vignette (les autres colonnes gardent
    des icônes de 16 px). 1.5.0-rc.4 (B148) : taille donnée par le tableau (`_cover_px`)."""


class _ProgressDelegate(_CellMixin, QStyledItemDelegate):
    """1.2.1 (C21) : colonne « state » avec une barre d'avancement sous le texte quand la ligne a une
    valeur `_progress` (0 à 1) ; texte seul sinon."""

    def __init__(self, table: "TrackTable") -> None:
        super().__init__(table)
        self.table = table

    def paint(self, painter: QPainter, option: Any, index: QModelIndex) -> None:
        row = _row_at(self.table, index.row())
        value = row.values.get("_progress") if row is not None else None
        if value is None:
            _draw_cell(self.table, painter, option, index)
            return
        paint_background(painter, option, index, row)
        text = self.table._text(row, self.table.columns[index.column()])
        pad = theme.px(6)
        r = option.rect.adjusted(pad + theme.px(4), 0, -pad - theme.px(6), 0)
        h = max(3, theme.px(4))
        track = QRectF(r.x(), r.bottom() - h - theme.px(5), r.width(), h)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(theme.mix(theme.SURFACE, theme.DIM, 0.35)))
        painter.drawRoundedRect(track, h / 2, h / 2)
        fill = QRectF(track.x(), track.y(), max(h, track.width() * max(0.0, min(1.0, float(value)))), h)
        painter.setBrush(QColor(theme.ACCENT))
        painter.drawRoundedRect(fill, h / 2, h / 2)
        painter.setPen(QColor(theme.TEXT))
        painter.drawText(QRectF(r.x(), r.y(), r.width(), track.y() - r.y()), int(Qt.AlignLeft | Qt.AlignVCenter), text)
        painter.restore()


class _ButtonDelegate(_CellMixin, QStyledItemDelegate):
    """1.3.2 (C58) : colonnes d'action (Télécharger, Grille et cues…) dessinées comme de vrais petits
    boutons : fond léger, bordure, survol visible. Un clic agit sans sélectionner la ligne.
    1.5.0-rc.4 (B145) : le bouton ne dépasse jamais sa ligne (lignes basses de Pro et Analog)."""

    def __init__(self, table: "TrackTable", key: str) -> None:
        super().__init__(table)
        self.table, self.key = table, key

    @staticmethod
    def box_rect(rect: Any) -> QRectF:
        """Cadre du bouton dans la case `rect` : 26 px au plus, jamais plus haut que la ligne (1 px de marge)."""
        size = max(8, min(theme.px(26), rect.height() - 2, rect.width() - 2))
        return QRectF(rect.center().x() - size / 2 + 0.5, rect.center().y() - size / 2 + 0.5, size, size)

    def paint(self, painter: QPainter, option: Any, index: QModelIndex) -> None:
        hovered = bool(option.state.value & S_HOVER)
        row = _row_at(self.table, index.row())
        paint_background(painter, option, index, row)
        icon = self.table._decoration(row, self.table.columns[index.column()]) if row is not None else None
        if icon is None or icon.isNull():
            return
        pad = theme.px(6)
        box = self.box_rect(option.rect.adjusted(pad, 0, -pad, 0))
        hover = hovered and self.table._hover_cell == (index.row(), index.column())
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QColor(theme.ACCENT if hover else theme.mix(theme.SURFACE, theme.DIM, 0.6)))
        painter.setBrush(QColor(theme.mix(theme.SURFACE, theme.ACCENT, 0.30 if hover else 0.16)))
        radius = min(theme.px(6), box.height() / 3)
        painter.drawRoundedRect(box, radius, radius)
        ico = min(theme.px(16), int(box.height()) - 2)
        icon.paint(painter, int(box.center().x() - ico / 2), int(box.center().y() - ico / 2), ico, ico)
        painter.restore()


CHECK_ON, CHECK_OFF, CHECK_MIXED = "■", "□", "◩"      # valeurs de la colonne « chk » (views/common.py)


def check_pixmap(state: str, size: int, hover: bool = False, ratio: float = 2.0) -> Any:
    """1.4.0-rc.4 (C148) : case à cocher dessinée comme celles du thème (QCheckBox::indicator) :
    cadre arrondi, remplie de la couleur d'accent avec une coche quand elle est cochée, un tiret si mixte.
    1.4.0-rc.5 (B80) : dessinée à la densité réelle de l'écran (`ratio`, ex. 1,25 ou 1,5 sous Windows) et
    en pixels entiers, avec une marge : à 125 / 150 %, l'image (faite pour 200 %) était réduite et le bord
    droit ou bas de la case tombait entre deux pixels (case « légèrement coupée »)."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QPainterPath, QPixmap

    ratio = max(1.0, float(ratio or 1.0))
    phys = int(round(size * ratio))
    pm = QPixmap(phys, phys)
    pm.setDevicePixelRatio(phys / size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    inset = 0.5 + 1.0 / (phys / size)        # demi-trait (1 px logique) + un pixel physique de marge
    box = QRectF(inset, inset, size - 2 * inset, size - 2 * inset)
    radius = max(2.0, size * 0.22)
    if state in (CHECK_ON, CHECK_MIXED):
        p.setPen(QPen(QColor(theme.ACCENT), 1))
        p.setBrush(QColor(theme.ACCENT))
        p.drawRoundedRect(box, radius, radius)
        pen = QPen(QColor(theme.ON_ACCENT or "#0E0E10"), max(1.5, size / 8))
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        if state == CHECK_ON:
            path = QPainterPath(QPointF(size * 0.25, size * 0.52))
            path.lineTo(QPointF(size * 0.43, size * 0.70))
            path.lineTo(QPointF(size * 0.76, size * 0.33))
            p.drawPath(path)
        else:
            p.drawLine(QPointF(size * 0.28, size * 0.5), QPointF(size * 0.72, size * 0.5))
    else:
        p.setPen(QPen(QColor(theme.ACCENT if hover else theme.FAINT), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(box, radius, radius)
    p.end()
    return pm


class _Header(QHeaderView):
    """1.4.0-rc.5 (B80) : la case « tout cocher » est dessinée par nous, centrée et de la même taille que
    celles des lignes (en icône d'en-tête, Qt l'agrandissait et la décalait à gauche)."""

    def paintSection(self, painter: QPainter, rect: Any, logical: int) -> None:   # noqa: N802
        painter.save()
        super().paintSection(painter, rect, logical)
        painter.restore()
        table = self.parent()
        cols = getattr(table, "columns", [])
        if not 0 <= logical < len(cols) or cols[logical].key != "chk" or not cols[logical].on_header:
            return
        size = theme.px(16)
        painter.drawPixmap(rect.x() + (rect.width() - size) // 2, rect.y() + (rect.height() - size) // 2,
                           check_pixmap(table.header_check_state(), size, False,
                                        painter.device().devicePixelRatioF()))


class _CheckDelegate(_CellMixin, QStyledItemDelegate):
    """1.4.0-rc.4 (C148) : la colonne « chk » montre une vraie case, comme le reste de l'app."""

    def __init__(self, table: "TrackTable") -> None:
        super().__init__(table)
        self.table = table

    def paint(self, painter: QPainter, option: Any, index: QModelIndex) -> None:
        hover = bool(option.state.value & S_HOVER)
        row = _row_at(self.table, index.row())
        paint_background(painter, option, index, row)
        value = (row.values.get("chk") if row is not None else None) or ""
        if value not in (CHECK_ON, CHECK_OFF, CHECK_MIXED):
            return
        size = theme.px(16)
        r = option.rect
        painter.drawPixmap(r.x() + (r.width() - size) // 2, r.y() + (r.height() - size) // 2,
                           check_pixmap(value, size, hover, painter.device().devicePixelRatioF()))


class _CuesDelegate(_CellMixin, QStyledItemDelegate):
    """1.4.1 (C60) : colonne « cues » : une pastille par hot cue posé, à sa couleur ; sinon le texte (« — »)."""

    def __init__(self, table: "TrackTable") -> None:
        super().__init__(table)
        self.table = table

    def paint(self, painter: QPainter, option: Any, index: QModelIndex) -> None:
        table = self.table
        row = _row_at(table, index.row())
        dots = list((row.values.get("cues__dots") if row is not None else None) or [])
        if not dots:
            _draw_cell(table, painter, option, index)
            return
        paint_background(painter, option, index, row)
        pad = theme.px(6)
        d, gap = theme.px(9), theme.px(3)
        r = option.rect.adjusted(pad, 0, -pad, 0)
        n = max(1, min(len(dots), max(1, (r.width() - theme.px(6) + gap) // (d + gap))))
        total = n * d + (n - 1) * gap
        x = r.center().x() - total / 2 + 0.5
        y = r.center().y() - d / 2 + 0.5
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor(theme.mix(theme.SURFACE, theme.TEXT, 0.25)), 1))
        for hexa in dots[:n]:
            painter.setBrush(_qcolor(hexa))
            painter.drawEllipse(QRectF(x, y, d, d))
            x += d + gap
        painter.restore()


_KEY_COLORS: Dict[Tuple[str, str, str], Tuple[str, str]] = {}


def _key_colors(code: str) -> Tuple[str, str]:
    """1.5.0-rc.4 (B148) : (couleur Camelot, couleur du texte dessus), calculées une fois par thème."""
    k = (code, theme.FAINT, theme.BG)
    c = _KEY_COLORS.get(k)
    if c is None:
        if len(_KEY_COLORS) > 400:
            _KEY_COLORS.clear()
        color = theme.camelot_color(code)
        c = _KEY_COLORS[k] = (color, theme.on_color(color))
    return c


class _KeyDelegate(_CellMixin, QStyledItemDelegate):
    """Colonne « key » : pastille arrondie à la couleur Camelot (comme sur les platines)."""

    def __init__(self, table: "TrackTable") -> None:
        super().__init__(table)
        self.table = table

    def paint(self, painter: QPainter, option: Any, index: QModelIndex) -> None:
        table = self.table
        row = _row_at(table, index.row())
        paint_background(painter, option, index, row)
        code = table._text(row, table.columns[index.column()]) if row is not None else ""
        if not code:
            return
        color, on = _key_colors(code)
        fm = table._bold_fm
        w = fm.horizontalAdvance(code) + theme.px(12)
        h = table._fm.height() + theme.px(2)
        r = option.rect
        box = QRectF(r.center().x() - w / 2 + 0.5, r.center().y() - h / 2 + 0.5, w, h)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setFont(table._bold_font)
        if theme.is_recoredbox():                  # 1.5.0-rc.2 (C295) : texte coloré, comme la colonne Key de Rekordbox
            painter.setPen(_qcolor(color))
            painter.drawText(box, Qt.AlignCenter, code)
            painter.restore()
            return
        painter.setPen(Qt.NoPen)
        painter.setBrush(_qcolor(color))
        radius = theme.px(3) if theme.is_vintage() else h / 2      # 1.5.0-rc.3 : pastille (Vibe, iOS), étiquette (Vintage)
        painter.drawRoundedRect(box, radius, radius)
        painter.setPen(_qcolor(on))
        painter.drawText(box, Qt.AlignCenter, code)
        painter.restore()


class TrackTable(QTableView):
    def __init__(self, parent: Any, columns: Sequence[Column], loader: Any = None, show_covers: bool = False,
                 selectmode: str = "extended", reorderable: bool = False, click_columns: Sequence[str] = ()) -> None:
        super().__init__(parent)
        self.columns = list(columns)
        self.fit_content = False              # 1.4.0-rc.4 (C150) : colonnes ajustées au contenu
        # V1.0.0 : petite pochette devant le titre (recherche), chargée seulement pour les lignes
        # affichées (Qt ne demande l'icône que des lignes visibles), gardée en mémoire (≈ 4 Ko chacune)
        self.loader = loader
        self.show_covers = bool(show_covers and loader is not None)
        self._covers: Dict[str, Any] = {}
        self._cover_pending: set = set()
        self.reorderable = reorderable
        self.drag_out = False
        self._click_cols = set(click_columns)
        self.on_select: Optional[Callable[[List[str]], None]] = None
        self.on_double: Optional[Callable[[str], None]] = None
        self.hover_play = False         # 1.5.0-rc.5 (C315) : bouton lecture rond sur la ligne survolée (on_double)
        self.on_cell_click: Optional[Callable[[str, str], None]] = None
        self.on_reordered: Optional[Callable[[], None]] = None
        self.on_sort_changed: Optional[Callable[[Optional[str], bool], None]] = None
        self.menu_builder: Optional[Callable[[List[str]], List[MenuEntry]]] = None
        self.row_filter: Optional[Callable[[Row], bool]] = None
        # 1.4.1 (C147) : lignes enfants (titres d'un album déplié) : iid de la ligne parente, sinon None ; au
        # tri et au filtre, elles restent juste sous leur parent, dans leur ordre d'insertion
        self.parent_of: Optional[Callable[[Row], Optional[str]]] = None
        self.on_delete: Optional[Callable[[], None]] = None
        self.on_files_dropped: Optional[Callable[[List[str]], None]] = None   # 1.4.0 (C26)

        self._rows: Dict[str, Row] = {}
        self._order: List[str] = []
        self._shown: List[str] = []
        self._filter = ""
        self._sort_key: Optional[str] = None
        self._sort_desc = False
        self._wanted: List[str] = [c.key for c in self.columns]
        self._auto_hidden: set = set()
        self._press: Optional[QPoint] = None
        # 1.2.1 (C05) : colonnes choisies et largeurs retenues, par vue (`enable_layout`)
        self._layout_key: Optional[str] = None
        self._layout_store: Optional[Callable[[], Dict[str, Any]]] = None
        self._layout_save: Optional[Callable[[], None]] = None
        self.default_hidden: set = set()
        self._user_hidden: set = set()
        self.on_columns_changed: Optional[Callable[[], None]] = None   # 1.4.3 (C214) : colonne cochée / décochée
        self._user_widths: Dict[str, int] = {}
        self._fitting = False
        self._save_pending = False
        self._empty_title = ""
        self._empty_sub = ""
        # 1.4.0-rc.5 (B87) : glisser interne géré entièrement par DJSync (Qt refusait l'événement après nous)
        self._drag_ids: Optional[List[str]] = None   # lignes glissées depuis ce tableau (pendant le glisser)
        self._drop_at: Optional[Tuple[Optional[str], bool]] = None   # (son visé, après ?) : ligne d'insertion
        self._scroll_step = 0
        self._scroll_timer = QTimer(self)
        self._scroll_timer.setInterval(40)
        self._scroll_timer.timeout.connect(self._auto_scroll)

        self._model = _Model(self)
        self.setModel(self._model)
        # 1.4.3 (A1-5) : sélection lue par plages et gardée jusqu'au prochain changement (« Tout sélectionner »
        # passait par selectedRows(), qui interroge chaque cellule : 2,9 s à 5 000 sons).
        self._sel_cache: Any = None
        self.selectionModel().selectionChanged.connect(self._sel_dirty)
        for sig in (self._model.modelReset, self._model.layoutChanged, self._model.rowsInserted,
                    self._model.rowsRemoved):
            sig.connect(self._sel_dirty)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection if selectmode == "browse"
                              else QAbstractItemView.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.setTextElideMode(Qt.ElideRight)
        self.verticalHeader().hide()
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setAcceptDrops(True)
        self.setDragEnabled(False)            # glisser géré à la main (identifiants des lignes)
        self.setDropIndicatorShown(True)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._context)
        self.setHorizontalHeader(_Header(Qt.Horizontal, self))          # 1.4.0-rc.5 (B80)
        head = self.horizontalHeader()
        head.setSectionsClickable(True)
        head.setHighlightSections(False)
        head.setStretchLastSection(False)
        head.sectionClicked.connect(self._heading_clicked)
        head.setContextMenuPolicy(Qt.CustomContextMenu)
        head.customContextMenuRequested.connect(self._header_menu)
        head.sectionResized.connect(self._section_resized)
        head.sectionMoved.connect(self._section_moved)
        self._user_order: List[str] = []
        self.doubleClicked.connect(self._double)
        self.selectionModel().selectionChanged.connect(lambda *_: self._selected())
        from .empty_state import EmptyState

        self._empty = EmptyState(self.viewport())       # 1.5.0-rc.5 (C321) : dessin selon le style + bouton utile
        self._empty_text = self._empty.title
        self._empty_icon_name = ""
        self._empty_actions: List[Any] = []
        self._empty.hide()
        from .shine import Clock

        self.setItemDelegate(_RowDelegate(self))                     # 1.4.1 (C141) ; 1.4.4 (B118) : fond commun
        Clock.get().watch(self)
        for i, col in enumerate(self.columns):
            if col.key == "key":
                self.setItemDelegateForColumn(i, _KeyDelegate(self))
            if col.key == "cues":                                    # 1.4.1 (C60) : pastilles des hot cues
                self.setItemDelegateForColumn(i, _CuesDelegate(self))
            if col.key == "state":
                self.setItemDelegateForColumn(i, _ProgressDelegate(self))
            if col.key == "title" and self.show_covers:
                self.setItemDelegateForColumn(i, _CoverDelegate(self))
            if col.key == "chk":                                     # 1.4.0-rc.4 (C148) : vraies cases
                self.setItemDelegateForColumn(i, _CheckDelegate(self))
            if col.key in ICON_COLUMNS:                              # 1.3.2 (C58) : vrais boutons
                self.setItemDelegateForColumn(i, _ButtonDelegate(self, col.key))
        self._hover_cell: Any = None
        self.setMouseTracking(True)
        self.setIconSize(QSize(theme.px(16), theme.px(16)))
        self._refresh_paint_cache()
        self.apply_metrics()

    # ------------------------------------------------------- 1.5.0-rc.4 (B148) : contenu d'une case, dessin direct
    _elided: Dict[Tuple[str, int], str] = {}

    def _refresh_paint_cache(self) -> None:
        """Police, couleurs et tailles lues une fois (et à chaque changement de police, de palette ou de zoom),
        jamais à chaque case."""
        from PySide6.QtGui import QFont, QFontMetrics, QPalette

        self._font = QFont(self.font())
        self._fm = QFontMetrics(self._font)
        self._bold_font = QFont(self._font)
        self._bold_font.setBold(True)
        self._bold_fm = QFontMetrics(self._bold_font)
        self._text_color = QColor(self.palette().color(QPalette.Text))
        self._pad = theme.px(6)
        self._icon_px = theme.px(16)
        self._cover_px = theme.px(self.COVER_PX)
        self._metal_rgb = {QColor(theme.GOLD).rgb(), QColor(theme.SILVER).rgb()}
        self._elided = {}

    def changeEvent(self, e: Any) -> None:       # noqa: N802 (API Qt)
        super().changeEvent(e)
        from PySide6.QtCore import QEvent

        if e.type() in (QEvent.FontChange, QEvent.PaletteChange, QEvent.StyleChange):
            self._refresh_paint_cache()

    def _text(self, row: Row, col: Column) -> str:
        if col.key in ICON_COLUMNS:
            return ""
        v = row.values.get(col.key, "")
        return "" if v is None else (v if v.__class__ is str else str(v))

    def _decoration(self, row: Row, col: Column) -> Any:
        values = row.values
        key = col.key
        if key in ICON_COLUMNS:
            if values.get(key):
                from .icons import qicon

                return qicon(ICON_COLUMNS[key][0], 16, theme.ACCENT)
            return None
        icon = values.get(key + "__icon")                         # 1.4.0-rc.5 (C160) : icône dans une cellule
        if icon:
            from .icons import qicon

            return qicon(icon, 14, theme.ACCENT)
        hexa = values.get(key + "__dot")                          # 1.3.1 (C37) : pastille de couleur
        if hexa:
            return _dot(hexa, theme.px(10))
        if key == "title":
            tags = row.tags
            if tags and "playing" in tags:
                from .icons import qicon

                return qicon("volume", 14, theme.loaded_color())   # 1.5.0-rc.3 (C297) : vert en reCOREdbox
            if tags and "missing" in tags:                          # 1.3.2-rc.3 (C124) : fichier introuvable
                from .icons import qicon

                return qicon("warn", 14, theme.ERR)
            if self.show_covers:
                return self._cover_for(row)
        return None

    def _foreground(self, row: Row, col: Column) -> Optional[QColor]:
        values = row.values
        hexa = values.get(col.key + "__color")                    # 1.3.1 (C37) : couleur imposée
        if hexa:
            return _qcolor(hexa)
        level = values.get(col.key + "__level")                   # 1.3.1 (C29) : couleur d'une cellule
        if level:
            return _qcolor(theme.LEVELS.get(level, theme.DIM))
        tags = row.tags
        if tags:
            for tag, attr in _TAG_COLORS:
                if tag in tags:
                    return _qcolor(theme.loaded_color() if attr is None else getattr(theme, attr))
        return None

    # ------------------------------------------------------------------ échelle
    bottom_inset = 0                          # 1.5.0-rc.3 (C299) : marge de fin de liste (lecteur flottant)

    def set_bottom_inset(self, px_: int) -> None:
        """1.5.0-rc.3 (C299) : la liste défile sous le lecteur flottant ; `px_` pixels de plus en fin de liste
        pour amener la dernière ligne au-dessus de lui (comme le « content inset » d'iOS)."""
        self.bottom_inset = max(0, int(px_))
        self.updateGeometries()

    def updateGeometries(self) -> None:           # noqa: N802 (API Qt)
        super().updateGeometries()
        if self.bottom_inset and getattr(self, "_shown", None):
            sb = self.verticalScrollBar()
            sb.setRange(0, sb.maximum() + self.bottom_inset)

    def apply_metrics(self) -> None:
        """Hauteur de ligne et largeurs au zoom courant (appelé aussi après un changement de zoom)."""
        h = self.fontMetrics().height()
        row_h = theme.row_height(h)                                    # 1.5.0-rc.3 (C297) : selon le style
        if self.show_covers:
            row_h = max(row_h, theme.px(self.COVER_PX) + theme.px(8))
        self.verticalHeader().setDefaultSectionSize(row_h)
        self.setIconSize(QSize(theme.px(16), theme.px(16)))
        self._refresh_paint_cache()
        self._fit_columns()

    on_scale = apply_metrics

    # --------------------------------------------------------- colonnes adaptatives
    def set_display_columns(self, keys: Sequence[str]) -> None:
        self._wanted = list(keys)
        self._fit_columns()

    def resizeEvent(self, e: Any) -> None:       # noqa: N802
        super().resizeEvent(e)
        self._fit_columns()
        self._place_empty()
        # 1.3.1 (B37, Windows) : la zone visible peut ne prendre sa taille définitive qu'après cet événement
        # (barres de défilement, fenêtre agrandie par le système) : on recalcule une fois de plus, juste
        # après, sinon la place gagnée allait à la dernière colonne au lieu du Titre.
        if not getattr(self, "_refit_pending", False):
            from PySide6.QtCore import QTimer

            self._refit_pending = True

            def refit() -> None:
                self._refit_pending = False
                try:
                    self._fit_columns()
                except RuntimeError:                 # tableau déjà détruit
                    pass

            QTimer.singleShot(0, refit)

    def _width(self, col: Column) -> int:
        """Largeur d'une colonne fixe : celle choisie par l'utilisateur, sinon celle demandée au zoom
        courant, au moins son titre en entier (et, pour « # », le plus grand numéro)."""
        fm = self.horizontalHeader().fontMetrics()
        title = fm.horizontalAdvance(col.title) + theme.px(18)
        if col.key in self._user_widths:
            # 1.4.0-rc.2 (B61) : le Titre ne descend jamais sous sa largeur minimale (« Bitc… »)
            floor = theme.px(col.min_width) if col.stretch else theme.px(24)
            return max(theme.px(self._user_widths[col.key]), floor)
        base = max(theme.px(col.min_width if col.stretch else col.width), title)
        if self.fit_content and not col.stretch and col.key not in ICON_COLUMNS and col.key != "chk" \
                and self._rows:
            # 1.4.0-rc.4 (C150) : largeur ajustée au contenu (plafonnée), une colonne vide se réduit à son titre
            base = max(title, min(self._content_width(col.key), theme.px(max(col.width * 2, 320))))
        if col.key == "pos":                  # 1.2.1 : « 735 » entier dans la colonne #
            digits = len(str(max(1, len(self._rows))))
            base = max(base, self.fontMetrics().horizontalAdvance("8" * digits) + theme.px(22))
        return base

    def _content_width(self, key: str) -> int:
        """1.4.0-rc.4 (C150) : largeur du plus long texte de la colonne (500 premières lignes)."""
        cache = self.__dict__.setdefault("_content_cache", {})
        if key not in cache:
            fm = self.fontMetrics()
            widest = 0
            for i, iid in enumerate(self._order):
                if i >= 500:
                    break
                v = self._rows[iid].values.get(key)
                if v not in (None, ""):
                    widest = max(widest, fm.horizontalAdvance(str(v)))
            cache[key] = widest + theme.px(22) if widest else 0
        return cache[key]

    def _fit_columns(self) -> None:
        avail = self.viewport().width()
        cols = {c.key: c for c in self.columns}
        shown = [k for k in self._wanted if k in cols and k not in self._user_hidden]
        need = sum(self._width(cols[k]) for k in shown)
        hidden: set = set()
        # 1.3.1 (C37) : dans un tableau aux colonnes choisies (Bibliothèque), une colonne cochée reste
        # affichée ; s'il manque de la place, le tableau défile horizontalement au lieu d'en masquer.
        scroll = self._layout_key is not None
        for col in sorted((cols[k] for k in shown if cols[k].priority > 0), key=lambda c: -c.priority):
            if scroll or need <= avail:
                break
            hidden.add(col.key)
            need -= self._width(col)
        overflow = scroll and need > avail
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded if overflow or scroll else Qt.ScrollBarAlwaysOff)
        self._auto_hidden = hidden
        visible = [k for k in shown if k not in hidden]
        head = self.horizontalHeader()
        # 1.3.1-rc.2 (B37) : dans un tableau aux colonnes choisies (Bibliothèque), le Titre n'est plus
        # « étiré » : il absorbait tout glissé de bord, si bien que c'était la colonne voisine qui bougeait.
        # Toutes les colonnes sont libres ; le Titre prend au départ la place restante (sauf largeur
        # choisie) et c'est la dernière colonne affichée qui comble le reste.
        head.setStretchLastSection(scroll)
        self._fitting = True
        try:
            for i, col in enumerate(self.columns):
                hide = col.key not in visible
                self.setColumnHidden(i, hide)
                if hide:
                    continue
                if col.stretch and scroll and not overflow:
                    head.setSectionResizeMode(i, QHeaderView.Interactive)
                    rest = avail - sum(self._width(cols[k]) for k in visible if k != col.key)
                    if self.fit_content and self._rows and col.key not in self._user_widths:
                        # 1.4.0-rc.4 (C150) : jamais plus large que son plus long titre ; le reste va
                        # à la dernière colonne (Source…), qui n'est plus coupée
                        rest = min(rest, max(self._content_width(col.key), theme.px(col.min_width)))
                    width = self._width(col) if col.key in self._user_widths else max(self._width(col), rest)
                    self.setColumnWidth(i, width)
                elif col.stretch and overflow:          # titre à sa largeur normale, le tableau défile
                    head.setSectionResizeMode(i, QHeaderView.Interactive)
                    self.setColumnWidth(i, max(self._width(col), theme.px(col.width)))
                elif col.stretch:
                    head.setSectionResizeMode(i, QHeaderView.Stretch)
                else:
                    head.setSectionResizeMode(i, QHeaderView.Interactive)
                    self.setColumnWidth(i, self._width(col))
            # 1.3.2-rc.2 (B39) : si la dernière colonne affichée est une colonne-bouton (Télécharger…),
            # elle ne doit pas s'élargir pour combler le reste (grand vide sans contenu à droite, Recherche) :
            # c'est le Titre qui prend la place restante, même s'il a une largeur choisie plus petite.
            last = self._last_visible_section()
            # 1.4.0-rc.2 (B61) : de même pour une dernière colonne étroite (Heure, Durée…) : pas de grande
            # colonne vide en bout de ligne (Téléchargements), le Titre prend la place.
            narrow = 0 <= last < len(self.columns) and (self.columns[last].key in ICON_COLUMNS
                                                         or (not self.columns[last].stretch
                                                             and self.columns[last].width <= 80))
            if scroll and not overflow and narrow:
                for i, col in enumerate(self.columns):
                    if col.stretch and col.key in visible:
                        others = sum(self._width(self.columns[j]) if j == last else head.sectionSize(j)
                                     for j in range(len(self.columns)) if j != i and not self.isColumnHidden(j))
                        self.setColumnWidth(i, max(head.sectionSize(i), avail - others))
                        break
        finally:
            self._fitting = False

    # ----------------------------------------------- colonnes choisies (1.2.1, C05)
    def enable_layout(self, key: str, store: Callable[[], Dict[str, Any]], save: Callable[[], None],
                      default_hidden: Sequence[str] = (), new_keys: Sequence[str] = ()) -> None:
        """Retient, pour la vue `key`, les colonnes affichées (clic droit sur l'en-tête ou bouton
        « Colonnes »), leurs largeurs (bord de l'en-tête glissé) et leur ordre (en-tête glissé, 1.3.1).
        `store()` renvoie le dictionnaire des réglages. `new_keys` : colonnes apparues après un réglage
        déjà enregistré (elles prennent leur état par défaut au lieu d'apparaître d'office)."""
        self._layout_key, self._layout_store, self._layout_save = key, store, save
        self.default_hidden = set(default_hidden)
        state = store().get(key) or {}
        if "hidden" in state:
            known = set(state.get("known") or [c.key for c in self.columns if c.key not in set(new_keys)])
            self._user_hidden = set(state["hidden"]) | {k for k in self.default_hidden if k not in known}
        else:
            self._user_hidden = set(self.default_hidden)
        self._user_widths = {k: int(v) for k, v in (state.get("widths") or {}).items() if isinstance(v, (int, float))}
        self._user_order = [k for k in (state.get("order") or []) if isinstance(k, str)]
        self.horizontalHeader().setSectionsMovable(True)
        self._apply_order()
        self._fit_columns()

    def _apply_order(self) -> None:
        """Remet les colonnes dans l'ordre choisi (les colonnes inconnues gardent leur place relative)."""
        head = self.horizontalHeader()
        keys = [c.key for c in self.columns]
        wanted = [k for k in self._user_order if k in keys] + [k for k in keys if k not in self._user_order]
        self._fitting = True
        try:
            for visual, k in enumerate(wanted):
                logical = keys.index(k)
                current = head.visualIndex(logical)
                if current != visual:
                    head.moveSection(current, visual)
        finally:
            self._fitting = False

    def column_order(self) -> List[str]:
        head = self.horizontalHeader()
        return [self.columns[head.logicalIndex(v)].key for v in range(len(self.columns))]

    def _section_moved(self, _logical: int, _old: int, _new: int) -> None:
        if self._fitting or self._layout_key is None:
            return
        self._user_order = self.column_order()
        self._store_layout()
        if self.on_columns_changed is not None:          # 1.4.3-rc.2 (C218) : colonne déplacée : vue « modifiée »
            self.on_columns_changed()

    def apply_order(self, keys: Sequence[str]) -> None:
        """1.4.3-rc.2 (C218) : ordre d'une vue ; les colonnes qu'elle ne range pas gardent leur ordre, après."""
        known = [c.key for c in self.columns]
        first = [k for k in dict.fromkeys(keys) if k in known]
        self._user_order = first + [k for k in self.column_order() if k not in set(first)]
        self._apply_order()
        self._fit_columns()
        self._store_layout()

    def columns_menu(self, global_pos: Any) -> Any:
        """Menu des colonnes (clic droit sur l'en-tête, ou bouton « Colonnes ») ; reste ouvert."""
        menu = _KeepOpenMenu(self)
        menu.addSection(t("table.columns"))
        for col in self.optional_columns():
            act = menu.addAction(col.title)
            act.setCheckable(True)
            act.setChecked(col.key not in self._user_hidden)
            act.toggled.connect(lambda on, k=col.key: self.set_column_visible(k, on))
        menu.addSeparator()
        menu.addAction(t("table.reset_columns"), self.reset_layout)
        menu.popup(global_pos)
        return menu

    def optional_columns(self) -> List[Column]:
        """Colonnes que l'utilisateur peut afficher ou masquer (pas le titre ni les icônes)."""
        return [c for c in self.columns if c.title and not c.stretch and c.key in self._wanted
                and c.key not in ICON_COLUMNS and c.key not in ("chk",)]

    def set_column_visible(self, key: str, visible: bool) -> None:
        if visible:
            self._user_hidden.discard(key)
        else:
            self._user_hidden.add(key)
        self._fit_columns()
        self._store_layout()
        if self.on_columns_changed is not None:
            self.on_columns_changed()

    def reset_layout(self) -> None:
        self._user_hidden = set(self.default_hidden)
        self._user_widths = {}
        self._user_order = []
        self._apply_order()
        self._fit_columns()
        self._store_layout()
        if self.on_columns_changed is not None:
            self.on_columns_changed()

    @property
    def user_hidden(self) -> set:
        """1.4.3 (C214) : colonnes masquées par l'utilisateur (ou par la vue choisie)."""
        return set(self._user_hidden)

    def apply_hidden(self, hidden: Any) -> None:
        """1.4.3 (C214) : colonnes d'une vue (largeurs et ordre gardés)."""
        self._user_hidden = set(hidden)
        self._fit_columns()
        self._store_layout()

    def layout_columns(self) -> List[str]:
        """1.4.3 (C214) : toutes les colonnes qu'une vue peut afficher ou masquer (N° compris, hors playlist)."""
        return [c.key for c in self.columns if c.title and not c.stretch and c.key not in ICON_COLUMNS
                and c.key not in ("chk",)]

    def _header_menu(self, pos: QPoint) -> None:
        if self._layout_key is None:
            return
        self.columns_menu(self.horizontalHeader().mapToGlobal(pos))

    def _section_resized(self, index: int, _old: int, new: int) -> None:
        if self._fitting or self._layout_key is None or not 0 <= index < len(self.columns):
            return
        col = self.columns[index]
        if new <= 0 or (col.stretch and not self.horizontalHeader().stretchLastSection()):
            return
        if index == self._last_visible_section():          # 1.3.1-rc.2 (B37) : elle comble le reste
            return
        self._user_widths[col.key] = int(round(new * 100 / max(1, theme.px(100))))
        self._store_layout()

    def _last_visible_section(self) -> int:
        head = self.horizontalHeader()
        for visual in range(head.count() - 1, -1, -1):
            logical = head.logicalIndex(visual)
            if not head.isSectionHidden(logical):
                return logical
        return -1

    def _store_layout(self) -> None:
        if self._layout_key is None or self._layout_store is None:
            return
        self._layout_store()[self._layout_key] = {
            "hidden": sorted(self._user_hidden), "widths": dict(self._user_widths),
            "order": list(self._user_order), "known": [c.key for c in self.columns]}
        if not self._save_pending and self._layout_save is not None:      # une écriture pour tout un glissé
            from PySide6.QtCore import QTimer

            self._save_pending = True

            def flush() -> None:
                self._save_pending = False
                if self._layout_save is not None:
                    self._layout_save()

            QTimer.singleShot(600, flush)

    @property
    def hidden_columns(self) -> set:
        return set(self._auto_hidden)

    # ------------------------------------------------------------------ données
    def set_rows(self, rows: Sequence[Row], reset_sort: bool = False, keep_selection: bool = True) -> None:
        selected = set(self.selected_iids()) if keep_selection else set()
        top = self.verticalScrollBar().value() if keep_selection else 0
        grew = len(str(len(rows))) != len(str(len(self._rows)))
        self._rows = {r.iid: r for r in rows}
        self._order = [r.iid for r in rows]
        self.__dict__.pop("_content_cache", None)
        if grew or self.fit_content:          # nombre de chiffres de « # » changé ; (C150) contenu nouveau
            self._fit_columns()
        if reset_sort:
            self._sort_key, self._sort_desc = None, False
        self._rebuild(selected, top)

    def append_rows(self, rows: Sequence[Row]) -> None:
        """1.4.5 (C286) : lignes ajoutées à la fin sans toucher aux autres (cases, tri, défilement, sélection)."""
        new = [r for r in rows if r.iid not in self._rows]
        if not new:
            return
        top = self.verticalScrollBar().value()
        selected = set(self.selected_iids())
        grew = len(str(len(self._rows) + len(new))) != len(str(len(self._rows)))
        for r in new:
            self._rows[r.iid] = r
            self._order.append(r.iid)
        self.__dict__.pop("_content_cache", None)
        if grew or (self.fit_content and len(self._rows) == len(new)):
            self._fit_columns()
        self._rebuild(selected, top)

    def remove_rows(self, iids: Sequence[str]) -> None:
        """1.4.3-rc.2 (B121) : lignes retirées sans tout reconstruire (tri, défilement et sélection gardés)."""
        gone = set(iids) & set(self._rows)
        if not gone:
            return
        top = self.verticalScrollBar().value()
        selected = set(self.selected_iids()) - gone
        for i in gone:
            del self._rows[i]
        self._order = [i for i in self._order if i not in gone]
        self.__dict__.pop("_content_cache", None)
        self._rebuild(selected, top)

    def show_skeleton(self, n: int = 8) -> None:
        """Chargement : le tableau est vidé et indique « Loading… » (plus de lignes factices)."""
        self._rows, self._order, self._shown = {}, [], []
        self._model.refresh()
        self._show_empty(t("common.loading"), "", "")

    def header_check_state(self) -> str:
        """1.4.0-rc.4 (C148) : état de la case d'en-tête : tout coché, rien, ou mélangé."""
        vals = [r.values.get("chk") for r in self._rows.values() if r.values.get("chk") in (CHECK_ON, CHECK_OFF)]
        if vals and all(v == CHECK_ON for v in vals):
            return CHECK_ON
        return CHECK_MIXED if any(v == CHECK_ON for v in vals) else CHECK_OFF

    def row(self, iid: str) -> Optional[Row]:
        return self._rows.get(iid)

    def _index_of(self, iid: str) -> int:
        try:
            return self._shown.index(iid)
        except ValueError:
            return -1

    def update_values(self, iid: str, **values: Any) -> None:
        row = self._rows.get(iid)
        if row is None:
            return
        row.values.update(values)
        r = self._index_of(iid)
        if r >= 0:
            self._model.dataChanged.emit(self._model.index(r, 0), self._model.index(r, len(self.columns) - 1))
        if "chk" in values:                                      # 1.4.0-rc.4 (C148) : case d'en-tête
            self._model.headerDataChanged.emit(Qt.Horizontal, 0, len(self.columns) - 1)

    def update_many(self, values: Dict[str, Dict[str, Any]]) -> None:
        """1.4.1 (C60) : nouvelles valeurs pour beaucoup de lignes d'un coup (un seul rafraîchissement), tri et
        filtre en cours conservés."""
        changed = False
        for iid, vals in values.items():
            row = self._rows.get(iid)
            if row is not None:
                row.values.update(vals)
                changed = True
        if changed:
            self.viewport().update()
            if self._sort_key in {k for v in values.values() for k in v}:
                self.refilter()

    def set_tags(self, iid: str, *tags: str) -> None:
        row = self._rows.get(iid)
        if row is None:
            return
        row.tags = tuple(tags)
        self.update_values(iid)


    COVER_PX = 30

    def _cover_for(self, row: Row) -> Any:
        key = getattr(row.data, "thumbnail_url", None)
        if not key:
            return None
        pm = self._covers.get(key)
        if pm is None and key not in self._cover_pending:
            self._cover_pending.add(key)
            from .covers import url_cover

            size = theme.px(self.COVER_PX)

            def done(img: Any, k: str = key, iid: str = row.iid) -> None:
                from shiboken6 import isValid

                from .icons import to_qpixmap

                self._cover_pending.discard(k)
                if not isValid(self):
                    return
                pix = to_qpixmap(_rounded(img, max(2, size // 8)))
                pix.setDevicePixelRatio(2.0)
                self._covers[k] = pix
                if len(self._covers) > 600:                # les plus anciennes d'abord
                    for old in list(self._covers)[:100]:
                        del self._covers[old]
                self.update_values(iid)

            self.loader.load_pil(url_cover(key), size * 2, done)
        return pm

    @property
    def count(self) -> int:
        return len(self._shown)

    @property
    def total(self) -> int:
        return len(self._rows)

    def _sel_dirty(self, *_a: Any) -> None:
        self._sel_cache = None

    def selected_iids(self) -> List[str]:
        shown = self._shown
        cache = self._sel_cache
        if cache is not None and cache[0] is shown and cache[1] == len(shown):
            return list(cache[2])
        rows: set = set()
        for rng in self.selectionModel().selection():
            rows.update(range(rng.top(), rng.bottom() + 1))
        out = [shown[r] for r in sorted(rows) if 0 <= r < len(shown)]
        self._sel_cache = (shown, len(shown), out)
        return list(out)

    def selected_rows(self) -> List[Row]:
        return [self._rows[i] for i in self.selected_iids()]

    def displayed_iids(self) -> List[str]:
        return list(self._shown)

    def visible_iids(self, margin: int = 0) -> List[str]:
        """1.4.0-rc.5 (B90) : lignes à l'écran (plus `margin` lignes au-dessus et au-dessous)."""
        if not self._shown:
            return []
        top = self.rowAt(0)
        bottom = self.rowAt(max(0, self.viewport().height() - 1))
        top = 0 if top < 0 else top
        bottom = len(self._shown) - 1 if bottom < 0 else bottom
        return self._shown[max(0, top - margin):min(len(self._shown), bottom + 1 + margin)]

    def displayed_rows(self) -> List[Row]:
        return [self._rows[i] for i in self._shown]

    def all_rows(self) -> List[Row]:
        return [self._rows[i] for i in self._order]

    def select(self, iids: Sequence[str]) -> None:
        sm = self.selectionModel()
        sm.clearSelection()
        # 1.5.1 (B170) : en plages, une seule fois (« tout sélectionner » sur 20 000 sons, puis liste relue)
        where = {iid: r for r, iid in enumerate(self._shown)} if len(iids) > 1 else {}
        found = [r for r in (where.get(i, -1) if where else self._index_of(i) for i in iids) if r >= 0]
        first = found[0] if found else None
        ranges = QItemSelection()
        start = prev = None
        for r in sorted(set(found)) + [None]:
            if prev is not None and r != prev + 1:
                ranges.append(QItemSelectionRange(self._model.index(start, 0), self._model.index(prev, 0)))
                start = r
            start, prev = (r if start is None else start), r
        if found:
            sm.select(ranges, QItemSelectionModel.Select | QItemSelectionModel.Rows)
        if first is not None:
            self.scrollTo(self._model.index(first, 0))
            sm.setCurrentIndex(self._model.index(first, 0), QItemSelectionModel.NoUpdate)

    def select_all(self) -> None:
        self.selectAll()

    def clear(self) -> None:
        self.set_rows([])

    def set_empty(self, icon: str, title: str, sub: str = "", action: Any = None,
                  actions: Optional[Sequence[Tuple[str, Callable[[], None]]]] = None) -> None:
        """État vide : dessin (icône), titre, phrase ; 1.5.0-rc.5 (C321) : `actions` = [(texte, fonction)], le premier
        bouton en principal (`action` seul reste accepté)."""
        self._empty_icon_name = icon
        self._empty_title, self._empty_sub = title, sub
        self._empty_actions = list(actions or ([action] if action else []))
        self._update_empty()

    def set_empty_text(self, text: str) -> None:
        self.set_empty("", text)

    # ------------------------------------------------------------- filtre / tri
    def set_filter(self, text: str) -> None:
        text = (text or "").strip().lower()
        if text != self._filter:
            self._filter = text
            self._rebuild(set(self.selected_iids()), 0)

    def refilter(self) -> None:
        self._rebuild(set(self.selected_iids()), 0)

    @property
    def filter_active(self) -> bool:
        return bool(self._filter) or self.row_filter is not None

    @property
    def sort_active(self) -> bool:
        return self._sort_key is not None

    @property
    def can_reorder(self) -> bool:
        return self.reorderable and not self.filter_active

    def set_sort(self, key: Optional[str], descending: bool = False) -> None:
        self._sort_key, self._sort_desc = key, descending
        self._rebuild(set(self.selected_iids()), 0)

    def _column(self, key: Optional[str]) -> Optional[Column]:
        return next((c for c in self.columns if c.key == key), None)

    def column_index(self, key: str) -> int:
        return next(i for i, c in enumerate(self.columns) if c.key == key)

    def _heading_clicked(self, section: int) -> None:
        col = self.columns[section]
        if col.on_header:
            col.on_header()
            return
        if not col.sortable:
            return
        if self._sort_key != col.key:
            self._sort_key, self._sort_desc = col.key, False
        elif not self._sort_desc:
            self._sort_desc = True
        else:
            self._sort_key, self._sort_desc = None, False
        self._rebuild(set(self.selected_iids()), 0)
        if self.on_sort_changed:
            self.on_sort_changed(self._sort_key, self._sort_desc)

    def _freeze_sort(self) -> None:
        """Le tri affiché devient l'ordre manuel (point de départ d'un réordonnancement)."""
        if self._sort_key is not None and not self.filter_active:
            self._order = list(self._shown)
            self._sort_key, self._sort_desc = None, False
            if self.on_sort_changed:
                self.on_sort_changed(None, False)

    def _visible_order(self) -> List[str]:
        ids = self._order
        if self.row_filter is not None:
            ids = [i for i in ids if self.row_filter(self._rows[i])]
        if self._filter:
            ids = [i for i in ids if self._filter in self._rows[i].search_text()]
        col = self._column(self._sort_key)
        if col is not None:
            present = [i for i in ids if _sort_value(self._rows[i], col)[0] == 0]
            empty = [i for i in ids if _sort_value(self._rows[i], col)[0] == 1]
            present.sort(key=lambda i: _sort_value(self._rows[i], col), reverse=self._sort_desc)
            ids = present + empty
        if self.parent_of is not None:
            ids = self._group_children(ids)
        return list(ids)

    def _group_children(self, ids: List[str]) -> List[str]:
        """C147 : chaque enfant juste sous son parent (ordre d'insertion) ; sans parent affiché, pas d'enfant."""
        parent = {i: self.parent_of(self._rows[i]) for i in ids}
        kept = set(ids)
        children: Dict[str, List[str]] = {}
        for i in self._order:
            p = self.parent_of(self._rows[i]) if i in kept else None
            if p is not None:
                children.setdefault(p, []).append(i)
        out: List[str] = []
        for i in ids:
            if parent[i] is None:
                out.append(i)
                out.extend(children.get(i, []))
        return out

    def _rebuild(self, selected: set, top: int) -> None:
        self._shown = self._visible_order()
        self._model.refresh()
        self.select([i for i in self._shown if i in selected]) if selected else None
        self.verticalScrollBar().setValue(top)
        self._update_empty()
        if self.__dict__.get("_flash_wait"):                  # 1.5.0-rc.5 (B150)
            self._flash_waiting()

    # ----------------------------------------------------------------- état vide
    def _show_empty(self, title: str, sub: str, icon: str = "", actions: Any = None) -> None:
        self._empty.set(icon, title, sub, actions)
        self._empty.show()
        self._place_empty()
        # 1.5.0-rc.7 (B158) : tableau tout juste montré : hauteur des boutons connue au tour suivant
        QTimer.singleShot(0, self, self._place_empty)

    def _update_empty(self) -> None:
        if self._shown:
            self._empty.hide()
            return
        title, sub, icon = self._empty_title, self._empty_sub, self._empty_icon_name
        actions = self.__dict__.get("_empty_actions") or []
        if self.filter_active and self._rows:
            title, sub, icon, actions = t("empty.filter_title"), "", "filter", []
        if title:
            self._show_empty(title, sub, icon, actions)
        else:
            self._empty.hide()

    def _place_empty(self) -> None:
        vp = self.viewport()
        w = min(vp.width() - 20, theme.px(460))
        self._empty.setFixedWidth(max(50, w))
        self._empty.setFixedHeight(self._empty.layout().heightForWidth(max(50, w))
                                   if self._empty.layout().hasHeightForWidth() else self._empty.sizeHint().height())
        self._empty.move((vp.width() - self._empty.width()) // 2,
                         max(0, int(vp.height() * 0.42) - self._empty.height() // 2))

    # ------------------------------------------------------------------ évènements
    def _selected(self) -> None:
        if self.on_select:
            self.on_select(self.selected_iids())

    def _double(self, index: QModelIndex) -> None:
        if self.on_double and 0 <= index.row() < len(self._shown):
            self.on_double(self._shown[index.row()])

    def keyPressEvent(self, e: Any) -> None:     # noqa: N802
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):
            sel = self.selected_iids()
            if sel and self.on_double:
                self.on_double(sel[0])
            return
        if e.key() == Qt.Key_Delete and self.on_delete:
            self.on_delete()
            return
        super().keyPressEvent(e)

    # ------------------------------------------------------------- 1.5.0-rc.5 (C315) : lecture au survol
    def play_rect(self, row: int) -> Any:
        """Place du bouton lecture rond de la ligne `row` (au bout de la case du titre), ou None."""
        from . import motion

        col = self.column_index("title")
        if not self.hover_play or not motion.rich() or col < 0 or self.isColumnHidden(col) or not 0 <= row < len(self._shown):
            return None
        cell = self.visualRect(self._model.index(row, col))
        d = max(theme.px(16), min(theme.px(26), cell.height() - theme.px(4)))
        from PySide6.QtCore import QRect

        return QRect(cell.right() - d - theme.px(6), cell.center().y() - d // 2, d, d)

    def hovered_row(self) -> int:
        from PySide6.QtGui import QCursor

        vp = self.viewport()
        if not vp.underMouse():
            return -1
        index = self.indexAt(vp.mapFromGlobal(QCursor.pos()))
        return index.row() if index.isValid() else -1

    def _paint_hover_play(self) -> None:
        if not self.hover_play:
            return
        row = self.hovered_row()
        rect = self.play_rect(row)
        if rect is None:
            return
        from .icons import qicon

        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.ACCENT))
        if theme.is_recoredbox():
            p.drawRoundedRect(rect, theme.px(2), theme.px(2))
        else:
            p.drawEllipse(rect)
        k = rect.width() * 0.5
        icon = qicon("play", max(8, int(k)), theme.ON_ACCENT).pixmap(int(k), int(k))
        p.drawPixmap(int(rect.center().x() - k / 2 + 1), int(rect.center().y() - k / 2), icon)
        p.end()

    def mousePressEvent(self, e: Any) -> None:   # noqa: N802
        index = self.indexAt(e.position().toPoint())
        if self.hover_play and index.isValid() and e.button() == Qt.LeftButton and self.on_double:
            rect = self.play_rect(index.row())                     # 1.5.0-rc.5 (C315) : lecture au survol
            if rect is not None and rect.contains(e.position().toPoint()):
                self.on_double(self._shown[index.row()])
                return
        if index.isValid() and e.button() == Qt.LeftButton:
            key = self.columns[index.column()].key
            if key in self._click_cols and self.on_cell_click:
                self.on_cell_click(self._shown[index.row()], key)
                return
        self._press = e.position().toPoint() if e.button() == Qt.LeftButton else None
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e: Any) -> None:    # noqa: N802
        index = self.indexAt(e.position().toPoint())               # 1.3.2 (C58) : survol des boutons
        cell = (index.row(), index.column()) if index.isValid() and self.columns[index.column()].key in ICON_COLUMNS \
            and self._rows.get(self._shown[index.row()]) is not None \
            and self._rows[self._shown[index.row()]].values.get(self.columns[index.column()].key) else None
        if cell != self._hover_cell:
            self._hover_cell = cell
            self.viewport().setCursor(Qt.PointingHandCursor if cell else Qt.ArrowCursor)
            self.viewport().update()
        if (self._press is not None and e.buttons() & Qt.LeftButton and (self.can_reorder or self.drag_out)
                and (e.position().toPoint() - self._press).manhattanLength() >= QApplication.startDragDistance()):
            ids = self.selected_iids()
            if ids:
                self._press = None
                drag = QDrag(self)
                mime = QMimeData()
                mime.setData(MIME_IDS, QByteArray(",".join(ids).encode()))
                drag.setMimeData(mime)
                self._drag_ids = ids
                try:
                    drag.exec(Qt.CopyAction | Qt.MoveAction, Qt.MoveAction)
                finally:
                    self._drag_ids = None
                    self._end_drop_hint()
                return
        super().mouseMoveEvent(e)

    # glisser-déposer interne (réordonnancement)
    def _external_files(self, e: Any) -> bool:
        """1.4.0 (C26) : fichiers de l'ordinateur glissés sur le tableau (si la vue les accepte)."""
        m = e.mimeData()
        return (self.on_files_dropped is not None and e.source() is None and m.hasUrls()
                and any(u.isLocalFile() for u in m.urls()))

    def _internal(self, e: Any) -> bool:
        """Lignes de CE tableau glissées sur lui-même (1.4.0-rc.5, B87 : aussi reconnu sans `source()`)."""
        return e.mimeData().hasFormat(MIME_IDS) and (e.source() is self or self._drag_ids is not None)

    def drop_position(self, pos: QPoint) -> Tuple[Optional[str], bool]:
        """Son devant / derrière lequel les lignes seraient posées (moitié haute : avant, basse : après)."""
        index = self.indexAt(pos)
        if index.isValid():
            rect = self.visualRect(index)
            return self._shown[index.row()], pos.y() > rect.center().y()
        return (self._shown[-1], True) if self._shown else (None, True)

    def dragEnterEvent(self, e: Any) -> None:    # noqa: N802
        if self._internal(e) or self._external_files(e):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragMoveEvent(self, e: Any) -> None:     # noqa: N802
        """1.4.0-rc.5 (B87) : plus d'appel au traitement de Qt, qui refusait l'événement après notre
        acceptation (type de données maison, lignes sans « dépôt autorisé ») : le glisser ne marchait plus."""
        if self._external_files(e):
            e.setDropAction(Qt.CopyAction)
            e.accept()
            return
        if not self._internal(e):
            e.ignore()
            return
        pos = e.position().toPoint()
        if not self.can_reorder:
            self._end_drop_hint()
            QToolTip.showText(self.viewport().mapToGlobal(pos), t("table.reorder_blocked"), self.viewport())
            e.ignore()
            return
        self._drop_at = self.drop_position(pos)
        edge = theme.px(24)
        h = self.viewport().height()
        self._scroll_step = (-theme.px(8) if pos.y() < edge else theme.px(8) if pos.y() > h - edge else 0)
        if self._scroll_step and not self._scroll_timer.isActive():
            self._scroll_timer.start()
        elif not self._scroll_step:
            self._scroll_timer.stop()
        self.viewport().update()
        e.setDropAction(Qt.CopyAction)        # jamais de suppression automatique par Qt
        e.accept()

    def dragLeaveEvent(self, e: Any) -> None:    # noqa: N802
        self._end_drop_hint()
        e.accept()

    def _auto_scroll(self) -> None:
        """Défilement près des bords pendant le glisser (Qt le faisait dans son propre traitement)."""
        bar = self.verticalScrollBar()
        if not self._scroll_step or self._drop_at is None:
            self._scroll_timer.stop()
            return
        bar.setValue(bar.value() + self._scroll_step)
        self.viewport().update()

    def _end_drop_hint(self) -> None:
        self._scroll_timer.stop()
        self._scroll_step = 0
        if self._drop_at is not None:
            self._drop_at = None
            self.viewport().update()

    def has_shine(self) -> bool:
        """1.4.1 (C141) : au moins une cellule or ou argent dans le tableau (reflet à animer). Calculé
        une fois par contenu (set_rows), jamais à chaque image."""
        rows = getattr(self, "_rows", None) or {}
        key = (id(rows), len(rows))
        if getattr(self, "_shine_key", None) != key:
            from . import theme as _th

            metal = {_th.GOLD.upper(), _th.SILVER.upper()}
            self._shine_key = key
            # 1.5.0-rc.4 (B148) : colonnes concernées, pour ne redessiner que ces cases au passage du reflet
            keys = {k[:-7] for row in list(rows.values())[:400] for k, v in (row.values or {}).items()
                    if k.endswith("__color") and isinstance(v, str) and v.upper() in metal}
            self._shine_cols = [i for i, c in enumerate(self.columns) if c.key in keys]
            self._shine = bool(self._shine_cols)
        return self._shine

    def shine_columns(self) -> List[int]:
        """1.5.0-rc.4 (B148) : colonnes (indices) qui ont des cases or ou argent."""
        return list(getattr(self, "_shine_cols", [])) if self.has_shine() else []

    def flash(self, iids: Sequence[str], arrived: Sequence[str] = ()) -> bool:
        """1.5.0 (C269) : bref flash (400 ms) des lignes qui viennent de changer ; rien sans animation permise.
        1.5.0-rc.5 (B150) : une ligne pas encore dans le tableau (liste rechargée en arrière-plan, playlist ouverte
        juste après) flashe dès son arrivée, dans les 3 s. 1.5.0-rc.5 (C315) : `arrived` = sons ajoutés : avec
        « Toutes », la ligne glisse dans la liste (bande de la couleur d'accent qui la parcourt) puis flashe."""
        import time

        from . import motion

        if not motion.enabled():
            return False
        fl = self.__dict__.get("_flashes")
        if fl is None:
            fl = self._flashes = motion.Flashes(self.viewport().update)
        new = set(arrived)
        ids = list(dict.fromkeys(list(iids) + list(arrived)))
        present = [i for i in ids if i in self._rows]
        missing = {i for i in ids if i not in self._rows}
        if missing:
            self._flash_wait = (time.monotonic(), missing, new & missing)
        glide = [i for i in present if i in new] if motion.rich() else []
        if glide:
            self._arrive(glide)
        started = fl.start([i for i in present if i not in glide]) if len(glide) < len(present) else False
        return started or bool(glide) or bool(missing)

    def _arrive(self, ids: Sequence[str]) -> None:
        """C315 : les lignes ajoutées glissent (bande qui les parcourt de gauche à droite), puis flashent."""
        from PySide6.QtCore import QTimer

        from . import motion

        ar = self.__dict__.get("_arrivals")
        if ar is None:
            ar = self._arrivals = motion.Flashes(self.viewport().update, motion.ARRIVE_MS)
        ar.start(ids)
        later = list(ids)

        def then() -> None:
            try:
                fl = self.__dict__.get("_flashes")
                if fl is not None:
                    fl.start([i for i in later if i in self._rows])
            except RuntimeError:
                pass

        QTimer.singleShot(motion.ARRIVE_MS, then)

    def _flash_waiting(self) -> None:
        """B150 : lignes attendues arrivées dans le tableau : leur flash part maintenant."""
        import time

        wait = self.__dict__.get("_flash_wait")
        if not wait:
            return
        t0, ids, new = wait
        if time.monotonic() - t0 > 3.0:
            self._flash_wait = None
            return
        here = [i for i in ids if i in self._rows]
        if not here:
            return
        self._flash_wait = None
        rest = ids - set(here)
        if rest:
            self._flash_wait = (t0, rest, new & rest)
        self.flash([i for i in here if i not in new], [i for i in here if i in new])

    def flash_level(self, iid: str) -> float:
        fl = self.__dict__.get("_flashes")
        return fl.level(iid) if fl is not None else 0.0

    def arrive_level(self, iid: str) -> float:
        ar = self.__dict__.get("_arrivals")
        return ar.level(iid) if ar is not None else 0.0

    def _paint_flashes(self) -> None:
        fl = self.__dict__.get("_flashes")
        ar = self.__dict__.get("_arrivals")
        on_f = fl is not None and fl.active()
        on_a = ar is not None and ar.active()
        if not on_f and not on_a:
            return
        from .motion import ease_out

        p = None
        width = self.viewport().width()
        for r in range(self.rowAt(0) if self.rowAt(0) >= 0 else 0, len(self._shown)):
            rect = self.visualRect(self._model.index(r, 0))
            if rect.top() > self.viewport().height():
                break
            iid = self._shown[r]
            k = fl.level(iid) if on_f else 0.0
            a = ar.level(iid) if on_a else 0.0
            if k <= 0 and a <= 0:
                continue
            if p is None:
                p = QPainter(self.viewport())
            c = QColor(theme.ACCENT)
            if a > 0:                                         # C315 : la ligne arrive (bande qui la parcourt)
                c.setAlphaF(0.32)
                p.fillRect(0, rect.top(), int(width * ease_out(1.0 - a)), rect.height(), c)
                continue
            c.setAlphaF(0.32 * k)
            p.fillRect(0, rect.top(), width, rect.height(), c)
        if p is not None:
            p.end()

    def paintEvent(self, e: Any) -> None:        # noqa: N802
        super().paintEvent(e)
        self._paint_flashes()                                  # 1.5.0 (C269)
        if self.hover_play:
            self._paint_hover_play()                           # 1.5.0-rc.5 (C315)
        if self._drop_at is None or self._drop_at[0] is None:
            return
        target, after = self._drop_at
        row = self._index_of(target)
        if row < 0:
            return
        rect = self.visualRect(self._model.index(row, 0))
        y = rect.bottom() if after else rect.top()
        p = QPainter(self.viewport())
        p.setPen(QPen(QColor(theme.ACCENT), max(2, theme.px(2))))
        p.drawLine(0, y, self.viewport().width(), y)
        p.end()

    def dropEvent(self, e: Any) -> None:         # noqa: N802
        if self._external_files(e):
            e.setDropAction(Qt.CopyAction)
            e.accept()
            self.on_files_dropped([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])
            return
        self._end_drop_hint()
        if not self._internal(e) or not self.can_reorder:
            e.ignore()
            return
        ids = bytes(e.mimeData().data(MIME_IDS)).decode().split(",")
        target, after = self.drop_position(e.position().toPoint())
        e.setDropAction(Qt.CopyAction)        # jamais de suppression automatique par Qt
        e.accept()
        if target is not None and target not in ids:
            self._drop(ids, target, after)

    def _drop(self, ids: List[str], target: str, after: bool) -> None:
        self._freeze_sort()
        moving = [i for i in self._order if i in set(ids)]
        rest = [i for i in self._order if i not in set(ids)]
        if target not in rest:
            return
        at = rest.index(target) + (1 if after else 0)
        self._order = rest[:at] + moving + rest[at:]
        self._rebuild(set(moving), self.verticalScrollBar().value())
        if self.on_reordered:
            self.on_reordered()

    def move_selected(self, delta: int) -> bool:
        """Décale la sélection d'un cran (delta = -1 haut, +1 bas). False si impossible."""
        if not self.can_reorder:
            return False
        self._freeze_sort()
        ids = set(self.selected_iids())
        if not ids:
            return False
        pos = sorted(self._order.index(i) for i in ids)
        order = self._order
        if delta < 0:
            if pos[0] == 0:
                return False
            for p in pos:
                order[p - 1], order[p] = order[p], order[p - 1]
        else:
            if pos[-1] == len(order) - 1:
                return False
            for p in reversed(pos):
                order[p + 1], order[p] = order[p], order[p + 1]
        self._rebuild(ids, self.verticalScrollBar().value())
        if self.on_reordered:
            self.on_reordered()
        return True

    # ------------------------------------------------------------- menu contextuel
    def _context(self, pos: QPoint) -> None:
        if not self.menu_builder:
            return
        index = self.indexAt(pos)
        if index.isValid() and self._shown[index.row()] not in self.selected_iids():
            self.select([self._shown[index.row()]])
        entries = self.menu_builder(self.selected_iids())
        if entries:
            popup_menu(self, entries, self.viewport().mapToGlobal(pos))


def popup_menu(widget: Any, entries: Sequence[MenuEntry], global_pos: Any) -> None:
    menu = QMenu(widget)
    _fill_menu(menu, entries)
    menu.exec(global_pos)


def _fill_menu(menu: Any, entries: Sequence[MenuEntry]) -> None:
    """(texte, action[, icône]) ; une liste à la place de l'action = sous-menu (1.4.0)."""
    for entry in entries:
        if entry is None:
            menu.addSeparator()
        elif isinstance(entry[1], (list, tuple)):
            sub = menu.addMenu(entry[0])
            if len(entry) > 2 and entry[2]:
                from .icons import qicon

                sub.setIcon(qicon(entry[2], 16, theme.DIM))
            _fill_menu(sub, entry[1])
        elif len(entry) > 2 and entry[2]:
            from .icons import qicon

            danger = entry[2] == "trash"
            menu.addAction(qicon(entry[2], 16, theme.ERR if danger else theme.DIM), entry[0], entry[1])
        else:
            menu.addAction(entry[0], entry[1])

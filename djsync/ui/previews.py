"""1.5.0-rc.2 (C288, C291, C293) : aperçus dessinés par l'app elle-même.

* `screen_preview` : une petite fenêtre DJSync (volet, titre, recherche, vrai tableau des sons, lecteur), construite
  avec les VRAIS composants et la vraie feuille de style dans un style, un fond, une couleur et un zoom donnés, puis
  photographiée. Sert au choix du style (C288) et du zoom (C291) : on voit l'interface, pas un dessin schématique.
  Couleur, fond, luminosité et langue sont ceux de l'utilisateur ; seul ce qu'on compare change.
* `wave_preview` : un même extrait de forme d'onde (synthétisé, toujours le même) dans chaque type
  (Bleu, RVB, 3 bandes), aux couleurs de Rekordbox (C293).
"""
from __future__ import annotations

import logging
import math
from typing import Any, Dict, Optional, Tuple

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QFrame, QWidget

from ..i18n import t
from . import theme

log = logging.getLogger(__name__)

# sons d'exemple (inventés) : titre, artiste, BPM, tonalité, durée
SAMPLE_TRACKS = (
    ("Midnight Signal", "Nova Avenue", "124.00", "8A", "6:12"),
    ("Paper Lanterns", "Kito Mareva", "122.00", "5A", "5:48"),
    ("Low Tide Motion", "Selma Rook", "126.00", "11B", "7:03"),
    ("Glass District", "Arlo Vance", "128.00", "2A", "6:31"),
    ("Second Sunrise", "Mira Ostend", "123.50", "9B", "5:57"),
    ("Copper Lines", "Juno Halvard", "125.00", "6A", "6:44"),
    ("Velvet Static", "Nova Avenue", "127.00", "12A", "6:05"),
)

_CACHE: Dict[Tuple[Any, ...], QPixmap] = {}


def _key(*parts: Any) -> Tuple[Any, ...]:
    return parts + (theme.CURRENT_BACKGROUND, theme.CURRENT_BRIGHTNESS, theme.CURRENT_THEME, t("tab.library"))


def screen_preview(style: Optional[str] = None, width: int = 560, height: int = 330, zoom_percent: Optional[float] = None,
                   out_width: Optional[int] = None, look: Optional[Tuple[str, str, str]] = None) -> QPixmap:
    """Photo d'une petite fenêtre DJSync dans `style` (None : style actuel), avec les couleurs `look` (fond,
    luminosité, couleur ; None : actuelles) et au zoom donné (None : actuel), `width` × `height` pixels logiques,
    réduite à `out_width` de large si demandé."""
    style = style or theme.CURRENT_STYLE
    zoom_percent = zoom_percent if zoom_percent is not None else round(theme.zoom() * 100)
    key = _key("screen", style, width, height, zoom_percent, out_width, look)
    pm = _CACHE.get(key)
    if pm is not None:
        return pm
    state = theme.snapshot()
    try:
        if look is not None:
            theme.use(style=style, background=look[0], brightness=look[1], palette=look[2], zoom_percent=zoom_percent)
        else:
            theme.use(style=style, zoom_percent=zoom_percent)
        pm = _shoot(width, height)
    except Exception:  # noqa: BLE001 - un aperçu ne doit jamais empêcher la page de s'ouvrir
        log.debug("screen preview failed", exc_info=True)
        pm = QPixmap(width, height)
        pm.fill(QColor(theme.BG))
    finally:
        theme.restore(state)
    if out_width and pm.width():
        pm = pm.scaledToWidth(int(out_width * pm.devicePixelRatio()), Qt.SmoothTransformation)
    if len(_CACHE) > 40:
        _CACHE.clear()
    _CACHE[key] = pm
    return pm


def clear_cache() -> None:
    _CACHE.clear()


def _shoot(width: int, height: int) -> QPixmap:
    from PySide6.QtGui import QFont

    from .icons import qicon
    from .logo import logo_pixmap
    from .table import Column, Row, TrackTable
    from .widgets import button, hbox, label, line_edit, panel, vbox

    root = QFrame()
    root.setObjectName("previewRoot")
    root.setStyleSheet(theme.stylesheet())
    f = QFont(root.font())
    family = theme.style_family()
    if family:
        f.setFamily(family)
    f.setPointSizeF(theme.font_pt())
    root.setFont(f)
    root.setFixedSize(width, height)
    outer = vbox(root, spacing=0)
    body = hbox(spacing=0)
    outer.addLayout(body, 1)
    # volet
    side = panel(role="sidebar")
    sl = vbox(side, margins=theme.gap(10), spacing=theme.gap(3))
    head = hbox(spacing=theme.px(6))
    from PySide6.QtWidgets import QLabel

    logo = QLabel()
    logo.setPixmap(logo_pixmap(theme.px(18), theme.ACCENT))
    head.addWidget(logo)
    head.addWidget(label("DJSync", "h2"))
    head.addStretch(1)
    sl.addLayout(head)
    sl.addSpacing(theme.px(6))
    for key, icon in (("tab.home", "home"), ("tab.search", "search"), ("tab.library", "library"),
                      ("tab.downloads", "downloads"), ("tab.settings", "settings")):
        b = button(t(key), kind="nav")
        b.setCheckable(True)
        on = key == "tab.library"
        b.setChecked(on)
        b.setIcon(qicon(icon, 18, theme.ACCENT if on else theme.DIM))
        b.setIconSize(QSize(theme.px(theme.nav_icon()), theme.px(theme.nav_icon())))
        sl.addWidget(b)
    sl.addStretch(1)
    side.setFixedWidth(theme.px(150))
    body.addWidget(side)
    # contenu
    main = QWidget()
    ml = vbox(main, margins=theme.gap(18), spacing=theme.gap(8))
    ml.addWidget(label(t("tab.library"), "title"))
    row = hbox(spacing=theme.px(6))
    row.addWidget(line_edit(t("action.search"), "search"), 1)
    row.addWidget(button(t("action.refresh"), icon="refresh"))
    row.addWidget(button(t("preview.analyse"), kind="primary", icon="wave"))
    ml.addLayout(row)
    cols = [Column("key", t("track.key"), 44, "center"), Column("title", t("track.title"), 150, stretch=True),
            Column("artist", t("track.artist"), 110), Column("bpm", t("track.bpm"), 64, "e"),
            Column("duration", t("track.duration"), 50, "e")]
    table = TrackTable(main, cols)
    rows = [Row(str(i), {"title": a, "artist": b, "bpm": c, "key": d, "duration": e})
            for i, (a, b, c, d, e) in enumerate(SAMPLE_TRACKS)]
    table.set_rows(rows)
    table.select(["1"])
    ml.addWidget(table, 1)
    body.addWidget(main, 1)
    # lecteur
    bar = panel(role="bar")
    bl = hbox(bar, margins=theme.px(8), spacing=theme.px(8))
    play = button("", icon="play", kind="primary")
    bl.addWidget(play)
    info = vbox(spacing=0)
    info.addWidget(label(SAMPLE_TRACKS[1][0]))
    info.addWidget(label(SAMPLE_TRACKS[1][1], "dim"))
    bl.addLayout(info)
    wave = QLabel()
    wave.setPixmap(wave_preview("3band", theme.px(220), theme.px(26), mirrored=True))
    bl.addWidget(wave, 1)
    if theme.is_ios():                                 # 1.5.0-rc.3 (C299) : lecteur flottant en capsule de verre
        bl.setContentsMargins(theme.px(16), theme.px(6), theme.px(16), theme.px(6))
        bar.setObjectName("previewBar")
        bar.setStyleSheet(f"#previewBar {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, "
                          f"stop:0 {theme.rgba(theme.mix(theme.BG, theme.TEXT, 0.22), 0.75)}, "
                          f"stop:1 {theme.rgba(theme.mix(theme.BG, theme.TEXT, 0.12), 0.85)}); "
                          f"border: 1px solid rgba(255, 255, 255, 0.25); border-radius: {theme.px(20)}px; }}")
        holder = hbox(margins=0)
        holder.setContentsMargins(theme.px(10), theme.px(2), theme.px(10), theme.px(8))
        holder.addWidget(bar)
        outer.addLayout(holder)
    else:
        outer.addWidget(bar)
    # 1.5.0-rc.7 (B156) : photographiée sans jamais être montrée (avant : quatre fenêtres Windows créées puis fermées
    # au démarrage, une par style ; l'image est identique)
    root.ensurePolished()
    root.layout().activate()
    pm = root.grab()
    root.deleteLater()
    return pm


# ------------------------------------------------------------------ forme d'onde (C293)
def _sample_bands(n: int) -> list:
    """Un même extrait de 4 temps (grosse caisse, basse, charleston), toujours identique : [(basses, médiums,
    aigus)] de 0 à 1 par colonne."""
    out = []
    for i in range(n):
        beat = i / max(1, n) * 4.0
        frac = beat - math.floor(beat)
        kick = math.exp(-frac * 7.0)
        off = (beat * 2 + 1.0) % 2.0
        hat = math.exp(-min(off, 2.0 - off) * 9.0) if off < 0.6 or off > 1.4 else 0.0
        wob = 0.5 + 0.5 * math.sin(i * 0.37) * math.sin(i * 0.11)
        low = 0.25 + 0.7 * kick
        mid = 0.18 + 0.35 * wob + 0.15 * kick
        high = 0.08 + 0.45 * hat + 0.1 * wob
        out.append((min(1.0, low), min(1.0, mid), min(1.0, high)))
    return out


def wave_preview(style: str, width: int, height: int, mirrored: bool = True) -> QPixmap:
    """Extrait de forme d'onde dans le type `style` (« blue », « rgb », « 3band »), comme sur les platines."""
    from ..analysis.anlz import BAND_RGB, blue_colour

    key = ("wave", style, width, height, mirrored)
    pm = _CACHE.get(key)
    if pm is not None:
        return pm
    ratio = 2.0
    pm = QPixmap(int(width * ratio), int(height * ratio))
    pm.setDevicePixelRatio(ratio)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, False)
    n = max(8, width // 2)
    col_w = width / n
    mid_y = height / 2 if mirrored else height
    half = height / 2 if mirrored else height

    def bar(x: float, amount: float, color: str) -> None:
        h = max(1.0, amount * half)
        p.setBrush(QColor(color))
        if mirrored:
            p.drawRect(QRectF(x, mid_y - h, max(1.0, col_w - 0.3), 2 * h))
        else:
            p.drawRect(QRectF(x, height - h, max(1.0, col_w - 0.3), h))

    p.setPen(Qt.NoPen)
    for i, (low, mid, high) in enumerate(_sample_bands(n)):
        x = i * col_w
        if style == "blue":
            whiteness = int(round(7 * min(1.0, high * 1.6)))
            bar(x, max(low, mid, high), blue_colour(whiteness))
        elif style == "rgb":
            tot = (low + mid + high) or 1.0
            r = int(min(255, 70 + 185 * low / tot))
            g = int(min(255, 70 + 185 * mid / tot))
            b = int(min(255, 70 + 185 * high / tot))
            bar(x, max(low, mid, high), f"#{r:02X}{g:02X}{b:02X}")
        else:                                    # 3 bandes superposées : basses, médiums, aigus
            for amount, rgb in ((low, BAND_RGB[0]), (mid * 0.85, BAND_RGB[1]), (high * 0.7, BAND_RGB[2])):
                bar(x, amount, "#%02X%02X%02X" % rgb)
    p.end()
    if len(_CACHE) > 40:
        _CACHE.clear()
    _CACHE[key] = pm
    return pm


def tint_icon(tint: str, brightness: str) -> Any:
    """1.5.0-rc.2 (C290) : pastille d'un fond (couleur de la page et d'une carte) à côté de son nom."""
    from PySide6.QtGui import QIcon

    bg, surface, _elev, border, _text, _dim, _faint = theme.background_colors(tint, brightness)
    size = 32
    pm = QPixmap(size, size)
    pm.fill(QColor(0, 0, 0, 0))
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QColor(border))
    p.setBrush(QColor(bg))
    p.drawRoundedRect(1, 1, size - 2, size - 2, 6, 6)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(surface))
    p.drawRoundedRect(size // 2, 6, size // 2 - 5, size - 12, 3, 3)
    p.end()
    return QIcon(pm)

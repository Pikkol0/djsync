"""Logo DJSync : des ondes audio (barres symétriques) dans un carré arrondi, À LA COULEUR D'ACCENT.

1.5.0 (C267, option C validée par l'auteur le 10/12) : LOGO FIXE, partout (exe, fenêtre, volet, démarrage, accueil,
site, README) : tuile pleine violet #7C5CE0, barres blanches (contraste 4,7:1). La couleur choisie ne change plus le
logo, seulement l'interface (des barres blanches sur une tuile à la couleur choisie se lisaient mal sur 30 couleurs sur
48). Le paramètre `accent` des fonctions est gardé pour la compatibilité et ignoré. Les pastilles de choix de couleur
(Paramètres, accueil, thèmes prêts) gardent l'ancien dessin (`swatch_image`, `swatch_pixmap` : tuile sombre, barres à
la couleur).
1.5.0 (C268) : `draw_logo` (QPainter) dessine le logo avec une hauteur par barre ; `AnimatedLogo` fait passer
une onde dans les 6 barres pendant un vrai chargement (démarrage, transfert), coupée en mode léger et quand le
système réduit les animations.

`logo_image(size, accent)` : image Pillow (icône de fenêtre / de l'exécutable, PNG exportés pour
chaque couleur par `tools/export_logos.py`) ; `logo_pixmap` : la même en QPixmap pour l'interface.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any, List, Tuple

if TYPE_CHECKING:  # Pillow n'est importé qu'à l'usage (démarrage plus rapide)
    from PIL import Image


# barres : (position x relative 0-1, demi-hauteur relative 0-1) -> « pulsation » symétrique
BARS: List[Tuple[float, float]] = [(0.20, 0.16), (0.32, 0.34), (0.44, 0.24), (0.56, 0.44),
                                   (0.68, 0.24), (0.80, 0.34)]
BAR_W = 0.075
BRAND = "#7C5CE0"          # 1.5.0 (C267) : couleur fixe du logo
TILE_RADIUS = 0.26


def _mix(a: str, b: str, ratio: float) -> str:
    ca = [int(a.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    cb = [int(b.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(x + (y - x) * ratio):02X}" for x, y in zip(ca, cb))


def geometry(size: float) -> Tuple[Tuple[float, float, float, float], List[Tuple[float, float, float, float]]]:
    """(carré, [barres (x0, y0, x1, y1)]) pour un logo de `size` px. Barres décalées de 0,6 % vers
    la gauche : l'ensemble paraît centré (la dernière barre est plus basse)."""
    tile = (0.0, 0.0, size, size)
    bars = []
    for x, h in BARS:
        cx = (x - 0.006) * size
        bars.append((cx - BAR_W * size / 2, (0.5 - h) * size, cx + BAR_W * size / 2, (0.5 + h) * size))
    return tile, bars


def _lum(color: str) -> float:
    def lin(v: int) -> float:
        x = v / 255
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    r, g, b = (int(color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def bar_color(_accent: str) -> str:
    """1.5.0 (C267) : barres blanches sur la tuile à l'accent (version retenue pour le logo de l'app)."""
    return "#FFFFFF"


# 1.5.0 (C268) : onde qui passe (maquette « logo retenu ») : chaque barre grandit puis revient, 80 ms de décalage
WAVE_UP = 0.32          # s pour grandir, autant pour revenir
WAVE_SHIFT = 0.08       # s de décalage d'une barre à la suivante
WAVE_REST = 1.2         # s de repos après le passage
WAVE_GAIN = (1.35, 1.35, 1.35, 1.05, 1.35, 1.35)   # la plus haute barre grandit peu (elle touche presque le bord)
WAVE_PERIOD = 2 * WAVE_UP + WAVE_SHIFT * (len(BARS) - 1) + WAVE_REST


def wave_scales(t: float) -> List[float]:
    """Hauteur relative de chaque barre à l'instant `t` (s) : 1 au repos."""
    import math

    out = []
    for i, gain in enumerate(WAVE_GAIN):
        u = (t - i * WAVE_SHIFT) % WAVE_PERIOD
        out.append(1.0 + (gain - 1.0) * math.sin(math.pi * u / (2 * WAVE_UP)) if u < 2 * WAVE_UP else 1.0)
    return out


def logo_image(size: int, accent: str = BRAND, background: str = "#1A1A20", transparent: bool = False) -> "Image.Image":
    """Logo en image (suréchantillonné x4). Pillow importé ici : l'écran de démarrage n'en a pas besoin.
    1.5.0 (C267) : tuile pleine violet fixe, barres blanches (`accent` ignoré) ; `transparent` : barres seules, en violet."""
    from PIL import Image, ImageDraw

    accent = BRAND
    k = 4
    big = size * k
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    tile, bars = geometry(big)
    if not transparent:
        d.rounded_rectangle(tile, radius=TILE_RADIUS * big, fill=accent)
    color = accent if transparent else bar_color(accent)
    for x0, y0, x1, y1 in bars:
        r = (x1 - x0) / 2
        d.rounded_rectangle((x0, y0, x1, y1), radius=r, fill=color)
    return img.resize((size, size), Image.LANCZOS)


def swatch_image(size: int, accent: str, background: str = "#1A1A20") -> "Image.Image":
    """Pastille d'une couleur (dessin d'avant la 1.5.0) : tuile sombre, barres à la couleur, léger halo."""
    from PIL import Image, ImageDraw

    k = 4
    big = size * k
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    tile, bars = geometry(big)
    d.rounded_rectangle(tile, radius=TILE_RADIUS * big, fill=background)
    glow = _mix(accent, background, 0.55)
    for i, (x0, y0, x1, y1) in enumerate(bars):
        color = accent if i % 2 == 1 else _mix(accent, "#FFFFFF", 0.18)
        r = (x1 - x0) / 2
        d.rounded_rectangle((x0 - r * 0.6, y0 - r * 0.6, x1 + r * 0.6, y1 + r * 0.6), radius=r * 1.6, fill=glow)
        d.rounded_rectangle((x0, y0, x1, y1), radius=r, fill=color)
    return img.resize((size, size), Image.LANCZOS)


def swatch_pixmap(size: int, accent: str, background: str = "#1A1A20") -> Any:
    """Pastille d'une couleur en QPixmap (choix de couleur, thèmes prêts), nette en x2."""
    from .icons import to_qpixmap

    pm = to_qpixmap(swatch_image(size * 2, accent, background))
    pm.setDevicePixelRatio(2.0)
    return pm


def draw_logo(painter: Any, x: float, y: float, size: float, accent: str = BRAND, scales: Any = None) -> None:
    """1.5.0 (C268) : logo dessiné au QPainter, chaque barre à la hauteur `scales[i]` (1 = repos) ; violet fixe (C267)."""
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QColor

    accent = BRAND
    tile, bars = geometry(size)
    painter.save()
    painter.setRenderHint(painter.RenderHint.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(accent))
    painter.drawRoundedRect(QRectF(x, y, size, size), TILE_RADIUS * size, TILE_RADIUS * size)
    painter.setBrush(QColor(bar_color(accent)))
    for i, (x0, y0, x1, y1) in enumerate(bars):
        k = scales[i] if scales else 1.0
        half = (y1 - y0) / 2 * k
        cy = (y0 + y1) / 2
        top, bottom = max(size * 0.03, cy - half), min(size * 0.97, cy + half)
        r = (x1 - x0) / 2
        painter.drawRoundedRect(QRectF(x + x0, y + top, x1 - x0, bottom - top), r, r)
    painter.restore()


def motion_allowed() -> bool:
    """1.5.0 (C268, C269) : animations permises (pas en mode léger, pas si le système réduit les animations)."""
    from . import motion

    return motion.enabled()


def logo_pixmap(size: int, accent: str = BRAND, background: str = "#1A1A20") -> Any:
    """Logo en QPixmap (barre latérale, icône de fenêtre, écran de démarrage), net en x2."""
    from .icons import to_qpixmap

    pm = to_qpixmap(logo_image(size * 2, accent, background))
    pm.setDevicePixelRatio(2.0)
    return pm


def AnimatedLogo(size: int, accent: str, parent: Any = None) -> Any:
    """1.5.0 (C268) : logo dont une onde traverse les barres tant que `start()` a été appelé ; fixe sans
    animation permise. Dessiné par le code (moins de 0,1 Mo, aucune image)."""
    from PySide6.QtCore import QElapsedTimer, QSize, QTimer
    from PySide6.QtGui import QPainter
    from PySide6.QtWidgets import QWidget

    class _Logo(QWidget):
        def __init__(self) -> None:
            super().__init__(parent)
            self.accent = accent
            self._size = size
            self.setFixedSize(QSize(size, size))
            self._clock = QElapsedTimer()
            self._timer = QTimer(self)
            self._timer.setInterval(40)
            self._timer.timeout.connect(self.update)

        def running(self) -> bool:
            return self._timer.isActive()

        def start(self) -> None:
            if not motion_allowed() or self._timer.isActive():
                return
            self._clock.start()
            self._timer.start()

        def stop(self) -> None:
            self._timer.stop()
            self.update()

        def scales(self) -> Any:
            if not self._timer.isActive():
                return None
            return wave_scales(self._clock.elapsed() / 1000.0)

        def paintEvent(self, _e: Any) -> None:  # noqa: N802
            p = QPainter(self)
            draw_logo(p, 0, 0, self._size, self.accent, self.scales())
            p.end()

    return _Logo()

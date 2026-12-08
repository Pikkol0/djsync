"""OUTIL DE DÉVELOPPEMENT : éléments dessinés des vidéos 1.4.5 (V01, version 3) : fenêtre proche de DJSync
(volet, pages Search / Library, lecteur), clé USB avec sa partie métal, platine complète vue de dessus (sans
marque), explorateur de fichiers, téléphone, horloge, fenêtre « Rekordbox » schématique.

Tout est dessiné dans un rectangle `R` (coordonnées du peintre) avec une unité `u` = R.width() / 1440 :
un plan se pense en paysage 1440 x 1080, puis se pose en petit dans la pub portrait ou en grand dans la
visite. Les répliques sont horodatées mot par mot (tools/tour_voice.word_times) : chaque chose montrée
apparaît quand son mot est prononcé.
"""
from __future__ import annotations

import math
from typing import Any, Callable, List, Optional, Sequence, Tuple

BG, SURFACE, ELEV, BORDER = "#0E0E10", "#151518", "#1C1C21", "#2A2A31"
TEXT, DIM, FAINT, INK = "#E6E6EA", "#9A9AA5", "#62626C", "#0E0E10"
GOOD, WARN, ERR = "#4CC38A", "#E9A23B", "#E5575C"
CAMELOT = ["#4DE3B5", "#6BE36B", "#B6E34D", "#E3D94D", "#F2B24D", "#F2844D", "#F25C6E", "#E35CC0", "#B45CF2",
           "#7A6BF2", "#4D8DF2", "#4DC3E3"]


def ease(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def key_color(code: str) -> str:
    n = int("".join(c for c in code if c.isdigit()) or 1)
    return CAMELOT[(n - 1) % 12]


class Words:
    """Horodatage d'une réplique : `at("BPM")` = instant (s) où le mot commence."""

    def __init__(self, text: str) -> None:
        import tour_voice

        self.text = text
        self.list = tour_voice.word_times(text)
        self.dur = tour_voice.line(text)[1]

    def at(self, word: str, n: int = 0, end: bool = False) -> float:
        want = word.lower()
        hits = [(s, e) for w, s, e in self.list if w.lower().strip(",.:;?!—'\"").startswith(want)]
        if not hits:
            raise KeyError(f"{word!r} not in {self.text!r}")
        s, e = hits[min(n, len(hits) - 1)]
        return e if end else s


class Kit:
    def __init__(self, accent: str) -> None:
        self.accent = accent

    # ------------------------------------------------------------------ bases
    def font(self, px: float, bold: bool = False) -> Any:
        from PySide6.QtGui import QFont

        f = QFont()
        f.setPixelSize(max(6, int(px)))
        f.setBold(bold)
        return f

    def text(self, p: Any, rect: Any, s: str, px: float, color: str = TEXT, bold: bool = False,
             align: Any = None) -> None:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QColor

        f = self.font(px, bold)
        p.setFont(f)
        p.setPen(QColor(color))
        flags = align if align is not None else (Qt.AlignLeft | Qt.AlignVCenter)
        if "\n" not in s and not (int(flags) & int(Qt.TextWordWrap)):  # une ligne : jamais hors de son cadre
            from PySide6.QtGui import QFontMetricsF

            s = QFontMetricsF(f).elidedText(s, Qt.ElideRight, rect.width())
        p.drawText(rect, flags, s)

    def width(self, s: str, px: float, bold: bool = False) -> float:
        from PySide6.QtGui import QFontMetricsF

        return QFontMetricsF(self.font(px, bold)).horizontalAdvance(s)

    def box(self, p: Any, rect: Any, color: str, radius: float = 10, alpha: int = 255, border: str = "",
            bw: float = 2) -> None:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QColor, QPen

        c = QColor(color)
        c.setAlpha(alpha)
        p.setBrush(c)
        p.setPen(QPen(QColor(border), bw) if border else Qt.NoPen)
        p.drawRoundedRect(rect, radius, radius)

    def arrow(self, p: Any, a: Any, b: Any, color: str, w: float, head: float = 18) -> None:
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QColor, QPen

        p.setPen(QPen(QColor(color), w, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(a, b)
        ang = math.atan2(b.y() - a.y(), b.x() - a.x())
        for s in (-1, 1):
            p.drawLine(b, QPointF(b.x() - head * math.cos(ang + s * 0.5), b.y() - head * math.sin(ang + s * 0.5)))

    def pointer(self, p: Any, x: float, y: float, u: float, click_age: float = -1) -> None:
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QColor, QPen

        if 0 <= click_age < 0.5:
            p.setPen(QPen(QColor(self.accent), 4 * u))
            p.setBrush(Qt.NoBrush)
            p.setOpacity(1 - click_age / 0.5)
            p.drawEllipse(QPointF(x, y), (10 + click_age * 80) * u, (10 + click_age * 80) * u)
            p.setOpacity(1)
        k = 1.5 * u
        pts = [(0, 0), (0, 26), (7, 19), (12, 30), (16, 28), (11, 18), (20, 18)]
        p.setPen(QPen(QColor("#111111"), 2 * u))
        p.setBrush(QColor("#FFFFFF"))
        p.drawPolygon([QPointF(x + a * k, y + b * k) for a, b in pts])

    def logo(self, p: Any, cx: float, cy: float, size: float) -> None:
        from djsync.ui.logo import logo_pixmap

        s = max(8, int(size))
        p.drawPixmap(int(cx - s / 2), int(cy - s / 2), logo_pixmap(s, self.accent))

    def chip(self, p: Any, rect: Any, code: str, u: float) -> None:
        from PySide6.QtCore import Qt

        self.box(p, rect, key_color(code), rect.height() / 2)
        self.text(p, rect, code, rect.height() * 0.62, INK, True, Qt.AlignCenter)

    def check(self, p: Any, cx: float, cy: float, r: float, color: str = GOOD) -> None:
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QColor, QPen

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawEllipse(QPointF(cx, cy), r, r)
        p.setPen(QPen(QColor("#FFFFFF"), r * 0.22, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolyline([QPointF(cx - r * 0.45, cy), QPointF(cx - r * 0.1, cy + r * 0.35),
                        QPointF(cx + r * 0.5, cy - r * 0.35)])

    # ------------------------------------------------------------------ objets
    def usb(self, p: Any, x: float, cy: float, u: float, label: str = "DEMO", clip_x: Optional[float] = None,
            shield: float = 0.0, right: bool = False) -> Any:
        """Clé USB horizontale, partie métal à gauche (bout en `x`), ou à droite avec `right`. `clip_x` : bord
        du port, la partie qui l'a passé n'est plus dessinée (la clé s'enfonce). Renvoie le rectangle du corps."""
        from PySide6.QtCore import QPointF, QRectF, Qt
        from PySide6.QtGui import QColor, QPainterPath

        if right:
            metal = QRectF(x - 70 * u, cy - 30 * u, 70 * u, 60 * u)
            body = QRectF(x - 266 * u, cy - 44 * u, 200 * u, 88 * u)
        else:
            metal = QRectF(x, cy - 30 * u, 70 * u, 60 * u)
            body = QRectF(x + 66 * u, cy - 44 * u, 200 * u, 88 * u)
        p.save()
        if clip_x is not None:
            keep = QPainterPath()
            if right:
                keep.addRect(QRectF(clip_x - 2000 * u, cy - 400 * u, 2000 * u, 800 * u))
            else:
                keep.addRect(QRectF(clip_x, cy - 400 * u, 2000 * u, 800 * u))
            p.setClipPath(keep)
        self.box(p, metal, "#C9CBD6", 6 * u)
        # les deux trous de l'embout : côte à côte en travers, près du bord extérieur (le bout de la clé)
        hx = metal.right() - 42 * u if right else metal.x() + 29 * u      # vers le milieu de l'embout, pas au bout
        for k in (0, 1):
            self.box(p, QRectF(hx, cy + (-19 + k * 25) * u, 13 * u, 13 * u), "#6E7080", 2 * u)
        self.box(p, body, self.accent, 22 * u)
        dot = body.x() + 16 * u if right else body.right() - 34 * u
        self.box(p, QRectF(dot, cy - 9 * u, 18 * u, 18 * u), "#FFFFFF", 9 * u, alpha=90)
        if label:
            lab = body.adjusted(40 * u, 0, -10 * u, 0) if right else body.adjusted(10 * u, 0, -40 * u, 0)
            self.text(p, lab, label, 30 * u, INK, True, Qt.AlignCenter)
        p.restore()
        if shield > 0:                                     # bouclier : sauvegardes
            p.setOpacity(shield)
            c = QPointF(body.center().x(), body.top() - 70 * u)
            path = QPainterPath()
            w, h = 56 * u, 66 * u
            path.moveTo(c.x(), c.y() - h / 2)
            path.lineTo(c.x() + w / 2, c.y() - h / 3)
            path.quadTo(c.x() + w / 2, c.y() + h / 3, c.x(), c.y() + h / 2)
            path.quadTo(c.x() - w / 2, c.y() + h / 3, c.x() - w / 2, c.y() - h / 3)
            path.closeSubpath()
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(GOOD))
            p.drawPath(path)
            self.check(p, c.x(), c.y(), 16 * u, GOOD)
            p.setOpacity(1)
        return body

    def laptop(self, p: Any, rect: Any, u: float, screen: Optional[Callable[[Any, Any], None]] = None) -> Any:
        from PySide6.QtCore import QRectF

        scr = QRectF(rect.x() + rect.width() * 0.1, rect.y(), rect.width() * 0.8, rect.height() * 0.82)
        self.box(p, scr, "#22222A", 12 * u, border="#3A3A46", bw=4 * u)
        inner = scr.adjusted(12 * u, 12 * u, -12 * u, -12 * u)
        self.box(p, inner, "#0B0B10", 6 * u)
        self.box(p, QRectF(rect.x(), scr.bottom() + 4 * u, rect.width(), rect.height() * 0.1), "#2A2A34", 8 * u)
        if screen is not None:
            screen(p, inner)
        return inner

    def deck(self, p: Any, R: Any, u: float, screen: Optional[Callable[[Any, Any], None]] = None,
             spin: float = 0.0, port_glow: float = 0.0) -> Tuple[Any, Any]:
        """Platine complète vue de dessus (aucune marque) : port USB en haut à gauche, écran, molette, pads,
        grand plateau, PLAY et CUE, fader de tempo. R : rectangle de la platine. Renvoie (port, écran)."""
        from PySide6.QtCore import QPointF, QRectF, Qt
        from PySide6.QtGui import QColor, QPen, QRadialGradient

        k = R.width() / 640
        self.box(p, R, "#1A1A20", 28 * k, border="#3A3A48", bw=3 * k)
        # port USB (fente sur le bord gauche, en haut)
        port = QRectF(R.x() - 4 * k, R.y() + 54 * k, 22 * k, 74 * k)
        self.box(p, port, "#050507", 4 * k, border=self.accent if port_glow > 0 else "#4A4A58",
                 bw=(2 + 3 * port_glow) * k)
        self.text(p, QRectF(R.x() + 24 * k, R.y() + 70 * k, 60 * k, 40 * k), "USB", 18 * k, DIM, True)
        # écran et molette
        scr = QRectF(R.x() + 110 * k, R.y() + 36 * k, 380 * k, 190 * k)
        self.box(p, scr, "#07070B", 10 * k, border="#2C2C3A", bw=3 * k)
        p.setPen(QPen(QColor("#4A4A58"), 4 * k))
        p.setBrush(QColor("#25252F"))
        p.drawEllipse(QPointF(R.x() + 555 * k, R.y() + 90 * k), 36 * k, 36 * k)
        self.box(p, QRectF(R.x() + 520 * k, R.y() + 150 * k, 72 * k, 34 * k), "#2A2A34", 8 * k)
        if screen is not None:
            p.save()
            p.setClipRect(scr.adjusted(4 * k, 4 * k, -4 * k, -4 * k))
            screen(p, scr.adjusted(8 * k, 8 * k, -8 * k, -8 * k))
            p.restore()
        # pads (8 couleurs)
        cols = ["#E5575C", "#F2844D", "#E3D94D", "#4CC38A", "#4DC3E3", "#4D8DF2", "#B45CF2", "#E35CC0"]
        for i, c in enumerate(cols):
            self.box(p, QRectF(R.x() + (112 + i * 48) * k, R.y() + 250 * k, 38 * k, 26 * k), c, 6 * k, alpha=200)
        # plateau
        jog = QPointF(R.x() + 300 * k, R.y() + 520 * k)
        g = QRadialGradient(jog, 200 * k)
        g.setColorAt(0, QColor("#30303C"))
        g.setColorAt(1, QColor("#16161C"))
        p.setPen(QPen(QColor("#4A4A5A"), 8 * k))
        p.setBrush(g)
        p.drawEllipse(jog, 190 * k, 190 * k)
        p.setPen(QPen(QColor(self.accent), 7 * k, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(jog.x() + 120 * k * math.sin(spin), jog.y() - 120 * k * math.cos(spin)),
                   QPointF(jog.x() + 178 * k * math.sin(spin), jog.y() - 178 * k * math.cos(spin)))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#0A0A0E"))
        p.drawEllipse(jog, 70 * k, 70 * k)
        # PLAY et CUE
        for i, (col, name) in enumerate((("#4CC38A", "PLAY"), ("#E9A23B", "CUE"))):
            c = QPointF(R.x() + 70 * k, R.y() + (800 - i * 110) * k)
            p.setPen(QPen(QColor(col), 6 * k))
            p.setBrush(QColor("#1F1F26"))
            p.drawEllipse(c, 40 * k, 40 * k)
            self.text(p, QRectF(c.x() - 40 * k, c.y() - 40 * k, 80 * k, 80 * k), name, 15 * k, col, True, Qt.AlignCenter)
        # fader de tempo
        slot = QRectF(R.x() + 560 * k, R.y() + 360 * k, 22 * k, 400 * k)
        self.box(p, slot, "#08080B", 8 * k)
        self.box(p, QRectF(slot.x() - 24 * k, slot.center().y() - 18 * k, 70 * k, 36 * k), "#5A5A68", 8 * k)
        return port, scr

    def phone(self, p: Any, R: Any, u: float) -> Any:
        from PySide6.QtCore import QRectF

        self.box(p, R, "#18181E", 30 * u, border="#3A3A48", bw=4 * u)
        self.box(p, QRectF(R.center().x() - 34 * u, R.y() + 14 * u, 68 * u, 12 * u), "#2E2E38", 6 * u)
        return R.adjusted(16 * u, 40 * u, -16 * u, -30 * u)

    def clock(self, p: Any, c: Any, r: float, ang: float, u: float, color: str = DIM) -> None:
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QColor, QPen

        p.setPen(QPen(QColor(color), 8 * u))
        p.setBrush(QColor("#16161C"))
        p.drawEllipse(c, r, r)
        p.setPen(QPen(QColor(color), 8 * u, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(c, QPointF(c.x() + r * 0.75 * math.sin(ang), c.y() - r * 0.75 * math.cos(ang)))
        p.drawLine(c, QPointF(c.x() + r * 0.45 * math.sin(ang / 12), c.y() - r * 0.45 * math.cos(ang / 12)))

    def timer(self, p: Any, c: Any, r: float, frac: float, label: str, u: float) -> None:
        from PySide6.QtCore import QRectF, Qt
        from PySide6.QtGui import QColor, QPen

        p.setPen(QPen(QColor(BORDER), 14 * u))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(c, r, r)
        p.setPen(QPen(QColor(self.accent), 14 * u, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), 90 * 16, int(-360 * 16 * max(0.0, min(1.0, frac))))
        self.text(p, QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), label, r * 0.42, TEXT, True, Qt.AlignCenter)

    def explorer(self, p: Any, R: Any, u: float, title: str, items: Sequence[Tuple[str, str]], hi: int = -1,
                 hi_a: float = 1.0) -> List[Any]:
        """Fenêtre de fichiers générique : barre de titre, volet, liste (nom, genre : dossier / appli)."""
        from PySide6.QtCore import QRectF, Qt
        from PySide6.QtGui import QColor

        self.box(p, R, "#1E1E26", 14 * u, border="#3A3A48", bw=2 * u)
        bar = QRectF(R.x(), R.y(), R.width(), 56 * u)
        self.box(p, bar, "#2A2A34", 14 * u)
        p.fillRect(QRectF(R.x(), bar.bottom() - 14 * u, R.width(), 14 * u), QColor("#2A2A34"))
        self.text(p, bar.adjusted(22 * u, 0, 0, 0), title, 24 * u, TEXT, True)
        for i, c in enumerate(("#E5575C", "#E9A23B", "#4CC38A")):
            self.box(p, QRectF(R.right() - (40 + i * 30) * u, bar.center().y() - 8 * u, 16 * u, 16 * u), c, 8 * u)
        side = QRectF(R.x(), bar.bottom(), 190 * u, R.height() - bar.height())
        p.fillRect(side.adjusted(0, 0, 0, -12 * u), QColor("#191920"))
        for i, name in enumerate(("This PC", title.split(" ")[0] if "(" in title else "Music")):
            self.text(p, QRectF(side.x() + 20 * u, side.y() + (20 + i * 46) * u, side.width(), 40 * u),
                      name, 20 * u, TEXT if i else DIM, bool(i))
        rows = []
        for i, (name, kind) in enumerate(items):
            r = QRectF(side.right() + 16 * u, side.y() + (16 + i * 64) * u, R.right() - side.right() - 32 * u, 54 * u)
            if i == hi:
                self.box(p, r, self.accent, 10 * u, alpha=int(70 * hi_a))
            ic = QRectF(r.x() + 12 * u, r.y() + 8 * u, 38 * u, 38 * u)
            if kind == "folder":
                self.box(p, QRectF(ic.x(), ic.y() + 6 * u, ic.width(), ic.height() - 8 * u), "#E9C46A", 5 * u)
                self.box(p, QRectF(ic.x(), ic.y() + 2 * u, ic.width() * 0.45, 10 * u), "#E9C46A", 3 * u)
            else:
                self.logo(p, ic.center().x(), ic.center().y(), 40 * u)
            self.text(p, QRectF(ic.right() + 16 * u, r.y(), r.width() * 0.6, r.height()), name, 24 * u, TEXT,
                      kind != "folder")
            self.text(p, QRectF(r.right() - 220 * u, r.y(), 200 * u, r.height()),
                      "File folder" if kind == "folder" else "Application", 19 * u, DIM, False,
                      Qt.AlignRight | Qt.AlignVCenter)
            rows.append(r)
        return rows

    def wave(self, p: Any, R: Any, u: float, k: float, grid: float = 1.0, cues: float = 0.0,
             head: float = -1.0, seed: int = 0) -> None:
        """Forme d'onde 3 bandes (bleu, orange, blanc) dessinée de gauche à droite, grille, hot cues A B C."""
        from PySide6.QtCore import QPointF, QRectF, Qt
        from PySide6.QtGui import QColor, QPen

        self.box(p, R, "#0A0A0E", 10 * u, border=BORDER, bw=2 * u)
        n = 150
        bw = R.width() / n
        mid = R.center().y()
        for i in range(int(n * max(0.0, min(1.0, k)))):
            x = R.x() + i * bw
            beat = (i + seed) % 6 == 0
            lo = (0.55 + 0.4 * beat) * R.height() * 0.44 * (0.75 + 0.25 * math.sin(i * 0.13 + seed))
            hi = (0.18 + 0.22 * abs(math.sin(i * 1.7 + seed))) * R.height() * 0.44
            p.fillRect(QRectF(x, mid - lo, bw * 0.75, lo * 2), QColor("#2F6FE0"))
            p.fillRect(QRectF(x, mid - lo * 0.62, bw * 0.75, lo * 1.24), QColor("#F5A623"))
            p.fillRect(QRectF(x, mid - hi * 0.5, bw * 0.75, hi), QColor("#FFFFFF"))
        if grid > 0:
            p.setOpacity(grid)
            for i in range(0, n, 12):
                x = R.x() + i * bw
                p.setPen(QPen(QColor(255, 255, 255, 170 if (i // 12) % 4 == 0 else 80), (3 if (i // 12) % 4 == 0 else 1.5) * u))
                p.drawLine(QPointF(x, R.y() + 4 * u), QPointF(x, R.bottom() - 4 * u))
            p.setOpacity(1)
        for j, (pos, col, name) in enumerate(((0.12, "#E5575C", "A"), (0.44, "#4CC38A", "B"), (0.76, "#4D8DF2", "C"))):
            a = ease((cues - j * 0.25) / 0.25)
            if a <= 0:
                continue
            x = R.x() + R.width() * pos
            p.setOpacity(a)
            tag = QRectF(x - 18 * u, R.y() - 40 * u, 36 * u, 34 * u)
            self.box(p, tag, col, 7 * u)
            self.text(p, tag, name, 20 * u, "#FFFFFF", True, Qt.AlignCenter)
            p.setPen(QPen(QColor(col), 4 * u))
            p.drawLine(QPointF(x, R.y()), QPointF(x, R.bottom()))
            p.setOpacity(1)
        if head >= 0:
            x = R.x() + R.width() * (head % 1.0)
            p.setPen(QPen(QColor("#FFFFFF"), 3 * u))
            p.drawLine(QPointF(x, R.y()), QPointF(x, R.bottom()))

    # ------------------------------------------------------------------ fenêtre DJSync
    NAV = ("Home", "Search", "Library", "Downloads", "Diagnostic", "Settings")

    def app(self, p: Any, R: Any, u: float, page: str) -> Any:
        """Fenêtre proche de DJSync : volet (logo, six destinations, bibliothèque active), lecteur en bas.
        Renvoie le rectangle du contenu."""
        from PySide6.QtCore import QPointF, QRectF, Qt
        from PySide6.QtGui import QColor

        self.box(p, R, BG, 18 * u, border=BORDER, bw=2 * u)
        side = QRectF(R.x(), R.y(), 250 * u, R.height() - 96 * u)
        p.save()
        p.setClipRect(R)
        self.box(p, side.adjusted(0, 0, 0, 20 * u), SURFACE, 18 * u)
        p.fillRect(QRectF(side.right() - 1 * u, side.y(), 1.5 * u, side.height()), QColor(BORDER))
        self.logo(p, side.x() + 40 * u, side.y() + 42 * u, 40 * u)
        self.text(p, QRectF(side.x() + 70 * u, side.y() + 20 * u, 170 * u, 44 * u), "DJSync", 26 * u, TEXT, True)
        for i, name in enumerate(self.NAV):
            on = name == page
            rr = QRectF(side.x() + 12 * u, side.y() + (88 + i * 50) * u, side.width() - 24 * u, 42 * u)
            if on:
                self.box(p, rr, self.accent, 10 * u, alpha=55)
            self.box(p, QRectF(rr.x() + 14 * u, rr.center().y() - 8 * u, 16 * u, 16 * u),
                     self.accent if on else FAINT, 4 * u, alpha=255 if on else 160)
            self.text(p, QRectF(rr.x() + 42 * u, rr.y(), rr.width(), rr.height()), name, 21 * u,
                      TEXT if on else DIM, on)
        card = QRectF(side.x() + 12 * u, side.bottom() - 120 * u, side.width() - 24 * u, 104 * u)
        self.box(p, card, ELEV, 12 * u)
        self.text(p, QRectF(card.x() + 14 * u, card.y() + 8 * u, card.width(), 26 * u), "ACTIVE LIBRARY", 14 * u,
                  FAINT, True)
        self.text(p, QRectF(card.x() + 14 * u, card.y() + 34 * u, card.width(), 30 * u), "DEMO", 22 * u,
                  self.accent, True)
        self.box(p, QRectF(card.x() + 14 * u, card.y() + 70 * u, card.width() * 0.62, 7 * u), self.accent, 3 * u)
        # lecteur
        bar = QRectF(R.x(), R.bottom() - 96 * u, R.width(), 96 * u)
        p.fillRect(QRectF(bar.x(), bar.y(), bar.width(), 1.5 * u), QColor(BORDER))
        self.box(p, QRectF(bar.x() + 14 * u, bar.y() + 14 * u, 68 * u, 68 * u), ELEV, 8 * u)
        c = QPointF(bar.center().x(), bar.y() + 38 * u)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.accent))
        p.drawEllipse(c, 22 * u, 22 * u)
        p.setBrush(QColor(INK))
        p.drawPolygon([QPointF(c.x() - 6 * u, c.y() - 10 * u), QPointF(c.x() - 6 * u, c.y() + 10 * u),
                       QPointF(c.x() + 11 * u, c.y())])
        self.box(p, QRectF(bar.center().x() - 300 * u, bar.y() + 72 * u, 600 * u, 5 * u), BORDER, 2 * u)
        p.restore()
        return QRectF(side.right() + 24 * u, R.y() + 20 * u, R.right() - side.right() - 48 * u,
                      bar.y() - R.y() - 34 * u)

    def page_title(self, p: Any, C: Any, u: float, title: str, tabs: Sequence[str] = (), tab: int = 0) -> float:
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor

        self.text(p, QRectF(C.x(), C.y(), C.width(), 50 * u), title, 36 * u, TEXT, True)
        y = C.y() + 56 * u
        x = C.x()
        for i, name in enumerate(tabs):
            w = self.width(name, 21 * u, i == tab) + 30 * u
            self.text(p, QRectF(x, y, w, 40 * u), name, 21 * u, TEXT if i == tab else DIM, i == tab)
            if i == tab:
                p.fillRect(QRectF(x - 4 * u, y + 40 * u, w - 16 * u, 3 * u), QColor(self.accent))
            x += w + 14 * u
        return y + (54 * u if tabs else 0)

    def field(self, p: Any, R: Any, u: float, text: str, placeholder: str, focus: bool) -> None:
        from PySide6.QtCore import QRectF

        self.box(p, R, SURFACE, 10 * u, border=self.accent if focus else BORDER, bw=2 * u)
        self.text(p, R.adjusted(22 * u, 0, -10 * u, 0), text or placeholder, 24 * u, TEXT if text else FAINT)
        if focus:
            x = R.x() + 22 * u + self.width(text, 24 * u)
            p.fillRect(QRectF(x + 2 * u, R.center().y() - 14 * u, 2.5 * u, 28 * u), self._qc(TEXT))

    def _qc(self, c: str) -> Any:
        from PySide6.QtGui import QColor

        return QColor(c)

    def header(self, p: Any, R: Any, u: float, cols: Sequence[Tuple[str, float]]) -> List[Tuple[float, float]]:
        """En-tête de tableau ; cols : (nom, fraction de largeur). Renvoie les colonnes (x, largeur)."""
        from PySide6.QtCore import QRectF

        out, x = [], R.x() + 14 * u
        for name, f in cols:
            w = (R.width() - 28 * u) * f
            self.text(p, QRectF(x, R.y(), w, R.height()), name, 17 * u, FAINT, True)
            out.append((x, w))
            x += w
        p.fillRect(QRectF(R.x(), R.bottom() - 1 * u, R.width(), 1.5 * u), self._qc(BORDER))
        return out

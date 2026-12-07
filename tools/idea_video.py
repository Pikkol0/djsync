"""OUTIL DE DÉVELOPPEMENT : « le principe en 60 s » (V01, version 2), dessiné : une interface simplifiée qui
ressemble à DJSync (volet, recherche, liste de sons, forme d'onde, clé USB) et une platine générique sans
marque. Même découpage en portrait (pub, tools/teaser_video.py) et en paysage (début de la visite,
tools/tour_video.py). Chaque plan commence avec sa réplique et dure au moins autant qu'elle.
"""
from __future__ import annotations

import math
from typing import Any, Callable, List, Tuple

import video_kit as vk

ease = vk._ease
ROWS = [("Low Sun", "Mira Vale", "118", "8A", "#F06292"), ("Open Window", "Mira Vale", "123", "9A", "#BA68C8"),
        ("Glasshouse", "Mira Vale & Teo Marlow", "120", "8B", "#E57373")]
PANEL, PANEL2, LINE, DIM, TEXT = "#16131F", "#1F1B2C", "#2C2740", "#8E88A8", "#FFFFFF"


class Idea:
    def __init__(self, s: vk.Studio) -> None:
        self.s = s
        self.W, self.H, self.portrait = s.W, s.H, s.portrait
        self.accent = s.accent

    # ------------------------------------------------------------------ outils de dessin
    def font(self, px: float, bold: bool = False) -> Any:
        from PySide6.QtGui import QFont

        f = QFont()
        f.setPixelSize(max(8, int(px)))
        f.setBold(bold)
        return f

    def text(self, p: Any, rect: Any, s: str, px: float, color: str = TEXT, bold: bool = False,
             align: Any = None) -> None:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QColor

        p.setFont(self.font(px, bold))
        p.setPen(QColor(color))
        p.drawText(rect, align if align is not None else (Qt.AlignLeft | Qt.AlignVCenter), s)

    def box(self, p: Any, rect: Any, color: str, radius: float = 14, alpha: int = 255, border: str = "") -> None:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QColor, QPen

        c = QColor(color)
        c.setAlpha(alpha)
        p.setBrush(c)
        p.setPen(QPen(QColor(border), 3) if border else Qt.NoPen)
        p.drawRoundedRect(rect, radius, radius)

    def header(self, p: Any, t: float, title: str, sub: str = "") -> None:
        rows = [(title, 92 if self.portrait else 76, TEXT, True)]
        if sub:
            rows.append((sub, 46 if self.portrait else 40, self.accent, True))
        self.s.text_block(p, rows, t, self.H * (0.15 if self.portrait else 0.13), gap=12, stagger=0.15)

    def stage(self) -> Any:
        """Zone de dessin sous le titre (portrait : rien dans les 20 % du bas)."""
        from PySide6.QtCore import QRectF

        if self.portrait:
            return QRectF(self.W * 0.06, self.H * 0.27, self.W * 0.88, self.H * 0.50)
        return QRectF(self.W * 0.17, self.H * 0.22, self.W * 0.66, self.H * 0.75)

    def pointer(self, p: Any, x: float, y: float, click_age: float = -1) -> None:
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QColor, QPen

        if 0 <= click_age < 0.5:
            p.setPen(QPen(QColor(self.accent), 4))
            p.setBrush(Qt.NoBrush)
            p.setOpacity(1 - click_age / 0.5)
            p.drawEllipse(QPointF(x, y), 10 + click_age * 90, 10 + click_age * 90)
            p.setOpacity(1)
        k = 1.4 if self.portrait else 1.2
        pts = [(0, 0), (0, 26), (7, 19), (12, 30), (16, 28), (11, 18), (20, 18)]
        p.setPen(QPen(QColor("#111111"), 2))
        p.setBrush(QColor("#FFFFFF"))
        p.drawPolygon([QPointF(x + a * k, y + b * k) for a, b in pts])

    def usb(self, p: Any, cx: float, cy: float, scale: float = 1.0, label: str = "") -> None:
        from PySide6.QtCore import QRectF, Qt
        from PySide6.QtGui import QColor

        w, h = 120 * scale, 64 * scale
        self.box(p, QRectF(cx - w / 2 - 34 * scale, cy - 18 * scale, 40 * scale, 36 * scale), "#C9C9D4", 4)
        self.box(p, QRectF(cx - w / 2, cy - h / 2, w, h), self.accent, 16 * scale)
        if label:
            self.text(p, QRectF(cx - w / 2, cy - h / 2, w, h), label, 20 * scale, "#15121E", True, Qt.AlignCenter)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 60))

    def deck(self, p: Any, cx: float, cy: float, scale: float, screen: Callable[[Any, Any], None] = None,
             spin: float = 0.0) -> Any:
        """Platine générique : corps, écran, plateau, deux boutons ronds (aucune marque)."""
        from PySide6.QtCore import QPointF, QRectF, Qt
        from PySide6.QtGui import QColor, QPen

        w, h = 300 * scale, 380 * scale
        body = QRectF(cx - w / 2, cy - h / 2, w, h)
        self.box(p, body, "#1B1B22", 22 * scale, border="#3A3A48")
        scr = QRectF(body.x() + 40 * scale, body.y() + 26 * scale, w - 80 * scale, 70 * scale)
        self.box(p, scr, "#0B0B10", 8 * scale, border="#2C2C3A")
        if screen is not None:
            screen(p, scr)
        jog = QPointF(cx, body.y() + 230 * scale)
        p.setPen(QPen(QColor("#4A4A5A"), 6 * scale))
        p.setBrush(QColor("#25252F"))
        p.drawEllipse(jog, 105 * scale, 105 * scale)
        p.setPen(QPen(QColor(self.accent), 6 * scale))             # repère du plateau qui tourne
        p.drawLine(QPointF(jog.x() + 50 * scale * math.sin(spin), jog.y() - 50 * scale * math.cos(spin)),
                   QPointF(jog.x() + 95 * scale * math.sin(spin), jog.y() - 95 * scale * math.cos(spin)))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#30303C"))
        p.drawEllipse(jog, 40 * scale, 40 * scale)
        for i, col in enumerate(("#3DDC84", "#FFB74D")):
            p.setBrush(QColor(col))
            p.drawEllipse(QPointF(body.x() + 34 * scale, body.bottom() - (34 + i * 44) * scale), 15 * scale, 15 * scale)
        return body

    def phone(self, p: Any, cx: float, cy: float, scale: float) -> None:
        from PySide6.QtCore import QRectF

        w, h = 150 * scale, 270 * scale
        r = QRectF(cx - w / 2, cy - h / 2, w, h)
        self.box(p, r, "#1B1B22", 22 * scale, border="#3A3A48")
        for i in range(6):
            y = r.y() + (36 + i * 36) * scale
            self.box(p, QRectF(r.x() + 18 * scale, y, 24 * scale, 24 * scale), ["#F06292", "#BA68C8", "#64B5F6",
                                                                                 "#81C784", "#FFB74D", "#E57373"][i], 5)
            self.box(p, QRectF(r.x() + 50 * scale, y + 6 * scale, (70 - (i % 3) * 12) * scale, 12 * scale), "#3A3A48", 5)

    def window(self, p: Any, r: Any) -> Tuple[Any, Any]:
        """Fenêtre simplifiée : volet avec logo et entrées, contenu. Renvoie (rect du contenu, taille de base)."""
        from PySide6.QtCore import QRectF

        from djsync.ui.logo import logo_pixmap

        u = r.width() / (680 if self.portrait else 1150)
        self.box(p, r, PANEL, 22 * u, border=LINE)
        side = QRectF(r.x(), r.y(), 190 * u, r.height())
        self.box(p, side, PANEL2, 22 * u)
        p.drawPixmap(int(side.x() + 22 * u), int(side.y() + 22 * u), logo_pixmap(int(40 * u), self.accent))
        self.text(p, QRectF(side.x() + 70 * u, side.y() + 20 * u, 120 * u, 44 * u), "DJSync", 26 * u, TEXT, True)
        for i, name in enumerate(("Home", "Search", "Library", "Downloads")):
            on = name == "Search"
            rr = QRectF(side.x() + 14 * u, side.y() + (96 + i * 56) * u, side.width() - 28 * u, 44 * u)
            if on:
                self.box(p, rr, self.accent, 12 * u, alpha=60)
            self.text(p, QRectF(rr.x() + 16 * u, rr.y(), rr.width(), rr.height()), name, 22 * u,
                      TEXT if on else DIM, on)
        content = QRectF(side.right() + 26 * u, r.y() + 24 * u, r.width() - side.width() - 52 * u, r.height() - 48 * u)
        return content, u

    def row(self, p: Any, rect: Any, u: float, i: int, appear: float, dl: float = -1, analysed: float = -1) -> None:
        """Ligne d'un son : pochette, titre, artiste ; barre de téléchargement ; BPM et tonalité."""
        from PySide6.QtCore import QRectF, Qt

        if appear <= 0:
            return
        title, artist, bpm, key, color = ROWS[i]
        p.setOpacity(appear)
        self.box(p, rect, PANEL2, 12 * u)
        art = QRectF(rect.x() + 12 * u, rect.y() + 10 * u, rect.height() - 20 * u, rect.height() - 20 * u)
        if dl >= 1:
            self.box(p, art, color, 8 * u)
        else:
            self.box(p, art, LINE, 8 * u)
        tx = art.right() + 16 * u
        self.text(p, QRectF(tx, rect.y() + 6 * u, rect.width() * 0.45, rect.height() / 2), title, 24 * u, TEXT, True)
        self.text(p, QRectF(tx, rect.center().y() - 2 * u, rect.width() * 0.45, rect.height() / 2 - 4 * u), artist,
                  19 * u, DIM)
        right = rect.right() - 16 * u
        if 0 <= dl < 1:
            bar = QRectF(right - 230 * u, rect.center().y() - 6 * u, 230 * u, 12 * u)
            self.box(p, bar, LINE, 6 * u)
            self.box(p, QRectF(bar.x(), bar.y(), bar.width() * dl, bar.height()), self.accent, 6 * u)
        elif dl < 0:
            arrow = QRectF(right - 52 * u, rect.center().y() - 22 * u, 52 * u, 44 * u)
            self.box(p, arrow, self.accent, 10 * u, alpha=200)
            self.text(p, arrow, "↓", 28 * u, "#15121E", True, Qt.AlignCenter)
        if analysed > 0:
            p.setOpacity(appear * analysed)
            chip = QRectF(right - 62 * u, rect.center().y() - 18 * u, 62 * u, 36 * u)
            self.box(p, chip, color, 18 * u)
            self.text(p, chip, key, 20 * u, "#15121E", True, Qt.AlignCenter)
            self.text(p, QRectF(right - 160 * u, rect.y(), 84 * u, rect.height()), bpm + " BPM", 21 * u, TEXT, True,
                      Qt.AlignRight | Qt.AlignVCenter)
        elif dl >= 1:
            self.text(p, QRectF(right - 220 * u, rect.y(), 220 * u, rect.height()), "✓ Downloaded", 20 * u,
                      "#81C784", True, Qt.AlignRight | Qt.AlignVCenter)
        p.setOpacity(1)

    def wave(self, p: Any, rect: Any, u: float, k: float, cues: float) -> None:
        """Forme d'onde dessinée de gauche à droite (k : 0..1), grille, trois hot cues."""
        from PySide6.QtCore import QPointF, QRectF, Qt
        from PySide6.QtGui import QColor, QPen

        self.box(p, rect, "#0D0B14", 12 * u, border=LINE)
        n = 160
        bw = rect.width() / n
        mid = rect.center().y()
        for i in range(int(n * k)):
            x = rect.x() + i * bw
            beat = i % 8 == 0
            amp = (0.85 if beat else 0.35 + 0.3 * abs(math.sin(i * 1.7))) * rect.height() * 0.42
            col = QColor("#5DA9FF") if beat else QColor("#F5A623")
            p.fillRect(QRectF(x, mid - amp, bw * 0.7, amp * 2), col)
        p.setPen(QPen(QColor(255, 255, 255, 120), 2 * u))
        for i in range(0, int(n * k), 32):
            x = rect.x() + i * bw
            p.drawLine(QPointF(x, rect.y() + 4 * u), QPointF(x, rect.bottom() - 4 * u))
        for j, (pos, col, name) in enumerate(((0.1, "#E53935", "A"), (0.4, "#43A047", "B"), (0.7, "#1E88E5", "C"))):
            a = ease((cues - j * 0.25) / 0.25)
            if a <= 0:
                continue
            x = rect.x() + rect.width() * pos
            p.setOpacity(a)
            tag = QRectF(x - 16 * u, rect.y() - 34 * u, 32 * u, 30 * u)
            self.box(p, tag, col, 6 * u)
            self.text(p, tag, name, 18 * u, TEXT, True, Qt.AlignCenter)
            p.setPen(QPen(QColor(col), 3 * u))
            p.drawLine(QPointF(x, rect.y()), QPointF(x, rect.bottom()))
            p.setOpacity(1)

    # ------------------------------------------------------------------ plans
    def plan(self, text: str, seconds: float, draw: Callable[[Any, float], None],
             sfx: List[Tuple[float, str]] = ()) -> None:
        s = self.s
        s.pace()
        s.cut(0.3)
        s.say(text)
        start = s.t
        if s.voice_len is not None:
            seconds = max(seconds, s.voice_len(text, text) + 1.2)
        s.events.append({"t": round(start, 3), "kind": "sfx", "text": "whoosh", "key": "whoosh"})
        for at, name in sfx:
            s.events.append({"t": round(start + at, 3), "kind": "sfx", "text": name, "key": name})
        s.scene(seconds, draw)

    def run(self) -> None:
        from PySide6.QtCore import QPointF, QRectF, Qt
        from PySide6.QtGui import QColor, QPen

        P = self.portrait
        st = self.stage()
        self.s.voice_over_scenes = True

        # 1 — playlist, clé, platine
        def p1(p: Any, t: float) -> None:
            self.header(p, t, "Playlist → USB → decks")
            sc = 1.45 if P else 1.0
            xs = [st.x() + st.width() * f for f in (0.13, 0.5, 0.86)]
            cy = st.center().y()
            for i, x in enumerate(xs):
                a = ease((t - 0.4 - i * 1.0) / 0.4)
                if a <= 0:
                    continue
                p.setOpacity(a)
                if i == 0:
                    self.phone(p, x, cy, sc * 0.9)
                elif i == 1:
                    self.usb(p, x, cy, sc * 1.3, "USB")
                else:
                    self.deck(p, x, cy, sc * 0.62)
                p.setOpacity(1)
                if i < 2 and t > 1.2 + i:
                    self.text(p, QRectF(x + st.width() * 0.12, cy - 40, st.width() * 0.11, 80), "→", 60, DIM, True,
                              Qt.AlignCenter)
            if t > 3.0:                                         # des sons qui voyagent de la playlist à la platine
                for k in range(5):
                    f = ((t - 3.0) * 0.45 + k / 5) % 1.0
                    x = xs[0] + (xs[2] - xs[0]) * f
                    y = cy + math.sin(f * math.pi * 2) * 18
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(["#F06292", "#BA68C8", "#64B5F6", "#81C784", "#FFB74D"][k]))
                    p.setOpacity(min(1.0, (t - 3.0) * 2) * (1 - abs(f - 0.5) * 0.8))
                    p.drawEllipse(QPointF(x, y - (70 if P else 60)), 10, 10)
                p.setOpacity(1)

        self.plan("You've got a playlist. You've got a USB drive. And a DJ set on Saturday.", 6.0, p1,
                  [(0.4, "pop"), (1.4, "pop"), (2.4, "pop")])

        # 2 — d'habitude : Rekordbox
        def p2(p: Any, t: float) -> None:
            self.header(p, t, "Without Rekordbox?")
            steps = ["Import", "Analyse", "Export", "Wait…"]
            n = len(steps)
            if P:
                w, h, gx = st.width() * 0.7, 120, 0
                rects = [QRectF(st.x() + (st.width() - w) / 2, st.y() + i * 150, w, h) for i in range(n)]
            else:
                w, h = st.width() / n - 30, 150
                rects = [QRectF(st.x() + i * (w + 40) - 20, st.center().y() - h, w, h) for i in range(n)]
            for i, (r, name) in enumerate(zip(rects, steps)):
                a = ease((t - 0.3 - i * 0.45) / 0.3)
                if a <= 0:
                    continue
                p.setOpacity(a)
                self.box(p, r, PANEL2, 20, border=LINE)
                self.text(p, r, name, 48 if P else 42, DIM, True, Qt.AlignCenter)
                p.setOpacity(1)
            if t > 2.2:                                         # horloge qui tourne
                c = QPointF(st.center().x(), st.bottom() - (110 if P else 120))
                p.setPen(QPen(QColor(DIM), 6))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(c, 70, 70)
                ang = (t - 2.2) * 4
                p.drawLine(c, QPointF(c.x() + 50 * math.sin(ang), c.y() - 50 * math.cos(ang)))
                p.drawLine(c, QPointF(c.x() + 30 * math.sin(ang / 12), c.y() - 30 * math.cos(ang / 12)))

        self.plan("Usually, getting from one to the other means going through Rekordbox.", 5.0, p2,
                  [(0.3, "pop"), (0.75, "pop"), (1.2, "pop"), (1.65, "pop")])

        # 3 — DJSync sur la clé
        def p3(p: Any, t: float) -> None:
            from djsync.ui.logo import logo_pixmap

            self.header(p, t, "DJSync", "free · lives on your USB drive")
            c = st.center()
            self.usb(p, c.x(), c.y() + 120, 2.2)
            e = ease((t - 0.4) / 0.9)
            size = int(220 if P else 200)
            y = c.y() - 120 - (1 - e) * 260
            if e >= 1:                                          # halo qui pulse
                g = 0.5 + 0.5 * math.sin((t - 1.3) * 5)
                halo = QColor(self.accent)
                halo.setAlpha(int(40 + 50 * g))
                p.setPen(Qt.NoPen)
                p.setBrush(halo)
                r = size * (0.62 + 0.06 * g)
                p.drawEllipse(QPointF(c.x(), y), r, r)
            p.setOpacity(e)
            p.drawPixmap(int(c.x() - size / 2), int(y - size / 2), logo_pixmap(size, self.accent))
            p.setOpacity(1)

        self.plan("Meet DJSync: one small, free app that lives on your USB drive.", 4.5, p3, [(1.2, "ding")])

        # fenêtre simplifiée, partagée par les plans 4 à 7
        win = QRectF(st)
        if not P:
            win = QRectF(st.x(), st.y() + 10, st.width(), st.height() - 20)

        def rows_area(content: Any, u: float) -> List[Any]:
            top = content.y() + 120 * u
            return [QRectF(content.x(), top + i * 96 * u, content.width(), 84 * u) for i in range(3)]

        def searchbar(p: Any, content: Any, u: float, typed: str, caret: bool) -> Any:
            bar = QRectF(content.x(), content.y(), content.width(), 70 * u)
            self.box(p, bar, PANEL2, 16 * u, border=self.accent if caret else LINE)
            self.text(p, QRectF(bar.x() + 24 * u, bar.y(), bar.width(), bar.height()),
                      (typed + ("|" if caret else "")) or "Search a track or paste a link", 26 * u,
                      TEXT if typed else DIM)
            return bar

        query, link = "mira vale", "open.spotify.com/playlist/saturday"

        def p4(p: Any, t: float) -> None:
            self.header(p, t, "1 · Find")
            e = ease(t / 0.6)
            p.setOpacity(e)
            p.translate(0, (1 - e) * 120)
            content, u = self.window(p, win)
            n = int(min(len(query), max(0, (t - 0.4) * 9)))
            searchbar(p, content, u, query[:n], t < 2.2)
            for i, r in enumerate(rows_area(content, u)):
                self.row(p, r, u, i, ease((t - 1.6 - i * 0.3) / 0.3))
            if t > 3.6:
                m = int(min(len(link), (t - 3.6) * 18))
                lb = QRectF(content.x(), content.bottom() - 70 * u, content.width(), 60 * u)
                self.box(p, lb, PANEL2, 14 * u, border=LINE)
                self.text(p, QRectF(lb.x() + 20 * u, lb.y(), lb.width(), lb.height()), "Link  ›  " + link[:m], 22 * u,
                          self.accent)
            p.resetTransform()
            p.setOpacity(1)

        typing = [(0.4 + i / 9, "click") for i in range(0, len(query), 3)]
        self.plan("Search for a track, or paste a playlist link from Spotify, YouTube or SoundCloud.", 6.0, p4,
                  typing + [(1.6, "pop"), (1.9, "pop"), (2.2, "pop")])

        def p5(p: Any, t: float) -> None:
            self.header(p, t, "2 · Download")
            content, u = self.window(p, win)
            searchbar(p, content, u, query, False)
            rs = rows_area(content, u)
            target = QPointF(rs[0].right() - 40 * u, rs[0].center().y())
            start = QPointF(content.center().x(), content.bottom())
            e = ease((t - 0.2) / 0.8)
            cur = QPointF(start.x() + (target.x() - start.x()) * e, start.y() + (target.y() - start.y()) * e)
            for i, r in enumerate(rs):
                dl = -1 if t < 1.3 else min(1.0, max(0.0, (t - 1.6 - i * 0.5) / 1.6))
                self.row(p, r, u, i, 1, dl)
            if 1.0 < t < 2.4:                                   # choix de playlist
                pop = QRectF(target.x() - 300 * u, target.y() + 30 * u, 290 * u, 120 * u)
                self.box(p, pop, PANEL2, 14 * u, border=self.accent)
                self.text(p, QRectF(pop.x() + 20 * u, pop.y() + 10 * u, pop.width(), 40 * u), "Add to playlist",
                          19 * u, DIM)
                self.text(p, QRectF(pop.x() + 20 * u, pop.y() + 56 * u, pop.width(), 46 * u), "☑  Saturday", 26 * u,
                          TEXT, True)
            self.pointer(p, cur.x(), cur.y(), t - 1.0)

        self.plan("DJSync downloads every track, with its title, artist and artwork, straight into your playlists.",
                  6.5, p5, [(1.0, "click"), (2.0, "click"), (3.3, "pop"), (3.8, "pop"), (4.3, "pop")])

        def p6(p: Any, t: float) -> None:
            self.header(p, t, "3 · Analyse")
            content, u = self.window(p, win)
            searchbar(p, content, u, query, False)
            rs = rows_area(content, u)
            for i, r in enumerate(rs):
                self.row(p, r, u, i, 1, 1, ease((t - 0.4 - i * 0.4) / 0.4))
            wr = QRectF(content.x(), rs[-1].bottom() + 60 * u, content.width(), content.bottom() - rs[-1].bottom() - 70 * u)
            if wr.height() > 40 * u:
                self.wave(p, wr, u, min(1.0, max(0.0, (t - 1.6) / 2.2)), max(0.0, (t - 3.6) / 1.4))
                if t > 4.2:                                     # tête de lecture qui défile
                    x = wr.x() + wr.width() * (((t - 4.2) * 0.18) % 1.0)
                    p.setPen(QPen(QColor("#FFFFFF"), 3 * u))
                    p.drawLine(QPointF(x, wr.y()), QPointF(x, wr.bottom()))

        self.plan("Then it analyses them like Rekordbox does: BPM, key, beat grid, waveforms, and cues.", 7.0, p6,
                  [(0.4, "pop"), (0.8, "pop"), (1.2, "pop"), (3.6, "pop"), (4.0, "pop"), (4.3, "pop")])

        def p7(p: Any, t: float) -> None:
            self.header(p, t, "4 · On your USB")
            content, u = self.window(p, win)
            key = QPointF(win.right() - 120 * u, win.bottom() - 110 * u) if not P else \
                QPointF(win.center().x(), win.bottom() + 120)
            rs = rows_area(content, u)
            for i, r in enumerate(rs):
                k = ease((t - 0.4 - i * 0.35) / 0.7)
                if k >= 1:
                    continue
                rr = QRectF(r.x() + (key.x() - r.center().x()) * k, r.y() + (key.y() - r.center().y()) * k,
                            r.width() * (1 - 0.8 * k), r.height() * (1 - 0.6 * k))
                p.setOpacity(1 - k * 0.7)
                self.box(p, rr, PANEL2, 12 * u, border=ROWS[i][4])
                p.setOpacity(1)
            self.usb(p, key.x(), key.y(), 1.4 if P else 1.2 * u * 1.4, "USB")
            if t > 1.9:                                         # dossier PIONEER, puis Eject ✓
                a = ease((t - 1.9) / 0.4)
                p.setOpacity(a)
                fr = QRectF(content.x(), content.y() + 60 * u, 360 * u, 90 * u)
                self.box(p, fr, PANEL2, 14 * u, border=LINE)
                self.text(p, QRectF(fr.x() + 24 * u, fr.y(), fr.width(), fr.height()), "▸  PIONEER", 28 * u, TEXT, True)
                p.setOpacity(1)
            if t > 3.0:
                done = t > 3.8
                b = QRectF(content.x(), content.y() + 190 * u, 360 * u, 80 * u)
                self.box(p, b, "#43A047" if done else self.accent, 16 * u)
                self.text(p, b, "✓  Safe to unplug" if done else "⏏  Eject", 26 * u, "#FFFFFF" if done else "#15121E",
                          True, Qt.AlignCenter)

        self.plan("Everything is written to your USB drive, in the format the decks read. No Rekordbox needed.",
                  6.5, p7, [(0.5, "pop"), (0.9, "pop"), (1.3, "pop"), (3.0, "click"), (3.8, "ding")])

        def p8(p: Any, t: float) -> None:
            self.header(p, t, "5 · Play")
            c = st.center()
            sc = 1.5 if P else 0.95

            def screen(pp: Any, scr: Any) -> None:
                if t < 1.4:
                    return
                if t < 2.6:
                    self.text(pp, scr, "Saturday", 30 * sc, self.accent, True, Qt.AlignCenter)
                    return
                n = 40
                off = int((t - 2.6) * 12)
                for i in range(n):
                    j = i + off
                    amp = (0.9 if j % 8 == 0 else 0.3 + 0.3 * abs(math.sin(j))) * scr.height() * 0.4
                    x = scr.x() + 8 + i * (scr.width() - 16) / n
                    pp.fillRect(QRectF(x, scr.center().y() - amp, 4 * sc, amp * 2),
                                QColor("#5DA9FF") if j % 8 == 0 else QColor("#F5A623"))

            spin = max(0.0, t - 2.6) * 3.4
            body = self.deck(p, c.x(), c.y() + 30, sc * 1.15, screen, spin)
            e = ease((t - 0.2) / 1.0)
            ux = body.right() + 160 - 120 * e
            self.usb(p, ux, body.y() + 60, 1.0, "USB")

        self.plan("Plug it into the decks. Your playlists are there.", 4.5, p8, [(1.2, "click"), (2.6, "ding")])

        s = self.s
        s.pace()
        s.cut(0.3)
        s.say("DJSync. Free and open source.")
        s.card(["DJSync", "Free · Open source · No account"], 4.0,
               cta="Windows · macOS · Linux — github.com/Pikkol0/djsync")
        s.pace()
        s.hold(0.8)


def run(s: vk.Studio) -> None:
    Idea(s).run()

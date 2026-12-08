"""OUTIL DE DÉVELOPPEMENT : « studio » de tournage des vidéos de présentation (portrait et paysage).

La vraie interface tourne hors écran (plateforme Qt « offscreen ») ; le studio la filme image par image
et l'incruste dans un cadre (fond, titres, légendes). Règles de lisibilité :

* le pointeur se déplace vers le VRAI widget puis le clique avec de vrais événements souris (QTest) :
  ce qu'on voit cliqué est ce qui déclenche l'action (menus, fenêtres, cases) ;
* « caméra » : recadrage doux sur la zone utile (interface agrandie) ;
* projecteur : le reste de l'interface s'assombrit autour de l'élément dont on parle ;
* panneaux de texte plein écran avant chaque partie, petit rappel de la partie, légende courte ;
* les images sont envoyées directement à FFmpeg (H.264), sans fichiers intermédiaires.
"""
from __future__ import annotations

import math
import subprocess
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

ACTIVE: Optional["Studio"] = None          # studio en cours (menus contextuels non bloquants)


def _ease(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def install_menu_patch() -> None:
    """Les menus contextuels de l'appli sont modaux (QMenu.exec) : on les ouvre sans bloquer (popup),
    pour que le studio continue à filmer et que le pointeur aille cliquer une entrée."""
    import djsync.ui.player_bar as player_bar
    import djsync.ui.table as table
    import djsync.ui.views.library_view as library_view
    import djsync.ui.widgets as widgets
    from PySide6.QtWidgets import QMenu

    def popup_menu(widget: Any, entries: Sequence[Any], global_pos: Any) -> None:
        from djsync.ui import theme
        from djsync.ui.icons import qicon

        def fill(menu: Any, entries: Sequence[Any]) -> None:
            for entry in entries:
                if entry is None:
                    menu.addSeparator()
                elif isinstance(entry[1], (list, tuple)):          # sous-menu (énergie, couleur…)
                    fill(menu.addMenu(entry[0]), entry[1])
                elif len(entry) > 2 and entry[2]:
                    danger = entry[2] == "trash"
                    menu.addAction(qicon(entry[2], 16, theme.ERR if danger else theme.DIM), entry[0], entry[1])
                else:
                    menu.addAction(entry[0], entry[1])

        menu = QMenu(widget)
        fill(menu, entries)
        menu.popup(global_pos)
        if ACTIVE is not None:
            ACTIVE.menu, ACTIVE.menu_at = menu, global_pos

    for mod in (table, library_view, widgets, player_bar):
        mod.popup_menu = popup_menu


class Studio:
    def __init__(self, app: Any, out: str, fps: int, accent: str, canvas: Tuple[int, int],
                 display: Tuple[float, float, float, float], app_size: Tuple[int, int], portrait: bool,
                 dry: bool = False, texts: Optional[Dict[str, str]] = None, lang: str = "en",
                 voice_len: Optional[Callable[[str, str], float]] = None,
                 band: Optional[Tuple[float, float, float, float]] = None, band_font: int = 40, band_rows: int = 2,
                 scene_box: Optional[Tuple[float, float, float, float]] = None,
                 words: Optional[Callable[[str], List[Tuple[str, float, float]]]] = None) -> None:
        global ACTIVE
        import shutil

        ACTIVE = self
        self.app, self.fps, self.accent, self.portrait = app, fps, accent, portrait
        self.W, self.H = canvas
        self.AW, self.AH = app_size
        self.disp = display                                   # x, y, w, h du cadre de l'appli
        self.aspect = display[3] / display[2]
        self.view = [0.0, 0.0, float(self.AW)]                # recadrage courant (x, y, largeur) en px appli
        self.target = list(self.view)
        self.cursor = (self.AW * 0.6, self.AH * 0.5)
        self.ripple: Optional[Tuple[float, float, float]] = None
        self.spot_rect: Optional[Any] = None
        self.spot_since = -10.0
        self.chapter_text = ""
        self.caption_text = ""
        self.caption_since = 0.0
        self.headline = self.subline = ""
        self.headline_since = 0.0
        self.menu: Any = None
        self.menu_at: Any = None
        self.t = 0.0
        self.n = 0
        self.last: Any = None
        self._current: Any = None
        self.fade_left = self.fade_total = 0
        self.dry = dry
        self.out = out
        self.texts = dict(texts or {})                        # textes à l'écran traduits (vidéo FR)
        self.lang = lang
        self.events: List[Dict[str, Any]] = []                # ce qui est dit, et quand (voix off, sous-titres)
        self.voice_len = voice_len                            # durée parlée d'une réplique : les plans s'allongent
        self._voice_until = 0.0
        # 1.4.5 (V01 v3) : bande de sous-titres (mot prononcé surligné), plans dessinés réduits au-dessus
        self.band, self.band_font, self.band_rows = band, band_font, band_rows
        self.scene_box = scene_box
        self.words = words
        self.sub: Optional[Tuple[float, List[Tuple[str, float, float]]]] = None
        self.subject: Optional[Any] = None                    # élément cité : doit rester entier à l'image
        self.cropped: List[str] = []
        self.overlay: Optional[Callable[[Any], None]] = None   # dessin par-dessus l'appli (coordonnées image)
        self.ghost = ""                                       # libellé glissé sous le pointeur (glisser-déposer)
        self.ffmpeg = None if dry else subprocess.Popen(
            [shutil.which("ffmpeg"), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgra",
             "-s", f"{self.W}x{self.H}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p",
             "-crf", "19", "-preset", "medium", "-movflags", "+faststart", out], stdin=subprocess.PIPE)

    # ================================================================ boucle Qt
    def pump(self, seconds: float = 0.0) -> None:
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QApplication

        end = time.time() + seconds
        while True:
            QApplication.instance().processEvents()
            QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            if time.time() >= end:
                break
            time.sleep(0.004)

    def visible_dialogs(self) -> List[Any]:
        from PySide6.QtWidgets import QApplication, QDialog

        return [w for w in QApplication.topLevelWidgets() if isinstance(w, QDialog) and w.isVisible()]

    def dialog(self, cls: Any) -> Any:
        return next((d for d in self.visible_dialogs() if isinstance(d, cls)), None)

    # ================================================================ image de l'appli
    def _dialog_pos(self, d: Any) -> Tuple[int, int]:
        return (self.AW - d.width()) // 2, max(10, (self.AH - d.height()) // 2 - 20)

    def compose_app(self) -> Any:
        from PySide6.QtCore import QPointF, QRectF, Qt
        from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen

        img = QImage(self.AW, self.AH, QImage.Format_RGB32)
        img.fill(QColor("#101014"))
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawPixmap(0, 0, self.app.grab())
        for d in self.visible_dialogs():
            x, y = self._dialog_pos(d)
            d._video_pos = (x, y)
            p.fillRect(0, 0, self.AW, self.AH, QColor(0, 0, 0, 120))
            pm = d.grab()
            p.setPen(Qt.NoPen)
            for k in range(6):
                p.setBrush(QColor(0, 0, 0, 24))
                p.drawRoundedRect(QRectF(x - k * 2, y - k * 2 + 6, pm.width() + k * 4, pm.height() + k * 4), 12, 12)
            p.drawPixmap(x, y, pm)
        if self.menu is not None and self.menu.isVisible():
            mx, my = self._menu_pos()
            pm = self.menu.grab()
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 90))
            p.drawRoundedRect(QRectF(mx + 3, my + 6, pm.width(), pm.height()), 8, 8)
            p.drawPixmap(int(mx), int(my), pm)
        # projecteur
        if self.spot_rect is not None:
            a = _ease((self.t - self.spot_since) / 0.35)
            r = self.spot_rect
            hole = QPainterPath()
            hole.addRect(QRectF(0, 0, self.AW, self.AH))
            inner = QPainterPath()
            inner.addRoundedRect(r, 10, 10)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, int(150 * a)))
            p.drawPath(hole.subtracted(inner))
            pen = QPen(QColor(self.accent), 3)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.setOpacity(a)
            p.drawRoundedRect(r, 10, 10)
            p.setOpacity(1.0)
        # clic + pointeur
        if self.ripple is not None:
            cx, cy, t0 = self.ripple
            age = self.t - t0
            if age < 0.55:
                p.setPen(QPen(QColor(self.accent), 3))
                p.setBrush(Qt.NoBrush)
                p.setOpacity(max(0.0, 1 - age / 0.55))
                p.drawEllipse(QPointF(cx, cy), 8 + age * 55, 8 + age * 55)
                p.setOpacity(1.0)
        x, y = self.cursor
        if self.ghost:                                   # 1.4.5 (V01 v3) : ce qu'on glisse suit le pointeur
            from PySide6.QtGui import QFont, QFontMetrics

            f = QFont()
            f.setPixelSize(15)
            f.setBold(True)
            gw = QFontMetrics(f).horizontalAdvance(self.ghost) + 30
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(self.accent))
            p.setOpacity(0.92)
            p.drawRoundedRect(QRectF(x + 14, y + 16, gw, 30), 8, 8)
            p.setOpacity(1.0)
            p.setFont(f)
            p.setPen(QColor("#121018"))
            p.drawText(QRectF(x + 14, y + 16, gw, 30), Qt.AlignCenter, self.ghost)
        pts = [(0, 0), (0, 22), (6, 16.5), (10.5, 26), (14, 24.5), (9.5, 15), (17, 15)]
        path = QPainterPath()
        path.moveTo(x, y)
        for dx, dy in pts[1:]:
            path.lineTo(x + dx, y + dy)
        path.closeSubpath()
        p.setPen(QPen(QColor("#111111"), 1.6))
        p.setBrush(QColor("#FFFFFF"))
        p.drawPath(path)
        p.end()
        return img

    def _menu_pos(self) -> Tuple[float, float]:
        from PySide6.QtCore import QPoint

        origin = self.app.mapToGlobal(QPoint(0, 0))
        at = self.menu_at
        x, y = at.x() - origin.x(), at.y() - origin.y()
        w, h = self.menu.sizeHint().width(), self.menu.sizeHint().height()
        x = min(x, self.AW - w - 8)
        y = min(y, self.AH - h - 8)
        return float(x), float(y)

    # ================================================================ image finale
    def _background(self, p: Any) -> None:
        from PySide6.QtGui import QColor, QLinearGradient

        g = QLinearGradient(0, 0, self.W, self.H)
        g.setColorAt(0, QColor("#121217"))
        g.setColorAt(1, QColor("#2A1F44"))
        p.fillRect(0, 0, self.W, self.H, g)

    def _pill(self, p: Any, text: str, x: float, y: float, size: int, center: bool = False,
              alpha: float = 1.0, accent_bar: bool = False, bold: bool = True) -> None:
        from PySide6.QtCore import QRectF, Qt
        from PySide6.QtGui import QColor, QFont, QFontMetrics

        f = QFont()
        f.setPixelSize(size)
        f.setBold(bold)
        w = QFontMetrics(f).horizontalAdvance(text) + size * 1.4 + (10 if accent_bar else 0)
        h = size * 2.0
        if center:
            x = (self.W - w) / 2
        p.setOpacity(alpha)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(12, 12, 16, 225))
        p.drawRoundedRect(QRectF(x, y, w, h), h / 2 if not accent_bar else 14, h / 2 if not accent_bar else 14)
        if accent_bar:
            p.setBrush(QColor(self.accent))
            p.drawRoundedRect(QRectF(x, y, 7, h), 3, 3)
        p.setFont(f)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(x + (10 if accent_bar else 0), y, w - (10 if accent_bar else 0), h), Qt.AlignCenter, text)
        p.setOpacity(1.0)

    def frame(self) -> None:
        if self.dry:                                     # répétition : pas d'image, mais le temps réel passe
            self.pump(1 / self.fps)
            self.n += 1
            self.t += 1 / self.fps
            return
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath

        app_img = self.compose_app()
        img = QImage(self.W, self.H, QImage.Format_RGB32)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        self._background(p)
        self.view = [v + (t - v) * 0.16 for v, t in zip(self.view, self.target)]
        vx, vy, vw = self.view
        dx, dy, dw, dh = self.disp
        framed = (dw, dh) != (self.W, self.H) and self.band is None
        if framed:
            glow = QColor(self.accent)
            glow.setAlpha(7)
            p.setPen(QColor(0, 0, 0, 0))
            p.setBrush(glow)
            for k in range(10, 0, -1):
                p.drawRoundedRect(QRectF(dx - k * 6, dy - k * 6, dw + k * 12, dh + k * 12), 40, 40)
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(dx, dy, dw, dh), 26 if self.portrait else 18, 26 if self.portrait else 18)
            p.save()
            p.setClipPath(clip)
        p.drawImage(QRectF(dx, dy, dw, dh), app_img, QRectF(vx, vy, vw, vw * self.aspect))
        if framed:
            p.restore()
        self._check_subject()
        if self.overlay is not None:
            self.overlay(p)
        # rappel de la partie + légende
        if self.chapter_text and self.band is not None:
            self._chapter_tag(p)
        elif self.chapter_text:
            if self.portrait:
                self._pill(p, self.chapter_text, 0, 120, 40, center=True)
            else:
                self._pill(p, self.chapter_text, dx, (dy - 52) / 2, 26)
        if self.headline:                                # 1.4.5 (V01) : gros texte de la pub, en haut
            a = _ease((self.t - self.headline_since) / 0.25)
            self.text_block(p, [(self.headline, 84, "#FFFFFF", True)] +
                            ([(self.subline, 44, self.accent, True)] if self.subline else []),
                            self.t - self.headline_since, dy * 0.6 + (1 - a) * 10, gap=10, stagger=0.2)
        if self.caption_text:
            a = _ease((self.t - self.caption_since) / 0.3)
            if self.portrait:
                self._pill(p, self.caption_text, 0, dy + dh + 50 + (1 - a) * 20, 38, center=True, alpha=a,
                           bold=False)
            else:
                self._pill(p, self.caption_text, dx, dy + dh + (self.H - dy - dh - 60) / 2 + (1 - a) * 12, 30,
                           alpha=a, accent_bar=True, bold=False)
        self.draw_band(p)
        p.end()
        self._emit(img)

    # ================================================================ 1.4.5 (V01 v3) : sous-titres, chapitre
    def _chapter_tag(self, p: Any) -> None:
        """Nom du chapitre, petit, en haut à gauche, par-dessus l'image."""
        from PySide6.QtCore import QRectF, Qt
        from PySide6.QtGui import QColor, QFont, QFontMetrics

        f = QFont()
        f.setPixelSize(24)
        f.setBold(True)
        w = QFontMetrics(f).horizontalAdvance(self.chapter_text) + 46
        r = QRectF(14, 12, w, 44)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(10, 10, 14, 215))
        p.drawRoundedRect(r, 12, 12)
        p.setBrush(QColor(self.accent))
        p.drawRoundedRect(QRectF(r.x() + 12, r.y() + 12, 6, 20), 3, 3)
        p.setFont(f)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(r.adjusted(28, 0, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, self.chapter_text)

    def draw_band(self, p: Any) -> None:
        """Bande de sous-titres : la réplique en cours, le mot prononcé surligné (déjà dits en blanc, à venir
        en gris). Une longue réplique est montrée par pages de `band_rows` lignes."""
        if self.band is None:
            return
        from PySide6.QtCore import QRectF, Qt
        from PySide6.QtGui import QColor, QFont, QFontMetrics

        bx, by, bw, bh = self.band
        if (bw, bh) != (0, 0) and bx == 0 and bw == self.W:
            p.fillRect(QRectF(bx, by, bw, bh), QColor("#0A0A0D"))
            p.fillRect(QRectF(bx, by, bw, 2), QColor(255, 255, 255, 18))
        if self.sub is None:
            return
        t0, words = self.sub
        rel = self.t - t0
        if not words or rel > words[-1][2] + 0.35:
            return
        f = QFont()
        f.setPixelSize(self.band_font)
        f.setBold(True)
        fm = QFontMetrics(f)
        space = fm.horizontalAdvance(" ")
        maxw = bw - 2 * self.band_font
        rows: List[List[int]] = [[]]
        width = 0.0
        for i, (w, _s, _e) in enumerate(words):
            ww = fm.horizontalAdvance(w)
            if rows[-1] and width + space + ww > maxw:
                rows.append([])
                width = 0.0
            width += (space if rows[-1] else 0) + ww
            rows[-1].append(i)
        cur = max([i for i, (_w, s, _e) in enumerate(words) if s <= rel] or [0])
        pages = [rows[k:k + self.band_rows] for k in range(0, len(rows), self.band_rows)]
        page = next(pg for pg in pages if any(cur in r for r in pg))
        lh = fm.height() * 1.18
        y = by + (bh - lh * len(page)) / 2
        p.setFont(f)
        for r in page:
            total = sum(fm.horizontalAdvance(words[i][0]) for i in r) + space * (len(r) - 1)
            x = bx + (bw - total) / 2
            for i in r:
                w, s, e = words[i]
                ww = fm.horizontalAdvance(w)
                if i == cur and rel <= e + 0.25:
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(self.accent))
                    p.drawRoundedRect(QRectF(x - 8, y + 2, ww + 16, lh - 4), 10, 10)
                    p.setPen(QColor("#121018"))
                else:
                    p.setPen(QColor("#FFFFFF") if s <= rel else QColor("#8C8C9C"))
                p.drawText(QRectF(x, y, ww + 2, lh), Qt.AlignLeft | Qt.AlignVCenter, w)
                x += ww + space
            y += lh

    def _check_subject(self) -> None:
        """L'élément cité doit tenir entier dans le cadre visé (vérifié quand la caméra est arrivée)."""
        if self.subject is None:
            return
        vx, vy, vw = self.target
        if any(abs(a - b) > 2 for a, b in zip(self.view, self.target)):
            return
        from PySide6.QtCore import QRectF

        r = self.subject.intersected(QRectF(0, 0, self.AW, self.AH))      # la marge hors de l'appli ne compte pas
        vh = vw * self.aspect
        if r.left() < vx - 1 or r.top() < vy - 1 or r.right() > vx + vw + 1 or r.bottom() > vy + vh + 1:
            msg = f"t={self.t:.1f}s element {int(r.width())}x{int(r.height())} cut by the frame"
            if not self.cropped or self.cropped[-1].split(" ", 1)[1] != msg.split(" ", 1)[1]:
                self.cropped.append(msg)
                print("  [studio] CROP", msg, flush=True)

    def show(self, widget: Any = None, local: Any = None, margin: float = 70, min_w: float = 0.0,
             rect: Any = None, now: bool = False, dy: float = 0.5) -> None:
        """Zoom qui part du rectangle de l'élément cité (avec une marge) : l'élément reste entier."""
        r = rect if rect is not None else self.rect_of(widget, local)
        w = max(r.width() + 2 * margin, (r.height() + 2 * margin) / self.aspect, min_w or self.AW * 0.5)
        w = min(w, self.AW, self.AH / self.aspect)
        h = w * self.aspect
        self.zoom(r.center().x() - w / 2, r.center().y() - h * dy, w, now)
        x, y, w = self.target
        h = w * self.aspect
        if r.top() < y:                                   # recentre si le placement demandé coupe l'élément
            self.zoom(x, r.top() - margin, w, now)
        elif r.bottom() > y + h:
            self.zoom(x, r.bottom() + margin - h, w, now)
        self.subject = r

    def to_canvas(self, r: Any) -> Any:
        """Rectangle de l'appli (px appli) dans l'image finale, selon le cadrage courant."""
        from PySide6.QtCore import QRectF

        vx, vy, vw = self.view
        dx, dy, dw, _dh = self.disp
        k = dw / vw
        return QRectF(dx + (r.x() - vx) * k, dy + (r.y() - vy) * k, r.width() * k, r.height() * k)

    def drag(self, src: Any, src_local: Any, dst: Any, dst_local: Any, label: str,
             drop: Callable[[], None], after: float = 0.6) -> None:
        """Glisser-déposer filmé : appui sur la source, l'élément suit le pointeur jusqu'à la cible, dépôt
        (l'action réelle `drop` est faite au lâcher)."""
        x, y = self.point(src, src_local)
        self.hold(0.15)
        self.ripple = (x, y, self.t)
        self.sfx("click")
        self.ghost = label
        r = self.rect_of(dst, dst_local)
        self.follow(r.center().x(), r.center().y())
        self.move_to(r.center().x() - 2, r.center().y() - 2, 0.9)
        self.hold(0.2)
        self.ghost = ""
        self.ripple = (*self.cursor, self.t)
        self.sfx("pop")
        drop()
        self.pump(0.05)
        self.hold(after)

    def word_time(self, word: str, n: int = 0) -> Optional[float]:
        """Instant (s, temps de la vidéo) où `word` commence dans la réplique en cours."""
        if self.sub is None:
            return None
        t0, words = self.sub
        want = word.lower()
        hits = [s for w, s, _e in words if w.lower().strip(",.:;?!—'\"").startswith(want)]
        return t0 + hits[min(n, len(hits) - 1)] if hits else None

    def until(self, word: str, n: int = 0, offset: float = 0.0) -> None:
        """Attend que `word` (début du mot) soit prononcé dans la réplique en cours : l'action qui suit se voit
        au moment où elle est dite."""
        if self.sub is None:
            return
        t0, words = self.sub
        want = word.lower()
        hits = [s for w, s, _e in words if w.lower().strip(",.:;?!—'\"").startswith(want)]
        if not hits:
            print(f"  [studio] word not found: {word!r}", flush=True)
            return
        at = t0 + hits[min(n, len(hits) - 1)] + offset
        if self.t < at:
            self.hold(at - self.t)

    def wait_quiet(self, cond: Callable[[], bool], timeout: float = 30.0, fade: float = 0.25) -> None:
        """Attente coupée au montage : l'appli travaille sans être filmée, puis fondu court."""
        end = time.time() + timeout
        while not cond() and time.time() < end:
            self.pump(0.03)
        self.cut(fade)

    def _emit(self, img: Any) -> None:
        from PySide6.QtGui import QPainter

        if self.dry:
            self.n += 1
            self.t += 1 / self.fps
            return
        if self.fade_left and self.last is not None:
            p = QPainter(img)
            p.setOpacity(self.fade_left / self.fade_total)
            p.drawImage(0, 0, self.last)
            p.end()
            self.fade_left -= 1
        self.ffmpeg.stdin.write(bytes(img.constBits()))
        self.n += 1
        self.t += 1 / self.fps
        self._current = img

    def hold(self, seconds: float) -> None:
        for _ in range(max(1, int(round(seconds * self.fps)))):
            self.pump(0.0)
            self.frame()

    def wait_until(self, cond: Callable[[], bool], timeout: float = 8.0) -> None:
        """Filme tant que la condition n'est pas vraie (chargement, téléchargement…)."""
        end = time.time() + timeout
        t0 = self.t
        while not cond() and time.time() < end:
            self.pump(0.02)
            self.frame()
        if self.t - t0 > 2.5:
            print(f"  [studio] waited {self.t - t0:.1f} s at t={self.t:.1f}", flush=True)

    def cut(self, fade: float = 0.35) -> None:
        self.last = self._current
        self.fade_total = self.fade_left = max(1, int(fade * self.fps)) if fade else 0

    # ================================================================ textes
    def tr(self, text: str) -> str:
        """Texte affiché, dans la langue de la vidéo (table `texts`, sinon tel quel)."""
        return self.texts.get(text, text)

    def ui(self, text: str) -> str:
        """Libellé d'un bouton / d'une entrée de menu de l'appli (écrit en anglais dans les scénarios)
        dans la langue de l'interface filmée : clé retrouvée dans les textes anglais."""
        if self.lang == "en" or not text:
            return text
        from djsync.i18n import en, t

        hits = [(len(v), k) for k, v in en.STRINGS.items() if "{" not in v and (v == text or v.startswith(text))]
        if hits:
            return t(min(hits)[1])
        # libellé avec paramètre (« Copy to {target} ») : début fixe du texte traduit
        stems = [(len(v), k) for k, v in en.STRINGS.items()
                 if "{" in v and v.split("{")[0].strip() and text.startswith(v.split("{")[0].strip())]
        if stems:
            from djsync.i18n import fr

            return fr.STRINGS[max(stems)[1]].split("{")[0].strip() if self.lang == "fr" else text
        return text

    def scene_pace(self, seconds: float) -> float:
        """1.4.5 (V01) : plan dessiné. Par défaut il attend la fin de la réplique précédente ; avec
        `voice_over_scenes`, il commence tout de suite (sous la réplique en cours) et dure au moins autant qu'elle."""
        if getattr(self, "voice_over_scenes", False):
            if self.voice_len is not None:
                seconds = max(seconds, self._voice_until - self.t)
            return seconds
        self.pace()
        return seconds

    def pace(self) -> None:
        """Vidéo avec voix off : avant un nouveau texte, laisse finir la réplique précédente."""
        if self.voice_len is not None and self.t < self._voice_until:
            self.hold(self._voice_until - self.t)

    def say(self, text: str, kind: str = "say", key: str = "") -> None:
        """Note une réplique de la voix off à l'instant courant (sans rien afficher)."""
        if text:
            self.events.append({"t": round(self.t, 3), "kind": kind, "text": text, "key": key or text})
            if self.voice_len is not None:
                self._voice_until = self.t + 0.3 + self.voice_len(key or text, text)
            if kind == "say" and self.words is not None:
                self.sub = (self.t, self.words(text))

    def sfx(self, name: str) -> None:
        """1.4.5 (V01) : bruitage discret à cet instant (clic, souffle, pop, ding), mixé par tools/tour_voice.py."""
        self.events.append({"t": round(self.t, 3), "kind": "sfx", "text": name, "key": name})

    def chapter(self, text: str) -> None:
        self.chapter_text = self.tr(text)

    def head(self, text: str, sub: str = "") -> None:
        """Gros texte au-dessus de l'appli (pub portrait, sans voix)."""
        if (text, sub) != (self.headline, self.subline):
            self.headline, self.subline, self.headline_since = text, sub, self.t

    def caption(self, text: str) -> None:
        shown = self.tr(text)
        if shown != self.caption_text:
            if shown:
                self.pace()
            self.caption_text = shown
            self.caption_since = self.t
            self.say(shown, "caption", text)

    # ================================================================ caméra
    def zoom(self, x: float = 0, y: float = 0, w: Optional[float] = None, now: bool = False) -> None:
        self.subject = None
        w = float(w or self.AW)
        w = min(w, self.AW, self.AH / self.aspect)
        h = w * self.aspect
        x = max(0.0, min(float(x), self.AW - w))
        y = max(0.0, min(float(y), self.AH - h))
        self.target = [x, y, w]
        if now:
            self.view = list(self.target)

    def full(self, now: bool = False) -> None:
        self.zoom(0, 0, None, now)

    def focus(self, widget: Any, w: float, now: bool = False, dy: float = 0.3) -> None:
        """Cadre de largeur w centré sur le widget (dy : place verticale du widget dans le cadre)."""
        r = self.rect_of(widget)
        h = w * self.aspect
        self.zoom(r.center().x() - w / 2, r.center().y() - h * dy, w, now)

    # ================================================================ géométrie
    def rect_of(self, widget: Any, local: Any = None) -> Any:
        """Rectangle (coordonnées de l'image de l'appli) d'un widget, ou d'un rectangle `local` du widget."""
        from PySide6.QtCore import QPoint, QRectF
        from PySide6.QtWidgets import QDialog, QMenu

        r = local if local is not None else widget.rect()
        win = widget.window()
        if isinstance(win, QMenu):
            mx, my = self._menu_pos()
            tl = widget.mapTo(win, r.topLeft())
            return QRectF(mx + tl.x(), my + tl.y(), r.width(), r.height())
        if isinstance(win, QDialog) and win is not self.app:
            ox, oy = self._dialog_pos(win)
            tl = widget.mapTo(win, r.topLeft())
            return QRectF(ox + tl.x(), oy + tl.y(), r.width(), r.height())
        tl = widget.mapTo(self.app, QPoint(r.x(), r.y()))
        return QRectF(tl.x(), tl.y(), r.width(), r.height())

    def spot(self, widget: Any = None, local: Any = None, pad: float = 6, rect: Any = None) -> None:
        r = rect if rect is not None else self.rect_of(widget, local)
        self.spot_rect = r.adjusted(-pad, -pad, pad, pad)
        self.spot_since = self.t
        self.subject = self.spot_rect
        self.sfx("pop")

    def unspot(self) -> None:
        self.spot_rect = None
        self.subject = None

    # ================================================================ pointeur
    def move_to(self, x: float, y: float, seconds: float = 0.6) -> None:
        x0, y0 = self.cursor
        dist = math.hypot(x - x0, y - y0)
        seconds = max(0.25, min(seconds, 0.25 + dist / 900))
        steps = max(2, int(seconds * self.fps))
        for i in range(1, steps + 1):
            k = i / steps
            e = 0.5 - 0.5 * math.cos(math.pi * k)
            arc = math.sin(math.pi * k) * min(40.0, dist * 0.08)
            self.cursor = (x0 + (x - x0) * e, y0 + (y - y0) * e - arc)
            self.pump(0.0)
            self.frame()

    def follow(self, x: float, y: float, margin: float = 40) -> None:
        """La caméra suit le pointeur : si le point sort du cadre visé, le cadre glisse juste assez."""
        tx, ty, tw = self.target
        th = tw * self.aspect
        nx, ny = tx, ty
        if x < tx + margin:
            nx = x - margin - 80
        elif x > tx + tw - margin:
            nx = x + margin + 80 - tw
        if y < ty + margin:
            ny = y - margin - 80
        elif y > ty + th - margin:
            ny = y + margin + 80 - th
        if (nx, ny) != (tx, ty):
            self.zoom(nx, ny, tw)
            self.hold(0.45)

    def point(self, widget: Any, local: Any = None, seconds: float = 0.6) -> Tuple[float, float]:
        r = self.rect_of(widget, local)
        self.follow(r.center().x(), r.center().y())
        self.move_to(r.center().x() - 2, r.center().y() - 2, seconds)
        return r.center().x(), r.center().y()

    def click(self, widget: Any, local: Any = None, right: bool = False, double: bool = False,
              after: float = 0.5, action: Optional[Callable[[], None]] = None) -> None:
        """Le pointeur va sur le widget (ou sur `local` dans le widget) et clique pour de vrai."""
        from PySide6.QtCore import QRect, Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QCheckBox, QRadioButton

        item = getattr(widget, "item", None)              # case d'une ligne d'arbre (choix de playlist, 1.2.1)
        if item is not None and not hasattr(widget, "rect"):
            tree = item.treeWidget()
            tree.scrollToItem(item)
            r = tree.visualItemRect(item)
            box = QRect(r.x(), r.y(), r.height(), r.height())
            self.click(tree.viewport(), box, after=after,
                       action=action or (lambda: widget.setChecked(not widget.isChecked())))
            return
        if local is None and isinstance(widget, (QCheckBox, QRadioButton)):
            h = widget.height()                          # la case elle-même (le reste de la ligne ne coche pas)
            local = QRect(0, 0, h, h)
        x, y = self.point(widget, local)
        self.hold(0.12)
        self.ripple = (x, y, self.t)
        self.sfx("click")
        pos = (local.center() if local is not None else widget.rect().center())
        if action is not None:
            action()
        elif double:
            QTest.mouseDClick(widget, Qt.LeftButton, Qt.NoModifier, pos)
        else:
            QTest.mouseClick(widget, Qt.RightButton if right else Qt.LeftButton, Qt.NoModifier, pos)
        self.pump(0.05)
        self.hold(after)

    def type(self, widget: Any, text: str, cps: float = 9.0) -> None:
        from PySide6.QtTest import QTest

        widget.setFocus()
        per = max(1, int(round(self.fps / cps)))
        for ch in text:
            QTest.keyClicks(widget, ch)
            for _ in range(per):
                self.pump(0.0)
                self.frame()

    def choose(self, text: str, after: float = 0.5) -> None:
        """Clique l'entrée `text` (début du libellé) du menu contextuel ouvert."""
        from PySide6.QtCore import QRectF

        menu = self.menu
        text = self.ui(text)
        act = next((a for a in menu.actions() if a.text().startswith(text)), None) or \
            next(a for a in menu.actions() if text in a.text().replace("&", ""))
        g = menu.actionGeometry(act)
        mx, my = self._menu_pos()
        r = QRectF(mx + g.x(), my + g.y(), g.width(), g.height())
        self.hold(0.3)
        self.move_to(r.x() + min(60, r.width() / 3), r.center().y())
        self.hold(0.1)
        self.ripple = (*self.cursor, self.t)
        self.sfx("click")
        menu.setActiveAction(act)
        self.hold(0.15)
        menu.close()
        act.trigger()
        self.menu = None
        self.pump(0.05)
        self.hold(after)

    def button(self, root: Any, text: str) -> Any:
        """Bouton visible de `root` dont le texte commence par `text`."""
        from PySide6.QtWidgets import QAbstractButton

        text = self.ui(text)
        return next(b for b in root.findChildren(QAbstractButton) if b.isVisible() and b.text().startswith(text))

    # ================================================================ plans dessinés
    def scene(self, seconds: float, draw: Callable[[Any, float], None]) -> None:
        from PySide6.QtGui import QImage, QPainter

        for i in range(int(round(seconds * self.fps))):
            if self.dry:
                self._emit(None)
                continue
            img = QImage(self.W, self.H, QImage.Format_RGB32)
            p = QPainter(img)
            p.setRenderHint(QPainter.Antialiasing)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            self._background(p)
            if self.scene_box is not None:            # plan dessiné réduit au-dessus de la bande
                x, y, w, h = self.scene_box
                k = min(w / self.W, h / self.H)
                p.save()
                p.translate(x + (w - self.W * k) / 2, y + (h - self.H * k) / 2)
                p.scale(k, k)
                draw(p, i / self.fps)
                p.restore()
            else:
                draw(p, i / self.fps)
            p.setOpacity(1.0)
            if self.band is not None:
                if self.chapter_text:
                    self._chapter_tag(p)
                self.draw_band(p)
            p.end()
            self._emit(img)
            if i % 4 == 0:
                self.pump(0.0)

    def text_block(self, p: Any, lines: Sequence[Tuple[str, int, str, bool]], t: float, cy: float,
                   gap: float = 26, stagger: float = 0.25) -> None:
        """Lignes centrées qui apparaissent l'une après l'autre : (texte, taille px, couleur, gras)."""
        from PySide6.QtCore import QRectF, Qt
        from PySide6.QtGui import QColor, QFont, QFontMetrics

        blocks = []
        for text, size, color, bold in lines:
            f = QFont()
            f.setPixelSize(size)
            f.setBold(bold)
            fm = QFontMetrics(f)
            rect = fm.boundingRect(QRectF(0, 0, self.W * 0.86, 4000).toRect(), Qt.AlignCenter | Qt.TextWordWrap, text)
            blocks.append((text, f, color, rect.height()))
        total = sum(b[3] for b in blocks) + gap * (len(blocks) - 1)
        y = cy - total / 2
        for k, (text, f, color, h) in enumerate(blocks):
            a = _ease((t - 0.1 - stagger * k) / 0.35)
            p.setOpacity(a)
            p.setFont(f)
            p.setPen(QColor(color))
            p.drawText(QRectF(self.W * 0.07, y + (1 - a) * 30, self.W * 0.86, h), Qt.AlignCenter | Qt.TextWordWrap,
                       text)
            y += h + gap
        p.setOpacity(1.0)

    def panel(self, num: str, title: str, sub: str, seconds: float = 2.8) -> None:
        """Panneau plein écran, uniquement du texte, avant chaque partie."""
        print(f"  [studio] {self.t:5.1f} s  panel {num} {title}", flush=True)
        self.pace()
        key = f"{title}. {sub}"
        title, sub = self.tr(title), self.tr(sub)
        self.say(f"{title}. {sub}", "panel", key)
        big = 112 if self.portrait else 104
        self.sfx("whoosh")
        lines = [(num, big, self.accent, True), (title, big, "#FFFFFF", True),
                 (sub, 50 if self.portrait else 44, "#C9C9D2", False)]
        self.scene(seconds, lambda p, t: self.text_block(p, lines, t, self.H * (0.42 if self.portrait else 0.5)))

    def card(self, lines: Sequence[str], seconds: float, cta: str = "") -> None:
        """Carton logo (accroche, fin)."""
        from djsync.ui.logo import logo_pixmap

        seconds = self.scene_pace(seconds)
        key = " ".join(lines)
        lines = [self.tr(x) for x in lines]
        cta = self.tr(cta) if cta else cta
        self.say(" ".join(lines), "card", key)
        if self.voice_len is not None:                        # le dernier carton tient jusqu'au bout de la phrase
            seconds = max(seconds, self._voice_until - self.t)

        def draw(p: Any, t: float) -> None:
            size = int((260 if self.portrait else 200) * (1 + 0.05 * math.sin(t * 4 * math.pi)))
            cy = self.H * (0.30 if self.portrait else 0.30)
            p.drawPixmap(int(self.W / 2 - size / 2), int(cy - size / 2), logo_pixmap(size, self.accent))
            big = 104 if self.portrait else 92
            rows = [(lines[0], big, "#FFFFFF", True)] + [(x, big, self.accent, True) for x in lines[1:]]
            if cta:
                rows.append((cta, 40 if self.portrait else 36, "#D8D8E0", False))
            self.text_block(p, rows, t, self.H * (0.55 if self.portrait else 0.66), gap=18, stagger=0.35)

        self.scene(seconds, draw)

    def checklist(self, title: str, sub: str, items: Sequence[Tuple[str, str]], seconds: float) -> None:
        """Liste de coches qui apparaissent une à une (compatibilité, sécurité)."""
        from PySide6.QtCore import QPointF, QRectF, Qt
        from PySide6.QtGui import QColor, QFont, QPen

        portrait = self.portrait
        self.pace()
        key = f"{title}. {sub}. " + ". ".join(a for a, _b in items)
        title, sub = self.tr(title), self.tr(sub)
        items = [(self.tr(a), self.tr(b)) for a, b in items]
        self.say(f"{title}. {sub}. " + ". ".join(a for a, _b in items), "checklist", key)

        def draw(p: Any, t: float) -> None:
            self.text_block(p, [(title, 100 if portrait else 84, "#FFFFFF", True),
                                (sub, 44 if portrait else 38, self.accent, False)], t,
                            self.H * (0.17 if portrait else 0.16), gap=14)
            n = len(items)
            if portrait:
                cols, w, h, x0, y0, gx, gy = 1, self.W - 180, 190, 90, self.H * 0.33, 0, 40
            else:
                cols, w, h = 2, 780, 170
                x0, y0, gx, gy = (self.W - 2 * w - 40) / 2, self.H * 0.36, 40, 40
            for i, (head, text) in enumerate(items):
                a = _ease((t - 0.5 - 0.35 * i) / 0.35)
                if a <= 0:
                    continue
                r, c = divmod(i, cols)
                x = x0 + c * (w + gx)
                y = y0 + r * (h + gy) + (1 - a) * 40
                p.setOpacity(a)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 255, 255, 16))
                p.drawRoundedRect(QRectF(x, y, w, h), 26, 26)
                p.setBrush(QColor(self.accent))
                d = 76
                p.drawEllipse(QRectF(x + 34, y + (h - d) / 2, d, d))
                p.setPen(QPen(QColor("#15121E"), 8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                cx, cy = x + 34 + d / 2, y + h / 2
                p.drawPolyline([QPointF(cx - 18, cy + 1), QPointF(cx - 4, cy + 15), QPointF(cx + 19, cy - 13)])
                f = QFont()
                f.setPixelSize(46 if portrait else 40)
                f.setBold(True)
                p.setFont(f)
                p.setPen(QColor("#FFFFFF"))
                p.drawText(QRectF(x + 140, y + h * 0.16, w - 160, h * 0.4), Qt.AlignLeft | Qt.AlignVCenter, head)
                f.setPixelSize(33 if portrait else 29)
                f.setBold(False)
                p.setFont(f)
                p.setPen(QColor("#B9B9C6"))
                p.drawText(QRectF(x + 140, y + h * 0.54, w - 160, h * 0.32), Qt.AlignLeft | Qt.AlignVCenter, text)
            p.setOpacity(1.0)

        self.scene(seconds, draw)

    def plug(self, seconds: float, drive: str, file_name: str, title: Tuple[str, str]) -> None:
        """La clé USB se branche sur un ordinateur portable, l'écran s'allume, double-clic sur DJSync."""
        from PySide6.QtCore import QPointF, QRectF, Qt
        from PySide6.QtGui import QColor, QFont, QPen

        seconds = self.scene_pace(seconds)
        key = f"{title[0]}, {title[1]}"
        title = (self.tr(title[0]), self.tr(title[1]))
        self.say(f"{title[0]}, {title[1]}", "plug", key)

        from djsync.ui.logo import logo_pixmap

        k = seconds / 4.0                                     # animation prévue pour 4 s

        def draw(p: Any, t: float) -> None:
            t = t / k
            self.text_block(p, [(title[0], 96 if self.portrait else 80, "#FFFFFF", True),
                                (title[1], 44 if self.portrait else 38, self.accent, False)], t,
                            self.H * (0.15 if self.portrait else 0.15), gap=14)
            if self.portrait:
                sx, sy, sw, sh = 150, 640, 640, 420
            else:
                sx, sy, sw, sh = self.W / 2 - 430, 300, 720, 450
            p.setPen(QPen(QColor("#3A3A46"), 6))
            p.setBrush(QColor("#0C0C10"))
            p.drawRoundedRect(QRectF(sx, sy, sw, sh), 22, 22)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#2A2A34"))
            p.drawRoundedRect(QRectF(sx - 70, sy + sh + 6, sw + 140, 34), 12, 12)
            base_r = sx + sw + 70
            e = _ease((t - 0.4) / 1.1)
            ux = base_r + 46 + 220 * (1 - e)
            uy = sy + sh + 4
            p.setBrush(QColor("#C8C8D0"))
            p.drawRoundedRect(QRectF(ux - 46, uy + 6, 46, 22), 3, 3)
            p.setBrush(QColor(self.accent))
            p.drawRoundedRect(QRectF(ux, uy - 6, 150, 46), 14, 14)
            f = QFont()
            f.setPixelSize(20)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor("#15121E"))
            p.drawText(QRectF(ux, uy - 6, 150, 46), Qt.AlignCenter, drive)
            on = _ease((t - 1.6) / 0.4)
            if on > 0:
                p.setOpacity(on)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#17151F"))
                p.drawRoundedRect(QRectF(sx + 16, sy + 16, sw - 32, sh - 32), 10, 10)
                icon = 150
                pulse = 1 + 0.07 * max(0.0, 1 - abs(t - 2.75) / 0.15)
                sz = int(icon * pulse)
                p.drawPixmap(int(sx + sw / 2 - sz / 2), int(sy + 100 - (sz - icon) / 2), logo_pixmap(sz, self.accent))
                f.setPixelSize(30)
                f.setBold(False)
                p.setFont(f)
                p.setPen(QColor("#FFFFFF"))
                p.drawText(QRectF(sx, sy + 270, sw, 50), Qt.AlignCenter, file_name)
                if t > 2.2:
                    cx, cy = sx + sw / 2 + 40, sy + 190
                    p.setPen(QPen(QColor("#111111"), 2))
                    p.setBrush(QColor("#FFFFFF"))
                    pts = [(0, 0), (0, 34), (9, 25), (16, 40), (22, 37), (15, 23), (27, 23)]
                    p.drawPolygon([QPointF(cx + x, cy + y) for x, y in pts])
                    for t0 in (2.6, 2.8):
                        age = t - t0
                        if 0 < age < 0.4:
                            p.setOpacity(1 - age / 0.4)
                            p.setPen(QPen(QColor(self.accent), 4))
                            p.setBrush(Qt.NoBrush)
                            p.drawEllipse(QPointF(cx, cy), 10 + age * 120, 10 + age * 120)
                if t > 3.0:                                   # fenêtre DJSync qui s'ouvre
                    a = _ease((t - 3.0) / 0.4)
                    p.setOpacity(a)
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor("#22202C"))
                    m = 40 * (1 - a)
                    p.drawRoundedRect(QRectF(sx + 40 + m, sy + 40 + m, sw - 80 - 2 * m, sh - 80 - 2 * m), 10, 10)
                    p.setBrush(QColor(self.accent))
                    p.drawRoundedRect(QRectF(sx + 60 + m, sy + 60 + m, 120, 22), 6, 6)
                    p.setBrush(QColor("#34313F"))
                    for j in range(5):
                        p.drawRoundedRect(QRectF(sx + 200 + m, sy + 110 + j * 46 + m, sw - 300, 26), 6, 6)
                p.setOpacity(1.0)
            f = QFont()
            f.setPixelSize(34)
            p.setFont(f)
            p.setPen(QColor("#9A9AA8"))
            p.drawText(QRectF(sx - 100, sy + sh + 100, sw + 200, 50), Qt.AlignCenter, "Windows  ·  macOS  ·  Linux")

        self.scene(seconds, draw)

    def choose_os(self, seconds: float, title: Tuple[str, str], picks: Sequence[Tuple[str, str]],
                  chosen: int = 0) -> None:
        """Page de téléchargement : une carte par système, le pointeur choisit la sienne."""
        from PySide6.QtCore import QPointF, QRectF, Qt
        from PySide6.QtGui import QColor, QFont, QPen

        seconds = self.scene_pace(seconds)
        key = f"{title[0]}, {title[1]}"
        title = (self.tr(title[0]), self.tr(title[1]))
        picks = [(a, self.tr(b)) for a, b in picks]
        self.say(f"{title[0]}, {title[1]}", "os", key)

        n = len(picks)
        k = seconds / 4.0

        def draw(p: Any, t: float) -> None:
            t = t / k
            self.text_block(p, [(title[0], 96 if self.portrait else 80, "#FFFFFF", True),
                                (title[1], 44 if self.portrait else 38, self.accent, False)], t,
                            self.H * 0.15, gap=14)
            if self.portrait:
                w, h, gap = self.W - 200, 200, 40
                rects = [QRectF(100, self.H * 0.32 + i * (h + gap), w, h) for i in range(n)]
            else:
                w, h, gap = 480, 300, 50
                x0 = (self.W - n * w - (n - 1) * gap) / 2
                rects = [QRectF(x0 + i * (w + gap), self.H * 0.40, w, h) for i in range(n)]
            target = rects[chosen].center()
            start = QPointF(self.W * 0.8, self.H * 0.9)
            e = _ease((t - 1.0) / 1.2)
            cur = QPointF(start.x() + (target.x() - start.x()) * e, start.y() + (target.y() - start.y()) * e)
            for i, ((name, file), r) in enumerate(zip(picks, rects)):
                a = _ease((t - 0.4 - 0.2 * i) / 0.35)
                if a <= 0:
                    continue
                on = i == chosen and t > 2.2
                p.setOpacity(a)
                p.setPen(QPen(QColor(self.accent), 4) if on else Qt.NoPen)
                p.setBrush(QColor(255, 255, 255, 34 if on else 16))
                p.drawRoundedRect(r.translated(0, (1 - a) * 30), 26, 26)
                f = QFont()
                f.setPixelSize(54 if self.portrait else 50)
                f.setBold(True)
                p.setFont(f)
                p.setPen(QColor("#FFFFFF"))
                p.drawText(QRectF(r.x(), r.y() + r.height() * 0.18, r.width(), r.height() * 0.38), Qt.AlignCenter, name)
                f.setPixelSize(32 if self.portrait else 28)
                f.setBold(False)
                p.setFont(f)
                p.setPen(QColor(self.accent) if on else QColor("#B9B9C6"))
                p.drawText(QRectF(r.x(), r.y() + r.height() * 0.58, r.width(), r.height() * 0.28), Qt.AlignCenter, file)
            p.setOpacity(1.0)
            if t > 0.9:                                       # pointeur qui va cliquer sa version
                age = t - 2.2
                if 0 < age < 0.5:
                    p.setPen(QPen(QColor(self.accent), 4))
                    p.setBrush(Qt.NoBrush)
                    p.setOpacity(1 - age / 0.5)
                    p.drawEllipse(cur, 10 + age * 90, 10 + age * 90)
                    p.setOpacity(1.0)
                p.setPen(QPen(QColor("#111111"), 2))
                p.setBrush(QColor("#FFFFFF"))
                pts = [(0, 0), (0, 34), (9, 25), (16, 40), (22, 37), (15, 23), (27, 23)]
                p.drawPolygon([QPointF(cur.x() + x, cur.y() + y) for x, y in pts])

        self.scene(seconds, draw)

    def close(self) -> None:
        if self.ffmpeg is not None:
            self.ffmpeg.stdin.close()
            self.ffmpeg.wait()
        self.save_events()
        if self.cropped:
            print(f"  [studio] {len(self.cropped)} framing problem(s)", flush=True)

    def save_events(self) -> None:
        """<vidéo>.voice.json : répliques horodatées, pour tools/narrate.py (voix off, sous-titres)."""
        import json

        if not self.out:
            return
        data = {"lang": self.lang, "fps": self.fps, "duration": round(self.n / self.fps, 3), "events": self.events}
        with open(self.out + ".voice.json", "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)

    def expect(self, cond: Callable[[], bool], what: str, timeout: float = 4.0) -> None:
        """Vérifie qu'une action a eu l'effet attendu (sinon le tournage s'arrête avec un message clair)."""
        self.wait_until(cond, timeout)
        if not cond():
            raise RuntimeError(f"Video step failed: {what}")

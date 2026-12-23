"""1.5.0-rc.2 (C299) : cadre de fenêtre natif pour le style LiquiDJ (iOS ; macOS en rc.2) ; 1.5.0-rc.3 : verre.

Windows 11 : barre de titre sombre (si le fond l'est), matériau Mica sur la barre de titre et coins arrondis, par
l'API DWM (sans dépendance). Ailleurs, et sous Windows 10 : rien (macOS a déjà son cadre natif ; Linux : celui du
bureau). Le verre du volet et du lecteur est imité dans la feuille de style (dégradés translucides) : Qt Widgets ne
sait pas flouter ce qui est derrière un widget.
"""
from __future__ import annotations

import logging
import sys
import weakref
from typing import Any, Optional

log = logging.getLogger(__name__)

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWA_SYSTEMBACKDROP_TYPE = 38
DWMSBT_NONE, DWMSBT_MAINWINDOW = 1, 2          # Mica
DWMWCP_DEFAULT, DWMWCP_ROUND = 0, 2


def windows_build() -> int:
    if sys.platform != "win32":
        return 0
    try:
        return int(sys.getwindowsversion().build)          # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        return 0


def apply_window_chrome(window: Any, style: str, dark: bool) -> bool:
    """Cadre de la fenêtre selon le style ; True si l'API a été appelée."""
    if windows_build() < 22000:
        return False
    try:
        import ctypes
        from ctypes import wintypes

        hwnd = wintypes.HWND(int(window.winId()))
        dwm = ctypes.windll.dwmapi                          # type: ignore[attr-defined]

        def set_attr(attr: int, value: int) -> None:
            v = ctypes.c_int(value)
            dwm.DwmSetWindowAttribute(hwnd, ctypes.c_uint(attr), ctypes.byref(v), ctypes.sizeof(v))

        mac = style == "ios"                                  # 1.5.0-rc.3 : iOS remplace macOS
        set_attr(DWMWA_USE_IMMERSIVE_DARK_MODE, 1 if dark else 0)
        set_attr(DWMWA_SYSTEMBACKDROP_TYPE, DWMSBT_MAINWINDOW if mac else DWMSBT_NONE)
        set_attr(DWMWA_WINDOW_CORNER_PREFERENCE, DWMWCP_ROUND if mac else DWMWCP_DEFAULT)
        return True
    except Exception as exc:  # noqa: BLE001 - simple confort visuel
        log.info("Window chrome not applied: %s", exc)
        return False


# ------------------------------------------------------------------ 1.5.0-rc.3 (C299) : verre du style LiquiDJ
DWMWA_SYSTEMBACKDROP_TRANSIENT = 3          # Acrylic (fenêtres passagères : menus, bulles)
DWMWCP_ROUNDSMALL = 3
BLUR_STEP = 6                               # réduction avant agrandissement lissé (≈ flou gaussien)
CLEAR_STEP = 1                              # 1.5.0-rc.7 (C339) : flou très léger, comme le verre « clair » d'iOS
REFRESH_MS = 120                            # copie floutée du contenu de dessous, ≈ 8 fois par seconde
SCROLL_MS = 15                              # 1.5.1 (B162) : pendant un défilement, une copie par image d'écran au plus


def blurred(pixmap: Any, step: int = BLUR_STEP) -> Any:
    """Copie floutée d'une image. 1.5.0-rc.6 (C327) : réduite de moitié en moitié (lissage à chaque étape) puis
    agrandie de même : flou doux, sans le grain des deux grandes réductions d'avant (petits textes en damier)."""
    from PySide6.QtCore import Qt

    if pixmap is None or pixmap.isNull():
        return pixmap
    w, h = pixmap.width(), pixmap.height()
    target = max(2, step * 2)
    sizes = []
    cw, ch = w, h
    img = pixmap
    while cw > max(1, w // target) and ch > 1 and len(sizes) < 8:
        sizes.append((cw, ch))
        cw, ch = max(1, cw // 2), max(1, ch // 2)
        img = img.scaled(cw, ch, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    for sw, sh in reversed(sizes):
        img = img.scaled(sw, sh, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    return img


BACKDROP_SCALE = 0.5                        # 1.5.0-rc.4 (C305) : image de la page rendue à mi-taille, puis floutée


class _Shared:
    """1.5.0-rc.4 (C305, B148) : image floutée de la page (source : la pile des pages de la fenêtre) pour tous les
    cadres en verre (lecteur, haut de page) ; refaite seulement quand le contenu a été redessiné (`dirty`, marqué par le
    filtre de l'application en Liquid), au plus ≈ 8 fois par seconde ; une fois, puis figée, en mode léger (jusqu'au
    prochain changement de page ou de taille).

    1.5.1 (B162) : seule la bande de page située derrière chaque cadre est copiée (`strips`), plus la page entière ; et un
    défilement refait ces bandes tout de suite, à chaque image d'écran : le fond du lecteur suit la liste au lieu de
    sauter 8 fois par seconde. Même flou, même rendu."""

    def __init__(self, source: Any) -> None:
        from PySide6.QtCore import QElapsedTimer, QTimer

        self.source = source
        self.frames: "weakref.WeakSet[Any]" = weakref.WeakSet()
        self.strips: "weakref.WeakKeyDictionary[Any, Any]" = weakref.WeakKeyDictionary()   # cadre -> (image, origine)
        self.dirty = True
        self.stale = True                     # page ou taille changée : à refaire même en mode léger
        self.rendering = False
        self.renders = 0
        self._timer = QTimer(source)
        self._timer.setInterval(REFRESH_MS)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()
        self._since = QElapsedTimer()         # B162 : dernière copie
        self._since.start()
        self._late = QTimer(source)           # B162 : plusieurs pas de défilement dans la même image d'écran
        self._late.setSingleShot(True)
        self._late.timeout.connect(self.refresh)
        _SHARED.add(self)
        try:
            source.currentChanged.connect(lambda *_a: self.invalidate())
        except (AttributeError, RuntimeError):
            pass

    @property
    def pixmap(self) -> Any:
        """Une des bandes floutées (None : aucune encore)."""
        return next((pm for pm, _at in self.strips.values()), None)

    def invalidate(self) -> None:
        self.dirty = self.stale = True

    def watch_scrolls(self) -> None:
        """Un défilement déplace le contenu sans le redessiner (copie de pixels) : les barres de défilement de la page
        affichée marquent l'image comme à refaire."""
        from PySide6.QtWidgets import QScrollBar

        try:
            page = self.source.currentWidget() if hasattr(self.source, "currentWidget") else self.source
            for sb in (page.findChildren(QScrollBar) if page is not None else ()):
                if not sb.property("glassWatched"):
                    sb.setProperty("glassWatched", True)
                    sb.valueChanged.connect(lambda *_a: self.scrolled())
        except RuntimeError:
            pass

    def scrolled(self) -> None:
        """1.5.1 (B162) : la page vient de défiler (elle est déjà à sa nouvelle place) : bandes refaites avant le dessin
        de cette image d'écran, une fois au plus par image."""
        self.mark()
        wait = SCROLL_MS - self._since.elapsed()
        if wait <= 0:
            self.refresh()
        elif not self._late.isActive():
            self._late.start(int(wait))

    def mark(self) -> None:
        if not self.rendering:
            self.dirty = True

    def refresh(self, force: bool = False) -> None:
        from . import motion

        from shiboken6 import isValid

        src = self.source
        if not isValid(src):
            self._timer.stop()
            return
        try:
            frames = [f for f in list(self.frames) if isValid(f) and f.isVisible()]
            if not frames or src.window().isMinimized():
                return
            ready = all(f in self.strips for f in frames)
            if not force and not self.dirty and not self.stale and ready:
                return
            if not force and motion.light() and not self.stale and ready:
                return                                        # mode léger : une copie, figée
            if self.stale:
                self.watch_scrolls()
            self.rendering = True
            try:
                for f in frames:
                    self._copy_behind(f)
            finally:
                self.rendering = False
            self._late.stop()
            self._since.restart()
            self.dirty = self.stale = False
            self.renders += 1
            for f in frames:
                f.update()
        except RuntimeError:                                  # interface en cours de reconstruction
            self.rendering = False

    def _copy_behind(self, frame: Any) -> None:
        """1.5.1 (B162) : bande de page derrière ce cadre, avec une marge (le flou prend un peu autour) ; bords calés sur
        une grille fixe, pour que le flou ne tremble pas d'une copie à l'autre."""
        from PySide6.QtCore import QPoint, QRect
        from PySide6.QtGui import QColor, QPainter, QPixmap, QRegion
        from PySide6.QtWidgets import QWidget

        src = self.source
        win = src.window()
        at = src.mapFrom(win, frame.mapTo(win, QPoint(0, 0)))
        soft = bool(getattr(frame, "hairline", False))        # C339 : haut de page, bien plus flou (texte sur texte)
        grid = 64 if soft else 16
        x0, y0 = ((v - grid) // grid * grid for v in (at.x(), at.y()))
        x1, y1 = (-(-(v + grid) // grid) * grid for v in (at.x() + frame.width(), at.y() + frame.height()))
        box = QRect(x0, y0, x1 - x0, y1 - y0).intersected(src.rect())
        if box.isEmpty():
            self.strips.pop(frame, None)
            return
        pm = QPixmap(max(1, int(box.width() * BACKDROP_SCALE)), max(1, int(box.height() * BACKDROP_SCALE)))
        pm.fill(QColor(0, 0, 0, 0))
        p = QPainter(pm)
        try:
            p.scale(BACKDROP_SCALE, BACKDROP_SCALE)
            src.render(p, QPoint(0, 0), QRegion(box), QWidget.RenderFlag.DrawChildren
                       | QWidget.RenderFlag.DrawWindowBackground)
        finally:
            p.end()
        pm = blurred(pm, CLEAR_STEP)                          # 1.5.0-rc.7 (C339) : on devine ce qu'il y a dessous
        self.strips[frame] = (blurred(pm, 5) if soft else pm, box.topLeft())


_SHARED: "weakref.WeakSet[_Shared]" = weakref.WeakSet()


def shared_backdrop(source: Any) -> _Shared:
    """L'image floutée partagée d'une pile de pages (créée au premier cadre en verre)."""
    sh = getattr(source, "_djsync_backdrop", None)
    if sh is None:
        sh = _Shared(source)
        source._djsync_backdrop = sh
    return sh


def mark_painted(obj: Any, event: Any = None) -> None:
    """Un widget vient d'être redessiné : les images floutées des pages qui le contiennent sont à refaire. Un dessin
    limité à la place d'un cadre en verre (le cadre se redessine, Qt repeint ce qu'il y a dessous) ne compte pas :
    sinon l'image se referait sans fin."""
    for sh in list(_SHARED):
        try:
            src = sh.source
            if sh.rendering or sh.dirty or not (obj is src or src.isAncestorOf(obj)):
                continue
            if event is not None:
                from PySide6.QtCore import QRect

                win = obj.window()
                boxes = [QRect(f.mapTo(win, f.rect().topLeft()), f.size()) for f in list(sh.frames) if f.isVisible()]
                rects = [QRect(obj.mapTo(win, r.topLeft()), r.size()) for r in event.region()]
                if rects and all(any(b.contains(r) for b in boxes) for r in rects):
                    continue
            sh.dirty = True
        except RuntimeError:
            pass


def draw_rim(p: Any, r: Any, radius: float, dark: bool, strong: bool = False) -> None:
    """1.5.0-rc.7 (C339) : arête du verre : reflet vif en haut à gauche, rappel en bas à droite, presque rien entre."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPen

    g = QLinearGradient(r.topLeft(), r.bottomRight())
    k = 1.0 if strong else 0.62
    if dark:
        stops = ((0.0, 190), (0.25, 70), (0.55, 28), (0.8, 60), (1.0, 130))
    else:
        stops = ((0.0, 255), (0.3, 210), (0.55, 150), (1.0, 255))
    for at, a in stops:
        g.setColorAt(at, QColor(255, 255, 255, int(a * k)))
    p.setBrush(Qt.NoBrush)
    if not dark:                                        # en clair, un trait sombre très léger détache le verre
        p.setPen(QPen(QColor(0, 0, 0, 26), 1))
        p.drawRoundedRect(r, radius, radius)
        r = r.adjusted(1, 1, -1, -1)
    p.setPen(QPen(QBrush(g), 1.2 if strong else 1))
    p.drawRoundedRect(r, radius, radius)


def _make_glass_frame() -> Any:
    from PySide6.QtCore import QPoint, QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
    from PySide6.QtWidgets import QFrame, QWidget

    class GlassFrame(QFrame):
        """Cadre en verre : dessine, sous son contenu, la partie de l'image floutée de la page (partagée, `_Shared`)
        située derrière lui, puis un voile translucide et un liseré clair. Sans `source` (autres styles) : un QFrame
        ordinaire."""

        def __init__(self, parent: Any = None) -> None:
            super().__init__(parent)
            self.source: Optional[QWidget] = None
            self.shared: Optional[_Shared] = None
            self.radius = 0
            self.tint_top = QColor(58, 58, 60, 150)
            self.tint_bottom = QColor(36, 36, 38, 175)
            self.rim = QColor(255, 255, 255, 60)
            self.lens = 0                          # 1.5.0-rc.7 (C339) : largeur du bord déformé (0 : sans)
            self.edge = 1.0                        # haut de page : 0 sans défilement, 1 dès qu'un contenu passe dessous
            self._comp: Any = None
            self._comp_key: Any = None

        def _behind(self) -> Any:
            """1.5.1 (B162) : (bande floutée derrière ce cadre, sa place dans la page), ou (None, None)."""
            return self.shared.strips.get(self, (None, None)) if self.shared is not None else (None, None)

        @property
        def _backdrop(self) -> Any:
            return self._behind()[0]

        def set_source(self, source: Optional[QWidget], radius: int = 0) -> None:
            self.source, self.radius = source, radius
            if self.shared is not None:
                self.shared.frames.discard(self)
                self.shared.strips.pop(self, None)
            self.shared = shared_backdrop(source) if source is not None else None
            if self.shared is not None:
                self.shared.frames.add(self)
                self.shared.invalidate()
            self.update()

        def live(self) -> bool:
            from . import motion

            return self.source is not None and not motion.light()

        def refresh(self) -> None:
            """Image floutée refaite tout de suite (après un déplacement ou un changement de taille du cadre)."""
            if self.shared is not None:
                self.shared.invalidate()
                self.shared.refresh(force=True)

        def _lensed(self, pm: Any, at: Any, k: float) -> Any:
            """1.5.0-rc.7 (C339) : le fond vu à travers une lentille : intact au centre, tiré vers l'intérieur près du
            bord. Couches emboîtées, gardées en image tant que le fond et la place du cadre ne changent pas."""
            from PySide6.QtGui import QPixmap

            ratio = self.devicePixelRatioF()
            key = (pm.cacheKey(), at.x(), at.y(), self.width(), self.height(), self.lens, self.radius, ratio)
            if key == self._comp_key:
                return self._comp
            w, h = self.width(), self.height()
            out = QPixmap(max(1, int(w * ratio)), max(1, int(h * ratio)))
            out.setDevicePixelRatio(ratio)
            out.fill(Qt.transparent)
            q = QPainter(out)
            q.setRenderHint(QPainter.Antialiasing)
            q.setRenderHint(QPainter.SmoothPixmapTransform)
            steps = 12
            for i in range(steps):
                f = (1 - i / (steps - 1)) ** 2
                d, pull = self.lens * i / steps, min(self.lens * 2.2, h * 0.42) * f
                clip = QPainterPath()
                clip.addRoundedRect(QRectF(d, d, w - 2 * d, h - 2 * d), max(1, self.radius - d), max(1, self.radius - d))
                q.setClipPath(clip)
                q.drawPixmap(QRectF(0, 0, w, h), pm, QRectF((at.x() + pull) * k, (at.y() + pull) * k,
                                                            (w - 2 * pull) * k, (h - 2 * pull) * k))
            q.end()
            self._comp, self._comp_key = out, key
            return out

        def paintEvent(self, e: Any) -> None:            # noqa: N802
            if self.source is None:
                super().paintEvent(e)
                return
            if self.edge <= 0:                     # 1.5.0-rc.7 (C339) : page en haut : pas de bandeau du tout
                return
            p = QPainter(self)
            p.setOpacity(min(1.0, self.edge))
            p.setRenderHint(QPainter.Antialiasing)
            r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
            path = QPainterPath()
            path.addRoundedRect(r, self.radius, self.radius)
            p.setClipPath(path)
            pm, origin = self._behind()
            if pm is not None:
                try:
                    win = self.window()
                    at = self.source.mapFrom(win, self.mapTo(win, QPoint(0, 0))) - origin
                    k = BACKDROP_SCALE
                    p.setRenderHint(QPainter.SmoothPixmapTransform)
                    if self.lens:
                        p.drawPixmap(0, 0, self._lensed(pm, at, k))
                    else:
                        p.drawPixmap(QRectF(self.rect()), pm, QRectF(at.x() * k, at.y() * k, self.width() * k,
                                                                     self.height() * k))
                except RuntimeError:
                    pass
            g = QLinearGradient(0, 0, 0, self.height())
            g.setColorAt(0, self.tint_top)
            g.setColorAt(1, self.tint_bottom)
            p.fillPath(path, g)
            sheen = getattr(self, "sheen", None)
            if sheen is not None:                  # 1.5.0-rc.5 (C314) : reflet clair en haut du verre
                p.setPen(QPen(sheen, 1))
                p.drawLine(QPointF(r.left() + self.radius * 0.6, r.top() + 1), QPointF(r.right() - self.radius * 0.6,
                                                                                     r.top() + 1))
            p.setClipping(False)
            if self.lens:                           # 1.5.0-rc.7 (C339) : reflets sur l'arête, comme sur iPhone
                from . import theme

                draw_rim(p, r, self.radius, theme.luminance(theme.BG) < 0.5, strong=True)
                p.end()
                return
            if getattr(self, "hairline", False):    # 1.5.0-rc.5 (C314) : haut de page : un trait en bas seulement
                p.setPen(QPen(self.rim, 1))
                p.drawLine(QPointF(0, self.height() - 0.5), QPointF(self.width(), self.height() - 0.5))
                p.end()
                return
            p.setPen(QPen(self.rim, 1))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
            p.end()

    return GlassFrame


_GLASS_FRAME: Any = None


def glass_frame(parent: Any = None) -> Any:
    global _GLASS_FRAME
    if _GLASS_FRAME is None:
        _GLASS_FRAME = _make_glass_frame()
    return _GLASS_FRAME(parent)


def popup_backdrop_image(popup: Any) -> Any:
    """1.5.0-rc.7 (C339) : ce qu'il y a dans la fenêtre de l'app sous un menu ou une bulle, flouté (image à la taille du
    menu) : le même verre sur Windows, Mac et Linux. None hors de la fenêtre."""
    from PySide6.QtCore import QPoint, QRect
    from PySide6.QtGui import QColor, QPainter, QPixmap

    from . import theme

    parent = popup.parentWidget()
    win = parent.window() if parent is not None else None
    while win is not None and win.windowFlags() & _POPUP_FLAG() == _POPUP_FLAG() and win.parentWidget() is not None:
        win = win.parentWidget().window()                   # sous-menu : la fenêtre, pas le menu
    if win is None or win is popup or not win.isVisible():
        return None
    box = QRect(win.mapFromGlobal(popup.mapToGlobal(QPoint(0, 0))), popup.size())
    seen = box.intersected(win.rect())
    if seen.isEmpty():
        return None
    out = QPixmap(popup.size())
    out.fill(QColor(theme.BG))
    p = QPainter(out)
    p.drawPixmap(seen.topLeft() - box.topLeft(), win.grab(seen))
    p.end()
    return blurred(out, 2)


def _POPUP_FLAG() -> Any:
    from PySide6.QtCore import Qt

    return Qt.Popup


def paint_popup(popup: Any) -> None:
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QPainter, QPainterPath

    from . import theme

    pm = getattr(popup, "_djsync_behind", None)
    p = QPainter(popup)
    p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    rad = theme.px(10 if popup.metaObject().className() == "QTipLabel" else 12)
    path.addRoundedRect(QRectF(popup.rect()).adjusted(0.5, 0.5, -0.5, -0.5), rad, rad)
    if pm is None or pm.size() != popup.size():             # rien derrière : fond presque plein, texte lisible
        from PySide6.QtGui import QColor

        p.fillPath(path, QColor(theme.ELEV))
    else:
        p.setClipPath(path)
        p.drawPixmap(0, 0, pm)
    p.end()


POPUP_CLASSES = ("QMenu", "QTipLabel", "QComboBoxPrivateContainer")


def _popup_backdrop(widget: Any) -> bool:
    """Windows 11 : flou Acrylic du système derrière un menu ou une bulle translucide ; ailleurs : rien."""
    if windows_build() < 22000:
        return False
    try:
        import ctypes
        from ctypes import wintypes

        hwnd = wintypes.HWND(int(widget.winId()))
        dwm = ctypes.windll.dwmapi                          # type: ignore[attr-defined]
        for attr, value in ((DWMWA_SYSTEMBACKDROP_TYPE, DWMWA_SYSTEMBACKDROP_TRANSIENT),
                            (DWMWA_WINDOW_CORNER_PREFERENCE, DWMWCP_ROUNDSMALL)):
            v = ctypes.c_int(value)
            dwm.DwmSetWindowAttribute(hwnd, ctypes.c_uint(attr), ctypes.byref(v), ctypes.sizeof(v))
        return True
    except Exception as exc:  # noqa: BLE001 - simple confort visuel
        log.info("Popup backdrop not applied: %s", exc)
        return False


def make_popup_filter(is_glass: Any, parent: Any = None) -> Any:
    """Filtre d'application : en style LiquiDJ, menus, listes déroulantes et bulles deviennent translucides
    (fond transparent, verre dessiné par la feuille de style) ; flou Acrylic sous Windows 11. Le fond transparent
    est posé avant la création de la fenêtre (évènement Polish, avant l'affichage)."""
    from PySide6.QtCore import QEvent, QObject, Qt

    polish, show, paint = QEvent.Polish, QEvent.Show, QEvent.Paint

    class PopupGlass(QObject):
        def eventFilter(self, obj: Any, e: Any) -> bool:  # noqa: N802 (API Qt)
            kind = e.type()
            if kind is paint:                         # 1.5.0-rc.4 (C305) : image floutée à refaire
                if _SHARED and obj.isWidgetType():
                    mark_painted(obj, e)
                if obj.isWidgetType() and obj.isWindow():          # 1.5.0-rc.7 (C339)
                    if obj.property("djsyncGlass") and is_glass():
                        paint_popup(obj)
                    elif obj.inherits("QDialog") and is_glass():
                        from .liquid import paint_fade

                        paint_fade(obj, e.rect())
                return False
            if kind is not polish and kind is not show:
                return False
            try:
                if not obj.isWidgetType() or not obj.isWindow():
                    return False
                name = obj.metaObject().className()
            except (AttributeError, RuntimeError):
                return False
            if name not in POPUP_CLASSES or not is_glass():
                return False
            if kind is polish and not obj.property("djsyncGlass"):
                obj.setProperty("djsyncGlass", True)
                if not obj.testAttribute(Qt.WA_WState_Created):
                    obj.setAttribute(Qt.WA_TranslucentBackground, True)
                    obj.setWindowFlag(Qt.NoDropShadowWindowHint, True)
            elif kind is show and obj.property("djsyncGlass"):
                if not obj.property("djsyncBackdrop"):
                    obj.setProperty("djsyncBackdrop", True)
                    _popup_backdrop(obj)
                try:                                             # 1.5.0-rc.7 (C339) : fond flouté du menu
                    obj._djsync_behind = popup_backdrop_image(obj)
                except (RuntimeError, AttributeError):
                    log.debug("popup backdrop", exc_info=True)
            return False

    return PopupGlass(parent)          # 1.5.0-rc.4 : détruit avec la fenêtre (retiré de l'application avec elle)

"""1.5.0-rc.2 (C299) : cadre de fenêtre natif pour le style LiquiDJ (iOS ; macOS en rc.2) ; 1.5.0-rc.3 : verre.

Windows 11 : barre de titre sombre (si le fond l'est), matériau Mica sur la barre de titre et coins arrondis, par
l'API DWM (sans dépendance). Ailleurs, et sous Windows 10 : rien (macOS a déjà son cadre natif ; Linux : celui du
bureau). Le verre du volet et du lecteur est imité dans la feuille de style (dégradés translucides) : Qt Widgets ne
sait pas flouter ce qui est derrière un widget.
"""
from __future__ import annotations

import logging
import sys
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
REFRESH_MS = 120                            # copie floutée du contenu de dessous, ≈ 8 fois par seconde


def blurred(pixmap: Any, step: int = BLUR_STEP) -> Any:
    """Copie floutée d'une image : réduite puis agrandie deux fois avec lissage (rapide, sans dépendance)."""
    from PySide6.QtCore import Qt

    if pixmap is None or pixmap.isNull():
        return pixmap
    w, h = pixmap.width(), pixmap.height()
    small = pixmap.scaled(max(1, w // step), max(1, h // step), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    small = small.scaled(max(1, w // (step * 2)), max(1, h // (step * 2)), Qt.IgnoreAspectRatio,
                         Qt.SmoothTransformation)
    return small.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


def _make_glass_frame() -> Any:
    from PySide6.QtCore import QPoint, QRectF, Qt, QTimer
    from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRegion
    from PySide6.QtWidgets import QFrame, QWidget

    class GlassFrame(QFrame):
        """Cadre en verre : dessine, sous son contenu, une copie floutée de ce qui est derrière lui (`source`), puis
        un voile translucide et un liseré clair en haut. Sans `source` (autres styles) : un QFrame ordinaire."""

        def __init__(self, parent: Any = None) -> None:
            super().__init__(parent)
            self.source: Optional[QWidget] = None
            self.radius = 0
            self.tint_top = QColor(58, 58, 60, 150)
            self.tint_bottom = QColor(36, 36, 38, 175)
            self.rim = QColor(255, 255, 255, 60)
            self._backdrop: Optional[QPixmap] = None
            self._timer = QTimer(self)
            self._timer.setInterval(REFRESH_MS)
            self._timer.timeout.connect(self.refresh)

        def set_source(self, source: Optional[QWidget], radius: int = 0) -> None:
            self.source, self.radius = source, radius
            if source is None:
                self._timer.stop()
                self._backdrop = None
            else:
                self._timer.start()
            self.update()

        def live(self) -> bool:
            from . import motion

            return self.source is not None and not motion.light()

        def refresh(self) -> None:
            """Copie floutée de la zone du contenu située sous le cadre (hors du dessin : pas de récursion)."""
            src = self.source
            if src is None or not self.isVisible():
                return
            win = self.window()
            if win is None or win.isMinimized():
                return
            if self._backdrop is not None and not self.live():
                return                                   # mode léger : une copie, figée
            try:
                top_left = self.mapTo(win, QPoint(0, 0))
                origin = src.mapFrom(win, top_left)
                region = QRegion(origin.x(), origin.y(), self.width(), self.height())
                pm = QPixmap(self.size())
                pm.fill(QColor(0, 0, 0, 0))
                src.render(pm, QPoint(0, 0), region, QWidget.RenderFlag.DrawChildren
                           | QWidget.RenderFlag.DrawWindowBackground)
                self._backdrop = blurred(pm)
                self.update()
            except RuntimeError:                          # interface en cours de reconstruction
                self._timer.stop()

        def paintEvent(self, e: Any) -> None:            # noqa: N802
            if self.source is None:
                super().paintEvent(e)
                return
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
            path = QPainterPath()
            path.addRoundedRect(r, self.radius, self.radius)
            p.setClipPath(path)
            if self._backdrop is not None:
                p.drawPixmap(0, 0, self._backdrop)
            g = QLinearGradient(0, 0, 0, self.height())
            g.setColorAt(0, self.tint_top)
            g.setColorAt(1, self.tint_bottom)
            p.fillPath(path, g)
            p.setClipping(False)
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

    class PopupGlass(QObject):
        def eventFilter(self, obj: Any, e: Any) -> bool:  # noqa: N802 (API Qt)
            kind = e.type()
            if kind not in (QEvent.Polish, QEvent.Show):
                return False
            try:
                if not obj.isWidgetType() or not obj.isWindow():
                    return False
                name = obj.metaObject().className()
            except (AttributeError, RuntimeError):
                return False
            if name not in POPUP_CLASSES or not is_glass():
                return False
            if kind == QEvent.Polish and not obj.property("djsyncGlass"):
                obj.setProperty("djsyncGlass", True)
                if not obj.testAttribute(Qt.WA_WState_Created):
                    obj.setAttribute(Qt.WA_TranslucentBackground, True)
                    obj.setWindowFlag(Qt.NoDropShadowWindowHint, True)
            elif kind == QEvent.Show and obj.property("djsyncGlass") and not obj.property("djsyncBackdrop"):
                obj.setProperty("djsyncBackdrop", True)
                _popup_backdrop(obj)
            return False

    return PopupGlass(parent)          # 1.5.0-rc.4 : détruit avec la fenêtre (retiré de l'application avec elle)

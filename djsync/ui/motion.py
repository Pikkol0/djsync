"""1.5.0 (C268, C269) : animations brèves, permises ou non.

Règle (C269) : une animation ne sert qu'à signaler un changement dû à une action ou à une tâche qui se termine ;
150 à 400 ms, sans rebond ni boucle (sauf le logo pendant un vrai chargement, C268), jamais pour faire attendre.
Coupées en mode léger (C65) et quand le système demande de réduire les animations :
- Windows : « Afficher les animations dans Windows » (SPI_GETCLIENTAREAANIMATION) ;
- macOS : Accessibilité ▸ Affichage ▸ « Réduire les animations » ;
- Linux (GNOME et dérivés) : `org.gnome.desktop.interface enable-animations`.
La réponse du système est lue une fois (puis gardée) ; en cas de doute, les animations restent permises.

`flash_color(base, accent, k)` : couleur d'un flash à l'instant k (1 au début, 0 à la fin).

1.5.0-rc.5 (C315) : réglage Accessibilité ▸ Animations : Toutes / Essentielles / Aucune (`set_level`).
« Essentielles » = les retours de C269 (flash, jauge, coche) ; « Toutes » y ajoute les survols façon Spotify
(carte qui s'éclaire, bouton lecture rond sur la carte ou la ligne), le son qui arrive (il glisse dans la liste
puis flashe) et les panneaux qui glissent (actions de la sélection, volet des playlists, menus). Règle de C269
assouplie pour ces trois-là : courtes, sans rebond ni boucle ; pas de transition de page. Le mode léger et le
réglage du système coupent tout, comme avant.
"""
from __future__ import annotations

import logging
import subprocess
import sys
from typing import Any, Optional

log = logging.getLogger(__name__)

FLASH_MS = 400          # flash d'une ligne, d'un compteur ou d'une playlist
GLIDE_MS = 300          # jauge qui glisse vers sa nouvelle valeur
CHECK_MS = 350          # coche qui se dessine

_light = False                       # mode léger actif (réglé par le contrôleur)
_system: Optional[bool] = None       # le système permet les animations (lu une fois)
_forced: Optional[bool] = None       # tests : forcé
LEVELS = ("all", "essential", "none")   # 1.5.0-rc.5 (C315)
_level = "all"
SLIDE_MS = 180                       # 1.5.0-rc.5 (C315) : panneau ou ligne qui glisse
ARRIVE_MS = 260                      # 1.5.0-rc.5 (C315) : son qui arrive dans la liste (avant son flash)


def set_light(active: bool) -> None:
    global _light
    _light = bool(active)


def set_level(level: str) -> str:
    """1.5.0-rc.5 (C315) : niveau d'animation choisi (inconnu -> « all »)."""
    global _level
    _level = level if level in LEVELS else "all"
    _sync_qt_effects()
    return _level


def level() -> str:
    return _level


def _sync_qt_effects() -> None:
    """Menus qui glissent (C315) : effets de Qt activés avec « Toutes » ; fondu à la place du glissement pour les
    menus en verre (Liquid, fond translucide)."""
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication

        if QApplication.instance() is None:
            return
        from . import theme

        on = rich()
        QApplication.setEffectEnabled(Qt.UI_AnimateMenu, on)
        QApplication.setEffectEnabled(Qt.UI_FadeMenu, on and theme.is_ios())
        QApplication.setEffectEnabled(Qt.UI_AnimateCombo, on and not theme.is_ios())
    except Exception:  # noqa: BLE001 - simple confort visuel
        log.debug("Qt effects", exc_info=True)


def light() -> bool:
    """1.5.0-rc.3 : mode léger actif (pas de verre flouté en direct, C299)."""
    return _light


def force(value: Optional[bool]) -> None:
    """Tests : animations forcées (True / False) ; None : comportement normal."""
    global _forced
    _forced = value


def _system_allows() -> bool:
    global _system
    if _system is not None:
        return _system
    allowed = True
    try:
        if sys.platform == "win32":
            import ctypes

            value = ctypes.c_bool(True)
            if ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(value), 0):  # type: ignore[attr-defined]
                allowed = bool(value.value)
        elif sys.platform == "darwin":
            out = subprocess.run(["defaults", "read", "com.apple.universalaccess", "reduceMotion"],
                                 capture_output=True, text=True, timeout=1.5)
            allowed = out.stdout.strip() != "1"
        else:
            out = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "enable-animations"],
                                 capture_output=True, text=True, timeout=1.5)
            allowed = out.stdout.strip() != "false"
    except Exception:  # noqa: BLE001 - réglage introuvable : animations permises
        log.debug("Reduced-motion setting not readable", exc_info=True)
    _system = allowed
    return allowed


def enabled() -> bool:
    """Animations essentielles permises (C269) : niveau différent de « Aucune », pas de mode léger, système d'accord."""
    if _forced is not None:
        return _forced
    if _light or _level == "none":
        return False
    return _system_allows()


def rich() -> bool:
    """1.5.0-rc.5 (C315) : animations d'agrément permises (niveau « Toutes »)."""
    return enabled() and _level == "all"


def slide_in(widget: Any, dx: int = 0, dy: int = 0, ms: int = SLIDE_MS) -> bool:
    """1.5.0-rc.5 (C315) : `widget` glisse jusqu'à sa place (depuis un décalage dx, dy), ralenti à la fin, sans
    rebond ; rien sans « Toutes ». La place est relue à la fin (une mise en page entre-temps l'emporte)."""
    if not rich() or widget is None:
        return False
    try:
        if not widget.isVisible():
            return False
        from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation

        old = widget.property("_slide_anim")
        if old is not None:
            old.stop()
        end = widget.pos()
        anim = QPropertyAnimation(widget, b"pos", widget)
        anim.setDuration(ms)
        anim.setStartValue(end + QPoint(dx, dy))
        anim.setEndValue(end)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        widget.setProperty("_slide_anim", anim)
        anim.start()
        return True
    except RuntimeError:
        return False


def flash_color(base: str, accent: str, k: float, strength: float = 0.45) -> str:
    """Couleur du flash : `base` mêlée à `accent`, de `strength` (k = 1) à rien (k = 0)."""
    from . import theme

    k = max(0.0, min(1.0, k))
    return theme.mix(base, accent, strength * k)


def ease_out(k: float) -> float:
    """Ralentit vers la fin (sans rebond)."""
    k = max(0.0, min(1.0, k))
    return 1 - (1 - k) ** 3


class Flashes:
    """Flash de plusieurs éléments (clé -> début) avec une seule minuterie ; `on_tick` redessine.
    `level(key)` : 1 au début du flash, 0 à la fin (ou sans flash)."""

    def __init__(self, on_tick: Any, duration_ms: int = FLASH_MS) -> None:
        self._on_tick = on_tick
        self.duration = duration_ms / 1000.0
        self._starts: dict = {}
        self._timer: Any = None

    def _now(self) -> float:
        import time

        return time.monotonic()

    def start(self, keys: Any) -> bool:
        if not enabled():
            return False
        now = self._now()
        for k in keys:
            self._starts[k] = now
        if self._starts:
            self._ensure_timer()
            self._timer.start()
        return bool(self._starts)

    def _ensure_timer(self) -> None:
        if self._timer is None:
            from PySide6.QtCore import QTimer

            self._timer = QTimer()
            self._timer.setInterval(30)
            self._timer.timeout.connect(self._tick)

    def _tick(self) -> None:
        now = self._now()
        for k in [k for k, t0 in self._starts.items() if now - t0 >= self.duration]:
            del self._starts[k]
        try:
            self._on_tick()
        except RuntimeError:                         # objet Qt détruit
            self._starts.clear()
        if not self._starts and self._timer is not None:
            self._timer.stop()

    def active(self) -> bool:
        return bool(self._starts)

    def level(self, key: Any) -> float:
        t0 = self._starts.get(key)
        if t0 is None:
            return 0.0
        return max(0.0, 1.0 - (self._now() - t0) / self.duration)

    def stop(self) -> None:
        self._starts.clear()
        if self._timer is not None:
            self._timer.stop()


def flash_text(widget: Any, accent: str, base: str) -> bool:
    """1.5.0 (C269) : le texte d'un compteur passe à la couleur d'accent puis revient (400 ms, sans défilement).
    La couleur imposée est retirée à la fin : le thème reprend la main."""
    if not enabled() or widget is None:
        return False
    try:
        from PySide6.QtCore import QVariantAnimation
        from PySide6.QtGui import QColor

        old = widget.property("_flash_anim")
        if old is not None:
            old.stop()
        anim = QVariantAnimation(widget)
        anim.setDuration(FLASH_MS)
        anim.setStartValue(QColor(accent))
        anim.setEndValue(QColor(base))

        def step(c: Any) -> None:
            try:
                widget.setStyleSheet(f"color: {c.name()};")
            except RuntimeError:
                anim.stop()

        def done() -> None:
            try:
                widget.setStyleSheet("")
                widget.setProperty("_flash_anim", None)
            except RuntimeError:
                pass

        anim.valueChanged.connect(step)
        anim.finished.connect(done)
        widget.setProperty("_flash_anim", anim)
        step(QColor(accent))          # 1.5.0-rc.4 (B146) : couleur d'accent tout de suite, sans attendre la 1re image
        anim.start()
        return True
    except Exception:  # noqa: BLE001 - un flash raté ne gêne rien
        log.debug("flash_text", exc_info=True)
        return False


def glide(bar: Any, value: int) -> bool:
    """1.5.0 (C269) : la jauge (QProgressBar) glisse vers sa nouvelle valeur (300 ms, ralentie à la fin) ; d'un
    coup sans animation permise, au premier affichage ou si elle est cachée."""
    try:
        old = bar.property("_glide_anim")
        if old is not None:
            old.stop()
        current = bar.value()
        if not enabled() or not bar.isVisible() or current <= bar.minimum() or current == value:
            bar.setValue(value)
            return False
        from PySide6.QtCore import QEasingCurve, QPropertyAnimation

        anim = QPropertyAnimation(bar, b"value", bar)
        anim.setDuration(GLIDE_MS)
        anim.setStartValue(current)
        anim.setEndValue(int(value))
        anim.setEasingCurve(QEasingCurve.OutCubic)
        bar.setProperty("_glide_anim", anim)
        anim.start()
        return True
    except RuntimeError:
        return False


def check_pixmap(size: int, color: str, k: float) -> Any:
    """Coche dessinée jusqu'à la fraction `k` (0 à 1) de son tracé, nette en x2."""
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap

    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2.0)
    pm.fill(Qt.transparent)
    k = max(0.0, min(1.0, k))
    if k <= 0:
        return pm
    pts = [QPointF(size * 0.18, size * 0.54), QPointF(size * 0.42, size * 0.76), QPointF(size * 0.84, size * 0.28)]
    first = (pts[1] - pts[0]).manhattanLength()
    second = (pts[2] - pts[1]).manhattanLength()
    total = first + second
    path = QPainterPath(pts[0])
    if k * total <= first:
        f = k * total / first
        path.lineTo(pts[0] + (pts[1] - pts[0]) * f)
    else:
        path.lineTo(pts[1])
        f = (k * total - first) / second
        path.lineTo(pts[1] + (pts[2] - pts[1]) * f)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color), max(1.6, size * 0.13))
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.drawPath(path)
    p.end()
    return pm


def draw_check(label: Any, color: str, size: int) -> bool:
    """1.5.0 (C269) : la coche se dessine une fois dans `label` (350 ms) ; entière d'un coup sans animation."""
    try:
        old = label.property("_check_anim")
        if old is not None:
            old.stop()
        if not enabled():
            label.setPixmap(check_pixmap(size, color, 1.0))
            return False
        from PySide6.QtCore import QEasingCurve, QVariantAnimation

        anim = QVariantAnimation(label)
        anim.setDuration(CHECK_MS)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.OutCubic)

        def step(k: Any) -> None:
            try:
                label.setPixmap(check_pixmap(size, color, float(k)))
            except RuntimeError:
                anim.stop()

        anim.valueChanged.connect(step)
        label.setProperty("_check_anim", anim)
        step(0.0)
        anim.start()
        return True
    except RuntimeError:
        return False

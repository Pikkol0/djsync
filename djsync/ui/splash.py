"""Écran de démarrage : s'affiche dès le double-clic, pendant le chargement des modules lourds et la
construction de la fenêtre. Logo, nom, étape, version ; 1.5.0-rc.4 (C311) : barre d'avancement et étape du
démarrage (ui/startup.py), comme l'écran du lanceur Windows, qui le remplace dans l'exe Windows (un seul écran).

1.5.0 (C268) : une onde traverse les barres du logo, redessinée à chaque fois que Qt reprend la main pendant
le chargement (le fil principal est occupé : l'onde peut sauter). Fixe en mode léger (« on ») et quand le
système réduit les animations. L'écran natif de PyInstaller, lui, reste fixe.

1.5.0-rc.4 (C311) : plus d'écran natif de PyInstaller (Tcl/Tk) ; `close_native` reste sans effet pour les
exécutables d'avant.
"""
from __future__ import annotations

import json
import logging
import sys
from typing import Any, Optional

from .. import full_version
from .palettes import DEFAULT_THEME, DIM, PALETTES, SURFACE, TEXT

log = logging.getLogger(__name__)

WIDTH, HEIGHT = 320, 214



_native_closed = False


def close_native() -> None:
    """Ferme l'écran natif de l'exe (une seule fois : un 2e appel ne fait rien)."""
    global _native_closed
    if _native_closed:
        return
    _native_closed = True
    try:
        import pyi_splash

        pyi_splash.close()
    except Exception:  # noqa: BLE001 - pas d'écran natif (lancement depuis les sources)
        log.debug("Ignored error in close_native", exc_info=True)  # 1.4.3 (A3-4)


def _saved() -> dict:
    try:
        from ..settings import Settings

        data = json.loads(Settings.path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001 - pas encore de réglages
        return {}


def _saved_accent() -> str:
    """Couleur choisie dans les Paramètres, lue sans charger toute l'application."""
    try:
        theme = _saved().get("theme", DEFAULT_THEME)
    except Exception:  # noqa: BLE001 - pas encore de réglages : couleur par défaut
        log.debug("Handled error in _saved_accent", exc_info=True)  # 1.4.3 (A3-4)
        theme = DEFAULT_THEME
    from .palettes import RETIRED

    if isinstance(theme, str) and len(theme) == 7 and theme.startswith("#"):      # 1.5.0-rc.5 (B151) : « Autre… »
        return theme
    return PALETTES.get(RETIRED.get(theme, theme), PALETTES[DEFAULT_THEME])


class Splash:
    """Fenêtre sans bordure, centrée (Qt gère le DPI). `close()` est idempotent."""

    def __init__(self, app: Any) -> None:
        from PySide6.QtCore import QElapsedTimer, Qt, QTimer
        from PySide6.QtWidgets import QSplashScreen

        self.app = app
        self.accent = _saved_accent()
        self.step, self.percent = 0, 0                     # 1.5.0-rc.4 (C311) : étape et avancement
        self._scales: Any = None
        self.ratio = app.primaryScreen().devicePixelRatio() if app.primaryScreen() else 1.0
        self.widget: Optional[QSplashScreen] = QSplashScreen(self.frame(None), Qt.WindowStaysOnTopHint)
        # 1.5.0 (C268) : onde du logo, sauf mode léger forcé ou animations réduites par le système
        self._clock = QElapsedTimer()
        self._clock.start()
        self.timer: Any = None
        if sys.platform == "darwin":            # 1.5.1 (B165) : à l'écran tout de suite, avant tout le reste
            from .macos import wait_shown

            self.widget.show()
            self.widget.raise_()
            log.info("Startup screen shown in %d ms", wait_shown(self.widget))
        from . import motion

        motion.set_light(_saved().get("light_mode") == "on")
        if motion.enabled():
            self.timer = QTimer()
            self.timer.setInterval(40)
            self.timer.timeout.connect(self._tick)
            self.timer.start()
        self.widget.show()
        app.processEvents()

    def _tick(self) -> None:
        from .logo import wave_scales

        if self.widget is not None:
            self._scales = wave_scales(self._clock.elapsed() / 1000.0)
            self.widget.setPixmap(self.frame(self._scales))

    def set_step(self, step: int, percent: int) -> None:
        """1.5.0-rc.4 (C311) : étape du démarrage et avancement (0-100), redessinés tout de suite."""
        self.step, self.percent = int(step), max(self.percent, max(0, min(100, int(percent))))
        if self.widget is not None:
            self.widget.setPixmap(self.frame(self._scales))
            self.app.processEvents()
            self._flush()

    def paint_step(self, step: int, percent: int) -> None:
        """1.5.1 (B165) : avancement redessiné SANS traiter d'évènement : la fenêtre principale se construit."""
        from .logo import wave_scales

        self.step, self.percent = int(step), max(self.percent, max(0, min(100, int(percent))))
        if self.widget is not None:
            if self.timer is not None:
                self._scales = wave_scales(self._clock.elapsed() / 1000.0)
            self.widget.setPixmap(self.frame(self._scales))
            self._flush()

    @staticmethod
    def _flush() -> None:
        if sys.platform == "darwin":
            from .macos import flush

            flush()

    def step_text(self) -> str:
        from .startup import STEP_KEYS

        key = STEP_KEYS.get(self.step)
        if not key:
            return "Loading…"
        try:
            from ..i18n import set_language, t

            lang = _saved().get("language")
            if lang in ("en", "fr"):
                set_language(lang)
            return t(key)
        except Exception:  # noqa: BLE001
            return "Loading…"

    def frame(self, scales: Any) -> Any:
        """Image de l'écran, logo avec la hauteur de barres `scales` (None : au repos)."""
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QColor, QFont, QPainter, QPixmap

        from .logo import draw_logo

        app, ratio, accent = self.app, self.ratio, self.accent
        pm = QPixmap(int(WIDTH * ratio), int(HEIGHT * ratio))
        pm.setDevicePixelRatio(ratio)
        pm.fill(QColor(SURFACE))
        p = QPainter(pm)
        p.setPen(QColor(DIM))
        p.drawRect(0, 0, WIDTH - 1, HEIGHT - 1)
        draw_logo(p, (WIDTH - 56) / 2, 30, 56, accent, scales)
        f = QFont(app.font())
        from .theme import pt_scale            # 1.5.1 (B164) : mêmes tailles que sous Windows

        scale = pt_scale()
        f.setPointSizeF(18 * scale)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(TEXT))
        p.drawText(0, 96, WIDTH, 34, Qt.AlignCenter, "DJSync")
        f.setPointSizeF(9 * scale)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(DIM))
        p.drawText(0, 132, WIDTH, 20, Qt.AlignCenter, self.step_text())
        # 1.3.0-rc.3 (C31) : version exacte sur sa propre ligne, dans la couleur choisie, bien lisible
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(accent))
        p.drawText(0, 154, WIDTH, 20, Qt.AlignCenter, f"v{full_version()}")
        # 1.5.0-rc.4 (C311) : barre d'avancement (piste, puis la part faite dans la couleur choisie)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        x, y, w, h = 40, 188, WIDTH - 80, 5
        track = QColor(TEXT)
        track.setAlpha(40)
        p.setBrush(track)
        p.drawRoundedRect(x, y, w, h, h / 2, h / 2)
        if self.percent > 0:
            p.setBrush(QColor(accent))
            p.drawRoundedRect(x, y, max(h, w * self.percent / 100), h, h / 2, h / 2)
        p.end()
        return pm

    def close(self) -> None:
        timer, self.timer = getattr(self, "timer", None), None
        if timer is not None:
            timer.stop()
        w, self.widget = self.widget, None
        if w is not None:
            w.close()
            w.deleteLater()


def show(app: Any) -> Optional[Splash]:
    """Affiche l'écran de démarrage. 1.3.0-rc.4 (B24) : toujours, y compris dans l'exe Windows, dont
    l'écran natif vient d'être fermé (voir launcher.main)."""
    try:
        return Splash(app)
    except Exception:  # noqa: BLE001 - pas d'écran : on s'en passe
        log.debug("Handled error in show", exc_info=True)  # 1.4.3 (A3-4)
        return None

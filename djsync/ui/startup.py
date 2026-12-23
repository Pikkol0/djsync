"""1.5.0-rc.4 (C311) : avancement du démarrage, montré sur un seul écran.

Windows (exe d'un seul fichier) : l'écran est celui du lanceur (packaging/launcher/launcher.c), affiché dès le clic ;
l'application lui envoie ses étapes (WM_APP+1 : avancement 0-100, étape) et lui dit quand sa fenêtre est prête
(WM_APP+2). Ailleurs (Mac, Linux, sources) : l'écran Qt (ui/splash.py) montre la même barre et les mêmes étapes.

Les couleurs de l'écran du lanceur sont celles du dernier lancement : l'application les écrit dans `splash.txt`
(dossier des réglages, `.djsync/data` à côté de DJSync.exe), lu par le lanceur au clic suivant.
"""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Any, Optional

log = logging.getLogger(__name__)

# Étapes : mêmes numéros que dans launcher.c
STEP_CHECK, STEP_UPDATE, STEP_START, STEP_MODULES, STEP_LIBRARY = 1, 2, 3, 4, 5
STEP_KEYS = {STEP_CHECK: "startup.check", STEP_UPDATE: "startup.update", STEP_START: "startup.start",
             STEP_MODULES: "startup.modules", STEP_LIBRARY: "startup.library"}
WM_APP = 0x8000
WM_DJ_PROGRESS, WM_DJ_READY = WM_APP + 1, WM_APP + 2

_qt_screen: Any = None              # écran Qt en cours (ui/splash.Splash), s'il y en a un
_last = (0, 0)


def launcher_window() -> int:
    """Fenêtre de l'écran du lanceur (0 : pas de lanceur, ou pas sous Windows)."""
    if sys.platform != "win32":
        return 0
    try:
        return int(os.environ.get("DJSYNC_SPLASH_HWND", "0") or 0)
    except ValueError:
        return 0


def _post(msg: int, wparam: int, lparam: int) -> bool:
    hwnd = launcher_window()
    if not hwnd:
        return False
    try:
        import ctypes

        user32 = ctypes.windll.user32                    # type: ignore[attr-defined]
        user32.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
        return bool(user32.PostMessageW(ctypes.c_void_p(hwnd), msg, wparam, lparam))
    except Exception:  # noqa: BLE001 - l'écran est un confort : jamais bloquant
        log.debug("startup post", exc_info=True)
        return False


def attach(screen: Any) -> None:
    """L'écran Qt qui montre l'avancement (None : aucun)."""
    global _qt_screen
    _qt_screen = screen
    if screen is not None and _last[0]:
        screen.set_step(*_last)


def report(step: int, percent: int) -> None:
    """Étape et avancement (0-100) du démarrage de l'application."""
    global _last
    percent = max(0, min(100, int(percent)))
    _last = (step, percent)
    _post(WM_DJ_PROGRESS, percent, step)
    if _qt_screen is not None:
        try:
            _qt_screen.set_step(step, percent)
        except Exception:  # noqa: BLE001
            log.debug("startup screen", exc_info=True)


# 1.5.1 (B165) : modules lourds, chargés l'un après l'autre sur Mac pour rendre la main entre deux (sinon, l'écran de
# démarrage reste figé, ou n'apparaît pas) ; ailleurs, `from .app import DJSyncApp` les charge d'un coup, comme avant
HEAVY = ("requests", "mutagen", "numpy", "PIL.Image", "sqlalchemy", "djsync.core.engine", "djsync.core.search",
         "djsync.db.usb_library", "djsync.db.local_library", "djsync.audio.player", "djsync.ui.controller",
         "djsync.ui.widgets", "djsync.ui.table", "djsync.ui.views.library_view", "djsync.ui.views.settings_view")


def load_modules(first: int, last: int) -> None:
    """1.5.1 (B165) : Mac : modules lourds chargés un par un, avancement redessiné entre chaque."""
    if sys.platform != "darwin" or _qt_screen is None:
        return
    import importlib

    for i, name in enumerate(HEAVY):
        try:
            importlib.import_module(name)
        except Exception:  # noqa: BLE001 - la vraie erreur, s'il y en a une, viendra de l'import normal
            log.debug("startup import %s", name, exc_info=True)
        report(STEP_MODULES, first + (last - first) * (i + 1) // len(HEAVY))


def building(done: int, total: int) -> None:
    """1.5.1 (B165) : Mac : une page de plus est construite (aucun évènement traité : la fenêtre n'est pas prête)."""
    global _last
    if sys.platform != "darwin" or _qt_screen is None:
        return
    _last = (STEP_LIBRARY, 65 + 30 * done // max(1, total))
    try:
        _qt_screen.paint_step(*_last)
    except Exception:  # noqa: BLE001
        log.debug("startup screen", exc_info=True)


def ready() -> None:
    """La fenêtre est prête : l'écran du lanceur se ferme (l'écran Qt est fermé par la fenêtre)."""
    _post(WM_DJ_READY, 0, 0)
    os.environ.pop("DJSYNC_SPLASH_HWND", None)          # une seule fois (et pas pour un programme lancé ensuite)


def look_text(accent: str, bg: str, surface: str, text: str, dim: str, lang: str) -> str:
    return f"accent={accent}\nbg={bg}\nsurface={surface}\ntext={text}\ndim={dim}\nlang={lang}\n"


def write_look(folder: Optional[Path] = None) -> bool:
    """Couleurs du style choisi pour l'écran du prochain lancement (seulement si elles ont changé)."""
    try:
        from ..i18n import get_language
        from ..settings import settings_dir
        from . import theme

        folder = folder or settings_dir()
        body = look_text(theme.ACCENT, theme.BG, theme.SURFACE, theme.TEXT, theme.DIM, get_language())
        path = Path(folder) / "splash.txt"
        try:
            if path.read_text(encoding="utf-8") == body:
                return False
        except OSError:
            pass
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
        return True
    except Exception:  # noqa: BLE001 - confort : jamais bloquant
        log.debug("write_look", exc_info=True)
        return False

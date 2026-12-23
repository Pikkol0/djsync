"""1.5.1 (B165) : affichage réel de l'écran de démarrage sur Mac.

macOS ne montre une fenêtre qu'au prochain passage dans sa boucle d'évènements : Qt la disait affichée, mais le
chargement des modules commençait aussitôt et rien n'apparaissait avant la fin (mesuré : 0,1 à 0,6 s visible sur 4 à
6 s de démarrage). `wait_shown` rend la main au système un court instant ; `flush` envoie tout de suite à l'écran ce
qui vient d'être dessiné, sans traiter d'évènement (la fenêtre principale est peut-être à moitié construite).
"""
from __future__ import annotations

import logging
import sys
from typing import Any

log = logging.getLogger(__name__)

SHOW_MIN_MS, SHOW_MAX_MS = 100, 300
_flush: Any = None


def flush() -> bool:
    """[CATransaction flush] : dessins en attente envoyés à l'écran maintenant."""
    global _flush
    if sys.platform != "darwin":
        return False
    try:
        if _flush is None:
            import ctypes

            objc = ctypes.cdll.LoadLibrary("/usr/lib/libobjc.A.dylib")
            objc.objc_getClass.restype = objc.sel_registerName.restype = ctypes.c_void_p
            objc.objc_getClass.argtypes = objc.sel_registerName.argtypes = [ctypes.c_char_p]
            cls, sel = objc.objc_getClass(b"CATransaction"), objc.sel_registerName(b"flush")
            if not cls:
                return False
            send = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)(("objc_msgSend", objc))
            _flush = lambda: send(cls, sel)  # noqa: E731
        _flush()
        return True
    except Exception:  # noqa: BLE001 - simple confort : jamais bloquant
        log.debug("CATransaction flush", exc_info=True)
        return False


def wait_shown(widget: Any, max_ms: int = SHOW_MAX_MS) -> int:
    """Rend la main au système jusqu'à ce que la fenêtre soit à l'écran (`max_ms` au plus) ; durée en ms."""
    from PySide6.QtCore import QElapsedTimer, QEventLoop, QTimer

    clock = QElapsedTimer()
    clock.start()
    loop = QEventLoop()

    def look() -> None:
        win = widget.windowHandle()
        if clock.elapsed() >= max_ms or (clock.elapsed() >= SHOW_MIN_MS and win is not None and win.isExposed()):
            loop.quit()

    timer = QTimer()
    timer.setInterval(15)
    timer.timeout.connect(look)
    timer.start()
    loop.exec()
    timer.stop()
    flush()
    return int(clock.elapsed())

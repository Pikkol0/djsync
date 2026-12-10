"""1.5.0-rc.2 (C299) : cadre de fenêtre natif pour le style iOS (macOS en rc.2).

Windows 11 : barre de titre sombre (si le fond l'est), matériau Mica sur la barre de titre et coins arrondis, par
l'API DWM (sans dépendance). Ailleurs, et sous Windows 10 : rien (macOS a déjà son cadre natif ; Linux : celui du
bureau). Le verre du volet et du lecteur est imité dans la feuille de style (dégradés translucides) : Qt Widgets ne
sait pas flouter ce qui est derrière un widget.
"""
from __future__ import annotations

import logging
import sys
from typing import Any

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

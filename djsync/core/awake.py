"""1.5.1 (C357) : pas de mise en veille pendant une tâche longue (téléchargement, analyse, copie vers la clé).

Seule la veille automatique de l'ordinateur est retenue : l'écran peut s'éteindre, et une mise en veille demandée
(menu, capot fermé) passe toujours. Windows : SetThreadExecutionState ; macOS : `caffeinate`, lié à DJSync (il
s'arrête avec lui, même après un plantage). Linux : rien."""
from __future__ import annotations

import logging
import os
import subprocess
import sys
from typing import Any, Optional

log = logging.getLogger(__name__)

ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001


class KeepAwake:
    """`set(True)` au début d'une tâche, `set(False)` quand il n'y en a plus. Toujours appelé depuis le même fil
    (celui de l'interface) : sous Windows, l'état appartient au fil. N'échoue jamais."""

    def __init__(self, platform: str = sys.platform) -> None:
        self.platform = platform
        self.on = False
        self._proc: Optional[Any] = None

    def set(self, wanted: bool) -> None:
        if wanted == self.on:
            return
        self.on = wanted
        try:
            if self.platform == "win32":
                self._windows(wanted)
            elif self.platform == "darwin":
                self._mac(wanted)
        except Exception as exc:  # noqa: BLE001 - une aide : la tâche continue sans elle
            log.info("Sleep not %s: %s", "held" if wanted else "released", exc)

    def _windows(self, wanted: bool) -> None:
        import ctypes

        state = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if wanted else 0)
        if not ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(state)):   # type: ignore[attr-defined]
            log.info("SetThreadExecutionState refused")

    def _mac(self, wanted: bool) -> None:
        if wanted:
            self._proc = subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(os.getpid())],
                                          stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                          stderr=subprocess.DEVNULL)
            return
        proc, self._proc = self._proc, None
        if proc is not None:
            proc.terminate()
            proc.wait(timeout=2)

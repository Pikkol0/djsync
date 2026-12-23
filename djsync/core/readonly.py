"""1.5.1 (B168) : clé ou carte SD en lecture seule (verrou de la carte, disque monté sans écriture).

`is_read_only_error` reconnaît l'erreur d'écriture, y compris derrière un « Backup failed: … » (cause d'origine), sans la
confondre avec un fichier tenu par un autre programme : le « readonly database » de SQLite ne compte que si le volume
refuse vraiment l'écriture.
"""
from __future__ import annotations

import errno
import logging
import os
import sys
from pathlib import Path
from typing import Any, Optional

log = logging.getLogger(__name__)

ERROR_WRITE_PROTECT = 19                    # Windows : « The media is write protected »
_WORDS = ("read-only file system", "errno 30]", "winerror 19]")
_MAYBE = ("readonly database", "unable to open database")      # SQLite : à confirmer en regardant le volume


def volume_read_only(root: Any) -> bool:
    """Le volume est-il monté en lecture seule ? Rien n'est écrit. False si on ne sait pas."""
    if not root:
        return False
    try:
        if sys.platform == "win32":
            import ctypes

            flags = ctypes.c_uint32(0)
            drive = os.path.splitdrive(str(root))[0] + "\\"
            ok = ctypes.windll.kernel32.GetVolumeInformationW(      # type: ignore[attr-defined]
                ctypes.c_wchar_p(drive), None, 0, None, None, ctypes.byref(flags), None, 0)
            return bool(ok and flags.value & 0x00080000)            # FILE_READ_ONLY_VOLUME
        return bool(os.statvfs(Path(root)).f_flag & os.ST_RDONLY)
    except Exception:  # noqa: BLE001 - simple aiguillage du message
        log.debug("volume_read_only", exc_info=True)
        return False


def is_read_only_error(exc: Optional[BaseException], root: Any = None) -> bool:
    """L'erreur (ou l'une de ses causes) vient-elle d'un volume en lecture seule ? `root` : la clé concernée."""
    seen = 0
    while exc is not None and seen < 8:
        if isinstance(exc, OSError) and (exc.errno == errno.EROFS
                                         or getattr(exc, "winerror", None) == ERROR_WRITE_PROTECT):
            return True
        text = str(exc).lower()
        if any(k in text for k in _WORDS):
            return True
        if any(k in text for k in _MAYBE) and volume_read_only(root):
            return True
        exc = exc.__cause__ or exc.__context__
        seen += 1
    return False

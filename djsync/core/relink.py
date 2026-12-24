"""1.5.1 (B169) : quel fichier proposer à un son introuvable ?

Avant : le premier fichier du même nom trouvé sur la clé, sans rien vérifier. Un nom courant (« 01 - Intro.mp3 ») pouvait
désigner un autre son, ou un fichier dont un autre son de la bibliothèque se sert déjà (erreur à la validation).
Maintenant : un fichier libre, et le même son : même taille que l'ancien fichier, ou même durée à 2 s près.
"""
from __future__ import annotations

import logging
import os
import unicodedata
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

log = logging.getLogger(__name__)

TOLERANCE_S = 2


def path_key(path: Any) -> str:
    """Même fichier = même clé, quelles que soient la casse et la forme des accents."""
    return unicodedata.normalize("NFC", os.path.normpath(str(path))).casefold()


def file_duration(path: Path) -> Optional[float]:
    """Durée lue dans l'en-tête ; None si illisible."""
    try:
        import mutagen

        audio = mutagen.File(str(path))
        length = float(getattr(getattr(audio, "info", None), "length", 0) or 0)
        return length or None
    except Exception:  # noqa: BLE001 - fichier illisible : on ne sait pas
        log.debug("Duration of %s", path, exc_info=True)
        return None


def same_sound(track: Any, path: Path, duration: Callable[[Path], Optional[float]] = file_duration) -> Optional[bool]:
    """Ce fichier est-il celui du son ? None : impossible à dire (ni taille ni durée connues)."""
    try:
        size = path.stat().st_size
    except OSError:
        return False
    if size and size == int(getattr(track, "file_size", 0) or 0):
        return True
    wanted, got = float(getattr(track, "duration_seconds", 0) or 0), duration(path)
    if not wanted or got is None:
        return None
    return abs(int(got) - wanted) <= TOLERANCE_S


def match_files(missing: Sequence[Tuple[Any, str]], files: Dict[str, List[Path]], owners: Dict[str, Any],
                duration: Callable[[Path], Optional[float]] = file_duration
                ) -> Tuple[Dict[int, Tuple[Path, bool]], Dict[int, List[Any]]]:
    """`missing` : (son, chemin attendu) ; `files` : fichiers par nom (casefold) ; `owners` : {path_key: son} des
    fichiers déjà utilisés. Renvoie ({id: (fichier libre, certain ?)}, {id: sons qui se servent déjà du bon fichier}).
    Un fichier n'est proposé qu'à un seul son."""
    found: Dict[int, Tuple[Path, bool]] = {}
    used: Dict[int, List[Any]] = {}
    taken = set()
    for track, expected in missing:
        maybe: Optional[Path] = None
        for f in files.get(Path(expected).name.casefold(), ()):
            key = path_key(f)
            if key in taken or not f.is_file():
                continue
            same = same_sound(track, f, duration)
            if same is False:
                continue
            owner = owners.get(key)
            if owner is not None:
                if same and owner.content_id != track.content_id:
                    used.setdefault(track.content_id, []).append(owner)
                continue
            if same:
                found[track.content_id] = (f, True)
                break
            maybe = maybe or f
        if track.content_id not in found and maybe is not None:
            found[track.content_id] = (maybe, False)
        if track.content_id in found:
            taken.add(path_key(found[track.content_id][0]))
    return found, used


def owners_of(tracks: Iterable[Any], absolute: Callable[[Any], Path]) -> Dict[str, Any]:
    return {path_key(absolute(x)): x for x in tracks}

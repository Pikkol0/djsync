"""1.5.1 (B175) : noms de fichiers et de dossiers acceptés par Windows, macOS, Linux et les clés FAT32 / exFAT."""
from __future__ import annotations

import re

_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
# Noms de périphériques, refusés par Windows même suivis d'une extension (« AUX », « con.mp3 »)
_RESERVED = re.compile(r"^(CON|PRN|AUX|NUL|COM[0-9\u00b9\u00b2\u00b3]|LPT[0-9\u00b9\u00b2\u00b3])\s*(\..*)?$", re.IGNORECASE)


def safe_component(name: str, max_len: int) -> str:
    """`name` utilisable comme nom de fichier ou de dossier (sans extension) ; "" s'il ne reste rien. Coupé à
    `max_len` caractères, sans espace ni point à la fin : Windows les retire, le chemin écrit dans la base ne serait
    plus celui du disque."""
    cleaned = _FORBIDDEN.sub("_", name or "").strip(" .")[:max_len].rstrip(" .")
    return f"_{cleaned}"[:max_len] if _RESERVED.match(cleaned) else cleaned

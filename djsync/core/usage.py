"""1.4.5 (C243–C246, C249) : suivi d'usage sans serveur et sans donnée personnelle.

Signal quotidien (C243) : au plus une fois par jour, l'app télécharge un tout petit fichier joint à SA
release GitHub ; GitHub compte les téléchargements de chaque fichier. Le nom du fichier dit seulement :
- le système (windows, mac, linux) — la version est celle de la release (C244) ;
- premier signal de cette installation ou non (new / back, C245) ;
- la session précédente s'est-elle fermée proprement (ok / crash, C246).
Rien d'autre n'est envoyé : ni identifiant, ni contenu de la bibliothèque. Pas de signal depuis les sources
(version de développement) ni pendant les tests. Hors ligne : rien, sans message.

Compteurs (C249) : nombre d'utilisations de quelques fonctions (pages ouvertes, tâches lancées, sources de
téléchargement), gardés sur l'ordinateur et joints seulement à « Envoyer mes logs ».
"""
from __future__ import annotations

import json
import logging
import os
import sys
import threading
import time
from datetime import date
from pathlib import Path
from typing import Callable, Dict, List, Optional

log = logging.getLogger(__name__)

STATE_FILE = "usage.json"
MARKER_FILE = "session.running"
ASSET_URL = "https://github.com/{repo}/releases/download/v{version}/{asset}"
FLUSH_EVERY_S = 60.0


def platform_name() -> str:
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "mac"
    return "linux"


def asset_name(platform: str, first: bool, crashed: bool) -> str:
    """Nom du fichier joint à chaque release (packaging/usage_assets.py écrit les 12 combinaisons)."""
    return f"usage-{platform}-{'new' if first else 'back'}-{'crash' if crashed else 'ok'}.txt"


def all_assets() -> List[str]:
    return [asset_name(p, f, c) for p in ("windows", "mac", "linux") for f in (True, False) for c in (False, True)]


def enabled() -> bool:
    """Seulement l'app construite (version exacte connue), jamais pendant les tests."""
    from .. import BUILD_VERSION

    if os.environ.get("DJSYNC_NO_USAGE") or os.environ.get("PYTEST_CURRENT_TEST"):
        return False
    return bool(BUILD_VERSION)


class Usage:
    def __init__(self, folder: Path) -> None:
        self.folder = Path(folder)
        self.crashed = False                       # la session précédente ne s'est pas fermée proprement
        self._lock = threading.Lock()
        self._state: Dict = self._load()
        self._dirty = False
        self._last_flush = time.monotonic()

    # ------------------------------------------------------------------ fichiers
    def _load(self) -> Dict:
        try:
            data = json.loads((self.folder / STATE_FILE).read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def flush(self) -> None:
        with self._lock:
            if not self._dirty:
                return
            data = json.dumps(self._state, ensure_ascii=False, indent=0, sort_keys=True)
            self._dirty = False
            self._last_flush = time.monotonic()
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            tmp = self.folder / (STATE_FILE + ".tmp")
            tmp.write_text(data, encoding="utf-8")
            tmp.replace(self.folder / STATE_FILE)
        except OSError as exc:
            log.debug("Usage state not saved: %s", exc)

    # ------------------------------------------------------------------ session (C246)
    def session_start(self) -> None:
        marker = self.folder / MARKER_FILE
        self.crashed = marker.exists()
        if self.crashed:
            log.info("Previous session did not close cleanly")
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            marker.write_text(str(os.getpid()), encoding="utf-8")
        except OSError:
            log.debug("Session marker not written", exc_info=True)

    def session_end(self) -> None:
        self.flush()
        try:
            (self.folder / MARKER_FILE).unlink()
        except OSError:
            pass

    # ------------------------------------------------------------------ signal quotidien (C243–C245)
    def due(self, today: Optional[str] = None) -> bool:
        return self._state.get("last_ping") != (today or date.today().isoformat())

    def ping(self, version: str, repo: str, get: Optional[Callable[[str], int]] = None,
             today: Optional[str] = None) -> Optional[str]:
        """Télécharge le fichier du jour (une fois par jour). Renvoie son nom, ou None (déjà fait, échec)."""
        today = today or date.today().isoformat()
        if not self.due(today):
            return None
        first = not self._state.get("pinged")
        asset = asset_name(platform_name(), first, self.crashed)
        url = ASSET_URL.format(repo=repo, version=version, asset=asset)
        try:
            status = (get or _http_get)(url)
        except Exception as exc:  # noqa: BLE001 - hors ligne : rien
            log.debug("Usage signal not sent: %s", exc)
            return None
        if status != 200:
            log.debug("Usage signal: HTTP %s for %s", status, asset)
            return None
        with self._lock:
            self._state["last_ping"] = today
            self._state["pinged"] = True
            self._dirty = True
        self.flush()
        return asset

    def ping_later(self, version: str, repo: str, delay: float = 30.0) -> None:
        """En arrière-plan, après le démarrage (jamais pendant l'ouverture de l'app)."""
        if not enabled() or not self.due():
            return

        def run() -> None:
            time.sleep(delay)
            self.ping(version, repo)

        threading.Thread(target=run, name="usage-signal", daemon=True).start()

    # ------------------------------------------------------------------ compteurs (C249)
    def count(self, name: str, n: int = 1) -> None:
        if not name:
            return
        with self._lock:
            counters = self._state.setdefault("counters", {})
            counters[name] = int(counters.get(name, 0)) + n
            self._dirty = True
            late = time.monotonic() - self._last_flush > FLUSH_EVERY_S
        if late:
            self.flush()

    def counters(self) -> Dict[str, int]:
        with self._lock:
            return dict(self._state.get("counters") or {})

    def report(self) -> List[str]:
        """Lignes jointes à « Envoyer mes logs »."""
        c = self.counters()
        if not c:
            return ["Feature counters: none yet"]
        return ["Feature counters (since 1.4.5): " + ", ".join(f"{k} {v}" for k, v in sorted(c.items()))]


def _http_get(url: str) -> int:
    import requests

    with requests.get(url, timeout=15, stream=True, allow_redirects=True,
                      headers={"User-Agent": "DJSync"}) as resp:
        for _chunk in resp.iter_content(1024):
            pass
        return resp.status_code


_USAGE: Optional[Usage] = None


def get() -> Usage:
    """L'objet de la session (dossier des réglages)."""
    global _USAGE
    if _USAGE is None:
        from ..settings import settings_dir

        _USAGE = Usage(settings_dir())
    return _USAGE


def count(name: str, n: int = 1) -> None:
    """Compteur C249 ; ne lève jamais."""
    try:
        get().count(name, n)
    except Exception:  # noqa: BLE001
        log.debug("Usage counter failed", exc_info=True)

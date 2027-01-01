"""Contrôleur : toute la logique de l'application, SANS widget.

Les vues appellent ces méthodes ; les opérations lentes (réseau, base, FFmpeg, analyse) tournent
dans des threads (UiDispatcher) et rappellent la vue dans le thread UI. Les vues écoutent des
évènements : "drive", "drives", "library", "downloads", "download_update", "message",
"navigate", "player", "queue", "zoom", "rebuild_ui".

V0.2.0 : découpé par sujet (ce fichier : évènements, clé USB, recherche, import, réglages) :
  * ctrl/library_ops.py : bibliothèque, playlists, export.pdb, analyse, doublons, grille ;
  * ctrl/downloads.py   : file de téléchargements ;
  * ctrl/playback.py    : lecture, file d'écoute (précédent / suivant), formes d'onde.
"""
from __future__ import annotations

import logging
import os
import sys
import shutil
import tempfile
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple, Union

from .. import portable
from ..audio.player import AudioPlayer
from ..core.readonly import is_read_only_error
from ..core.service import MusicService
from ..core.spotify import SpotifyError, parse_text_list
from ..core.urlimport import UrlImportError
from ..db import (
    DatabaseLockedError, DriveNotFoundError, LibraryError, RekordboxUsbLibrary, UsbDrive,
    drive_from_letter, find_unprepared_drives, find_usb_drives,
)
from ..db.errors import (
    DatabaseOpenError, DuplicatePlaylistError, FileUsedError, KeyFullError, PlaylistNotFoundError, ReadOnlyError,
    ShmRepairError, TrackNotFoundError, UnsupportedFormatError,
)
from ..db import local_library as _local
from ..db.backups import RestoreBusyError
from ..db.local_library import LocalRekordbox, LocalRekordboxLibrary, find_local_rekordbox
from ..i18n import get_language, t
from ..models import (
    Candidate, DownloadJob, PlaylistInfo, SearchMode, SpotifyPlaylist, SpotifyTrack, TrackResult, UrlKind,
)
from ..settings import Settings, settings_dir
from .ctrl.downloads import DownloadsMixin
from .ctrl.engine import EngineMixin
from .ctrl.tools import ToolsMixin
from .ctrl.backups import BackupsMixin
from .ctrl.curation import CurationMixin
from .ctrl.diagnostic import DiagnosticMixin
from .ctrl.imports import ImportsMixin
from .ctrl.soulseek import SoulseekMixin
from .ctrl.improve import ImproveMixin
from .ctrl.library_ops import DriveSummary, LibraryOpsMixin, TaskHandle  # noqa: F401 (ré-export)
from .ctrl.playback import PlaybackMixin, QueueItem  # noqa: F401 (ré-export)
from .runner import UiDispatcher

log = logging.getLogger(__name__)

Callback = Callable[[Any], None]
UPDATE_DELAY_MS = 6000       # nouvelle version de DJSync : vérifiée après le démarrage
POLL_MS = 4000


# 1.4.3 (A3-3) : déplacé dans core.nettools (core n'importe plus l'interface) ; gardé ici pour les appels existants
from ..core.nettools import _OFFLINE, is_offline_error  # noqa: E402,F401


# 1.4.0-rc.2 (B64, B66, B60) : erreurs fréquentes des sources, dites avec ce qu'il faut faire
def known_error(exc: Any) -> str:
    """Clé de traduction d'une erreur connue de téléchargement ("" sinon)."""
    text = str(exc).lower()
    if "confirm you" in text and "not a bot" in text:
        return "error.youtube_bot"
    if type(exc).__name__ == "ProtectedTrackError" or "drm protected" in text:
        return "error.drm"
    if "banned" in text and "soulseek" in text:
        return "error.slsk_banned"
    if "cookie" in text and ("could not copy" in text or "decrypt" in text):     # 1.4.0-rc.4 (B82)
        return "error.browser_cookies"
    if "soundcloud" in text and ("http error 404" in text or "404: not found" in text):
        return "error.sc_private"
    return ""


def _same_path(a: Any, b: Any) -> bool:
    try:
        return Path(a).resolve() == Path(b).resolve()
    except OSError:
        return str(a) == str(b)


def _open_root(ctrl: Any) -> Any:
    """Racine de la clé ouverte (None : aucune, ou bibliothèque de l'ordinateur)."""
    return None if getattr(ctrl, "is_local", False) else getattr(getattr(ctrl, "drive", None), "root", None)


def _flush() -> None:
    import os

    if hasattr(os, "sync"):
        os.sync()


_last_eject: Dict[str, str] = {"reason": "", "name": ""}     # 1.4.3 (A7-4) : raison du dernier refus


def eject_volume(root: Any) -> bool:
    """Éjection système (Windows : comme « Éjecter » dans l'Explorateur). True si réussie."""
    import subprocess
    import sys

    root = str(root)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    if sys.platform == "win32":                    # 1.4.3 (A7-4) : comme « Retirer en toute sécurité » (Sleeve)
        from ..core import win_eject

        try:
            win_eject.eject(root if win_eject.drive_letter(root) else root.rstrip("\\/")[:2] + "\\")
            log.info("Drive %s ejected (Plug and Play request)", root)
            return True
        except win_eject.EjectError as exc:
            log.info("Drive %s not ejected: %s", root, exc)
            _last_eject["reason"], _last_eject["name"] = exc.reason, exc.name
            if exc.reason != "failed":
                return False
        except Exception as exc:  # noqa: BLE001 - appel système indisponible : ancienne méthode (Explorateur)
            log.info("Plug and Play eject unavailable (%s): Explorer eject", exc)
    try:
        if sys.platform == "win32":
            letter = root.rstrip("\\/")[:2]
            script = (f"$d=(New-Object -ComObject Shell.Application).Namespace(17).ParseName('{letter}');"
                      "if($d){$d.InvokeVerb('Eject')}; Start-Sleep -Milliseconds 1500;"
                      f"if(Test-Path '{letter}\\'){{exit 1}}")
            proc = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                                  capture_output=True, timeout=30, creationflags=flags)
            return proc.returncode == 0
        cmd = ["diskutil", "eject", root] if sys.platform == "darwin" else ["gio", "mount", "-e", root]
        proc = subprocess.run(cmd, capture_output=True, timeout=30, creationflags=flags)
        if proc.returncode == 0:                    # 1.5.1 (B167) : noté au journal, comme sous Windows
            log.info("Drive %s ejected (%s)", root, cmd[0])
            return True
        said = (proc.stderr or proc.stdout or b"").decode("utf-8", "replace").strip()
        log.info("Drive %s not ejected (%s, code %s): %s", root, cmd[0], proc.returncode, said[:300])
        return False
    except (OSError, subprocess.SubprocessError) as exc:
        log.info("Drive %s not ejected: %s", root, exc)
        return False


SLOW_POLL_S = 0.1          # 1.3.2-rc.4 (B50) : un contrôle des clés plus long est noté au journal
_slow_polls = {"n": 0}


def _note_slow_poll(base: float, drives: float, rekordbox: float, blank: float) -> None:
    """1.3.2-rc.4 (B50) : durée de chaque partie du contrôle des clés, notée si le total dépasse 100 ms
    (les 5 premières fois, puis une fois sur 50), pour retrouver ce qui fige l'app s'il en reste."""
    total = base + drives + rekordbox + blank
    if total < SLOW_POLL_S:
        return
    _slow_polls["n"] += 1
    n = _slow_polls["n"]
    if n <= 5 or n % 50 == 0:
        log.info("Slow drive check: %.0f ms (open library %.0f, drives %.0f, Rekordbox %.0f, blank drives %.0f)"
                 " [%d so far]", total * 1000, base * 1000, drives * 1000, rekordbox * 1000, blank * 1000, n)


def equivalent_query(track: TrackResult) -> Tuple[str, str]:
    """1.4.1 (C167) : (artiste, titre) d'un résultat Soulseek, tirés du nom de fichier (« 03 - Bicep - Glue
    (Original Mix).flac ») ; pour une autre source, ses champs."""
    import re

    r = getattr(track, "slsk", None)
    if r is None:
        return track.artist or "", track.title or ""
    stem = re.sub(r"^\s*\d{1,3}\s*[-._)]\s*", "", r.stem)            # numéro de piste
    parts = [p.strip() for p in re.split(r"\s+[-–]\s+", stem) if p.strip()]
    if len(parts) >= 2:
        return parts[0], " - ".join(parts[1:])
    return (track.artist or "", parts[0] if parts else track.title or "")


def _unprepared() -> List[Any]:
    """Clés sans bibliothèque (T02) ; jamais bloquant."""
    try:
        return find_unprepared_drives()
    except Exception as exc:  # noqa: BLE001 - information seulement
        log.debug("Unprepared drives: %s", exc)
        return []


class MatchHandle:
    """Permet d'interrompre une série de correspondances Spotify."""

    def __init__(self, total: int) -> None:
        self.total = total
        self.done = 0
        self.cancelled = False

    def cancel(self) -> None:
        self.cancelled = True


class AppController(LibraryOpsMixin, DownloadsMixin, PlaybackMixin, EngineMixin, ToolsMixin,
                    DiagnosticMixin, BackupsMixin, CurationMixin, ImportsMixin, SoulseekMixin, ImproveMixin):
    def __init__(
        self,
        settings: Settings,
        dispatcher: UiDispatcher,
        service: Optional[MusicService] = None,
        player: Optional[AudioPlayer] = None,
    ) -> None:
        self.settings = settings
        self.dispatcher = dispatcher
        self.service = service or MusicService(ffmpeg_location=settings.ffmpeg_location or None)
        from .tempo_grids import TempoGridService                # 1.4.3 (C16) : service à part (A3-10)

        self.tempo_grids = TempoGridService(self)
        from .energy_service import EnergyService                # 1.4.4 (C108) : service à part (A3-10)

        self.energy = EnergyService(self)
        from .pdb_lock_service import PdbLockService             # 1.4.4 (B134) : service à part (A3-10)

        self.pdb_lock = PdbLockService(self)
        from .live_service import LiveService                    # 1.4.4 (C15) : mode live (service, A3-10)

        self.live = LiveService(self)
        from .track_info_panel import TrackInfoService           # 1.4.4 (C138) : volet Infos (A3-10)

        self.track_info = TrackInfoService(self)
        from .kept_libraries import KeptLibraries               # 1.4.4 (A08 A) : bascule rapide (service, A3-10)

        self.libraries = KeptLibraries(self)
        from .spotify_links import SpotifyLinksService           # 1.4.5 (C255) : liens Spotify collés (A3-10)

        self.spotify_links = SpotifyLinksService(self)
        # 1.4.4 (B128 C, A09 A) : relevé mémoire / processeur dans le journal (pas pendant les tests)
        from ..core.memwatch import MemWatch

        self.memwatch = MemWatch()
        if not os.environ.get("PYTEST_CURRENT_TEST") and not os.environ.get("DJSYNC_NO_MEMWATCH"):
            self.memwatch.start()
        self.player = player or AudioPlayer(
            post=dispatcher.post, on_event=lambda k, p: self._player_event(k, p),
            ffmpeg_location=settings.ffmpeg_location or None,
        )
        self.player.set_volume(settings.volume)
        self.player.latency_offset_ms = settings.audio_latency_ms      # 1.3.0-rc.3 (C39)
        self._apply_output(retry=False)        # 1.4.1 (B97) : au démarrage, self.jobs n'existe pas encore

        self.drive: Optional[UsbDrive] = None
        self.library: Optional[RekordboxUsbLibrary] = None
        self.drives: List[UsbDrive] = []
        self.unprepared: List[Any] = []            # 1.2.4 (T02) : clés sans bibliothèque
        self.duplicate_matches: Dict[int, Any] = {}   # 1.3.0 (B02) : verdicts audio de l'outil Doublons
        self.local: Optional[LocalRekordbox] = None    # V0.4.0 : Rekordbox installé sur cet ordinateur
        self.playlists: List[PlaylistInfo] = []
        self.jobs: List[DownloadJob] = []
        self.last_playlist_ids: List[int] = []   # pré-cochés dans le popup de téléchargement

        self._listeners: Dict[str, List[Callable[..., None]]] = defaultdict(list)
        self._job_seq = 0
        self._connecting = False
        self._connect_failed: Set[str] = set()
        self._ejecting: Any = None                   # 1.5.1 (B167) : clé en cours d'éjection
        self._user_disconnected = False
        self._preview_dir: Optional[Path] = None
        self._preview_files: Dict[str, str] = {}
        self._polling = False
        self._views_inflight: Set[str] = set()
        self._views_gen = 0                               # 1.4.0-rc.5 (B90) : génération des requêtes de vues
        self._local_offered = False
        self._rekordbox_warned = False
        self._init_playback()
        self.error_reporter = self._make_error_reporter()       # 1.2.3
        # 1.4.1 (C145) : registre des tâches longues, affiché par le volet gauche (TaskStrip). L'analyse et
        # les téléchargements y sont reportés à chacun de leurs évènements.
        from .tasks import TaskRegistry

        self.tasks = TaskRegistry(post=dispatcher.post, later=getattr(dispatcher, "call_later", None),
                                  notify=lambda: self._emit("tasks"))
        from ..core.awake import KeepAwake

        self.awake = KeepAwake()                          # 1.5.1 (C357) : pas de veille pendant une tâche
        self.tasks.on_change(self._hold_sleep)
        self.on("analysis", self._sync_analysis_task)
        self.on("downloads", self._sync_download_task)
        self.on("download_update", lambda _job: self._sync_download_task())

    def _hold_sleep(self) -> None:
        """1.5.1 (C357) : ordinateur gardé éveillé tant qu'une tâche avance (pas quand toutes sont en pause)."""
        from .tasks import PAUSED

        self.awake.set(any(x.state != PAUSED for x in self.tasks.active()))

    def _make_error_reporter(self) -> Any:
        """1.2.3 : rapports d'erreur à l'auteur (demande à l'utilisateur, sauf réglage contraire)."""
        from .. import full_version
        from ..core.error_reports import ErrorReporter
        from ..settings import settings_dir

        def context() -> Dict[str, Any]:
            lib = t("local.name") if self.is_local else ("USB" if self.has_library else "")
            root = None if (self.drive is None or self.is_local) else getattr(self.drive, "root", None)
            return {"version": full_version(), "library": lib, "drive_root": root,
                    "client": self.feedback_client_id(), "log_dir": settings_dir()}

        def ask(summary: str, answer: Callable[[bool], None]) -> None:
            self.dispatcher.post(lambda: self._emit("error_report_ask", summary, answer))

        return ErrorReporter(settings_dir() / "error_reports.json", lambda: self.settings.error_reports, context,
                             ask=ask)

    # ------------------------------------------------------------------ évènements
    def on(self, event: str, fn: Callable[..., None]) -> None:
        self._listeners[event].append(fn)

    def listener_mark(self) -> Dict[str, int]:
        """Instantané du nombre d'écouteurs par évènement (voir reset_listeners)."""
        return {k: len(v) for k, v in self._listeners.items()}

    def reset_listeners(self, mark: Dict[str, int]) -> None:
        """Oublie les écouteurs ajoutés depuis `mark` (vues détruites par une reconstruction de l'UI)."""
        for event in list(self._listeners):
            del self._listeners[event][mark.get(event, 0):]

    def _emit(self, event: str, *args: Any) -> None:
        if event.startswith("open_"):                            # 1.4.5 (C249) : compteurs locaux
            from ..core.usage import count

            count(event)
        for fn in list(self._listeners[event]):
            try:
                fn(*args)
            except Exception:  # noqa: BLE001 - une vue en erreur ne doit pas casser les autres
                log.exception("Listener %s", event)

    LIBRARY_COALESCE_MS = 500

    def _emit_library_soon(self) -> None:
        """1.4.3 (A1-9) : évènement « library » regroupé (un au plus toutes les 500 ms) pour les rafales
        (téléchargements, lots d'analyse) ; les actions de l'utilisateur gardent l'évènement immédiat."""
        if self.__dict__.get("_library_pending"):
            return
        self._library_pending = True

        def fire() -> None:
            self._library_pending = False
            self._emit("library")

        try:
            self.dispatcher.call_later(self.LIBRARY_COALESCE_MS, fire)
        except Exception:  # noqa: BLE001 - répartiteur sans minuterie (tests) : évènement immédiat
            log.debug("library event not delayed", exc_info=True)
            fire()

    def _refresh_library_async(self, lib: Any, then: Optional[Callable[[], None]] = None) -> None:
        """1.4.3 (A1-9) : index des doublons rechargé hors du fil de l'interface (il relit toute la
        bibliothèque sous le verrou) ; `then` dans le fil de l'interface ensuite."""
        def work() -> None:
            if self.library is lib:
                self.service.refresh_library()

        def done(_r: Any = None) -> None:
            if then is not None:
                then()

        def failed(exc: BaseException) -> None:
            log.info("Duplicate index not refreshed: %s", exc)
            done()

        self.dispatcher.submit(work, done, failed, pool="tools")

    # ------------------------------------------------------------------ 1.4.1 (C145) : tâches du volet
    def _sync_analysis_task(self) -> None:
        """File d'analyse -> tâche « analysis » (mêmes textes que l'ancienne carte : « 3 / 10  ·  son »,
        flèche vers Téléchargements et analyse, pause, arrêt). Disparaît dès la fin."""
        q = self.analysis
        task = self.tasks.get("analysis")
        if not q.running:
            if task is not None and task.active:
                task.finish()
            return
        if task is None or not task.active:
            task = self.tasks.start("analysis", "nav.analysing", icon="wave", order=0, linger=0,
                                    can_pause=True, pause=lambda: self.pause_analysis(True),
                                    resume=lambda: self.pause_analysis(False),
                                    can_stop=True, stop=self.stop_analysis, open="downloads",
                                    stopping_title="analysis.stopping", open_tip="nav.open_activity",
                                    stop_tip="lib.analyse_stop")
        if q.cancelled:
            self.tasks.mark_stopping("analysis")
        else:
            self.tasks.mark_paused("analysis", q.paused)
        name = q.current if len(q.current) <= 40 else q.current[:39] + "…"
        task.progress(q.done, q.total, detail=name, fraction=q.done / max(1, q.total))

    def _sync_download_task(self) -> None:
        """Série de téléchargements en cours -> tâche « downloads » (carte « TÉLÉCHARGEMENTS », « 1 / 2 », barre
        à l'avancement des fichiers). Pause : les fichiers en cours finissent, les suivants attendent. Arrêt :
        tout s'arrête, fichier en cours compris (sauf un ajout à la bibliothèque déjà commencé)."""
        b_done, b_total, frac = self.download_progress()
        task = self.tasks.get("downloads")
        if b_total <= 0:
            if task is not None and task.active:
                task.finish()
            return
        if task is None or not task.active:
            task = self.tasks.start("downloads", "nav.downloading", icon="download", order=1, linger=0,
                                    open="downloads",
                                    can_pause=True, pause=lambda: self.pause_downloads(True),
                                    resume=lambda: self.pause_downloads(False),
                                    can_stop=True, stop=self.stop_downloads, stop_tip="task.stop_downloads")
        self.tasks.mark_paused("downloads", self.downloads_paused)
        task.progress(b_done, b_total, fraction=frac)

    def message(self, kind: str, text: str) -> None:
        """kind : info | ok | warn | error — affiché dans la barre d'état."""
        self._emit("message", kind, text)

    # erreurs fréquentes : message traduit ; les autres gardent le détail technique
    _ERROR_KEYS = (
        (DatabaseLockedError, "error.db_locked"), (ReadOnlyError, "error.read_only"),
        (DuplicatePlaylistError, "error.duplicate_playlist"), (PlaylistNotFoundError, "error.playlist_not_found"),
        (TrackNotFoundError, "error.track_not_found"), (UnsupportedFormatError, "error.unsupported_format"),
        (DriveNotFoundError, "error.drive_not_found"), (DatabaseOpenError, "error.db_open"),
        (RestoreBusyError, "error.restore_busy"),                   # 1.4.3 (A6-2)
    )

    def error_text(self, exc: BaseException) -> str:
        """Messages d'exception écrits en anglais (V0.2.1) ; les plus fréquents sont traduits dans
        les autres langues, les autres restent en anglais."""
        if is_offline_error(exc):
            return t("error.offline")
        if is_read_only_error(exc, _open_root(self)):         # 1.5.1 (B168)
            return t("error.drive_read_only")
        if isinstance(exc, FileUsedError):                   # 1.5.1 (B169)
            return t("error.file_used", title=exc.title or "?")
        if isinstance(exc, SpotifyError) and exc.private:    # 1.5.1 (B176)
            return t("error.spotify_private")
        if known_error(exc):
            return t(known_error(exc))
        if isinstance(exc, ShmRepairError):            # 1.4.3 (B105) : nomme la clé, dit quoi faire
            return t(f"error.shm_{exc.reason}", drive=exc.drive)
        low = str(exc).lower()
        if self.is_local and ("malformed" in low or "file is not a database" in low):
            return t("error.local_db_unreadable")        # V1.2.0 : retour testeur macOS
        if get_language() != "en":
            for cls, key in self._ERROR_KEYS:
                if isinstance(exc, cls):
                    return t(key, detail=str(exc))
        if isinstance(exc, (LibraryError, SpotifyError, UrlImportError)):
            return str(exc)
        return f"{type(exc).__name__}: {exc}"

    _BUSY_WORDS = ("database is locked", "database table is locked", "readonly database", "disk image is malformed",
                   "being used by another process", "winerror 32", "winerror 33", "permission denied",
                   "access is denied", "winerror 5]", "errno 13", "rekordbox open", "rekordbox is open",
                   "rekordbox is running")

    def rekordbox_tip(self, exc: BaseException) -> str:
        """1.3.1 (C61) : conseil ajouté sous une erreur qui ressemble à un fichier tenu par un autre programme
        (souvent Rekordbox) : base verrouillée, fichier en cours d'utilisation, accès refusé."""
        text = f"{type(exc).__name__} {exc}".lower()
        if isinstance(exc, DatabaseLockedError) or any(k in text for k in self._BUSY_WORDS):
            running = bool(getattr(self, "_rekordbox_was_running", False))
            if not running:
                try:
                    running = bool(_local.rekordbox_running())
                except Exception:  # noqa: BLE001 - simple conseil
                    log.debug("Handled error in rekordbox_tip", exc_info=True)  # 1.4.3 (A3-4)
                    running = False
            return "\n\n💡 " + t("error.tip_rekordbox_open" if running else "error.tip_file_busy")
        return ""

    def drive_gone(self) -> bool:
        """1.3.0-rc.3 (B22) : la clé ouverte a disparu (retirée sans être éjectée, reformatée…)."""
        if self.is_local or self.drive is None or self.library is None:
            return False
        root = getattr(self.drive, "root", None)
        try:
            return root is not None and not Path(root).exists()
        except OSError:
            return True

    def base_gone(self) -> bool:
        """1.5.1 (B178) : la clé ouverte est là, mais plus sa bibliothèque (clé reformatée pendant que DJSync
        l'avait ouverte)."""
        if self.library is None or not isinstance(self.drive, UsbDrive) or self.drive_gone():
            return False
        try:
            return not self.drive.db_path.is_file()
        except OSError:
            return True

    def _base_removed(self, cause: Any = None) -> None:
        """1.5.1 (B178) : comme une clé retirée : un seul message, bibliothèque refermée, et les erreurs des
        tâches encore en cours ne sont plus montrées (avant : « disk I/O error » et proposition de rapport)."""
        drive = self.drive
        root = str(getattr(drive, "root", "") or drive)
        log.info("Drive %s: library file gone, drive still there (%s): library closed", root, cause)
        self._removed = (root, time.monotonic())
        self.message("warn", t("msg.drive_unplugged", drive=getattr(drive, "label", "") or root))
        self.disconnect(by_user=False)

    def _drive_removed(self, cause: Any = None) -> None:
        """La clé ouverte a disparu sans être éjectée : un seul message clair, bibliothèque refermée, et
        les erreurs des tâches encore en cours sur cette clé ne sont plus montrées (1.3.0-rc.4, B22)."""
        name = str(getattr(self.drive, "root", "") or self.drive)
        log.info("Drive %s removed without eject (%s): library closed", name, cause)
        self._removed = (name, time.monotonic())
        self.message("warn", t("msg.drive_removed", drive=name))
        self.disconnect(by_user=False)

    _IO_WORDS = ("disk i/o", "unable to open database", "not ready", "input/output", "errno 5", "winerror 21",
                 "winerror 1006", "winerror 1167", "device is not connected")

    def _drive_replugged(self, cause: Any = None) -> None:
        """1.3.0-rc.7 (B28) : la clé a été retirée puis rebranchée avant que la surveillance (4 s) le voie.
        Son dossier est revenu, mais la connexion à la base est morte : on la referme et on rouvre la
        clé toute seule, avec un seul message (avant : « disk I/O error » et proposition de rapport)."""
        drive = self.drive
        name = str(getattr(drive, "root", "") or drive)
        self._replug_at = time.monotonic()
        log.info("Drive %s unplugged and plugged back in (%s): reopening it", name, cause)
        self._removed = (name, time.monotonic())        # erreurs des tâches d'avant : plus montrées
        if self.analysis.running:
            self.analysis.cancel()
        self.disconnect(by_user=False)
        self.message("info", t("msg.drive_replugged", drive=name))
        if isinstance(drive, UsbDrive):
            self.dispatcher.call_later(800, lambda: self.connect(drive) if self.library is None else None)

    def _io_on_open_drive(self, exc: BaseException) -> bool:
        """Erreur de lecture / écriture sur la clé ouverte, alors que la clé est bien là (B28)."""
        if self.is_local or self.library is None or not isinstance(self.drive, UsbDrive):
            return False
        if time.monotonic() - getattr(self, "_replug_at", -1e9) < 30:
            return False                               # déjà rouverte à l'instant : vraie panne, on la montre
        text = f"{type(exc).__name__} {exc}".lower()
        return any(k in text for k in self._IO_WORDS) and not self.drive_gone()

    def _after_removal(self, exc: BaseException) -> bool:
        """Erreur d'une tâche lancée avant le retrait de la clé (lecture, comptage, checkpoint…) ?"""
        removed = getattr(self, "_removed", None)
        if not removed or time.monotonic() - removed[1] > 120:
            return False
        text = f"{type(exc).__name__} {exc}".lower()
        io = ("disk i/o", "no such file", "not ready", "unable to open", "cannot find the path", "winerror 21",
              "winerror 3", "winerror 2", "errno 2", "errno 5", "input/output", "not connected",
              "database is locked", "readonly database", "malformed")
        root = removed[0].lower().rstrip("\\/")
        return any(k in text for k in io) or bool(root and root in text)

    # ------------------------------------------------------------ 1.4.2 (A6-6) : clé pleine
    def full_error(self, exc: BaseException) -> Optional[KeyFullError]:
        """KeyFullError si `exc` vient d'une clé pleine (erreur « disque plein » et place sous le seuil)."""
        if isinstance(exc, KeyFullError):
            return exc
        lib = self.library
        if self.is_local or lib is None or not hasattr(lib, "full_error"):
            return None
        try:
            return lib.full_error(exc)
        except Exception:  # noqa: BLE001 - simple aiguillage du message
            log.debug("Handled error in full_error", exc_info=True)  # 1.4.3 (A3-4)
            return None

    def key_full(self, exc: KeyFullError) -> None:
        """Règle 2 : message traduit, bouton « Espace… » ; ni texte brut ni proposition de rapport."""
        from .views.common import human_size

        drive = self.drive
        name = exc.name or (getattr(drive, "label", "") or str(getattr(drive, "root", "") or ""))
        log.info("Drive full: %s (%d bytes free, %d needed)", name, exc.free, exc.needed)
        self.message("warn", t("full.message", drive=name, free=human_size(exc.free)))
        self._emit("message_action", t("full.space"), lambda: self._emit("open_space"))

    def full_on_open(self, drive: Any) -> bool:
        """Règle 4 : l'ouverture a échoué et la place libre est sous le seuil."""
        from ..db import key_space

        try:
            return isinstance(drive, UsbDrive) and key_space.state(drive.db_path.parent)[0]
        except Exception:  # noqa: BLE001
            log.debug("Handled error in full_on_open", exc_info=True)  # 1.4.3 (A3-4)
            return False

    def is_ejecting(self, drive: Any) -> bool:
        """1.5.1 (B167) : cette clé (UsbDrive, lettre ou chemin) est-elle en cours d'éjection ?"""
        busy = self._ejecting
        if busy is None or drive is None:
            return False
        if isinstance(drive, str):
            return drive.rstrip(":\\/").upper() == str(busy.letter or "?").upper() or _same_path(drive, busy.root)
        root = getattr(drive, "root", None)
        return root is not None and not getattr(drive, "is_local", False) and _same_path(root, busy.root)

    def _gone_on_open(self, drive: Any, exc: BaseException) -> bool:
        """1.5.1 (B167) : la clé qu'on voulait ouvrir n'est plus là (éjectée ou retirée entre-temps)."""
        if not isinstance(drive, UsbDrive) or not isinstance(exc, (DatabaseOpenError, DriveNotFoundError)):
            return False
        try:
            return not Path(drive.root).exists()
        except OSError:
            return True

    def free_key_space(self, drive: UsbDrive) -> None:
        """Règle 4 : « Libérer de la place » : copies automatiques purgées (2 gardées de chaque sorte, points
        intacts), place gagnée annoncée, puis la clé est rouverte si elle n'est plus pleine."""
        from ..db import key_space
        from .views.common import human_size

        def work() -> Any:
            gained = key_space.purge_copies(Path(drive.root) / "DJSync_Backups")
            return gained, key_space.state(drive.db_path.parent)[0]

        def ok(result: Any) -> None:
            gained, still_full = result
            if still_full:
                self.message("warn", t("full.freed", size=human_size(gained)) + " " + t("full.still"))
                return
            self.message("ok", t("full.freed", size=human_size(gained)))
            self._connect_failed.discard(str(drive.root))
            self.connect(drive)

        self.dispatcher.submit(work, ok, self._on_error, pool="db")

    def _on_error(self, exc: BaseException, root: Any = None) -> None:
        """`root` : la clé concernée, si ce n'est pas celle qui est ouverte (échec à l'ouverture)."""
        root = root or _open_root(self)
        if self.drive_gone():                          # B22 : plus de « disk I/O error » brut
            self._drive_removed(exc)
            return
        if self._after_removal(exc):                   # rc.4 (B22) : suites du retrait, déjà annoncé
            log.info("Error after the drive was removed, not shown: %s", exc)
            return
        if any(k in f"{type(exc).__name__} {exc}".lower() for k in self._IO_WORDS) and self.base_gone():
            self._base_removed(exc)                    # 1.5.1 (B178) : reformatée, vue avant la surveillance
            return
        if is_read_only_error(exc, root):              # 1.5.1 (B168) : ni texte brut, ni proposition de rapport
            log.info("Read-only drive %s: %s", root or "?", exc)
            self.message("error", t("error.drive_read_only"))
            return
        if isinstance(exc, SpotifyError) and exc.private:   # 1.5.1 (B176) : idem
            log.info("Spotify list not readable: %s", exc)
            self.message("warn", self.error_text(exc))
            return
        if isinstance(exc, FileUsedError):              # 1.5.1 (B169) : rien d'anormal, pas de rapport
            log.info("Not relinked: %s", exc)
            self.message("warn", self.error_text(exc))
            return
        full = self.full_error(exc)                    # 1.4.2 (A6-6) : avant la piste du rebranchement (B28)
        if full is not None:
            self.key_full(full)
            return
        if self._io_on_open_drive(exc):                # rc.7 (B28) : retirée puis rebranchée
            self._drive_replugged(exc)
            return
        log.warning("Error shown to the user: %s", exc, exc_info=exc)     # trace complète dans djsync.log
        text = self.error_text(exc)
        self.message("error", text if "rekordbox" in text.lower() else text + self.rekordbox_tip(exc))
        reporter = getattr(self, "error_reporter", None)
        if reporter is not None:
            reporter.report(exc, "shown to the user")

    @property
    def has_library(self) -> bool:
        return self.library is not None

    @property
    def drive_label(self) -> str:
        return str(self.drive) if self.drive else t("nav.no_drive")

    @property
    def preview_dir(self) -> Path:
        if self._preview_dir is None:
            self._preview_dir = Path(tempfile.mkdtemp(prefix="djsync_preview_"))
        return self._preview_dir

    # ------------------------------------------------------------------- clé USB
    def refresh_shortcut(self, announce: bool = False) -> None:
        """1.3.2 (C70) : pose / met à jour (lettre de la clé changée) ou retire le raccourci système."""
        from ..core import shortcut

        s = self.settings

        def work() -> str:
            if not s.start_menu_shortcut:
                return "removed" if shortcut.remove() else ""
            icon = None
            if sys.platform.startswith("linux"):
                icon = settings_dir() / "djsync-icon.png"
                if not icon.is_file():
                    icon = None
            shortcut.create(icon=icon)
            return "created"

        def done(what: str) -> None:
            if announce and what:
                self.message("ok", t("settings.shortcut_created") if what == "created" else t("settings.shortcut_removed"))

        def failed(exc: BaseException) -> None:
            log.info("Shortcut: %s", exc)
            if announce:
                self.message("warn", t("settings.shortcut_failed", detail=str(exc)))

        if sys.platform.startswith("linux") and s.start_menu_shortcut:   # icône du menu : le logo, en PNG
            try:
                from .logo import logo_pixmap
                from . import theme as _theme

                path = settings_dir() / "djsync-icon.png"
                path.parent.mkdir(parents=True, exist_ok=True)
                logo_pixmap(256, _theme.ACCENT).save(str(path), "PNG")
            except Exception as exc:  # noqa: BLE001 - sans icône, le raccourci marche quand même
                log.info("Shortcut icon: %s", exc)
        self.dispatcher.submit(work, done, failed, pool="db")

    def _refresh_system_icons(self) -> None:
        """1.5.0-rc.2 (B141) : une fois par version, Windows relit les icônes (nouveau logo après une mise à jour)."""
        from .. import full_version
        from ..core import shortcut

        v = full_version()
        if self.settings.icons_version == v:
            return
        self.settings.icons_version = v
        if getattr(self.settings, "first_run", False):  # tout premier lancement : aucune ancienne icône
            return
        self.save_settings_quiet()
        exe = shortcut.target()
        paths = tuple(str(p) for p in (exe, shortcut.location() if shortcut.exists() else None) if p)
        self.dispatcher.submit(lambda: shortcut.refresh_icons(paths), lambda _r: None, lambda _e: None, pool="db")

    def startup(self) -> None:
        if self.settings.start_menu_shortcut:          # 1.3.2 (C70) : chemin remis à jour à chaque lancement
            self.refresh_shortcut()
        self._refresh_system_icons()
        self.refresh_drives(then=self._auto_connect)
        self.dispatcher.call_later(POLL_MS, self._poll)
        self.dispatcher.call_later(UPDATE_DELAY_MS, self.app_update_check)
        from ..core import selfupdate                 # 1.2.0-rc.4 : restes d'une mise à jour précédente

        self.dispatcher.submit(selfupdate.cleanup, None, lambda exc: log.info("Update cleanup: %s", exc), pool="db")
        if portable.translocated():               # macOS : app encore en « quarantaine », copie temporaire
            self.message("warn", t("mac.translocated"))

    def find_local(self) -> Optional[LocalRekordbox]:
        """Rekordbox de cet ordinateur (dossier imposé dans les Paramètres, sinon emplacement standard)."""
        s = self.settings
        try:
            return find_local_rekordbox(s.local_db_dir, s.local_music_dir, t("local.name"))
        except OSError:
            return None

    def refresh_drives(self, then: Optional[Callable[[], None]] = None) -> None:
        def ok(result: Any) -> None:
            drives, local, unprepared = result
            if [str(d.root) for d in drives] != [str(d.root) for d in self.drives]:
                self._connect_failed.clear()
            self.drives, self.local, self.unprepared = drives, local, unprepared
            self._emit("drives")
            if then:
                then()

        self.dispatcher.submit(lambda: (find_usb_drives(), self.find_local(), _unprepared()), ok, self._on_error,
                               pool="net")

    @property
    def is_local(self) -> bool:
        """La bibliothèque active est-elle celle de l'ordinateur ?"""
        return isinstance(self.drive, LocalRekordbox)

    @staticmethod
    def host_name() -> str:
        import socket

        try:
            return socket.gethostname() or "?"
        except OSError:
            return "?"

    def local_allowed(self) -> bool:
        """Version portable (sur une clé, de PC en PC) : la bibliothèque Rekordbox du PC hôte n'est
        ouverte d'office que si l'utilisateur l'a acceptée une fois sur CE PC."""
        return not portable.is_portable() or self.host_name() in self.settings.local_hosts

    def allow_local(self) -> None:
        host = self.host_name()
        if host not in self.settings.local_hosts:
            self.settings.local_hosts.append(host)
            self.settings.save()

    def connect_local(self) -> None:
        """Choix explicite de l'utilisateur : vaut accord pour ce PC."""
        if self.local is not None:
            self.allow_local()
            self.connect(self.local)

    def _offer_local(self) -> bool:
        """Ouvre la bibliothèque de l'ordinateur, ou la propose (version portable sur un PC inconnu)."""
        if self.local is None or str(self.local.root) in self._connect_failed:
            return False
        if self.local_allowed():
            self.connect(self.local)
        elif not self._local_offered:
            self._local_offered = True
            self._emit("local_offer", self.local, self.host_name())
        return True

    def _auto_connect(self) -> None:
        if self.library or self._connecting or self._user_disconnected:
            return
        forced = self.settings.forced_drive.strip()
        if forced:
            self.connect(forced, remember=False)
            return
        own = portable.own_drive_root()            # DJSync lancé depuis la clé : c'est elle, d'office
        if own is not None:
            self.connect(str(own), remember=False)
            return
        if self.settings.active_drive == "local" and self.local is not None:
            if self._offer_local():
                return
        candidates = [d for d in self.drives if str(d.root) not in self._connect_failed]
        preferred = self.settings.active_drive.strip().rstrip(":\\/").upper()
        pick = next((d for d in candidates if preferred and (d.letter == preferred or str(d.root) == self.settings.active_drive)), None)
        if pick is None and len(candidates) == 1:
            pick = candidates[0]
        if pick is not None:
            self.connect(pick)
        elif not candidates and self.local is not None:
            self._offer_local()                     # aucune clé : la bibliothèque de l'ordinateur
        elif len(candidates) > 1:
            self.message("warn", t("msg.several_drives", n=len(candidates)))
            self._emit("navigate", "home")

    def connect(self, drive: Union[UsbDrive, LocalRekordbox, str], remember: bool = True) -> None:
        """Ouvre la bibliothèque d'une clé (lettre forcée « E », chemin, ou UsbDrive détecté)."""
        if self._connecting:
            return
        if self.is_ejecting(drive):                  # 1.5.1 (B167) : le clic attendait, puis la clé n'était plus là
            self.message("info", t("eject.wait"))
            return
        self._connecting = True
        self._user_disconnected = False
        self.flush_merges()                         # 1.3.2 (C82) : fusions en attente écrites avant de changer
        old, old_drive = self.library, self.drive
        if old is not None and self.analysis.running:
            self.analysis.cancel()

        def leave(key: str) -> None:
            # 1.4.4 (A08 A) : la bibliothèque qu'on quitte reste ouverte en arrière-plan si c'est sûr, sinon fermée
            if old is not None:
                self.libraries.park(old_drive, old, active_key=key)

        def work() -> Any:
            from .kept_libraries import configure, library_key

            target_kept = drive if isinstance(drive, (UsbDrive, LocalRekordbox)) else drive_from_letter(str(drive))
            kept = self.libraries.take(target_kept)       # 1.4.4 (A08 A) : reprise sans réouverture
            if kept is not None:
                configure(kept[1], self.settings)
                self.service.set_library(kept[1])
                leave(library_key(kept[0]))
                return kept[0], kept[1]
            if isinstance(drive, LocalRekordbox):
                lib: Any = LocalRekordboxLibrary(
                    drive, backup_keep=self.settings.backup_keep, analyze=False, artwork=True,
                    ffmpeg_location=self.settings.ffmpeg_location or None, key_notation=self.settings.key_notation,
                ).connect()
                lib.auto_cue = self.settings.auto_cue
                lib.native_parts = self.settings.native_parts()
                lib.write_tags = self.settings.write_tags          # 1.4.3 (S05)
                lib.energy_comment = self.settings.energy_comment  # 1.4.4 (C108)
                lib.protect_foreign = self.settings.protect_foreign  # 1.4.3 (A07, C156)
                self.service.set_library(lib)
                leave(library_key(drive))
                return drive, lib
            target = target_kept
            lib = RekordboxUsbLibrary(
                target, contents_dir=self.settings.contents_dir, backup_keep=self.settings.backup_keep,
                pdb_sync=self.settings.pdb_sync, pdb_allow_growth=self.settings.pdb_allow_growth,
                analyze=False, artwork=True,
                ffmpeg_location=self.settings.ffmpeg_location or None, key_notation=self.settings.key_notation,
            ).connect()
            lib.auto_cue = self.settings.auto_cue
            lib.native_parts = self.settings.native_parts()
            lib.write_tags = self.settings.write_tags              # 1.4.3 (S05)
            lib.energy_comment = self.settings.energy_comment      # 1.4.4 (C108)
            lib.pdb_delay = 3.0                       # 1.4.3 (A1-2) : export.pdb réécrit une fois par rafale
            rec = getattr(lib, "recovery", None)      # 1.4.3 (A6-1) : remplacement interrompu repris à l'ouverture
            if rec is not None and rec.restored:
                self.dispatcher.post(self.message, "warn", t("recover.restored", files=", ".join(rec.restored)))
            if rec is not None and "export.pdb" in rec.damaged:
                self.dispatcher.post(self.message, "warn", t("recover.pdb_damaged"))
            try:                                      # 1.3.0 (T01) : utile pour les retours « platine »
                from ..db.usb import drive_filesystem

                pdb = target.db_path.parent / "export.pdb"
                log.info("Drive %s: file system %s, export.pdb %s", target, drive_filesystem(target.root) or "?",
                         f"present ({pdb.stat().st_size} bytes)" if pdb.is_file() else "absent")
            except OSError:
                log.debug("Ignored error in work", exc_info=True)  # 1.4.3 (A3-4)
            self.service.set_library(lib)
            leave(library_key(target))
            return target, lib

        def ok(result: Any) -> None:
            self._connecting = False
            self.drive, self.library = result
            if remember:
                self.settings.active_drive = ("local" if isinstance(self.drive, LocalRekordbox)
                                              else self.drive.letter or str(self.drive.root))
                self.settings.save()
            self.message("ok", t("msg.drive_connected", drive=self.drive.label or str(self.drive.root)))
            self._emit("drive")
            self._rekordbox_warned = False
            self._repair_pdb(self.library)
            self.refresh_rekordbox_originals()
            self.libraries.note()                     # 1.4.4 (A08) : mémoire notée au journal

        def err(exc: BaseException) -> None:
            self._connecting = False
            failed = str(drive.root if isinstance(drive, (UsbDrive, LocalRekordbox)) else drive)
            if self._gone_on_open(drive, exc):          # 1.5.1 (B167) : message clair, sans rapport
                log.info("Drive %s no longer present, not opened: %s", failed, exc)
                self.message("warn", t("msg.drive_gone", drive=drive.label or failed))
                self.refresh_drives()
                return
            self._connect_failed.add(failed)
            if self.full_on_open(drive):               # 1.4.2 (A6-6, règle 4) : clé pleine, ne s'ouvre plus
                log.info("Drive %s full, cannot be opened: %s", failed, exc)
                self._emit("key_full_open", drive)
                return
            self._on_error(exc, drive.root if isinstance(drive, UsbDrive) else None)

        self.dispatcher.submit(work, ok, err, pool="db")

    def disconnect(self, by_user: bool = True) -> None:
        lib = self.library
        if self.analysis.running:            # V0.2.4 : la file d'analyse ne survit pas à la clé
            self.analysis.cancel()
        self.library, self.drive = None, None
        self._user_disconnected = by_user
        self.playlists = []
        self.service.set_library(None)
        if lib is not None:
            self.dispatcher.submit(lib.close, lambda _r: self.libraries.note(), pool="db")   # 1.4.4 (A08) : journal
        self._emit("drive")

    # ------------------------------------------- clé USB : export.pdb et Rekordbox (V1.0.0)
    def _repair_pdb(self, lib: Any) -> None:
        """À l'ouverture d'une clé : si export.pdb (Device Library, anciennes platines) a perdu des
        sons ou des playlists de exportLibrary.db — typiquement réécrit par Rekordbox ouvert en même
        temps —, rattrapage ADDITIF automatique (rien n'est supprimé ni réordonné)."""
        if lib is None or not getattr(lib, "supports_pdb", True) or getattr(lib, "read_only", False):
            return

        def work() -> Any:
            summary = lib.pdb_catch_up() if lib.pdb_status().state == "stale" else None
            migrate = getattr(lib, "migrate_analysis", None)
            if migrate is not None:          # 1.3.0-rc.6 (B27) : analyses rangées comme Rekordbox
                try:
                    migrate()
                except Exception as exc:  # noqa: BLE001 - clé verrouillée (Rekordbox ouvert) : rien changé,
                    log.warning("Analysis folders not moved yet: %s", exc)  # refait à l'ouverture suivante
            fill = getattr(lib, "fill_analysed_columns", None)
            if fill is not None:             # 1.5.1 (B173)
                try:
                    fill()
                except Exception as exc:  # noqa: BLE001 - comme ci-dessus
                    log.warning("Analysis fields not filled yet: %s", exc)
            return summary

        def done(summary: Any) -> None:
            if summary is not None and (summary.tracks_added or summary.playlists_added or summary.entries_added):
                self.message("info", t("msg.pdb_repaired", tracks=summary.tracks_added,
                                       playlists=summary.playlists_added))

        self.dispatcher.submit(work, done, lambda exc: log.warning("export.pdb check: %s", exc), pool="db")

    def _warn_rekordbox(self, running: bool) -> None:
        """Rekordbox ouvert pendant que DJSync modifie la clé : il garde en mémoire une Device Library
        périmée et peut réécrire export.pdb par-dessus (sons ajoutés par DJSync perdus).
        V1.2.0 : quand Rekordbox se ferme, la bibliothèque de l'ordinateur est relue (playlists créées
        dans Rekordbox entre-temps, fichier master.db éventuellement remplacé)."""
        # 1.3.0-rc.5 (B26) : « ouvert » seulement s'il est vu deux fois de suite (≈ 8 s : pas pendant sa
        # fermeture) ; « fermé » tout de suite
        seen = getattr(self, "_rekordbox_seen", 0)
        self._rekordbox_seen = seen + 1 if running else 0
        running = running and self._rekordbox_seen >= 2
        was = getattr(self, "_rekordbox_was_running", False)
        self._rekordbox_was_running = running
        if was != running:
            self._emit("drives")
        if was and not running and self.is_local and self.library is not None:
            lib = self.library
            self.dispatcher.submit(lib.refresh, lambda _r: self._emit("library"),
                                   lambda exc: log.warning("Reopening the computer library: %s", exc), pool="db")
        if not running:
            self._rekordbox_warned = False
        elif self.library is not None and not self.is_local and not self._rekordbox_warned:
            self._rekordbox_warned = True
            self.pdb_lock.ask(self.library)              # 1.4.4 (B134)


    # ---------------------------------------------------------------- éjection (V0.5.0)
    def eject(self) -> None:
        """Ferme proprement la clé (base fermée, journal WAL vidé, lecture arrêtée) puis l'éjecte.
        Si DJSync tourne depuis cette clé, Windows ne peut pas l'éjecter : on propose de quitter."""
        drive = self.drive
        if drive is None or self.is_local:
            return
        own = portable.own_drive_root()
        same = own is not None and _same_path(own, drive.root)
        self.flush_merges()                         # 1.3.2 (C82)
        lib = self.library
        if self.analysis.running:
            self.analysis.cancel()
        self.player.stop()
        self.library, self.drive = None, None
        self._ejecting = drive                      # 1.5.1 (B167) : ne peut plus être rouverte avant la fin
        self._user_disconnected = True
        self.playlists = []
        self.service.set_library(None)
        self._emit("drive")
        self.message("info", t("eject.working"))

        pdb_left: List[str] = []

        def work() -> bool:
            if lib is not None:
                # 1.3.0-rc.2 (P02) : dernière réconciliation d'export.pdb avant de débrancher ; s'il reste
                # des écarts, on le dit (les anciennes platines ne verraient pas tout).
                try:
                    if lib.pdb_status().state == "stale":
                        lib.pdb_catch_up()
                        st = lib.pdb_status()
                        if st.state == "stale":
                            pdb_left.append(st.detail or lib.pdb_problem)
                except Exception as exc:  # noqa: BLE001 - l'éjection passe toujours
                    pdb_left.append(str(exc))
                    log.warning("export.pdb not up to date at eject: %s", exc)
                lib.close()
            _flush()
            return True if same else eject_volume(drive.root)

        def ok(ejected: bool) -> None:
            self._ejecting = None
            if ejected and not same:                  # 1.5.1 (B167) : plus proposée, sans attendre le prochain contrôle
                self.drives = [d for d in self.drives if not _same_path(d.root, drive.root)]
            self._emit("drives")
            self.libraries.note()                     # 1.4.4 (A08) : mémoire notée au journal
            if pdb_left:
                self.message("warn", t("eject.pdb_stale", detail=pdb_left[0]))
            if same:
                self._emit("eject_own", drive)
            elif ejected:
                self.message("ok", t("eject.done", drive=drive.label or str(drive.root)))
                self._emit("ejected", drive)                  # 1.5.0 (C269) : coche qui se dessine
            else:
                reason, who = _last_eject.get("reason", ""), _last_eject.get("name", "")
                _last_eject["reason"] = _last_eject["name"] = ""
                key = {"in_use_by": "eject.in_use_by", "in_use": "eject.in_use", "rights": "eject.rights"}.get(reason)
                text = t("eject.closed_only", drive=drive.label or str(drive.root))
                if key:                                           # 1.4.3 (A7-4) : qui tient la clé, si Windows le dit
                    text += " " + t(key, name=who)
                self.message("warn", text)
            self.refresh_drives()

        def err(exc: BaseException) -> None:
            self._ejecting = None
            self._emit("drives")
            self._on_error(exc)

        self.dispatcher.submit(work, ok, err, pool="db")

    def _poll(self) -> None:
        """Surveille le branchement/débranchement des clés (toutes les 4 s, hors thread UI)."""
        if self._polling:
            self.dispatcher.call_later(POLL_MS, self._poll)
            return
        self._polling = True
        active = self.drive
        lib = self.library

        def probe() -> Any:
            t0 = time.perf_counter()
            still = active is None or active.db_path.is_file()
            # rc.7 (B28) : clé là, mais base illisible = retirée puis rebranchée entre deux contrôles
            alive = lib.alive() if still and lib is not None and isinstance(active, UsbDrive) and \
                hasattr(lib, "alive") else None
            if alive is False and hasattr(lib, "full_state"):   # 1.4.2 (A6-6) : pleine, pas rebranchée
                try:
                    alive = "full" if lib.full_state()[0] else alive
                except Exception:  # noqa: BLE001
                    log.debug("Ignored error in probe", exc_info=True)  # 1.4.3 (A3-4)
            t1 = time.perf_counter()
            drives = find_usb_drives()
            t2 = time.perf_counter()
            rb_open = _local.rekordbox_running()
            t3 = time.perf_counter()
            blank = _unprepared()
            t4 = time.perf_counter()
            _note_slow_poll(t1 - t0, t2 - t1, t3 - t2, t4 - t3)
            return (drives, still, rb_open, blank, alive)

        def ok(result: Any) -> None:
            self._polling = False
            drives, still_there, rb_open, unprepared, alive = result
            self._warn_rekordbox(rb_open)
            self.libraries.watch(bool(rb_open))   # 1.4.4 (A08) : bibliothèques gardées (Rekordbox, clé retirée)
            changed = [str(d.root) for d in drives] != [str(d.root) for d in self.drives]
            blank_changed = [(str(u.drive.root), u.kind) for u in unprepared] != \
                [(str(u.drive.root), u.kind) for u in self.unprepared]
            self.unprepared = unprepared
            if changed:
                self.drives = drives
                self._connect_failed.clear()
            if changed or blank_changed:
                self._emit("drives")
            if alive == "full" and self.drive is active and self.library is lib:
                if getattr(self, "_full_warned", None) is not lib:     # une seule fois par ouverture
                    self._full_warned = lib
                    self.key_full(KeyFullError(*lib.full_state()[1:], name=active.label or str(active.root)))
            elif self.drive is not None and self.drive is active and self.library is lib and alive is False \
                    and time.monotonic() - getattr(self, "_replug_at", -1e9) >= 30:
                self._drive_replugged("database no longer readable")
            elif self.drive is not None and self.drive is active and not still_there:
                if self.drive_gone():                  # rc.4 (B22) : retirée sans être éjectée
                    self._drive_removed("drive no longer present")
                else:
                    self._base_removed("library file no longer present")      # 1.5.1 (B178)
            elif self.library is None and changed:
                self._auto_connect()
            self.dispatcher.call_later(POLL_MS, self._poll)

        def err(_exc: BaseException) -> None:
            self._polling = False
            self.dispatcher.call_later(POLL_MS, self._poll)

        self.dispatcher.submit(probe, ok, err, pool="net")

    # ---------------------------------------------------------------- recherche
    def free_search(self, query: str, ok: Callback, partial: Optional[Callback] = None,
                    source_done: Optional[Callable[[str], None]] = None,
                    only: Optional[List[str]] = None) -> None:
        """1.4.0 (C45) : sources gratuites et légales (Internet Archive, Audius), doublons marqués.
        1.4.0-rc.4 (B78) : `partial(résultats)` reçoit ce qui est déjà arrivé, source par source.
        1.4.1 (C171) : `source_done(nom)` dans le fil de l'interface quand une source a répondu (ou échoué)."""
        from ..core import freesources

        sources = list(self.settings.free_sources or [])
        if only is not None:                       # 1.4.2 (C193) : seulement les sources gardées par le filtre
            sources = [x for x in sources if x in only]
        got: list = []

        def part(_name: str, rs: Any) -> None:
            if source_done is not None:
                self.dispatcher.post(source_done, _name)
            if partial is None:
                return
            dup = getattr(self.service, "_duplicates", None)
            got.extend(dup.annotate(rs) if dup is not None else rs)
            snapshot = list(got)
            self.dispatcher.post(partial, snapshot)              # depuis le fil de la source

        def work() -> Any:
            found = freesources.search_all(query, sources, partial=part)
            dup = getattr(self.service, "_duplicates", None)
            return dup.annotate(found) if dup is not None else found

        self.dispatcher.submit(work, ok, lambda exc: (log.info("Free sources: %s", exc), ok([])), pool="net")

    def free_sources_list(self) -> List[str]:
        """1.4.1 (C171) : sources libres interrogées par la recherche Haute qualité."""
        return [x for x in (self.settings.free_sources or []) if x in ("archive", "audius")]

    def play_equivalent(self, track: TrackResult, ok: Optional[Callable[[Optional[TrackResult]], None]] = None) -> None:
        """1.4.1 (C167) : un fichier Soulseek ne s'écoute pas avant d'être téléchargé : on joue la version
        « titre officiel » trouvée sur YouTube Music (artiste + titre tirés du nom de fichier nettoyé).
        ok(son joué) ou ok(None) si rien n'est trouvé ; n'influence pas le téléchargement."""
        from ..core.metadata import clean_title

        artist, title = equivalent_query(track)
        query = f"{artist} {clean_title(title)}".strip()

        def work() -> Optional[TrackResult]:
            found = self.service.search(query, limit=5, mode=SearchMode.SONGS)
            return next((x for x in found if x.is_song and not x.is_album), None)

        def done(found: Optional[TrackResult]) -> None:
            if found is None:
                self.message("info", t("hq.equivalent_none", query=query))
            else:
                self.play_queue([found], 0)
            if ok is not None:
                ok(found)

        def failed(exc: BaseException) -> None:
            log.info("Equivalent not found: %s", exc)
            done(None)

        self.dispatcher.submit(work, done, failed, pool="search")

    def search(self, query: str, ok: Callback, err: Optional[Callback] = None, annotate: bool = True) -> None:
        try:
            mode = SearchMode(self.settings.search_mode)
        except ValueError:
            mode = SearchMode.ALL
        exclude = self.settings.exclude_words
        extra: Dict[str, Any] = {}                 # 1.2.1 (C08) : champ et durée maximale
        if self.settings.search_field != "all":
            extra["field"] = self.settings.search_field
        if self.settings.search_max_minutes:
            extra["max_seconds"] = self.settings.search_max_minutes * 60
        self._views_gen += 1                    # 1.4.0-rc.5 (B90) : les vues de la recherche précédente sont abandonnées
        if not annotate:
            extra["annotate"] = False           # 1.4.3 (B98) : marquage des doublons fait ensuite, à part

        def work() -> Any:
            start = time.monotonic()
            found = self.service.search(query, limit=20, mode=mode, exclude=exclude, **extra)
            log.info("Search %r (%s): %d results in %.1f s", query, mode.value, len(found or []),
                     time.monotonic() - start)
            return found

        self.dispatcher.submit(work, ok, err or self._on_error, pool="search")

    def feedback_client_id(self) -> str:
        """1.2.1 (C18) : identifiant aléatoire de cet ordinateur pour les limites d'envoi des retours
        (pas de nom, pas d'adresse : seulement de quoi compter les envois)."""
        if not self.settings.feedback_id:
            import uuid

            self.settings.feedback_id = uuid.uuid4().hex
            try:
                self.settings.save()
            except OSError:
                log.debug("Ignored error in feedback_client_id", exc_info=True)  # 1.4.3 (A3-4)
        return self.settings.feedback_id

    def album_tracks(self, browse_id: str, ok: Callback, err: Optional[Callback] = None) -> None:
        self.dispatcher.submit(lambda: self.service.album_tracks(browse_id), ok, err or self._on_error, pool="search")

    def enrich_views(self, tracks: Sequence[TrackResult], on_views: Callable[[str, int], None], max_items: int = 30) -> None:
        """Charge en arrière-plan les vues des Titres (absentes de la recherche).
        1.4.0-rc.5 (B90) : file à part ; une nouvelle recherche abandonne les requêtes pas encore parties."""
        if not self.settings.fetch_views:
            return
        gen = self._views_gen
        for track in [t for t in tracks if t.views is None][:max_items]:
            if track.video_id in self._views_inflight or track.source != "ytmusic":
                continue
            self._views_inflight.add(track.video_id)

            def done(views: Optional[int], vid: str = track.video_id) -> None:
                self._views_inflight.discard(vid)
                if views is not None:
                    on_views(vid, views)

            def work(vid: str = track.video_id) -> Optional[int]:
                if gen != self._views_gen:          # recherche remplacée entre-temps : requête abandonnée
                    return None
                return self.service.fetch_views(vid)

            self.dispatcher.submit(work, done, lambda _e, vid=track.video_id: self._views_inflight.discard(vid),
                                   pool="views")

    def reannotate(self, tracks: Sequence[TrackResult], ok: Callback) -> None:
        """Re-marque les doublons (après un téléchargement ou un changement de clé, ou juste après une recherche).
        1.4.3 (B98) : file de la recherche (la file « net » est partagée avec bien d'autres tâches)."""
        def work() -> Any:
            start = time.monotonic()
            out = self.service.annotate(tracks)
            log.debug("Duplicate marking: %d results in %.2f s", len(out), time.monotonic() - start)
            return out

        self.dispatcher.submit(work, ok, None, pool="search")

    # ------------------------------------------------------------ import par URL
    def import_url(self, url: str, ok: Callable[[str, Any], None], err: Optional[Callback] = None) -> None:
        """ok("spotify", SpotifyPlaylist) ou ok("direct", ResolvedUrl)."""
        def kind_name(k: UrlKind) -> str:
            return {UrlKind.APPLE: "Apple Music", UrlKind.TIDAL: "Tidal", UrlKind.AMAZON: "Amazon Music"}.get(k, "")

        kind = self.service.classify_url(url)
        if kind == UrlKind.SPOTIFY:
            work: Callable[[], Any] = lambda: ("spotify", self.service.fetch_spotify(url))  # noqa: E731
        elif kind == UrlKind.DEEZER:                                    # 1.4.0 (C86) : même suite que Spotify
            def work() -> Any:
                from ..core.deezer import DeezerError

                try:
                    return "spotify", self.service.fetch_deezer(url)
                except DeezerError as exc:
                    raise UrlImportError(t("error.deezer_private") if exc.private else str(exc)) from exc
        elif kind in (UrlKind.APPLE, UrlKind.TIDAL, UrlKind.AMAZON):     # 1.4.3 (C94) : même suite que Spotify
            def work() -> Any:
                from ..core.streaming_import import StreamingImportError, fetch

                try:
                    return "spotify", fetch(kind.value, url)
                except StreamingImportError as exc:
                    raise UrlImportError(t("error.streaming_private", name=kind_name(kind)) if exc.private
                                         else str(exc)) from exc
        elif kind in (UrlKind.YOUTUBE, UrlKind.SOUNDCLOUD):
            work = lambda: ("direct", self.service.resolve_direct(url))  # noqa: E731
        else:
            from ..core.urlimport import source_names

            (err or self._on_error)(UrlImportError(t("error.url_unknown", names=source_names())))  # 1.3.2 (C101)
            return
        def failed(exc: BaseException) -> None:
            (err or self._on_error)(exc)
            self.engine_failure(str(exc))

        self.dispatcher.submit(work, lambda r: ok(*r), failed, pool="net")

    def import_more(self, url: str, start: int, ok: Callable[[Any], None], err: Optional[Callback] = None) -> None:
        """1.4.2 (C172) : titres suivants d'une longue playlist YouTube / SoundCloud (à partir du titre `start`)."""
        self.dispatcher.submit(lambda: self.service.resolve_direct(url, start=start), ok, err or self._on_error,
                               pool="net")

    def is_url(self, text: str) -> bool:
        """Omnibar : lien à importer (Spotify, YouTube, SoundCloud) ou texte à chercher ?"""
        text = (text or "").strip()
        if not text or " " in text:
            return False
        return self.service.classify_url(text) != UrlKind.UNKNOWN or text.lower().startswith(("http://", "https://"))

    @staticmethod
    def parse_pasted_list(text: str) -> SpotifyPlaylist:
        return parse_text_list(text)

    def match_spotify(self, sources: Sequence[SpotifyTrack], on_item: Callable[[int, List[Candidate]], None],
                      on_done: Callable[[], None]) -> MatchHandle:
        """Cherche (en parallèle, 3 à la fois) les candidats Titre ET Vidéo de chaque morceau."""
        handle = MatchHandle(len(sources))
        if not sources:
            on_done()
            return handle

        def finish(i: int, cands: List[Candidate]) -> None:
            if handle.cancelled:
                return
            handle.done += 1
            on_item(i, cands)
            if handle.done >= handle.total:
                on_done()

        for i, src in enumerate(sources):
            self.dispatcher.submit(
                lambda src=src: None if handle.cancelled else self.service.match_spotify(src),
                lambda cands, i=i: finish(i, cands or []),
                lambda exc, i=i: finish(i, []),
                pool="match",
            )
        return handle

    # -------------------------------------------------------------------- réglages
    def apply_settings(self) -> None:
        """Applique les réglages modifiés (FFmpeg, dossier de destination, sauvegardes) et les enregistre."""
        s = self.settings
        self.service.set_ffmpeg_location(s.ffmpeg_location or None)
        self._apply_output()
        self.player.ffmpeg_location = s.ffmpeg_location or None
        self.player.latency_offset_ms = s.audio_latency_ms
        self.player.auto_gain = bool(getattr(s, "auto_gain", True))      # 1.4.3 (C109)
        self.tempo_grids.apply_settings()                               # 1.4.3 (C16)
        if self.library is not None:
            self.library.contents_dir = s.contents_dir.strip("/\\") or "Contents"
            self.library.backup_keep = s.backup_keep
            self.library.pdb_sync = s.pdb_sync
            self.library.pdb_allow_growth = s.pdb_allow_growth
            self.library.analyze = False          # 1.3.0-rc.3 (C32) : analyse par la file, après le téléchargement
            self.library.artwork = True
            self.library.ffmpeg_location = s.ffmpeg_location or None
            self.library.key_notation = s.key_notation
            self.library.auto_cue = s.auto_cue
            self.library.native_parts = s.native_parts()
            self.library.write_tags = s.write_tags                 # 1.4.3 (S05)
            self.library.energy_comment = s.energy_comment         # 1.4.4 (C108)
            if hasattr(self.library, "protect_foreign"):           # 1.4.3 (A07, C156)
                self.library.protect_foreign = s.protect_foreign
            if s.pdb_sync != "off" and not self.is_local:
                self._repair_pdb(self.library)      # option d'agrandissement activée : rattrapage aussitôt
        try:                                       # 1.4.1 (C141) : reflet or / argent coupé en mode léger
            from ..core.machine import light_active
            from . import motion
            from .shine import set_enabled

            set_enabled(not light_active(s))
            motion.set_light(light_active(s))                  # 1.5.0 (C268, C269)
        except Exception:  # noqa: BLE001
            log.debug("Ignored error in apply_settings", exc_info=True)  # 1.4.3 (A3-4)
        s.save()
        if not self.slsk_ready and self.slsk is not None:   # 1.4.0 (C10.2) : Soulseek désactivé -> déconnecté
            self.slsk_disconnect()
        self._emit("settings_saved")

    def _apply_output(self, retry: bool = True) -> None:
        if hasattr(self.service, "set_quality"):                          # 1.4.1 (C143)
            self.service.set_quality(self.settings.download_quality)
        if hasattr(self.service, "set_soundcloud_auth"):                  # 1.4.0 (C10.1)
            from ..core.soundcloud import auth_options

            self.service.set_soundcloud_auth(auth_options(self.settings.soundcloud_browser,
                                                          self.settings.soundcloud_token))
        if hasattr(self.service, "set_youtube"):                          # 1.4.0 (C48)
            from ..core.soundcloud import auth_options

            self.service.set_youtube(auth_options(self.settings.youtube_browser))
            # 1.4.0-rc.2 (B66) : navigateur choisi -> relance des refus « robot » (pas au démarrage)
            if retry and self.settings.youtube_browser:
                self.retry_bot_failures()

    @staticmethod
    def ffmpeg_status(location: str) -> Tuple[bool, str]:
        """(trouvé ?, texte d'état) pour l'onglet Paramètres."""
        if location:
            for name in ("ffmpeg.exe", "ffmpeg"):
                if (Path(location) / name).is_file():
                    return True, t("settings.ffmpeg_found", path=str(Path(location) / name))
            return False, t("settings.ffmpeg_not_in_folder")
        found = shutil.which("ffmpeg")
        return (True, t("settings.ffmpeg_in_path", path=found)) if found else (False, t("settings.ffmpeg_missing"))

    # ------------------------------------------------------------------- fermeture
    def shutdown(self) -> None:
        try:
            self.flush_merges()                     # 1.3.2 (C82) : rien de perdu à la fermeture
        except Exception:  # noqa: BLE001
            log.exception("Pending merges at shutdown")
        self.awake.set(False)                       # 1.5.1 (C357)
        self.analysis.cancel()
        try:
            from ..analysis.pool import shutdown as stop_analysis_processes

            stop_analysis_processes()               # 1.4.3 (A1-6)
        except Exception:  # noqa: BLE001
            log.debug("Ignored error in shutdown (analysis processes)", exc_info=True)
        self.settings.volume = self.player.volume
        self.settings.save()
        self.player.close()
        slsk, self.slsk = self.slsk, None                  # 1.4.0 (C10.2) : déconnexion de Soulseek
        if slsk is not None:
            try:
                slsk.stop()
            except Exception:  # noqa: BLE001
                log.info("Soulseek stop failed", exc_info=True)
        lib, self.library = self.library, None
        self.libraries.close_all()                  # 1.4.4 (A08) : bibliothèques gardées refermées aussi
        if lib is not None:
            try:
                lib.close()
            except Exception:  # noqa: BLE001
                log.exception("Closing the database")
        if self._preview_dir is not None:
            shutil.rmtree(self._preview_dir, ignore_errors=True)
        self.dispatcher.shutdown()

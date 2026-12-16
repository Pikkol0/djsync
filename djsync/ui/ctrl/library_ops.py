"""Bibliothèque de la clé : lecture, playlists, suppression, export.pdb, analyse, doublons, grille.

Toutes les écritures passent par `_write` (thread « db ») ; la sauvegarde AVANT modification est
faite par la couche DB elle-même. L'analyse a son propre thread (« analysis ») : la bibliothèque
reste utilisable pendant qu'elle tourne.
"""
from __future__ import annotations

import logging
import shutil
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from ...db import LibraryError, RekordboxUsbLibrary, UsbDrive
from ...i18n import plural, t
from ...models import LibraryTrack, PlaylistInfo

Callback = Callable[[Any], None]
log = logging.getLogger(__name__)


def _read_pool(lib: Any) -> str:
    """1.3.2 (B52) : la bibliothèque de l'ordinateur (protégée par un verrou) se lit dans sa propre file,
    sans attendre les écritures et calculs de la file « db » ; la clé garde une seule file (connexion SQLite
    partagée)."""
    return "ui_db" if getattr(lib, "is_local", False) else "db"
PLAYBACK_YIELD_S = 0.15      # 1.3.2-rc.4 (B50) : pause avant chaque empreinte à calculer pendant la lecture
FP_FAILURES_LOGGED = 5        # 1.3.0-rc.9 : « No fingerprint » détaillés au journal, ensuite comptés


def missing_summary(missing: Dict[int, str]) -> str:
    """1.3.2-rc.3 (B49) : « 49 fichiers introuvables (écartés) : 45 sur E: (pas branché) »."""
    text = plural("analysis.missing_one", "analysis.missing_many", len(missing))
    drives: Dict[str, int] = {}
    for drive in missing.values():
        if drive:
            drives[drive] = drives.get(drive, 0) + 1
    if drives:
        return t("analysis.missing_detail", count=text,
                 drives=", ".join(t("missing.offline_group", n=n, drive=d) for d, n in sorted(drives.items())))
    return text + "."


def pdb_warning(lib: Any, title: str = "") -> str:
    """Avertissement à afficher après une écriture si export.pdb n'a pas suivi ("" sinon). Le cas le plus
    fréquent (table pleine, ajout de pages désactivé) a son propre texte, qui dit quoi faire."""
    if lib.pdb_state != "stale" or not lib.pdb_problem:
        return ""
    if "last page full" in lib.pdb_problem and not lib.pdb_allow_growth:
        return t("msg.pdb_full_track", title=title) if title else t("msg.pdb_full")
    if title:
        return t("msg.pdb_not_updated_track", title=title, detail=lib.pdb_problem)
    return t("msg.pdb_not_updated", detail=lib.pdb_problem)


def existing_parent(path: Any) -> Any:
    """Le dossier lui-même s'il existe, sinon son plus proche parent existant (espace libre)."""
    from pathlib import Path

    p = Path(path)
    while not p.exists() and p.parent != p:
        p = p.parent
    return p


@dataclass
class DriveSummary:
    """Carte d'une clé sur l'Accueil."""

    drive: UsbDrive
    connected: bool
    total: int = 0
    free: int = 0
    tracks: int = -1           # -1 : inconnu (clé non connectée)
    playlists: int = -1
    unanalysed: int = -1
    has_pdb: bool = False
    is_local: bool = False      # V0.4.0 : bibliothèque Rekordbox de cet ordinateur
    busy: bool = False          # Rekordbox ouvert : lecture seule tant qu'il tourne
    filesystem: str = ""        # 1.3.0 (T01) : FAT32, exFAT, NTFS, HFS+…
    pdb_state: str = ""         # 1.3.0 (T01) : état d'export.pdb de la clé ouverte (ok, stale…)
    pdb_problem: str = ""


class TaskHandle:
    """Tâche longue annulable (analyse)."""

    def __init__(self, total: int) -> None:
        self.total, self.done = total, 0
        self.cancelled = False
        self.finished = False

    def cancel(self) -> None:
        self.cancelled = True


class AnalysisQueue(TaskHandle):
    """V0.2.4 : UNE file d'analyse pour toute l'appli, en arrière-plan (thread « analysis »).

    Ajouter des sons pendant qu'elle tourne les met à la suite (sans doublon) ; la progression est
    publiée par l'évènement « analysis » (barre latérale, vue « À analyser »), la bibliothèque est
    rafraîchie après chaque lot de sons. Aucune fenêtre modale : le reste de l'appli reste utilisable."""

    BATCH = 6

    def __init__(self) -> None:
        super().__init__(0)
        self.finished = True
        self._lock = threading.Lock()
        self.pending: List[int] = []
        self.batch: List[int] = []
        self.forced: set = set()
        self.ids: set = set()            # sons en file ou en cours (pour l'affichage)
        self.current = ""
        self.ok = self.skipped = self.failed = 0
        self.missing: Dict[int, str] = {}  # 1.3.2-rc.3 (B49) : fichier introuvable -> disque absent ou ""
        self.problems: List[str] = []
        self.on_done: List[Callable[[Any], None]] = []
        self.on_progress: List[Callable[[int, int, Optional[LibraryTrack], str], None]] = []
        # 1.4.0-rc.5 (C161) : téléchargements en cours dont le son sera analysé : comptés dès le départ
        self.expected: set = set()       # identifiants des téléchargements attendus
        self.stopped: set = set()        # téléchargements d'une analyse arrêtée : ne la relancent pas
        self.paused = False              # 1.4.1 (C145) : pause depuis le volet (le son en cours finit)

    @property
    def running(self) -> bool:
        return not self.finished

    @property
    def waiting(self) -> bool:
        """Plus rien à analyser pour l'instant, mais des téléchargements attendus."""
        with self._lock:
            return bool(self.expected) and not self.pending

    def expect(self, job_ids: Sequence[int]) -> int:
        """Téléchargements dont le son viendra dans cette session (le total grandit tout de suite)."""
        with self._lock:
            new = [j for j in dict.fromkeys(job_ids) if j not in self.expected]
            self.expected.update(new)
            self.total += len(new)
            return len(new)

    def fulfil(self, job_id: int, content_id: int, force: bool = False) -> bool:
        """Un téléchargement attendu est arrivé : son son prend sa place (déjà compté). False s'il n'était pas
        attendu. Un son déjà dans la file (doublon) est retiré du total."""
        with self._lock:
            if job_id not in self.expected:
                return False
            self.expected.discard(job_id)
            if content_id in self.ids:
                self.total -= 1
                return True
            self.pending.append(content_id)
            self.ids.add(content_id)
            if force:
                self.forced.add(content_id)
            return True

    def drop(self, job_id: int) -> bool:
        """Téléchargement attendu en échec ou annulé : retiré du total (la progression ne recule pas)."""
        with self._lock:
            if job_id not in self.expected:
                return False
            self.expected.discard(job_id)
            self.total -= 1
            return True

    def add(self, ids: Sequence[int], force: bool) -> int:
        with self._lock:
            new = [i for i in dict.fromkeys(ids) if i not in self.ids]
            self.pending += new
            self.ids.update(new)
            if force:
                self.forced.update(new)
            self.total += len(new)
            return len(new)

    def take(self, size: Optional[int] = None) -> List[int]:
        """Lot suivant (`size` : 1 en mode léger, C65)."""
        n = size or self.BATCH
        with self._lock:
            if self.cancelled:
                self.pending.clear()
            batch, self.pending = self.pending[:n], self.pending[n:]
            # 1.2.1 (C21) : ordre de traitement du lot en cours (forcés après les autres, comme `work`)
            self.batch = [i for i in batch if i not in self.forced] + [i for i in batch if i in self.forced]
            return batch

    def requeue(self, ids: Sequence[int]) -> None:
        """1.4.1 (C145) : sons d'un lot pas commencés à cause d'une pause : remis en tête de file."""
        with self._lock:
            self.pending = [i for i in ids if i not in self.pending] + self.pending

    def reset(self) -> None:
        with self._lock:
            self.paused = False
            self.total = self.done = self.ok = self.skipped = self.failed = 0
            self.pending, self.ids, self.forced, self.problems = [], set(), set(), []
            self.missing = {}
            self.batch = []
            self.cancelled, self.current = False, ""
            self.on_done, self.on_progress = [], []
            self.expected = set()

    def cancel(self) -> None:
        self.cancelled = True
        with self._lock:
            self.pending.clear()
            self.stopped |= self.expected          # C161 : ces téléchargements continuent sans relancer l'analyse
            self.total -= len(self.expected)
            self.expected = set()


class LibraryOpsMixin:
    # ------------------------------------------------------------------ 1.4.0 (C65) : mode léger
    def _light(self) -> bool:
        from ...core.machine import light_active

        return light_active(self.settings)

    def _wait_while_playing(self, q: Any, step: float = 0.5) -> None:
        """Mode léger : l'analyse en arrière-plan attend la fin de la lecture (le son reste fluide)."""
        import time

        from ...audio.player import PLAYING

        while not q.cancelled and getattr(getattr(self, "player", None), "state", None) == PLAYING:
            time.sleep(step)

    # ------------------------------------------------------------------ lecture
    def load_library(self, ok: Callback, err: Optional[Callback] = None) -> None:
        """ok({"playlists": [...], "tracks": [...], "stats": {playlist_id: PlaylistStats}})."""
        lib = self.library
        if lib is None:
            ok({"playlists": [], "tracks": [], "stats": {}})
            return

        def work() -> Dict[str, Any]:
            data = {"playlists": lib.list_playlists(), "tracks": lib.list_tracks(), "stats": {}}
            try:                                        # statistiques : jamais bloquantes
                data["stats"] = lib.playlist_stats()
            except Exception as exc:  # noqa: BLE001
                log.warning("Playlist statistics unavailable: %s", exc, exc_info=exc)
            return data

        def done(data: Dict[str, Any]) -> None:
            if lib is self.library:
                self.playlists = data["playlists"]
                ok(data)

        self.dispatcher.submit(work, done, err or self._on_error, pool="db")

    def fetch_playlists(self, ok: Callback) -> None:
        lib = self.library
        if lib is None:
            ok([])
            return

        def done(playlists: List[PlaylistInfo]) -> None:
            self.playlists = playlists
            ok(playlists)

        self.dispatcher.submit(lib.list_playlists, done, self._on_error, pool=_read_pool(lib))   # 1.3.2 (B52)

    def playlist_tracks(self, playlist_id: int, ok: Callback) -> None:
        """1.3.2 (B52) : ouvrir une playlist passe par sa propre file (« ui_db »), plus derrière les écritures
        des téléchargements et les calculs de fond ; noté au journal s'il dure plus d'1 s."""
        lib = self.library
        if lib is None:
            return
        import time

        asked = time.monotonic()

        def work() -> Any:
            started = time.monotonic()
            out = lib.get_playlist_tracks(playlist_id)
            done = time.monotonic()
            if done - asked >= 1.0:
                log.info("Slow playlist opening: %.1f s (waiting %.1f s, reading %.1f s, %d tracks)",
                         done - asked, started - asked, done - started, len(out))
            return out

        self.dispatcher.submit(work, ok, self._on_error, pool=_read_pool(lib))

    def drive_summaries(self, ok: Callable[[List[DriveSummary]], None]) -> None:
        """Clés détectées pour l'Accueil : espace libre, contenu (si connectée), export.pdb."""
        drives: List[Any] = list(self.drives)
        if self.local is not None:
            drives.append(self.local)
        if self.drive is not None and all(str(d.db_path) != str(self.drive.db_path) for d in drives):
            drives.insert(0, self.drive)
        lib, active = self.library, self.drive

        rb_open = bool(getattr(self, "_rekordbox_was_running", False))   # rc.5 (B26) : état stable de la veille

        def work() -> List[DriveSummary]:
            out = []
            for d in drives:
                local = bool(getattr(d, "is_local", False))
                connected = active is not None and str(d.db_path) == str(active.db_path) and lib is not None
                s = DriveSummary(d, connected, has_pdb=not local and (d.db_path.parent / "export.pdb").is_file(),
                                 is_local=local, busy=local and rb_open)
                if not local:
                    from ...db.usb import drive_filesystem

                    s.filesystem = drive_filesystem(d.root)
                try:
                    usage = shutil.disk_usage(existing_parent(d.root))
                    s.total, s.free = usage.total, usage.free
                except OSError:
                    log.debug("Ignored error in work", exc_info=True)  # 1.4.3 (A3-4)
                if connected:
                    try:
                        s.tracks = lib.track_count()
                        s.playlists = sum(1 for p in lib.list_playlists() if not p.is_folder)
                        s.unanalysed = len(lib.unanalysed_tracks())
                        s.pdb_state = str(getattr(lib, "pdb_state", "") or "")
                        s.pdb_problem = str(getattr(lib, "pdb_problem", "") or "")
                    except LibraryError:
                        log.debug("Ignored error in work", exc_info=True)  # 1.4.3 (A3-4)
                out.append(s)
            return out

        self.dispatcher.submit(work, ok, self._on_error, pool="db")

    # -------------------------------------------------------- bibliothèque (écriture)
    def _write(self, fn: Callable[[RekordboxUsbLibrary], Any], ok: Optional[Callback] = None,
               success: str = "", err: Optional[Callback] = None, removed: Optional[Tuple[int, List[int]]] = None,
               ) -> None:
        """Exécute une écriture dans le thread DB puis rafraîchit les vues et les doublons.

        1.4.3-rc.2 (B120, B121) : `removed` = (playlist, sons) pour un retrait d'une playlist (playlist > 0) ou une
        suppression (0) : la Bibliothèque retire ces lignes sans recharger la liste ouverte (`take_removal`), et
        l'index des doublons est relu plus tard, hors du fil de la base (rien à relire pour un retrait)."""
        lib = self.library
        if lib is None:
            self.message("error", t("msg.no_drive"))
            return

        def work() -> Any:
            result = fn(lib)
            if removed is None:
                self.service.refresh_library()
            return result

        def done(result: Any) -> None:
            warning = pdb_warning(lib)
            if warning:
                self.message("warn", warning)
            elif success:
                self.message("ok", success)
            if removed is not None:
                self._removal = (int(removed[0]), [int(c) for c in removed[1]])
                if not removed[0]:                       # suppression : doublons relus plus tard
                    self._refresh_duplicates_later(lib)
            self._emit("library")
            self._removal = None
            if ok:
                ok(result)

        self.dispatcher.submit(work, done, err or self._on_error, pool="db")

    def take_removal(self) -> Optional[Tuple[int, List[int]]]:
        """1.4.3-rc.2 (B121) : (playlist, sons) retirés par l'écriture qui déclenche l'évènement « library » en
        cours (playlist 0 : sons supprimés de la bibliothèque), None sinon."""
        return getattr(self, "_removal", None)

    DUP_REFRESH_MS = 3000

    def _refresh_duplicates_later(self, lib: Any) -> None:
        """1.4.3-rc.2 (B120) : index des doublons relu une fois après une rafale de suppressions."""
        if self.__dict__.get("_dup_refresh_pending"):
            return
        self._dup_refresh_pending = True

        def fire() -> None:
            self._dup_refresh_pending = False
            self._refresh_library_async(lib)

        try:
            self.dispatcher.call_later(self.DUP_REFRESH_MS, fire)
        except Exception:  # noqa: BLE001 - répartiteur sans minuterie (tests)
            fire()

    def create_playlist(self, name: str, parent_id: int = 0, ok: Optional[Callback] = None,
                        err: Optional[Callback] = None) -> None:
        self._write(lambda lib: lib.create_playlist(name, parent_id), ok, t("msg.playlist_created", name=name.strip()), err)

    def create_folder(self, name: str, parent_id: int = 0, ok: Optional[Callback] = None) -> None:
        self._write(lambda lib: lib.create_folder(name, parent_id), ok, t("msg.folder_created", name=name.strip()))

    def rename_playlist(self, playlist_id: int, name: str, ok: Optional[Callback] = None) -> None:
        self._write(lambda lib: lib.rename_playlist(playlist_id, name), ok, t("msg.playlist_renamed"))

    def delete_playlist(self, playlist_id: int, ok: Optional[Callback] = None,
                        tracks: Sequence[int] = ()) -> None:
        """1.4.3 (A07) : `tracks` : sons supprimés avec la playlist (« La playlist et ses sons »), sous une seule
        sauvegarde ; leurs fichiers suivent la même règle que « Supprimer » (corbeille sur l'ordinateur)."""
        ids = [int(c) for c in tracks]
        if not ids:
            self._write(lambda lib: lib.delete_playlist(playlist_id), ok, t("msg.playlist_deleted"))
            return

        def fn(lib: Any) -> Tuple[int, int]:
            with lib.batch():
                lib.delete_playlist(playlist_id)
                return lib.delete_tracks(ids, True)

        def done(result: Tuple[int, int]) -> None:
            removed, failures = result
            text = t("msg.playlist_and_tracks_deleted") + " " + plural("msg.deleted_one", "msg.deleted_many", removed)
            trashed = int(getattr(self.library, "last_trashed", 0) or 0) if self.is_local else 0
            if trashed:
                text += " " + plural("msg.files_trashed_one", "msg.files_trashed_many", trashed)
            if failures:
                text += " " + t("msg.files_not_trashed" if self.is_local else "msg.files_not_deleted", n=failures)
            self.message("warn" if failures else "ok", text)
            if ok:
                ok(result)

        self._write(fn, done)

    def playlist_content(self, playlist_id: int, ok: Callable[[List[LibraryTrack], int], None]) -> None:
        """1.4.3 (A07) : sons d'une playlist (ou de toutes les playlists d'un dossier, listes intelligentes exclues)
        et combien d'entre eux sont aussi dans une autre playlist. ok(sons, partagés)."""
        lib = self.library
        if lib is None:
            ok([], 0)
            return

        def work() -> Tuple[List[LibraryTrack], int]:
            lists = lib.list_playlists()
            kids: Dict[int, List[Any]] = {}
            for p in lists:
                kids.setdefault(p.parent_id, []).append(p)
            first = next((p for p in lists if p.playlist_id == playlist_id), None)
            todo, targets = ([first] if first is not None else []), []
            while todo:
                p = todo.pop()
                if p.is_folder:
                    todo += kids.get(p.playlist_id, [])
                elif p.is_editable:
                    targets.append(p.playlist_id)
            found: Dict[int, LibraryTrack] = {}
            for pid in targets:
                for x in lib.get_playlist_tracks(pid):
                    found.setdefault(x.content_id, x)
            shared = 0
            if found and hasattr(lib, "playlists_of"):
                inside = set(targets)
                shared = sum(1 for pids in lib.playlists_of(list(found)).values() if set(pids) - inside)
            return list(found.values()), shared

        self.dispatcher.submit(work, lambda r: ok(*r), self._on_error, pool="db")

    def add_to_playlists(self, content_ids: Sequence[int], playlist_ids: Sequence[int]) -> None:
        def run(lib: RekordboxUsbLibrary) -> int:
            with lib.batch():
                return sum(lib.add_to_playlist(pid, content_ids) for pid in playlist_ids)
        self._write(run, lambda n: None, plural("msg.added_to_playlists_one", "msg.added_to_playlists_many",
                                                len(content_ids)))

    def remove_from_playlist(self, playlist_id: int, content_ids: Sequence[int]) -> None:
        """1.4.3 (A2-21) : « Annuler » dans la bulle remet les sons retirés, à leur place d'avant."""
        removed = [int(c) for c in content_ids]

        def fn(lib: Any) -> List[int]:
            before = [x.content_id for x in lib.get_playlist_tracks(playlist_id)]
            lib.remove_from_playlist(playlist_id, removed)
            return before

        def done(before: List[int]) -> None:
            if before and any(c in before for c in removed):
                self._emit("message_action", t("action.undo"), lambda: self._undo_remove(playlist_id, removed, before))

        self._write(fn, done, t("msg.removed_from_playlist"), removed=(playlist_id, removed))

    def _undo_remove(self, playlist_id: int, removed: Sequence[int], before: Sequence[int]) -> None:
        back = [c for c in removed if c in before]

        def fn(lib: Any) -> None:
            with lib.batch():
                lib.add_to_playlist(playlist_id, back)
                lib.set_playlist_order(playlist_id, list(before))
            log.info("Removal from playlist %s undone (%d track(s))", playlist_id, len(back))

        self._write(fn, None, t("msg.remove_undone"))

    def move_tracks(self, content_ids: Sequence[int], from_id: int, to_id: int) -> None:
        self._write(lambda lib: lib.move_tracks(content_ids, from_id, to_id), None, t("msg.tracks_moved"))

    def save_order(self, playlist_id: int, content_ids: Sequence[int], ok: Optional[Callback] = None) -> None:
        self._write(lambda lib: lib.set_playlist_order(playlist_id, content_ids), ok, t("msg.order_saved"))

    def delete_tracks(self, content_ids: Sequence[int], delete_files: bool = True, without_copy: str = "") -> None:
        ids = [int(c) for c in content_ids]
        lib0 = self.library
        # 1.4.3-rc.2 (B120) : sur l'ordinateur, la base d'abord (les lignes disparaissent), puis les fichiers à la
        # corbeille dans un travail à part, en lot ; le message attend la fin de la corbeille
        later = bool(delete_files and not without_copy and hasattr(lib0, "trash_pending"))

        def report(removed: int, failures: int, trashed: int) -> None:
            text = plural("msg.deleted_one", "msg.deleted_many", removed)
            if trashed:                                    # 1.4.3 (A07, C156) : récupérables
                text += " " + plural("msg.files_trashed_one", "msg.files_trashed_many", trashed)
            if failures:
                text += " " + t("msg.files_not_trashed" if self.is_local else "msg.files_not_deleted", n=failures)
            self.message("warn" if failures else "ok", text)

        def done(result: Any) -> None:
            removed, failures = result
            if not later:
                trashed = int(getattr(self.library, "last_trashed", 0) or 0) if self.is_local else 0
                report(removed, failures, trashed)
                return

            def trashed_ok(res: Tuple[int, int]) -> None:
                report(removed, res[1], int(getattr(lib0, "last_trashed", 0) or 0))

            def trash_failed(exc: BaseException) -> None:
                log.warning("Files of deleted tracks not moved to the trash: %s", exc)
                report(removed, 0, 0)

            self.dispatcher.submit(lib0.trash_pending, trashed_ok, trash_failed, pool="tools")

        def failed(exc: BaseException) -> None:
            # 1.4.2 (A6-6, règle 3) : clé pleine → suppression sans copie proposée s'il existe un point de retour
            full = self.full_error(exc)
            lib = self.library
            if full is None or not delete_files or without_copy or lib is None or not hasattr(lib, "full_return_point"):
                self._on_error(exc)
                return

            def found(point: Any) -> None:
                if point is None:
                    self.key_full(full)
                    return
                self._emit("key_full_delete", len(content_ids), point,
                           lambda: self.delete_tracks(content_ids, True, point.id))

            self.dispatcher.submit(lib.full_return_point, found, lambda _e: self.key_full(full), pool="db")

        def logged(fn: Callable[[Any], Any]) -> Callable[[Any], Any]:
            """1.4.4 (C223) : sons notés dans la liste « Sons supprimés » une fois la suppression faite."""
            def run(lib: Any) -> Any:
                before = []
                for cid in ids:
                    try:
                        before.append(lib.get_track(cid))
                    except Exception:  # noqa: BLE001 - son introuvable : rien à noter
                        log.debug("Deleted track %s not read before deletion", cid, exc_info=True)
                result = fn(lib)
                try:
                    from ...core.deleted_log import DeletedLog

                    DeletedLog(lib.backup_dir).add(before)
                except Exception as exc:  # noqa: BLE001 - la suppression est faite, la liste est un confort
                    log.warning("Deleted tracks list not updated: %s", exc)
                return result
            return run

        if without_copy:
            self._write(logged(lambda lib: lib.delete_tracks(content_ids, delete_files, without_copy=without_copy)),
                        done, err=failed, removed=(0, ids))
        elif later:
            self._write(logged(lambda lib: lib.delete_tracks(content_ids, delete_files, files_later=True)), done,
                        err=failed, removed=(0, ids))
        else:
            self._write(logged(lambda lib: lib.delete_tracks(content_ids, delete_files)), done, err=failed,
                        removed=(0, ids))

    # ------------------------------------------------------------ export.pdb (anciennes platines)
    def pdb_status(self, ok: Callback) -> None:
        lib = self.library
        if lib is not None:
            self.dispatcher.submit(lib.pdb_status, ok, self._on_error, pool="db")

    def pdb_sync_now(self, ok: Optional[Callback] = None, failed: Optional[Callback] = None) -> None:
        """Paramètres ▸ Synchroniser maintenant, et 1.3.0-rc.3 (C36) bouton de l'Accueil : réconciliation
        complète d'export.pdb. L'Accueil est redessiné dans tous les cas (réussite, écart restant, échec)."""
        lib = self.library

        def done(summary: Any) -> None:
            if getattr(lib, "pdb_state", "ok") == "stale":
                self.message("warn", t("msg.pdb_left", detail=getattr(lib, "pdb_problem", "") or "?"))
            else:
                self.message("ok", t("msg.pdb_up_to_date"))
            self._emit("library")
            if ok:
                ok(summary)

        def error(exc: BaseException) -> None:
            text = str(exc)
            if "another program" in text or "Permission denied" in text:
                self.message("warn", t("msg.pdb_locked"))
            else:
                self._on_error(exc)
            self._emit("library")
            if failed:
                failed(exc)

        if lib is None:
            self.message("error", t("msg.no_drive"))
            return
        self.dispatcher.submit(lib.pdb_catch_up, done, error, pool="db")

    # ------------------------------------------------------------------ analyse (V0.2.0)
    def orphan_ids(self, content_ids: Sequence[int], ok: Callable[[set], None]) -> None:
        """1.3.2 (C56) : sons qui ne sont dans aucune playlist (les playlists intelligentes ne comptent pas)."""
        ids = [int(i) for i in content_ids]
        self.playlist_membership(ids, lambda found: ok({cid for cid in ids if not found.get(cid)}))

    def playlist_membership(self, content_ids: Sequence[int], ok: Callable[[Dict[int, List[int]]], None]) -> None:
        """1.4.0 (C103) : playlists (identifiants) de chaque son, par lots de 800, hors du fil de l'interface."""
        lib = self.library
        ids = [int(i) for i in content_ids]
        if lib is None or not ids or not hasattr(lib, "playlists_of"):
            ok({})
            return

        def work() -> Dict[int, List[int]]:
            out: Dict[int, List[int]] = {}
            for k in range(0, len(ids), 800):
                found = lib.playlists_of(ids[k:k + 800])
                out.update({int(cid): list(v) for cid, v in found.items() if v})
            return out

        self.dispatcher.submit(work, ok, lambda exc: log.info("Playlist membership not read: %s", exc), pool="db")

    def cue_marks(self, tracks: Sequence[LibraryTrack], ok: Callable[[Dict[int, Any]], None]) -> None:
        """1.4.1 (C60) : hot cues, boucles et mémoires de chaque son (`core.cue_marks.CueMark`), hors du fil de
        l'interface ; ok() n'est pas appelé si la bibliothèque a changé entre-temps."""
        lib = self.library
        items = [x for x in tracks if x is not None]
        if lib is None or not items:
            ok({})
            return

        def work() -> Dict[int, Any]:
            from ...core.cue_marks import read_marks

            return read_marks(lib, items, should_stop=lambda: self.library is not lib)

        def done(marks: Dict[int, Any]) -> None:
            if self.library is lib:
                ok(marks)

        self.dispatcher.submit(work, done, lambda exc: log.info("Cue marks not read: %s", exc), pool="cues")

    def track_extras(self, tracks: Sequence[LibraryTrack], ok: Callable[[Dict[int, Dict[str, Any]]], None],
                     dups: bool = True) -> None:
        """1.4.2 (C113) : colonnes My Tags, Dernière lecture, Analyse (grille vérifiée à la main) et Doublon,
        lues hors du fil de l'interface ; ok() n'est pas appelé si la bibliothèque a changé entre-temps.
        1.4.3-rc.3 (B126) : `dups` False (colonne Doublon masquée) : pas de recherche de doublons."""
        lib = self.library
        items = [x for x in tracks if x is not None]
        if lib is None or not items:
            ok({})
            return

        def work() -> Dict[int, Dict[str, Any]]:
            from ...core.duplicates import find_duplicate_groups
            from ...db import grid_marks

            ids = [x.content_id for x in items]
            out: Dict[int, Dict[str, Any]] = {i: {"mytags": [], "last_played": ""} for i in ids}
            if hasattr(lib, "track_extras"):
                for cid, d in lib.track_extras(ids).items():
                    out.setdefault(int(cid), {}).update(d)
            try:
                checked = grid_marks.load(lib.backup_dir)
            except Exception:  # noqa: BLE001
                log.debug("Handled error in work", exc_info=True)  # 1.4.3 (A3-4)
                checked = set()
            for cid in ids:
                out[cid]["grid_checked"] = cid in checked
            for group in (find_duplicate_groups(items) if dups else ()):   # comme « Ses doublons » de l'onglet Un son
                gids = [y.content_id for y in group]
                for cid in gids:
                    out.setdefault(cid, {})["dup"] = [g for g in gids if g != cid]
            return out

        def done(extras: Dict[int, Dict[str, Any]]) -> None:
            if self.library is lib:
                ok(extras)

        self.dispatcher.submit(work, done, lambda exc: log.info("Track extras not read: %s", exc), pool="tools")

    def unanalysed(self, ok: Callable[[List[LibraryTrack]], None]) -> None:
        lib = self.library
        if lib is None:
            ok([])
            return
        self.dispatcher.submit(lib.unanalysed_tracks, ok, self._on_error, pool="db")

    @property
    def analysis(self) -> AnalysisQueue:
        if "_analysis" not in self.__dict__:
            self._analysis = AnalysisQueue()
        return self._analysis

    @property
    def analysis_results(self) -> Dict[int, str]:
        """content_id -> « ok » / « failed » : sons analysés pendant cette session."""
        if "_analysis_results" not in self.__dict__:
            self._analysis_results: Dict[int, str] = {}
        return self._analysis_results

    def analyze(self, content_ids: Sequence[int], force: bool = False,
                on_progress: Optional[Callable[[int, int, Optional[LibraryTrack], str], None]] = None,
                on_done: Optional[Callable[[Any], None]] = None, quiet: bool = False,
                expect: Sequence[int] = ()) -> Optional[TaskHandle]:
        """Met des sons dans la file d'analyse (BPM / grille / tonalité / formes d'onde) et la lance si
        elle ne tourne pas. Renvoie la file (annulable). Avec `force`, les sons analysés par Rekordbox suivent
        le choix mémorisé (1.4.1, D20) : passer par ui.reanalyse.analyse_again pour le demander.
        `expect` (1.4.0-rc.5, C161) : téléchargements dont le son sera analysé, comptés tout de suite."""
        lib = self.library
        if lib is None:
            self.message("error", t("msg.no_drive"))
            return None
        q = self.analysis
        if not q.running:
            q.reset()
        if on_done:
            q.on_done.append(on_done)
        if on_progress:
            q.on_progress.append(on_progress)
        added = q.add(content_ids, force)
        added += q.expect(expect)
        if q.running:
            if added and not quiet:       # quiet : analyse après téléchargement (C32), pas de message par son
                self.message("info", plural("msg.analysis_queued_one", "msg.analysis_queued_many", added))
            self._emit("analysis")
            return q
        q.finished = False
        self._emit("analysis")

        def progress(_i: int, _total: int, track: Optional[LibraryTrack], problem: str) -> None:
            q.done += 1
            if track is not None:
                q.current = track.display_name
            if problem:
                q.problems.append(f"{track.display_name if track else '?'}: {problem}"[:160])
                # 1.3.2-rc.2 (C76) : la raison d'un échec dans le journal (« 11 en échec » sans détail)
                log.warning("Analysis failed for track %s: %s", track.content_id if track else "?", problem[:300])
            self.dispatcher.post(self._analysis_progress, q.done, q.total, track, problem)

        def wait_while_paused() -> None:
            # 1.4.1 (C145) : pause du volet ; libérée par la reprise, l'arrêt ou la fermeture de l'application
            while q.paused and not q.cancelled and not getattr(self.dispatcher, "_closed", False):
                time.sleep(0.2)

        def work() -> Any:
            while True:
                wait_while_paused()
                light = self._light()
                if light:                    # 1.4.0 (C65) : mode léger, pas d'analyse pendant la lecture
                    self._wait_while_playing(q)
                from ...analysis.pool import set_light, worker_count

                set_light(light)             # 1.4.3 (A1-6) : plusieurs cœurs, sauf en mode léger
                workers = worker_count()
                batch = q.take(1 if light else (max(q.BATCH, workers * 2) if workers > 1 else None))
                if not batch and q.waiting and not q.cancelled:     # 1.4.0-rc.5 (C161) : même session
                    if q.current != t("analysis.waiting_downloads"):
                        q.current = t("analysis.waiting_downloads")
                        self.dispatcher.post(self._emit, "analysis")
                    time.sleep(0.3)
                    continue
                if not batch or q.cancelled:
                    break
                batch = self._skip_missing(lib, q, batch)        # 1.3.2-rc.3 (B49)
                normal = [i for i in batch if i not in q.forced]
                forced = [i for i in batch if i in q.forced]
                left: List[int] = []
                for ids, force_it in ((normal, False), (forced, True)):
                    if ids and q.paused and not q.cancelled:
                        left += ids                           # C145 : pause, lot remis en file
                        continue
                    if ids and not q.cancelled:
                        seen = [0]

                        def step(i: int, n: int, track: Optional[LibraryTrack], problem: str,
                                 _seen: List[int] = seen) -> None:
                            _seen[0] = i
                            progress(i, n, track, problem)

                        a, sk, fl = lib.analyze_tracks(ids, force=force_it, on_progress=step,
                                                       should_stop=lambda: q.cancelled or q.paused)
                        q.ok, q.skipped, q.failed = q.ok + a, q.skipped + sk, q.failed + fl
                        if q.paused and not q.cancelled:      # C145 : arrêt après le son en cours
                            left += ids[seen[0]:]
                if left:
                    q.requeue(left)
                self.dispatcher.post(self._analysis_batch_saved, lib)
            return q.ok, q.skipped, q.failed

        def finish(result: Any) -> None:
            q.finished, q.current = True, ""
            if self.library is lib:
                self.service.refresh_library()
                if q.forced:
                    self.refresh_rekordbox_originals()      # 1.4.1 (C131)
            if result is not None:
                ok_n, skipped, failed = result
                text = t("msg.analysis_done", done=ok_n, skipped=skipped, failed=failed)
                missing = dict(q.missing)
                if missing:                    # 1.3.2-rc.3 (B49) : introuvables à part, pas en échec
                    text += "  " + missing_summary(missing)
                if q.cancelled:
                    text = t("msg.analysis_stopped") + "  " + text
                warning = pdb_warning(lib)
                self.message("warn" if (failed or warning or missing) else "ok", warning or text)
                if missing and not warning:
                    self._emit("message_action", t("missing.see_in_diagnostic"),
                               lambda: self._emit("open_diagnostic", "missing"))
            self._emit("library")
            self._emit("analysis")
            for cb in list(q.on_done):
                try:
                    cb(result)
                except Exception:  # noqa: BLE001
                    log.exception("analysis callback")

        def fail(exc: BaseException) -> None:
            self._on_error(exc)
            finish(None)

        self.dispatcher.submit(work, finish, fail, pool="analysis")
        return q

    def _skip_missing(self, lib: Any, q: "AnalysisQueue", batch: List[int]) -> List[int]:
        """1.3.2-rc.3 (B49) : quel que soit le bouton qui a lancé l'analyse (« Tout analyser », Analyser de
        la Bibliothèque, page Analyser), un son dont le fichier est introuvable n'est pas analysé ni compté
        en échec : il est mis à part (« introuvable », disque absent nommé). Appelé dans le fil d'analyse."""
        from .diagnostic import missing_reason

        keep: List[int] = []
        for cid in batch:
            try:
                track = lib.get_track(cid)
            except Exception:  # noqa: BLE001 - son disparu : l'analyse le signalera
                log.debug("Handled error in _skip_missing", exc_info=True)  # 1.4.3 (A3-4)
                keep.append(cid)
                continue
            reason = missing_reason(lib, track)
            if reason is None:
                keep.append(cid)
                continue
            q.missing[cid] = reason
            q.done += 1
            self.dispatcher.post(self._analysis_missing, cid, reason, q.done, q.total, track)
        return keep

    def _analysis_missing(self, cid: int, reason: str, i: int, total: int, track: LibraryTrack) -> None:
        self.analysis_results[cid] = "missing"
        self.missing_files[cid] = reason
        for cb in list(self.analysis.on_progress):
            try:
                cb(i, total, track, "")
            except Exception:  # noqa: BLE001
                log.debug("analysis progress callback", exc_info=True)
        self._emit("analysis")

    @property
    def missing_files(self) -> Dict[int, str]:
        """1.3.2-rc.3 (C124, B49) : sons de la bibliothèque ouverte dont le fichier est introuvable
        ({content_id: disque absent ou ""}), vérifiés en arrière-plan à l'ouverture (check_missing_files)."""
        if "_missing_files" not in self.__dict__:
            self._missing_files: Dict[int, str] = {}
        return self._missing_files

    def check_missing_files(self, tracks: Sequence[LibraryTrack],
                            ok: Optional[Callable[[Dict[int, str]], None]] = None) -> None:
        """Vérifie (hors du fil de l'interface) que le fichier de chaque son existe ; évènement
        « missing_files » à la fin."""
        import time

        lib = self.library
        if lib is None:
            self._missing_files = {}
            return
        items = list(tracks)
        key = (id(lib), len(items))
        last = self.__dict__.get("_missing_checked")
        if last is not None and last[0] == key and time.monotonic() - last[1] < 20:
            if ok:                                     # vues qui rechargent ensemble : un seul passage
                ok(self.missing_files)
            return
        if last is None or last[0][0] != key[0]:
            self._missing_files = {}                   # autre bibliothèque : rien de l'ancienne
        self._missing_checked = (key, time.monotonic())

        def work() -> Dict[int, str]:
            from .diagnostic import missing_map

            return missing_map(lib, items)

        def done(found: Dict[int, str]) -> None:
            if self.library is not lib:
                return
            found = dict(found)
            # 1.4.3 (rc.3) : un passage commencé avant qu'une analyse trouve un fichier introuvable ne l'efface pas
            for cid, reason in self.missing_files.items():
                if cid not in found and self.analysis_results.get(cid) == "missing":
                    found[cid] = reason
            self._missing_files = found
            self._emit("missing_files")
            if ok:
                ok(self._missing_files)

        self.dispatcher.submit(work, done, lambda exc: log.info("Missing files not checked: %s", exc), pool="tools")

    def _analysis_progress(self, i: int, total: int, track: Optional[LibraryTrack], problem: str) -> None:
        if track is not None:          # état par son pour Téléchargements & analyse (toute la session)
            self.analysis_results[track.content_id] = "failed" if problem else "ok"
        for cb in list(self.analysis.on_progress):
            try:
                cb(i, total, track, problem)
            except Exception:  # noqa: BLE001 - fenêtre fermée…
                log.debug("analysis progress callback", exc_info=True)
        self._emit("analysis")

    def _analysis_batch_saved(self, lib: Any) -> None:
        """Un lot vient d'être enregistré : la bibliothèque affichée suit (pastilles, BPM, « À analyser »)."""
        if self.library is lib and self.analysis.running:
            # 1.4.3 (A1-9) : index des doublons hors du fil de l'interface, évènement regroupé
            self._refresh_library_async(lib, self._emit_library_soon)

    def pause_analysis(self, paused: bool = True) -> None:
        """1.4.1 (C145) : pause (le son en cours finit, le suivant attend) ou reprise de l'analyse."""
        if self.analysis.running and self.analysis.paused != paused:
            self.analysis.paused = paused
            self._emit("analysis")

    def stop_analysis(self) -> None:
        if self.analysis.running:
            self.analysis.cancel()
            self.message("info", t("analysis.stopping"))
            self._emit("analysis")

    # ------------------------------------- 1.4.1 (C131, D20) : sons analysés par Rekordbox
    def native_ids(self, content_ids: Sequence[int], ok: Callable[[set], None]) -> None:
        """ok(sons de la liste dont l'analyse vient de Rekordbox)."""
        lib = self.library
        if lib is None or not hasattr(lib, "native_ids"):
            ok(set())
            return
        ids = list(content_ids)
        self.dispatcher.submit(lambda: lib.native_ids(ids), ok, lambda _e: ok(set()), pool="db")

    def set_native_parts(self, parts: Sequence[str]) -> None:
        """Choix « que réanalyser sur les sons analysés par Rekordbox » : mémorisé et appliqué."""
        s = self.settings
        s.reanalyze_rekordbox = [p for p in ("grid", "key", "waves") if p in parts]
        s.reanalyze_rekordbox_asked = True
        s.save()
        if self.library is not None:
            self.library.native_parts = s.native_parts()

    @property
    def rekordbox_originals(self) -> set:
        """Sons dont l'analyse d'origine de Rekordbox est gardée (tenu à jour en arrière-plan)."""
        return self.__dict__.setdefault("_rekordbox_originals", set())

    def refresh_rekordbox_originals(self) -> None:
        lib = self.library
        if lib is None or not hasattr(lib, "rekordbox_originals"):
            self.__dict__["_rekordbox_originals"] = set()
            return

        def done(found: Any) -> None:
            if self.library is lib:
                self.__dict__["_rekordbox_originals"] = set(found or ())

        self.dispatcher.submit(lib.rekordbox_originals, done, lambda _e: None, pool="db")

    def restore_rekordbox_analysis(self, content_id: int, ok: Optional[Callback] = None) -> None:
        def done(result: Any) -> None:
            self.refresh_rekordbox_originals()
            if ok:
                ok(result)

        self._write(lambda lib: lib.restore_rekordbox_analysis(content_id), done, t("msg.rekordbox_restored"))

    def analyze_missing(self, ok: Optional[Callback] = None) -> None:
        """Compatibilité V1.1-A4 : analyse tous les sons DJSync non analysés."""
        self.unanalysed(lambda tracks: self.analyze([x.content_id for x in tracks], on_done=ok))

    # -------------------------------------------------------- son en cours (lecteur, V0.2.4)
    def current_library_id(self) -> Optional[int]:
        """content_id du son en cours de lecture s'il est sur la clé (son de la bibliothèque, ou
        téléchargement terminé et ajouté), sinon None."""
        item = self.current_item
        if item is None or self.library is None:
            return None
        if item.kind == "library":
            return item.item.content_id
        if item.kind == "job":
            return getattr(item.item, "content_id", None)
        return None

    def fresh_track(self, content_id: int, ok: Callable[[LibraryTrack], None]) -> None:
        """Relit un son dans la base (état d'analyse, BPM et tonalité à jour)."""
        lib = self.library
        if lib is None:
            self.message("error", t("msg.no_drive"))
            return
        self.dispatcher.submit(lambda: lib.get_track(content_id), ok, self._on_error, pool="db")

    # -------------------------------------------------------------- grille de temps
    def load_grid(self, content_id: int, ok: Callback, err: Optional[Callback] = None) -> None:
        """ok({"grid": BeatGrid, "detail": [(hauteur, couleur)] à 150 colonnes/s})."""
        lib = self.library
        if lib is None:
            return

        def work() -> Dict[str, Any]:
            from ...analysis.anlz import read_detail

            grid = lib.beat_grid(content_id)
            ext = grid.dat_path.with_suffix(".EXT")
            try:
                detail = read_detail(ext.read_bytes(), self.settings.waveform_style) if ext.is_file() else []
            except (OSError, ValueError):
                detail = []
            band = None                                # 1.3.0-rc.3 (B21) : 3 bandes de Rekordbox (.2EX)
            two = grid.dat_path.with_suffix(".2EX")
            try:
                if two.is_file():
                    from ...analysis.anlz import read_band_detail

                    band = read_band_detail(two.read_bytes())
            except (OSError, ValueError):
                band = None
            try:                                       # 1.3.0 (C22) : hot cues, boucles et mémoires
                cues = list(lib.track_cues(content_id))
            except Exception as exc:  # noqa: BLE001 - la grille reste éditable sans les cues
                log.info("Cues not read for %s: %s", content_id, exc)
                cues = []
            return {"grid": grid, "detail": detail, "cues": cues, "band": band}

        self.dispatcher.submit(work, ok, err or self._on_error, pool="db")

    def load_grid_wave(self, track: LibraryTrack, ok: Callback) -> None:
        """Forme d'onde 3 bandes fine de l'éditeur de grille, calculée depuis le fichier audio (≈ 1 à
        2 s la première fois, puis lue dans le cache des réglages). ok(None) si impossible : l'éditeur
        affiche alors la forme d'onde des fichiers d'analyse."""
        lib = self.library
        if lib is None:
            return

        def work() -> Any:
            from ...analysis.waveform import cached_band_wave
            from ...settings import settings_dir

            return cached_band_wave(lib.absolute_path(track), self.settings.ffmpeg_location or None,
                                    settings_dir() / "cache" / "grid")

        def failed(exc: BaseException) -> None:
            log.info("Grid waveform not computed: %s", exc)
            ok(None)

        self.dispatcher.submit(work, ok, failed, pool="match")


    def mark_grid_checked(self, content_id: int, ok: Optional[Callback] = None, quiet: bool = False) -> None:
        """1.4.2 (C204) : « Grille juste » : grille marquée vérifiée sans rien y changer (ni base ni export.pdb)."""
        lib = self.library
        if lib is None:
            return

        def done(_r: Any) -> None:
            if not quiet:                                # 1.5.0-rc.7 (C331) : à la chaîne, sans bulle
                self.message("ok", t("grid.checked_done"))
            self._emit("library")
            if ok:
                ok(None)

        self.dispatcher.submit(lambda: _mark_grid(lib, content_id), done, self._on_error, pool="db")

    def grid_checked(self, content_id: int) -> bool:
        lib = self.library
        if lib is None:
            return False
        from ...db import grid_marks

        try:
            return int(content_id) in grid_marks.load(lib.backup_dir)
        except Exception:  # noqa: BLE001
            log.debug("Handled error in grid_checked", exc_info=True)  # 1.4.3 (A3-4)
            return False

    def save_grid_and_cues(self, content_id: int, beats: Optional[Sequence[Any]], cues: Optional[Sequence[Any]],
                           ok: Optional[Callback] = None, err: Optional[Callback] = None) -> None:
        """1.3.0 (C22) : enregistre la grille et / ou les cues de la page « Grille et cues » (None = inchangé)."""
        def fail(exc: BaseException) -> None:
            self._on_error(exc)
            if err:
                err(exc)

        def work(lib: Any) -> Any:
            out = None
            if beats is not None:
                out = lib.save_beat_grid(content_id, beats)
                _mark_grid(lib, content_id)              # 1.4.2 (C113) : grille vérifiée à la main
            if cues is not None:
                out = lib.save_track_cues(content_id, cues)
            return out

        msg = t("msg.cues_saved") if beats is None else t("msg.grid_saved")
        self._write(work, ok, msg, fail)

    def _carry_cues(self, lib: Any, src_id: int, dst_id: int) -> Any:
        """1.3.0 (C13) : cues de `src_id` recalés sur `dst_id` (voir core.duplicates.carry_cues)."""
        from ...core.duplicates import carry_cues

        return carry_cues(lib, src_id, dst_id, lambda x: self._fingerprint(lib, x))

    # -------------------------------------------------------------- doublons, métadonnées
    @property
    def duplicate_ignores(self) -> Any:
        """1.3.0-rc.5 (C62) : mémoire des « pas un doublon »."""
        if getattr(self, "_dup_ignores", None) is None:
            from ...core.dup_ignore import DuplicateIgnores

            self._dup_ignores = DuplicateIgnores()
        return self._dup_ignores

    def find_duplicates(self, ok: Callable[[List[List[LibraryTrack]]], None],
                        progress: Optional[Callable[[int, int], None]] = None, full: bool = False,
                        err: Optional[Callable[[BaseException], None]] = None) -> None:
        """Groupes par le titre, tout de suite (1.3.0-rc.5, C63 : avant, l'empreinte audio de TOUS les sons
        était calculée avant d'afficher quoi que ce soit). Le son de chaque groupe est vérifié ensuite,
        groupe par groupe (`refine_duplicate_group`). Les sons déclarés « pas un doublon » ne sont plus
        regroupés, sauf pour une détection complète (`full`)."""
        lib = self.library
        if lib is None:
            ok([])
            return
        ignored = set() if full else self.duplicate_ignores.pairs()

        def work() -> List[List[LibraryTrack]]:
            from ...core.duplicates import find_duplicate_groups

            self.duplicate_matches = {}
            tracks = lib.list_tracks()
            if progress is not None:                           # 1.3.2 (C84) : nombre de sons comparés
                self.dispatcher.post(progress, 0, len(tracks))
            return find_duplicate_groups(tracks, ignored=ignored)

        def failed(exc: BaseException) -> None:
            self._on_error(exc)
            if err is not None:
                err(exc)

        self.dispatcher.submit(work, ok, failed, pool="match")

    def refine_duplicate_group(self, group: List[LibraryTrack], ok: Callable[[List[List[LibraryTrack]]], None]) -> None:
        """1.3.0 (B02) : le titre propose, le son décide, pour UN groupe : renvoie ses sous-groupes
        (souvent le groupe lui-même ; [] si aucun son n'est le même). Empreintes en cache disque."""
        lib = self.library
        if lib is None or not getattr(self.settings, "audio_duplicates", True):
            ok([group])
            return

        def work() -> List[List[LibraryTrack]]:
            from ...core.duplicates import refine_by_audio

            reasons: Dict[int, str] = {}
            groups, matches = refine_by_audio([group], lambda x: self._fingerprint(lib, x), reasons=reasons)
            if not isinstance(getattr(self, "duplicate_matches", None), dict):
                self.duplicate_matches = {}
            self.duplicate_matches.update(matches)
            if not isinstance(self.__dict__.get("duplicate_reasons"), dict):
                self.duplicate_reasons = {}
            self.duplicate_reasons.update(reasons)                # 1.3.2-rc.3 (B41) : pourquoi non comparé
            return groups

        self.dispatcher.submit(work, ok, lambda exc: (log.info("Audio check: %s", exc), ok([group])), pool="match")

    def _yield_to_playback(self) -> None:
        """1.3.2-rc.4 (B50) : pendant la lecture, le calcul des empreintes des Doublons (décodage + calcul,
        en Python) ralentit : une pause avant chaque son laisse l'affichage et le son passer en premier."""
        player = getattr(self, "player", None)
        if getattr(player, "state", None) == "playing":
            time.sleep(PLAYBACK_YIELD_S)

    def _fingerprint(self, lib: Any, track: LibraryTrack) -> Any:
        from ...analysis.fingerprint import file_fingerprint, fingerprint_cached
        from ...settings import settings_dir

        cache = settings_dir() / "cache" / "fp"
        try:
            path = lib.absolute_path(track)
            if not fingerprint_cached(path, cache):
                self._yield_to_playback()             # 1.3.2-rc.4 (B50) : seulement s'il faut la calculer
            return file_fingerprint(path, self.settings.ffmpeg_location or None, cache)
        except Exception as exc:  # noqa: BLE001 - illisible : le son reste dans son groupe, sans verdict
            # 1.3.0-rc.9 : les 5 premiers au journal, puis un compte tous les 100. Avant, une ligne par son
            # (sons Apple Music, clé absente) : des centaines de lignes qui noyaient la fin du journal envoyé.
            n = self.__dict__["_fp_failures"] = self.__dict__.get("_fp_failures", 0) + 1
            if n <= FP_FAILURES_LOGGED:
                log.info("No fingerprint for %s: %s", track.title, exc)
                if n == FP_FAILURES_LOGGED:
                    log.info("No fingerprint: further failures are only counted")
            elif n % 100 == 0:
                log.info("No fingerprint for %d sounds so far (latest: %s: %s)", n, track.title, exc)
            return None

    def load_group_cues(self, tracks: Sequence[LibraryTrack], ok: Callback) -> None:
        """1.3.0 (C13) : {content_id: [cues]} des versions d'un groupe de doublons ([] si non analysé)."""
        lib = self.library
        if lib is None:
            return

        def work() -> Dict[int, List[Any]]:
            out: Dict[int, List[Any]] = {}
            for x in tracks:
                try:
                    out[x.content_id] = list(lib.track_cues(x.content_id))
                except Exception:  # noqa: BLE001 - pas analysé
                    log.debug("Handled error in work", exc_info=True)  # 1.4.3 (A3-4)
                    out[x.content_id] = []
            return out

        self.dispatcher.submit(work, ok, lambda exc: ok({}), pool="db")

    def analysis_current_id(self) -> Optional[int]:
        """1.2.1 (C21) : son en cours d'analyse (le premier du lot pas encore traité), ou None."""
        q = self.analysis
        if not q.running:
            return None
        return next((i for i in list(q.batch) if i not in self.analysis_results), None)

    def track_playlists(self, content_ids: Sequence[int], ok: Callable[[Dict[int, List[str]]], None]) -> None:
        """1.2.1 (C11) : {son: [noms des playlists qui le contiennent]} (outil Doublons)."""
        lib = self.library
        if lib is None or not hasattr(lib, "playlists_of"):
            ok({})
            return
        names = {p.playlist_id: p.name for p in self.playlists}

        def work() -> Dict[int, List[str]]:
            found = lib.playlists_of(content_ids)
            return {cid: sorted({names.get(pid, "?") for pid in pids}, key=str.lower) for cid, pids in found.items()}

        self.dispatcher.submit(work, ok, lambda exc: log.info("Playlists of tracks: %s", exc), pool="db")


    # ------------------------------------------------------------ 1.3.2 (C82) : fusion différée, « Annuler »
    def schedule_duplicates_merge(self, keep_id: int, remove_ids: Sequence[int], title: Optional[str] = None,
                                  artist: Optional[str] = None, cues_from: Optional[int] = None,
                                  delay_s: float = 10.0, ok: Optional[Callback] = None,
                                  err: Optional[Callback] = None) -> int:
        """La fusion ne s'écrit qu'après `delay_s` secondes : jusque-là rien ne change sur la clé et
        `cancel_merge` l'annule. Fermeture, changement de clé, éjection : appliquée tout de suite."""
        from PySide6.QtCore import QTimer

        pending = self.__dict__.setdefault("pending_merges", {})
        self._merge_seq = getattr(self, "_merge_seq", 0) + 1
        token = self._merge_seq
        timer = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(lambda: self._run_pending_merge(token))
        pending[token] = {"timer": timer, "lib": self.library,
                          "args": (keep_id, list(remove_ids), title, artist, ok, err, cues_from)}
        timer.start(int(max(0.0, delay_s) * 1000))
        return token

    def cancel_merge(self, token: int) -> bool:
        job = self.__dict__.get("pending_merges", {}).pop(token, None)
        if job is None:
            return False
        job["timer"].stop()
        return True

    def _run_pending_merge(self, token: int) -> None:
        job = self.__dict__.get("pending_merges", {}).pop(token, None)
        if job is None:
            return
        job["timer"].stop()
        if job["lib"] is not self.library:                 # clé changée entre-temps : déjà appliquée ou perdue
            return
        self.resolve_duplicates(*job["args"][:4], ok=job["args"][4], err=job["args"][5], cues_from=job["args"][6])

    def flush_merges(self) -> int:
        """Applique tout de suite, dans ce fil, les fusions en attente (fermeture, changement de clé)."""
        pending = self.__dict__.get("pending_merges", {})
        n = 0
        for token in list(pending):
            job = pending.pop(token)
            job["timer"].stop()
            lib = job["lib"]
            if lib is None or lib is not self.library:
                log.warning("Pending duplicate merge dropped: the library changed")
                continue
            keep_id, remove_ids, title, artist, _ok, _err, cues_from = job["args"]
            try:
                self._merge_job(keep_id, remove_ids, title, artist, cues_from, {})(lib)
                n += 1
            except Exception as exc:  # noqa: BLE001 - on ferme quand même
                log.warning("Pending duplicate merge failed: %s", exc)
        if n:
            try:
                self.service.refresh_library()
            except Exception:  # noqa: BLE001
                log.debug("Ignored error in flush_merges", exc_info=True)  # 1.4.3 (A3-4)
        return n

    def _merge_job(self, keep_id: int, remove_ids: Sequence[int], title: Optional[str], artist: Optional[str],
                   cues_from: Optional[int], carried: Dict[str, int]) -> Callable[[Any], Any]:
        def run(lib: RekordboxUsbLibrary) -> Any:
            if cues_from is not None and int(cues_from) != int(keep_id):
                # 1.4.5 (B138) : cues écrits sur le son gardé AVANT de supprimer les doublons ; si l'écriture
                # échoue, rien n'est supprimé et les cues du doublon ne sont pas perdus.
                cues, lost = self._carry_cues(lib, int(cues_from), int(keep_id))
                lib.save_track_cues(keep_id, cues)
                carried.update(n=len(cues), lost=lost)
            with lib.batch():
                if title is not None or artist is not None:
                    lib.update_track_metadata(keep_id, title, artist)
                return lib.merge_duplicates(keep_id, remove_ids, delete_files=True)
        return run

    def resolve_duplicates(self, keep_id: int, remove_ids: Sequence[int], title: Optional[str] = None,
                           artist: Optional[str] = None, ok: Optional[Callback] = None,
                           err: Optional[Callback] = None, cues_from: Optional[int] = None) -> None:
        """Garde un son (titre/artiste éventuellement corrigés), supprime les autres de la clé."""
        carried: Dict[str, int] = {}
        run = self._merge_job(keep_id, remove_ids, title, artist, cues_from, carried)

        def done(result: Any) -> None:
            removed, failures = result
            text = plural("msg.duplicates_merged_one", "msg.duplicates_merged_many", removed)
            if carried:
                text += " " + (t("msg.cues_carried_lost", n=carried["n"], lost=carried["lost"]) if carried["lost"]
                               else t("msg.cues_carried", n=carried["n"]))
            self.message("warn" if failures or carried.get("lost") else "ok", text)
            if ok:
                ok(result)

        def fail(exc: BaseException) -> None:
            self._on_error(exc)
            if err:
                err(exc)

        self._write(run, done, err=fail)


def _mark_grid(lib: Any, content_id: int) -> None:
    """1.4.2 (C113) : note la grille comme vérifiée à la main (pastille de la colonne « Analyse »)."""
    from ...db import grid_marks

    try:
        grid_marks.mark(lib.backup_dir, content_id)
    except Exception as exc:  # noqa: BLE001 - jamais bloquant pour l'enregistrement de la grille
        log.info("Grid mark: %s", exc)

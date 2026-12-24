"""Diagnostic de bibliothèque (V1.1.0) : doublons + sons de mauvaise qualité / mauvaise source, et
remplacement par une version retéléchargée (YouTube Music, repli SoundCloud).

Remplacer = télécharger la nouvelle version (file des téléchargements habituelle), puis
`merge_duplicates(nouveau, anciens)` : le nouveau son prend la place des anciens dans toutes leurs
playlists, les anciens fichiers sont supprimés. Si l'ancien était analysé, le nouveau l'est aussi.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

from ...i18n import plural, t
from ...models import LOW_SCORE, Candidate, DownloadJob, LibraryTrack, SpotifyTrack, TrackResult

log = logging.getLogger(__name__)
# 1.4.2 (B103) : vrai = calcul à l'ouverture comme avant (suite de tests d'avant B103 ; ses propres tests le coupent)
ALWAYS_READY = False


@dataclass
class Diagnosis:
    duplicates: List[List[LibraryTrack]] = field(default_factory=list)
    issues: List[Any] = field(default_factory=list)          # core.quality.QualityIssue
    unmeasured: List[LibraryTrack] = field(default_factory=list)   # 1.4.0 (C46) : vraie qualité pas mesurée

    @property
    def total(self) -> int:
        return len(self.duplicates) + len(self.issues)


@dataclass
class MissingItem:
    """1.3.1 (C43) : son de la bibliothèque dont le fichier est introuvable."""

    track: LibraryTrack
    path: str                                      # chemin attendu (affiché)
    playlists: List[str] = field(default_factory=list)
    candidates: List[LibraryTrack] = field(default_factory=list)   # même son, fichier présent
    found: Optional[Path] = None                   # même son, fichier libre trouvé ailleurs (dossier déplacé)
    sure: bool = True                              # 1.5.1 (B169) : False : même nom, son pas vérifiable (pas coché d'office)
    offline: bool = False                          # disque du fichier non branché (bibliothèque du PC)
    volume: str = ""                               # 1.3.2-rc.2 (B40) : ce disque (« E: », « /Volumes/Clé »)
    versions: List[LibraryTrack] = field(default_factory=list)   # 1.4.1 (C173) : même son (titre, artiste, ± 3 s)


def volume_label(vol: Path) -> str:
    """« E: » plutôt que « E:\\ » ; sinon le nom du volume (« Clé »)."""
    text = str(vol)
    if len(text) >= 2 and text[1] == ":":
        return text[:2].upper()
    return vol.name or text


def volume_root(path: Path) -> Optional[Path]:
    """Disque d'un chemin absolu : « E:/ », « /Volumes/Clé », « /media/user/Clé » (None : inconnu)."""
    parts = path.parts
    if path.drive:
        return Path(path.anchor)
    if len(parts) > 2 and parts[1] == "Volumes":
        return Path(*parts[:3])
    if len(parts) > 4 and parts[1] == "run" and parts[2] == "media":
        return Path(*parts[:5])
    if len(parts) > 3 and parts[1] == "media":
        return Path(*parts[:4])
    if len(parts) > 2 and parts[1] == "mnt":
        return Path(*parts[:3])
    return None


def missing_reason(lib: Any, track: LibraryTrack) -> Optional[str]:
    """1.3.2-rc.3 (B49, C124) : None si le fichier du son existe ; sinon « E: » (disque absent) ou ""
    (fichier introuvable). Un chemin illisible est laissé à l'analyse (None)."""
    try:
        path = Path(lib.absolute_path(track))
        if path.is_file():
            return None
        vol = volume_root(path)
        return volume_label(vol) if vol is not None and not vol.exists() else ""
    except Exception:  # noqa: BLE001
        log.debug("Handled error in missing_reason", exc_info=True)  # 1.4.3 (A3-4)
        return None


def missing_map(lib: Any, tracks: Sequence[LibraryTrack]) -> Dict[int, str]:
    """{content_id: disque absent ou ""} des sons dont le fichier est introuvable. Un disque absent
    n'est testé qu'une fois (rapide même pour des milliers de sons)."""
    out: Dict[int, str] = {}
    absent: Dict[Path, bool] = {}
    for x in tracks:
        try:
            path = Path(lib.absolute_path(x))
        except Exception:  # noqa: BLE001
            log.debug("Ignored error in missing_map", exc_info=True)  # 1.4.3 (A3-4)
            continue
        vol = volume_root(path)
        if vol is not None:
            gone = absent.get(vol)
            if gone is None:
                gone = absent[vol] = not vol.exists()
            if gone:
                out[x.content_id] = volume_label(vol)
                continue
        try:
            if not path.is_file():
                out[x.content_id] = ""
        except OSError:
            out[x.content_id] = ""
    return out


def index_files(roots: Sequence[Path], names: set, limit: int = 200_000) -> dict:
    """{nom (casefold): [chemins]} des fichiers portant l'un des `names`, sous `roots` (parcours borné).
    1.5.1 (B169) : tous les fichiers du même nom, plus seulement le premier."""
    import os

    out: dict = {}
    seen = 0
    for root in roots:
        if not root.is_dir():
            continue
        for folder, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("PIONEER", "DJSync_Backups")]
            for f in files:
                seen += 1
                k = f.casefold()
                if k in names:
                    path = Path(folder) / f
                    if path not in out.setdefault(k, []):
                        out[k].append(path)
            if seen > limit:
                return out
    return out


class DiagnosticMixin:
    def diagnose(self, ok: Callable[[Diagnosis], None],
                 progress: Optional[Callable[[int, int], None]] = None, duplicates: bool = True) -> None:
        """Analyse toute la bibliothèque active (thread « tools ») : doublons, puis qualité/source.
        Un son déjà dans un groupe de doublons n'est pas répété dans les problèmes de qualité.
        1.3.1 (C41) : `duplicates=False` pour l'onglet « Mauvaise qualité » (les doublons ont leur
        onglet) ; les fichiers introuvables sont laissés à l'onglet « Fichiers introuvables »."""
        lib = self.library
        if lib is None:
            ok(Diagnosis())
            return

        ignored = self.duplicate_ignores.pairs()

        def work() -> Diagnosis:
            from ...core.duplicates import find_duplicate_groups
            from ...core.quality import find_issues

            tracks = lib.list_tracks()
            groups = find_duplicate_groups(tracks, ignored=ignored) if duplicates else []     # rc.5 (C62)
            in_groups = {x.content_id for g in groups for x in g}
            rest = [x for x in tracks if x.content_id not in in_groups]
            if not duplicates:
                rest = [x for x in rest if _exists(lib, x)]
            report = (lambda i, n: self.dispatcher.post(progress, i, n)) if progress else None
            issues = find_issues(rest, lib.absolute_path, progress=report, pause=self._diag_pause)
            unmeasured: List[LibraryTrack] = []
            if not duplicates:
                from ...analysis.spectrum import lookup

                unmeasured = [x for x in rest if lookup(Path(x.path).name, x.file_size) is None]
                self.diag_counts["quality"] = len(issues)
                self.dispatcher.post(self._emit, "diag_counts")
            return Diagnosis(groups, issues, unmeasured)

        self.dispatcher.submit(work, ok, lambda exc: (self._on_error(exc), ok(Diagnosis())), pool="tools")

    def _diag_pause(self, limit_s: float = 30.0) -> None:
        """1.4.3 (B103, option A) : le Diagnostic passe après la lecture (pause tant qu'un son est joué,
        30 s au plus d'affilée pour ne jamais rester bloqué)."""
        import time

        player = getattr(self, "player", None)
        waited = 0.0
        while getattr(player, "state", None) == "playing" and waited < limit_s:
            time.sleep(0.25)
            waited += 0.25

    def measure_quality(self, tracks: Optional[Sequence[LibraryTrack]], ok: Callable[[int], None],
                        progress: Optional[Callable[[int, int], None]] = None, force: bool = False) -> bool:
        """1.4.0 (C46) : mesure la vraie qualité (spectre) des sons donnés ; `ok(nombre de faux)`.

        1.4.0-rc.6 (C180) : `force` mesure de nouveau les sons déjà mesurés (« Recalculer la qualité supposée ») ;
        `tracks=None` : toute la bibliothèque (listée dans la tâche de fond). Seul le spectre est relu (pas
        d'analyse complète : grille, tonalité et forme d'onde ne bougent pas). Une seule mesure à la fois,
        arrêtable (`stop_quality`) ; renvoie False si une mesure tourne déjà."""
        import threading

        lib = self.library
        if lib is None:
            ok(0)
            return False
        if getattr(self, "_quality_stop", None) is not None:
            return False
        stop = self._quality_stop = threading.Event()
        paused = self._quality_pause = threading.Event()
        ffmpeg = self.settings.ffmpeg_location or None
        # 1.4.1 (C135) : inscrite au volet des tâches (C145) : pause, reprise, arrêt ; une mesure arrêtée reprend
        # où elle s'était arrêtée (les sons déjà mesurés sont dans le cache du spectre)
        registry = getattr(self, "tasks", None)
        task = None
        if registry is not None:
            task = registry.start("quality", "task.quality", icon="wave", open="quality",
                                  can_pause=True, pause=paused.set, resume=paused.clear,
                                  can_stop=True, stop=stop.set)

        def work() -> int:
            from ...analysis.spectrum import flush, measure_and_remember
            from ...core.quality import probe

            fakes = 0
            items = list(tracks) if tracks is not None else list(lib.list_tracks())
            try:
                for i, x in enumerate(items, start=1):
                    while paused.is_set() and not stop.is_set():
                        stop.wait(0.2)
                    if stop.is_set():
                        break
                    path = lib.absolute_path(x)
                    if path.exists():
                        measure_and_remember(path, ffmpeg, x.duration_seconds or 0.0, force=force, save=False)
                        from ...analysis.encoder import lookup as enc_lookup, read_and_remember

                        if force or enc_lookup(path.name, path.stat().st_size) is None:    # 1.4.3 (A04)
                            read_and_remember(path)
                        fakes += probe(path).fake
                    if i % 25 == 0:
                        flush()
                    if i % 5 == 0 or i == len(items):
                        if progress:
                            self.dispatcher.post(progress, i, len(items))
                        if task is not None:
                            task.progress(i, len(items))
            finally:
                flush()
            return fakes

        def finish(fakes: int) -> None:
            self._quality_stop = None
            if task is not None:
                task.finish()
            self._emit("quality_changed")
            ok(fakes)

        def failed(exc: BaseException) -> None:
            self._quality_stop = None
            if task is not None:
                task.fail(str(exc)[:120])
            self._on_error(exc)
            ok(0)

        self.dispatcher.submit(work, finish, failed, pool="quality")      # jamais devant les autres outils
        return True

    @property
    def quality_running(self) -> bool:
        return getattr(self, "_quality_stop", None) is not None

    def stop_quality(self) -> None:
        """1.4.0-rc.6 (C180) : arrête la mesure en cours (les sons déjà mesurés sont gardés)."""
        stop = getattr(self, "_quality_stop", None)
        if stop is not None:
            stop.set()

    # ------------------------------------------------- 1.3.1 (C41/C43) : onglets du Diagnostic
    @property
    def diag_counts(self) -> Dict[str, Optional[int]]:
        """Nombre de sons concernés par onglet (None : pas encore compté)."""
        if not hasattr(self, "_diag_counts"):
            self._diag_counts: Dict[str, Optional[int]] = {}
        lib = getattr(self, "library", None)                    # 1.4.2 (C182) : comptes d'une autre bibliothèque
        if getattr(self, "_diag_counts_lib", None) is not lib:
            self._diag_counts.clear()
            self._diag_counts_lib = lib
            if lib is not None:                                 # 1.4.2 (B103) : derniers chiffres retenus
                for tab, (n, _at) in self._diag_saved(lib).items():
                    self._diag_counts.setdefault(tab, n)
        return self._diag_counts

    # ------------------------------------------------- 1.4.2 (B103) : rien n'est calculé à l'ouverture
    def _diag_key(self, lib: Any = None) -> str:
        lib = lib if lib is not None else getattr(self, "library", None)
        if lib is None:
            return ""
        if getattr(lib, "is_local", False):
            return "local"
        drive = getattr(lib, "drive", None)
        return "usb:" + str(getattr(drive, "label", "") or "") + "|" + str(getattr(drive, "root", "") or "")

    def _diag_saved(self, lib: Any = None) -> Dict[str, Any]:
        store = getattr(self.settings, "diag_last", None) or {}
        out = {}
        for tab, v in (store.get(self._diag_key(lib)) or {}).items():
            try:
                out[tab] = (int(v[0]), str(v[1]))
            except (TypeError, ValueError, IndexError):
                continue
        return out

    def _diag_remember(self, counts: Dict[str, Optional[int]], lib: Any = None) -> None:
        from datetime import date

        key = self._diag_key(lib)
        if not key:
            return
        store = dict(getattr(self.settings, "diag_last", None) or {})
        mine = dict(store.get(key) or {})
        today = date.today().isoformat()
        for tab, n in counts.items():
            if n is not None:
                mine[tab] = [int(n), today]
        store[key] = mine
        if len(store) > 20:                                  # pas de liste sans fin de clés oubliées
            store = dict(list(store.items())[-20:])
        self.settings.diag_last = store
        self.save_settings_quiet()

    def diag_last(self, tab: str) -> Optional[Any]:
        """(nombre, date ISO) du dernier calcul de cet onglet pour la bibliothèque ouverte, ou None."""
        return self._diag_saved().get(tab)

    def diag_auto(self) -> bool:
        """Réglage « Analyser à l'ouverture du Diagnostic » (ALWAYS_READY : comportement d'avant, pour les tests)."""
        return ALWAYS_READY or bool(getattr(self.settings, "diag_auto", False))

    def diag_ready(self, tab: str) -> bool:
        """Vrai si l'onglet peut calculer tout de suite à l'ouverture : réglage « Analyser à l'ouverture »
        coché, ou déjà calculé pendant cette session sur cette bibliothèque."""
        if self.diag_auto():
            return True
        return (self._diag_key(), tab) in getattr(self, "_diag_run", set())

    def diag_mark_run(self, tab: str) -> None:
        self.__dict__.setdefault("_diag_run", set()).add((self._diag_key(), tab))

    def diag_quick_counts(self) -> None:
        """Compte rapide (sans lire le son) : introuvables, groupes de doublons, infos à uniformiser.
        La mauvaise qualité (lecture de chaque fichier) est comptée en ouvrant son onglet."""
        lib = self.library
        if lib is None:
            return

        def work() -> Dict[str, int]:
            from ...core.duplicates import find_duplicate_groups
            from ...core.uniformize import needs_review

            tracks = lib.list_tracks()
            return {"missing": sum(1 for x in tracks if not _exists(lib, x)),
                    "dup": len(find_duplicate_groups(tracks)),
                    "uniformize": sum(1 for x in tracks if needs_review(x))}

        def ok(counts: Dict[str, int]) -> None:
            if self.library is lib:
                self.diag_counts.update(counts)
                self._diag_remember(counts, lib)                # 1.4.2 (B103)
                self._emit("diag_counts")

        self.dispatcher.submit(work, ok, lambda _e: None, pool="tools")

    def set_diag_count(self, tab: str, n: Optional[int]) -> None:
        self.diag_counts[tab] = n
        if n is not None:
            self._diag_remember({tab: n})                       # 1.4.2 (B103)
        self._emit("diag_counts")

    def find_missing(self, ok: Callable[[List[MissingItem]], None]) -> None:
        """Sons dont le fichier est introuvable, avec leurs playlists, les versions identiques présentes
        dans la bibliothèque et un fichier du même nom trouvé ailleurs (dossier déplacé)."""
        lib = self.library
        if lib is None:
            ok([])
            return
        local = bool(getattr(lib, "is_local", False))

        def work() -> List[MissingItem]:
            from ...core.duplicates import find_duplicate_groups

            tracks = lib.list_tracks()
            present = {x.content_id: _exists(lib, x) for x in tracks}
            missing = [x for x in tracks if not present[x.content_id]]
            if not missing:
                return []
            same: Dict[int, List[LibraryTrack]] = {}
            for g in find_duplicate_groups(tracks):
                for x in g:
                    if not present[x.content_id]:
                        same[x.content_id] = [y for y in g if y.content_id != x.content_id and present[y.content_id]]
            names = {}
            try:
                names = {p.playlist_id: p.name for p in lib.list_playlists()}
                member = lib.playlists_of([x.content_id for x in missing])
            except Exception:  # noqa: BLE001 - la liste reste utile sans les playlists
                log.debug("Handled error in work", exc_info=True)  # 1.4.3 (A3-4)
                member = {}
            roots: List[Path] = [Path(lib.contents_root)]
            if not local:
                roots.append(Path(lib.drive.root))
            out: List[MissingItem] = []
            for x in missing:
                path = lib.absolute_path(x)
                vol = volume_root(path) if local else None
                out.append(MissingItem(x, str(path), [names[p] for p in member.get(x.content_id, []) if p in names],
                                       same.get(x.content_id, []), None, bool(vol is not None and not vol.exists()),
                                       volume_label(vol) if vol is not None and not vol.exists() else ""))
            from ...core.duplicates import existing_versions, version_key

            by_key: Dict[Any, List[LibraryTrack]] = {}          # C173 : versions présentes, par (titre, artiste)
            for y in tracks:
                if present[y.content_id]:
                    by_key.setdefault(version_key(y), []).append(y)
            for i in out:
                i.versions = existing_versions(i.track, by_key.get(version_key(i.track), []))
                # 1.4.1-rc.2 (B100) : les versions identiques trouvées par Doublons ont aussi leur carte
                seen = {v.content_id for v in i.versions}
                i.versions += [c for c in i.candidates if c.content_id not in seen]
            wanted = {Path(i.path).name.casefold() for i in out if not i.offline}
            found = index_files(list(dict.fromkeys(roots)), wanted) if wanted else {}
            if found:                                           # 1.5.1 (B169) : libre, et vraiment le même son
                from ...core.relink import match_files, owners_of

                free, used = match_files([(i.track, i.path) for i in out if not i.offline], found,
                                         owners_of([y for y in tracks if present[y.content_id]], lib.absolute_path))
                for i in out:
                    if i.track.content_id in free:
                        i.found, i.sure = free[i.track.content_id]
                    # le bon fichier sert déjà à un autre son : proposé comme version (« Fusionner avec celle-ci »)
                    seen = {v.content_id for v in i.versions}
                    i.versions += [y for y in used.get(i.track.content_id, []) if y.content_id not in seen]
            return out

        def done(items: List[MissingItem]) -> None:
            if self.library is lib:
                self.set_diag_count("missing", len(items))
            ok(items)

        self.dispatcher.submit(work, done, lambda exc: (self._on_error(exc), ok([])), pool="tools")

    def relink_missing(self, content_id: int, new_file: Path, ok: Optional[Callable[[Any], None]] = None,
                       err: Optional[Callable[[Any], None]] = None) -> None:
        self._write(lambda lib: lib.relink_track(content_id, new_file), ok, success=t("missing.relinked"), err=err)

    def remove_missing(self, content_ids: Sequence[int], ok: Optional[Callable[[Any], None]] = None,
                       err: Optional[Callable[[Any], None]] = None) -> None:
        """Retire les entrées (fichier déjà absent) ; playlists mises à jour."""
        ids = list(content_ids)
        self._write(lambda lib: lib.delete_tracks(ids, delete_files=False), ok,
                    success=plural("missing.removed", "missing.removed_many", len(ids)), err=err)

    def replace_missing(self, content_id: int, keep_id: int, ok: Optional[Callable[[Any], None]] = None,
                        err: Optional[Callable[[Any], None]] = None) -> None:
        """Remplace le son introuvable par une version présente : elle prend sa place dans ses playlists ;
        ses hot cues passent sur la version gardée si elle n'en a pas (même durée à 2 s près)."""
        def fn(lib: Any) -> Any:
            carried = 0
            try:
                src, dst = lib.get_track(content_id), lib.get_track(keep_id)
                if src.analysis_path and dst.analysis_path and not _hot_cue_count(lib, keep_id) \
                        and abs(int(src.duration_seconds or 0) - int(dst.duration_seconds or 0)) <= 2:
                    cues = list(lib.track_cues(content_id))
                    if cues:
                        lib.save_track_cues(keep_id, cues)
                        carried = len([c for c in cues if getattr(c, "is_hot", True)])
            except Exception as exc:  # noqa: BLE001 - le remplacement passe avant les cues
                log.info("Cues not carried from missing %s: %s", content_id, exc)
            lib.merge_duplicates(keep_id, [content_id], delete_files=False)
            return carried

        self._write(fn, ok, success=t("missing.replaced"), err=err)

    def track_quality(self, tracks: Sequence[LibraryTrack], ok: Callable[[dict], None]) -> None:
        """{content_id: AudioInfo} (format/débit des versions d'un groupe de doublons)."""
        lib = self.library
        if lib is None:
            ok({})
            return

        def work() -> dict:
            from ...core.quality import probe

            return {x.content_id: probe(lib.absolute_path(x)) for x in tracks}

        self.dispatcher.submit(work, ok, lambda _e: ok({}), pool="db")

    def find_alternatives(self, track: LibraryTrack, ok: Callable[[List[Candidate]], None]) -> None:
        """Versions propres à retélécharger : meilleurs « Titres » YouTube Music (audio officiel),
        puis vidéos propres, puis SoundCloud si YouTube Music ne trouve rien de fiable. Réseau."""
        service = self.service

        def work() -> List[Candidate]:
            from ...core.matcher import score_candidate
            from ...core.quality import acceptable_alternative, search_terms

            title, artist = search_terms(track)
            src = SpotifyTrack(title=title, artists=(artist,) if artist else (),
                               duration_seconds=track.duration_seconds)
            def fits(c: Candidate) -> bool:           # extrait SoundCloud de 30 s, version longue… : non
                d = c.track.duration_seconds
                return (c.score >= LOW_SCORE and acceptable_alternative(c.track.title) and d >= 60
                        and not (track.duration_seconds and abs(d - track.duration_seconds) > 45))

            found = [c for c in service.match_spotify(src, per_type=5) if fits(c)]
            found.sort(key=lambda c: (c.track.is_song, c.score), reverse=True)
            out = found[:3]
            if not any(c.track.is_song and c.score >= 75 for c in out):
                try:
                    for sc in soundcloud_search(f"{artist} {title}".strip()):
                        cand = Candidate(sc, round(score_candidate(src, sc), 1))
                        if fits(cand):
                            out.append(cand)
                except Exception as exc:  # noqa: BLE001 - SoundCloud est un bonus
                    log.info("SoundCloud search failed: %s", exc)
            return out[:4]

        def failed(exc: BaseException) -> None:
            from ..controller import is_offline_error

            self.message("error", t("error.offline") if is_offline_error(exc) else str(exc)[:200])
            ok([])

        self.dispatcher.submit(work, ok, failed, pool="net")

    def replace_with_download(self, track: TrackResult, old: Sequence[LibraryTrack]) -> Optional[DownloadJob]:
        """Télécharge `track` puis remplace les sons `old` (playlists, position) ; voir _finish_replace."""
        jobs = self.enqueue([track], [])
        if not jobs:
            return None
        job = jobs[0]
        job.replace_ids = [x.content_id for x in old]
        job.reanalyse = any(x.is_analysed for x in old)
        return job

    def _carry_to_replacement(self, job: DownloadJob, lib: Any) -> Any:
        """Hot cues de l'ancienne version (celle qui en a le plus) recalés sur le son téléchargé, qui est
        d'abord analysé. None si rien à reporter ou impossible (l'utilisateur est prévenu)."""
        counts = {cid: _hot_cue_count(lib, cid) for cid in job.replace_ids}
        src = max(counts, key=counts.get) if counts else None
        if src is None or not counts[src]:
            return None
        try:
            from ...core.duplicates import carry_cues

            if not lib.get_track(job.content_id).analysis_path:
                lib.analyze_tracks([job.content_id])
            old = lib.get_track(src)
            if not _exists(lib, old):
                # 1.3.1 (C43) : ancien fichier introuvable, rien à comparer : les cues passent tels quels
                # si la durée est la même (à 2 s près)
                new = lib.get_track(job.content_id)
                if abs(int(old.duration_seconds or 0) - int(new.duration_seconds or 0)) > 2:
                    raise ValueError("durations differ and the old file is missing")
                return list(lib.track_cues(src)), 0
            return carry_cues(lib, src, job.content_id, lambda x: self._fingerprint(lib, x))
        except Exception as exc:  # noqa: BLE001
            log.warning("Hot cues not carried over to %s: %s", job.content_id, exc)
            self.dispatcher.post(self.message, "warn", t("diag.cues_not_carried", title=job.track.title,
                                                         detail=str(exc)[:160]))
            return None

    def _finish_replace(self, job: DownloadJob, lib: Any) -> None:
        """Thread « dl », juste après l'ajout du nouveau son en base."""
        carried = self._carry_to_replacement(job, lib)          # 1.3.0 (C13) : avant de supprimer l'ancien
        try:
            removed, failures = lib.merge_duplicates(job.content_id, job.replace_ids, delete_files=True)
        except Exception as exc:  # noqa: BLE001 - le nouveau son est bien là : on prévient, sans échec
            log.warning("Replace %s failed: %s", job.replace_ids, exc)
            self.dispatcher.post(self.message, "warn", t("diag.replace_failed", title=job.track.title,
                                                         detail=str(exc)[:200]))
            return
        log.info("Replaced %s by %s (%d removed, %d files kept)", job.replace_ids, job.content_id, removed, failures)
        text = t("diag.replaced", title=job.track.title)
        if carried is not None:
            try:
                lib.save_track_cues(job.content_id, carried[0])
                text += " " + (t("msg.cues_carried_lost", n=len(carried[0]), lost=carried[1]) if carried[1]
                               else t("msg.cues_carried", n=len(carried[0])))
            except Exception as exc:  # noqa: BLE001
                log.warning("Hot cues not written on %s: %s", job.content_id, exc)
        self.dispatcher.post(self.message, "ok", text)
        if carried is not None:
            return                                                # déjà analysé pour recevoir les cues
        if job.reanalyse:
            self.dispatcher.post(lambda: self.library is lib and self.analyze([job.content_id]))


def _hot_cue_count(lib: Any, cid: int) -> int:
    try:
        return sum(1 for c in lib.track_cues(cid) if c.slot)
    except Exception:  # noqa: BLE001 - pas analysé
        log.debug("Handled error in _hot_cue_count", exc_info=True)  # 1.4.3 (A3-4)
        return 0


def soundcloud_search(query: str, limit: int = 3) -> List[TrackResult]:
    """Recherche SoundCloud via yt-dlp (« scsearch »), sans télécharger."""
    import yt_dlp

    from ...core.engine import ydl_options
    from ...core.urlimport import entry_to_track
    from ...models import UrlKind

    opts = ydl_options(quiet=True, no_warnings=True, skip_download=True, extract_flat="in_playlist")
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"scsearch{limit}:{query}", download=False) or {}
    out = []
    for e in info.get("entries") or []:
        tr = entry_to_track(e or {}, UrlKind.SOUNDCLOUD) if e else None
        if tr:
            out.append(tr)
    return out


def _exists(lib: Any, track: LibraryTrack) -> bool:
    try:
        return lib.absolute_path(track).is_file()
    except (OSError, ValueError):
        return False

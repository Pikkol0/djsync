"""Métadonnées, doublons, statistiques de playlists et grille de temps (V0.2.0).

Toutes les modifications passent par `_write()` (sauvegarde + transaction) puis sont répercutées
dans export.pdb par le miroir (même id de piste : les playlists des platines restent valides).
"""
from __future__ import annotations

from .common import *  # noqa: F401,F403 (imports et utilitaires partagés)


ANLZ_BACKUPS_KEEP = 200          # grilles d'origine conservées (les plus récentes) ; 1.4.3 (A6-11) : 30 → 200


def anlz_keep() -> int:
    """1.4.4 (C235) : selon le niveau de sauvegarde (Légères 30, Normales 200, Complètes 1000)."""
    from ..backup_levels import limit

    return limit("anlz")


def prune_folders(folder: Path, keep: int) -> None:
    """Ne garde que les `keep` sous-dossiers les plus récents (noms horodatés)."""
    import shutil

    olds = sorted(p for p in folder.iterdir() if p.is_dir())[:-keep or None]
    for old in olds:
        shutil.rmtree(old, ignore_errors=True)


# ------------------------------------------- 1.4.1 (C131, D20) : analyse d'origine de Rekordbox
REKORDBOX_ORIGINALS = "anlz-rekordbox"      # dossier à part, jamais purgé, un seul original par son
NATIVE_PARTS = ("grid", "key", "waves")
ANLZ_SUFFIXES = (".DAT", ".EXT", ".2EX")


def anlz_set(dat: Path) -> Dict[str, Path]:
    """{".DAT": chemin, ".EXT": …, ".2EX": …} des fichiers d'analyse présents."""
    out = {s: dat.with_suffix(s) for s in ANLZ_SUFFIXES}
    return {s: f for s, f in out.items() if f.is_file()}


def keep_rekordbox_original(folder: Path, files: Dict[str, bytes], info: Dict[str, Any]) -> None:
    """Copie l'analyse d'origine (le PREMIER état seulement : un dossier complet n'est jamais
    réécrit). `info.json`, écrit en dernier, marque une copie complète. OSError si la copie échoue."""
    import json

    marker = folder / "info.json"
    if marker.is_file():
        return
    folder.mkdir(parents=True, exist_ok=True)
    for suffix, data in files.items():
        target = folder / f"ANLZ{suffix}"
        target.write_bytes(data)
        if target.read_bytes() != data:
            raise OSError(f"copy of {target.name} does not match")
    marker.write_text(json.dumps(info), encoding="utf-8")


def read_rekordbox_original(folder: Path) -> Tuple[Dict[str, bytes], Dict[str, Any]]:
    """(fichiers d'origine par suffixe, infos). LibraryError s'il n'y a pas de copie complète."""
    import json

    try:
        info = json.loads((folder / "info.json").read_text(encoding="utf-8"))
        files = {s: (folder / f"ANLZ{s}").read_bytes() for s in ANLZ_SUFFIXES if (folder / f"ANLZ{s}").is_file()}
    except (OSError, ValueError) as exc:
        raise LibraryError("No Rekordbox analysis kept for this track.") from exc
    if ".DAT" not in files:
        raise LibraryError("No Rekordbox analysis kept for this track.")
    return files, info


def restored_files(current: Dict[str, Path], stored: Dict[str, bytes], dat: Path) -> Tuple[Dict[Path, bytes], Dict[Path, bytes]]:
    """(à écrire, état actuel pour le retour arrière) : fichiers d'origine, avec les cues actuels."""
    from ...analysis.anlz import with_cues_of

    originals: Dict[Path, bytes] = {}
    new: Dict[Path, bytes] = {}
    try:
        for suffix, data in stored.items():
            target = current.get(suffix) or dat.with_suffix(suffix)
            if target.is_file():
                originals[target] = target.read_bytes()
                data = with_cues_of(data, originals[target])
            if originals.get(target) != data:
                new[target] = data
    except (OSError, ValueError) as exc:
        raise LibraryError(f"Unreadable analysis file: {exc}") from exc
    return new, originals


def write_or_roll_back(new: Dict[Path, bytes], originals: Dict[Path, bytes], commit: Callable[[], None]) -> None:
    """Écrit les fichiers puis `commit()` (la base) ; au moindre échec, les fichiers d'origine sont remis."""
    from ...analysis.anlz import _write_atomic

    try:
        for f, data in new.items():
            _write_atomic(f, data)
        commit()
    except BaseException:
        for f in new:
            try:
                if f in originals:
                    _write_atomic(f, originals[f])
                else:
                    f.unlink(missing_ok=True)
            except OSError:
                log.error("Could not restore %s", f)
        raise


@dataclass(frozen=True)
class PlaylistStats:
    """Nombre de sons, durée totale et date du dernier ajout (« modifiée le ») d'une playlist."""

    track_count: int
    total_seconds: int
    last_added: str            # AAAA-MM-JJ ('' si inconnue)


@dataclass
class BeatGrid:
    """Grille de temps d'un son (balise PQTZ de son .DAT)."""

    content_id: int
    beats: List[Tuple[int, int, int]]      # (n° dans la mesure 1-4, tempo x100, position ms)
    duration_ms: int
    dat_path: Path
    native: bool                           # son analysé par Rekordbox (exporté depuis le PC)

    @property
    def bpm(self) -> float:
        return self.beats[0][1] / 100.0 if self.beats else 0.0

    @property
    def is_constant(self) -> bool:
        return len({b[1] for b in self.beats}) <= 1


class MetadataMixin:
    # ------------------------------------------------------------------ statistiques
    def playlist_stats(self) -> Dict[int, PlaylistStats]:
        """{playlist_id: PlaylistStats} en une requête ; clé 0 = toute la bibliothèque."""
        out: Dict[int, PlaylistStats] = {}
        for pid, n, total, last in self._read(
                "SELECT pc.playlist_id, COUNT(*), COALESCE(SUM(c.length),0), COALESCE(MAX(c.dateAdded),'') "
                "FROM playlist_content pc JOIN content c ON c.content_id = pc.content_id GROUP BY pc.playlist_id"):
            out[pid] = PlaylistStats(int(n), int(total), (last or "")[:10])
        n, total, last = self._read("SELECT COUNT(*), COALESCE(SUM(length),0), COALESCE(MAX(dateAdded),'') FROM content")[0]
        out[0] = PlaylistStats(int(n), int(total), (last or "")[:10])
        return out

    # ------------------------------------------------------------------ métadonnées
    def complete_metadata(self, content_id: int, meta: Dict[str, Any], album: Optional[str] = None) -> bool:
        """V0.5.0 : complète les champs VIDES (album, année, date, genre, label, n° de piste, ISRC) ;
        rien de ce qui est déjà renseigné n'est remplacé. True si quelque chose a changé."""
        if self.read_only:
            raise ReadOnlyError("Library opened read-only.")
        with self._write() as conn:
            row = conn.execute(
                "SELECT releaseYear, releaseDate, trackNo, isrc, genre_id, label_id, album_id, artist_id_artist, "
                "COALESCE(informationUpdateCount,0) FROM content WHERE content_id = ?", (content_id,)).fetchone()
            if row is None:
                raise TrackNotFoundError(f"Track not found (id {content_id}).")
            year, date, track_no, isrc, genre_id, label_id, album_id, artist_id, count = row
            wanted = {k: v for k, v in meta.items() if v}
            for key, current in (("year", year), ("release_date", date), ("track_no", track_no), ("isrc", isrc),
                                 ("genre", genre_id), ("label", label_id)):
                if current:
                    wanted.pop(key, None)
            cols = self._meta_columns(conn, wanted)
            album = (album or "").strip()
            if album and not album_id:
                cols["album_id"] = self._get_or_create(
                    conn, "album", "album_id", album,
                    extra_match="AND (artist_id IS ? OR artist_id IS NULL)", extra_params=(artist_id,),
                    insert_sql="INSERT INTO album (name, artist_id, image_id, isComplation, nameForSearch) "
                               "VALUES (?, ?, NULL, 0, ?)",
                    insert_params=(album, artist_id, album))
            if not cols:
                return False
            cols["informationUpdateCount"] = _int(count) + 1
            conn.execute(f"UPDATE content SET {', '.join(f'{k} = ?' for k in cols)} WHERE content_id = ?",
                         (*cols.values(), content_id))
        return True

    def set_energy_comments(self, energies: Dict[int, int]) -> int:
        """1.4.4 (C108) : « E7 » devant le commentaire (djComment) de chaque son {id: énergie} ; le reste du
        commentaire est gardé, un ancien préfixe remplacé. export.pdb suit (réconciliation habituelle)."""
        if self.read_only:
            raise ReadOnlyError("Library opened read-only.")
        from ...analysis.energy import with_prefix

        n = 0
        with self._write() as conn:
            for cid, value in energies.items():
                row = conn.execute("SELECT path, djComment, COALESCE(informationUpdateCount,0) FROM content "
                                   "WHERE content_id = ?", (int(cid),)).fetchone()
                if row is None:
                    continue
                new = with_prefix(row[1] or "", int(value))
                if new == (row[1] or ""):
                    continue
                conn.execute("UPDATE content SET djComment = ?, informationUpdateCount = ? WHERE content_id = ?",
                             (new, _int(row[2]) + 1, int(cid)))
                if row[0]:
                    self._pdb_mark(TRACK_FIELDS, row[0])
                n += 1
        return n

    def update_track_metadata(self, content_id: int, title: Optional[str] = None,
                              artist: Optional[str] = None) -> LibraryTrack:
        """Change le titre et/ou l'artiste d'un son (base + export.pdb). Le fichier n'est pas renommé."""
        if self.read_only:
            raise ReadOnlyError("Library opened read-only.")
        title = title.strip() if title is not None else None
        artist = artist.strip() if artist is not None else None
        if title is not None and not title:
            raise LibraryError("The title cannot be empty.")
        with self._write() as conn:
            row = conn.execute("SELECT path, COALESCE(informationUpdateCount,0) FROM content WHERE content_id = ?",
                               (content_id,)).fetchone()
            if row is None:
                raise TrackNotFoundError(f"Track not found (id {content_id}).")
            cols: Dict[str, Any] = {}
            if title is not None:
                cols.update(title=title, titleForSearch=title)
            if artist is not None:
                cols["artist_id_artist"] = self._get_or_create(
                    conn, "artist", "artist_id", artist,
                    insert_sql="INSERT INTO artist (name, nameForSearch) VALUES (?, ?)",
                    insert_params=(artist, artist)) if artist else None
            if cols:
                cols["informationUpdateCount"] = _int(row[1]) + 1
                conn.execute(f"UPDATE content SET {', '.join(f'{k} = ?' for k in cols)} WHERE content_id = ?",
                             (*cols.values(), content_id))
                path = row[0]
                if path:
                    self._pdb_mark(TRACK_FIELDS, path)
        return self.get_track(content_id)

    # ------------------------------------------------------- 1.2.2 : infos complètes
    def track_details(self, content_id: int) -> Dict[str, Any]:
        """{album, year, genre, label, artwork_path} d'un son (éditeur d'infos, Uniformiser)."""
        has_genre = self._has_table("genre")
        has_label = self._has_table("label")
        rows = self._read(
            "SELECT COALESCE(al.name,''), COALESCE(c.releaseYear,0), "
            + ("COALESCE(g.name,'')" if has_genre else "''") + ", "
            + ("COALESCE(lb.name,'')" if has_label else "''") + ", COALESCE(im.path,'') FROM content c "
            "LEFT JOIN album al ON al.album_id = c.album_id LEFT JOIN image im ON im.image_id = c.image_id "
            + ("LEFT JOIN genre g ON g.genre_id = c.genre_id " if has_genre else "")
            + ("LEFT JOIN label lb ON lb.label_id = c.label_id " if has_label else "")
            + "WHERE c.content_id = ?", (content_id,))
        if not rows:
            raise TrackNotFoundError(f"Track not found (id {content_id}).")
        album, year, genre, label, art = rows[0]
        return {"album": album, "year": int(year or 0), "genre": genre, "label": label, "artwork_path": art or None}

    def track_genres(self) -> Dict[int, str]:
        """{son: genre} des sons qui en ont un (playlists par genre)."""
        if not self._has_table("genre"):
            return {}
        return {int(cid): name for cid, name in self._read(
            "SELECT c.content_id, g.name FROM content c JOIN genre g ON g.genre_id = c.genre_id "
            "WHERE g.name IS NOT NULL AND g.name <> ''")}

    def _has_table(self, table: str) -> bool:
        cols = {r[1] for r in self._read(f'PRAGMA table_info("{table}")')}
        return {f"{table}_id", "name"} <= cols

    def edit_track_metadata(self, content_id: int, title: Optional[str] = None, artist: Optional[str] = None,
                            album: Optional[str] = None, year: Optional[int] = None, genre: Optional[str] = None,
                            artwork: Any = KEEP) -> LibraryTrack:
        """1.2.2 : modifie les infos d'un son (None = inchangé ; "" ou 0 = effacé). `artwork` : KEEP,
        None (retirer la pochette) ou les octets d'une image. Titre / artiste vont aussi dans
        export.pdb ; genre aussi (1.3.1, C38) ; album, année et pochette dans exportLibrary.db seulement. Le fichier
        audio n'est ni modifié ni renommé."""
        if self.read_only:
            raise ReadOnlyError("Library opened read-only.")
        with self.batch():
            if title is not None or artist is not None:
                self.update_track_metadata(content_id, title, artist)
            if album is None and year is None and genre is None and artwork is KEEP:
                return self.get_track(content_id)
            jpegs = None
            if artwork is not KEEP and artwork is not None:
                jpegs = _art.make_jpegs(artwork)
                if not jpegs:
                    raise LibraryError("Unreadable image.")
            written: List[Path] = []
            try:
                with self._write() as conn:
                    row = conn.execute("SELECT artist_id_artist, COALESCE(informationUpdateCount,0) FROM content "
                                       "WHERE content_id = ?", (content_id,)).fetchone()
                    if row is None:
                        raise TrackNotFoundError(f"Track not found (id {content_id}).")
                    artist_id, count = row
                    cols: Dict[str, Any] = {}
                    if album is not None:
                        name = album.strip()
                        cols["album_id"] = self._get_or_create(
                            conn, "album", "album_id", name,
                            extra_match="AND (artist_id IS ? OR artist_id IS NULL)", extra_params=(artist_id,),
                            insert_sql="INSERT INTO album (name, artist_id, image_id, isComplation, nameForSearch) "
                                       "VALUES (?, ?, NULL, 0, ?)",
                            insert_params=(name, artist_id, name)) if name else None
                    if year is not None:
                        cols["releaseYear"] = int(year) if year else None
                    if genre is not None:
                        if genre.strip():
                            cols.update(self._meta_columns(conn, {"genre": genre.strip()}))
                        elif self._has_table("genre"):
                            cols["genre_id"] = None
                    if artwork is None:
                        cols["image_id"] = None
                    elif jpegs:
                        number = _art.next_number(self.drive.root, self._known_artwork_paths(conn))
                        written = _art.write(self.drive.root, number, jpegs)
                        cols["image_id"] = conn.execute("INSERT INTO image (path) VALUES (?)",
                                                        (_art.rel_path(number),)).lastrowid
                    if cols:
                        cols["informationUpdateCount"] = _int(count) + 1
                        conn.execute(f"UPDATE content SET {', '.join(f'{k} = ?' for k in cols)} WHERE content_id = ?",
                                     (*cols.values(), content_id))
                    if "genre_id" in cols or "label_id" in cols:    # 1.3.1 (C38) : genre recopié dans export.pdb
                        path = conn.execute("SELECT path FROM content WHERE content_id = ?", (content_id,)).fetchone()
                        if path and path[0]:
                            self._pdb_mark(TRACK_FIELDS, path[0])
            except BaseException:
                self._discard(written)
                raise
        return self.get_track(content_id)

    def set_track_extras(self, content_id: int, rating: Optional[int] = None, color: Optional[int] = None,
                         label: Optional[str] = None, comment: Optional[str] = None) -> LibraryTrack:
        """1.4.5 (B137) : note (0..5), couleur (1..8, 0 = aucune), label et commentaire d'un son (None =
        inchangé). Label aussi dans export.pdb (comme le genre, C38) ; note et couleur ne vont pas dans
        export.pdb (comme pour tout son ajouté par DJSync)."""
        if self.read_only:
            raise ReadOnlyError("Library opened read-only.")
        with self._write() as conn:
            row = conn.execute("SELECT path, COALESCE(informationUpdateCount,0) FROM content WHERE content_id = ?",
                               (content_id,)).fetchone()
            if row is None:
                raise TrackNotFoundError(f"Track not found (id {content_id}).")
            have = {r[1] for r in conn.execute('PRAGMA table_info("content")')}
            cols: Dict[str, Any] = {}
            if rating is not None and "rating" in have:
                cols["rating"] = max(0, min(5, int(rating)))
            if color is not None and "color_id" in have:
                cols["color_id"] = int(color) if 0 < int(color) <= 8 else 0     # 0 (pas NULL) : aucune
            if comment is not None and "djComment" in have:
                cols["djComment"] = comment
            if label is not None and "label_id" in have:
                if label.strip():
                    cols.update(self._meta_columns(conn, {"label": label.strip()}))
                elif self._has_table("label"):
                    cols["label_id"] = None
            if cols:
                cols["informationUpdateCount"] = _int(row[1]) + 1
                conn.execute(f"UPDATE content SET {', '.join(f'{k} = ?' for k in cols)} WHERE content_id = ?",
                             (*cols.values(), content_id))
                if "label_id" in cols and row[0]:
                    self._pdb_mark(TRACK_FIELDS, row[0])
        return self.get_track(content_id)

    def playlists_of(self, content_ids: Sequence[int]) -> Dict[int, List[int]]:
        """1.2.1 (C11) : {son: [playlists qui le contiennent]}, pour l'outil Doublons."""
        ids = [int(i) for i in content_ids]
        if not ids:
            return {}
        q = ",".join("?" * len(ids))
        out: Dict[int, List[int]] = {i: [] for i in ids}
        for cid, pid in self._read(f"SELECT DISTINCT content_id, playlist_id FROM playlist_content WHERE content_id IN ({q})", ids):
            out.setdefault(int(cid), []).append(int(pid))
        return out

    def track_extras(self, content_ids: Sequence[int]) -> Dict[int, Dict[str, Any]]:
        """1.4.2 (C113) : My Tags (noms, dans l'ordre de Rekordbox) et dernière lecture (date du plus récent
        historique qui contient le son), sans nouvelle analyse. Tables absentes (ancienne clé) : rien."""
        ids = [int(i) for i in content_ids]
        out: Dict[int, Dict[str, Any]] = {i: {"mytags": [], "last_played": ""} for i in ids}
        for k in range(0, len(ids), 800):
            part = ids[k:k + 800]
            q = ",".join("?" * len(part))
            try:
                rows = self._read(f"SELECT mc.content_id, m.name FROM myTag_content mc JOIN myTag m "
                                  f"ON m.myTag_id = mc.myTag_id WHERE mc.content_id IN ({q}) "
                                  f"ORDER BY m.sequenceNo, m.myTag_id", part)
            except Exception:  # noqa: BLE001 - table absente
                log.debug("Handled error in track_extras", exc_info=True)  # 1.4.3 (A3-4)
                rows = []
            for cid, name in rows:
                if name and name not in out.setdefault(int(cid), {"mytags": [], "last_played": ""})["mytags"]:
                    out[int(cid)]["mytags"].append(str(name))
            try:
                rows = self._read(f"SELECT hc.content_id, h.name FROM history_content hc JOIN history h "
                                  f"ON h.history_id = hc.history_id WHERE hc.content_id IN ({q})", part)
            except Exception:  # noqa: BLE001
                log.debug("Handled error in track_extras", exc_info=True)  # 1.4.3 (A3-4)
                rows = []
            for cid, name in rows:
                day = history_date(name)
                d = out.setdefault(int(cid), {"mytags": [], "last_played": ""})
                if day and day > d["last_played"]:
                    d["last_played"] = day
        return out

    def merge_duplicates(self, keep_id: int, remove_ids: Sequence[int], delete_files: bool = True) -> Tuple[int, int]:
        """Garde `keep_id` et supprime `remove_ids` : dans chaque playlist, le son gardé PREND LA
        PLACE du doublon (même position ; s'il y était déjà, le doublon est simplement retiré).
        Renvoie (sons supprimés, fichiers non effacés)."""
        remove = [c for c in dict.fromkeys(remove_ids) if c != keep_id]
        if not remove:
            return 0, 0
        with self.batch():
            with self._write() as conn:
                if conn.execute("SELECT 1 FROM content WHERE content_id = ?", (keep_id,)).fetchone() is None:
                    raise TrackNotFoundError(f"Track not found (id {keep_id}).")
                q = ",".join("?" * len(remove))
                affected = [r[0] for r in conn.execute(
                    f"SELECT DISTINCT playlist_id FROM playlist_content WHERE content_id IN ({q})", remove)]
                for pid in affected:
                    order = [r[0] for r in conn.execute(
                        "SELECT content_id FROM playlist_content WHERE playlist_id = ? ORDER BY sequenceNo, rowid",
                        (pid,))]
                    new: List[int] = []
                    for cid in order:
                        cid = keep_id if cid in remove else cid
                        if cid not in new:
                            new.append(cid)
                    conn.execute("DELETE FROM playlist_content WHERE playlist_id = ?", (pid,))
                    conn.executemany(
                        "INSERT INTO playlist_content (playlist_id, content_id, sequenceNo) VALUES (?, ?, ?)",
                        [(pid, cid, i) for i, cid in enumerate(new, start=1)])
                    self._stage_order(conn, pid)
            return self.delete_tracks(remove, delete_files=delete_files)

    # ---------------------------------------------------------------- 1.3.0 (C22) : hot cues
    def track_cues(self, content_id: int) -> List[Any]:
        """Hot cues, boucles et mémoires du son (fichiers d'analyse, comme Rekordbox)."""
        from ...analysis.cues import read_cues

        dat = self.beat_grid(content_id).dat_path
        ext = dat.with_suffix(".EXT")
        try:
            return read_cues(dat.read_bytes(), ext.read_bytes() if ext.is_file() else None)
        except (OSError, ValueError) as exc:
            raise LibraryError(f"Unreadable analysis file: {exc}") from exc

    def save_track_cues(self, content_id: int, cues: Sequence[Any]) -> LibraryTrack:
        """Écrit les cues dans le .DAT / .EXT (Rekordbox ne les met pas dans exportLibrary.db) ;
        fichiers d'origine copiés dans DJSync_Backups/anlz/ avant écriture."""
        from ...analysis.cues import save_to_files

        if self.read_only:
            raise ReadOnlyError("Library opened read-only.")
        dat = self.beat_grid(content_id).dat_path
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = self.backup_dir / "anlz" / f"{stamp}-{content_id}-cues"
        backup.mkdir(parents=True, exist_ok=True)
        prune_folders(backup.parent, anlz_keep())
        try:
            save_to_files(dat, cues, backup)
        except ValueError as exc:
            raise LibraryError(str(exc)) from exc
        return self.get_track(content_id)

    # ---------------------------------------------------------------- grille de temps
    def analysis_files(self, track: LibraryTrack) -> Tuple[Optional[Path], Optional[Path]]:
        """(.DAT, .EXT) existants du son (None si absents)."""
        if not track.analysis_path:
            return None, None
        dat = self.absolute_path(track.analysis_path)
        ext = dat.with_suffix(".EXT")
        return (dat if dat.is_file() else None), (ext if ext.is_file() else None)

    def beat_grid(self, content_id: int) -> BeatGrid:
        from ..analysis_flow import read_grid

        rows = self._read("SELECT analysisDataFilePath, COALESCE(length,0), masterDbId FROM content WHERE content_id = ?",
                          (content_id,))
        return read_grid(content_id, rows[0][:2] if rows else None, self.absolute_path,
                         lambda: rows[0][2] is not None)

    def save_beat_grid(self, content_id: int, beats: Sequence[Tuple[int, int, int]]) -> LibraryTrack:
        """Enregistre une grille corrigée : .DAT réécrit (PQTZ), grille étendue PQT2 retirée des
        .EXT/.2EX, BPM mis à jour dans la base et export.pdb. Les fichiers d'origine sont copiés dans
        DJSync_Backups/anlz/<date>/ avant toute écriture. 1.4.3 (A3-7) : fichiers communs avec master.db."""
        from ..analysis_flow import check_beats, prepare_grid

        if self.read_only:
            raise ReadOnlyError("Library opened read-only.")
        check_beats(beats)
        change = prepare_grid(self.beat_grid(content_id), beats, self.backup_dir, content_id)
        try:
            change.write()
            with self._write() as conn:
                row = conn.execute("SELECT path, COALESCE(analysisDataUpdateCount,0) FROM content WHERE content_id = ?",
                                   (content_id,)).fetchone()
                conn.execute("UPDATE content SET bpmx100 = ?, analysisDataUpdateCount = ? WHERE content_id = ?",
                             (change.bpmx100, _int(row[1]) + 1, content_id))
                if row[0]:
                    self._pdb_mark(TRACK_FIELDS, row[0])
        except BaseException:
            change.restore()                            # retour à l'état d'origine
            raise
        return self.get_track(content_id)

    # ----------------------------------------- 1.4.1 (C131, D20) : sons analysés par Rekordbox
    def native_ids(self, content_ids: Sequence[int]) -> set:
        """Parmi ces sons, ceux dont l'analyse vient de Rekordbox (masterDbId renseigné)."""
        ids = [int(i) for i in content_ids]
        out: set = set()
        for k in range(0, len(ids), 500):
            part = ids[k:k + 500]
            out.update(int(r[0]) for r in self._read(
                "SELECT content_id FROM content WHERE masterDbId IS NOT NULL AND analysisDataFilePath IS NOT NULL "
                f"AND content_id IN ({','.join('?' * len(part))})", part))
        return out

    def _rekordbox_original_dir(self, content_id: int) -> Path:
        rows = self._read("SELECT masterDbId FROM content WHERE content_id = ?", (content_id,))
        if not rows:
            raise TrackNotFoundError(f"Track not found (id {content_id}).")
        return self.backup_dir / REKORDBOX_ORIGINALS / f"{content_id}-{rows[0][0]}"

    def has_rekordbox_original(self, content_id: int) -> bool:
        """Une analyse d'origine est gardée pour ce son (« Rétablir l'analyse de Rekordbox »)."""
        try:
            return (self._rekordbox_original_dir(content_id) / "info.json").is_file()
        except LibraryError:
            return False

    def rekordbox_originals(self) -> set:
        """Sons dont l'analyse d'origine de Rekordbox est gardée (menu « Rétablir… »)."""
        folder = self.backup_dir / REKORDBOX_ORIGINALS
        out: set = set()
        try:
            for d in folder.iterdir():
                head = d.name.split("-", 1)[0]
                if head.isdigit() and (d / "info.json").is_file():
                    out.add(int(head))
        except OSError:
            log.debug("Ignored error in rekordbox_originals", exc_info=True)  # 1.4.3 (A3-4)
        return {c for c in out if self.has_rekordbox_original(c)}

    def restore_rekordbox_analysis(self, content_id: int) -> LibraryTrack:
        """Remet l'analyse d'origine de Rekordbox (grille, phrases, formes d'onde, BPM, tonalité). Les
        cues actuels sont gardés ; la copie d'origine reste en place."""
        if self.read_only:
            raise ReadOnlyError("Library opened read-only.")
        stored, info = read_rekordbox_original(self._rekordbox_original_dir(content_id))
        rows = self._read("SELECT analysisDataFilePath FROM content WHERE content_id = ?", (content_id,))
        if not rows or not rows[0][0]:
            raise LibraryError("This track is not analysed yet: run the analysis first.")
        dat = self.absolute_path(rows[0][0])
        new, originals = restored_files(anlz_set(dat), stored, dat)

        def commit() -> None:
            with self._write() as conn:
                row = conn.execute("SELECT path FROM content WHERE content_id = ?", (content_id,)).fetchone()
                cols: Dict[str, Any] = {"bpmx100": int(info.get("bpmx100") or 0)}
                key_id = info.get("key_id")
                if key_id is None or (self._has_key and conn.execute(
                        "SELECT 1 FROM key WHERE key_id = ?", (key_id,)).fetchone()):
                    cols["key_id"] = key_id
                conn.execute(f"UPDATE content SET {', '.join(f'{k} = ?' for k in cols)}, "
                             "analysisDataUpdateCount = COALESCE(analysisDataUpdateCount,0) + 1 WHERE content_id = ?",
                             (*cols.values(), content_id))
                if row and row[0]:
                    self._pdb_mark(TRACK_FIELDS, row[0])

        write_or_roll_back(new, originals, commit)
        return self.get_track(content_id)

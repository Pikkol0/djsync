"""Ajout de sons (V1.1-A4) : date au format natif, pochette, analyse BPM/tonalité/ANLZ."""
from __future__ import annotations

from .common import *  # noqa: F401,F403 (imports et utilitaires partagés)
from ..pdb.rows import DEFAULT_BITMASK as CONTENT_LINK
from .metadata import NATIVE_PARTS, REKORDBOX_ORIGINALS, anlz_set, keep_rekordbox_original, write_or_roll_back

DEFAULT_ANALYSED_BITS = 41        # 1.5.1 (B173) : valeur de Rekordbox 6 et 7 (206 sons natifs), aussi en 0x56 d'export.pdb


class IngestMixin:
    # ------------------------------------------------- analyse, pochette, date (V1.1-A4)
    def _probe_date_style(self, conn: Any) -> None:
        """Modèle de date : un son NATIF (exporté par Rekordbox : masterDbId renseigné, ce que DJSync ne
        fait jamais) ; à défaut n'importe quel son déjà présent ; sinon format complet OneLibrary."""
        if self._date_probed:
            return
        self._date_probed = True
        for where in ("masterDbId IS NOT NULL AND", ""):
            row = conn.execute(
                f"SELECT dateAdded FROM content WHERE {where} dateAdded IS NOT NULL AND dateAdded != '' "
                "ORDER BY content_id DESC LIMIT 1").fetchone()
            if row:
                self._date_sample = str(row[0])
                return

    def now_date(self, conn: Any = None) -> str:
        """« Maintenant » au format des dates d'ajout de CETTE clé."""
        self._probe_date_style(conn if conn is not None else self._db())
        return format_date_like(self._date_sample)

    @staticmethod
    def _native_analysed_bits(conn: Any) -> Optional[int]:
        """Valeur la plus courante de analysedBits chez les sons analysés par Rekordbox (NULL s'il n'y
        en a pas) : on s'aligne sur les sons natifs plutôt que d'inventer une valeur."""
        rows = [r[0] for r in conn.execute(
            "SELECT analysedBits FROM content WHERE masterDbId IS NOT NULL AND analysisDataFilePath IS NOT NULL "
            "AND analysedBits IS NOT NULL LIMIT 500")]
        return Counter(rows).most_common(1)[0][0] if rows else None

    def _analysed_columns(self, conn: Any) -> Dict[str, Any]:
        """1.5.1 (B173) : ce que Rekordbox lit pour dire « analysé par la version actuelle » (sinon : « analysés par
        une ancienne version », d'après rbxport). analysedBits des sons natifs, 41 s'il n'y en a pas ; contentLink
        comme dans export.pdb."""
        cols: Dict[str, Any] = {"analysedBits": self._native_analysed_bits(conn) or DEFAULT_ANALYSED_BITS}
        if "contentLink" in self._content_cols:
            cols["contentLink"] = CONTENT_LINK
        return cols

    def _prepare_extras(self, file_path: Path, db_path: str, audio: Dict[str, int],
                        analysis: bool = True, cover: bool = True, explicit: bool = False,
                        previous: Optional[str] = None) -> _Extras:
        """Analyse (BPM, grille, tonalité, ANLZ) + pochette, HORS transaction (plusieurs secondes).
        Ne lève jamais : un échec est noté dans `problems` et le son est ajouté sans ce détail."""
        ex = _Extras()
        if (self.analyze or explicit) and analysis:      # explicit : menu Analyse (V0.2.0)
            try:
                from ...analysis import analyze_file, write_anlz   # import tardif : numpy

                ex.analysis = analyze_file(file_path, self.ffmpeg_location)
                if not self.read_only:
                    ex.anlz_path = write_anlz(self.drive.root, db_path, ex.analysis, audio["fileType"],
                                              audio["samplingRate"] or 44100, auto_cue=self.auto_cue,
                                              previous=previous)
                    if self.auto_cue:
                        ex.cue_ms = ex.analysis.first_downbeat_ms
                    folder = self.drive.root / ex.anlz_path.lstrip("/")
                    ex.written += [folder, folder.with_suffix(".EXT"), folder.with_suffix(".2EX")]
                    if getattr(self, "write_tags", False):      # 1.4.3 (S05) : BPM et tonalité dans le fichier
                        from ...core.file_tags import after_analysis

                        ex.file_size = after_analysis(file_path, ex.analysis)
                log.info("Analyse %s : %.2f BPM, %s (%s), %.1f s", file_path.name, ex.analysis.bpm,
                         ex.analysis.key.name, ex.analysis.key.camelot, ex.analysis.seconds)
            except Exception as exc:  # noqa: BLE001 - FFmpeg absent, fichier exotique… : son ajouté quand même
                from ...analysis.anlz import CuesUnreadable

                if isinstance(exc, CuesUnreadable):     # 1.4.1 (B96) : rien de réécrit, ni fichiers ni base
                    ex.analysis = None
                log.warning("Analysis failed (%s): %s", file_path.name, exc)
                ex.problems.append(f"analysis: {exc}")
        if self.artwork and cover and self._has_image:
            try:
                from ...audio.covers import extract_embedded_cover

                data = extract_embedded_cover(file_path)
                ex.jpegs = _art.make_jpegs(data) if data else None
            except Exception as exc:  # noqa: BLE001
                log.warning("Unreadable artwork (%s): %s", file_path.name, exc)
                ex.problems.append(f"artwork: {exc}")
        return ex

    @staticmethod
    def _key_style(name: str) -> str:
        return "camelot" if _CAMELOT_NAME.match(name.strip()) else "musical"

    def _key_id_for(self, conn: Any, musical: str) -> Optional[int]:
        """Ligne de la table `key` pour une tonalité détectée (« Am »). Notation : celle demandée, ou en
        « auto » celle déjà majoritaire sur la clé (1.3.0-rc.2 : musicale si la table est vide, comme
        Rekordbox ; Camelot jusqu'à la rc.1, B13) ; une ligne équivalente
        existante dans cette notation est toujours réutilisée (« Am » ≡ « 8A »)."""
        if not self._has_key:
            return None
        code = to_camelot(musical)
        if not code:
            return None
        rows = conn.execute("SELECT key_id, name FROM key WHERE name IS NOT NULL").fetchall()
        style = self.key_notation
        if style not in ("camelot", "musical"):
            styles = Counter(self._key_style(n) for _k, n in rows if to_camelot(n))
            style = styles.most_common(1)[0][0] if styles else "musical"
        for kid, name in rows:
            if to_camelot(name) == code and self._key_style(name) == style:
                return kid
        wanted = code if style == "camelot" else musical
        for kid, name in rows:                       # même nom, casse différente (colonne UNIQUE)
            if name.strip().casefold() == wanted.casefold():
                return kid
        return conn.execute("INSERT INTO key (name) VALUES (?)", (wanted,)).lastrowid

    def _known_artwork_paths(self, conn: Any) -> List[str]:
        paths = [r[0] for r in conn.execute("SELECT path FROM image WHERE path IS NOT NULL")]
        if self._pdb_enabled():
            try:
                paths += self._pdb_store().load().artwork_paths()
            except PdbError:
                log.debug("Ignored error in _known_artwork_paths", exc_info=True)  # 1.4.3 (A3-4)
        return paths

    def _store_artwork(self, conn: Any, ex: _Extras, album_id: Optional[int]) -> Optional[int]:
        """Écrit la pochette et sa ligne `image` ; réutilise celle de l'album si elle existe déjà."""
        if not ex.jpegs or not self._has_image:
            return None
        if album_id:
            row = conn.execute(
                "SELECT c.image_id, im.path FROM content c JOIN image im ON im.image_id = c.image_id "
                "WHERE c.album_id = ? AND c.image_id IS NOT NULL LIMIT 1", (album_id,)).fetchone()
            if row and row[1] and self.absolute_path(row[1]).is_file():
                return row[0]
        number = _art.next_number(self.drive.root, self._known_artwork_paths(conn))
        ex.written += _art.write(self.drive.root, number, ex.jpegs)
        return conn.execute("INSERT INTO image (path) VALUES (?)", (_art.rel_path(number),)).lastrowid

    def _extra_columns(self, conn: Any, ex: _Extras, album_id: Optional[int]) -> Dict[str, Any]:
        cols: Dict[str, Any] = {}
        if ex.analysis is not None:
            if ex.analysis.bpm > 0:
                cols["bpmx100"] = ex.analysis.bpmx100
            if ex.analysis.key.name:
                kid = self._key_id_for(conn, ex.analysis.key.name)
                if kid is not None:
                    cols["key_id"] = kid
        if ex.anlz_path:
            cols["analysisDataFilePath"] = ex.anlz_path
            cols.update(self._analysed_columns(conn))
        if ex.file_size:                          # 1.4.3 (S05) : tags écrits dans le fichier
            cols["fileSize"] = ex.file_size
        image_id = self._store_artwork(conn, ex, album_id)
        if image_id is not None:
            cols["image_id"] = image_id
        return cols

    @staticmethod
    def _discard(paths: Sequence[Path]) -> None:
        for p in paths:
            try:
                p.unlink(missing_ok=True)
            except OSError:
                log.debug("Ignored error in _discard", exc_info=True)  # 1.4.3 (A3-4)

    @staticmethod
    def _meta_columns(conn: Any, meta: Dict[str, Any]) -> Dict[str, Any]:
        """Colonnes de `content` pour l'année, la date de sortie, le n° de piste, l'ISRC, le genre et le
        label (tables `genre` / `label` remplies seulement si elles existent dans cette base)."""
        cols: Dict[str, Any] = {}
        if meta.get("year"):
            cols["releaseYear"] = int(meta["year"])
        if meta.get("release_date"):
            cols["releaseDate"] = str(meta["release_date"])
        if meta.get("track_no"):
            cols["trackNo"] = int(meta["track_no"])
        if meta.get("isrc"):
            cols["isrc"] = str(meta["isrc"])
        for key, table in (("genre", "genre"), ("label", "label")):
            name = (meta.get(key) or "").strip()
            if not name:
                continue
            info = {r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')}
            if not {f"{table}_id", "name"} <= info:
                continue
            row = conn.execute(f'SELECT {table}_id FROM "{table}" WHERE name = ? COLLATE NOCASE LIMIT 1',
                               (name,)).fetchone()
            if row:
                cols[f"{table}_id"] = row[0]
            elif "nameForSearch" in info:
                cols[f"{table}_id"] = conn.execute(f'INSERT INTO "{table}" (name, nameForSearch) VALUES (?, ?)',
                                                   (name, name)).lastrowid
            else:
                cols[f"{table}_id"] = conn.execute(f'INSERT INTO "{table}" (name) VALUES (?)', (name,)).lastrowid
        return cols

    # ------------------------------------------------------------- ajout / analyse
    def add_track(
        self,
        file_path: Path,
        title: str,
        artist: str,
        album: Optional[str] = None,
        source_url: Optional[str] = None,
        playlist_ids: Sequence[int] = (),
        meta: Optional[Dict[str, Any]] = None,
        analyze: Optional[bool] = None,
    ) -> LibraryTrack:
        """Insère le son (titre, artiste, chemin, date d'ajout) et l'ajoute aux playlists.

        V1.1-A4 : le son est analysé avant insertion (BPM, grille, tonalité, formes d'onde ANLZ) et sa
        pochette intégrée est copiée dans PIONEER/Artwork : il est prêt pour les platines sans passer
        par Rekordbox. `last_problems` liste ce qui n'a pas pu être fait (le son est ajouté quand même).
        Idempotent : si le fichier est déjà référencé, on réutilise l'entrée (complétée si elle n'était
        pas analysée) et on l'ajoute simplement aux playlists demandées.

        V0.3.0 : `meta` = métadonnées complémentaires facultatives (year, release_date, genre, label,
        track_no, isrc), écrites dans les colonnes / tables de Rekordbox quand elles existent.
        """
        file_path = Path(file_path)
        if not file_path.is_file():
            raise LibraryError(f"File not found: {file_path}")
        try:
            rel = file_path.resolve().relative_to(self.drive.root.resolve())
        except ValueError as exc:
            raise LibraryError(f"The file must be on the drive ({self.drive.root}).") from exc
        db_path = "/" + rel.as_posix()

        title = (title or "").strip() or file_path.stem
        artist = (artist or "").strip()
        album = (album or "").strip() or None
        vid = extract_video_id(source_url or "")
        comment = (f"https://www.youtube.com/watch?v={vid}" if vid
                   else (source_url or "").split("?")[0].split("#")[0])
        audio = self._probe_audio(file_path)
        if self.read_only:
            raise ReadOnlyError("Library opened read-only.")

        with self._lock:
            existing = self._db().execute(
                "SELECT content_id, analysisDataFilePath, image_id FROM content WHERE path = ? COLLATE NOCASE",
                (db_path,)).fetchone()
        # son déjà présent ET déjà analysé (Rekordbox ou DJSync) : on ne réanalyse rien
        # 1.4.3 (A3-3) : `analyze` passé par l'appelant (transfert) au lieu de changer l'attribut partagé
        use = self.analyze if analyze is None else bool(analyze)
        ex = self._prepare_extras(file_path, db_path, audio,
                                  analysis=(existing is None or not existing[1]) and use,
                                  cover=existing is None or existing[2] is None, explicit=use)
        self.last_problems = list(ex.problems)

        try:
            with self._write() as conn:
                for pid in playlist_ids:
                    self._require_playlist(conn, pid, editable=True)

                row = conn.execute(
                    "SELECT content_id, album_id, image_id FROM content WHERE path = ? COLLATE NOCASE",
                    (db_path,)).fetchone()
                if row:
                    content_id = row[0]
                    extra = self._extra_columns(conn, ex, row[1]) if (ex.analysis or ex.jpegs) else {}
                    if row[2] is not None:
                        extra.pop("image_id", None)
                    if extra:
                        conn.execute(
                            f"UPDATE content SET {', '.join(f'{k} = ?' for k in extra)} WHERE content_id = ?",
                            (*extra.values(), content_id))
                else:
                    artist_id = None
                    if artist:
                        artist_id = self._get_or_create(
                            conn, "artist", "artist_id", artist,
                            insert_sql="INSERT INTO artist (name, nameForSearch) VALUES (?, ?)",
                            insert_params=(artist, artist))
                    album_id = None
                    if album:
                        album_id = self._get_or_create(
                            conn, "album", "album_id", album,
                            extra_match="AND (artist_id IS ? OR artist_id IS NULL)", extra_params=(artist_id,),
                            insert_sql="INSERT INTO album (name, artist_id, image_id, isComplation, nameForSearch) "
                                       "VALUES (?, ?, NULL, 0, ?)",
                            insert_params=(album, artist_id, album))
                    added = self.now_date(conn)
                    cols: Dict[str, Any] = {
                        "title": title, "titleForSearch": title, "subtitle": "", "bpmx100": 0,
                        "length": audio["length"], "trackNo": 0, "discNo": 0, "artist_id_artist": artist_id,
                        "artist_id_lyricist": 0, "album_id": album_id, "color_id": 0, "djComment": comment, "rating": 0,
                        "releaseYear": 0, "releaseDate": "", "dateCreated": added, "dateAdded": added,
                        "path": db_path, "fileName": file_path.name, "fileSize": file_path.stat().st_size,
                        "fileType": audio["fileType"], "bitrate": audio["bitrate"],
                        "bitDepth": audio["bitDepth"], "samplingRate": audio["samplingRate"],
                        "isrc": "", "djPlayCount": 0, "isHotCueAutoLoadOn": 1, "isKuvoDeliverStatusOn": 1,
                        "kuvoDeliveryComment": "", "hasModified": 0, "cueUpdateCount": 0,
                        "analysisDataUpdateCount": 0, "informationUpdateCount": 0,
                        # NULL volontaires : masterDbId, masterContentId, contentLink (son absent de la base
                        # PC) et clés étrangères optionnelles (remixer, genre, label). Sans analyse/pochette,
                        # key_id, image_id, analysisDataFilePath, analysedBits restent NULL comme avant.
                        # color_id / artist_id_lyricist = 0 : convention des sons natifs (voir en-tête).
                    }
                    cols.update(self._extra_columns(conn, ex, album_id))
                    cols.update(self._meta_columns(conn, meta or {}))
                    content_id = conn.execute(
                        f"INSERT INTO content ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                        tuple(cols.values())).lastrowid
                    conn.execute("UPDATE property SET numberOfContents = (SELECT COUNT(*) FROM content)")

                # 1.3.0 : pas de mémoire cue dans la table `cue` (Rekordbox la laisse vide, cues dans les ANLZ) ;
                # 1.4.3 (A3-2) : l'ancienne fonction, devenue inaccessible, est retirée
                for pid in playlist_ids:
                    self._append(conn, pid, [content_id])
                paths = self._stage_tracks(conn, [content_id])
                for pid in playlist_ids:
                    pl_path = self._pl_path(conn, pid)
                    self._stage(lambda db, p=pl_path, t=paths: db.playlist_add(p, t))
        except BaseException:
            self._discard(ex.written)            # rien en base : pas de fichiers orphelins
            raise
        return self.get_track(content_id)


    def _analysis_job(self, content_id: int, force: bool = False) -> Optional[Tuple[int, _Extras, Any]]:
        """Phase longue (HORS verrou) : analyse + pochette. None si rien à faire."""
        row = self._read("SELECT path, analysisDataFilePath, image_id, masterDbId, album_id, fileType, samplingRate "
                         "FROM content WHERE content_id = ?", (content_id,))
        if not row:
            raise TrackNotFoundError(f"Track not found (id {content_id}).")
        db_path, anlz, image_id, master, album_id, ftype, rate = row[0]
        if master is not None:            # 1.4.1 (C131, D20) : son de Rekordbox, greffe de ce qui est demandé
            self.last_problems = []
            parts = tuple(p for p in getattr(self, "native_parts", ()) if p in NATIVE_PARTS) if force else ()
            if not parts or not anlz:
                return None
            return content_id, self._native_job(content_id, db_path, anlz, master, parts), album_id
        if anlz and not force:
            self.last_problems = []
            return None
        file_path = self.absolute_path(db_path)
        if not file_path.is_file():
            raise LibraryError(f"File not found: {file_path}")
        ex = self._prepare_extras(file_path, db_path, {"fileType": int(ftype or 0), "samplingRate": int(rate or 44100)},
                                  analysis=force or not anlz, cover=image_id is None, explicit=True,
                                  previous=anlz or None)
        if anlz and ex.anlz_path and ex.anlz_path.casefold() != anlz.casefold():
            ex.replaced = anlz          # 1.3.0-rc.6 : ancien emplacement, effacé une fois la base à jour
        self.last_problems = list(ex.problems)
        if ex.analysis is None and not ex.jpegs:
            if force and anlz and ex.problems:       # 1.4.1 (B96) : réanalyse refusée, l'erreur est dite
                raise LibraryError(ex.problems[0])
            return None
        return content_id, ex, album_id

    def _native_job(self, content_id: int, db_path: str, anlz: str, master: Any, parts: Tuple[str, ...]) -> _Extras:
        """1.4.1 (C131, D20) : réanalyse d'un son de Rekordbox. Les fichiers d'analyse ne sont pas
        reconstruits : la grille et / ou les formes d'onde y sont greffées, les cues n'y bougent pas.
        Fichier illisible ou copie de l'original impossible : LibraryError, rien n'est écrit."""
        from ...analysis import analyze_file
        from ...analysis.anlz import graft

        file_path = self.absolute_path(db_path)
        if not file_path.is_file():
            raise LibraryError(f"File not found: {file_path}")
        dat = self.absolute_path(anlz)
        paths = anlz_set(dat)
        try:
            files = {s: f.read_bytes() for s, f in paths.items()}
            graft(files)                                  # contrôle : tout se relit, cues compris
        except (OSError, ValueError) as exc:
            raise LibraryError(f"Unreadable analysis file, track not re-analysed: {exc}") from exc
        row = self._read("SELECT COALESCE(bpmx100,0), key_id FROM content WHERE content_id = ?", (content_id,))[0]
        try:
            keep_rekordbox_original(self.backup_dir / REKORDBOX_ORIGINALS / f"{content_id}-{master}", files,
                                    {"path": db_path, "bpmx100": int(row[0] or 0), "key_id": row[1],
                                     "kept": datetime.now().isoformat(timespec="seconds")})
        except OSError as exc:
            raise LibraryError(f"Rekordbox's analysis could not be kept, track not re-analysed: {exc}") from exc
        try:
            analysis = analyze_file(file_path, self.ffmpeg_location)
            new = graft(files, beats=analysis.pqtz_beats() if "grid" in parts else None,
                        wf=analysis.waveforms if "waves" in parts else None)
        except LibraryError:
            raise
        except Exception as exc:  # noqa: BLE001 - décodage, grille vide… : rien n'est écrit
            raise LibraryError(f"analysis: {exc}") from exc
        ex = _Extras(analysis=analysis, native_parts=parts)
        ex.graft = {paths[s]: data for s, data in new.items()}
        ex.originals = {paths[s]: files[s] for s in new}
        log.info("Re-analysis of a Rekordbox track %s (%s): %.2f BPM, %s", file_path.name, ", ".join(parts),
                 analysis.bpm, analysis.key.name)
        return ex

    def _apply_native(self, content_id: int, ex: _Extras) -> None:
        """Greffe écrite avec la base (retour arrière des fichiers si la base refuse). masterDbId, cues
        et chemin de l'analyse ne changent pas."""
        def commit() -> None:
            with self._write() as conn:
                cols: Dict[str, Any] = {}
                if "grid" in ex.native_parts and ex.analysis.bpm > 0:
                    cols["bpmx100"] = ex.analysis.bpmx100
                if "key" in ex.native_parts and ex.analysis.key.name:
                    kid = self._key_id_for(conn, ex.analysis.key.name)
                    if kid is not None:
                        cols["key_id"] = kid
                if not cols and not ex.graft:
                    return
                sets = [f"{k} = ?" for k in cols] + ["analysisDataUpdateCount = COALESCE(analysisDataUpdateCount,0) + 1"]
                conn.execute(f"UPDATE content SET {', '.join(sets)} WHERE content_id = ?", (*cols.values(), content_id))
                path = conn.execute("SELECT path FROM content WHERE content_id = ?", (content_id,)).fetchone()
                if path and path[0]:
                    self._pdb_mark(TRACK_FIELDS, path[0])

        write_or_roll_back(ex.graft or {}, ex.originals, commit)

    def _apply_analysis(self, job: Tuple[int, _Extras, Any]) -> None:
        """Phase courte (transaction) : colonnes de la base + miroir export.pdb."""
        content_id, ex, album_id = job
        if ex.graft is not None:                     # 1.4.1 (C131) : son de Rekordbox
            self._apply_native(content_id, ex)
            return
        try:
            with self._write() as conn:
                extra = self._extra_columns(conn, ex, album_id)
                if getattr(self, "energy_comment", False) and ex.analysis is not None:     # 1.4.4 (C108)
                    comment = _energy_comment(conn.execute("SELECT path, djComment, fileSize FROM content "
                                                           "WHERE content_id = ?", (content_id,)).fetchone(),
                                              ex.analysis)
                    if comment is not None:
                        extra["djComment"] = comment
                if ex.anlz_path:
                    extra["analysisDataUpdateCount"] = (conn.execute(
                        "SELECT COALESCE(analysisDataUpdateCount,0) FROM content WHERE content_id = ?",
                        (content_id,)).fetchone()[0] or 0) + 1
                if extra:
                    conn.execute(f"UPDATE content SET {', '.join(f'{k} = ?' for k in extra)} WHERE content_id = ?",
                                 (*extra.values(), content_id))
                # 1.3.0 : pas de mémoire cue dans la table `cue` (cues dans les ANLZ) ; 1.4.3 (A3-2)
                self._stage_tracks(conn, [content_id])
                if ex.replaced:                  # B27 : nouvel emplacement de l'analyse, ligne réécrite
                    path = conn.execute("SELECT path FROM content WHERE content_id = ?", (content_id,)).fetchone()
                    if path and path[0]:
                        self._pdb_mark(TRACK_REBUILT, path[0])
        except BaseException:
            self._discard([p for p in ex.written if "Artwork" in p.as_posix()])
            raise
        if ex.replaced:
            row = self._read("SELECT path FROM content WHERE content_id = ?", (content_id,))
            if row and row[0][0]:
                self._retire_analysis(ex.replaced, row[0][0])

    def import_analysis(self, content_id: int, files: Dict[str, bytes], bpm: float = 0.0,
                        key: Optional[str] = None) -> LibraryTrack:
        """V0.5.0 (copie entre bibliothèques) : reprend une analyse existante (Rekordbox ou DJSync)
        au lieu de recalculer — grille corrigée à la main comprise. `files` = {".DAT": …, ".EXT": …}.
        1.4.3 (A3-7) : écriture des fichiers commune avec master.db."""
        from ...analysis.anlz import choose_anlz_base
        from ..analysis_flow import write_imported

        row = self._read("SELECT path, analysisDataFilePath FROM content WHERE content_id = ?", (content_id,))
        if not row:
            raise TrackNotFoundError(f"Track not found (id {content_id}).")
        db_path, anlz = row[0]
        if anlz or ".DAT" not in files:
            return self.get_track(content_id)
        base = choose_anlz_base(self.drive.root, db_path)        # 1.3.0-rc.6 : comme Rekordbox
        stem = self.drive.root / base.lstrip("/")
        written = write_imported(files, lambda ext: stem.with_name(stem.name + ext), db_path)
        try:
            with self._write() as conn:
                cols: Dict[str, Any] = {"analysisDataFilePath": f"{base}.DAT", **self._analysed_columns(conn)}
                if bpm > 0:
                    cols["bpmx100"] = int(round(bpm * 100))
                kid = self._key_id_for(conn, key) if key else None
                if kid is not None:
                    cols["key_id"] = kid
                conn.execute(f"UPDATE content SET {', '.join(f'{k} = ?' for k in cols)}, "
                             "analysisDataUpdateCount = COALESCE(analysisDataUpdateCount,0) + 1 WHERE content_id = ?",
                             (*cols.values(), content_id))
                self._stage_tracks(conn, [content_id])
        except BaseException:
            self._discard(written)
            raise
        return self.get_track(content_id)

    def analyze_track(self, content_id: int, force: bool = False) -> LibraryTrack:
        """Analyse (ou réanalyse avec force=True) un son déjà présent : BPM, tonalité, ANLZ, pochette.

        Sans `force`, un son déjà analysé (par Rekordbox ou DJSync) n'est pas modifié. Avec `force`,
        un son de DJSync est réanalysé en entier ; un son de Rekordbox (masterDbId renseigné) seulement
        pour les parties de `native_parts` (1.4.1, D20 : vide = laissé tel quel), greffées dans ses fichiers.
        Toujours exécutée, même si l'analyse à l'ajout est désactivée (demande explicite)."""
        job = self._analysis_job(content_id, force)
        if job is not None:
            self._apply_analysis(job)
        return self.get_track(content_id)

    def analyze_tracks(self, content_ids: Sequence[int], force: bool = False,
                       on_progress: Optional[Callable[[int, int, Optional[LibraryTrack], str], None]] = None,
                       should_stop: Optional[Callable[[], bool]] = None, chunk: int = 8) -> Tuple[int, int, int]:
        """Menu Analyse (V0.2.0) : analyse une liste de sons. Le calcul se fait hors verrou (la
        bibliothèque reste utilisable) ; les écritures sont regroupées par lots de `chunk` sons (une
        sauvegarde et une réécriture d'export.pdb par lot). Renvoie (analysés, ignorés, échecs).
        on_progress(i, total, son, problème) ; should_stop() -> True : arrêt propre après le son en cours.
        1.4.3 (A3-7) : déroulé commun avec master.db (db/analysis_flow.py)."""
        from ..analysis_flow import PENDING, PENDING_FAILED, SKIP, Step, run_analysis

        def step(cid: int) -> Step:
            job = self._analysis_job(cid, force)
            if job is None:
                return Step(SKIP)
            problem = "; ".join(job[1].problems)
            return Step(PENDING_FAILED if job[1].analysis is None else PENDING, problem, job)

        def flush(jobs: List[Tuple[int, _Extras, Any]]) -> List[bool]:
            out: List[bool] = []
            with self.batch():
                for job in jobs:
                    try:
                        self._apply_analysis(job)
                        out.append(True)
                    except LibraryError as exc:
                        log.warning("Analysis not saved (id %s): %s", job[0], exc)
                        out.append(False)
            return out

        def path_of(cid: int) -> Optional[Path]:
            """1.4.3 (A1-6) : fichier que `step` analysera (None : son ignoré)."""
            row = self._read("SELECT path, analysisDataFilePath, masterDbId FROM content WHERE content_id = ?", (cid,))
            if not row:
                return None
            db_path, anlz, master = row[0]
            if master is not None:
                parts = tuple(p for p in getattr(self, "native_parts", ()) if p in NATIVE_PARTS) if force else ()
                if not parts or not anlz:
                    return None
            elif anlz and not force:
                return None
            return self.absolute_path(db_path)

        return run_analysis(content_ids, step, self.get_track, flush, chunk, on_progress, should_stop,
                            path_of, self.ffmpeg_location)

    def unanalysed_tracks(self) -> List[LibraryTrack]:
        """Sons ajoutés par DJSync (avant la V1.1-A4) sans analyse : candidats à `analyze_missing`."""
        return [self._track(r) for r in self._read(
            self._tsel() + " WHERE c.analysisDataFilePath IS NULL AND c.masterDbId IS NULL "
            "ORDER BY c.content_id")]

    def analyze_missing(self, on_progress: Optional[Callable[[int, int, LibraryTrack], None]] = None) -> Tuple[int, int]:
        """Analyse tous les sons DJSync non analysés (une sauvegarde, une réécriture d'export.pdb).
        Renvoie (sons analysés, échecs)."""
        todo = self.unanalysed_tracks()
        done = failed = 0
        with self.batch():
            for i, track in enumerate(todo, start=1):
                try:
                    t = self.analyze_track(track.content_id)
                    done += 1 if t.is_analysed else 0
                    failed += 0 if t.is_analysed else 1
                except LibraryError as exc:
                    log.warning("Analysis of \"%s\" failed: %s", track.title, exc)
                    failed += 1
                if on_progress:
                    on_progress(i, len(todo), track)
        return done, failed


def _energy_comment(row: Any, analysis: Any) -> Optional[str]:
    """1.4.4 (C108) : commentaire avec « E7 » devant (énergie choisie à la main, sinon celle de l'analyse) ;
    None s'il ne change pas ou si l'énergie est inconnue. `row` : (chemin, commentaire, taille)."""
    if not row:
        return None
    from ...analysis import energy as E

    path, old = row[0] or "", row[1] or ""
    v = E.lookup(Path(path).name, int(row[2] or 0)) if path else None
    value = (v[1] if v else 0) or getattr(analysis, "energy", None) or 0
    new = E.with_prefix(old, value) if value else old
    return new if new != old else None

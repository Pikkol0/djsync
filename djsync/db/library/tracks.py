"""Lecture des sons, sondage audio, suppression (fichier + analyse)."""
from __future__ import annotations

from ..errors import FileUsedError
from .common import *  # noqa: F401,F403 (imports et utilitaires partagés)


class TracksMixin:
    # ---------------------------------------------------------------- lecture sons
    @staticmethod
    def _track(row: Tuple[Any, ...]) -> LibraryTrack:
        cid, title, artist, album, length, path, bpmx100, ftype, comment, added, analysis, art = row[:12]
        key = row[12] if len(row) > 12 else None
        x = list(row[13:23]) + [None] * max(0, 10 - len(row[13:23]))
        genre, label, year, bitrate, rate, rating, color, plays, created, size = x
        return LibraryTrack(
            content_id=cid, title=title or "", artist=artist, album=album,
            duration_seconds=int(length), path=path or "", bpm=bpmx100 / 100.0, file_type=ftype,
            source_url=source_of(comment),                                       # 1.4.4 (C108) : sans « E7 »
            date_added=added, is_analysed=bool(analysis), artwork_path=art or None,
            sequence=int(row[23]) if len(row) > 23 and row[23] is not None else 0,
            key=key or None, analysis_path=analysis or None,
            genre=genre or "", label=label or "", comment=comment or "", year=_int(year), bitrate=_int(bitrate),
            sample_rate=_int(rate), rating=max(0, min(5, _int(rating))), color=_int(color), play_count=_int(plays),
            created=str(created or "")[:10], file_size=_int(size),
        )

    def _tsel(self, with_sequence: bool = False) -> str:
        return _track_select(self._has_key, with_sequence, getattr(self, "_content_cols", None) or None,
                             self._tables or None)

    def absolute_path(self, track_or_path: Union[LibraryTrack, str]) -> Path:
        """Chemin réel sur la clé d'un son (ou d'un chemin de la base, ex. "/Contents/…")."""
        rel = track_or_path.path if isinstance(track_or_path, LibraryTrack) else track_or_path
        return self.drive.root / rel.lstrip("/\\")

    def artwork_file(self, track: LibraryTrack) -> Optional[Path]:
        """Pochette Rekordbox du son si elle existe sur la clé."""
        if not track.artwork_path:
            return None
        p = self.absolute_path(track.artwork_path)
        return p if p.is_file() else None

    def iter_tracks(self) -> Iterable[Tuple[str, str]]:
        """Contrat LibraryProvider : couples (titre, artiste) pour la détection de doublons.

        Beaucoup de titres existants sont de la forme "Artiste - Titre" (82 sur 213 dans la base
        analysée) et l'artiste en base peut différer ("Vald - Désaccordé" / artiste "V5LD").
        On fournit donc aussi l'interprétation découpée, en plus de la brute.
        """
        out: List[Tuple[str, str]] = []
        for title, artist in self._read(
            "SELECT c.title, COALESCE(a.name,'') FROM content c "
            "LEFT JOIN artist a ON a.artist_id = c.artist_id_artist"
        ):
            title = title or ""
            out.append((title, artist))
            if " - " in title:
                left, right = title.split(" - ", 1)
                out.append((right, left))
        return out

    def list_tracks(self) -> List[LibraryTrack]:
        return [self._track(r) for r in self._read(self._tsel() + " ORDER BY c.content_id")]

    def get_track(self, content_id: int) -> LibraryTrack:
        rows = self._read(self._tsel() + " WHERE c.content_id = ?", (content_id,))
        if not rows:
            raise TrackNotFoundError(f"Track not found (id {content_id}).")
        return self._track(rows[0])

    def find_by_source_url(self, url_or_video_id: str) -> Optional[LibraryTrack]:
        """Doublon exact : le son a déjà été téléchargé depuis cette vidéo YouTube (id) ou
        cette URL (SoundCloud…)."""
        vid = extract_video_id(url_or_video_id)
        if vid:
            sql, arg = " WHERE instr(c.djComment, ?) > 0", vid
        else:
            arg = (url_or_video_id or "").strip().split("?")[0].split("#")[0]
            if not arg.startswith("http"):
                return None
            # 1.4.4 (C108) : aussi « E7 <adresse> » (option énergie dans le commentaire)
            variants = energy_variants(arg)
            rows = self._read(self._tsel() + " WHERE c.djComment IN (%s)" % ",".join("?" * len(variants))
                              + " ORDER BY c.content_id LIMIT 1", tuple(variants))
            return self._track(rows[0]) if rows else None
        rows = self._read(self._tsel() + sql + " ORDER BY c.content_id LIMIT 1", (arg,))
        return self._track(rows[0]) if rows else None

    def find_by_source_urls(self, urls: Sequence[str]) -> Dict[str, LibraryTrack]:
        """1.4.3 (B98) : `find_by_source_url` pour une liste (résultats d'une recherche) en UNE requête au lieu
        d'une par résultat ; {url: son} pour les adresses déjà en bibliothèque."""
        wanted = _source_keys(urls)
        if not wanted:
            return {}
        vids = sorted({k for k, is_vid in wanted.values() if is_vid})
        exact = sorted({v for k, is_vid in wanted.values() if not is_vid for v in energy_variants(k)})   # C108
        where = ["instr(c.djComment, ?) > 0"] * len(vids)
        if exact:
            where.append("c.djComment IN (%s)" % ",".join("?" * len(exact)))
        rows = self._read("SELECT c.content_id, c.djComment FROM content c WHERE " + " OR ".join(where)
                          + " ORDER BY c.content_id", tuple(vids) + tuple(exact))
        hits = _match_sources(wanted, rows)
        if not hits:
            return {}
        ids = sorted(set(hits.values()))
        tracks = {t.content_id: t for t in (self._track(r) for r in self._read(
            self._tsel() + " WHERE c.content_id IN (%s)" % ",".join("?" * len(ids)), tuple(ids)))}
        return {url: tracks[cid] for url, cid in hits.items() if cid in tracks}

    def track_count(self) -> int:
        return self._read("SELECT COUNT(*) FROM content")[0][0]

    # ------------------------------------------------------------- ajout / suppression
    @staticmethod
    def _probe_audio(path: Path) -> Dict[str, int]:
        import mutagen

        ftype = FILE_TYPES.get(path.suffix.lower())
        if ftype is None:
            raise UnsupportedFormatError(f"Unsupported format: {path.suffix or '(no extension)'}")
        try:
            audio = mutagen.File(str(path))
        except Exception as exc:  # mutagen lève des erreurs variées sur fichier tronqué
            raise UnsupportedFormatError(f"Unreadable audio file: {exc}") from exc
        if audio is None or audio.info is None:
            raise UnsupportedFormatError("Unreadable audio file (invalid header).")
        info = audio.info
        kbps = int((getattr(info, "bitrate", 0) or 0) / 1000)
        if path.suffix.lower() == ".mp3":         # 1.4.3-rc.2 (B123) : débit moyen si l'en-tête dit 32 kbps
            from ...analysis.encoder import mean_mp3_kbps, trusted_kbps

            kbps = trusted_kbps(kbps, mean_mp3_kbps(path, float(getattr(info, "length", 0) or 0)))
        return {
            "fileType": ftype,
            "length": int(getattr(info, "length", 0) or 0),        # B27 : tronquée, comme Rekordbox
            "bitrate": kbps,
            "bitDepth": int(getattr(info, "bits_per_sample", 0) or 16),
            "samplingRate": int(getattr(info, "sample_rate", 0) or 0),
        }

    @staticmethod
    def _get_or_create(conn: Any, table: str, id_col: str, name: str, extra_match: str = "",
                       extra_params: Tuple[Any, ...] = (), insert_sql: str = "",
                       insert_params: Tuple[Any, ...] = ()) -> int:
        row = conn.execute(
            f"SELECT {id_col} FROM {table} WHERE name = ? COLLATE NOCASE {extra_match} LIMIT 1",
            (name, *extra_params)).fetchone()
        return row[0] if row else conn.execute(insert_sql, insert_params).lastrowid

    def relink_track(self, content_id: int, new_file: Path) -> LibraryTrack:
        """1.3.1 (C43) : le fichier d'un son a été déplacé sur la clé : la bibliothèque pointe vers
        `new_file` (même son ; playlists, grille et cues gardés). Le chemin des fichiers d'analyse
        (balise PPTH) suit ; export.pdb est réconcilié (ancienne piste retirée, nouvelle ajoutée)."""
        from ...analysis.anlz import _write_atomic, read_path, retarget

        root = self.drive.root.resolve()
        target = Path(new_file).resolve()
        if root not in target.parents or target.suffix.lower() not in FILE_TYPES or not target.is_file():
            raise LibraryError("The file must be an audio file on this drive.")
        rel = "/" + target.relative_to(root).as_posix()
        with self._write() as conn:
            row = conn.execute("SELECT path, analysisDataFilePath, COALESCE(informationUpdateCount,0) FROM content "
                               "WHERE content_id = ?", (content_id,)).fetchone()
            if row is None:
                raise TrackNotFoundError(f"Track not found (id {content_id}).")
            old, anlz, count = row
            other = conn.execute("SELECT title FROM content WHERE path = ? COLLATE NOCASE AND content_id != ?",
                                 (rel, content_id)).fetchone()
            if other:
                raise FileUsedError(str(other[0] or ""))
            cols = {"path": rel, "fileName": target.name, "fileSize": target.stat().st_size,
                    "informationUpdateCount": _int(count) + 1}
            cols = {k: v for k, v in cols.items() if not self._content_cols or k in self._content_cols}
            conn.execute(f"UPDATE content SET {', '.join(f'{k} = ?' for k in cols)} WHERE content_id = ?",
                         (*cols.values(), content_id))
            if old and old.casefold() != rel.casefold():
                self._pdb_mark(TRACK_DELETED, old)
        if anlz:
            dat = self.absolute_path(anlz)
            for ext in (".DAT", ".EXT", ".2EX"):
                f = dat.with_suffix(ext)
                try:
                    data = f.read_bytes()
                    if (read_path(data) or "").casefold() == (old or "").casefold():
                        _write_atomic(f, retarget(data, rel))
                except (OSError, ValueError, UnicodeDecodeError) as exc:
                    log.info("Analysis path not updated (%s): %s", f, exc)
        return self.get_track(content_id)

    def delete_track(self, content_id: int, delete_file: bool = True) -> bool:
        """Retire le son de la bibliothèque et de toutes les playlists.

        Renvoie True si le fichier physique a été supprimé. La base est modifiée en premier :
        si la suppression du fichier échoue, la bibliothèque reste cohérente (le son a disparu
        de la base, le fichier est simplement orphelin) et on renvoie False.
        """
        with self._write() as conn:
            row = conn.execute("SELECT path, analysisDataFilePath, masterDbId FROM content WHERE content_id = ?",
                               (content_id,)).fetchone()
            if row is None:
                raise TrackNotFoundError(f"Track not found (id {content_id}).")
            path, anlz_path, master = row
            affected = [r[0] for r in conn.execute(
                "SELECT DISTINCT playlist_id FROM playlist_content WHERE content_id = ?", (content_id,))]
            conn.execute("DELETE FROM playlist_content WHERE content_id = ?", (content_id,))
            for table in self._ref_tables:
                conn.execute(f'DELETE FROM "{table}" WHERE content_id = ?', (content_id,))
            conn.execute("DELETE FROM content WHERE content_id = ?", (content_id,))
            for pid in affected:
                self._resequence(conn, pid)
            conn.execute("UPDATE property SET numberOfContents = (SELECT COUNT(*) FROM content)")
            shared = conn.execute(
                "SELECT 1 FROM content WHERE path = ? COLLATE NOCASE", (path,)).fetchone() is not None
            if path and not shared:
                self._pdb_mark(TRACK_DELETED, path)

        if not delete_file or shared or not path:
            return False
        if anlz_path and master is None:
            self._delete_analysis(anlz_path, path)
        return self._delete_physical_file(path)

    def _delete_analysis(self, anlz_path: str, track_path: str) -> None:
        """Supprime les fichiers ANLZ d'un son DJSync supprimé (seulement s'ils lui appartiennent :
        balise PPTH = chemin du son) ; la pochette est conservée (elle peut servir à l'album)."""
        from ...analysis.anlz import is_anlz_dat, read_path

        dat = (self.drive.root / anlz_path.lstrip("/")).resolve()
        root = (self.drive.root / "PIONEER" / "USBANLZ").resolve()
        if root not in dat.parents or not is_anlz_dat(dat.name):      # 1.3.0-rc.6 : ANLZ0001… aussi
            return
        try:
            if read_path(dat.read_bytes()).casefold() != track_path.casefold():
                return
            for ext in (".DAT", ".EXT", ".2EX"):
                dat.with_suffix(ext).unlink(missing_ok=True)
            folder = dat.parent
            while folder != root and root in folder.parents and not any(folder.iterdir()):
                folder.rmdir()
                folder = folder.parent
        except (OSError, ValueError, UnicodeDecodeError) as exc:
            log.warning("Analysis files not deleted (%s): %s", dat, exc)

    def delete_tracks(self, content_ids: Sequence[int], delete_files: bool = True,
                      without_copy: str = "") -> Tuple[int, int]:
        """Supprime plusieurs sons sous une seule sauvegarde.
        Renvoie (sons retirés de la base, fichiers qui n'ont pas pu être effacés).
        1.4.2 (A6-6, règle 3) : `without_copy` = id du point de retour confirmé par l'utilisateur ; si la copie
        d'avant échoue faute de place, la suppression (avec les fichiers seulement) se fait sans elle."""
        removed = file_failures = 0
        self._no_copy_point = without_copy if (delete_files and without_copy) else ""
        try:
            with self.batch():
                for cid in content_ids:
                    try:
                        file_deleted = self.delete_track(cid, delete_file=delete_files)
                    except TrackNotFoundError:
                        log.debug("Ignored error in delete_tracks", exc_info=True)  # 1.4.3 (A3-4)
                        continue
                    removed += 1
                    if delete_files and not file_deleted:
                        file_failures += 1
        finally:
            self._no_copy_point = ""
        return removed, file_failures

    def _delete_physical_file(self, db_path: str) -> bool:
        root = self.drive.root.resolve()
        target = (root / db_path.lstrip("/")).resolve()
        # Garde-fou : jamais hors de la clé, jamais autre chose qu'un fichier audio connu.
        if root not in target.parents or target.suffix.lower() not in FILE_TYPES:
            log.error("Deletion refused (suspicious path): %s", target)
            return False
        try:
            target.unlink(missing_ok=True)
            stop = self.contents_root.resolve()
            parent = target.parent
            while parent != stop and stop in parent.parents and not any(parent.iterdir()):
                parent.rmdir()
                parent = parent.parent
            return True
        except OSError as exc:
            log.warning("File not deleted (%s): %s", target, exc)
            return False

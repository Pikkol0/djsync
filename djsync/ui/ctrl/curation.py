"""Contrôleur 1.2.2 : modifier les infos d'un son, Uniformiser (C14), playlists par genre (C07)."""
from __future__ import annotations

import hashlib
import logging
from typing import Any, Callable, Dict, List, Optional, Sequence

from ...i18n import t
from ...models import LibraryTrack

log = logging.getLogger(__name__)
Callback = Callable[..., None]


class CurationMixin:
    _genre_sync_pending = False

    # ------------------------------------------------------------ identité de la bibliothèque
    def library_key(self) -> str:
        """Identifiant stable de la bibliothèque active (réglages par bibliothèque : genres, revue)."""
        lib, drive = self.library, self.drive
        if lib is None or drive is None:
            return ""
        if self.is_local:
            return "local:" + str(getattr(lib, "db_path", ""))
        ident = getattr(lib, "library_identity", None)                 # 1.4.3 (A3-3) : plus de SQL ici
        created = ident() if callable(ident) else ""
        return "usb:" + (getattr(drive, "label", "") or "") + ":" + created

    # ------------------------------------------------------------ infos d'un son (S04)
    def track_details(self, content_id: int, ok: Callback) -> None:
        lib = self.library
        if lib is None:
            return
        self.dispatcher.submit(lambda: lib.track_details(content_id), ok, self._on_error, pool="db")

    def edit_track(self, content_id: int, values: Dict[str, Any], ok: Optional[Callback] = None,
                   err: Optional[Callback] = None) -> None:
        """values : title, artist, album, year, genre, artwork (KEEP / None / octets / URL).
        1.4.4 (C138) : `err` (volet Infos : bouton Enregistrer rendu après un échec)."""
        def fn(lib: Any) -> Any:
            vals = dict(values)
            art = vals.get("artwork")
            if isinstance(art, str):                       # URL Deezer : téléchargée ici, hors thread UI
                from ...core.metadata import download_image

                vals["artwork"] = download_image(art)
            result = lib.edit_track_metadata(content_id, **vals)
            self._genre_after_change(lib)
            return result

        self._write(fn, ok, t("msg.metadata_saved"), err=err)

    def cover_candidates(self, track: LibraryTrack, ok: Callback) -> None:
        from ...core.metadata import cover_candidates

        self.dispatcher.submit(lambda: cover_candidates(track.title, track.artist or ""), ok,
                               lambda exc: ok([]), pool="net")

    def fetch_image(self, url: str, ok: Callback) -> None:
        from ...core.metadata import download_image

        self.dispatcher.submit(lambda: download_image(url), ok, lambda exc: ok(b""), pool="net")

    # ------------------------------------------------------------ Uniformiser (C14)
    def review_store(self) -> Any:
        from ...core.uniformize import ReviewStore
        from ...settings import settings_dir

        key = hashlib.sha1(self.library_key().encode("utf-8")).hexdigest()[:16]
        return ReviewStore(settings_dir() / "uniformize" / f"{key}.json")

    def uniformize_scan(self, tracks: Sequence[LibraryTrack], on_item: Callback, on_done: Callback,
                        cancelled: Callable[[], bool], paused: Optional[Callable[[], bool]] = None,
                        youtube: bool = False) -> None:
        """Propositions son par son (Deezer + règles), en arrière-plan ; on_item(track, details,
        proposal) dans le thread UI à chaque son, on_done() à la fin. 1.4.1 (C145) : tant que `paused()`,
        le son suivant n'est pas commencé. 1.4.5 (C254) : `youtube` (« Tout chercher sur Internet ») :
        YouTube Music quand Deezer ne trouve rien."""
        lib = self.library
        if lib is None:
            return
        owned_check = getattr(lib, "is_owned", None)
        tracks = list(tracks)

        def work() -> None:
            import time

            from ...core import metadata, uniformize

            for track in tracks:
                while paused is not None and paused() and not cancelled() \
                        and not getattr(self.dispatcher, "_closed", False):        # fermeture : libéré
                    time.sleep(0.2)
                if cancelled():
                    break
                try:
                    details = lib.track_details(track.content_id)
                except Exception as exc:  # noqa: BLE001
                    log.info("Uniformize: %s: %s", track.title, exc)
                    continue
                title, feats, head = uniformize.clean_title(track.title, track.artist or "")
                artist = head or uniformize.clean_artist(track.artist or "")
                # 1.3.0 (C25) : les invités du « feat. » servent aussi à chercher (artiste vide compris)
                names = ([artist] if artist else []) + [f for f in feats if f != artist]
                found: Dict[str, Any] = {}
                try:
                    found = metadata.match(title, ", ".join(names), track.duration_seconds, cleaned=True)
                except Exception as exc:  # noqa: BLE001 - hors ligne : règles seules
                    log.info("Deezer lookup failed for %s: %s", track.title, exc)
                    time.sleep(0.5)
                if youtube and not found and title:
                    try:
                        found = metadata.youtube_match(self._yt_songs, title, ", ".join(names),
                                                       track.duration_seconds)
                    except Exception as exc:  # noqa: BLE001 - hors ligne : règles seules
                        log.info("YouTube lookup failed for %s: %s", track.title, exc)
                owned = bool(track.source_url) if owned_check is None else bool(owned_check(track.content_id))
                prop = uniformize.propose(track, details, found, owned=owned)
                self.dispatcher.post(on_item, track, details, prop)
                time.sleep(0.12)                           # Deezer : ~50 requêtes / 5 s
            self.dispatcher.post(on_done)

        self.dispatcher.submit(work, None, self._on_error, pool="net")

    def _yt_songs(self, query: str) -> List[Any]:
        """1.4.5 (C254) : titres YouTube Music (onglet Titres : chaînes « Topic » des artistes)."""
        from ...models import SearchMode

        return self.service.searcher.search(query, limit=8, mode=SearchMode.SONGS)

    def uniformize_search(self, text: str, duration: int, ok: Callback) -> None:
        """1.3.0 (C25) : « Chercher autrement » -> ok([candidats légers]) ([] hors ligne)."""
        from ...core.metadata import search_candidates

        def failed(exc: BaseException) -> None:
            log.info("Deezer search failed: %s", exc)
            ok([])

        self.dispatcher.submit(lambda: search_candidates(text, duration), ok, failed, pool="net")

    def uniformize_pick(self, track: LibraryTrack, details: Dict[str, Any], candidate: Dict[str, Any],
                        ok: Callback) -> None:
        """Candidat choisi à la main -> nouvelle proposition (sûre : c'est l'utilisateur qui a choisi)."""
        def work() -> Any:
            from ...core import metadata, uniformize

            found = metadata.details_for(candidate["id"], 100.0)
            found["candidates"] = []
            prop = uniformize.propose(track, details, found, owned=True)
            # résultat choisi à la main : son titre aussi (le titre d'origine était sans doute faux)
            new_title = found.get("title") or ""
            if new_title:
                prop.changes = [c for c in prop.changes if c.field != "title"]
                if new_title != (track.title or ""):
                    prop.changes.insert(0, uniformize.Change("title", track.title, new_title, True))
            return prop

        def failed(exc: BaseException) -> None:
            log.info("Deezer details failed: %s", exc)
            self.message("warn", t("uni.search_failed"))

        self.dispatcher.submit(work, ok, failed, pool="net")

    def uniformize_apply(self, items: Sequence[Any], ok: Optional[Callback] = None) -> None:
        """items : [(track, values)] validés -> écrits en une fois (une sauvegarde)."""
        items = list(items)

        def fn(lib: Any) -> List[LibraryTrack]:
            from ...core.metadata import download_image

            done: List[LibraryTrack] = []
            with lib.batch():
                for track, values in items:
                    vals = {k: v for k, v in values.items() if k in ("title", "artist", "album", "year", "genre", "artwork")}
                    if isinstance(vals.get("artwork"), str):
                        try:
                            vals["artwork"] = download_image(vals["artwork"])
                        except Exception as exc:  # noqa: BLE001 - pochette indisponible : le reste est écrit
                            log.info("Cover download failed: %s", exc)
                            vals.pop("artwork")
                    done.append(lib.edit_track_metadata(track.content_id, **vals))
            self._genre_after_change(lib)
            return done

        self._write(fn, ok, t("uni.saved", n=len(items)))

    # ------------------------------------------------------------ playlists par genre (C07)
    def genre_config(self) -> Dict[str, Any]:
        from ...core.genre_playlists import default_config

        key = self.library_key()
        store = self.settings.genre_playlists
        if key not in store:
            store[key] = default_config()
        return store[key]

    def save_settings_quiet(self) -> None:
        try:
            self.settings.save()
        except OSError:
            log.debug("Ignored error in save_settings_quiet", exc_info=True)  # 1.4.3 (A3-4)

    def track_genres(self, ok: Callback) -> None:
        lib = self.library
        if lib is None:
            ok({})
            return
        self.dispatcher.submit(lambda: lib.track_genres() if hasattr(lib, "track_genres") else {}, ok,
                               lambda exc: ok({}), pool="db")

    def genre_apply(self, config: Dict[str, Any], removed: Sequence[str] = (), turn_off: bool = False,
                    ok: Optional[Callback] = None) -> None:
        """Enregistre la configuration et synchronise (ou supprime les playlists si on désactive)."""
        from ...core import genre_playlists as gp

        key = self.library_key()

        def fn(lib: Any) -> Any:
            if turn_off:
                gp.disable(lib, config)
                config["enabled"] = False
                return None
            if removed:
                gp.disable(lib, config, removed)
            return gp.sync(lib, config)

        def done(report: Any) -> None:
            self.settings.genre_playlists[key] = config
            self.save_settings_quiet()
            if report is not None and report.disabled:
                self.message("info", t("genre.disabled_deleted", names=", ".join(report.disabled)))
            elif report is not None:
                self.message("ok", t("genre.synced", created=report.created, added=report.added))
            self._emit("playlists_changed")
            if ok:
                ok(report)

        self._write(fn, done)

    def _genre_after_change(self, lib: Any) -> None:
        """Après un téléchargement ou une modification d'infos (thread DB) : mise à jour automatique."""
        try:
            config = self.settings.genre_playlists.get(self.library_key())
            if not config or not config.get("enabled") or not config.get("auto"):
                return
            from ...core.genre_playlists import sync

            report = sync(lib, config)
            if report.added or report.removed or report.created or report.disabled:
                log.info("Genre playlists: +%d -%d, %d created", report.added, report.removed, report.created)
                self.dispatcher.post(self.save_settings_quiet)
        except Exception as exc:  # noqa: BLE001 - Rekordbox ouvert, etc. : réessayé au prochain changement
            log.info("Genre playlists not updated: %s", exc)

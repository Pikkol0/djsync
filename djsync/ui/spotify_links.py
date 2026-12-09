"""1.4.5 (C255) : playlists Spotify de plus de 100 sons : liens des sons collés (Ctrl+A, Ctrl+C dans l'app
Spotify), lus un par un en arrière-plan, comme une tâche du volet (progression, arrêt).

Service à part (A3-10) tenu par le contrôleur (`ctrl.spotify_links`)."""
from __future__ import annotations

import logging
import time
from typing import Any, Callable, List, Optional

from ..i18n import t

log = logging.getLogger(__name__)


class SpotifyLinksService:
    def __init__(self, ctrl: Any) -> None:
        self.ctrl = ctrl
        self._stop = False
        self.delay = 0.15                       # entre deux liens (Spotify : rester discret)
        self.batch_s = 0.5                      # C286 : sons lus envoyés à l'écran par paquets

    @staticmethod
    def links(text: str) -> List[str]:
        from ..core.spotify import track_links

        return track_links(text)

    def stop(self) -> None:
        self._stop = True
        self.ctrl.tasks.mark_stopping("spotify_links")

    def read(self, links: List[str], ok: Callable[[Any], None],
             err: Optional[Callable[[BaseException], None]] = None,
             partial: Optional[Callable[[List[Any]], None]] = None) -> None:
        """ok(SpotifyPlaylist) dans le thread UI ; un lien illisible est sauté (compté).
        1.4.5 (C286) : `partial(sons)` dans le thread UI, par paquets (toutes les 0,5 s), au fil de la lecture."""
        from ..core.spotify import fetch_track_links

        ctrl = self.ctrl
        self._stop = False
        task = ctrl.tasks.start("spotify_links", "task.spotify_links", icon="download", can_stop=True,
                                stop=self.stop, total=len(links))
        last = [0.0]

        def progress(i: int, n: int) -> None:
            now = time.monotonic()
            if now - last[0] > 0.3 or i == n:
                last[0] = now
                task.progress(i, n)

        buf: List[Any] = []
        sent = [0.0]

        def flush() -> None:
            if partial is not None and buf:
                batch = buf[:]
                del buf[:]
                ctrl.dispatcher.post(partial, batch)

        def on_track(track: Any) -> None:
            if partial is None:
                return
            buf.append(track)
            now = time.monotonic()
            if now - sent[0] >= self.batch_s:
                sent[0] = now
                flush()

        def work() -> Any:
            try:
                return fetch_track_links(links, on_progress=progress, should_stop=lambda: self._stop,
                                         delay=self.delay, name=t("import.spotify_links_name", n=len(links)),
                                         on_track=on_track)
            finally:
                flush()                                  # les derniers sons avant ok / err

        def done(playlist: Any) -> None:
            task.finish()
            if playlist.failed:
                ctrl.message("warn", t("import.spotify_links_failed", n=playlist.failed))
            ok(playlist)

        def failed(exc: BaseException) -> None:
            task.fail(str(exc))
            (err or ctrl._on_error)(exc)

        ctrl.dispatcher.submit(work, done, failed, pool="net")

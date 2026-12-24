"""1.5.1 : B176 (playlist Spotify privée), C359 (lien collé dans Rechercher)."""
from __future__ import annotations

import pytest
from PySide6.QtTest import QTest

from djsync.core import spotify as S
from djsync.i18n import t
from djsync.models import SpotifyPlaylist, SpotifyTrack

from .qt_util import pump
from .test_v122 import demo, usb  # noqa: F401

LINK = "https://open.spotify.com/playlist/" + "a1" * 11 + "?si=x&pt=y"


class _Http:
    def __init__(self, status, text=""):
        self.status_code, self.text = status, text

    def get(self, *_a, **_k):
        return self


@pytest.mark.parametrize("http, private", [
    (_Http(404), True), (_Http(200, '<script id="__NEXT_DATA__">{"props": {}}</script>'), True),
    (_Http(500), False), (_Http(200, "<html></html>"), False)])
def test_b176_only_a_list_spotify_does_not_give_is_private(http, private):
    with pytest.raises(S.SpotifyError) as e:
        S.fetch_spotify(LINK, session=http)
    assert e.value.private is private


def test_b176_clear_message_and_no_report(demo, monkeypatch):  # noqa: F811
    reports, shown = [], []
    monkeypatch.setattr(demo.ctrl, "error_reporter",
                        type("R", (), {"report": lambda self, *a: reports.append(a)})(), raising=False)
    monkeypatch.setattr(demo.ctrl, "message", lambda level, text, *a, **k: shown.append((level, text)))
    demo.ctrl._on_error(S.SpotifyError("No track found", private=True))
    assert shown == [("warn", t("error.spotify_private"))] and not reports
    demo.ctrl._on_error(S.SpotifyError("Spotify answered 500."))                # vraie panne : rapport proposé, comme avant
    assert len(reports) == 1


def _reads(demo, monkeypatch):  # noqa: F811
    read = []

    def fetch(url):
        read.append(url)
        return SpotifyPlaylist(name="Warm-up", tracks=[SpotifyTrack("Titre", ("Artiste",))])

    monkeypatch.setattr(demo.ctrl.service, "fetch_spotify", fetch)
    monkeypatch.setattr(demo.ctrl.service, "match_spotify", lambda src: [])
    return read


def test_c359_a_pasted_link_opens_the_import(demo, monkeypatch):  # noqa: F811
    from PySide6.QtWidgets import QApplication

    read, searched = _reads(demo, monkeypatch), []
    monkeypatch.setattr(demo.ctrl, "search", lambda q, *a, **k: searched.append(q))
    before = list(demo.ctrl.settings.recent_searches or [])
    demo.show_view("search")
    view = demo.views["search"]
    QApplication.clipboard().setText(LINK + "\n")
    view.entry.paste()                                                          # sans Entrée
    assert pump(demo, 4, lambda: read)
    assert read == [LINK] and demo.stack.currentWidget() is demo.views["import"]
    assert view.entry.text() == "" and not view._debounce.isActive() and not searched
    assert list(demo.ctrl.settings.recent_searches or []) == before
    # Haute qualité : même chose avec Entrée
    demo.show_view("hq")
    demo.views["hq"].entry.setText(LINK)
    demo.views["hq"].run_search(force=True)
    assert pump(demo, 4, lambda: len(read) == 2) and demo.stack.currentWidget() is demo.views["import"]


def test_c359_typed_link_waits_for_enter_and_text_is_searched(demo, monkeypatch):  # noqa: F811
    read, searched = _reads(demo, monkeypatch), []
    monkeypatch.setattr(demo.ctrl, "search", lambda q, *a, **k: searched.append(q))
    demo.show_view("search")
    view = demo.views["search"]
    QTest.keyClicks(view.entry, "open.spotify.com/pl")
    view._debounced()
    assert not read and not searched and demo.stack.currentWidget() is view
    view.entry.clear()
    view._typed_len = 0
    view.entry.insert("Artiste Titre")                                          # texte collé : recherche normale
    view._typed(view.entry.text())
    view._debounced()
    assert searched == ["Artiste Titre"] and not read

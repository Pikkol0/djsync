"""1.4.5 : fiches avec interface (C252–C255, C250, C251)."""
from __future__ import annotations

import pytest

# ------------------------------------------------------------------ C252–C254 : Uniformiser
from djsync.models import TrackResult

from .qt_util import pump  # noqa: E402
from .test_v122 import demo, usb  # noqa: E402,F401


def test_c254_youtube_match_is_never_sure():
    from djsync.core import metadata

    hits = [TrackResult("x1", "One More Time", "Daft Punk", "Discovery", 320),
            TrackResult("x2", "Other", "Someone", None, 200)]
    got = metadata.youtube_match(lambda q: hits, "One More Time", "Daft Punk", 321)
    assert got["source"] == "youtube" and not got["sure"] and got["score"] < metadata.SURE
    assert got["artists"] == ["Daft Punk"] and got["album"] == "Discovery"
    assert metadata.youtube_match(lambda q: [], "Nothing", "Nobody", 100) == {}


def test_c254_youtube_proposal_is_doubtful_and_unchecked():
    from types import SimpleNamespace

    from djsync.core import uniformize

    track = SimpleNamespace(content_id=1, title="daft punk - one more time (official video)", artist="DaftPunkVEVO")
    yt = {"title": "One More Time", "artists": ["Daft Punk"], "album": "Discovery", "year": 2001, "score": 85,
          "sure": False, "source": "youtube", "candidates": []}
    p = uniformize.propose(track, {"album": "", "year": 0}, yt)
    assert p.confidence == "doubtful" and p.changes and not any(c.checked for c in p.changes)
    assert p.change("artist").new == "Daft Punk" and p.change("year").new == 2001


def test_c252_c253_search_all_updates_blocks_and_colors(demo, monkeypatch):  # noqa: F811
    from djsync.core import metadata
    from djsync.ui import theme
    from djsync.ui.uniformize_page import SOURCE_COLORS

    monkeypatch.setattr(metadata, "match", lambda *a, **k: {})
    yt_calls = []

    def fake_yt(search, title, artist, duration=0):
        yt_calls.append(title)
        return {"title": title.title() + " X", "artists": ["Some Artist"], "album": "", "year": 0, "score": 80,
                "sure": False, "source": "youtube", "candidates": []}

    monkeypatch.setattr(metadata, "youtube_match", fake_yt)
    ctrl = demo.ctrl
    ctrl._emit("open_uniformize", list(ctrl.library.list_tracks()), "All")
    page = demo.uniformize_page
    try:
        assert pump(demo, 30, lambda: page.scan_finished)
        assert not yt_calls                                     # l'analyse automatique n'appelle pas YouTube
        targets = page.research_targets()
        assert targets
        page.research_all()
        assert pump(demo, 10, lambda: page.scan_finished and len(yt_calls) >= len(targets))
        cid = targets[0].content_id
        assert page.props[cid].deezer.get("source") == "youtube"
        blk = page.blocks.get(cid)
        if blk is not None:
            assert "YouTube" in blk.note.text()
            assert blk.source("title") == "doubtful"
            assert SOURCE_COLORS["doubtful"] in blk.edits["title"].styleSheet()
            blk.edits["title"].setText("Mine")
            blk._edited("title")
            assert blk.source("title") == "manual" and theme.ACCENT in blk.edits["title"].styleSheet()
    finally:
        page.close()
    assert not demo.errors


# ------------------------------------------------------------------ C255 : liens Spotify collés
def test_c255_track_links_detected_only_when_every_line_is_a_track():
    from djsync.core.spotify import track_links

    text = ("https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC?si=abc\n\n"
            "spotify:track:7ouMYWpwJ422jRcDASZB7P\nhttps://open.spotify.com/intl-fr/track/0VjIjW4GlUZAMYd2vXMi3b\n")
    assert len(track_links(text)) == 3
    assert track_links("Daft Punk - One More Time\nhttps://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC") == []
    assert track_links("https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M") == []


def test_c255_fetch_track_links_reads_each_and_skips_failures(monkeypatch):
    from djsync.core import spotify as S
    from djsync.models import SpotifyPlaylist, SpotifyTrack

    def fake(url, session=None, timeout=15):
        if "bad" in url or url.endswith("BBBBBBBBBBBBBBBBBBBBBB"):
            raise S.SpotifyError("nope")
        return SpotifyPlaylist(name="x", tracks=[SpotifyTrack(title=url[-4:], artists=("A",))])

    monkeypatch.setattr(S, "fetch_spotify", fake)
    links = [f"spotify:track:{c * 22}" for c in "AB"] + ["spotify:track:" + "C" * 22, "spotify:track:" + "A" * 22]
    seen = []
    pl = S.fetch_track_links(links, on_progress=lambda i, n: seen.append(i), delay=0)
    assert [x.title for x in pl.tracks] == ["AAAA", "CCCC"] and pl.failed == 1 and seen[-1] == 3


def test_c255_import_view_reads_pasted_links_as_a_task(demo, monkeypatch):  # noqa: F811
    from djsync.core import spotify as S
    from djsync.models import SpotifyPlaylist, SpotifyTrack

    monkeypatch.setattr(S, "fetch_spotify", lambda url, session=None, timeout=15: SpotifyPlaylist(
        name="x", tracks=[SpotifyTrack(title="T" + url[-3:], artists=("A",))]))
    ctrl = demo.ctrl
    ctrl.spotify_links.delay = 0.0                                       # pas d'attente entre deux liens
    demo.show_view("import")
    view = demo.views["import"]
    view.url.setText("\n".join(f"spotify:track:{i:022d}" for i in range(150)))
    view.analyse()
    assert pump(demo, 10, lambda: view.playlist is not None and len(view.playlist.tracks) == 150)
    assert ctrl.tasks.get("spotify_links") is None or not ctrl.tasks.get("spotify_links").active
    assert not demo.errors


# ------------------------------------------------------------------ C250, C251
def test_c251_message_payload_has_no_log_and_is_mailed_like_a_remark():
    from djsync.core import feedback as fb

    p = fb.build_message_payload("thanks", "Great app\nthanks", "a@b.c", "1.4.5", "cid")
    assert p["log"] == "" and p["info"] == {"version": "1.4.5"}
    assert p["items"][0]["kind"] in fb.KINDS and p["items"][0]["title"].startswith("Message (thanks): Great app")
    with pytest.raises(fb.FeedbackError):
        fb.build_message_payload("other", "  ", "", "1.4.5", "cid")


def test_c251_feedback_view_sends_a_message(demo, monkeypatch):  # noqa: F811
    from djsync.core import feedback as fb

    sent = []
    monkeypatch.setattr(fb, "send", lambda payload, url=None: sent.append(payload))
    demo.show_view("feedback")
    view = demo.views["feedback"]
    view.send_message()
    assert view.msg_status.text() and not sent                      # vide : rien n'est envoyé
    view.msg_kind.setCurrentIndex(1)
    view.msg_text.setPlainText("I use it every weekend")
    view.send_message()
    assert pump(demo, 5, lambda: sent)
    assert "experience" in sent[0]["items"][0]["title"] and sent[0]["log"] == ""
    assert pump(demo, 2, lambda: not view.msg_text.toPlainText())
    assert not demo.errors


def test_c250_help_has_ideas_link_and_usage_text(demo):  # noqa: F811
    from djsync.ui.help_dialog import IDEAS_URL, HelpDialog

    dlg = HelpDialog(demo, start=True)
    try:
        assert dlg.ideas_btn.text() and IDEAS_URL.startswith("https://github.com/Pikkol0/djsync/discussions")
    finally:
        dlg.close()


# ------------------------------------------------------------------ C258 : paternité et nom
def test_c258_copyright_and_name_everywhere(demo):  # noqa: F811
    from pathlib import Path

    from PySide6.QtWidgets import QLabel

    from djsync.i18n import en, fr

    root = Path(__file__).resolve().parent.parent
    notice = (root / "NOTICE.md").read_text(encoding="utf-8")
    assert "Copyright (C) 2026 Pikkol0" in notice and "section 7" in notice
    for name in ("README.md", "README.fr.md"):
        text = (root / name).read_text(encoding="utf-8")
        assert "Copyright (C) 2026 Pikkol0" in text and "NOTICE.md" in text
    for name in ("app.py", "djsync/__init__.py"):
        assert (root / name).read_text(encoding="utf-8").startswith("# Copyright (C) 2026 Pikkol0")
    assert '"../NOTICE.md"' in (root / "packaging" / "DJSync.spec").read_text(encoding="utf-8")
    assert "Pikkol0" in en.STRINGS["about.copyright"] and "Pikkol0" in fr.STRINGS["about.copyright"]
    demo.show_view("settings")
    pump(demo, 1.0)
    lbl = demo.findChild(QLabel, "about_copyright")
    assert lbl is not None and "Pikkol0" in lbl.text()

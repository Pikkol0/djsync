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


# ------------------------------------------------------------------ C284 : Uniformiser pré-rempli par Deezer
def test_c284_doubtful_deezer_match_fills_every_field_unchecked():
    from types import SimpleNamespace

    from djsync.core import uniformize

    track = SimpleNamespace(content_id=1, title="one more time (official video)", artist="Lyrics Paradise")
    dz = {"title": "One More Time", "artists": ["Daft Punk", "Romanthony"], "album": "Discovery", "year": 2001,
          "genre": "Electro", "cover": "http://x/1000x1000.jpg", "score": 70, "sure": False}
    p = uniformize.propose(track, {"album": "", "year": 0, "genre": ""}, dz)
    assert p.confidence == "doubtful" and uniformize.found_on_deezer(p)
    assert {c.field: c.new for c in p.changes} == {
        "title": "One More Time", "artist": "Daft Punk, Romanthony", "album": "Discovery", "year": 2001,
        "genre": "Electro", "artwork": "http://x/1000x1000.jpg"}
    assert not any(c.checked for c in p.changes)                     # douteux : proposé, décoché
    sure = uniformize.propose(track, {"album": "", "year": 0, "genre": ""}, dict(dz, sure=True, score=95))
    assert sure.confidence == "sure" and all(c.checked for c in sure.changes)
    assert sure.change("title").new == "One More Time"               # le titre vient aussi de Deezer
    remix = SimpleNamespace(content_id=2, title="Daft Punk - One More Time (Extended Mix)", artist="x")
    assert uniformize.propose(remix, {}, dz).change("title").new == "One More Time (Extended Mix)"
    rules = uniformize.propose(SimpleNamespace(content_id=3, title="Daft Punk - Around", artist="Daft Punk"), {}, {})
    assert rules.confidence == "rules" and not uniformize.found_on_deezer(rules)


def test_c284_bulk_validation_doubtful_first_and_undo(demo, monkeypatch):  # noqa: F811
    from djsync.core import metadata
    from djsync.ui import dialogs

    def fake_match(title, artist, duration=0, cleaned=False):
        kind = sum(map(ord, title)) % 3
        if kind == 2:
            return {}
        return {"title": title.upper(), "artists": ["Deezer Artist"], "album": "Album", "year": 2020,
                "score": 95 if kind == 0 else 60, "sure": kind == 0, "candidates": []}

    monkeypatch.setattr(metadata, "match", fake_match)
    confirmed = []
    monkeypatch.setattr(dialogs, "ConfirmDialog",
                        lambda parent, title, message, on_confirm, **k: confirmed.append(message) or on_confirm())
    ctrl = demo.ctrl
    ctrl._emit("open_uniformize", list(ctrl.library.list_tracks()), "All")
    page = demo.uniformize_page
    try:
        assert pump(demo, 30, lambda: page.scan_finished)
        sure, deezer, every = (page.bulk_targets(k) for k in ("sure", "deezer", "all"))
        assert set(sure) <= set(deezer) <= set(every) and every
        assert all(page.props[c].confidence == "sure" for c in sure)
        confs = [page.props[c].confidence for c in page._shown]
        assert confs == sorted(confs, key=lambda c: {"doubtful": 0, "rules": 1, "sure": 2}[c])   # douteux d'abord
        assert str(len(deezer)) in page.bulk_btns["deezer"].text()
        page.ask_bulk("deezer")
        assert confirmed and all(page.state(c) == "validated" for c in deezer)
        assert all(page.state(c) == "todo" for c in every if c not in deezer)
        cid = next(c for c in deezer if page.props[c].confidence == "doubtful") if len(deezer) > len(sure) else deezer[0]
        assert page.store.values(page.tracks[cid]).get("artist") == "Deezer Artist"
        page.undo()                                                     # Ctrl+Z : tout le lot revient
        assert all(page.state(c) == "todo" for c in deezer)
        page.validate_many([(every[0], page.bulk_values(every[0]))])
        assert page.state(every[0]) == "validated"
    finally:
        page._leaving = True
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


def test_spo2_local_files_and_episodes_do_not_turn_links_into_text():
    """1.4.5-rc.3 (SPO-2 KO en rc.2) : une playlist avec un fichier local ou un épisode était lue comme une
    liste « Artiste - Titre » (1945 « Introuvable »)."""
    from djsync.core import spotify as S

    text = ("https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC\r\n"
            "https://open.spotify.com/local/Daft+Punk/Discovery/One+More+Time+%28Edit%29/245\r\n"
            "https://open.spotify.com/episode/0Q86acNRm6V9GYx55SXKwf\r\n"
            "\ufeffspotify:track:7ouMYWpwJ422jRcDASZB7P\r\n")
    links = S.track_links(text)
    assert len(links) == 4
    local = S.local_track(links[1])
    assert local.title == "One More Time (Edit)" and local.artists == ("Daft Punk",) and local.duration_seconds == 245
    assert S.track_links("https://open.spotify.com/episode/0Q86acNRm6V9GYx55SXKwf") == []      # aucun son
    assert S.track_links("Daft Punk - One More Time\nhttps://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC") == []


def test_spo2_fetch_keeps_local_files_and_counts_episodes(monkeypatch):
    from djsync.core import spotify as S
    from djsync.models import SpotifyPlaylist, SpotifyTrack

    monkeypatch.setattr(S, "fetch_spotify", lambda url, session=None, timeout=15: SpotifyPlaylist(
        name="x", tracks=[SpotifyTrack(title="T", artists=("A",))]))
    links = ["spotify:track:" + "A" * 22, "spotify:local:Artist:Album:Song:200",
             "https://open.spotify.com/episode/0Q86acNRm6V9GYx55SXKwf"]
    pl = S.fetch_track_links(links, delay=0)
    assert [x.title for x in pl.tracks] == ["T", "Song"] and pl.failed == 1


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


def test_c286_pasted_links_appear_and_match_while_reading(demo, monkeypatch):  # noqa: F811
    """1.4.5 (C286) : les sons s'affichent (et sont cherchés) au fil de la lecture, pas seulement à la fin ;
    arrêter la tâche garde ce qui a été lu."""
    import threading

    from djsync.core import spotify as S
    from djsync.models import SpotifyPlaylist, SpotifyTrack

    gate = threading.Event()

    def fake(url, session=None, timeout=15):
        if url.endswith("0" * 18 + "0010"):            # le 11e lien attend : la lecture est « en cours »
            gate.wait(10)
        return SpotifyPlaylist(name="x", tracks=[SpotifyTrack(title="T" + url[-3:], artists=("A",))])

    monkeypatch.setattr(S, "fetch_spotify", fake)
    ctrl = demo.ctrl
    ctrl.spotify_links.delay = 0.0
    ctrl.spotify_links.batch_s = 0.0
    view = demo.views["import"]
    demo.show_view("import")
    view.url.setText("\n".join(f"spotify:track:{i:022d}" for i in range(30)))
    view.analyse()
    assert pump(demo, 10, lambda: len(view.matches) >= 10)              # déjà affichés, lecture pas finie
    assert view._stream["reading"] and view.sp_table.row("0") is not None
    assert pump(demo, 10, lambda: 0 in view._searched)                 # et déjà cherchés
    ctrl.spotify_links.stop()
    gate.set()
    assert pump(demo, 10, lambda: not view._stream["reading"])
    assert 10 <= len(view.matches) < 30 and len(view.playlist.tracks) == len(view.matches)
    assert [view.sp_table.row(str(i)) is not None for i in range(len(view.matches))] == [True] * len(view.matches)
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
    """1.4.5-rc.2 (C271) : « Message » est un type de remarque ; un seul bouton Envoyer ; pas d'infos techniques."""
    from djsync.core import feedback as fb

    sent = []
    monkeypatch.setattr(fb, "send", lambda payload, url=None: sent.append(payload))
    demo.show_view("feedback")
    view = demo.views["feedback"]
    assert not hasattr(view, "msg_text") and not hasattr(view, "send_message")   # plus de carte à part
    card = view.cards[0]
    assert view.with_info.isChecked()
    card.set_kind("message")
    assert not view.with_info.isChecked() and card.msg_hint.isVisibleTo(view)
    view.send()
    assert view.status.text() and not sent                          # vide : rien n'est envoyé
    card.text.setPlainText("I use it every weekend\nthanks")
    view.send()
    assert pump(demo, 5, lambda: sent)
    item = sent[0]["items"][0]
    assert item["kind"] == "comment" and item["title"] == "Message: I use it every weekend"
    assert sent[0]["log"] == "" and sent[0]["info"] == {"version": sent[0]["info"]["version"]}
    assert pump(demo, 2, lambda: not view.cards[0].text.toPlainText())
    assert view.with_info.isChecked()                                # nouveau formulaire : bug par défaut
    pump(demo, 0.3)
    assert view.send_box.parent() is view.cards[0].box and view.send_btn.isVisibleTo(view)      # C285
    assert not demo.errors


def test_c271_c285_mixed_remarks_send_box_under_last_card_and_logs_open(demo, monkeypatch):  # noqa: F811
    from djsync.core import feedback as fb

    demo.show_view("feedback")
    view = demo.views["feedback"]
    # 1.4.5-rc.3 (C285) : « Envoyer mon journal » toujours ouvert (plus de section « Test sur platines »)
    assert not hasattr(view, "toggle_decks") and view.logs_btn.isVisibleTo(view)
    # C285 : e-mail, infos et « Envoyer » en bas de la dernière remarque
    assert view.send_box.parent() is view.cards[0].box and view.send_btn.isVisibleTo(view)
    view.cards[0].set_kind("message")
    assert not view.with_info.isChecked()
    second = view.add_card()
    assert view.with_info.isChecked()                                # un bug avec : infos jointes
    assert view.send_box.parent() is second.box
    view.remove_card(second)
    assert not view.with_info.isChecked()
    assert view.send_box.parent() is view.cards[0].box
    pump(demo, 0.3)
    assert view.send_btn.isVisibleTo(view) and view.email is not None             # pas supprimée avec la carte
    p = fb.build_payload([fb.Remark("message", "Hi", "text"), fb.Remark("bug", "B", "x")], "", {}, "", "c")
    assert [i["title"] for i in p["items"]] == ["Message: Hi", "B"]
    assert "%5BMessage%5D" in fb.issue_url([fb.Remark("message", "", "Hello")], {})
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

"""1.4.5 : B137 (transfert : infos et analyse), C252–C255, C243–C246, C249, C250, C251, C256."""
from __future__ import annotations

import pytest

from djsync.db.transfer import copy_playlist

from .test_usb_library import usb  # noqa: F401 (fixture)
from .test_v050 import _wav, local, usb_lib  # noqa: F401 (fixtures)


# ------------------------------------------------------------------ B137 : transfert
def test_b137_year_genre_copied_and_unanalysed_track_analysed_on_arrival(usb_lib, local):  # noqa: F811
    usb_lib.analyze = False
    t = usb_lib.add_track(_wav(usb_lib.default_download_dir("DJ"), "Raw", bpm=128), "Raw", "DJ", "LP")
    assert not t.is_analysed and not t.bpm
    usb_lib.edit_track_metadata(t.content_id, year=2019, genre="House")
    pl = usb_lib.create_playlist("Set")
    usb_lib.add_to_playlist(pl.playlist_id, [t.content_id])

    res = copy_playlist(usb_lib, pl.playlist_id, local, analyze=True)
    got = local.get_playlist_tracks(res.playlist_id)[0]
    assert res.copied == 1 and got.is_analysed and got.bpm == pytest.approx(128, abs=1)
    assert got.year == 2019 and not res.to_analyse          # (la clé de test n'a pas de table genre)


def test_b137_without_analysis_setting_track_is_listed(usb_lib, local):  # noqa: F811
    usb_lib.analyze = False
    t = usb_lib.add_track(_wav(usb_lib.default_download_dir("DJ"), "Later"), "Later", "DJ")
    pl = usb_lib.create_playlist("Set 2")
    usb_lib.add_to_playlist(pl.playlist_id, [t.content_id])
    local.analyze = False
    res = copy_playlist(usb_lib, pl.playlist_id, local, analyze=False)
    got = local.get_playlist_tracks(res.playlist_id)[0]
    assert not got.is_analysed and res.to_analyse == [got.content_id]


# ------------------------------------------------------------------ C243–C246, C249 : usage
def test_c243_c246_daily_signal_and_crash_flag(tmp_path, monkeypatch):
    from djsync.core import usage as U

    monkeypatch.setattr(U, "platform_name", lambda: "linux")
    u = U.Usage(tmp_path)
    u.session_start()
    assert not u.crashed and (tmp_path / U.MARKER_FILE).exists()
    urls = []
    assert u.ping("1.4.5", "o/r", get=lambda url: urls.append(url) or 200, today="2026-12-07") == "usage-linux-new-ok.txt"
    assert urls == ["https://github.com/o/r/releases/download/v1.4.5/usage-linux-new-ok.txt"]
    assert u.ping("1.4.5", "o/r", get=lambda url: 200, today="2026-12-07") is None       # une fois par jour
    # session suivante sans fermeture propre : « crash », installation déjà vue : « back »
    u2 = U.Usage(tmp_path)
    u2.session_start()
    assert u2.crashed
    assert u2.ping("1.4.5", "o/r", get=lambda url: 200, today="2026-12-08") == "usage-linux-back-crash.txt"
    u2.session_end()
    u3 = U.Usage(tmp_path)
    u3.session_start()
    assert not u3.crashed
    assert u3.ping("1.4.5", "o/r", get=lambda url: 404, today="2026-12-09") is None and u3.due("2026-12-09")
    assert len(U.all_assets()) == 12 and len(set(U.all_assets())) == 12


def test_c243_disabled_from_sources_and_tests():
    from djsync.core import usage as U

    assert not U.enabled()


def test_c249_counters_are_kept_and_reported(tmp_path):
    from djsync.core import usage as U

    u = U.Usage(tmp_path)
    u.count("view.search")
    u.count("view.search")
    u.count("task.copy")
    u.flush()
    again = U.Usage(tmp_path)
    assert again.counters() == {"view.search": 2, "task.copy": 1}
    assert "task.copy 1" in again.report()[0] and "view.search 2" in again.report()[0]


# ------------------------------------------------------------------ B137 (spec) : note, couleur, label, commentaire
def test_b137_merged_comment_keeps_user_text_only_once():
    from djsync.db.transfer import merged_comment

    url = "https://www.youtube.com/watch?v=abcdefghijk"
    assert merged_comment(f"E7 long intro {url}", url) == f"{url} · long intro"
    assert merged_comment(f"E7 {url}", url) == url                       # rien de l'utilisateur
    assert merged_comment("long intro", f"{url} · long intro") == f"{url} · long intro"
    assert merged_comment("vocal", "") == "vocal"


def test_b137_rating_colour_label_comment_usb_to_local_and_back(usb_lib, local):  # noqa: F811
    usb_lib.analyze = False
    t = usb_lib.add_track(_wav(usb_lib.default_download_dir("DJ"), "Extras"), "Extras", "DJ",
                          source_url="https://www.youtube.com/watch?v=abcdefghijk")
    usb_lib.set_track_extras(t.content_id, rating=4, color=3, comment=t.comment + " long intro")
    pl = usb_lib.create_playlist("Extras")
    usb_lib.add_to_playlist(pl.playlist_id, [t.content_id])
    res = copy_playlist(usb_lib, pl.playlist_id, local, analyze=False)
    got = local.get_playlist_tracks(res.playlist_id)[0]
    assert (got.rating, got.color) == (4, 3)
    assert got.comment.endswith("long intro") and got.comment.count("long intro") == 1
    assert "youtube.com/watch?v=abcdefghijk" in got.comment

    local.set_track_extras(got.content_id, label="Defected", rating=5)
    assert local.track_details(got.content_id)["label"] == "Defected"
    pl2 = local.create_playlist("Back")
    local.add_to_playlist(pl2.playlist_id, [got.content_id])
    res2 = copy_playlist(local, pl2.playlist_id, usb_lib, analyze=False)
    back = usb_lib.get_playlist_tracks(res2.playlist_id)[0]
    assert back.color == 3 and back.rating in (4, 5) and back.comment.count("long intro") == 1


def test_b137_existing_values_at_arrival_are_kept(usb_lib, local):  # noqa: F811
    from djsync.db.transfer import _copy_info

    usb_lib.analyze = False
    local.analyze = False
    a = usb_lib.add_track(_wav(usb_lib.default_download_dir("DJ"), "Keep"), "Keep", "DJ")
    usb_lib.set_track_extras(a.content_id, rating=2, color=1)
    b = local.add_track(_wav(local.default_download_dir("DJ"), "Keep"), "Keep", "DJ")
    local.set_track_extras(b.content_id, rating=5, color=6)
    out = _copy_info(usb_lib, local, usb_lib.get_track(a.content_id), local.get_track(b.content_id))
    assert (out.rating, out.color) == (5, 6)


# ------------------------------------------------------------------ C256, puis C342 (« Contrôler la clé »)
def test_c256_ready_for_the_set_wording():
    from djsync.i18n import en, fr
    for key in ("set.button", "set.title", "home.act_prepare_sub", "task.set_check"):
        assert en.STRINGS[key] == "Check drive" or key == "task.set_check"
        assert "Prêt pour" not in fr.STRINGS[key]
    assert "Check drive" in en.STRINGS["tour.drive"]
    assert not [k for cat in (en, fr) for k, v in cat.STRINGS.items() if "for the set?" in v or "pour le set ?" in v]
    assert not [k for k, v in en.STRINGS.items() if " gig" in v.lower()]

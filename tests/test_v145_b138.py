"""1.4.5 (B138) : compteur `informationUpdateCount` vide ('') dans une clé exportée par Rekordbox ;
cues reportés écrits avant la suppression des doublons."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from djsync.db.errors import LibraryError
from djsync.ui.ctrl.library_ops import LibraryOpsMixin

from .test_usb_library import usb  # noqa: F401 (fixture)
from .test_v050 import _wav, usb_lib  # noqa: F401 (fixtures)


def _blank_counters(lib, cid: int) -> None:
    with lib._write() as conn:
        conn.execute("UPDATE content SET informationUpdateCount = '', analysisDataUpdateCount = '' "
                     "WHERE content_id = ?", (cid,))


def _count(lib, cid: int):
    return lib._read("SELECT informationUpdateCount FROM content WHERE content_id = ?", (cid,))[0][0]


def test_b138_blank_counter_does_not_break_edits(usb_lib):  # noqa: F811
    usb_lib.analyze = False
    t = usb_lib.add_track(_wav(usb_lib.default_download_dir("DJ"), "Blank"), "Blank", "DJ")
    cid = t.content_id

    _blank_counters(usb_lib, cid)
    assert usb_lib.update_track_metadata(cid, "New title", "New artist").title == "New title"
    assert _count(usb_lib, cid) == 1

    _blank_counters(usb_lib, cid)
    usb_lib.set_track_extras(cid, comment="hello")
    assert _count(usb_lib, cid) == 1

    _blank_counters(usb_lib, cid)
    usb_lib.edit_track_metadata(cid, year=2020)
    assert _count(usb_lib, cid) == 1

    _blank_counters(usb_lib, cid)
    assert usb_lib.complete_metadata(cid, {"isrc": "FRXXX2600001"}) is True
    assert _count(usb_lib, cid) == 1


def test_b138_merge_keeps_duplicates_when_cues_cannot_be_written(usb_lib):  # noqa: F811
    usb_lib.analyze = False
    d = usb_lib.default_download_dir("DJ")
    keep = usb_lib.add_track(_wav(d, "Keep"), "Song", "DJ")
    dup = usb_lib.add_track(_wav(d, "Dup"), "Song", "DJ")

    def fail(*_a, **_k):
        raise LibraryError("disk full")

    usb_lib.save_track_cues = fail
    fake = SimpleNamespace(_carry_cues=lambda lib, src, dst: ([], 0))
    run = LibraryOpsMixin._merge_job(fake, keep.content_id, [dup.content_id], None, None, dup.content_id, {})
    with pytest.raises(LibraryError):
        run(usb_lib)
    ids = {x.content_id for x in usb_lib.list_tracks()}
    assert dup.content_id in ids and keep.content_id in ids          # rien de supprimé

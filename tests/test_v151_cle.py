"""1.5.1 : B172 (textes alignés dans export.pdb), B173 (identité des sons), B175 (noms), C357 (veille)."""
from __future__ import annotations

import random
import struct
import types
from pathlib import Path

import pytest

from djsync.db.pdb import rows
from djsync.db.pdb import sync as pdb_sync
from djsync.db.pdb.database import PdbDatabase
from djsync.db.pdb.file import PAGE_SIZE, PdbFile
from djsync.db.pdb.format import T, encode_string, pad4

from .pdb_fixture import build_pdb
from .test_pdb_sync import make_usb, open_lib, pdb_of
from .test_usb_library import make_wav

REAL = Path(__file__).parent / "data" / "real_export.pdb"
LONG = "x" * 200


def _meta(n, artist="Médine", album="Été", title="Déjà vu", **kw):
    return rows.TrackMeta(path=f"/Contents/{artist}/{album}/{n} é.m4a", title=f"{title} {n}", artist=artist, album=album,
                          length=200, bpmx100=12800, file_size=5_000_000, bitrate=256, file_type=4,
                          date_added="2026-12-24", comment="https://www.youtube.com/watch?v=abc", **kw)


# ---- lignes telles que la 1.5.0 les écrivait (textes collés, identité du fichier de référence)
def _old_strings(fixed, strings):
    fx, body = bytearray(fixed), bytearray()
    for k, name in enumerate(rows.STR_NAMES):
        struct.pack_into("<H", fx, 0x5E + 2 * k, rows.TRACK_FIXED + len(body))
        body += encode_string(strings[name])
    return pad4(bytes(fx) + bytes(body))


class _OldWriter:
    def __init__(self):
        self.patch = pytest.MonkeyPatch()

    def on(self):
        build = rows.build_track

        def old_track(meta, *a, **kw):
            row = rows.read_track(build(meta, *a, **kw), 0)
            fx = bytearray(row["fixed"])
            struct.pack_into("<II", fx, 0x14, 12345, rows.LEGACY_MASTER_DB)
            return _old_strings(fx, row["strings"])

        self.patch.setattr(rows, "build_track", old_track)
        self.patch.setattr(rows, "build_artist", lambda i, name, shift: pad4(
            struct.pack("<HHIBB", 0x60, shift & 0xFFFF, i, 3, 0x0A) + encode_string(name)))
        self.patch.setattr(rows, "build_album", lambda i, a, name, shift: pad4(
            struct.pack("<HHIIIIBB", 0x80, shift & 0xFFFF, 0, a, i, 0, 3, 0x16) + encode_string(name)))

    def off(self):
        self.patch.undo()


@pytest.fixture
def old_writer():
    w = _OldWriter()
    w.on()
    yield w
    w.off()


def _identity(db, path):
    return struct.unpack_from("<II", db.track_row(path)["fixed"], 0x14)


def _off_grid(data):
    """Textes longs hors d'un multiple de 4, relus sans le code de détection de DJSync."""
    f, out = PdbFile(data), 0
    for ttype in (T.TRACKS, T.ARTISTS, T.ALBUMS):
        for p, _slot, off in f.iter_rows(ttype):
            pos = p * PAGE_SIZE + off
            if ttype == T.TRACKS:
                at = [struct.unpack_from("<H", f.data, pos + 0x5E + 2 * k)[0] for k in range(21)]
            else:
                at = [f.data[pos + (9 if ttype == T.ARTISTS else 0x15)]]
            out += sum(1 for o in at if o % 4 and f.data[pos + o] in (0x40, 0x90))
    return out


# ------------------------------------------------------------------ B172
def test_b172_rekordbox_never_leaves_a_long_text_off_the_grid():
    data = REAL.read_bytes()
    assert _off_grid(data) == 0 and PdbDatabase(data).misaligned == []


def test_b172_rows_of_rekordbox_come_out_byte_for_byte():
    """Artistes et albums d'un vrai export refaits par DJSync : mêmes octets, noms longs compris."""
    f = PdbFile(REAL.read_bytes())
    longs = 0
    for ttype, read, build in ((T.ARTISTS, rows.read_artist, lambda r, s: rows.build_artist(r["id"], r["name"], s)),
                               (T.ALBUMS, rows.read_album,
                                lambda r, s: rows.build_album(r["id"], r["artist_id"], r["name"], s))):
        for p, slot, off in f.iter_rows(ttype):
            pos = p * PAGE_SIZE + off
            row = read(f.data, pos)
            new = build(row, 0x20 * slot)
            assert bytes(f.data[pos:pos + len(new)]) == new
            longs += not row["name"].isascii()
    assert longs == 32


def test_b172_new_and_edited_rows_are_aligned():
    db = PdbDatabase(REAL.read_bytes(), allow_growth=True)
    for n in range(40):
        db.add_track(_meta(n, artist=f"Médine {n}", album=f"Été {n}", title=LONG[:n * 5] or "ß"))
    path = db.track_row(next(iter(db._tracks)))["path"]
    before = db.track_row(path)
    db.update_track(path, title="Où ça ? Là-bas", artist="Béné")
    after = db.track_row(path)
    assert after["title"] == "Où ça ? Là-bas"
    assert _identity(db, path) == struct.unpack_from("<II", before["fixed"], 0x14)
    assert {k: v for k, v in after["strings"].items() if k != "title"} == \
        {k: v for k, v in before["strings"].items() if k != "title"}
    new = db.to_bytes()
    assert _off_grid(new) == 0 and PdbDatabase(new).misaligned == []


@pytest.mark.parametrize("name", ["Abc", "é", "éa", "éab", "éabc", LONG])
def test_b172_artist_and_album_names_read_back(name):
    a, b = rows.build_artist(7, name, 0x40), rows.build_album(9, 7, name, 0x60)
    assert rows.read_artist(a, 0) == {"id": 7, "name": name, "aligned": True}
    assert rows.read_album(b, 0) == {"id": 9, "artist_id": 7, "name": name, "aligned": True}
    assert (a[9], b[0x15]) == ((0x0A, 0x16) if name == "Abc" else (0x0C, 0x18))
    assert rows.row_end(T.ARTISTS, a, 0) == len(a) and rows.row_end(T.ALBUMS, b, 0) == len(b)


def _old_key(n=60):
    """Clé écrite par la 1.5.0 : sons accentués, deux playlists."""
    rnd = random.Random(1)
    tracks = [_meta(i, artist=f"Médine{'x' * (i % 5)}", album=f"Été{'y' * (i % 7)}", title="é" * (1 + i % 9))
              for i in range(n)]
    paths = [m.path for m in tracks]
    playlists = {("Soirée",): rnd.sample(paths, n // 2), ("Set",): paths[: n // 3]}
    return tracks, playlists, build_pdb(tracks, playlists)


def test_b172_b173_old_key_is_repaired_once(old_writer):
    tracks, playlists, data = _old_key()
    old_writer.off()                                                     # à partir d'ici : le code actuel
    assert _off_grid(data) > 60
    target = pdb_sync.Target(tracks, [(p, False, t) for p, t in playlists.items()])
    db = PdbDatabase(data, allow_growth=True)
    ids = {m.path: db.track_row(m.path)["id"] for m in tracks}
    infos = {m.path: db.track_info(m.path) for m in tracks}
    p = pdb_sync.plan(db, target)
    assert p.realign == len(db.misaligned) and len(p.identities) == len(tracks) and not p.empty
    assert "to realign" in p.describe() and "wrong library id" in p.describe()
    pdb_sync.apply(db, p)
    new = db.to_bytes()                                                  # contrôles de l'écriture compris
    again = PdbDatabase(new)
    assert _off_grid(new) == 0 and db.summary.rows_realigned == p.realign and not db.summary.skipped
    assert {m.path: again.track_row(m.path)["id"] for m in tracks} == ids
    for m in tracks:
        assert _identity(again, m.path) == (0, 0)
        assert {**again.track_info(m.path), "master_db": 0} == {**infos[m.path], "master_db": 0}
    for path, wanted in playlists.items():
        assert again.playlist_tracks(path) == [t.casefold() for t in wanted]
    assert pdb_sync.plan(again, target).empty                            # deuxième ouverture : rien à écrire


def test_b172_no_room_leaves_the_row_and_the_rest_goes_on(old_writer):
    tracks, playlists, data = _old_key()
    old_writer.off()
    db = PdbDatabase(data, allow_growth=False)                           # agrandissement coupé dans les réglages
    total = len(db.misaligned)
    pdb_sync.apply(db, pdb_sync.plan(db, pdb_sync.Target(tracks, [(k, False, v) for k, v in playlists.items()])))
    left = PdbDatabase(db.to_bytes())
    assert db.summary.rows_realigned + len(left.misaligned) == total and db.summary.rows_realigned > 0
    assert left.track_count == len(tracks)
    assert left.playlist_tracks(("Set",)) == [t.casefold() for t in playlists[("Set",)]]


# ------------------------------------------------------------------ B173
def test_b173_identity_comes_from_the_library():
    native = _meta(1, master_id=441210509, master_db=1912725212)
    db = PdbDatabase(build_pdb([_meta(0)], {}), allow_growth=True)
    db.add_track(native)
    assert _identity(db, native.path) == (441210509, 1912725212)
    # une ligne de Rekordbox n'est jamais touchée, même si exportLibrary.db dit autre chose
    other = _meta(1, master_id=5, master_db=6)
    assert pdb_sync.plan(db, pdb_sync.Target([_meta(0), other], [])).identities == []


def test_b173_the_reference_library_keeps_its_own_tracks(old_writer):
    """100627518 est un vrai identifiant : dans cette bibliothèque, les sons de Rekordbox le gardent."""
    mine = _meta(1, master_id=77, master_db=rows.LEGACY_MASTER_DB)
    data = build_pdb([mine, _meta(2)], {})
    old_writer.off()
    p = pdb_sync.plan(PdbDatabase(data), pdb_sync.Target([mine, _meta(2)], []))
    assert [m.path for m in p.identities] == [_meta(2).path]


def test_b172_b173_opening_an_old_drive(tmp_path, old_writer):
    usb = make_usb(tmp_path)
    with open_lib(usb, analyze=False) as lib:
        a = lib.add_track(make_wav(lib, "Médine", "é"), "Déjà vu", "Médine", "Été", None, [1])
        b = lib.add_track(make_wav(lib, "Médine", "è"), "Là", "Médine", "Été", None, [1])
        with lib._write() as conn:                                       # analysé par la 1.5.0, et un son de Rekordbox
            conn.execute("UPDATE content SET analysisDataFilePath = '/PIONEER/USBANLZ/P001/00000001/ANLZ0000.DAT', "
                         "contentLink = NULL, analysedBits = NULL WHERE content_id = ?", (a.content_id,))
            conn.execute("UPDATE content SET masterDbId = 1912725212, masterContentId = 42, contentLink = 256 "
                         "WHERE content_id = ?", (b.content_id,))
    old_writer.off()
    pdb_path = usb / "PIONEER" / "rekordbox" / "export.pdb"
    assert _off_grid(pdb_path.read_bytes())
    with open_lib(usb, analyze=False) as lib:
        status = lib.pdb_status()
        assert status.state == "stale" and status.changed_tracks
        lib.pdb_catch_up()
        assert lib.fill_analysed_columns() == 1 and lib.fill_analysed_columns() == 0
        assert lib.pdb_status().state == "ok"
        assert lib._read("SELECT contentLink, analysedBits, masterDbId FROM content WHERE content_id = ?",
                         (a.content_id,)) == [(0xC0700, 41, None)]
        assert lib._read("SELECT contentLink, analysedBits FROM content WHERE content_id = ?",
                         (b.content_id,)) == [(256, None)]                # son de Rekordbox : laissé
    pdb = pdb_of(usb)
    assert _off_grid(pdb_path.read_bytes()) == 0
    assert _identity(pdb, a.path) == (0, 0) and _identity(pdb, b.path) == (42, 1912725212)
    stamp = pdb_path.stat().st_mtime_ns
    with open_lib(usb, analyze=False) as lib:
        assert lib.pdb_status().state == "ok"
    assert pdb_path.stat().st_mtime_ns == stamp                          # rien de réécrit


def test_b173_a_read_only_drive_is_left_alone(tmp_path):
    usb = make_usb(tmp_path)
    with open_lib(usb, read_only=True) as lib:
        assert lib.fill_analysed_columns() == 0


# ------------------------------------------------------------------ B175
@pytest.mark.parametrize("name, wanted", [
    ("AUX", "_AUX"), ("con", "_con"), ("Nul.live", "_Nul.live"), ("COM1", "_COM1"), ("lpt9 ", "_lpt9"),
    ("Aux Champs", "Aux Champs"), ("Conrad", "Conrad"), ("COM10", "COM10"), ("AC/DC", "AC_DC"), ("...", ""),
    ("é" * 9 + " suite", "é" * 9)])
def test_b175_names_windows_accepts(name, wanted):
    from djsync.core.filenames import safe_component

    assert safe_component(name, 10) == wanted


def test_b175_used_for_folders_and_files():
    from djsync.core.downloader import sanitize_filename
    from djsync.core.importer import _safe
    from djsync.db.library.common import _safe_name

    assert _safe_name("Aux", "x") == "_Aux" and _safe_name("a" * 99 + " b", "x") == "a" * 99
    assert _safe("NUL", "x") == "_NUL" and _safe(None, "x") == "x"
    assert sanitize_filename("") == "sans_titre" and sanitize_filename("a" * 149 + " b") == "a" * 149


# ------------------------------------------------------------------ C357
def test_c357_windows_and_mac_calls(monkeypatch):
    import ctypes

    from djsync.core import awake

    calls = []
    kernel = types.SimpleNamespace(SetThreadExecutionState=lambda v: calls.append(v.value) or 1)
    monkeypatch.setattr(ctypes, "windll", types.SimpleNamespace(kernel32=kernel), raising=False)
    k = awake.KeepAwake("win32")
    for wanted in (True, True, False, False):
        k.set(wanted)
    assert calls == [0x80000001, 0x80000000]                             # un seul appel par changement
    started = []

    class Proc:
        def __init__(self, args, **_kw):
            started.append(args)

        def terminate(self):
            started.append("stop")

        def wait(self, timeout=None):
            return 0

    monkeypatch.setattr(awake.subprocess, "Popen", Proc)
    k = awake.KeepAwake("darwin")
    k.set(True)
    k.set(False)
    assert started[0][:3] == ["/usr/bin/caffeinate", "-i", "-w"] and started[1] == "stop"

    def absent(*_a, **_kw):
        raise OSError("absent")

    monkeypatch.setattr(awake.subprocess, "Popen", absent)
    awake.KeepAwake("darwin").set(True)                                  # jamais d'erreur
    awake.KeepAwake("linux").set(True)


def test_c357_awake_while_a_task_moves():
    from djsync.ui.controller import AppController
    from djsync.ui.tasks import TaskRegistry

    seen = []
    ctrl = types.SimpleNamespace(tasks=TaskRegistry(), awake=types.SimpleNamespace(set=seen.append))
    ctrl.tasks.on_change(lambda: AppController._hold_sleep(ctrl))
    a = ctrl.tasks.start("copy", "task.copy", can_pause=True, pause=lambda: None, resume=lambda: None)
    b = ctrl.tasks.start("dup", "task.duplicates")
    b.finish()
    assert seen[-1] is True
    ctrl.tasks.pause("copy")
    assert seen[-1] is False                                             # tout est en pause : veille permise
    ctrl.tasks.resume("copy")
    assert seen[-1] is True
    a.finish()
    assert seen[-1] is False

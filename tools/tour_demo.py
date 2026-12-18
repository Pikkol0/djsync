"""OUTIL DE DÉVELOPPEMENT : données de démonstration des vidéos 1.4.5 (V01).

Clé « DEMO » (~53 sons, artistes et titres inventés, playlists du storyboard), clé vierge « EMPTY », et
bibliothèque de l'ordinateur (40 sons, playlist « Records to USB » notée et colorée). Aucun réseau.
Certains sons ont un vrai son de synthèse (formes d'onde, grille, doublons, qualité) ; les autres sont des
fichiers courts dont le BPM et la tonalité sont écrits directement dans la base.
"""
from __future__ import annotations

import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DATA_VERSION = 2                    # à changer quand build_usb / build_local changent (cache des données)
# (titre, artiste, bpm, tonalité, genre, année)
WARMUP = [
    ("Low Sun", "Mira Vale", 118, "Am", "Deep House", 2024), ("Paper Boats", "Odessa Lane", 119, "Em", "Deep House", 2023),
    ("Glass Garden", "Teo Marlow", 120, "C", "Deep House", 2025), ("Soft Focus", "Lune Atlas", 120, "Dm", "Deep House", 2022),
    ("Harbour Lights", "Ines Moreau", 121, "G", "House", 2024), ("Velvet Hours", "Kofi Brandt", 121, "Bbm", "House", 2023),
    ("Morning Static", "Sora Wilde", 122, "F", "House", 2025), ("Lantern", "Nadia Quill", 122, "Gm", "House", 2021),
    ("Slow Tide", "Arlo Finch", 122, "Am", "Deep House", 2024), ("Open Window", "Mira Vale", 123, "Em", "House", 2025),
    ("Sundial", "June Okafor", 123, "D", "House", 2023), ("Blue Hour", "Leon Varga", 124, "Bm", "House", 2024),
]
PEAK = [
    ("Static Bloom", "Kai Moreno", 126, "F#m", "Tech House", 2025), ("Night Engine", "Vera Kask", 126, "Am", "Tech House", 2024),
    ("Pressure Point", "Duo Halcyon", 127, "Gm", "Tech House", 2025), ("Concrete Waves", "Rafa Lind", 127, "Cm", "Techno", 2023),
    ("Afterburn", "Mika Stone", 128, "Fm", "Tech House", 2024), ("Signal Fire", "Tess Arden", 128, "Dm", "Techno", 2025),
    ("Pulse Theory", "Kai Moreno", 128, "Em", "Tech House", 2022), ("Red Room", "Olu Bassey", 129, "Am", "Techno", 2024),
    ("Hyperlane", "Vera Kask", 129, "Bbm", "Techno", 2025), ("Iron Lung", "Nils Ward", 130, "C#m", "Techno", 2023),
    ("Tidal Room (Live)", "Sauvé", 124, "Am", "House", 2025), ("Gravity Well", "Duo Halcyon", 130, "Gm", "Techno", 2024),
    ("Strobe Logic", "Rafa Lind", 131, "Fm", "Techno", 2025), ("Breakline", "Mika Stone", 132, "Cm", "Techno", 2022),
    ("Last Train", "Tess Arden", 132, "Am", "Techno", 2024),
]
AFRO = [
    ("Kalimba Road", "Ayo Lagos", 118, "Am", "Afro House", 2025), ("Sand Drums", "Zuri Kamau", 119, "Dm", "Afro House", 2024),
    ("Coastline", "Ayo Lagos", 120, "Em", "Afro House", 2023), ("Mama Sun", "Bayo Ekene", 120, "Gm", "Afro House", 2025),
    ("Red Earth", "Zuri Kamau", 121, "Cm", "Afro House", 2024), ("Firefly Dance", "Lindiwe Mo", 121, "Fm", "Afro House", 2022),
    ("Ubuntu Groove", "Bayo Ekene", 122, "Am", "Afro House", 2025),
    ("Savanna Nights", "Lindiwe Mo", 122, "Dm", "Afro House", 2025), ("River Song", "Ayo Lagos", 120, "Em", "Afro House", 2025),
    ("Golden Dust", "Zuri Kamau", 121, "Am", "Afro House", 2025),
]
CLOSING = [
    ("Afterglow", "Nova Kale", 116, "Em", "Melodic House", 2024), ("Midnight Lines", "Nova Kale", 118, "Am", "Melodic House", 2025),
    ("Long Way Home", "Iris Okoye", 118, "Dm", "Melodic House", 2023), ("Quiet Storm", "Leon Varga", 115, "Bm", "Melodic House", 2024),
    ("Dawn Chorus", "Sora Wilde", 112, "G", "Downtempo", 2022), ("Silver Lining", "Iris Okoye", 110, "C", "Downtempo", 2025),
    ("Echo Valley", "Arlo Finch", 108, "Am", "Downtempo", 2024), ("Echo Valley", "Arlo Finch", 108, "Am", "Downtempo", 2024),
]
# titres « sales » (Uniformiser) : (titre, artiste)
TO_CLEAN = [
    ("Nova Kale - Northern Glow (Official Video) [a1B2c3D4e5F]", ""),
    ("Sauvé - Tidal Room feat. Ines Moreau (Lyrics)", "Sauvé Official"),
    ("Kofi Brandt – Weekend Fire | Official Audio", "Kofi Brandt - Topic"),
    ("Moonwalk Disco (Extended Mix) [Z9y8X7w6V5u]", ""),
    ("Lune Atlas — Velour (Visualizer)", "LuneAtlasMusic"),
    ("Glass Garden", "Teo Marlow"),
]
LOW = [("Old Rip", "Kofi Brandt", 124, "Gm", "House", 2019), ("Phone Upload", "June Okafor", 122, "Dm", "House", 2020)]

# sons avec un vrai son de synthèse : (titre) -> (bpm, premier temps, durée, accords, mineurs, bpm de fin)
REAL = {
    "Tidal Room (Live)": (122.0, 0.25, 100, ("A", "F", "E", "A"), (1, 0, 0, 1), 128.0),
    "Echo Valley": (108.0, 0.35, 92, ("A", "F", "E", "A"), (1, 0, 0, 1), None),
}
UNANALYSED = {"Kalimba Road", "Sand Drums", "Coastline"}
LIVE_SONG = (124.0, 0.36, 96, ("C", "Ab", "G", "C"), (1, 0, 0, 1), None)   # son demandé en live / téléchargé

# bibliothèque de l'ordinateur : 36 sons + « Records to USB »
LOCAL = [(f"{t} (Club Edit)", a, b, k, g, y) for t, a, b, k, g, y in (WARMUP + PEAK)[:36 - 4]]
RECORDS = [
    ("Neon Rain", "Ines Moreau", 124, "Am", "House", 2025, dict(rating=4, color=1, label="Demo Records", comment="long intro")),
    ("Copper Sky", "Olu Bassey", 126, "Dm", "Tech House", 2024, dict(rating=4, color=1, label="Demo Records", comment="long intro")),
    ("First Light", "Nadia Quill", 122, "Em", "House", 2025, None),
    ("Hollow Moon", "Teo Marlow", 120, "Gm", "Deep House", 2025, None),
]
RECORDS_REAL = {"First Light": (122.0, 0.34, 90, ("E", "C", "B", "E"), (1, 0, 0, 1), None),
                "Hollow Moon": (120.0, 0.28, 90, ("G", "Eb", "D", "G"), (1, 0, 0, 1), None)}


NOTES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
ALIAS = {"Db": "C#", "D#": "Eb", "Gb": "F#", "G#": "Ab", "A#": "Bb", "Cb": "B"}


def spec_for(title: str, bpm: float, key: Optional[str], n: int, bpm_end: Optional[float] = None) -> tuple:
    """Son de synthèse dans la tonalité voulue : i-VI-V-i en mineur, I-IV-V-I en majeur."""
    key = key or "Am"
    minor = key.endswith("m")
    root = ALIAS.get(key.rstrip("m"), key.rstrip("m"))
    r = NOTES.index(root)
    if minor:
        chords = (root, NOTES[(r + 8) % 12], NOTES[(r + 7) % 12], root)
        minors = (1, 0, 0, 1)
    else:
        chords = (root, NOTES[(r + 5) % 12], NOTES[(r + 7) % 12], root)
        minors = (0, 0, 0, 0)
    first = 0.2 + (n * 0.137) % 0.3
    return (float(bpm), first, 80 + (n * 7) % 30, chords, minors, bpm_end)


def _silent(path: Path, seconds: int = 3) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(8000)
        w.writeframes(struct.pack("<h", 0) * 8000 * seconds)
    return path


def synth(path: Path, spec: tuple, fmt: str = "wav", bitrate: str = "") -> Path:
    from tests.audio_fixture import song, write_wav

    bpm, first, dur, chords, minors, bpm_end = spec
    y = song(bpm, first, dur, chords, minors, bpm_end=bpm_end)
    if fmt == "wav":
        return write_wav(path, y)
    tmp = write_wav(path.with_suffix(".tmp.wav"), y)
    codec = ["-c:a", "libmp3lame"] if fmt == "mp3" else ["-c:a", "aac"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), *codec, "-b:a", bitrate or "128k", str(path)],
                   check=True)
    tmp.unlink()
    return path


def _set_bpm_key(lib: Any, content_id: int, bpm: float, key: Optional[str], length: int) -> None:
    with lib._write() as conn:
        kid = None
        if key:
            row = conn.execute("SELECT key_id FROM key WHERE name = ?", (key,)).fetchone()
            kid = row[0] if row else conn.execute("INSERT INTO key (name) VALUES (?)", (key,)).lastrowid
        conn.execute("UPDATE content SET bpmx100 = ?, key_id = ?, length = ? WHERE content_id = ?",
                     (int(bpm * 100), kid, length, content_id))


def build_usb(base: Path) -> Tuple[Path, Path]:
    """Clé DEMO remplie et clé EMPTY vierge."""
    import djsync.db.blank_key as blank_key
    from djsync.db import RekordboxUsbLibrary, drive_from_letter

    blank_key._is_system_disk = lambda root: False
    empty = base / "EMPTY"
    empty.mkdir(parents=True)
    usb = base / "DEMO"
    usb.mkdir(parents=True)
    blank_key.prepare_drive(usb, filesystem="FAT32")
    playlists = [("Warm-up", WARMUP, ""), ("Peak time", PEAK, ""), ("Afro house", AFRO, ""), ("Closing", CLOSING, ""),
                 ("To clean", [(t, a, 0, None, "", 0) for t, a in TO_CLEAN], "Gigs"),
                 ("Low quality", LOW, "Gigs")]
    with RekordboxUsbLibrary(drive_from_letter(str(usb)), analyze=False, artwork=False) as lib:
        folder = lib.create_folder("Gigs")
        n = 0
        for name, rows, parent in playlists:
            pid = lib.create_playlist(name, folder.playlist_id if parent else 0).playlist_id
            seen: Dict[str, int] = {}
            for title, artist, bpm, key, genre, year in rows:
                n += 1
                d = lib.default_download_dir(artist or "Unknown", None)
                d.mkdir(parents=True, exist_ok=True)
                safe = "".join(c for c in f"{artist} - {title}" if c.isalnum() or c in " -()_.").strip()
                dup = title in seen
                seen[title] = 1
                spec = REAL.get(title) or spec_for(title, bpm or 122, key, n)
                if name == "To clean":
                    spec = spec_for(title, 120 + n % 6, "Am", n)
                if name == "Low quality" and spec:
                    ext, fmt, br = (".mp3", "mp3", "128k") if title == "Old Rip" else (".m4a", "m4a", "128k")
                    f = synth(d / f"{safe}{ext}", spec, fmt, br)
                elif spec:
                    f = synth(d / f"{safe}{' (2)' if dup else ''}.wav", spec)
                else:
                    f = _silent(d / f"{safe}.wav")
                meta = {"genre": genre, "year": year} if genre else None
                analyse = title not in UNANALYSED
                lib.analyze = analyse
                t = lib.add_track(f, title, artist, None, None, [pid], meta=meta)
        lib.analyze = False
        try:
            lib.pdb_catch_up()
        except Exception as exc:  # noqa: BLE001
            print("pdb catch-up:", exc)
    return usb, empty


def build_local(base: Path) -> Tuple[Path, Path]:
    """Bibliothèque Rekordbox de l'ordinateur (copie de la base de test, puis nos sons)."""
    from djsync.db.local_library import LocalRekordbox, LocalRekordboxLibrary

    db_dir = base / "Pioneer" / "rekordbox"
    db_dir.mkdir(parents=True)
    for f in (ROOT / "tests" / "data" / "rekordbox6").glob("*"):
        if f.suffix != ".md":
            shutil.copy(f, db_dir / f.name)
    music = base / "Music"
    music.mkdir()
    target = LocalRekordbox(db_dir, music, "Rekordbox")
    with LocalRekordboxLibrary(target, analyze=False, artwork=False) as lib:
        for t in list(lib.list_tracks()):                 # base de test : on repart d'une collection vide
            try:
                lib.delete_tracks([t.content_id]) if hasattr(lib, "delete_tracks") else None
            except Exception:  # noqa: BLE001
                pass
        for p in list(getattr(lib, "list_playlists", lambda: [])()):
            try:
                lib.delete_playlist(p.playlist_id)
            except Exception:  # noqa: BLE001
                pass
        lib.analyze = True
        for i, (title, artist, bpm, key, genre, year) in enumerate(LOCAL):
            f = synth(music / artist / f"{artist} - {title}.wav", spec_for(title, bpm, key, 60 + i))
            lib.add_track(f, title, artist, None, None, [], meta={"genre": genre, "year": year})
        pid = lib.create_playlist("Records to USB").playlist_id
        for title, artist, bpm, key, genre, year, extras in RECORDS:
            spec = RECORDS_REAL.get(title)
            lib.analyze = not spec
            f = synth(music / artist / f"{artist} - {title}.wav", spec or spec_for(title, bpm, key, 99))
            t = lib.add_track(f, title, artist, None, None, [pid], meta={"genre": genre, "year": year})
            if extras:
                lib.set_track_extras(t.content_id, **extras)
        lib.analyze = False
    return db_dir, music


def live_song(path: Path) -> Path:
    return synth(path, LIVE_SONG)


if __name__ == "__main__":
    import tempfile

    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="djsync_demo_"))
    print(build_usb(out), build_local(out))


# ============================================================================ appli de tournage
def cached_data(base: Path) -> Tuple[Path, Path, Path, Path, Path]:
    """Données construites une fois (~4 min), puis recopiées à l'identique au même endroit (les chemins
    absolus de la base de l'ordinateur restent justes). Cache refait si ce fichier change."""
    import hashlib

    digest = hashlib.md5(repr((DATA_VERSION, WARMUP, PEAK, AFRO, CLOSING, TO_CLEAN, LOW, REAL, LOCAL, RECORDS,
                               LIVE_SONG)).encode()).hexdigest()[:10]
    pristine = Path.home() / ".cache" / f"djsync_tour_{digest}"
    if base.exists():
        shutil.rmtree(base)
    if pristine.is_dir():
        shutil.copytree(pristine, base, symlinks=True)
    else:
        base.mkdir(parents=True)
        build_usb(base)
        build_local(base)
        live_song(base / "live_song.wav")
        tmp = pristine.with_suffix(".tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.copytree(base, tmp, symlinks=True, ignore=shutil.ignore_patterns("home"))
        tmp.rename(pristine)
    return base / "DEMO", base / "EMPTY", base / "Pioneer" / "rekordbox", base / "Music", base / "live_song.wav"


THEMES = {"midnight": ("indigo", "oled", "lilac"), "night": ("navy", "dark", "sky"),
          "neon": ("default", "oled", "neon_green"), "default": ("default", "dark", "violet_light"),
          "liquid": ("ios", "dark", "violet")}       # 1.5.0 : apparence d'une installation neuve (Settings.NEW_INSTALL_LOOK)
STYLES = {"liquid": "ios"}                          # thème -> style d'interface (sinon celui des réglages)


def build_app(base: Path, size: Tuple[int, int], zoom: int = 125, theme: str = "midnight", lang: str = "en",
              fresh: bool = False) -> Tuple[Any, Dict[str, Any]]:
    """DJSyncApp hors écran sur les données de démo. `fresh` : premier lancement (écran de bienvenue),
    seule la clé EMPTY est branchée. Renvoie (fenêtre, contexte : chemins, lecteurs)."""
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("DJSYNC_AUDIO_NULL", "1")
    os.environ["DJSYNC_HOME"] = str(base / "home")
    usb, empty, db_dir, music, live = cached_data(base)

    import djsync.core.engine as engine
    import djsync.db.blank_key as blank_key
    import djsync.db.local_library as local_library
    import djsync.db.usb as usb_mod
    import djsync.ui.controller as controller
    from djsync.db import UsbDrive
    from djsync.settings import Settings

    ctx: Dict[str, Any] = {"usb": usb, "empty": empty, "db_dir": db_dir, "music": music, "live": live,
                           "mounted": [(empty, "EMPTY")] if fresh else [(usb, "DEMO")]}

    def drives() -> List[Any]:
        return [UsbDrive(root=r, label=n) for r, n in ctx["mounted"]
                if (r / "PIONEER" / "rekordbox" / "exportLibrary.db").is_file()]

    def unprepared() -> List[Any]:
        from djsync.db.usb import UnpreparedDrive

        return [UnpreparedDrive(UsbDrive(root=r, label=n), "blank", "FAT32") for r, n in ctx["mounted"]
                if not (r / "PIONEER").exists()]

    controller.find_usb_drives = drives
    controller.find_unprepared_drives = unprepared
    usb_mod.find_unprepared_drives = unprepared        # relu par « Prepare this drive » au moment d'écrire
    controller.eject_volume = lambda root: True
    engine.latest = lambda fetch=None: engine.Release(engine.current_version(), {})
    usb_mod.drive_filesystem = lambda root: "FAT32"
    blank_key._is_system_disk = lambda root: False
    blank_key.drive_filesystem = lambda root: "FAT32"
    local_library.rekordbox_running = lambda: False
    import tour_service

    controller.MusicService = tour_service.make_service(live)
    tour_service.patch_network()

    from djsync.ui.app import DJSyncApp
    from djsync.ui import theme as theme_mod

    settings = Settings()
    settings.language = lang
    settings.zoom = zoom
    settings.background, settings.brightness, settings.theme = THEMES[theme]
    if theme in STYLES:
        settings.ui_style = STYLES[theme]
    settings.local_db_dir, settings.local_music_dir = str(db_dir), str(music)
    settings.active_drive = "" if fresh else str(usb)
    settings.tour_state = "never"
    settings.live_guide_done = True
    settings.light_mode = "off"
    settings.welcome_done = not fresh
    settings.first_run = fresh
    settings.maximized = False
    settings.geometry = "demo"
    app = DJSyncApp(settings)
    app.reveal()
    app.showNormal()
    app.resize(*size)
    ctx["accent"] = getattr(theme_mod, "ACCENT", "#B388FF")
    return app, ctx

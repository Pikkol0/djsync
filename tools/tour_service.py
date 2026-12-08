"""OUTIL DE DÉVELOPPEMENT : faux réseau des vidéos 1.4.5 (V01). Recherche, téléchargements, Spotify,
Deezer et pochettes répondent avec des artistes inventés ; rien ne sort de la machine."""
from __future__ import annotations

import hashlib
import io
import shutil
import time
from pathlib import Path
from typing import Any, Dict, List

FIRST = ["Mira", "Odessa", "Teo", "Lune", "Ines", "Kofi", "Sora", "Nadia", "Arlo", "June", "Leon", "Kai", "Vera",
         "Rafa", "Mika", "Tess", "Olu", "Nils", "Ayo", "Zuri", "Bayo", "Iris", "Nova", "Elio", "Maya"]
LAST = ["Vale", "Lane", "Marlow", "Atlas", "Moreau", "Brandt", "Wilde", "Quill", "Finch", "Okafor", "Varga", "Moreno",
        "Kask", "Lind", "Stone", "Arden", "Bassey", "Ward", "Lagos", "Kamau", "Ekene", "Okoye", "Kale", "Ruiz", "Sol"]
WORDS = ["Night", "Golden", "Echo", "Velvet", "Neon", "River", "Glass", "Silver", "Ocean", "Paper", "Static", "Hollow",
         "Copper", "Lunar", "Amber", "Crystal", "Desert", "Electric", "Midnight", "Shadow"]
NOUNS = ["Drive", "Garden", "Lights", "Waves", "Room", "Tide", "Bloom", "Signal", "Hours", "Heart", "Motion", "Dust",
         "Fire", "Lines", "Sky", "Rain", "Road", "Dream", "Theory", "Echoes"]


def spotify_names(n: int = 120) -> List[tuple]:
    out = []
    for i in range(n):
        a = f"{FIRST[i % len(FIRST)]} {LAST[(i * 7) % len(LAST)]}"
        t = f"{WORDS[(i * 3) % len(WORDS)]} {NOUNS[(i * 11) % len(NOUNS)]}"
        out.append((t, a, 180 + (i * 13) % 140))
    return out


SPOTIFY = spotify_names()
DL_STEP = 0.05                     # pause par pas de 9 % (chapitre Downloads : plus lent, pour voir la file)
# Recherche (fausse YouTube Music) : quelques familles de résultats selon les mots tapés
RESULTS = {
    "mira vale": [("Mira Vale", "Low Sun", 334, "song"), ("Mira Vale", "Open Window", 362, "song"),
                  ("Mira Vale", "Low Sun (Extended Mix)", 412, "song"), ("Mira Vale", "Low Sun (Live at Dockside)", 451, "video"),
                  ("Mira Vale & Teo Marlow", "Glasshouse", 298, "song"), ("Mira Vale", "Weightless", 341, "song")],
    "moonwalk disco": [("Disco Pilots", "Moonwalk Disco (Extended Mix)", 318, "song"),
                       ("Disco Pilots", "Moonwalk Disco", 215, "song")],
}


def results_for(query: str) -> List[tuple]:
    q = query.lower().strip()
    for k, v in RESULTS.items():
        if k in q or q in k:
            return v
    words = query.title()
    return [("Nova Kale", f"{words}", 301, "song"), ("Nova Kale", f"{words} (Extended Mix)", 389, "song"),
            ("Leon Varga", f"{words} (Remix)", 342, "song"), ("Nova Kale", f"{words} (Live Session)", 412, "video")]


def make_service(audio: Path) -> Any:
    from djsync.core.service import MusicService
    from djsync.models import (Candidate, DownloadedTrack, DownloadProgress, ResolvedUrl, SearchMode, SpotifyPlaylist,
                               SpotifyTrack, TrackResult, UrlKind)

    class TourService(MusicService):
        def search(self, query, limit=20, mode=SearchMode.ALL, exclude=None, **kw):
            time.sleep(0.35)
            out = []
            for i, (artist, title, d, kind) in enumerate(results_for(query)):
                vid = "v" + hashlib.md5(f"{artist}{title}".encode()).hexdigest()[:10]
                out.append(TrackResult(video_id=vid, title=title, artist=artist, duration_seconds=d,
                                       result_type=kind, views=None if kind == "song" else 182_000 * (i + 1)))
            return self.annotate(out)

        def fetch_views(self, video_id):
            return 1_250_000

        def fetch_spotify(self, url):
            time.sleep(0.6)
            tracks = [SpotifyTrack(t, (a,), None, d) for t, a, d in SPOTIFY[:100]]
            return SpotifyPlaylist(name="DJSync demo 120", tracks=tracks, source_url=url, truncated=True, total=120)

        def match_spotify(self, source, per_type=5):
            time.sleep(0.05)
            vid = "s" + hashlib.md5(source.title.encode()).hexdigest()[:10]
            song = TrackResult(video_id=vid, title=source.title, artist=source.artist,
                               duration_seconds=source.duration_seconds + 1)
            video = TrackResult(video_id=vid[:-1] + "v", title=f"{source.title} (Official Video)", artist=source.artist,
                                duration_seconds=source.duration_seconds + 14, result_type="video")
            return [Candidate(song, 66.0 if source.title.endswith("Dust") else 94.0), Candidate(video, 71.0)]

        def resolve_direct(self, url, start=1):
            time.sleep(0.5)
            names = [("Ayo Lagos", "Kalimba Road (Free Download)", 312), ("Zuri Kamau", "Sand Drums", 344),
                     ("Bayo Ekene", "Mama Sun", 298), ("Lindiwe Mo", "Firefly Dance", 365),
                     ("Ayo Lagos", "Coastline (Edit)", 287), ("Zuri Kamau", "Red Earth", 331)]
            tracks = [TrackResult(video_id=f"sc{i}", title=t, artist=a, duration_seconds=d)
                      for i, (a, t, d) in enumerate(names)]
            kind = getattr(UrlKind, "SOUNDCLOUD", None) or list(UrlKind)[0]
            return ResolvedUrl(kind=kind, name="Afro selections", tracks=tracks, source_url=url, is_playlist=True,
                               total=len(tracks))

        def download(self, track, dest_dir, on_progress=None, tag=True):
            for p in range(0, 101, 9):
                if on_progress:
                    on_progress(DownloadProgress("downloading", float(p), ""))
                time.sleep(DL_STEP)
            if on_progress:
                on_progress(DownloadProgress("tagging", 100.0, ""))
            dest = Path(dest_dir)
            dest.mkdir(parents=True, exist_ok=True)
            safe = "".join(c for c in f"{track.artist} - {track.title}" if c.isalnum() or c in " -()_.").strip()
            path = dest / f"{safe}.wav"
            import tour_demo

            n = int(hashlib.md5(track.title.encode()).hexdigest()[:4], 16)
            keys = ["Am", "Em", "Dm", "Gm", "C", "F", "G", "Bbm", "F#m", "Cm"]
            tour_demo.synth(path, tour_demo.spec_for(track.title, 118 + n % 12, keys[n % len(keys)], n))
            return DownloadedTrack(track, str(path))

    return TourService


# ============================================================================ Deezer, pochettes, signaux
CATALOGUE = {  # (titre, artiste principal) -> fiche Deezer inventée
    "northern glow": dict(id=901, title="Northern Glow", artist="Nova Kale", contributors=[], album="Northern Glow EP",
                          genre="Melodic House", label="Aurora Tapes", date="2025-03-14", n=1),
    "tidal room": dict(id=902, title="Tidal Room", artist="Sauvé", contributors=["Ines Moreau"], album="Tidal Room",
                       genre="House", label="Harbour Music", date="2025-06-06", n=1),
    "weekend fire": dict(id=903, title="Weekend Fire", artist="Kofi Brandt", contributors=[], album="Weekend Fire",
                         genre="House", label="Brandt Records", date="2024-09-20", n=1),
    "velour": dict(id=904, title="Velour", artist="Lune Atlas", contributors=[], album="Soft Machines",
                   genre="Deep House", label="Night Shift", date="2023-11-03", n=4),
    "glass garden": dict(id=905, title="Glass Garden", artist="Teo Marlow", contributors=[], album="Greenhouse",
                         genre="Deep House", label="Marlow Music", date="2025-02-21", n=2),
}


def _hit(e: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": e["id"], "title": e["title"], "title_short": e["title"], "duration": 0,
            "artist": {"name": e["artist"]}, "album": {"id": e["id"] + 1000, "title": e["album"],
                                                       "cover_medium": f"demo://cover/{e['id']}"}}


def fake_deezer(path: str, params: Any = None) -> Dict[str, Any]:
    time.sleep(0.04)
    if path == "/search":
        q = (params or {}).get("q", "").lower()
        return {"data": [_hit(e) for k, e in CATALOGUE.items() if k in q]}
    by_id = {e["id"]: e for e in CATALOGUE.values()}
    if path.startswith("/track/"):
        e = by_id[int(path.split("/")[-1])]
        return {"id": e["id"], "title": e["title"], "artist": {"name": e["artist"]},
                "contributors": [{"name": e["artist"]}] + [{"name": c} for c in e["contributors"]],
                "album": {"id": e["id"] + 1000, "title": e["album"], "cover_xl": f"demo://cover/{e['id']}"},
                "track_position": e["n"], "release_date": e["date"], "isrc": f"FRX{e['id']:09d}"}
    if path.startswith("/album/"):
        e = by_id[int(path.split("/")[-1]) - 1000]
        return {"genres": {"data": [{"name": e["genre"]}]}, "label": e["label"], "release_date": e["date"]}
    return {}


def cover_png(seed: str) -> bytes:
    """Pochette inventée : dégradé et cercles, couleur tirée du nom."""
    from PIL import Image, ImageDraw

    h = hashlib.md5(seed.encode()).digest()
    c1, c2 = (h[0], h[1] // 2, h[2]), (h[3] // 3, h[4], h[5])
    img = Image.new("RGB", (500, 500))
    d = ImageDraw.Draw(img)
    for y in range(500):
        k = y / 499
        d.line([(0, y), (500, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip(c1, c2)))
    for i in range(3):
        r = 60 + h[6 + i] % 140
        x, y = 80 + h[9 + i] % 340, 80 + h[12 + i] % 340
        d.ellipse([x - r, y - r, x + r, y + r], outline=(255, 255, 255), width=6)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=88)
    return buf.getvalue()


def patch_network() -> None:
    import djsync.core.metadata as metadata
    import djsync.core.spotify as spotify
    import djsync.core.usage as usage

    metadata._get = fake_deezer
    metadata.download_image = lambda url: cover_png(url)
    usage._http_get = lambda url: 200
    links = {f"https://open.spotify.com/track/7DjsyncDemoTrack{i:06d}": SPOTIFY[i] for i in range(len(SPOTIFY))}

    def one(url: str, session: Any = None, timeout: int = 15) -> Any:
        from djsync.models import SpotifyPlaylist, SpotifyTrack

        if url in links:
            t, a, d = links[url]
            return SpotifyPlaylist(name=t, tracks=[SpotifyTrack(t, (a,), None, d)], source_url=url)
        raise spotify.SpotifyError("unknown demo link")

    spotify.fetch_spotify = one

    import djsync.core.freesources as freesources
    from djsync.models import TrackResult

    def archive(query: str, get: Any = None) -> list:
        time.sleep(0.5)
        rows = [("Mira Vale", "Low Sun (Lossless)", 334, "FLAC", "CC BY 4.0"),
                ("Mira Vale", "Open Window (WAV master)", 362, "WAV", "CC BY-NC 4.0"),
                ("Mira Vale & Teo Marlow", "Glasshouse", 298, "FLAC", "CC BY 4.0")]
        return [TrackResult(video_id=f"ia{i}", title=t, artist=a, duration_seconds=d, source="archive",
                            source_url=f"https://archive.org/details/demo{i}", quality=q, license=lic)
                for i, (a, t, d, q, lic) in enumerate(rows)]

    def audius(query: str, get: Any = None) -> list:
        time.sleep(0.7)
        rows = [("Mira Vale", "Low Sun (Free Download)", 334, "MP3 320"), ("Mira Vale", "Weightless", 341, "MP3 320")]
        return [TrackResult(video_id=f"au{i}", title=t, artist=a, duration_seconds=d, source="audius",
                            source_url=f"https://audius.co/demo/{i}", quality=q) for i, (a, t, d, q) in enumerate(rows)]

    freesources.archive_search = archive
    freesources.audius_search = audius
    try:
        import djsync.core.updates as updates

        updates.check = lambda current, fetch=None, **kw: None
    except Exception:  # noqa: BLE001
        pass


def spotify_clipboard() -> str:
    """Ce que copie Ctrl+A, Ctrl+C dans l'app Spotify : un lien par ligne."""
    return "\n".join(f"https://open.spotify.com/track/7DjsyncDemoTrack{i:06d}" for i in range(len(SPOTIFY)))


SPOTIFY_PLAYLIST = "https://open.spotify.com/playlist/DjsyncDemoPlaylist0120"

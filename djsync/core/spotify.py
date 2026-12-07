"""Lecture d'une playlist / d'un album / d'un titre Spotify, SANS compte ni clé API.

Pourquoi pas l'API officielle : depuis février 2026, `GET /playlists/{id}/items` ne renvoie
que les playlists dont l'utilisateur est propriétaire/collaborateur, et le flux « client
credentials » (sans utilisateur) ne peut donc plus lire une playlist publique quelconque.

Méthode utilisée : la page publique « embed » (celle des lecteurs intégrables), qui contient
la liste des morceaux (100 maximum). C'est une méthode NON OFFICIELLE : si Spotify change le
format de la page, `parse_embed_html` échouera avec un message clair et l'utilisateur pourra
coller sa liste à la main (`parse_text_list`).
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Iterator, List, Optional, Tuple

import requests

from ..models import SpotifyPlaylist, SpotifyTrack

log = logging.getLogger(__name__)

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
_URL = re.compile(
    r"(?:open\.spotify\.com/(?:intl-[a-z]{2}(?:-[a-z]{2})?/)?(?:embed/)?|spotify:)"
    r"(playlist|album|track)[/:]([A-Za-z0-9]{22})"
)
_NEXT_DATA = re.compile(r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.DOTALL)
EMBED_TRACK_LIMIT = 100


class SpotifyError(Exception):
    """Message destiné à l'utilisateur."""


_TOTAL = re.compile(r"(\d[\d\s.,\u202f\xa0]*)\s*(?:songs|items|tracks|titres|morceaux|chansons)\b", re.IGNORECASE)


def _announced_total(html: str, entity: Optional[dict]) -> int:
    """1.4.3 (C206) : nombre de morceaux annoncé (données de la page, ou « 250 songs » de sa description)."""
    for key in ("trackCount", "totalTracks", "total"):
        value = (entity or {}).get(key)
        if isinstance(value, int) and value > 0:
            return value
    m = re.search(r'<meta[^>]+(?:property|name)="(?:og:)?description"[^>]+content="([^"]*)"', html or "")
    if m:
        n = _TOTAL.search(m.group(1))
        if n:
            digits = re.sub(r"\D", "", n.group(1))
            if digits:
                return int(digits)
    return 0


def extract_spotify_id(url: str) -> Optional[Tuple[str, str]]:
    """('playlist'|'album'|'track', id) depuis une URL ou une URI Spotify, sinon None."""
    m = _URL.search(url or "")
    return (m.group(1), m.group(2)) if m else None


# ---------------------------------------------------------------------- page embed
def _walk(node: Any) -> Iterator[Any]:
    stack = [node]
    while stack:
        cur = stack.pop()
        yield cur
        if isinstance(cur, dict):
            stack.extend(cur.values())
        elif isinstance(cur, list):
            stack.extend(cur)


def _split_artists(subtitle: str) -> Tuple[str, ...]:
    text = (subtitle or "").replace("\xa0", " ")
    return tuple(a.strip() for a in text.split(",") if a.strip())


def _seconds(value: Any) -> int:
    return int(value) // 1000 if isinstance(value, (int, float)) else 0


def _artist_names(node: dict) -> Tuple[str, ...]:
    artists = node.get("artists")
    if isinstance(artists, list) and artists:
        names = [a.get("name") if isinstance(a, dict) else a for a in artists]
        return tuple(str(n).strip() for n in names if n)
    return _split_artists(node.get("subtitle") or "")


def _single_track(data: Any) -> Optional[SpotifyTrack]:
    """Page d'un TITRE unique : on cherche le premier objet « morceau » plausible."""
    for node in _walk(data):
        if not isinstance(node, dict):
            continue
        is_track = node.get("type") == "track" or str(node.get("uri", "")).startswith("spotify:track:")
        title = node.get("name") or node.get("title")
        if is_track and title:
            return SpotifyTrack(
                title=str(title).strip(),
                artists=_artist_names(node),
                duration_seconds=_seconds(node.get("duration") or node.get("duration_ms")),
            )
    return None


def parse_embed_html(html: str) -> SpotifyPlaylist:
    """Extrait nom + morceaux de la page embed (structure recherchée de façon tolérante)."""
    m = _NEXT_DATA.search(html)
    if not m:
        raise SpotifyError(
            "Unknown Spotify page format. Use \"Paste a list\" "
            "(one track per line: Artist - Title)."
        )
    try:
        data = json.loads(m.group(1))
    except json.JSONDecodeError as exc:
        raise SpotifyError("Unreadable Spotify data.") from exc

    entity: Optional[dict] = None
    track_list: Optional[list] = None
    for node in _walk(data):
        if isinstance(node, dict) and isinstance(node.get("trackList"), list):
            entity, track_list = node, node["trackList"]
            break
    if track_list is None:  # structure inconnue : toute liste d'objets {title, subtitle}
        for node in _walk(data):
            if isinstance(node, list) and node and all(
                isinstance(x, dict) and "title" in x and "subtitle" in x for x in node
            ):
                track_list = node
                break

    if not track_list:
        single = _single_track(data)
        if single:
            return SpotifyPlaylist(name=single.title, tracks=[single])
        raise SpotifyError("No track found (empty or private playlist?).")

    tracks = []
    for item in track_list:
        title = (item.get("title") or item.get("name") or "").strip()
        if title:
            tracks.append(SpotifyTrack(
                title=title,
                artists=_artist_names(item),
                duration_seconds=_seconds(item.get("duration") or item.get("duration_ms")),
            ))
    name = str((entity or {}).get("name") or (entity or {}).get("title") or "")
    if not name:
        og = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]*)"', html)
        name = og.group(1) if og else "Playlist Spotify"
    return SpotifyPlaylist(name=name, tracks=tracks, truncated=len(tracks) >= EMBED_TRACK_LIMIT,
                           total=_announced_total(html, entity))


def fetch_spotify(url: str, session: Optional[requests.Session] = None, timeout: int = 15) -> SpotifyPlaylist:
    """Playlist, album ou titre unique (liste d'un seul morceau)."""
    ref = extract_spotify_id(url)
    if ref is None:
        raise SpotifyError("Unknown Spotify URL (playlist, album or track: https://open.spotify.com/…).")
    kind, spotify_id = ref
    http = session or requests
    try:
        resp = http.get(
            f"https://open.spotify.com/embed/{kind}/{spotify_id}",
            headers={"User-Agent": _USER_AGENT, "Accept-Language": "fr,en;q=0.8"},
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise SpotifyError(f"Spotify injoignable : {exc}") from exc
    if resp.status_code == 404:
        raise SpotifyError("Content not found or private (only public content can be read).")
    if resp.status_code != 200:
        raise SpotifyError(f"Spotify answered {resp.status_code}.")
    playlist = parse_embed_html(resp.text)
    playlist.source_url = url
    return playlist


fetch_playlist = fetch_spotify  # nom historique


# ------------------------------------------------------- 1.4.5 (C255) : liens de sons collés
def track_links(text: str) -> List[str]:
    """Liens de sons Spotify collés, un par ligne (Ctrl+A puis Ctrl+C sur une playlist dans l'app Spotify).
    [] si une ligne non vide n'est pas un lien de son (c'est alors une liste « Artiste - Titre »)."""
    out: List[str] = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        ref = extract_spotify_id(line)
        if ref is None or ref[0] != "track":
            return []
        out.append(line)
    return out


def fetch_track_links(links: List[str], session: Optional[requests.Session] = None,
                      on_progress: Optional[Any] = None, should_stop: Optional[Any] = None,
                      delay: float = 0.15, name: str = "Spotify") -> SpotifyPlaylist:
    """Chaque lien lu par la page « embed » d'un son (la même que pour un son seul) : pas de limite de
    nombre, pas de compte. Un lien illisible est sauté (compté dans `failed` du résultat)."""
    import time

    http = session or requests.Session()
    tracks: List[SpotifyTrack] = []
    failed = 0
    seen = set()
    for i, link in enumerate(links, 1):
        if should_stop is not None and should_stop():
            break
        ref = extract_spotify_id(link)
        if ref is None or ref[1] in seen:
            continue
        seen.add(ref[1])
        try:
            got = fetch_spotify(link, session=http)
            tracks.extend(got.tracks[:1])
        except SpotifyError as exc:
            failed += 1
            log.info("Spotify link %s not read: %s", link, exc)
        if on_progress is not None:
            on_progress(i, len(links))
        if delay and i < len(links):
            time.sleep(delay)
    if not tracks:
        raise SpotifyError("No Spotify track could be read.")
    return SpotifyPlaylist(name=name, tracks=tracks, source_url="spotify:links", failed=failed)


# ------------------------------------------------------------------ liste collée
_SEP = re.compile(r"\s+[-–—]\s+")


def parse_text_list(text: str, name: str = "Pasted list") -> SpotifyPlaylist:
    """Une ligne par morceau : « Artiste - Titre » (ou « Artiste1, Artiste2 - Titre »)."""
    tracks: List[SpotifyTrack] = []
    for line in text.splitlines():
        line = re.sub(r"^\s*\d+[.)]\s+", "", line).strip()  # numérotation "1. "
        if not line or line.startswith("#"):
            continue
        parts = _SEP.split(line, maxsplit=1)
        if len(parts) == 2:
            tracks.append(SpotifyTrack(title=parts[1].strip(), artists=_split_artists(parts[0])))
        else:
            tracks.append(SpotifyTrack(title=line))
    if not tracks:
        raise SpotifyError("No usable line.")
    return SpotifyPlaylist(name=name, tracks=tracks)

"""Construction et lecture des lignes (pistes, artistes, albums, playlists) d'export.pdb.

Disposition des lignes (analyse Deep Symmetry) :
  piste    : 0x88 octets fixes (21 offsets de chaînes à 0x5e) puis les chaînes ;
  artiste  : [0x60][décalage][id u4][0x03][offset du nom u1] nom ;
  album    : [0x80][décalage][?][artist_id u4][id u4][?][0x03][offset du nom u1] nom ;
  arbre    : parent u4, 0, ordre u4, id u4, dossier u4, nom ;
  entrée   : numéro u4, piste u4, playlist u4 ;
  tonalité : id u4, id u4 (identique, constaté sur export réel), nom (« Am », « F#m », « 7A »…) ;
  pochette : id u4, chemin (« /PIONEER/Artwork/00001/a1.jpg »).
Les octets « inconnus » d'une nouvelle piste sont recopiés d'une piste existante du même fichier
(modèle), faute de quoi on utilise les valeurs les plus courantes.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Dict, Optional

from .format import PdbFormatError, T, decode_string, encode_string, pad4, string_span, u16, u32

TRACK_FIXED = 0x88
STR_NAMES = ("isrc", "texter", "unk2", "unk3", "unk4", "message", "kuvo_public", "autoload_hot_cues",
             "unk5", "unk6", "date_added", "release_date", "mix_name", "unk7", "analyze_path",
             "analyze_date", "comment", "title", "unk8", "filename", "file_path")
# Champs de chaîne que DJSync renseigne lui-même ; les autres viennent du modèle (ou restent vides).
OWN_STRINGS = ("isrc", "date_added", "release_date", "analyze_path", "analyze_date", "comment",
               "title", "filename", "file_path", "mix_name", "unk2", "unk3", "unk4")
M4A_FILE_TYPE = 4
# 1.5.1 (B173) : 0x14 = numéro du son dans la bibliothèque Rekordbox d'origine (content.masterContentId),
# 0x18 = identifiant de cette bibliothèque (content.masterDbId) ; relevé par rbxport sur 1 563 sons. Jusqu'à la
# 1.5.0, DJSync mettait partout l'identifiant du fichier de référence : cette valeur sert à le reconnaître.
MASTER_ID_AT, MASTER_DB_AT = 0x14, 0x18
LEGACY_MASTER_DB = 100627518
DEFAULT_BITMASK = 0x000C0700


@dataclass
class TrackMeta:
    path: str                 # "/Contents/Artiste/Album/fichier.mp3"
    title: str
    artist: str = ""
    album: str = ""
    length: int = 0
    bpmx100: int = 0
    file_size: int = 0
    bitrate: int = 0
    bit_depth: int = 16
    sample_rate: int = 44100
    file_type: int = 0
    date_added: str = ""
    comment: str = ""
    track_no: int = 0
    disc_no: int = 0
    year: int = 0
    genre: str = ""           # 1.3.1 (C38) : genre et label (tables 1 et 4 d'export.pdb)
    label: str = ""
    # ---- V1.1-A4 : analyse et pochette (vides = son non analysé, comme avant)
    key: str = ""             # nom de tonalité tel qu'écrit dans la table des tonalités (« Am », « 8A »…)
    artwork_path: str = ""    # « /PIONEER/Artwork/00001/a1.jpg »
    analyze_path: str = ""    # « /PIONEER/USBANLZ/P0xx/xxxxxxxx/ANLZ0000.DAT »
    analyze_date: str = ""    # AAAA-MM-JJ
    # 1.5.1 (B173) : identité du son dans Rekordbox (exportLibrary.db) ; 0 pour un son de DJSync
    master_id: int = 0
    master_db: int = 0

    @property
    def file_name(self) -> str:
        return self.path.rsplit("/", 1)[-1]


# ------------------------------------------------------------------- chaînes d'une ligne
def is_long(encoded: bytes) -> bool:
    """Chaîne DeviceSQL longue (ASCII long 0x40 ou UTF-16 0x90)."""
    return encoded[0] in (0x40, 0x90)


def append_string(row: bytearray, text: str) -> int:
    """1.5.1 (B172) : ajoute une chaîne à la ligne comme Rekordbox et renvoie sa position dans la ligne. Une
    chaîne courte suit la précédente ; une chaîne longue (accents, plus de 126 caractères) commence sur un
    multiple de 4. Vérifié sur les 167 chaînes UTF-16 d'un vrai export ; règle décrite par rbxport, qui signale
    des platines bloquées sans elle (XDJ-700, CDJ-2000NXS)."""
    encoded = encode_string(text)
    if is_long(encoded):
        row += b"\x00" * (-len(row) % 4)
    at = len(row)
    row += encoded
    return at


def aligned(data, pos: int, offsets) -> bool:
    """Aucune chaîne longue de la ligne hors d'un multiple de 4."""
    return not any(o % 4 and data[pos + o] in (0x40, 0x90) for o in offsets)


# ------------------------------------------------------------------------- pistes
@dataclass
class TrackTemplate:
    fixed: bytes
    strings: Dict[str, str]


def read_track(data, pos: int) -> Dict[str, object]:
    """Décode une piste (champs utiles à DJSync). `pos` = offset absolu de la ligne dans le buffer."""
    offs = [u16(data, pos + 0x5E + 2 * k) for k in range(21)]
    if any(o < TRACK_FIXED for o in offs):
        raise PdbFormatError("track row: invalid string offsets")
    strings = {name: decode_string(data, pos + o, strict=name in ("file_path", "title"))
               for name, o in zip(STR_NAMES, offs)}
    return {
        "id": u32(data, pos + 0x48), "artist_id": u32(data, pos + 0x44), "album_id": u32(data, pos + 0x40),
        "path": strings["file_path"], "title": strings["title"], "strings": strings,
        "artwork_id": u32(data, pos + 0x1C), "key_id": u32(data, pos + 0x20), "bpmx100": u32(data, pos + 0x38),
        "genre_id": u32(data, pos + 0x3C), "label_id": u32(data, pos + 0x28),
        "master_db": u32(data, pos + MASTER_DB_AT), "aligned": aligned(data, pos, offs),
        "fixed": bytes(data[pos: pos + TRACK_FIXED]),
    }


def make_template(row: Dict[str, object]) -> TrackTemplate:
    return TrackTemplate(fixed=row["fixed"], strings=dict(row["strings"]))  # type: ignore[arg-type]


def _track_row(fixed: bytearray, strings: Dict[str, str]) -> bytes:
    """Ligne complète : octets fixes, puis les 21 chaînes et leurs positions."""
    row = bytearray(fixed[:TRACK_FIXED])
    for k, name in enumerate(STR_NAMES):
        at = append_string(row, strings[name])
        struct.pack_into("<H", row, 0x5E + 2 * k, at)
    return pad4(bytes(row))


def build_track(meta: TrackMeta, track_id: int, artist_id: int, album_id: int, index_shift: int,
                template: Optional[TrackTemplate] = None, key_id: int = 0, artwork_id: int = 0,
                genre_id: int = 0, label_id: int = 0) -> bytes:
    fx = bytearray(template.fixed if template else bytes(TRACK_FIXED))
    if not template:
        struct.pack_into("<I", fx, 0x04, DEFAULT_BITMASK)
        struct.pack_into("<H", fx, 0x56, 41)
        struct.pack_into("<H", fx, 0x5C, 3)
    struct.pack_into("<HH", fx, 0x00, 0x24, index_shift & 0xFFFF)
    struct.pack_into("<I", fx, 0x08, meta.sample_rate)
    struct.pack_into("<I", fx, 0x0C, 0)                       # compositeur
    struct.pack_into("<I", fx, 0x10, meta.file_size)
    # 1.5.1 (B173) : identité Rekordbox du son, la même que dans exportLibrary.db ; 0 pour un son de DJSync
    struct.pack_into("<II", fx, MASTER_ID_AT, meta.master_id & 0xFFFFFFFF, meta.master_db & 0xFFFFFFFF)
    struct.pack_into("<IIIII", fx, 0x1C, artwork_id, key_id, 0, label_id, 0)  # pochette, tonalité, artiste orig., label, remixeur
    struct.pack_into("<I", fx, 0x30, 0 if meta.file_type == M4A_FILE_TYPE else meta.bitrate)  # B27 : Rekordbox, m4a
    struct.pack_into("<I", fx, 0x34, meta.track_no)
    struct.pack_into("<I", fx, 0x38, meta.bpmx100)
    struct.pack_into("<III", fx, 0x3C, genre_id, album_id, artist_id)  # genre, album, artiste
    struct.pack_into("<I", fx, 0x48, track_id)
    struct.pack_into("<HHHH", fx, 0x4C, meta.disc_no, 0, meta.year, meta.bit_depth)
    struct.pack_into("<H", fx, 0x54, min(meta.length, 0xFFFF))
    fx[0x58], fx[0x59] = 0, 0                                  # couleur, note
    struct.pack_into("<H", fx, 0x5A, meta.file_type)

    # 1.3.0-rc.2 (B13) : sans piste modèle (clé vide préparée par Rekordbox), les chaînes que Rekordbox
    # remplit toujours prennent ses valeurs les plus courantes (213 pistes d'un vrai export).
    defaults = {"unk3": "1", "kuvo_public": "ON", "autoload_hot_cues": "ON"}
    own = {"isrc": "", "date_added": meta.date_added[:10], "release_date": "", "analyze_path": meta.analyze_path,
           "analyze_date": meta.analyze_date[:10] if meta.analyze_path else "", "comment": meta.comment, "title": meta.title,
           "filename": meta.file_name, "file_path": meta.path, "mix_name": "",
           # B27 : valeurs de Rekordbox pour un son jamais lu (vrai export : 197 / 196 / 157 pistes sur 213) ;
           # ne plus les recopier du modèle (compteurs propres au son modèle).
           "unk2": "", "unk3": "1", "unk4": ""}
    base = template.strings if template else defaults
    return _track_row(fx, {name: own[name] if name in OWN_STRINGS else base.get(name, "") for name in STR_NAMES})


def patch_track(row: Dict[str, object], artist_id: Optional[int] = None, bpmx100: Optional[int] = None,
                index_shift: Optional[int] = None, genre_id: Optional[int] = None, label_id: Optional[int] = None,
                **strings: str) -> bytes:
    """Reconstruit une ligne EXISTANTE en ne changeant que les champs donnés (V0.2.0 : édition de
    métadonnées, grille). Tous les autres octets fixes et chaînes de la ligne sont conservés tels quels :
    une piste exportée par Rekordbox garde ses couleurs, notes, genre, etc."""
    fx = bytearray(row["fixed"])                                          # type: ignore[arg-type]
    if artist_id is not None:
        struct.pack_into("<I", fx, 0x44, artist_id)
    if bpmx100 is not None:
        struct.pack_into("<I", fx, 0x38, bpmx100)
    if genre_id is not None:
        struct.pack_into("<I", fx, 0x3C, genre_id)
    if label_id is not None:
        struct.pack_into("<I", fx, 0x28, label_id)
    if index_shift is not None:
        struct.pack_into("<H", fx, 0x02, index_shift & 0xFFFF)
    values = dict(row["strings"])                                         # type: ignore[arg-type]
    for name, text in strings.items():
        if name not in values:
            raise KeyError(name)
        values[name] = text
    return _track_row(fx, values)


# ----------------------------------------------------------------- artistes / albums
def build_artist(artist_id: int, name: str, index_shift: int) -> bytes:
    return _named_row(struct.pack("<HHIBB", 0x60, index_shift & 0xFFFF, artist_id, 3, 0), name)


def _named_row(head: bytes, name: str) -> bytes:
    """Ligne d'artiste ou d'album : en-tête, dont le dernier octet dit où commence le nom, puis le nom (0x0A ou
    0x16 s'il est court, 0x0C ou 0x18 s'il est long : 1.5.1, B172)."""
    row = bytearray(head)
    at = append_string(row, name)
    row[len(head) - 1] = at
    return pad4(bytes(row))


def _artist_name_at(data, pos: int) -> int:
    return u16(data, pos + 0x0A) if u16(data, pos) & 0x04 else data[pos + 0x09]


def _album_name_at(data, pos: int) -> int:
    return u16(data, pos + 0x16) if u16(data, pos) & 0x04 else data[pos + 0x15]


def read_artist(data, pos: int) -> Dict[str, object]:
    ofs = _artist_name_at(data, pos)
    return {"id": u32(data, pos + 4), "name": decode_string(data, pos + ofs), "aligned": aligned(data, pos, (ofs,))}


def build_album(album_id: int, artist_id: int, name: str, index_shift: int) -> bytes:
    return _named_row(struct.pack("<HHIIIIBB", 0x80, index_shift & 0xFFFF, 0, artist_id, album_id, 0, 3, 0), name)


def read_album(data, pos: int) -> Dict[str, object]:
    ofs = _album_name_at(data, pos)
    return {"id": u32(data, pos + 0x0C), "artist_id": u32(data, pos + 8), "name": decode_string(data, pos + ofs),
            "aligned": aligned(data, pos, (ofs,))}


# --------------------------------------------------------------- tonalités / pochettes
def build_key(key_id: int, name: str) -> bytes:
    """Ligne de la table des tonalités (5) : id, id répété, nom. Relevé sur un export réel : 24 lignes
    « 01000000 01000000 07 436d » = id 1, id 1, « Cm »."""
    return pad4(struct.pack("<II", key_id, key_id) + encode_string(name))


def read_key(data, pos: int) -> Dict[str, object]:
    return {"id": u32(data, pos), "name": decode_string(data, pos + 8)}


def build_artwork(art_id: int, path: str) -> bytes:
    """Ligne de la table des pochettes (13) : id, chemin."""
    return pad4(struct.pack("<I", art_id) + encode_string(path))


def read_artwork(data, pos: int) -> Dict[str, object]:
    return {"id": u32(data, pos), "path": decode_string(data, pos + 4)}


def build_named(row_id: int, name: str) -> bytes:
    """1.3.1 (C38) : ligne des tables des genres (1) et des labels (4) : id, nom (comme les pochettes)."""
    return pad4(struct.pack("<I", row_id) + encode_string(name))


def read_named(data, pos: int) -> Dict[str, object]:
    return {"id": u32(data, pos), "name": decode_string(data, pos + 4)}


# ------------------------------------------------------------------------ playlists
def build_tree(parent: int, sort_order: int, pl_id: int, is_folder: bool, name: str) -> bytes:
    return pad4(struct.pack("<IIIII", parent, 0, sort_order, pl_id, 1 if is_folder else 0) + encode_string(name))


def read_tree(data, pos: int) -> Dict[str, object]:
    return {"parent": u32(data, pos), "sort": u32(data, pos + 8), "id": u32(data, pos + 12),
            "folder": bool(u32(data, pos + 16)), "name": decode_string(data, pos + 0x14)}


def build_entry(entry_index: int, track_id: int, playlist_id: int) -> bytes:
    return struct.pack("<III", entry_index, track_id, playlist_id)


def read_entry(data, pos: int) -> Dict[str, int]:
    return {"index": u32(data, pos), "track": u32(data, pos + 4), "playlist": u32(data, pos + 8)}


def row_end(ttype: int, data, pos: int) -> int:
    """Offset absolu de la fin (alignée sur 4) d'une ligne existante : sert à prouver qu'une
    nouvelle ligne ne peut pas en écraser une autre."""
    if ttype == T.TRACKS:
        end = pos + TRACK_FIXED
        for k in range(21):
            o = u16(data, pos + 0x5E + 2 * k)
            end = max(end, pos + o + string_span(data, pos + o))
    elif ttype == T.ARTISTS:
        o = _artist_name_at(data, pos)
        end = pos + o + string_span(data, pos + o)
    elif ttype == T.ALBUMS:
        o = _album_name_at(data, pos)
        end = pos + o + string_span(data, pos + o)
    elif ttype == T.PLAYLIST_TREE:
        end = pos + 0x14 + string_span(data, pos + 0x14)
    elif ttype == T.PLAYLIST_ENTRIES:
        end = pos + 12
    elif ttype == T.KEYS:
        end = pos + 8 + string_span(data, pos + 8)
    elif ttype in (T.ARTWORK, T.GENRES, T.LABELS):
        end = pos + 4 + string_span(data, pos + 4)
    else:
        raise PdbFormatError(f"table {ttype} not supported")
    return end + (-(end - pos) % 4)

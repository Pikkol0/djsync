"""Éléments partagés par les vues Qt : classe de base, lignes de résultats, popup de téléchargement."""
from __future__ import annotations

import logging

from typing import Any, List, Optional, Sequence

from PySide6.QtWidgets import QWidget

from ...i18n import get_language, num, plural, t
from ...models import TrackResult
from .. import theme
from ..dialogs import PlaylistPicker
from ..widgets import Column, Row, TrackTable, hbox, label, vbox
from ..text_density import help_text  # 1.5.0-rc.7 (C352)

log = logging.getLogger(__name__)

CHECKED, UNCHECKED = "■", "□"
DOWNLOAD_GLYPH = "↓"            # colonne « télécharger ce son » (cliquable)


def alive(widget: Any) -> bool:
    """Le widget Qt existe-t-il encore (pas détruit côté C++) ?"""
    try:
        from shiboken6 import isValid

        return widget is not None and isValid(widget)
    except ImportError:          # pragma: no cover
        return widget is not None


def focus_list(table: Any) -> None:
    """1.2.0-rc.4 (B07) : après « Écouter », le curseur reste souvent dans le champ de recherche (sur
    Mac, un clic sur un bouton ne lui prend pas le focus) et Espace y tape un espace au lieu de mettre
    en pause. On rend le focus à la liste, sauf si l'utilisateur n'était pas en train d'écrire."""
    from PySide6.QtWidgets import QApplication, QLineEdit, QPlainTextEdit

    if isinstance(QApplication.focusWidget(), (QLineEdit, QPlainTextEdit)) and alive(table):
        table.setFocus()


def human_size(n: float) -> str:
    """Taille lisible : « 12.4 GB » (EN) / « 12,4 Go » (FR)."""
    fr = get_language() == "fr"
    units = ("o", "Ko", "Mo", "Go", "To") if fr else ("B", "KB", "MB", "GB", "TB")
    for i, unit in enumerate(units):
        if n < 1024 or i == len(units) - 1:
            text = f"{n:.0f}" if i < 2 else f"{n:.1f}"
            return f"{text.replace('.', ',') if fr else text} {unit}"
        n /= 1024
    return str(n)


class View(QWidget):
    """Une page de l'application. `on_show()` est appelé à chaque affichage."""

    def __init__(self, parent: Any, controller: Any, loader: Any) -> None:
        super().__init__(parent)
        self.ctrl, self.loader = controller, loader
        self.root = vbox(self, margins=theme.gap(18), spacing=theme.gap(8))      # 1.5.0-rc.2 (C295)

    def on_show(self) -> None:
        pass

    def on_scale(self) -> None:
        """Changement de zoom : les tableaux recalculent hauteur de ligne et largeurs."""
        for w in self.findChildren(TrackTable):
            w.apply_metrics()

    def remember_layout(self, table: TrackTable, key: str, default_hidden: Sequence[str] = (),
                        new_keys: Sequence[str] = ()) -> None:
        """1.2.1 (C05) : colonnes affichées et largeurs de ce tableau retenues dans les réglages."""
        def save() -> None:
            try:
                self.ctrl.settings.save()
            except OSError:
                log.debug("Ignored error in save", exc_info=True)  # 1.4.3 (A3-4)

        table.enable_layout(key, lambda: self.ctrl.settings.table_layouts, save, default_hidden, new_keys)

    def focus_filter(self) -> None:
        entry = getattr(self, "filter", None) or getattr(self, "entry", None) or getattr(self, "url", None)
        if entry is not None:
            entry.setFocus()
            entry.selectAll()

    def header(self, text: str, sub: str = "") -> Any:
        row = hbox(spacing=theme.px(10))
        row.addWidget(label(text, "title"))
        if sub:
            row.addWidget(help_text(label(sub, "faint")))
        row.addStretch(1)
        return row

    def winfo_exists(self) -> bool:
        """Faux si la vue a été détruite (rappel asynchrone arrivé après une reconstruction)."""
        return alive(self)


def result_columns(with_check: bool = False, with_download: bool = True, with_size: bool = False) -> List[Column]:
    """`with_size` (1.4.0-rc.5, B92) : colonne « Taille » (recherche Haute qualité) ; la vue choisit, selon le
    mode, de montrer Vues ou Taille (`set_display_columns`)."""
    cols: List[Column] = []
    if with_check:
        cols.append(Column("chk", "", 36, "center", sortable=False, min_width=34))
    cols += [
        Column("title", t("track.title"), 300, stretch=True, min_width=170),
        Column("artist", t("track.artist"), 190, priority=1),
        Column("type", t("track.type"), 70, "center", priority=4),
        Column("views", t("track.views"), 80, "e", priority=3, tip=t("track.views_tip"),
               sort=lambda r: r.data.views if r.data and r.data.views is not None else None),
    ]
    if with_size:
        cols.append(Column("size", t("track.size"), 76, "e", priority=3, tip=t("track.size_tip"),
                           sort=lambda r: r.data.slsk.size if r.data and r.data.slsk is not None else None))
    cols += [
        Column("duration", t("track.duration"), 64, "e", priority=2,
               sort=lambda r: r.data.duration_seconds if r.data else 0),
        Column("lib", t("track.in_library"), 80, "center", priority=5),
        Column("source", t("track.source"), 130, priority=4),
    ]
    if with_download:
        cols.append(Column("dl", "", 36, "center", sortable=False, min_width=30))
    return cols


def result_row(track: TrackResult, checked: Optional[bool] = None) -> Row:
    values = {
        "title": track.title, "artist": track.artist, "type": track.kind_label,
        "views": track.views_str, "duration": track.duration_str,
        "lib": t("track.already") if track.is_duplicate else "", "dl": DOWNLOAD_GLYPH,
        "source": track.source_label,
    }
    if track.slsk is not None:                 # 1.4.0 (C10.2) : Soulseek, qualité annoncée en doré / argenté
        from .. import theme

        r = track.slsk
        values["source"] = f"Soulseek · {r.quality_label()}"
        if r.lossless or r.bitrate >= 300:
            values["source__color"] = theme.GOLD if r.lossless else theme.SILVER
        values["type"] = t("slsk.free_slot") if r.free_slot else t("slsk.queue", n=r.queue)
        if r.speed:                            # 1.4.0-rc.2 (B60) : repérer les pairs rapides
            values["type"] += f" · {num(r.speed / 1e6, '.1f')} " + t("unit.mbps_short")
        values["size"] = t("unit.mb", n=num(r.size / 1e6, ".1f"))    # 1.4.0-rc.5 (B92) : plus dans « Vues »
        values["views"] = ""
    elif track.quality:                        # 1.4.0 (C45) : sources libres (Internet Archive, Audius)
        from .. import theme

        values["source"] = " · ".join(x for x in (track.source_label, track.quality, track.license) if x)
        if track.quality in ("FLAC", "WAV", "AIFF"):
            values["source__color"] = theme.GOLD
        elif "320" in track.quality:
            values["source__color"] = theme.SILVER
    elif track.protected:                      # 1.4.0-rc.2 (B64) : DRM : la version YouTube Music sera prise
        from .. import theme

        values["source"] = f"{track.source_label} · {t('sc.protected_short')}"
        values["source__color"] = theme.WARN
    elif track.original_available:             # 1.4.0 (C10.1) : fichier d'origine SoundCloud, en doré
        from .. import theme

        values["source"] = f"{track.source_label} · {t('sc.original_short')}"
        values["source__color"] = theme.GOLD
    elif track.free_download_url:              # 1.4.0 (C45) : téléchargement gratuit proposé par l'artiste
        from .. import theme

        values["source"] = f"{track.source_label} · {t('sc.free_short')}"
        values["source__color"] = theme.SILVER
    if track.is_album:                         # 1.2.1 (C09) : une ligne par album, s'ouvre au double-clic
        # 1.4.1 (C147) : même repère que les albums de la page Haute qualité (disque, « Album · n titres »)
        n = getattr(track, "track_count", 0)
        values.update(artist=" · ".join(x for x in (track.artist, track.album or "") if x), views="",
                      duration=t("hq.album_count", n=n) if n else t("hq.type_album"), lib="", dl="›")
        values["type__icon"] = "disc"
    elif track.is_song:
        values["type__icon"] = "music"
    if checked is not None:
        values["chk"] = CHECKED if checked else UNCHECKED
    tags = (("dup",) if track.is_duplicate else ()) + (("album",) if track.is_album else ())
    return Row(track.video_id, values, tags, track)


def buy_entry(ctrl: Any, artist: str, title: str) -> Any:
    """1.4.0 (C10.3) : sous-menu « Acheter (WAV / AIFF / FLAC) » vers les magasins, recherche déjà tapée."""
    from ...core.buy import links

    return (t("buy.menu"), [(name, lambda u=url: ctrl._emit("open_url", u)) for name, url in links(artist, title)],
            "download")


def ask_and_download(parent: Any, ctrl: Any, tracks: Sequence[TrackResult], new_name: str = "",
                     original: Optional[bool] = None, existing: Sequence[TrackResult] = ()) -> None:
    """Popup « playlists de destination » puis mise en file des téléchargements.
    1.4.2 (C186) : `existing` : sons déjà dans la bibliothèque (lot importé) ; pas retéléchargés, mais
    ajoutés aux playlists choisies."""
    existing = [x for x in existing if x is not None]
    if not tracks and not existing:
        return
    if not ctrl.has_library:
        ctrl.message("error", t("msg.no_drive"))
        return
    dups = sum(1 for x in tracks if x.is_duplicate)
    sub = plural("dl.to_download_one", "dl.to_download_many", len(tracks)) if tracks else ""
    if dups:
        sub += " " + plural("dl.already_one", "dl.already_many", dups)
    if existing:
        sub = (sub + " " if sub else "") + plural("dl.existing_one", "dl.existing_many", len(existing))

    def ok(ids: List[int]) -> None:
        if tracks:
            ctrl.enqueue(list(tracks), ids, original=original)
        if existing and ids:
            ctrl.add_existing(existing, ids)

    PlaylistPicker(
        parent, ctrl, t("dl.picker_title"),
        t("dl.picker_ok", n=len(tracks)) if tracks else t("dl.add_existing_ok", n=len(existing)),
        on_ok=ok, multi=True, preselect=ctrl.last_playlist_ids, new_name=new_name,
        allow_empty=bool(tracks), subtitle=sub,
    )


def ask_add_existing(parent: Any, ctrl: Any, tracks: Sequence[TrackResult]) -> None:
    """1.4.2 (C186) : « Ajouter à une playlist… » sur des résultats déjà dans la bibliothèque."""
    ask_and_download(parent, ctrl, [], existing=tracks)

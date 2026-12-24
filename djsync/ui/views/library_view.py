"""Vue Bibliothèque (« mini-Rekordbox ») : « Tous les titres », « Non analysés », dossiers et playlists.

Gauche : arbre de navigation (nombre de titres). Glisser des titres du tableau sur une playlist
de l'arbre les y ajoute. Droite : en-tête (nombre de titres, durée totale, dernier ajout), barre
d'outils, tableau triable (colonne « Key » à la couleur Camelot). Dans une playlist : réordonner
(glisser ou ↑ / ↓) puis « Enregistrer l'ordre ». Filtre harmonique : ne garder que les titres
compatibles (même clé, ±1, relative) avec le titre choisi. « Non analysés » : analyse en
arrière-plan (file commune du contrôleur), progression, arrêt.
"""
from __future__ import annotations

import logging

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PySide6.QtCore import QEvent, QObject, QSize, Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QHeaderView, QProgressBar, QSplitter, QTreeWidgetItem, QWidget,
)

from ...core.camelot import neighbors
from ...i18n import date_text, num, plural, t
from ...models import LibraryTrack, PlaylistInfo, format_duration, source_from_url
from .. import theme
from ..dialogs import ChoiceConfirmDialog, ConfirmDialog, PlaylistPicker, TextInputDialog
from ..table import MIME_IDS, camelot_sort, popup_menu
from ..icons import qicon
from ..widgets import (
    Column, FitBar, Row, RowTree, TrackTable, button, hbox, icon_button, icon_label, label, line_edit, panel, restyle, vbox,
)
from .common import focus_list, View
from .cue_column import cue_values, cue_column
from ..text_density import metric  # 1.5.0-rc.7 (C352)

log = logging.getLogger(__name__)

ALL = "all"
TODO = "todo"             # titres pas encore analysés
ORPH = "orphans"          # 1.3.2 (C56) : titres qui ne sont dans aucune playlist
MISS = "missing"          # 1.3.2-rc.3 (C124) : titres dont le fichier est introuvable
NOCUE = "nocues"           # 1.4.1 (C60) : titres sans hot cue
TEMPO = "tempo"            # 1.4.3 (C69) : titres dont le tempo change (live, beatswitch, accélération, set)
SPECIAL = (ALL, TODO, ORPH, MISS, NOCUE, TEMPO)
AUTO = "autolists"         # 1.4.2 (C188) : groupe repliable des listes automatiques (jamais ouvert)
_FORMATS = {1: "MP3", 4: "AAC", 5: "FLAC", 11: "WAV", 12: "AIFF"}


def _fmt(track: LibraryTrack) -> str:
    return _FORMATS.get(track.file_type) or Path(track.path).suffix.lstrip(".").upper()


C113_COLUMNS = ("mytags", "last_played", "analysis", "dup")      # 1.4.2 : masquées par défaut (My Tags : voir _extras_ok)
EXTRA_COLUMNS = ("genre", "year", "label", "bitrate", "real", "rate", "rating", "color", "plays", "created", "size",
                 "comment", "path")
# Couleurs des sons Rekordbox (identifiants 1 à 8, même ordre dans exportLibrary.db et master.db)
TRACK_COLORS = {1: "#F06EB4", 2: "#E5464A", 3: "#F08C2E", 4: "#E8D23C", 5: "#4CC38A", 6: "#3CC8D2",
                7: "#3C78E6", 8: "#9A5BE0"}


_CODECS = {".flac": "flac", ".wav": "wav", ".aiff": "aiff", ".aif": "aiff", ".mp3": "mp3", ".m4a": "aac", ".aac": "aac"}


def extra_values(x: LibraryTrack) -> Dict[str, Any]:
    """1.3.1 (C37) : valeurs affichées des colonnes de métadonnées."""
    color = TRACK_COLORS.get(x.color)
    from ...analysis.encoder import lookup as encoder_lookup, trusted_kbps

    enc = encoder_lookup(Path(x.path).name, x.file_size)     # 1.4.3 (A04)
    # 1.4.3-rc.2 (B123) : débit moyen (mesuré à l'analyse ou au recalcul de la qualité) quand celui de la base,
    # lu sur la trame d'en-tête, s'en écarte (MP3 VBR affichés à 32 kbps) ; la base n'est pas réécrite
    kbps = trusted_kbps(x.bitrate or 0, getattr(enc, "mean", 0) or 0)
    out: Dict[str, Any] = {
        "genre": x.genre, "year": str(x.year) if x.year else "", "label": x.label,
        "bitrate": t("unit.kbps", n=kbps) if kbps else "",
        "rate": t("unit.khz", n=num(x.sample_rate / 1000)) if x.sample_rate else "",
        "rating": "★" * x.rating + "☆" * (5 - x.rating) if x.rating else "",
        "color": t(f"color.{x.color}") if color else "",
        "plays": str(x.play_count) if x.play_count else "",
        "created": x.created, "size": t("unit.mb", n=num(x.file_size / 1e6, ".1f")) if x.file_size else "",
        "comment": x.comment, "path": x.path,
    }
    from ..energy_service import energy_values                     # 1.4.4 (C108)

    out.update(energy_values(x))
    if color:
        out["color__dot"] = color
    # 1.4.0 (C10) : sans perte en doré, 320 kbps en argenté (colonnes Format et Débit) ; (C46) jamais
    # pour un fichier dont le spectre trahit une qualité inférieure (colonne « Qualité réelle »)
    from ...analysis.spectrum import lookup
    from ...core.quality import LOSSY_SOURCES, AudioInfo
    from ...models import source_from_url
    from .. import levels

    suffix = Path(x.path).suffix.lower()
    lossless = x.file_type in (5, 11, 12) or suffix in (".wav", ".flac", ".aiff", ".aif")
    codec = _CODECS.get(suffix) or ({5: "flac", 11: "wav", 12: "aiff"}.get(x.file_type, ""))
    from ...core.improve import confidence_suffix, quality_clues

    info = AudioInfo(codec=codec, bitrate=kbps, sample_rate=x.sample_rate or 0,
                     cutoff=lookup(Path(x.path).name, x.file_size) or 0,
                     source=source_from_url(getattr(x, "source_url", "")), encoder=enc)
    real = info.real_kbps
    if real:
        out["real"] = (t("quality.lossless") if real >= 9999 else f"≈ {real} kbps") + confidence_suffix(info)
        out["real__tip"] = quality_clues(info)
        if info.source in LOSSY_SOURCES:          # 1.4.0-rc.3 (B67), rc.4 (B75) : tout son tiré de YouTube
            out["real"] += " · YouTube"
        elif info.opus_signature and real <= 192:
            out["real"] += " · Opus"
        # 1.4.3-rc.2 (B123) : couleur tirée de la valeur affichée (pas du débit de l'en-tête)
        out["real__color"] = levels.color(levels.audio_quality(min(real, 9999), real >= 9999 or info.real_lossless))
    tier = None if info.fake else ("gold" if lossless else ("silver" if kbps and kbps >= 300 else None))
    if tier:
        out["format__color"] = out["bitrate__color"] = theme.LEVELS[tier]
    elif info.fake:
        out["format__color"] = out["bitrate__color"] = out["real__color"] = theme.LEVELS["warn"]
    return out


def tempo_profile_of(x: LibraryTrack) -> Any:
    """1.4.3 (C69) : profil de tempo mesuré à l'analyse (registre tempo.json), None sinon."""
    from ...analysis.tempo_profile import lookup

    try:
        return lookup(Path(x.path).name, x.file_size)
    except Exception:  # noqa: BLE001
        return None


def downbeat_pending(x: LibraryTrack) -> bool:
    """1.4.4 (B125) : 1er temps de la mesure à vérifier dans Grille et cues."""
    from ..tempo_grids import TempoGridService

    try:
        return TempoGridService.downbeat_pending(x)
    except Exception:  # noqa: BLE001
        return False


def tempo_text(p: Any) -> str:
    """« Version live détectée · grille variable » : jamais affirmé, la grille dit ce qui a été écrit."""
    if p is None or not p.kind:
        return ""
    from ..tempo_grids import kind_text

    head = kind_text(p)                                            # 1.4.4 (C221) : type corrigé à la main
    grid = t("tempo.grid_split") if getattr(p, "split", False) and getattr(p, "choice", "") != "fixed" else \
        t("tempo.grid_variable") if p.variable else t("tempo.grid_fixed")
    return f"{head} · {grid}"


def tempo_values(x: LibraryTrack, checked: Optional[bool] = None) -> Dict[str, Any]:
    """1.4.3 (C69) : pastille sur le BPM et bulle quand le tempo du son change ; C16 : orange tant que la grille
    n'a pas été validée (« Grille juste » dans Grille et cues), bleue ensuite (`checked` None : pas encore lu)."""
    text = tempo_text(tempo_profile_of(x))
    if not text:
        return {}
    if checked is None:
        return {"bpm__dot": theme.SKY, "bpm__tip": text}
    return {"bpm__dot": theme.SKY if checked else theme.WARN,
            "bpm__tip": f"{text} · {t('tempo.checked') if checked else t('tempo.to_check')}"}


def total_duration(seconds: int) -> str:
    h, rem = divmod(int(seconds), 3600)
    m = rem // 60
    return t("lib.duration_hm", h=h, m=m) if h else t("lib.duration_m", m=m)


def _local_files(mime: Any) -> List[str]:
    """Chemins des fichiers / dossiers glissés depuis l'explorateur (vide sinon)."""
    if not mime.hasUrls():
        return []
    return [u.toLocalFile() for u in mime.urls() if u.isLocalFile()]




def track_marks(tracks: Any) -> Dict[int, Any]:
    """1.5.0 (C269) : ce qui, changé, fait flasher la ligne d'un son (titre, artiste, album, BPM, tonalité,
    analyse, note, couleur)."""
    return {x.content_id: (x.title, x.artist, x.album, round(float(x.bpm or 0), 2), x.key, bool(x.is_analysed),
                           x.rating, x.color) for x in tracks}

class NavTree(RowTree):
    """Arbre de navigation ; accepte les titres glissés depuis le tableau (ajout à une playlist)."""

    def _counts_for_level(self) -> None:
        from .. import text_density

        self.setColumnHidden(1, not text_density.shows(text_density.METRIC))

    def __init__(self, view: "LibraryView") -> None:
        super().__init__()
        self.view = view
        self.setHeaderHidden(True)
        self.setColumnCount(2)
        self.header().setStretchLastSection(False)
        self.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.setIconSize(QSize(theme.px(16), theme.px(16)))
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        from .. import text_density                    # 1.5.0-rc.7 (C353) : compteurs cachés en minimaliste
        self._counts_for_level()
        text_density.on_change(self._counts_for_level)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(False)
        self.setIndentation(theme.px(14))
        self.setContextMenuPolicy(Qt.CustomContextMenu)

    def _target(self, e: Any) -> Optional[PlaylistInfo]:
        item = self.itemAt(e.position().toPoint())
        if item is None:
            return None
        p = self.view._by_iid.get(item.data(0, Qt.UserRole))
        return p if p is not None and p.is_editable else None

    def dragEnterEvent(self, e: Any) -> None:    # noqa: N802
        if e.mimeData().hasFormat(MIME_IDS) or _local_files(e.mimeData()):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragMoveEvent(self, e: Any) -> None:     # noqa: N802
        target = self._target(e)
        if target is not None:
            e.setDropAction(Qt.CopyAction)
            e.accept()
            item = self.itemAt(e.position().toPoint())
            # 1.3.2-rc.2 (C56) : surligner la playlist visée SANS l'ouvrir. Avant, survoler une playlist
            # pendant le glisser l'ouvrait ; le dépôt sur cette même playlist était alors ignoré.
            old, self.view._reverting = self.view._reverting, True
            try:
                self.setCurrentItem(item)
            finally:
                self.view._reverting = old
        else:
            e.ignore()

    def dragLeaveEvent(self, e: Any) -> None:    # noqa: N802
        self.view._select_nav(self.view.current)

    def dropEvent(self, e: Any) -> None:         # noqa: N802
        target = self._target(e)
        self.view._select_nav(self.view.current)
        if target is None:
            e.ignore()
            return
        e.setDropAction(Qt.CopyAction)
        e.accept()
        files = _local_files(e.mimeData())
        if files and not e.mimeData().hasFormat(MIME_IDS):        # 1.4.0 (C26) : fichiers de l'ordinateur
            self.view.import_paths(files, target)
            return
        ids = [int(i) for i in bytes(e.mimeData().data(MIME_IDS)).decode().split(",") if i]
        self.view._drop_on(target, ids)


class _SplitWatch(QObject):
    """1.4.4 (C138) : séparateur table | volet Infos redimensionné -> largeur du volet revue (une fois)."""

    def __init__(self, view: Any) -> None:
        super().__init__(view)
        self._view = view

    def eventFilter(self, obj: Any, event: Any) -> bool:  # noqa: N802 (API Qt)
        if event.type() == QEvent.Resize and self._view.info_panel.isVisible():
            QTimer.singleShot(0, self._view._info_cap)
        return False


class LibraryView(View):
    def __init__(self, parent: Any, controller: Any, loader: Any) -> None:
        super().__init__(parent, controller, loader)
        self.playlists: List[PlaylistInfo] = []
        self.all_tracks: List[LibraryTrack] = []
        self.stats: Dict[int, Any] = {}
        self.current: str = ALL            # ALL, TODO ou "p<id>"
        self._dirty = False
        self._loaded_for: Optional[str] = None
        self._reverting = False
        self._by_iid: Dict[str, PlaylistInfo] = {}
        self._items: Dict[str, QTreeWidgetItem] = {}
        self._harmonic: Optional[LibraryTrack] = None

        self.cols = [
            Column("pos", t("track.position"), 40, "e", sort=lambda r: r.data.sequence if r.data else 0),
            Column("key", t("track.key"), 44, "center", sort=camelot_sort),
            Column("title", t("track.title"), 260, stretch=True, min_width=170),
            Column("artist", t("track.artist"), 170, priority=1),
            Column("album", t("track.album"), 140, priority=5),
            Column("bpm", t("track.bpm"), 52, "e", priority=2, sort=lambda r: r.data.bpm or None if r.data else None),
            Column("duration", t("track.duration"), 58, "e", priority=3,
                   sort=lambda r: r.data.duration_seconds if r.data else 0),
            Column("format", t("track.format"), 56, "center", priority=6),
            Column("source", t("track.source"), 130, priority=5),
            Column("added", t("track.added"), 104, "center", priority=4,
                   sort=lambda r: r.data.date_added if r.data else ""),
            # 1.3.1 (C37) : toutes les métadonnées, masquées par défaut (bouton « Colonnes »)
            Column("genre", t("track.genre"), 110),
            Column("year", t("track.year"), 52, "e", sort=lambda r: r.data.year or None if r.data else None),
            Column("label", t("track.label"), 120),
            Column("bitrate", t("track.bitrate"), 78, "e", sort=lambda r: r.data.bitrate or None if r.data else None),
            Column("real", t("track.real_quality"), 96, "e", tip=t("track.real_quality_tip")),   # C46, C162
            Column("rate", t("track.sample_rate"), 78, "e",
                   sort=lambda r: r.data.sample_rate or None if r.data else None),
            Column("rating", t("track.rating"), 76, "center", sort=lambda r: r.data.rating or None if r.data else None),
            Column("color", t("track.color"), 86, sort=lambda r: r.data.color or None if r.data else None),
            Column("plays", t("track.plays"), 64, "e", sort=lambda r: r.data.play_count or None if r.data else None),
            Column("created", t("track.created"), 96, "center", sort=lambda r: r.data.created or None if r.data else None),
            Column("size", t("track.size"), 70, "e", sort=lambda r: r.data.file_size or None if r.data else None),
            Column("comment", t("track.comment"), 180),
            Column("path", t("track.path"), 240),
            # 1.4.0 (C103) : playlists du son, affichée par défaut (bulle : chemin des dossiers)
            Column("playlists", t("track.playlists"), 170, sort=lambda r: r.values.get("playlists") or None),
            cue_column(),                                                     # 1.4.1 (C60) : cues placés
            # 1.4.2 (C113) : My Tags, dernière lecture, état de l'analyse, doublon (calculés en arrière-plan)
            Column("mytags", t("track.mytags"), 140, tip=t("track.mytags_tip")),
            Column("last_played", t("track.last_played"), 100, "center", tip=t("track.last_played_tip"),
                   sort=lambda r: r.values.get("last_played") or None),
            Column("analysis", t("track.analysis"), 84, "center", tip=t("track.analysis_tip"),
                   sort=lambda r: r.values.get("analysis__n", 0)),
            Column("dup", t("track.dup"), 64, "center", tip=t("track.dup_tip"),
                   sort=lambda r: 1 if r.values.get("dup") else 0),
            # 1.4.4 (C108) : énergie de 1 à 10 (analyse, ou choisie à la main : clic droit ▸ Énergie)
            Column("energy", t("energy.column"), 58, "center", tip=t("energy.column_tip"),
                   sort=lambda r: r.values.get("energy__n") or None),
            Column("grid", "", 40, "center", sortable=False, min_width=34),   # 1.3.2 (C58) : bouton Grille et cues
        ]

        self.root.setContentsMargins(0, 0, 0, 0)
        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        self.root.addWidget(split)

        # ------------------------------------------------------------ gauche : navigation
        left = panel(role="sidebar")
        self.nav_panel, self.split = left, split
        lv = vbox(left, margins=theme.px(8), spacing=theme.px(6))
        # 1.5.0 (C278) : panneau réglable (séparateur, largeur gardée) et repliable (‹), état gardé
        nh = hbox(spacing=theme.px(4))
        nh.addWidget(label(t("lib.section").upper(), "section"), 1)
        self.fold_nav_btn = icon_button("back", lambda: self.fold_playlists(True), t("lib.playlists_fold"), size=14)
        self.fold_nav_btn.setObjectName("fold_playlists")
        nh.addWidget(self.fold_nav_btn)
        lv.addLayout(nh)
        self.nav = NavTree(self)
        self.nav.itemSelectionChanged.connect(self._nav_selected)
        self.nav.customContextMenuRequested.connect(self._nav_context)
        self.nav.itemExpanded.connect(lambda it: self._auto_group_toggled(it, True))      # 1.4.2 (C188)
        self.nav.itemCollapsed.connect(lambda it: self._auto_group_toggled(it, False))
        lv.addWidget(self.nav, 1)
        nb = hbox(spacing=theme.px(4))
        nb.addWidget(button(t("lib.playlist"), self._create_playlist, icon="plus", tooltip=t("lib.new_playlist")))
        nb.addWidget(button(t("lib.folder"), self._create_folder, icon="folder", tooltip=t("lib.new_folder")))
        self.rename_btn = icon_button("edit", self._rename_playlist, t("action.rename"))
        nb.addWidget(self.rename_btn)
        nb.addStretch(1)
        lv.addLayout(nb)
        split.addWidget(left)

        # ------------------------------------------------------------- droite : contenu
        main = QWidget()
        mv = vbox(main, margins=theme.px(14), spacing=theme.px(6))
        head = hbox()
        self.unfold_nav_btn = icon_button("go", lambda: self.fold_playlists(False), t("lib.playlists_unfold"), size=14)
        self.unfold_nav_btn.setObjectName("unfold_playlists")
        self.unfold_nav_btn.hide()
        head.addWidget(self.unfold_nav_btn, 0, Qt.AlignTop)                  # 1.5.0 (C278)
        from ..playlist_art import PlaylistArt, shown_in_style

        self.art = PlaylistArt(self._art_menu)                    # 1.5.0-rc.5 (C319) : Liquid et Classic
        if shown_in_style():
            head.addWidget(self.art, 0, Qt.AlignTop)
            head.addSpacing(theme.px(14))
        else:
            self.art.hide()                                 # B152 : jamais montrée sans parent (fenêtre éclair)
        titles = vbox(spacing=theme.px(2) if shown_in_style() else 0)
        if shown_in_style():
            titles.addStretch(1)                                    # titre en bas, à côté de l'image (maquette)
        self.title_lbl = label(t("lib.all_tracks"), "title")
        self.sub_lbl = metric(label("", "dim", wrap=True))                    # 1.4.2 (A2-3) : plus coupé à 860 px
        titles.addWidget(self.title_lbl)
        titles.addWidget(self.sub_lbl)
        head.addLayout(titles, 1)
        self.miss_btn = button(t("missing.see_in_diagnostic"), lambda: self.window().open_diagnostic("missing"),
                               icon="warn")                     # 1.3.2-rc.3 (C124) : vue « Introuvables »
        self.miss_btn.hide()
        head.addWidget(self.miss_btn)
        self.filter = line_edit(t("lib.filter"), "search")
        self.filter.setMaximumWidth(theme.px(240))
        self.filter.textEdited.connect(lambda _t: self._filter_changed())
        head.addWidget(self.filter, 0, Qt.AlignTop)
        mv.addLayout(head)

        # 1.4.0-rc.5 (B85) : barre qui s'adapte à la largeur (boutons secondaires en icône, puis dans ☰),
        # boutons à leur largeur naturelle : plus de texte coupé ni de boutons qui se chevauchent
        self.bar = bar = FitBar(spacing=theme.px(6))
        # 1.5.0 (C279) : les actions sur les sons n'apparaissent qu'avec une sélection, précédées du nombre de sons
        # sélectionnés (clic : sélection retirée)
        self.sel_btn = button("", lambda: self._clear_selection(), kind="flat", tooltip=t("lib.selection_clear"))
        self.sel_btn.setObjectName("selection_count")
        bar.add(self.sel_btn)
        self.add_btn = button(t("lib.add_to"), self._add_to, icon="plus")
        self.move_btn = button(t("lib.move_to"), self._move_to, icon="move")
        self.remove_btn = button(t("lib.remove"), self._remove, icon="close")
        self.up_btn = icon_button("up", lambda: self._move(-1), t("lib.up"))
        self.down_btn = icon_button("down", lambda: self._move(+1), t("lib.down"))
        self.save_btn = button(t("lib.save_order"), self._save_order, kind="primary", icon="check")
        self.analyse_btn = button("", self._analyse_toggle, kind="primary", icon="wave")
        self.analysis_bar = QProgressBar()
        self.analysis_bar.setTextVisible(False)
        self.analysis_bar.setRange(0, 1000)
        self.analysis_bar.setFixedWidth(theme.px(140))
        for w in (self.add_btn, self.move_btn, self.remove_btn, self.up_btn, self.down_btn, self.save_btn,
                  self.analyse_btn, self.analysis_bar):
            bar.add(w, keep_text=w is self.analyse_btn)        # « Analyser / Arrêter » toujours écrit
        bar.add_stretch()
        # 1.4.3-rc.2 (C224) : « Importer » (texte court) ; « Harmonique » passe dans le menu ☰
        self.import_btn = button(t("import_files.short"), self._import_files, icon="folder",
                                 tooltip=t("import_files.tip_short"))        # 1.4.0 (C26) ; 1.4.4 (C219)
        bar.add(self.import_btn, secondary=True)
        self.harm_btn = button(t("lib.harmonic"), self._toggle_harmonic, icon="key", tooltip=t("lib.harmonic_pick"))
        self.harm_btn.setCheckable(True)
        self.harm_btn.hide()                                     # état du filtre (coche du menu ☰), hors barre
        self.sug_btn = button(t("sug.title"), lambda: self.show_suggestions(self.sug_btn.isChecked()),
                              icon="playlist", tooltip=t("sug.tip"))           # 1.3.1 (C30)
        self.sug_btn.setCheckable(True)
        bar.add(self.sug_btn, secondary=True)
        self.cols_btn = button(t("table.columns"), self._columns_menu, icon="columns", tooltip=t("lib.columns_tip"))
        bar.add(self.cols_btn, secondary=True)
        # 1.4.3-rc.2 (C218) : la vue juste à côté de « Colonnes », son nom seul (« Préparer un set ▾ »)
        self.view_btn = button("", self._views_menu, icon="columns", tooltip=t("views.tip"))
        bar.add(self.view_btn, secondary=True, keep_text=True)
        # 1.4.4 (C239) : l'outil de transfert / synchronisation visible dans la barre, à côté du menu ☰
        self.transfer_btn = button(t("transfer.short"), lambda: self._transfer(), icon="copy",
                                   tooltip=t("transfer.menu"))
        self.transfer_btn.setObjectName("lib_transfer")
        bar.add(self.transfer_btn, secondary=True)
        self.tools_btn = icon_button("menu", self._tools_menu, t("lib.tools"))
        bar.add(self.tools_btn)
        self.delete_btn = button("", self._delete, kind="danger", icon="trash", tooltip=t("lib.delete"))
        bar.add(self.delete_btn)
        mv.addWidget(bar)

        self.banner = panel(role="banner")
        bl = hbox(self.banner, margins=theme.px(8), spacing=theme.px(8))
        bl.addWidget(icon_label("key", 16, theme.ACCENT))
        self.banner_lbl = label("")
        bl.addWidget(self.banner_lbl, 1)
        self.harm_bpm = QComboBox()                               # 1.3.1 (C30) : BPM ± x %
        self.harm_bpm.addItems([t("lib.harmonic_bpm_any"), "BPM ±3 %", "BPM ±6 %", "BPM ±10 %"])
        self.harm_bpm.setToolTip(t("lib.harmonic_bpm_tip"))
        self.harm_bpm.currentIndexChanged.connect(lambda _i: self._apply_harmonic())
        bl.addWidget(self.harm_bpm)
        bl.addWidget(icon_button("close", self._clear_harmonic, t("action.close"), size=14))
        self.banner.hide()
        mv.addWidget(self.banner)

        # 1.4.3 (C213) : liste ouverte depuis « Prêt pour le set ? » (grilles pas encore vérifiées…)
        self.focus_banner = panel(role="banner")
        fl = hbox(self.focus_banner, margins=theme.px(8), spacing=theme.px(8))
        fl.addWidget(icon_label("grid", 16, theme.WARN))
        self.focus_lbl = label("")
        fl.addWidget(self.focus_lbl, 1)
        fl.addWidget(icon_button("close", self.clear_focus, t("action.close"), size=14))
        self.focus_banner.hide()
        mv.addWidget(self.focus_banner)
        self._focus: Optional[Tuple[set, str]] = None

        # 1.4.3 (C214) : « (modifiée) » avec Enregistrer / Revenir au-dessus du tableau (vue changée seulement)
        views_row = hbox(spacing=theme.px(6))
        self.view_mod = label(t("views.modified"), "warn")
        views_row.addWidget(self.view_mod)
        self.view_save = button(t("views.save"), self._view_save, icon="check")
        self.view_revert = button(t("views.revert"), self._view_revert, icon="refresh")
        views_row.addWidget(self.view_save)
        views_row.addWidget(self.view_revert)
        views_row.addStretch(1)
        mv.addLayout(views_row)

        self.table = TrackTable(self, self.cols, reorderable=True, click_columns=("grid", "dup"))
        # 1.4.3-rc.2 (C218) : par défaut, les colonnes de la vue « Essentiel »
        self.remember_layout(self.table, "library",
                             default_hidden=("album", "format", "source", "cues") + EXTRA_COLUMNS + C113_COLUMNS
                             + ("energy",),                                           # 1.4.4 (C108)
                             new_keys=EXTRA_COLUMNS + ("cues",) + C113_COLUMNS + ("energy",))
        self.table.drag_out = True
        self._empty_no_drive()
        self.table.on_select = lambda _i: (self._refresh_buttons(), self._suggest_from_selection(),
                                           self._info_follow())
        self.table.on_double = self._play
        self.table.hover_play = False         # 1.5.0-rc.6 (C324) : plus de bouton lecture au survol des lignes
        self.table.on_cell_click = self._cell_click                 # 1.3.2 (C58) : bouton Grille et cues
        self.table.on_reordered = self._mark_dirty
        self.table.on_sort_changed = self._sort_changed
        self.table.menu_builder = self._menu
        self.table.on_delete = self._delete
        self.table.on_files_dropped = lambda paths: self.import_paths(paths)      # 1.4.0 (C26)
        from ..column_views import ColumnViews                                         # 1.4.3 (C214)

        self._views = ColumnViews(controller.settings.library_views, self.table.layout_columns())
        self._views.first_use(self.table.user_hidden)
        if self._views.migrated:                       # 1.4.3-rc.2 (C218) : vues d'origine revues
            self.table.apply_hidden(self._views.hidden(self._views.current))
            self.table.apply_order(self._views.order(self._views.current))
        self.table.on_columns_changed = self._show_view
        self._show_view()
        from ..suggestions_panel import SuggestionsPanel

        content = hbox(spacing=theme.px(8))
        # 1.4.4 (C138) : volet « Infos » à droite du tableau (I ou clic droit ▸ Infos), largeur au séparateur
        from ..track_info_panel import TrackInfoPanel

        self.info_split = QSplitter(Qt.Horizontal)
        self.info_split.setChildrenCollapsible(False)
        self.info_split.addWidget(self.table)
        self.info_panel = TrackInfoPanel(self, controller, on_close=lambda: self.show_info(False),
                                         on_playlist=self._info_playlist, on_track=self.reveal,
                                         on_stay=self._info_stay, dups_of=self._info_dups)
        self.info_panel.hide()
        self.info_split.addWidget(self.info_panel)
        self.info_split.setStretchFactor(0, 1)
        self.info_split.setStretchFactor(1, 0)
        self.info_split.splitterMoved.connect(lambda *_a: self._info_width_timer.start())
        # 1.4.4 (C138) : le séparateur change de largeur (fenêtre, volet de gauche, zoom) : la table garde sa
        # place, même quand la vue n'a pas reçu le redimensionnement (Windows : volet ouvert avant la mise en page)
        self.info_split.installEventFilter(_SplitWatch(self))
        from PySide6.QtCore import QTimer
        from PySide6.QtGui import QKeySequence, QShortcut

        self._info_width_timer = QTimer(self)
        self._info_width_timer.setSingleShot(True)
        self._info_width_timer.setInterval(600)
        self._info_width_timer.timeout.connect(self._info_keep_width)
        self.info_key = QShortcut(QKeySequence(Qt.Key_I), self.table)
        self.info_key.setContext(Qt.WidgetShortcut)
        self.info_key.activated.connect(self.toggle_info)
        content.addWidget(self.info_split, 1)
        self.suggestions = SuggestionsPanel(self, controller)
        self.suggestions.hide()
        content.addWidget(self.suggestions)
        mv.addLayout(content, 1)
        split.addWidget(main)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        split.setSizes([self._nav_width(), theme.px(900)])
        from PySide6.QtCore import QTimer as _QTimer

        self._nav_width_timer = _QTimer(self)                          # 1.5.0 (C278) : largeur gardée
        self._nav_width_timer.setSingleShot(True)
        self._nav_width_timer.setInterval(600)
        self._nav_width_timer.timeout.connect(self._nav_keep_width)
        split.splitterMoved.connect(lambda *_a: self._nav_width_timer.start())
        if getattr(controller.settings, "playlists_folded", False):
            self.fold_playlists(True, remember=False)

        controller.on("library", lambda: self.reload())
        controller.on("drive", lambda: self.reload(full=True))
        controller.on("queue", self._mark_playing)
        controller.on("player", lambda kind, _p: (self._mark_playing(), self._suggest_from_player())
                      if kind == "loaded" else None)
        controller.on("analysis", self._analysis_changed)
        controller.on("missing_files", self._missing_changed)          # 1.3.2-rc.3 (C124)
        controller.on("show_unanalysed", self.show_unanalysed)
        controller.on("open_playlist_named", self._goto_named)         # 1.4.0-rc.5 (C160)
        controller.on("import_progress", self._import_progress)
        controller.on("quality_changed", self._quality_changed)           # 1.4.0-rc.6 (C180)
        controller.on("energy_changed", self._energy_changed)             # 1.4.4 (C108)
        self._refresh_buttons()
        if controller.settings.suggestions_open:
            self.show_suggestions(True, remember=False)
        if getattr(controller.settings, "track_info_open", False):               # 1.4.4 (C138)
            self.show_info(True, remember=False)

    # ------------------------------------------------------- 1.5.0-rc.3 (C299) : lecteur flottant (LiquiDJ)
    def float_under(self, space: int) -> None:
        """La table défile sous la capsule du lecteur (marge de fin de liste : la dernière ligne remonte au-dessus) ;
        la colonne des playlists et les panneaux de droite gardent leurs boutons au-dessus de la capsule."""
        from PySide6.QtCore import Qt as _Qt

        for w in (self.nav_panel, getattr(self, "info_panel", None), getattr(self, "suggestions", None)):
            lay = w.layout() if w is not None else None
            if lay is not None:
                m = lay.contentsMargins()
                lay.setContentsMargins(m.left(), m.top(), m.right(), m.bottom() + space)
        self.table.set_bottom_inset(space)
        self.table.setHorizontalScrollBarPolicy(_Qt.ScrollBarAlwaysOff)     # sous la capsule : molette / pavé

    # ------------------------------------------------------------- 1.5.0 (C278) : panneau des playlists
    def _nav_width(self) -> int:
        w = int(getattr(self.ctrl.settings, "playlists_width", 0) or 0)
        return max(theme.px(140), min(w, theme.px(600))) if w > 0 else theme.px(220)

    def _nav_keep_width(self) -> None:
        if not self.winfo_exists() or not self.nav_panel.isVisible():
            return
        w = self.split.sizes()[0]
        if w > 0 and w != getattr(self.ctrl.settings, "playlists_width", 0):
            self.ctrl.settings.playlists_width = w
            self.ctrl.save_settings_quiet()

    def fold_playlists(self, folded: bool, remember: bool = True) -> None:
        """Replie (‹) ou rouvre (›) le panneau des playlists ; la table prend la place."""
        self.nav_panel.setVisible(not folded)
        self.unfold_nav_btn.setVisible(folded)
        if not folded:
            total = sum(self.split.sizes()) or self.split.width()
            nav = self._nav_width()
            self.split.setSizes([nav, max(1, total - nav)])
            self._glide_nav(nav, total)                  # 1.5.0-rc.5 (C315) : le volet glisse en s'ouvrant
        if remember and bool(getattr(self.ctrl.settings, "playlists_folded", False)) != folded:
            self.ctrl.settings.playlists_folded = folded
            self.ctrl.save_settings_quiet()

    def _glide_nav(self, nav: int, total: int) -> bool:
        """1.5.0-rc.5 (C315) : le volet des playlists s'ouvre en glissant (180 ms, ralenti à la fin) ; sa largeur
        finale est posée tout de suite (état et réglages), seule l'image glisse."""
        from .. import motion

        if not motion.rich() or not self.isVisible():
            return False
        from PySide6.QtCore import QEasingCurve, QVariantAnimation

        anim = QVariantAnimation(self)
        anim.setDuration(motion.SLIDE_MS)
        anim.setStartValue(0)
        anim.setEndValue(nav)
        anim.setEasingCurve(QEasingCurve.OutCubic)

        def step(v: Any) -> None:
            try:
                self.split.setSizes([int(v), max(1, total - int(v))])
            except RuntimeError:
                anim.stop()

        anim.valueChanged.connect(step)
        self._nav_anim = anim
        anim.start()
        return True

    def _slide_selection(self) -> None:
        """1.5.0-rc.5 (C315) : à la première sélection, ses actions glissent depuis le haut (animations « Toutes »)."""
        from .. import motion

        for w in (self.sel_btn, self.add_btn, self.move_btn, self.remove_btn, self.up_btn, self.down_btn,
                  self.delete_btn):
            if w.isVisible():
                motion.slide_in(w, dy=-theme.px(10))

    @property
    def playlists_folded(self) -> bool:
        return not self.nav_panel.isVisible() and self.unfold_nav_btn.isVisibleTo(self)

    # ------------------------------------------------------------- 1.4.0 (C26) : ajouter des fichiers
    def _import_files(self) -> None:
        from PySide6.QtWidgets import QFileDialog

        exts = " ".join(f"*{e}" for e in (".wav", ".aiff", ".aif", ".flac", ".mp3", ".m4a", ".aac"))
        files, _f = QFileDialog.getOpenFileNames(self, t("import_files.button"), "",
                                                 f"{t('import_files.filter')} ({exts})")
        if files:
            self.import_paths(files)

    def import_paths(self, paths: List[str], playlist: Optional[PlaylistInfo] = None) -> None:
        """Fichiers ou dossiers ajoutés à la bibliothèque ; dans la playlist visée (glissés sur elle) ou
        dans la playlist ouverte si on peut y ajouter."""
        target = playlist or (self.playlist if self.in_playlist and self.playlist is not None
                              and self.playlist.is_editable else None)
        self.ctrl.import_files(paths, [target.playlist_id] if target is not None else [])

    # ------------------------------------------------------------- 1.4.0-rc.6 (C180) : qualité supposée
    def _recompute_quality(self, tracks: List[LibraryTrack]) -> None:
        """Relit le spectre des sons choisis (en tâche de fond, sans relancer l'analyse complète)."""
        if not tracks:
            return

        def progress(i: int, n: int) -> None:
            if self.winfo_exists():
                self.sub_lbl.setText(t("quality.measuring", i=i, n=n))

        def done(fakes: int) -> None:
            if self.winfo_exists():
                self._show_header()
            self.ctrl.message("ok" if not fakes else "warn", t("quality.measured", n=fakes))

        if not self.ctrl.measure_quality(tracks, done, progress, force=True):
            self.ctrl.message("info", t("quality.busy"))
            return
        self.sub_lbl.setText(t("quality.measuring", i=0, n=len(tracks)))

    def _energy_changed(self) -> None:
        """1.4.4 (C108) : énergie choisie à la main : seule cette colonne est relue."""
        if not self.winfo_exists():
            return
        from ..energy_service import energy_values

        self.table.update_many({r.iid: energy_values(r.data) for r in self.table.all_rows() if r.data is not None})

    def _quality_changed(self) -> None:
        if self.winfo_exists() and not self._dirty and self.ctrl.library is not None:
            self._fill_table()

    def _import_progress(self, i: int, n: int) -> None:
        if not self.winfo_exists():
            return
        if n:
            self.sub_lbl.setText(t("import_files.progress", i=i, n=n))
            self.import_btn.setEnabled(False)
        else:
            self.import_btn.setEnabled(True)
            self._show_header()

    # ------------------------------------------------------------- 1.4.4 (C138) : volet « Infos »
    def show_info(self, on: bool, remember: bool = True, track: Optional[LibraryTrack] = None) -> None:
        panel = self.info_panel
        was = panel.isVisible()
        panel.setVisible(on)
        if on:
            if not was:
                self._info_size()
                from PySide6.QtCore import QTimer

                QTimer.singleShot(0, self._info_size)          # largeur réelle connue après la mise en page
            target = track or next(iter(self._selected_tracks()), None)
            if target is not None:
                panel.follow(target)
        if remember and bool(getattr(self.ctrl.settings, "track_info_open", False)) != on:
            self.ctrl.settings.track_info_open = on
            self.ctrl.save_settings_quiet()

    def toggle_info(self) -> None:
        """Touche I : ouvre le volet sur le son sélectionné, ou le referme."""
        if self.info_panel.isVisible():
            self.info_panel.close_panel()
        else:
            self.show_info(True)

    def _info_size(self) -> None:
        from ..track_info_panel import panel_width

        if not self.info_panel.isVisible():
            return
        total = self.info_split.width()
        if total <= 0:
            return
        w = panel_width(int(getattr(self.ctrl.settings, "track_info_width", 0) or 0), total)
        self.info_split.setSizes([max(1, total - w), w])
        from PySide6.QtCore import QTimer

        QTimer.singleShot(0, self._info_cap)            # 1.4.4 (C138) : revoir une fois la mise en page finie (Windows)

    def resizeEvent(self, e: Any) -> None:  # noqa: N802 (API Qt)
        super().resizeEvent(e)
        if self.info_panel.isVisible():                 # fenêtre rétrécie : la table garde sa place
            from PySide6.QtCore import QTimer

            QTimer.singleShot(0, self._info_cap)

    def _info_cap(self) -> None:
        from ..track_info_panel import panel_width

        if not self.winfo_exists() or not self.info_panel.isVisible():
            return
        total, w = self.info_split.width(), self.info_panel.width()
        want = panel_width(int(getattr(self.ctrl.settings, "track_info_width", 0) or 0), total)
        if total > 0 and w != want:
            self.info_split.setSizes([max(1, total - want), want])

    def _info_keep_width(self) -> None:
        if not self.info_panel.isVisible():
            return
        w = self.info_panel.width()
        if w > 0 and w != getattr(self.ctrl.settings, "track_info_width", 0):
            self.ctrl.settings.track_info_width = w
            self.ctrl.save_settings_quiet()

    def _info_follow(self) -> None:
        if self.info_panel.isVisible():
            sel = self._selected_tracks()
            if sel:
                self.info_panel.follow(sel[0])

    def _info_refresh(self) -> None:
        """Liste relue : le son du volet à jour (ou retiré)."""
        shown = self.info_panel.track
        if shown is None:
            return
        row = self.table.row(str(shown.content_id))
        fresh = row.data if row is not None and row.data is not None else \
            next((x for x in self.all_tracks if x.content_id == shown.content_id), None)
        self.info_panel.refresh(fresh)

    def _info_stay(self, track: LibraryTrack) -> None:
        """Question « modifications non enregistrées » ▸ Rester : la sélection revient sur ce son."""
        if self.table.row(str(track.content_id)) is not None:
            self.table.select([str(track.content_id)])

    def _info_playlist(self, pid: int) -> None:
        it = self._items.get(f"p{pid}")
        if it is not None:
            self.nav.setCurrentItem(it)                      # ordre non enregistré : la question habituelle
        else:
            self._goto(f"p{pid}")

    def _info_dups(self, cid: int) -> Optional[List[LibraryTrack]]:
        """Doublons déjà connus (colonne Doublon calculée), None sinon : rien n'est cherché pour le volet."""
        d = (getattr(self, "_extras", None) or {}).get(cid)
        if not d or "dup" not in d:
            return None
        ids = set(d.get("dup") or [])
        return [x for x in self.all_tracks if x.content_id in ids]

    # ------------------------------------------------------------- 1.3.1 (C30) : suggestions
    def show_suggestions(self, on: bool, remember: bool = True) -> None:
        self.suggestions.setVisible(on)
        self.sug_btn.setChecked(on)
        if remember and self.ctrl.settings.suggestions_open != on:
            self.ctrl.settings.suggestions_open = on
            self.ctrl.save_settings_quiet()
        if on:
            sel = self._selected_tracks()[:1]
            if sel:
                self.suggestions.set_reference(sel[0])
            else:
                self._suggest_from_player()
            self.suggestions.refresh()

    def _suggest_from_selection(self) -> None:
        if self.suggestions.isVisible():
            sel = self._selected_tracks()
            if len(sel) == 1:
                self.suggestions.set_reference(sel[0])

    def _suggest_from_player(self) -> None:
        if not self.suggestions.isVisible():
            return
        cid = self.ctrl.current_library_id()
        found = [x for x in self.all_tracks if x.content_id == cid]
        if found:
            self.suggestions.set_reference(found[0])

    # =============================================================== chargement
    def on_show(self) -> None:
        if self._loaded_for != self._drive_key():
            self.reload(full=True)

    def _drive_key(self) -> str:
        return str(self.ctrl.drive.root) if self.ctrl.drive else ""

    def reload(self, full: bool = False) -> None:
        """Recharge la base. L'ordre non enregistré n'est jamais écrasé par un rafraîchissement
        automatique (téléchargement terminé…) : seul le volet de gauche est mis à jour."""
        if not self.winfo_exists():
            return
        if not self.ctrl.has_library:
            self.playlists, self.all_tracks, self.stats, self._dirty = [], [], {}, False
            self._orphans = None
            self._cue_marks = None
            self._loaded_for = ""
            self._fill_nav()
            self._empty_no_drive()
            self.table.set_rows([], reset_sort=True)
            self._show_header()
            self._refresh_buttons()
            return
        key = self._drive_key()
        if full or not self.all_tracks:
            self.table.show_skeleton()
        # 1.4.3-rc.2 (B121) : sons retirés de la playlist ouverte (ou supprimés) : les lignes sortent du tableau
        # tout de suite, la liste n'est pas rechargée (tri, défilement et sélection gardés)
        kept_rows = not full and self._drop_removed_rows()

        def ok(data: Dict[str, Any]) -> None:
            if key != self._drive_key() or not self.winfo_exists():
                return
            # 1.5.0 (C269) : sons ajoutés ou changés (analyse, titre corrigé…) depuis le dernier chargement
            before = track_marks(self.all_tracks) if (not full and self.all_tracks and self._loaded_for == key) else None
            self._loaded_for = key
            self.playlists, self.all_tracks, self.stats = data["playlists"], data["tracks"], data.get("stats", {})
            if before is not None:
                QTimer.singleShot(0, lambda b=before: self._flash_changed(b))
            if full:
                self.current, self._dirty = ALL, False
                self._focus = None                                      # 1.4.3 (C213)
                self.info_panel.refresh(None)                           # 1.4.4 (C138) : autre bibliothèque
                self._apply_list_view()                                 # 1.4.3 (C214) : vue de cette bibliothèque
            if self.current not in SPECIAL and int(self.current[1:]) not in {p.playlist_id for p in self.playlists}:
                self.current, self._dirty = ALL, False
            self._count_orphans()
            self._read_cue_marks()                                      # 1.4.1 (C60)
            self._read_extras()                                         # 1.4.2 (C113)
            self.ctrl.check_missing_files(self.all_tracks)              # 1.3.2-rc.3 (C124)
            if self._harmonic is not None:
                self._harmonic = next((x for x in self.all_tracks if x.content_id == self._harmonic.content_id), None)
            ref = self.suggestions.ref                           # C30 : infos à jour (analyse, BPM)
            if ref is not None:
                self.suggestions.ref = next((x for x in self.all_tracks if x.content_id == ref.content_id), None)
            if self.suggestions.isVisible():
                self.suggestions.refresh()
            self._fill_nav()
            if self._dirty or kept_rows:
                self._show_header()
                self._refresh_buttons()
                return
            self._fill_table()

        self.ctrl.load_library(ok)

    def _flash_changed(self, before: Dict[int, Any]) -> None:
        """1.5.0 (C269) : bref flash des lignes ajoutées ou changées (analyse terminée, titre corrigé…)."""
        if not self.winfo_exists():
            return
        now = track_marks(self.all_tracks)
        changed = [str(cid) for cid, mark in now.items() if cid in before and before.get(cid) != mark]
        added = [str(cid) for cid in now if cid not in before]           # 1.5.0-rc.5 (C315) : sons qui arrivent
        if (changed or added) and len(changed) + len(added) <= 200:   # un rechargement complet n'est pas « un changement »
            self.table.flash(changed, arrived=added)

    def _drop_removed_rows(self) -> bool:
        """1.4.3-rc.2 (B121) : vrai si l'écriture en cours n'a fait que retirer des sons, déjà ôtés du tableau."""
        take = getattr(self.ctrl, "take_removal", None)
        removal = take() if take is not None else None
        if removal is None or self._dirty:
            return False
        pid, ids = removal
        if pid and self.current != f"p{pid}":
            return False                                  # retrait d'une autre playlist : rien d'affiché ne change
        if not pid and self.current not in SPECIAL and (self.playlist is None or self.playlist.is_folder):
            return False
        self.table.remove_rows([str(c) for c in ids])
        if pid and self.in_playlist:                     # « # » : positions renumérotées comme dans la base
            rows = sorted(self.table.all_rows(), key=lambda r: (r.data.sequence if r.data else 0))
            import dataclasses

            for n, r in enumerate(rows, start=1):
                if r.data is not None and r.data.sequence != n:
                    r.data = dataclasses.replace(r.data, sequence=n)
                self.table.update_values(r.iid, pos=n)
        return True

    # ----------------------------------------------------------------- navigation
    def _fill_nav(self) -> None:
        self._reverting = True
        self.nav.clear()
        self._items = {}
        self._by_iid = {f"p{p.playlist_id}": p for p in self.playlists}

        def item(parent: Any, iid: str, text: str, color: str = "", icon: str = "playlist",
                 count: Any = "") -> QTreeWidgetItem:
            it = QTreeWidgetItem([text, str(count)])
            it.setData(0, Qt.UserRole, iid)
            it.setIcon(0, qicon(icon, 16, color or theme.DIM))
            it.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
            it.setForeground(1, _qcolor(theme.faint_text()))
            if color:
                it.setForeground(0, _qcolor(color))
            (parent.addChild(it) if isinstance(parent, QTreeWidgetItem) else self.nav.addTopLevelItem(it))
            self._items[iid] = it
            return it

        item(None, ALL, t("lib.all_tracks"), icon="music", count=len(self.all_tracks))
        # 1.4.2 (C188) : les listes automatiques sous un groupe repliable ; rien ne disparaît sans trace (le
        # groupe garde sa place, prend la couleur de la liste la plus urgente et dit ce qu'il contient).
        todo = self._unanalysed_count()
        miss = len(self._missing_tracks())                                                            # C124
        group = item(None, AUTO, t("lib.auto_lists"), theme.ERR if miss else theme.WARN if todo else "",
                     icon="folder")
        group.setFlags(Qt.ItemIsEnabled)                     # pas une liste : jamais sélectionné ni ouvert
        group.setToolTip(0, t("lib.auto_lists_tip_short"))          # 1.4.4 (C219) : bulle courte
        item(group, TODO, t("lib.unanalysed"), theme.WARN if todo else "", icon="wave", count=todo)
        orph = getattr(self, "_orphans", None)
        item(group, ORPH, t("lib.orphans"), theme.SKY if orph else "", icon="unlisted",                  # C56
             count="" if orph is None else len(orph))
        item(group, MISS, t("lib.missing"), theme.ERR if miss else "", icon="warn", count=miss)
        marks = getattr(self, "_cue_marks", None)                                                     # C60
        item(group, NOCUE, t("lib.no_cues"), "", icon="grid", count="" if marks is None else len(self._no_cue_tracks()))
        tempo_n = len(self._tempo_tracks())                                                           # C69
        tempo_todo = len(self._tempo_pending())                                                       # C16
        item(group, TEMPO, t("lib.tempo_changes"), theme.WARN if tempo_todo else theme.SKY if tempo_n else "",
             icon="wave", count=tempo_n)
        group.setExpanded(bool(getattr(self.ctrl.settings, "auto_lists_open", True)))
        self._auto_group_counts(group)
        children: Dict[int, List[PlaylistInfo]] = {}
        for p in self.playlists:
            children.setdefault(p.parent_id, []).append(p)
        known = {p.playlist_id for p in self.playlists}

        def add(parent: Any, parent_id: int) -> None:
            for p in sorted(children.get(parent_id, []), key=lambda q: (q.sequence, q.name.lower())):
                iid = f"p{p.playlist_id}"
                watch = self._is_watch_playlist(p)                        # 1.4.0-rc.5 (C160)
                it = item(parent, iid, p.name, icon="folder" if p.is_folder else "watch" if watch else "playlist",
                          count="" if p.is_folder else p.track_count)
                if p.is_folder and theme.folder_color():                  # 1.5.0-rc.3 (C297) : dossier orange
                    it.setIcon(0, qicon("folder", 16, theme.folder_color()))
                if watch:                                                  # 1.4.0-rc.6 : œil en couleur, bulle
                    it.setIcon(0, qicon("watch", 16, theme.ACCENT))
                    it.setToolTip(0, t("watch.empty_title"))
                if p.is_folder:
                    it.setFirstColumnSpanned(True)                         # 1.4.2 (A2-3) : pas de nombre
                    add(it, p.playlist_id)
                    it.setExpanded(True)

        add(None, 0)
        for orphan in [pid for pid in children if pid != 0 and pid not in known]:
            add(None, orphan)          # parent introuvable : à la racine plutôt que perdu
        if self.current not in self._items:
            self.current = ALL
        self._select_nav(self.current)
        self._reverting = False

    def _auto_group_counts(self, group: QTreeWidgetItem) -> None:
        """1.4.2 (C188) : groupe replié, son total à droite (sons à analyser + introuvables) ; déplié, rien."""
        # 1.4.2 (A2-3) : sans nombre, le nom prend aussi la place de la colonne des nombres (« Listes automatiqu… »)
        group.setFirstColumnSpanned(group.isExpanded())
        if group.isExpanded():
            group.setText(1, "")
            return
        todo, miss = self._unanalysed_count(), len(self._missing_tracks())
        group.setText(1, str(todo + miss) if todo + miss else "")

    def _auto_group_toggled(self, it: QTreeWidgetItem, opened: bool) -> None:
        """1.4.2 (C188) : état du groupe retenu entre les sessions."""
        if self._reverting or it.data(0, Qt.UserRole) != AUTO:
            return
        self._auto_group_counts(it)
        if bool(getattr(self.ctrl.settings, "auto_lists_open", True)) != opened:
            self.ctrl.settings.auto_lists_open = opened
            self.ctrl.settings.save()

    def _select_nav(self, iid: str) -> None:
        it = self._items.get(iid)
        if it is not None:
            old, self._reverting = self._reverting, True
            self.nav.setCurrentItem(it)
            self._reverting = old

    def _nav_selected(self) -> None:
        if self._reverting:
            return
        it = self.nav.currentItem()
        new = it.data(0, Qt.UserRole) if it is not None else None
        if not new or new == self.current:
            return
        if self._dirty:
            self._select_nav(self.current)

            def discard() -> None:
                self._dirty = False
                self._goto(new)

            ConfirmDialog(self, t("lib.unsaved_title"), t("lib.unsaved_msg"), discard,
                          confirm_text=t("lib.unsaved_leave"), danger=True)
            return
        self._goto(new)

    @staticmethod
    def _is_watch_playlist(p: Optional[PlaylistInfo]) -> bool:
        """1.4.0-rc.5 (C160) : la playlist où le dossier surveillé range ses sons.
        1.4.0-rc.6 (C160) : son nom dans toutes les langues (créée en français, lue en anglais…) et l'ancien nom
        (« Importés »), tant qu'elle n'a pas encore été renommée par un nouvel import."""
        from ..ctrl.imports import old_watch_playlists, watch_playlist_names

        return p is not None and not p.is_folder and p.name in watch_playlist_names() + old_watch_playlists()

    def _watch_member(self, x: LibraryTrack) -> bool:
        """1.4.0-rc.6 (C160) : son rangé dans la playlist du dossier surveillé (ajouté avant la 1.4.0-rc.5,
        donc absent du registre)."""
        member = getattr(self, "_member", None) or {}
        pids = {p.playlist_id for p in self.playlists if self._is_watch_playlist(p)}
        return bool(pids) and bool(pids & set(member.get(x.content_id, ()) or ()))

    def _goto_named(self, name: str) -> None:
        """Ouvre une playlist par son nom (lien du message « 1 son ajouté depuis le dossier surveillé »)."""
        found = next((p for p in self.playlists if p.name == name and not p.is_folder), None)
        if found is not None:
            self.ctrl._emit("navigate", "library")
            self._goto(f"p{found.playlist_id}")

    def _goto(self, iid: str) -> None:
        self.current = iid
        self._select_nav(iid)
        self.filter.clear()
        self.table.set_filter("")
        if self._focus is not None:                       # 1.4.3 (C213) : une autre liste : filtre retiré
            self._focus = None
            self._apply_harmonic()
        self._apply_list_view()
        self._fill_table()

    # ------------------------------------------------------------------ 1.4.3 (C214) : vues de colonnes
    def _list_key(self) -> str:
        return f"{self._drive_key()}|{self.current}"

    def _apply_list_view(self) -> None:
        """La vue retenue pour cette liste (s'il y en a une) remplace la vue en cours."""
        view = self._views.for_list(self._list_key())
        if view and (view != self._views.current
                     or self._views.modified(self.table.user_hidden, self.table.column_order())):
            self._views.select(view)
            self.table.apply_hidden(self._views.hidden(view))
            self.table.apply_order(self._views.order(view))
        self._show_view()

    def _show_view(self) -> None:
        # 1.4.3-rc.3 (B126) : colonne Doublon tout juste affichée : doublons calculés maintenant
        if getattr(self, "_extras_dups", True) is False and getattr(self, "_extras", None) is not None \
                and self._dup_shown():
            self._read_extras()
        if not hasattr(self, "view_btn"):
            return
        view = self._views.current
        self.bar.set_text(self.view_btn, self._views.name(view) + "  ▾")
        modified = self._views.modified(self.table.user_hidden, self.table.column_order())
        for w in (self.view_mod, self.view_save, self.view_revert):
            w.setVisible(modified)

    def select_view(self, view: str, remember: bool = True) -> None:
        """Choix d'une vue (menu « Vue ») : colonnes appliquées, retenue pour la liste ouverte."""
        self._views.select(view, self._list_key() if remember else "")
        self.table.apply_hidden(self._views.hidden(view))
        self.table.apply_order(self._views.order(view))
        self.ctrl.save_settings_quiet()
        self._show_view()

    def _views_entries(self) -> list:
        cur = self._views.current
        entries: list = []
        for view in self._views.ids():
            name = self._views.name(view)
            entries.append((("✓ " if view == cur else "    ") + name, lambda v=view: self.select_view(v)))
        entries += [None, (t("views.new") + "…", self._view_new, "plus")]
        if self._views.is_custom(cur):
            entries += [(t("views.rename") + "…", self._view_rename, "edit"),
                        (t("views.delete"), self._view_delete, "trash")]
        elif self._views.is_changed_builtin(cur):
            entries.append((t("views.restore"), self._view_restore, "refresh"))
        entries += [None, (t("table.columns") + "…", self._columns_menu, "columns")]
        return entries

    def _views_menu(self) -> None:
        b = self.view_btn if self.view_btn.isVisible() else self.tools_btn       # bouton sorti de la barre
        popup_menu(b, self._views_entries(), b.mapToGlobal(b.rect().bottomLeft()))

    def _view_save(self) -> None:
        view = self._views.current
        self._views.save(view, self.table.user_hidden, self.table.column_order())
        self.ctrl.save_settings_quiet()
        self.ctrl.message("ok", t("views.saved", name=self._views.name(view)))
        self._show_view()

    def _view_revert(self) -> None:
        self.table.apply_hidden(self._views.hidden(self._views.current))
        self.table.apply_order(self._views.order(self._views.current))
        self._show_view()

    def _view_new(self) -> None:
        def create(name: str) -> None:
            view = self._views.create(name, self.table.user_hidden, self.table.column_order())
            self.select_view(view)
            self.ctrl.message("ok", t("views.saved", name=self._views.name(view)))

        TextInputDialog(self, t("views.new"), t("views.name_prompt"), create, confirm_text=t("action.create"))

    def _view_rename(self) -> None:
        view = self._views.current

        def rename(name: str) -> None:
            self._views.rename(view, name)
            self.ctrl.save_settings_quiet()
            self._show_view()

        TextInputDialog(self, t("views.rename"), t("views.name_prompt"), rename, initial=self._views.name(view),
                        confirm_text=t("action.rename"))

    def _view_delete(self) -> None:
        view = self._views.current
        name = self._views.name(view)

        def go() -> None:
            self._views.delete(view)
            self.select_view(self._views.current, remember=False)

        ConfirmDialog(self, t("views.delete"), t("views.delete_msg", name=name), go, confirm_text=t("action.delete"),
                      danger=True)

    def _view_restore(self) -> None:
        view = self._views.current
        self._views.restore_builtin(view)
        self.select_view(view, remember=False)

    # ---------------------------------------------- 1.4.3 (C213) : sons montrés depuis « Prêt pour le set ? »
    def show_tracks(self, ids: Any, title: str, view: str = "") -> None:
        """Ouvre « Tous les sons » sur ces sons seulement (bandeau avec ✕), dans la vue `view` si donnée."""
        self.ctrl._emit("navigate", "library")
        wanted = {int(i) for i in ids}
        if self.current != ALL:
            self._goto(ALL)
        if view:
            self.select_view(view, remember=False)
        self._focus = (wanted, title)
        self._apply_harmonic()

    def clear_focus(self) -> None:
        self._focus = None
        self._apply_harmonic()

    @property
    def playlist(self) -> Optional[PlaylistInfo]:
        return self._by_iid.get(self.current)

    @property
    def in_playlist(self) -> bool:
        p = self.playlist
        return p is not None and not p.is_folder

    def _drop_on(self, target: PlaylistInfo, ids: List[int]) -> None:
        """Titres glissés sur une playlist de l'arbre : ajoutés à la fin."""
        if not ids or (self.in_playlist and self.playlist.playlist_id == target.playlist_id):
            return
        self.ctrl.add_to_playlists(ids, [target.playlist_id])
        self.blink_playlists([target.playlist_id])                    # 1.5.0 (C269)

    def blink_playlists(self, pids: List[int]) -> bool:
        """1.5.0 (C269) : la playlist visée par un ajout clignote une fois (400 ms), retrouvée à chaque image
        (l'arbre peut être reconstruit pendant l'écriture)."""
        from PySide6.QtCore import QVariantAnimation
        from PySide6.QtGui import QBrush, QColor

        from .. import motion

        if not pids or not motion.enabled():
            return False
        keys = [f"p{p}" for p in pids]
        anim = QVariantAnimation(self)
        anim.setDuration(motion.FLASH_MS)
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)

        def paint(k: Any) -> None:
            for key in keys:
                it = self._items.get(key)
                if it is None:
                    continue
                try:
                    if float(k) <= 0.001:
                        it.setBackground(0, QBrush())
                        it.setBackground(1, QBrush())
                    else:
                        c = QColor(theme.ACCENT)
                        c.setAlphaF(0.45 * float(k))
                        it.setBackground(0, QBrush(c))
                        it.setBackground(1, QBrush(c))
                except RuntimeError:
                    pass

        anim.valueChanged.connect(paint)
        anim.finished.connect(lambda: paint(0.0))
        self._blink_anim = anim
        anim.start()
        return True

    # -------------------------------------------------------------------- tableau
    def _count_orphans(self) -> None:
        """1.3.2 (C56) : compte (hors du fil de l'interface) les sons qui ne sont dans aucune playlist.
        1.4.0 (C103) : la même lecture donne les playlists de chaque son (colonne « Playlists »)."""
        key = self._drive_key()
        ids = [x.content_id for x in self.all_tracks]

        def ok(member: Dict[int, List[int]]) -> None:
            if not self.winfo_exists() or key != self._drive_key():
                return
            self._member = dict(member)
            found = {cid for cid in ids if not member.get(cid)}
            self._orphans = set(found)
            it = self._items.get(ORPH)
            if it is not None:
                try:
                    it.setText(1, str(len(self._orphans)))
                    color = theme.SKY if self._orphans else ""                       # 1.3.2-rc.2 (C56)
                    it.setIcon(0, qicon("unlisted", 16, color or theme.DIM))
                    it.setForeground(0, _qcolor(color or theme.TEXT))
                except RuntimeError:
                    pass
            watch_rows = any(self._is_watch_playlist(p) for p in self.playlists) and not self.table.isColumnHidden(
                self.table.column_index("source"))           # 1.4.0-rc.6 (C160) : œil des sons d'avant la rc.5
            show_pl = not self.table.isColumnHidden(self.table.column_index("playlists"))
            if not self._dirty and self.current == ORPH:
                self._fill_table()
            elif not self._dirty and (watch_rows or show_pl):
                # 1.4.3 (A1-9) : cellules mises à jour au lieu d'un 2e remplissage complet du tableau
                vals: Dict[str, Dict[str, Any]] = {}
                for r in self.table.all_rows():
                    x = r.data
                    if x is None:
                        continue
                    v: Dict[str, Any] = {}
                    if show_pl:
                        v.update(self._playlist_values(x))
                    if watch_rows:
                        v.update(self._source_values(x))
                    vals[r.iid] = v
                self.table.update_many(vals)
                self._show_header()
            elif self.current == ALL:
                self._show_header()

        self.ctrl.playlist_membership(ids, ok)

    def _playlist_names(self, cid: int) -> List[str]:
        """1.4.0 (C103) : noms des playlists d'un son, dans l'ordre de l'arbre."""
        order = {p.playlist_id: i for i, p in enumerate(self.playlists)}
        names = {p.playlist_id: p.name for p in self.playlists}
        pids = sorted((pid for pid in (getattr(self, "_member", {}) or {}).get(cid, []) if pid in names),
                      key=lambda pid: order.get(pid, 0))
        return [names[pid] for pid in pids]

    def _playlist_paths(self, cid: int) -> List[Tuple[int, str]]:
        """(identifiant, « Dossier ▸ Playlist ») pour chaque playlist du son."""
        by_id = {p.playlist_id: p for p in self.playlists}
        out = []
        for pid in (getattr(self, "_member", {}) or {}).get(cid, []):
            p, parts, guard = by_id.get(pid), [], 0
            while p is not None and guard < 20:
                parts.insert(0, p.name)
                p, guard = by_id.get(p.parent_id), guard + 1
            if parts:
                out.append((pid, " ▸ ".join(parts)))
        return out

    def _orphan_tracks(self) -> List[LibraryTrack]:
        orph = getattr(self, "_orphans", None) or set()
        return [x for x in self.all_tracks if x.content_id in orph]

    def _unanalysed(self) -> List[LibraryTrack]:
        """1.3.2-rc.3 (B49) : sans les sons dont le fichier est introuvable (ils ne peuvent pas l'être)."""
        missing = self.ctrl.missing_files
        return [x for x in self.all_tracks if not x.is_analysed and x.content_id not in missing]

    def _missing_tracks(self) -> List[LibraryTrack]:
        missing = self.ctrl.missing_files
        return [x for x in self.all_tracks if x.content_id in missing]

    def _missing_tip(self, cid: int) -> str:
        drive = self.ctrl.missing_files.get(cid)
        if drive is None:
            return ""
        return t("lib.missing_tip_offline", drive=drive) if drive else t("lib.missing_tip")

    def _missing_changed(self) -> None:
        """1.3.2-rc.3 (C124) : vérification des fichiers finie : compteurs de l'arbre et lignes à jour."""
        if not self.winfo_exists():
            return
        for iid, n, color, icon in ((MISS, len(self._missing_tracks()), theme.ERR, "warn"),
                                    (TODO, self._unanalysed_count(), theme.WARN, "wave")):
            it = self._items.get(iid)
            if it is None:
                continue
            try:
                it.setText(1, str(n))
                it.setIcon(0, qicon(icon, 16, color if n else theme.DIM))
                it.setForeground(0, _qcolor(color if n else theme.TEXT))
            except RuntimeError:
                return
        if self.current in (MISS, TODO) and not self._dirty:
            self._fill_table()
            return
        for row in self.table.all_rows():
            x = row.data
            if x is None:
                continue
            tip = self._missing_tip(x.content_id)
            want = bool(tip)
            if want != ("missing" in row.tags) or row.values.get("_tip", "") != tip:
                row.values["_tip"] = tip
                tags = tuple(tg for tg in row.tags if tg != "missing") + (("missing",) if want else ())
                self.table.set_tags(row.iid, *tags)
        self._show_header()

    def _unanalysed_count(self) -> int:
        return len(self._unanalysed())

    def _source_values(self, x: LibraryTrack) -> Dict[str, str]:
        """Source d'un son ; 1.4.0-rc.5 (C160) : « Dossier surveillé » avec l'œil et une bulle (dossier, date)."""
        from ...core import watched

        # 1.4.0-rc.6 (C160) : le dossier surveillé d'abord (un achat Bandcamp porte souvent une adresse dans ses
        # tags) ; sinon un son de la playlist du dossier surveillé (ajouté avant la rc.5, pas dans le registre)
        info = watched.lookup_track(x)
        if info:
            return {"source": t("watch.source"), "source__icon": "watch",
                    "source__tip": t("watch.source_tip", folder=info.get("folder", ""), date=date_text(info.get("date", "")))}
        src = source_from_url(x.source_url)
        if src:
            return {"source": src}
        if self._watch_member(x):
            return {"source": t("watch.source"), "source__icon": "watch", "source__tip": t("watch.source_tip_old")}
        return {"source": ""}

    def _track_row(self, x: LibraryTrack, pos: bool) -> Row:
        return Row(
            str(x.content_id),
            {"pos": x.sequence if pos else "", "key": x.camelot or "", "title": x.title, "artist": x.artist,
             "album": x.album or "", "bpm": f"{x.bpm:.0f}" if x.bpm else "—",
             "duration": format_duration(x.duration_seconds), "format": _fmt(x), "added": date_text(x.date_added),
             **self._source_values(x), "grid": "1" if x.is_analysed else "", **extra_values(x),
             **self._playlist_values(x), **self._cue_values(x), **self._extra_values(x), **tempo_values(x),
             "_tip": self._missing_tip(x.content_id)},
            ("missing",) if x.content_id in self.ctrl.missing_files else (), x,
        )

    def _cue_values(self, x: LibraryTrack) -> Dict[str, Any]:
        marks = getattr(self, "_cue_marks", None)
        return cue_values(marks.get(x.content_id) if marks else None)

    # ------------------------------------------------------------------ 1.4.1 (C60) : cues placés
    def _read_cue_marks(self) -> None:
        """Lit (hors du fil de l'interface) les cues de tous les sons : colonne « Cues », entrée « Sans hot cue »."""
        key, tracks = self._drive_key(), list(self.all_tracks)

        def ok(marks: Dict[int, Any]) -> None:
            if not self.winfo_exists() or key != self._drive_key():
                return
            old_marks = self._cue_marks if getattr(self, "_marks_for", None) == key else None
            self._cue_marks = dict(marks)
            self._marks_for = key
            if old_marks:                                       # 1.5.0 (C269) : cue posé ou retiré : flash
                moved = [str(c) for c in set(marks) | set(old_marks) if marks.get(c) != old_marks.get(c)]
                if 0 < len(moved) <= 200:
                    QTimer.singleShot(0, lambda m=moved: self.winfo_exists() and self.table.flash(m))
            it = self._items.get(NOCUE)
            if it is not None:
                try:
                    it.setText(1, str(len(self._no_cue_tracks())))
                except RuntimeError:
                    pass
            if self.current == NOCUE and not self._dirty:
                self._fill_table()
                return
            self.table.update_many({r.iid: cue_values(marks.get(r.data.content_id))
                                    for r in self.table.all_rows() if r.data is not None})

        self.ctrl.cue_marks(tracks, ok)

    # ------------------------------------------------------------------ 1.4.2 (C113) : nouvelles colonnes
    def _dup_shown(self) -> bool:
        """1.4.3-rc.3 (B126) : colonne Doublon affichée (sinon, aucune recherche de doublons au chargement)."""
        try:
            return not self.table.isColumnHidden(self.table.column_index("dup"))
        except Exception:  # noqa: BLE001 - colonne absente : rien à calculer
            log.debug("Dup column state unknown", exc_info=True)
            return False

    def _read_extras(self) -> None:
        key, tracks = self._drive_key(), list(self.all_tracks)
        dups = self._dup_shown()
        self._extras_dups = dups

        def ok(extras: Dict[int, Dict[str, Any]]) -> None:
            if not self.winfo_exists() or key != self._drive_key():
                return
            self._extras = dict(extras)
            self._show_mytags_once()
            self.table.update_many({r.iid: self._extra_values(r.data)
                                    for r in self.table.all_rows() if r.data is not None})

        self.ctrl.track_extras(tracks, ok, dups=dups)

    def _show_mytags_once(self) -> None:
        """La colonne My Tags s'affiche d'elle-même la première fois qu'une bibliothèque en a (ensuite, le
        choix de l'utilisateur est gardé)."""
        s = self.ctrl.settings
        if getattr(s, "mytags_column_shown", False):
            return
        if not any((d or {}).get("mytags") for d in (getattr(self, "_extras", None) or {}).values()):
            return
        s.mytags_column_shown = True
        self.ctrl.save_settings_quiet()
        try:
            self.table.set_column_visible("mytags", True)
        except Exception:  # noqa: BLE001
            log.debug("Ignored error in _show_mytags_once", exc_info=True)  # 1.4.3 (A3-4)

    def _extra_values(self, x: Optional[LibraryTrack]) -> Dict[str, Any]:
        if x is None:
            return {}
        d = (getattr(self, "_extras", None) or {}).get(x.content_id)
        checked = bool(d and d.get("grid_checked"))
        pending = d is not None and x.is_analysed and not checked and bool(tempo_values(x))       # 1.4.3 (C16)
        if not x.is_analysed:
            an, n, color = t("lib.an_none"), 0, theme.WARN
        elif checked:
            an, n, color = t("lib.an_checked"), 2, theme.ACCENT
        elif pending:
            an, n, color = t("lib.an_tempo"), 1, theme.WARN
        elif d is not None and downbeat_pending(x):                  # 1.4.4 (B125) : même colonne, même couleur
            an, n, color = t("lib.an_downbeat"), 1, theme.WARN
        else:
            an, n, color = t("lib.an_auto"), 1, ""
        out: Dict[str, Any] = {"analysis": an, "analysis__n": n}
        if color:
            out["analysis__color"] = color
        if x.is_analysed:
            out.update(tempo_values(x, None if d is None else checked))
        if d is None:
            out.update({"mytags": "", "last_played": "", "dup": ""})
            return out
        out["mytags"] = ", ".join(d.get("mytags") or [])
        out["last_played"] = d.get("last_played") or ""
        dup = d.get("dup") or []
        out["dup"] = "⧉" if dup else ""
        if dup:
            out["dup__tip"] = plural("lib.dup_one", "lib.dup_many", len(dup))
            out["dup__color"] = theme.WARN
        return out

    def _open_dup(self, x: LibraryTrack) -> None:
        d = (getattr(self, "_extras", None) or {}).get(x.content_id) or {}
        ids = [x.content_id] + list(d.get("dup") or [])
        if len(ids) < 2:
            return
        from ..duplicates_dialog import DuplicatesDialog

        win = self.window()
        current = win.stack.currentWidget() if hasattr(win, "stack") else None
        if hasattr(win, "_diag_pages") and current in win._diag_pages():
            win._drop_diag_page(current, then=lambda: DuplicatesDialog(win, self.ctrl, focus_ids=ids))
        else:
            DuplicatesDialog(win, self.ctrl, focus_ids=ids)

    def _tempo_tracks(self) -> List[LibraryTrack]:
        """1.4.3 (C69) : sons dont l'analyse a vu le tempo changer."""
        out = []
        for x in self.all_tracks:
            p = tempo_profile_of(x) if x.is_analysed else None
            if p is not None and p.kind:
                out.append(x)
        return out

    def _tempo_pending(self) -> List[LibraryTrack]:
        """1.4.3 (C16) : sons au tempo qui change dont la grille n'a pas encore été validée."""
        extras = getattr(self, "_extras", None)
        if not extras:
            return []
        return [x for x in self._tempo_tracks()
                if x.content_id in extras and not extras[x.content_id].get("grid_checked")]

    def _no_cue_tracks(self) -> List[LibraryTrack]:
        marks = getattr(self, "_cue_marks", None) or {}
        return [x for x in self.all_tracks if x.content_id in marks and not marks[x.content_id].hot]

    def _playlist_values(self, x: LibraryTrack) -> Dict[str, str]:
        if getattr(self, "_member", None) is None:
            return {"playlists": ""}
        names = self._playlist_names(x.content_id)
        tip = "\n".join(path for _pid, path in self._playlist_paths(x.content_id))
        return {"playlists": ", ".join(names) if names else "—", "playlists__tip": tip or t("lib.in_no_playlist")}

    def _cell_click(self, iid: str, key: str) -> None:
        row = self.table.row(iid)
        x = row.data if row is not None else None
        if key == "grid" and x is not None and x.is_analysed:
            self.ctrl._emit("open_grid", x)
        elif key == "dup" and x is not None and row.values.get("dup"):          # 1.4.2 (C113)
            self._open_dup(x)

    def _columns_menu(self) -> None:
        b = self.cols_btn if self.cols_btn.isVisible() else self.tools_btn     # 1.4.0-rc.5 (B85) : bouton replié
        self.table.columns_menu(b.mapToGlobal(b.rect().bottomLeft()))

    def _fill_table(self) -> None:
        self._show_header()
        self._refresh_buttons()
        if self.current == TODO:
            self.table.set_empty("check", t("lib.empty_todo_title"))
            self._apply_rows(self._unanalysed(), pos=False)
            return
        if self.current == ORPH:                                   # 1.3.2 (C56)
            self.table.set_empty("check", t("lib.empty_orphans_title"))
            self._apply_rows(self._orphan_tracks(), pos=False)
            return
        if self.current == MISS:                                   # 1.3.2-rc.3 (C124)
            self.table.set_empty("check", t("lib.empty_missing_title"))
            self._apply_rows(self._missing_tracks(), pos=False)
            return
        if self.current == NOCUE:                                  # 1.4.1 (C60)
            if getattr(self, "_cue_marks", None) is None:
                self.table.show_skeleton()                         # cues en cours de lecture
                return
            self.table.set_empty("check", t("lib.empty_no_cues_title"))
            self._apply_rows(self._no_cue_tracks(), pos=False)
            return
        if self.current == TEMPO:                                  # 1.4.3 (C69)
            self.table.set_empty("check", t("lib.empty_tempo_title"))
            self._apply_rows(self._tempo_tracks(), pos=False)
            return
        if self.current == ALL or self.playlist is None or self.playlist.is_folder:
            tracks = self.all_tracks if self.current == ALL else []
            if self.current == ALL:
                self.table.set_empty("music", t("lib.empty_all_title"))
            else:
                self.table.set_empty("folder", t("lib.empty_folder_title"))
            self._apply_rows(tracks, pos=False)
            return
        pid, token = self.playlist.playlist_id, self.current
        if not self._same_list():                               # 1.5.1 (B170) : relue sur place, sans la vider
            self.table.show_skeleton()

        def ok(tracks: List[LibraryTrack]) -> None:
            if token != self.current or self._dirty or not self.winfo_exists():
                return
            if self._is_watch_playlist(self.playlist):            # 1.4.0-rc.5 (C160) : à quoi elle sert
                folder = self.ctrl.settings.watch_folder
                self.table.set_empty("watch", t("watch.empty_title"),
                                     t("watch.empty_on", folder=folder) if folder else t("watch.empty_off"))
            else:
                self.table.set_empty("playlist", t("empty.playlist_title"), t("empty.playlist_sub"),   # C321
                                     actions=[(t("empty.playlist_action"), self._go_search)])
            self._apply_rows(tracks, pos=True)

        self.ctrl.playlist_tracks(pid, ok)

    def _same_list(self) -> bool:
        """1.5.1 (B170) : la liste à remplir est-elle celle déjà affichée (même playlist, même bibliothèque) ?"""
        return bool(self.table.total) and getattr(self, "_rows_of", None) == (self._drive_key(), self.current)

    def _apply_rows(self, tracks: List[LibraryTrack], pos: bool) -> None:
        same = self._same_list()
        picked, top = (self.table.selected_iids(), self.table.verticalScrollBar().value()) if same else ([], 0)
        self._rows_for = self.current                           # 1.5.0-rc.5 (C319) : lignes de cette liste
        self._rows_of = (self._drive_key(), self.current)
        playlist = self.in_playlist
        self.table.reorderable = playlist and bool(self.playlist and self.playlist.is_editable)
        self.table.set_display_columns([c.key for c in self.cols if c.key != "pos" or playlist])
        self.table.set_rows([self._track_row(x, pos) for x in tracks], reset_sort=True, keep_selection=False)
        saved = self.ctrl.settings.playlist_sorts.get(self._sort_slot())
        if saved and any(c.key == saved[0] for c in self.cols):     # 1.2.1 (C04) : tri retenu
            self.table.set_sort(saved[0], bool(saved[1]))
        self._dirty = False
        self._apply_harmonic()
        if same:                                                # 1.5.1 (B170) : sélection et position gardées
            if picked:
                self.table.select(picked)
            self.table.verticalScrollBar().setValue(top)
        self._mark_playing()
        self._refresh_buttons()
        self._show_header()
        self._info_refresh()                                            # 1.4.4 (C138)

    # ------------------------------------------------------------------ 1.5.0-rc.5 (C321) : états vides utiles
    def _empty_no_drive(self) -> None:
        self.table.set_empty("usb", t("empty.no_drive_title"), t("empty.no_drive_sub"),
                             actions=[(t("empty.no_drive_action"), self._use_computer)])

    def _use_computer(self) -> None:
        connect = getattr(self.ctrl, "connect_local", None)
        if connect is not None:
            connect()

    def _go_search(self) -> None:
        win = self.window()
        if hasattr(win, "_nav_go"):
            win._nav_go("search")

    # ------------------------------------------------------------------ 1.5.0-rc.5 (C319) : image de l'en-tête
    def _art_key(self) -> str:
        from ..playlist_art import image_key

        p = self.playlist
        return image_key(self._drive_key(), p.playlist_id) if p is not None else ""

    def _refresh_art(self) -> None:
        """Mosaïque des 4 premières pochettes (playlist d'au moins 4 sons), photo choisie, ou dégradé."""
        from ..playlist_art import images_dir, shown_in_style

        art = getattr(self, "art", None)
        if art is None or not shown_in_style():
            return
        art.clickable = self.in_playlist
        if self.in_playlist:
            name = self.ctrl.settings.playlist_images.get(self._art_key())
            if name and art.show_photo(images_dir() / name):
                return
            fresh = getattr(self, "_rows_for", None) == self.current    # pas les lignes de la liste d'avant
            # 1.5.0-rc.6 (C326) : jusqu'à 24 candidates ; la mosaïque garde les 4 premières vraies pochettes
            rows = [r for r in self.table.all_rows() if r.data is not None][:24] if fresh else []
            if not fresh:
                art.show_gradient("playlist")
                return
            lib = self.ctrl.library
            if rows and lib is not None:
                from ..covers import file_cover

                refs = []
                for r in rows:
                    x = r.data
                    try:
                        refs.append(file_cover(lib.artwork_file(x), lib.absolute_path(x), f"lib:{x.content_id}"))
                    except Exception:  # noqa: BLE001 - pochette introuvable : la case reste vide
                        refs.append(None)
                art.show_mosaic(refs, self.loader, (self._drive_key(), tuple(r.iid for r in rows)))
                return
            art.show_gradient("playlist")
            return
        art.show_gradient({ALL: "music", TODO: "wave", MISS: "warn", NOCUE: "grid", TEMPO: "wave"}.get(self.current,
                                                                                                 "playlist"))

    def _art_menu(self) -> None:
        """« Changer l'image… » / « Revenir aux pochettes » (photo gardée dans DJSync seulement)."""
        if not self.in_playlist:
            return
        entries = [(t("lib.cover_change"), self.change_art, "edit")]
        if self.ctrl.settings.playlist_images.get(self._art_key()):
            entries.append((t("lib.cover_reset"), self.reset_art, "refresh"))
        popup_menu(self.art, entries, self.art.mapToGlobal(self.art.rect().bottomLeft()))

    def change_art(self, path: Optional[str] = None) -> bool:
        from ..playlist_art import save_image

        if not self.in_playlist:
            return False
        if path is None:
            from PySide6.QtWidgets import QFileDialog

            path, _f = QFileDialog.getOpenFileName(self, t("lib.cover_pick"), "", t("lib.cover_filter"))
            if not path:
                return False
        key = self._art_key()
        out = save_image(Path(path), key)
        if out is None:
            self.ctrl.message("warn", t("lib.cover_bad"))
            return False
        images = dict(self.ctrl.settings.playlist_images)
        images[key] = out.name
        self.ctrl.settings.playlist_images = images
        self.ctrl.save_settings_quiet()
        self.art._key = None
        self._refresh_art()
        return True

    def reset_art(self) -> None:
        from ..playlist_art import images_dir

        key = self._art_key()
        images = dict(self.ctrl.settings.playlist_images)
        name = images.pop(key, None)
        self.ctrl.settings.playlist_images = images
        self.ctrl.save_settings_quiet()
        if name:
            try:
                (images_dir() / name).unlink()
            except OSError:
                pass
        self.art._key = None
        self._refresh_art()

    def _show_header(self) -> None:
        self._refresh_art()                                      # 1.5.0-rc.5 (C319)
        self.miss_btn.setVisible(self.current == MISS and bool(self._missing_tracks()))
        if self.current == TODO:
            self.title_lbl.setText(t("lib.unanalysed"))
            parts = [plural("lib.tracks_one", "lib.tracks_many", self._unanalysed_count())]
            q = self.ctrl.analysis
            if q.running:
                parts.append(t("lib.analysing", i=q.done, n=q.total) + (f"  ·  {q.current}" if q.current else ""))
            self.sub_lbl.setText("  ·  ".join(parts))
        elif self.current == ORPH:                                 # 1.3.2 (C56)
            self.title_lbl.setText(t("lib.orphans"))
            n = len(self._orphan_tracks())
            parts = [plural("lib.tracks_one", "lib.tracks_many", n)]
            if n:                                                  # 1.3.2-rc.2 (C56) : aussi sur l'ordinateur
                parts.append(t("lib.orphans_hint_local" if self.ctrl.is_local else "lib.orphans_hint"))
            self.sub_lbl.setText("  ·  ".join(parts))
        elif self.current == NOCUE:                                # 1.4.1 (C60)
            self.title_lbl.setText(t("lib.no_cues"))
            n = len(self._no_cue_tracks())
            self.sub_lbl.setText("  ·  ".join([plural("lib.tracks_one", "lib.tracks_many", n), t("lib.no_cues_hint")]))
        elif self.current == TEMPO:                                # 1.4.3 (C69)
            self.title_lbl.setText(t("lib.tempo_changes"))
            n = len(self._tempo_tracks())
            parts = [plural("lib.tracks_one", "lib.tracks_many", n)]
            todo = len(self._tempo_pending())                      # 1.4.3 (C16) : à valider
            if todo:
                parts.append(t("lib.tempo_pending", n=todo))
            self.sub_lbl.setText("  ·  ".join(parts + [t("lib.tempo_hint")]))
        elif self.current == MISS:                                 # 1.3.2-rc.3 (C124)
            self.title_lbl.setText(t("lib.missing"))
            n = len(self._missing_tracks())
            parts = [plural("lib.tracks_one", "lib.tracks_many", n)]
            if n:
                parts.append(t("lib.missing_hint"))
            self.sub_lbl.setText("  ·  ".join(parts))
        elif self.current == ALL:
            st = self.stats.get(0)
            self.title_lbl.setText(t("lib.all_tracks"))
            parts = [plural("lib.tracks_one", "lib.tracks_many", len(self.all_tracks))]
            if st is not None and st.total_seconds:
                parts.append(total_duration(st.total_seconds))
            if st is not None and st.last_added:
                parts.append(t("lib.last_added", date=date_text(st.last_added)))
            orph = getattr(self, "_orphans", None)                # 1.3.2-rc.2 (C56) : le rappel, visible ici
            if orph:
                parts.append(plural("lib.orphans_count_one", "lib.orphans_count_many", len(orph)))
            self.sub_lbl.setText("  ·  ".join(parts))
        elif self.playlist is not None:
            p = self.playlist
            st = self.stats.get(p.playlist_id)
            kind = t("lib.kind_folder") if p.is_folder else (t("lib.kind_smart") if not p.is_editable
                                                              else t("lib.kind_playlist"))
            parts = [kind]
            if not p.is_folder:
                n = self.table.total if self.in_playlist else p.track_count
                parts.append(plural("lib.tracks_one", "lib.tracks_many", n))
                if st is not None and st.total_seconds:
                    parts.append(total_duration(st.total_seconds))
                if st is not None and st.last_added:
                    parts.append(t("lib.updated", date=date_text(st.last_added)))
            self.title_lbl.setText(p.name)
            self.sub_lbl.setText("  ·  ".join(parts))
        else:
            self.title_lbl.setText(t("tab.library"))
            self.sub_lbl.setText("")

    def _filter_changed(self) -> None:
        self.table.set_filter(self.filter.text())
        self._refresh_buttons()

    def _mark_dirty(self) -> None:
        for n, iid in enumerate(self.table.displayed_iids(), start=1):  # N° = nouvelle position
            self.table.update_values(iid, pos=n)
        self._dirty = True
        self._refresh_buttons()

    def _mark_playing(self) -> None:
        if not self.winfo_exists():
            return
        cid = self.ctrl.current_library_id()
        playing = str(cid) if cid is not None else None
        for row in self.table.all_rows():
            want = row.iid == playing
            if want != ("playing" in row.tags):
                keep = tuple(tg for tg in row.tags if tg != "playing")          # garde « missing » (C124)
                self.table.set_tags(row.iid, *(keep + (("playing",) if want else ())))

    # ------------------------------------------------------------- filtre harmonique
    def _toggle_harmonic(self) -> None:
        if self._harmonic is not None:
            self._clear_harmonic()
            return
        base = self._selected_tracks()[:1]
        if not base:
            cid = self.ctrl.current_library_id()
            base = [x for x in self.all_tracks if x.content_id == cid]
        if not base or not base[0].camelot:
            self.ctrl.message("info", t("lib.harmonic_pick"))
            self.harm_btn.setChecked(False)
            return
        self.set_harmonic(base[0])

    def set_harmonic(self, track: LibraryTrack) -> None:
        self._harmonic = track
        self._apply_harmonic()
        self._refresh_buttons()

    def _clear_harmonic(self) -> None:
        self._harmonic = None
        self._apply_harmonic()
        self._refresh_buttons()

    def _apply_harmonic(self) -> None:
        self._apply_harmonic_only()
        focus = getattr(self, "_focus", None)               # 1.4.3 (C213) : en plus du filtre harmonique
        if focus is None:
            self.focus_banner.hide()
        else:
            ids, title = focus
            harm = self.table.row_filter
            self.table.row_filter = (lambda r: bool(r.data and r.data.content_id in ids)
                                     and (harm is None or harm(r)))
            self.focus_lbl.setText(title)
            self.focus_banner.show()
        self.table.refilter()

    def _apply_harmonic_only(self) -> None:
        base = self._harmonic
        if base is None or not base.camelot:
            self.table.row_filter = None
            self.banner.hide()
        else:
            keys = set(neighbors(base.camelot))
            tol = (0, 3, 6, 10)[max(0, self.harm_bpm.currentIndex())]
            if tol and base.bpm:
                from ...core.suggest import bpm_gap

                def ok(r: Row) -> bool:
                    gap = bpm_gap(base.bpm, r.data.bpm)[0] if r.data else None
                    return bool(r.data and r.data.camelot in keys and gap is not None and abs(gap) <= tol)
                self.table.row_filter = ok
            else:
                self.table.row_filter = lambda r: bool(r.data and r.data.camelot in keys)
            text = t("lib.harmonic_banner", code=base.camelot, title=base.title, keys=", ".join(neighbors(base.camelot)))
            if base.bpm:
                text += "  ·  " + t("lib.harmonic_bpm", bpm=f"{base.bpm:.0f}")
            self.banner_lbl.setText(text)
            self.banner.show()

    # -------------------------------------------------------------------- boutons
    def _sort_slot(self) -> str:
        drive = self.ctrl.drive
        return f"{getattr(drive, 'label', '') or getattr(drive, 'root', '')}|{self.current}"

    def _sort_changed(self, key: Optional[str], desc: bool) -> None:
        """1.2.1 (C04) : le tri choisi pour cette playlist est retenu (changement de vue, redémarrage)."""
        sorts = self.ctrl.settings.playlist_sorts
        slot = self._sort_slot()
        if key is None:
            sorts.pop(slot, None)
        else:
            sorts.pop(slot, None)                  # en dernier : les plus anciens partent d'abord (500 max)
            sorts[slot] = [key, bool(desc)]
        try:
            self.ctrl.settings.save()
        except OSError:
            log.debug("Ignored error in _sort_changed", exc_info=True)  # 1.4.3 (A3-4)
        self._refresh_buttons()

    def _refresh_buttons(self) -> None:
        sel = self.table.selected_iids()
        playlist = self.in_playlist
        editable = playlist and bool(self.playlist and self.playlist.is_editable)
        todo = self.current == TODO
        has = bool(sel) and self.ctrl.has_library
        appeared = has and not getattr(self, "_had_selection", False)
        self._had_selection = has
        # 1.5.0 (C279) : sans sélection, ni Ajouter à…, Déplacer vers…, Retirer, ↑ ↓, ni Supprimer
        self.bar.setVisibleItem(self.sel_btn, has)
        if has:
            self.bar.set_text(self.sel_btn, plural("lib.selection_count_one", "lib.selection_count_many", len(sel)))
        for w in (self.add_btn, self.delete_btn):
            self.bar.setVisibleItem(w, has)
        for w in (self.move_btn, self.remove_btn):
            self.bar.setVisibleItem(w, bool(playlist) and has)
        for w in (self.up_btn, self.down_btn):
            self.bar.setVisibleItem(w, bool(editable) and has)
        self.add_btn.setEnabled(has)
        self.delete_btn.setEnabled(has)
        self.move_btn.setEnabled(has and editable)
        self.remove_btn.setEnabled(has and editable)
        can_move = has and editable and not self.table.filter_active
        self.up_btn.setEnabled(can_move)
        self.down_btn.setEnabled(can_move)
        can_save = editable and not self.table.filter_active and (self._dirty or self.table.sort_active)
        self.save_btn.setEnabled(bool(can_save))
        # 1.4.0-rc.5 (B85) : « Enregistrer l'ordre » seulement quand l'ordre a changé (ou est trié)
        self.bar.setVisibleItem(self.save_btn, bool(editable and (self._dirty or self.table.sort_active)))
        self.bar.set_text(self.save_btn, t("lib.save_order") + (" •" if self._dirty else ""))
        self.delete_btn.setToolTip(self._delete_label())
        self.rename_btn.setEnabled(self.playlist is not None and (self.playlist.is_editable or self.playlist.is_folder))
        self.harm_btn.setChecked(self._harmonic is not None)
        # « Non analysés » : lancer / arrêter l'analyse en arrière-plan
        q = self.ctrl.analysis
        self.bar.setVisibleItem(self.analyse_btn, todo)
        self.bar.setVisibleItem(self.analysis_bar, todo and q.running)
        if todo:
            if q.running:
                self.bar.set_text(self.analyse_btn, t("lib.analyse_stop"))
                self.analyse_btn.setProperty("kind", "danger")
                self.analyse_btn.setIcon(qicon("stop", 16, theme.ERR))
                self.analyse_btn.setEnabled(not q.cancelled)
                self.analysis_bar.setValue(int(1000 * q.done / max(1, q.total)))
            else:
                n = self._unanalysed_count()
                self.bar.set_text(self.analyse_btn, t("lib.analyse_all", n=n))
                self.analyse_btn.setProperty("kind", "primary")
                self.analyse_btn.setIcon(qicon("wave", 16, theme.ON_ACCENT))
                self.analyse_btn.setEnabled(bool(n) and self.ctrl.has_library)
            restyle(self.analyse_btn)
        tip = t("lib.hint_clear_filter") if self.table.filter_active else ""
        for b, base in ((self.up_btn, t("lib.up")), (self.down_btn, t("lib.down")),
                        (self.save_btn, "" if self.save_btn.text() else t("lib.save_order"))):   # B85 : icône seule
            b.setToolTip(tip or base)
        if appeared:                                    # 1.5.0-rc.5 (C315) : les actions de la sélection glissent
            from PySide6.QtCore import QTimer

            QTimer.singleShot(0, self._slide_selection)


    def _clear_selection(self) -> None:
        self.table.clearSelection()
        self._refresh_buttons()

    def _ids(self) -> List[int]:
        return [int(i) for i in self.table.selected_iids()]

    def _selected_tracks(self) -> List[LibraryTrack]:
        return [r.data for r in self.table.selected_rows() if r.data is not None]

    def _move(self, delta: int) -> None:
        self.table.move_selected(delta)

    def _play(self, iid: str) -> None:
        tracks = [r.data for r in self.table.displayed_rows() if r.data is not None]
        row = self.table.row(iid)
        if row is not None and row.data in tracks:
            self.ctrl.play_queue(tracks, tracks.index(row.data))
            focus_list(self.table)

    # --------------------------------------------------------------------- actions
    def _save_order(self) -> None:
        p = self.playlist
        if p is None or self.table.filter_active:
            return
        ids = [int(i) for i in self.table.displayed_iids()]
        if not ids:
            return

        def done(_r: Any) -> None:
            self._dirty = False
            if self.winfo_exists():
                self._fill_table()

        self._dirty = False
        self.ctrl.save_order(p.playlist_id, ids, ok=done)

    def _add_to(self) -> None:
        ids = self._ids()
        if not ids:
            return
        exclude = [self.playlist.playlist_id] if self.in_playlist else []
        PlaylistPicker(self, self.ctrl, t("lib.add_to"), t("lib.add_n", n=len(ids)),
                       on_ok=lambda pids: (self.ctrl.add_to_playlists(ids, pids), self.blink_playlists(pids)),
                       multi=True, exclude=exclude,
                       subtitle=plural("lib.selected_one", "lib.selected_many", len(ids)))

    def _move_to(self) -> None:
        ids, src = self._ids(), self.playlist
        if not ids or src is None:
            return
        PlaylistPicker(self, self.ctrl, t("lib.move_to"), t("lib.move"),
                       on_ok=lambda pids: (self.ctrl.move_tracks(ids, src.playlist_id, pids[0]),
                                           self.blink_playlists(pids[:1])), multi=False,
                       exclude=[src.playlist_id], subtitle=plural("lib.move_sub", "lib.move_sub_many", len(ids), name=src.name))

    def _remove(self) -> None:
        ids, p = self._ids(), self.playlist
        if ids and p is not None:
            self.ctrl.remove_from_playlist(p.playlist_id, ids)

    def _delete(self) -> None:
        ids = self._ids()
        if not ids or not self.ctrl.has_library:
            return
        names = [r.values["title"] for r in self.table.selected_rows()][:3]
        what = t("fmt.quoted", text=names[0]) if len(ids) == 1 else t("lib.delete_many", n=len(ids),
                                                                       names=", ".join(names))
        local = self.ctrl.is_local              # 1.4.0-rc.5 (B86) : sur l'ordinateur, on retire de la collection
        protect = local and bool(self.ctrl.settings.protect_foreign)     # 1.4.3 (A07, C156)
        kind = "local" if protect else "computer" if local else ""
        ConfirmDialog(self, t(f"lib.delete_{kind}_title" if kind else "lib.delete_title"),
                      t(f"lib.delete_{kind}_msg" if kind else "lib.delete_msg", what=what),
                      lambda: self.ctrl.delete_tracks(ids, True),
                      confirm_text=t("action.remove" if protect else "action.delete"), danger=True,
                      detail=t("lib.delete_protected_detail" if protect else "lib.delete_computer_detail" if local
                               else "lib.delete_detail"),
                      warning=self._no_source_warning(self._selected_tracks(), protect))

    @staticmethod
    def _no_source_warning(tracks: List[LibraryTrack], protect: bool = False) -> str:
        """1.4.3 (A07, à la place de C83) : sons sans lien d'origine (DJSync ne pourra pas les retélécharger), en
        rouge dans la confirmation. Avec la protection, ces sons (pas téléchargés par DJSync) gardent leur fichier."""
        if protect:
            return ""
        bare = [x for x in tracks if not (getattr(x, "source_url", "") or "").strip()]
        if not bare:
            return ""
        names = ", ".join(x.title for x in bare[:3]) + (" …" if len(bare) > 3 else "")
        return plural("lib.no_source_one", "lib.no_source_many", len(bare), names=names)

    def _delete_label(self) -> str:
        """1.4.0-rc.5 (B86) : « Supprimer de la clé » ou, sur l'ordinateur, « Retirer de la collection Rekordbox » ;
        1.4.3 (A07, C156) : « Supprimer de l'ordinateur » (fichier à la corbeille) sans la protection."""
        if not self.ctrl.is_local:
            return t("lib.delete")
        return t("lib.delete_local" if self.ctrl.settings.protect_foreign else "lib.delete_computer")

    def _create_playlist(self) -> None:
        parent = self.playlist.playlist_id if self.playlist is not None and self.playlist.is_folder else 0
        TextInputDialog(self, t("lib.new_playlist"), t("lib.playlist_name"),
                        lambda name: self.ctrl.create_playlist(name, parent), confirm_text=t("action.create"))

    def _create_folder(self) -> None:
        parent = self.playlist.playlist_id if self.playlist is not None and self.playlist.is_folder else 0
        TextInputDialog(self, t("lib.new_folder"), t("lib.folder_name"),
                        lambda name: self.ctrl.create_folder(name, parent), confirm_text=t("action.create"))

    def _rename_playlist(self) -> None:
        p = self.playlist
        if p is not None and (p.is_editable or p.is_folder):
            TextInputDialog(self, t("action.rename"), t("lib.new_name"),
                            lambda name: self.ctrl.rename_playlist(p.playlist_id, name),
                            initial=p.name, confirm_text=t("action.rename"))

    def _delete_playlist(self) -> None:
        """1.4.3 (A07) : « La playlist seule » (par défaut) ou « La playlist et ses sons »."""
        p = self.playlist
        if p is None:
            return
        pid = p.playlist_id

        def show(tracks: List[LibraryTrack], shared: int) -> None:
            if not self.winfo_exists():
                return
            detail = (t("lib.delete_folder_detail") + " " if p.is_folder else "") + t("lib.delete_playlist_detail")
            if not tracks:
                ConfirmDialog(self, t("lib.delete_playlist_title"), t("lib.delete_playlist_msg", name=p.name),
                              lambda: self.ctrl.delete_playlist(pid), confirm_text=t("action.delete"), danger=True,
                              detail=detail)
                return
            local = self.ctrl.is_local
            protect = local and bool(self.ctrl.settings.protect_foreign)
            with_detail = t("lib.delete_playlist_tracks_protected" if protect else "lib.delete_playlist_tracks_local"
                            if local else "lib.delete_playlist_tracks_drive")
            if shared:
                with_detail += " " + plural("lib.delete_playlist_shared_one", "lib.delete_playlist_shared_many", shared)
            ids = [x.content_id for x in tracks]
            ChoiceConfirmDialog(
                self, t("lib.delete_playlist_title"), t("lib.delete_playlist_msg", name=p.name),
                [t("lib.delete_playlist_only"),
                 plural("lib.delete_playlist_tracks_one", "lib.delete_playlist_tracks_many", len(tracks))],
                lambda i: self.ctrl.delete_playlist(pid, tracks=ids if i == 1 else ()),
                confirm_text=t("action.delete"), danger=True,
                details=[(t("lib.delete_folder_detail") + " " if p.is_folder else "")
                         + t("lib.delete_playlist_only_hint"), with_detail],
                warnings=["", self._no_source_warning(tracks, protect)])

        self.ctrl.playlist_content(pid, show)

    def _analyse_all(self) -> None:
        todo = self._unanalysed()
        if todo:
            self.ctrl.analyze([x.content_id for x in todo])
        else:
            self.ctrl.message("info", t("analysis.nothing_missing"))

    def _analyse_toggle(self) -> None:
        if self.ctrl.analysis.running:
            self.ctrl.stop_analysis()
        else:
            self._analyse_all()

    def show_unanalysed(self) -> None:
        """Ouvre Bibliothèque ▸ « Non analysés » (Accueil, Paramètres, barre latérale)."""
        self.ctrl._emit("navigate", "library")
        if self.current != TODO:
            if self._dirty:
                self._select_nav(TODO)
                self._nav_selected()
            elif TODO in self._items:
                self._goto(TODO)
            else:
                self.current = TODO

    def reveal(self, content_id: int) -> None:
        """Montre un titre (lecteur ▸ Afficher dans la bibliothèque, clic sur le titre du lecteur) : dans la
        playlist ouverte s'il y est (1.5.0, C282), sinon dans « Tous les titres » ; ligne sélectionnée et visible."""
        iid = str(content_id)
        if self.current != ALL and self.table.row(iid) is not None:            # C282 : reste dans la playlist
            if self.table.filter_active:
                self.filter.clear()
                self.table.set_filter("")
        elif self.current != ALL and not self._dirty:
            self._goto(ALL)
        elif self.current == ALL and self.table.filter_active:
            self.filter.clear()
            self.table.set_filter("")
        row = self.table.row(iid)
        if row is None:                            # 1.5.0-rc.2 (B143) : tableau encore en remplissage : réessayé
            self._reveal_iid = iid
            for delay in (120, 400, 1000):
                QTimer.singleShot(delay, self._scroll_to_revealed)
            return
        if self._harmonic is not None and self.table.row_filter and not self.table.row_filter(row):
            self._clear_harmonic()
        self.table.select([iid])
        # 1.5.0-rc.2 (B143) : la ligne est amenée au milieu de l'écran une fois la Bibliothèque affichée et le
        # tableau rempli (le défilement demandé pendant que la page était cachée était perdu : on restait en haut
        # de « Tous les titres »)
        self._reveal_iid = iid
        for delay in (0, 120, 400):
            QTimer.singleShot(delay, self._scroll_to_revealed)

    def _row_visible(self, r: int) -> bool:
        top = self.table.rowViewportPosition(r)
        return top >= 0 and top + self.table.rowHeight(r) <= self.table.viewport().height()

    def _scroll_to_revealed(self) -> None:
        iid = getattr(self, "_reveal_iid", None)
        if iid is None or not self.winfo_exists():
            return
        try:
            r = self.table._index_of(iid)
            if r < 0:
                return
            index = self.table.model().index(r, 0)
            if not self.table.selectionModel().isSelected(index):
                self.table.select([iid])
            self.table.scrollTo(index, QAbstractItemView.EnsureVisible if self._row_visible(r)
                                else QAbstractItemView.PositionAtCenter)
        except RuntimeError:                       # vue reconstruite entre-temps
            pass

    def _analysis_changed(self) -> None:
        if not self.winfo_exists():
            return
        if self.current == TODO:
            self._show_header()
        self._refresh_buttons()

    def _edit_grid(self) -> None:
        tracks = self._selected_tracks()
        if not tracks:
            return
        if not tracks[0].is_analysed:
            self.ctrl.message("info", t("grid.not_analysed"))
            return
        self.ctrl._emit("open_grid", tracks[0])

    def _edit_metadata(self) -> None:
        tracks = self._selected_tracks()
        if not tracks:
            return
        from ..track_info_dialog import TrackInfoDialog

        TrackInfoDialog(self, self.ctrl, tracks[0])

    def _scope_name(self) -> str:
        if self.in_playlist and self.playlist is not None:
            return self.playlist.name
        return t("lib.all_tracks")

    def _uniformize(self) -> None:
        """1.2.2 (C14) : les sons affichés (playlist ou toute la bibliothèque)."""
        if not self.ctrl.has_library:
            return
        tracks = [r.data for r in self.table.displayed_rows() if r.data is not None]
        if not tracks:
            self.ctrl.message("info", t("uni.no_tracks"))
            return
        self.ctrl._emit("open_uniformize", tracks, self._scope_name())

    def _uniformize_playlist(self, p: PlaylistInfo) -> None:
        def ok(tracks: List[LibraryTrack]) -> None:
            if tracks:
                self.ctrl._emit("open_uniformize", tracks, p.name)
            else:
                self.ctrl.message("info", t("uni.no_tracks"))

        self.ctrl.playlist_tracks(p.playlist_id, ok)

    def _genre_playlists(self) -> None:
        if not self.ctrl.has_library:
            return
        from ..genre_dialog import GenrePlaylistsDialog

        GenrePlaylistsDialog(self, self.ctrl)


    def _duplicates(self) -> None:
        if not self.ctrl.has_library:
            return
        self.window().open_diagnostic("dup")             # 1.3.1 (C41) : onglet Doublons du Diagnostic

    def _deleted_tracks(self) -> None:
        if not self.ctrl.has_library:
            return
        from ..deleted_dialog import DeletedTracksDialog

        DeletedTracksDialog(self, self.ctrl)

    def _tools_menu(self) -> None:
        sel = self._selected_tracks()
        # 1.4.2 (C182, A06) : seulement les outils de liste ; ce qui touche un son est dans son menu (clic droit)
        entries: list = []
        # 1.5.0-rc.7 (C331, C333) : la playlist ouverte, ou toute la bibliothèque
        pid = self.playlist.playlist_id if self.in_playlist else None
        entries.append((t("prep.title") + "…", lambda: self.ctrl._emit("open_prepare", pid), "grid"))
        entries.append((t("prep.menu_doubtful") + "…", lambda: self.ctrl._emit("open_prepare", pid, None, True), "grid"))
        entries.append((t("uni.menu_scope", scope=self._scope_name()) + "…", self._uniformize, "tag"))
        entries.append((t("genre.menu") + "…", self._genre_playlists, "playlist"))
        target = sel or None
        entries.append((t("meta.complete_sel", n=len(sel)) if sel else t("meta.complete_all"),
                        lambda: self._complete_metadata(target), "tag"))
        entries.append((t("transfer.menu") + "…", lambda: self._transfer(), "copy"))       # 1.4.2 (C23)
        entries.append((t("deleted.title") + "…", self._deleted_tracks, "trash"))           # 1.4.4 (C223)
        # 1.4.3-rc.2 (C224) : filtre harmonique (coché quand il est actif)
        entries.append((("✓ " if self._harmonic is not None else "") + t("lib.harmonic"), self._toggle_harmonic,
                        "key"))
        entries += self._overflow_entries()
        b = self.tools_btn
        popup_menu(b, entries, b.mapToGlobal(b.rect().bottomLeft()))

    def _transfer(self, precheck: tuple = ()) -> None:
        win = self.window()
        if hasattr(win, "open_transfer"):
            win.open_transfer(precheck)

    def _overflow_entries(self) -> list:
        """1.4.0-rc.5 (B85) : boutons sortis de la barre faute de place, repris dans le menu ☰."""
        out = self.bar.overflow
        if not out:
            return []
        actions = {self.import_btn: (t("import_files.short"), self._import_files, "folder"),
                   self.view_btn: (self._views.name(self._views.current) + "…", self._views_menu, "columns"),
                   self.sug_btn: (t("sug.title"), lambda: (self.sug_btn.toggle(),
                                                            self.show_suggestions(self.sug_btn.isChecked())),
                                  "playlist"),
                   self.cols_btn: (t("table.columns"), self._columns_menu, "columns")}
        return [None] + [actions[w] for w in out if w in actions and w.isEnabled()]

    # ---------------------------------------------------------------- menus contextuels
    def _menu(self, iids: List[str]) -> list:
        if not iids:
            return []
        entries: list = [(t("action.listen"), lambda: self._play(iids[0]), "play"), None,
                         (t("lib.add_to"), self._add_to, "plus")]
        if self.in_playlist and self.playlist.is_editable:
            entries += [(t("lib.move_to"), self._move_to, "move"), (t("lib.remove"), self._remove, "close")]
        tracks = self._selected_tracks()
        # 1.4.2 (C182) : bloc commun du menu d'un son (même ordre dans le lecteur, Téléchargements, Diagnostic)
        from ..track_menu import track_entries

        entries.append(None)
        entries += track_entries(self, self.ctrl, tracks, where="library", harmonic=self.set_harmonic,
                                 info=lambda x: self.show_info(True, track=x))         # 1.4.4 (C138)
        entries.append((t("quality.recompute_sel", n=len(tracks)), lambda: self._recompute_quality(tracks),
                        "wave"))                                            # 1.4.0-rc.6 (C180)
        if len(tracks) == 1:                                      # 1.4.0 (C103) : ouvrir une de ses playlists
            paths = self._playlist_paths(tracks[0].content_id)[:8]
            if paths:
                entries.append(None)
                entries += [(t("lib.open_playlist", name=path), lambda pid=pid: self._goto(f"p{pid}"), "playlist")
                            for pid, path in paths]
        entries += [None, (self._delete_label() + "…", self._delete, "trash")]
        return entries

    def _complete_metadata(self, tracks: Any) -> None:
        if self.ctrl.tool_busy:
            self.ctrl.message("warn", t("tools.busy"))
            return
        if tracks is None:
            self.ctrl.dispatcher.submit(lambda: [x.content_id for x in self.ctrl.library.list_tracks()],
                                        self.ctrl.complete_metadata, self.ctrl._on_error, pool="db")
        else:
            self.ctrl.complete_metadata([x.content_id for x in tracks])

    def _copy_playlist(self, playlist_id: int, target: Any, name: str) -> None:
        if self.ctrl.tool_busy:
            self.ctrl.message("warn", t("tools.busy"))
            return
        from ..dialogs import ConfirmDialog

        ConfirmDialog(self, t("copy.title"), t("copy.confirm", target=name),
                      lambda: self.ctrl.copy_playlist(playlist_id, target), confirm_text=t("copy.ok"),
                      detail=t("copy.detail"))

    def _nav_context(self, pos: Any) -> None:
        it = self.nav.itemAt(pos)
        iid = it.data(0, Qt.UserRole) if it is not None else None
        if iid == MISS:                                            # 1.3.2-rc.3 (C124)
            popup_menu(self.nav, [(t("missing.see_in_diagnostic"), lambda: self.window().open_diagnostic("missing"),
                                   "warn")], self.nav.viewport().mapToGlobal(pos))
            return
        if not iid or iid in SPECIAL or iid == AUTO:
            return
        self.nav.setCurrentItem(it)
        p = self._by_iid.get(iid)
        if p is None:
            return
        entries: list = []
        if self._is_watch_playlist(p):                                  # 1.4.0-rc.5 (C160)
            folder = self.ctrl.settings.watch_folder
            if folder:
                entries.append((t("watch.open_folder"), lambda f=folder: self.ctrl._emit("open_url", Path(f).as_uri()), "folder"))
            entries.append((t("watch.open_settings"), lambda: self.ctrl._emit("open_settings_section", "watch"),
                            "settings"))
            entries.append(None)
        if p.is_editable:
            for name, target in self.ctrl.copy_targets():
                entries.append((t("copy.to", target=name) + "…",
                                lambda pid=p.playlist_id, tg=target, n=name: self._copy_playlist(pid, tg, n), "copy"))
        if p.is_editable or p.is_folder:                                # 1.4.2 (C23) : en lot, avec les dossiers
            entries.append((t("transfer.menu") + "…", lambda pid=p.playlist_id: self._transfer((pid,)), "copy"))
        if entries:
            entries.append(None)
        if not p.is_folder:
            entries.append((t("prep.title") + "…", lambda pid=p.playlist_id: self.ctrl._emit("open_prepare", pid),
                            "grid"))                                    # 1.5.0-rc.7 (C331)
            entries.append((t("uni.menu") + "…", lambda pl=p: self._uniformize_playlist(pl), "tag"))
            entries.append(None)
        if p.is_editable or p.is_folder:
            entries += [(t("action.rename") + "…", self._rename_playlist, "edit"),
                        (t("action.delete") + "…", self._delete_playlist, "trash")]
        popup_menu(self.nav, entries, self.nav.viewport().mapToGlobal(pos))


def _qcolor(color: str) -> Any:
    from PySide6.QtGui import QColor

    return QColor(color)

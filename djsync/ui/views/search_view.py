"""Vue Recherche : recherche pendant la frappe, filtres, tableau de résultats.

Chaque ligne a sa propre flèche « ↓ » (télécharger ce son) ; le bouton du bas télécharge la
sélection. Double-clic / Entrée : préécoute ; la file d'écoute suit les résultats (Suivant).
"""
from __future__ import annotations

import logging
from dataclasses import replace
from typing import Any, Dict, List, Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QWidget

from ...i18n import plural, t
from ...models import SEARCH_MODE_LABELS, SearchMode, TrackResult
from ..dialogs import FiltersPopup
from .. import theme
from ..search_tabs import add_search_tabs, open_link
from ..icons import qicon
from ..widgets import FlowLayout, TrackTable, button, drop_layout, hbox, label, line_edit, restyle, vbox
from .common import focus_list, View, ask_and_download, result_columns, result_row
from ..text_density import help_text, metric  # 1.5.0-rc.7 (C352)

log = logging.getLogger(__name__)

DEBOUNCE_MS = 450      # pause de frappe avant de lancer la recherche
MIN_CHARS = 2


RECENT_MAX = 6                 # 1.5.0-rc.7 (C344) : dernières recherches gardées (sur cet ordinateur seulement)


def remember_search(settings: Any, query: str) -> None:
    """Garde `query` en tête des dernières recherches ; enregistré avec les autres réglages."""
    recent = [q for q in list(getattr(settings, "recent_searches", []) or [])
              # la frappe en cours (« kali », « kalimba ») ne remplit pas la liste : seul le texte le plus long reste
              if q.casefold() != query.casefold() and not query.casefold().startswith(q.casefold())]
    settings.recent_searches = [query] + recent[:RECENT_MAX - 1]
    try:
        settings.save()
    except Exception:  # noqa: BLE001 - jamais bloquer une recherche pour ça
        log.debug("recent searches not saved", exc_info=True)


class SearchStart(QWidget):
    """1.5.0-rc.7 (C344) : page Rechercher avant la première recherche : dernières recherches (un clic les relance)
    et renvoi vers « Lien ou playlist »."""

    def __init__(self, ctrl: Any, search: Any, open_links: Any) -> None:
        super().__init__()
        self.ctrl, self._search = ctrl, search
        col = vbox(self, spacing=theme.px(10))
        col.addSpacing(theme.px(6))
        self.recent_box = QWidget()
        rv = vbox(self.recent_box, spacing=theme.px(8))
        head = hbox(spacing=theme.px(8))
        head.addWidget(label(t("search.recent"), "h2"))
        head.addWidget(button(t("search.recent_clear"), self.clear, kind="flat"))
        head.addStretch(1)
        rv.addLayout(head)
        holder = QWidget()
        self.flow = FlowLayout(holder, spacing=theme.px(8))
        rv.addWidget(holder)
        col.addWidget(self.recent_box)
        col.addSpacing(theme.px(6))
        col.addWidget(label(t("search.link_title"), "h2"))
        col.addWidget(help_text(label(t("search.link_hint"), "dim", wrap=True)))
        col.addWidget(button(t("tab.import"), open_links, icon="import"), 0, Qt.AlignLeft)
        col.addStretch(1)
        self.refresh()

    def refresh(self) -> None:
        drop_layout(self.flow)
        recent = list(getattr(self.ctrl.settings, "recent_searches", []) or [])[:RECENT_MAX]
        for q in recent:
            self.flow.addWidget(button(q.replace("&", "&&"), lambda x=q: self._search(x), icon="search"))
        self.recent_box.setVisible(bool(recent))

    def clear(self) -> None:
        self.ctrl.settings.recent_searches = []
        self.ctrl.settings.save()
        self.refresh()


class SearchView(View):
    player_room = True                         # 1.5.0-rc.7 (B159) : boutons de la sélection au-dessus du lecteur

    def __init__(self, parent: Any, controller: Any, loader: Any) -> None:
        super().__init__(parent, controller, loader)
        self._tracks: Dict[str, TrackResult] = {}
        self._token = 0
        self._last_query = ""
        self._albums: List[TrackResult] = []          # 1.2.1 (C09) : liste d'albums sous un album ouvert
        self._album_open: Any = None
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(DEBOUNCE_MS)
        self._debounce.timeout.connect(self._debounced)

        add_search_tabs(self, "search")                 # 1.4.2 (C182) : Recherche · Haute qualité · Lien
        bar = hbox(spacing=theme.px(8))
        # 1.2.1 (C08) : où chercher (Tout / Titre / Artiste / Album)
        self._field_labels = {"all": t("search.field_all"), "title": t("search.field_title"),
                              "artist": t("search.field_artist"), "album": t("search.field_album")}
        # 1.3.1 (C33) : le choix Tout / Titre / Artiste / Album passe dans le panneau des filtres
        self.entry = line_edit(t("search.placeholder"), "search", big=True)
        self.entry.returnPressed.connect(lambda: self.run_search(force=True))
        self._typed_len = 0
        self.entry.textEdited.connect(self._typed)
        bar.addWidget(self.entry, 1)
        self.filter_btn = button(t("search.filters_short"), self._open_filters, icon="filter",
                                 tooltip=t("search.filters"))
        self.filter_btn.setMinimumHeight(self.entry.sizeHint().height())
        bar.addWidget(self.filter_btn)
        # 1.5.0-rc.7 (C341, C344) : « Mode live » est dans le volet, plus de bouton ici
        # 1.4.2 (C182) : le menu de mode (Classique / Haute qualité) est remplacé par l'onglet Haute qualité
        self.root.addLayout(bar)
        info_row = hbox(spacing=theme.px(8))
        self.back_btn = button(t("search.back_to_albums"), self._close_album, kind="flat", icon="back")
        self.back_btn.hide()
        info_row.addWidget(self.back_btn)
        self.info = metric(label("", "dim"))
        info_row.addWidget(self.info, 1)
        self.root.addLayout(info_row)

        self.table = TrackTable(self, result_columns(), loader=loader, show_covers=True,
                                click_columns=("dl",))
        self.table.fit_content = True                    # 1.4.0-rc.4 (C150)
        self.remember_layout(self.table, "search")
        self._views_timer = QTimer(self)                 # 1.4.0-rc.5 (B90) : vues des lignes qui apparaissent
        self._views_timer.setSingleShot(True)
        self._views_timer.setInterval(200)
        self._views_timer.timeout.connect(self._enrich_visible)
        self.table.verticalScrollBar().valueChanged.connect(lambda _v: self._views_timer.start())
        self.table.set_empty("search", t("search.empty_title"))
        self.table.on_double = self._play
        self.table.on_select = lambda _ids: self._refresh_buttons()
        self.table.on_cell_click = self._cell_click
        self.table.menu_builder = self._menu
        self.root.addWidget(self.table, 1)
        # 1.5.0-rc.7 (C344) : rien de tapé : dernières recherches et liens acceptés, pas un tableau vide ni ses boutons
        self.start_box = SearchStart(self.ctrl, self.search_for, self._open_links)
        self.root.addWidget(self.start_box, 1)
        self.table.hide()

        self.sel_bar = QWidget()
        self.sel_bar.setProperty("role", "row")
        self.sel_bar.hide()
        actions = hbox(self.sel_bar)
        self.preview_btn = button(t("action.listen"), self._preview, icon="play")
        self.sel_lbl = metric(label("", "dim"))
        actions.addWidget(self.sel_lbl)
        actions.addStretch(1)
        actions.addWidget(self.preview_btn)
        self.dl_btn = button(t("action.download"), self._download, kind="primary", icon="download")
        actions.addWidget(self.dl_btn)
        self.root.addWidget(self.sel_bar)
        self._refresh_filter_label()
        self._refresh_buttons()

    # ------------------------------------------------- 1.4.1 (C133, D9) : la haute qualité a sa page
    @property
    def hq(self) -> bool:
        return False

    def on_show(self) -> None:
        self.entry.setFocus()
        self.start_box.refresh()

    def _open_links(self) -> None:
        win = self.window()
        if hasattr(win, "show_view"):
            win.show_view("import")

    def search_for(self, query: str) -> None:
        """Depuis l'omnibar de l'Accueil."""
        self.entry.setText(query)
        self.run_search(force=True)

    def _try_hq(self, soulseek: bool) -> None:
        """1.5.0-rc.5 (C321) : recherche sans résultat : la même recherche en Haute qualité (Soulseek compris) ;
        Soulseek pas encore activé : ses réglages."""
        if soulseek and not getattr(self.ctrl, "slsk_ready", False) and not self.ctrl.settings.soulseek_enabled:
            self.ctrl._emit("open_settings_section", "soulseek")
            return
        win = self.window()
        hq = getattr(win, "views", {}).get("hq")
        if hq is None:
            return
        win.show_view("hq")
        query = self.entry.text().strip()
        if query:
            hq.search_for(query)

    # --------------------------------------------------------------- filtres
    def _active_filters(self) -> list:
        """C33 : filtres actifs, écrits en petit sur le bouton (« Artiste · ≤ 10 min »)."""
        s = self.ctrl.settings
        parts = []
        if s.search_field != "all":
            parts.append(self._field_labels.get(s.search_field, ""))
        try:
            mode = SearchMode(s.search_mode)
        except ValueError:
            mode = SearchMode.ALL
        if mode != SearchMode.ALL:
            parts.append(SEARCH_MODE_LABELS[mode])
        if s.search_max_minutes:
            parts.append(f"≤ {s.search_max_minutes} min")
        if s.exclude_words.strip():
            parts.append(t("search.without_short"))
        if s.search_hide_owned:
            parts.append(t("search.hiding_owned_short"))
        return [p for p in parts if p]

    def _refresh_filter_label(self) -> None:
        active = self._active_filters()
        self.filter_btn.setText(" · ".join(active) if active else t("search.filters_short"))
        self.filter_btn.setProperty("kind", "primary" if active else "")
        self.filter_btn.setIcon(qicon("filter", 16, theme.ON_ACCENT if active else theme.TEXT))
        restyle(self.filter_btn)

    def _open_filters(self) -> None:
        s = self.ctrl.settings

        def apply(words: str, mode: str, minutes: int = 0, hide_owned: bool = False, field: str = "") -> None:
            s.exclude_words, s.search_mode = words, mode
            s.search_max_minutes, s.search_hide_owned = minutes, hide_owned
            if field:
                s.search_field = field
            s.save()
            self._refresh_filter_label()
            if self.entry.text().strip():
                self.run_search(force=True)

        FiltersPopup(self, s.exclude_words, s.search_mode, apply, max_minutes=s.search_max_minutes,
                     hide_owned=s.search_hide_owned, field=s.search_field, fields=self._field_labels)
        self._refresh_filter_label()

    def _filter_summary(self) -> str:
        s = self.ctrl.settings
        parts = []
        try:
            mode = SearchMode(s.search_mode)
        except ValueError:
            mode = SearchMode.ALL
        if mode != SearchMode.ALL:
            parts.append(SEARCH_MODE_LABELS[mode])
        if s.exclude_words.strip():
            parts.append(t("search.without", words=s.exclude_words.strip()))
        if s.search_max_minutes:
            parts.append(t("filters.under_minutes", n=s.search_max_minutes))
        if s.search_hide_owned:
            parts.append(t("search.hiding_owned"))
        return "  ·  " + "  ·  ".join(parts) if parts else ""

    # -------------------------------------------------------------- recherche
    def _typed(self, text: str) -> None:
        """1.5.1 (C359) : un lien collé s'ouvre tout de suite ; tapé lettre par lettre, il attend Entrée."""
        pasted = len(text) - self._typed_len > 1
        self._typed_len = len(text)
        if pasted and self._open_link(text):
            return
        self._debounce.start()

    def _open_link(self, text: str) -> bool:
        if not open_link(self, text):
            return False
        self._debounce.stop()
        self._typed_len = 0
        return True

    def _debounced(self) -> None:
        query = self.entry.text().strip()
        if self.ctrl.is_url(query):
            return
        if len(query) >= MIN_CHARS and query != self._last_query:
            self.run_search()

    def run_search(self, force: bool = False) -> None:
        self._debounce.stop()
        query = self.entry.text().strip()
        if not query or (query == self._last_query and not force and self.table.total):
            return
        if self._open_link(query):
            return
        self._last_query = query
        remember_search(self.ctrl.settings, query)
        self.start_box.hide()
        self.table.show()
        self._token += 1
        token = self._token
        self.info.setText(t("search.running"))
        self.table.show_skeleton()

        self._albums, self._album_open = [], None
        self.back_btn.hide()

        # 1.4.3 (B98) : les résultats s'affichent dès leur arrivée ; « déjà en bibliothèque » suit (sauf si les
        # sons déjà en bibliothèque sont masqués : il faut alors le savoir avant d'afficher).
        annotate = bool(self.ctrl.settings.search_hide_owned)

        def ok(results: List[TrackResult]) -> None:
            if token != self._token or not self.winfo_exists():
                return
            self._show_results(results)
            if not annotate:
                self.refresh_duplicates(token)

        def err(exc: BaseException) -> None:
            if token != self._token or not self.winfo_exists():
                return
            self._last_query = ""
            self.table.set_empty("warn", t("search.failed"), self.ctrl.error_text(exc))
            self.table.set_rows([], keep_selection=False)
            self.info.setText(t("search.failed"))

        self.ctrl.search(query, ok, err, annotate=annotate)

    def _show_results(self, results: List[TrackResult], summary: str = "") -> None:
        hidden = 0
        if self.ctrl.settings.search_hide_owned:          # 1.2.1 (C08)
            kept = [x for x in results if not x.is_duplicate]
            hidden, results = len(results) - len(kept), kept
        self._tracks = {x.video_id: x for x in results}
        self.table.set_empty("search", t("empty.search_title"), t("empty.search_sub"),        # 1.5.0-rc.5 (C321)
                             actions=[(t("empty.search_hq"), lambda: self._try_hq(False)),
                                      (t("empty.search_slsk"), lambda: self._try_hq(True))])
        self.table.set_rows([result_row(x) for x in results], reset_sort=True, keep_selection=False)
        dups = sum(1 for x in results if x.is_duplicate)
        tail = "  ·  " + t("search.in_library", n=dups) if dups else ""
        if hidden:
            tail += "  ·  " + t("search.hidden_owned", n=hidden)
        if summary:
            self.info.setText(summary + tail)
        elif results and all(x.is_album for x in results):
            self.info.setText(plural("search.albums_one", "search.albums_many", len(results)) + "  ·  "
                              + t("search.open_album_hint"))
        else:
            self.info.setText(plural("search.results_one", "search.results_many", len(results))
                              + self._filter_summary() + tail)
        self._refresh_buttons()
        QTimer.singleShot(0, self._enrich_visible)

    def _enrich_visible(self) -> None:
        """1.4.0-rc.5 (B90) : vues chargées seulement pour les lignes à l'écran (puis au défilement)."""
        if not self.winfo_exists():
            return
        rows = [self._tracks.get(i) for i in self.table.visible_iids(margin=3)]
        self.ctrl.enrich_views([x for x in rows if x is not None and not x.is_album], self._on_views)

    # --------------------------------------------------------- albums (1.2.1, C09)
    def _open_album(self, album: TrackResult) -> None:
        if not self._albums:
            self._albums = [x for x in self._tracks.values() if x.is_album]
        self._album_open = album
        self._token += 1
        token = self._token
        self.info.setText(t("search.loading_album", name=album.title))
        self.table.show_skeleton()

        def ok(tracks: List[TrackResult]) -> None:
            if token != self._token or not self.winfo_exists():
                return
            self.back_btn.show()
            self._show_results(tracks, t("search.album_summary", name=album.title, artist=album.artist,
                                         n=len(tracks)))
            self.table.select(self.table.displayed_iids())           # prêt pour « Tout télécharger »

        def err(exc: BaseException) -> None:
            if token != self._token or not self.winfo_exists():
                return
            self.back_btn.show()
            self.table.set_empty("warn", t("search.failed"), self.ctrl.error_text(exc))
            self.table.set_rows([], keep_selection=False)

        self.ctrl.album_tracks(album.video_id, ok, err)

    def _close_album(self) -> None:
        self._token += 1
        self._album_open = None
        self.back_btn.hide()
        albums, self._albums = self._albums, []
        self._show_results(albums)

    def _on_views(self, video_id: str, views: int) -> None:
        track = self._tracks.get(video_id)
        if track is None or not self.winfo_exists():
            return
        track = replace(track, views=views)
        self._tracks[video_id] = track
        row = self.table.row(video_id)
        if row is not None:
            row.data = track
            self.table.update_values(video_id, views=track.views_str)

    # ---------------------------------------------------------------- actions
    def _selected(self) -> List[TrackResult]:
        return [self._tracks[i] for i in self.table.selected_iids() if i in self._tracks and not self._tracks[i].is_album]

    def _refresh_buttons(self) -> None:
        n = len(self._selected())
        self.dl_btn.setText(t("action.download_n", n=n) if n else t("action.download"))
        self.dl_btn.setEnabled(bool(n))
        sel = [self._tracks.get(i) for i in self.table.selected_iids()]
        slsk = bool(sel) and sel[0] is not None and sel[0].slsk is not None
        self.preview_btn.setEnabled(bool(sel) and not slsk)
        self.preview_btn.setToolTip(t("slsk.no_preview") if slsk else "")
        self.sel_bar.setVisible(bool(sel))                       # 1.5.0-rc.7 (C344) : actions avec un son choisi
        self.sel_lbl.setText(plural("search.selected_one", "search.selected_many", n) if n else "")

    def _play(self, iid: str) -> None:
        target = self._tracks.get(iid)
        if target is not None and target.is_album:
            self._open_album(target)
            return
        shown = [self._tracks[i] for i in self.table.displayed_iids() if i in self._tracks and not self._tracks[i].is_album]
        if target is not None and target.slsk is not None:      # Soulseek : pas d'écoute avant téléchargement (C45 : les sources libres, si)
            self.ctrl.message("info", t("slsk.no_preview"))
            return
        if target is not None:
            self.ctrl.play_queue(shown, shown.index(target))
            focus_list(self.table)

    def _preview(self) -> None:
        sel = self.table.selected_iids()
        if sel:
            self._play(sel[0])

    def _download(self) -> None:
        # album ouvert : nom proposé pour une nouvelle playlist = nom de l'album
        ask_and_download(self, self.ctrl, self._selected(),
                         new_name=self._album_open.title if self._album_open is not None else "")

    def _cell_click(self, iid: str, key: str) -> None:
        if key == "dl" and iid in self._tracks and self._tracks[iid].is_album:
            self._open_album(self._tracks[iid])
            return
        if key == "dl" and iid in self._tracks:
            self.table.select([iid])
            ask_and_download(self, self.ctrl, [self._tracks[iid]])

    def _menu(self, iids: List[str]) -> list:
        if not iids:
            return []
        if len(iids) == 1 and iids[0] in self._tracks and self._tracks[iids[0]].is_album:
            return [(t("search.open_album"), lambda: self._open_album(self._tracks[iids[0]]), "go")]
        entries = [(t("action.listen"), self._preview, "play"), (t("dl.picker_title"), self._download, "download")]
        present = [self._tracks[i] for i in iids if i in self._tracks and self._tracks[i].is_duplicate
                   and not self._tracks[i].is_album]
        if present:                                         # 1.4.2 (C186) : le son déjà là, sans le retélécharger
            from .common import ask_add_existing

            entries.append((plural("search.add_existing_one", "search.add_existing_many", len(present)),
                            lambda p=present: ask_add_existing(self, self.ctrl, p), "playlist"))
        if len(iids) == 1 and iids[0] in self._tracks:                     # 1.4.0 (C10.3) : acheter en WAV
            from .common import buy_entry

            x = self._tracks[iids[0]]
            entries += [None, buy_entry(self.ctrl, x.artist, x.title)]
        return entries

    def refresh_duplicates(self, token: Optional[int] = None) -> None:
        """Re-marque les doublons après un téléchargement ou un changement de clé. 1.4.3 (B98) : aussi juste
        après une recherche (`token` : abandonné si une autre recherche a été lancée entre-temps)."""
        tracks = list(self._tracks.values())
        if not tracks:
            return

        def done(annotated: List[TrackResult]) -> None:
            if not self.winfo_exists() or (token is not None and token != self._token):
                return
            if token is not None:
                dups = sum(1 for x in annotated if x.is_duplicate)
                text = self.info.text()
                if dups and t("search.in_library", n=dups) not in text:
                    self.info.setText(text + "  ·  " + t("search.in_library", n=dups))
            for x in annotated:
                self._tracks[x.video_id] = x
                row = self.table.row(x.video_id)
                if row is not None:
                    row.data = x
                    row.tags = ("dup",) if x.is_duplicate else ()
                    self.table.update_values(x.video_id, lib=t("track.already") if x.is_duplicate else "")

        self.ctrl.reannotate(tracks, done)

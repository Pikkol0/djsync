"""Fenêtres modales Qt : confirmation, saisie de texte, choix de playlists (avec création), filtres
de recherche, titre / artiste. Toutes s'ouvrent sans bloquer la boucle (`open()`), centrées sur la
fenêtre principale ; Qt les garde dans l'écran et les dimensionne d'après leur contenu."""
from __future__ import annotations

import sys
from typing import Any, Callable, Dict, List, Optional, Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QLineEdit, QPushButton, QWidget,
)

from ..i18n import t
from ..models import SEARCH_MODE_LABELS, PlaylistInfo, SearchMode
from . import theme
from .icons import qicon
from .widgets import RowTree, button, hbox, label, vbox
from .text_density import help_text  # 1.5.0-rc.7 (C352)


class BaseDialog(QDialog):
    modal = True
    # 1.2.3 (retour testeur Mac) : affiché comme une page de la fenêtre principale (bouton Retour),
    # pas comme une fenêtre séparée. Doublons, Diagnostic, Analyse.
    as_page = False
    # 1.3.2-rc.2 (B47) : Retour (et Échap) quittent la page sans la fermer ; seul « Fermer » la ferme
    back_keeps_page = False

    def __init__(self, parent: Any, title: str, width: int = 440, height: int = 0) -> None:
        win = parent.window() if parent is not None else None
        self._host = win if (self.as_page and win is not None and hasattr(win, "open_dialog_page")) else None
        if self._host is not None:
            super().__init__(self._host.stack)
            self.setWindowFlags(Qt.Widget)
            self.setAttribute(Qt.WA_DeleteOnClose)
            self.setModal(False)
            self.body = vbox(self, margins=theme.px(16), spacing=theme.px(8))
            top = hbox(spacing=theme.px(8))
            top.addWidget(button(t("grid.back"), self.go_back, kind="flat", icon="back"))
            top.addStretch(1)
            self.body.addLayout(top)
            self._closed = False
            return
        super().__init__(win)
        if sys.platform == "darwin":
            # 1.2.0-rc.4 (B05) : sur macOS, une fenêtre ordinaire s'ouvrait derrière DJSync, ou dans un
            # autre espace quand DJSync est en plein écran. Une fenêtre « outil » reste au-dessus de
            # la fenêtre principale, dans le même espace, et se déplace et se redimensionne librement.
            self.setWindowFlag(Qt.Tool, True)
        self.setWindowTitle(title)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setModal(self.modal)
        self.body = vbox(self, margins=theme.px(16), spacing=theme.px(8))
        self.setMinimumWidth(theme.px(width))
        if height:
            self.resize(theme.px(width), theme.px(height))
        self._closed = False

    def heading(self, text: str, sub: str = "") -> None:
        # 1.5.0-rc.7 (C349) : même en-tête sur toutes les pages : Retour, grand titre, une phrase
        self.body.addWidget(label(text, "title" if self._host is not None else "h2"))
        if sub:
            self.body.addWidget(help_text(label(sub, "dim", wrap=True)))

    def footer(self, ok_text: str, on_ok: Callable[[], None], danger: bool = False, cancel_text: str = "",
               show_cancel: bool = True, stretch: bool = True) -> Any:
        """`stretch=False` : le contenu (déjà extensible) prend toute la hauteur libre."""
        if stretch:
            self.body.addStretch(1)
        row = hbox(spacing=theme.px(6))
        row.addStretch(1)
        if show_cancel:
            row.addWidget(button(cancel_text or t("action.cancel"), self.close))
        ok = button(ok_text, on_ok, kind="danger" if danger else "primary")
        ok.setDefault(True)
        row.addWidget(ok)
        self.body.addLayout(row)
        return ok

    def show_dialog(self) -> "BaseDialog":
        if self._host is not None:
            self._host.open_dialog_page(self)
            return self
        if self.modal and sys.platform == "darwin":
            # 1.3.0 (B33) : open() (modale à la fenêtre) devient une FEUILLE sur macOS, qui glisse depuis la
            # fenêtre : l'animation occupe le fil principal sans relâcher Python, et la carte son, qui
            # appelle Python, attendait 120 à 170 ms (blanc dans le son en écoute, à l'ouverture et à la
            # fermeture de « Télécharger vers… »). Modale à l'application et sans animation : la fenêtre
            # outil (B05) s'affiche au-dessus, dans le même espace.
            self.setWindowModality(Qt.ApplicationModal)
            self.show()
        elif self.modal:
            self.open()
        else:
            self.show()
        self.raise_()
        self.activateWindow()
        return self

    def close(self) -> bool:                      # noqa: D401 - même nom que Tk : compatibilité des vues
        already = self._closed
        self._closed = True
        if self._host is not None and not already:
            host, self._host = self._host, None
            result = super().close()
            host.close_dialog_page(self)
            return result
        return super().close()

    def go_back(self) -> None:
        """Bouton Retour d'une page : la ferme, sauf `back_keeps_page` (B47) où elle reste ouverte derrière."""
        if self._host is not None and self.back_keeps_page and hasattr(self._host, "leave_dialog_page"):
            self._host.leave_dialog_page(self)
            return
        self.close()

    def reject(self) -> None:                     # Échap : sur une page, comme le bouton Retour
        if self._host is not None:
            self.go_back()
            return
        super().reject()

    def winfo_exists(self) -> bool:
        from shiboken6 import isValid

        return not self._closed and isValid(self)


class ConfirmDialog(BaseDialog):
    def __init__(self, parent: Any, title: str, message: str, on_confirm: Callable[[], None],
                 confirm_text: str = "", danger: bool = False, detail: str = "",
                 on_cancel: Optional[Callable[[], None]] = None, warning: str = "", cancel_text: str = "",
                 other: Optional[Any] = None) -> None:
        """`other` : (texte, action) d'un troisième choix, en rouge, entre Annuler et le choix principal (B157)."""
        super().__init__(parent, title, 440)
        self._on_confirm, self._on_cancel = on_confirm, on_cancel
        self.heading(title)
        self.body.addWidget(label(message, wrap=True))
        if detail:
            self.body.addWidget(label(detail, "dim", wrap=True))
        self.warning_lbl = None
        if warning:                       # 1.4.3 (A07) : ce qui ne pourra pas être retrouvé, en rouge
            self.warning_lbl = label(warning, "err", wrap=True)
            self.body.addWidget(self.warning_lbl)
        self.ok_btn = self.footer(confirm_text or t("action.confirm"), self._ok, danger=danger, cancel_text=cancel_text)
        self.other_btn = None
        if other is not None:
            self._on_other = other[1]
            self.other_btn = button(other[0], self._other, kind="danger")
            row = self.body.itemAt(self.body.count() - 1).layout()
            row.insertWidget(row.indexOf(self.ok_btn), self.other_btn)
        self.show_dialog()

    def _other(self) -> None:
        self._on_cancel = None
        self.close()
        self._on_other()

    def _ok(self) -> None:
        self._on_cancel = None
        self.close()
        self._on_confirm()

    def closeEvent(self, e: Any) -> None:         # noqa: N802
        cancel, self._on_cancel = self._on_cancel, None
        super().closeEvent(e)
        if cancel:
            cancel()


class ChoiceConfirmDialog(BaseDialog):
    """1.4.3 (A07) : confirmation avec un choix (boutons radio, le premier coché) ; on_confirm(index choisi).
    `details[i]` (gris) et `warnings[i]` (rouge) s'affichent sous le choix i quand il est coché."""

    def __init__(self, parent: Any, title: str, message: str, choices: Sequence[str],
                 on_confirm: Callable[[int], None], confirm_text: str = "", danger: bool = False,
                 details: Sequence[str] = (), warnings: Sequence[str] = ()) -> None:
        from PySide6.QtWidgets import QButtonGroup

        from .widgets import WrapRadioButton

        # 1.4.3-rc.2 (B119) : largeur au texte (choix sur une ligne si possible, 680 px au plus), choix et textes
        # sur plusieurs lignes au-delà (plus rien de coupé)
        super().__init__(parent, title, 460)
        fm = self.fontMetrics()
        longest = max([fm.horizontalAdvance(c) for c in choices] or [0]) + theme.px(16 * 2 + 28)
        self.setMinimumWidth(min(max(theme.px(460), longest), theme.px(680)))
        self._on_confirm = on_confirm
        self._details, self._warnings = list(details), list(warnings)
        self.heading(title)
        self.body.addWidget(label(message, wrap=True))
        self.group = QButtonGroup(self)
        self.radios: List[Any] = []
        for i, text in enumerate(choices):
            r = WrapRadioButton(text)
            r.setChecked(i == 0)
            self.group.addButton(r, i)
            self.radios.append(r)
            self.body.addWidget(r)
        self.detail_lbl = label("", "dim", wrap=True)
        self.warning_lbl = label("", "err", wrap=True)
        self.body.addWidget(self.detail_lbl)
        self.body.addWidget(self.warning_lbl)
        self.group.idToggled.connect(lambda _i, on: on and self._update())
        self._update()
        self.footer(confirm_text or t("action.confirm"), self._ok, danger=danger)
        self.show_dialog()

    @property
    def choice(self) -> int:
        return max(0, self.group.checkedId())

    def _update(self) -> None:
        i = self.choice
        detail = self._details[i] if i < len(self._details) else ""
        warning = self._warnings[i] if i < len(self._warnings) else ""
        self.detail_lbl.setText(detail)
        self.detail_lbl.setVisible(bool(detail))
        self.warning_lbl.setText(warning)
        self.warning_lbl.setVisible(bool(warning))

    def _ok(self) -> None:
        i = self.choice
        self.close()
        self._on_confirm(i)


class TextInputDialog(BaseDialog):
    def __init__(self, parent: Any, title: str, prompt: str, on_ok: Callable[[str], None], initial: str = "",
                 confirm_text: str = "", allow_empty: bool = False) -> None:
        super().__init__(parent, title, 400)
        self._on_ok, self._allow_empty = on_ok, allow_empty
        self.body.addWidget(label(prompt, "dim"))
        self._entry = QLineEdit(initial)
        self._entry.selectAll()
        self._entry.returnPressed.connect(self._ok)
        self.body.addWidget(self._entry)
        self.footer(confirm_text or t("action.ok"), self._ok)
        self.show_dialog()
        self._entry.setFocus()

    def _ok(self) -> None:
        text = self._entry.text().strip()
        if text or self._allow_empty:
            self.close()
            self._on_ok(text)


class _CheckItem:
    """Vue « case à cocher » d'une ligne de l'arbre (mêmes méthodes que QCheckBox, pour les vues et
    les tests : isChecked / setChecked / text / isVisible)."""

    def __init__(self, item: Any) -> None:
        self.item = item

    def isChecked(self) -> bool:                  # noqa: N802
        return self.item.checkState(0) == Qt.Checked

    def setChecked(self, on: bool) -> None:       # noqa: N802
        self.item.setCheckState(0, Qt.Checked if on else Qt.Unchecked)

    def text(self) -> str:
        return self.item.text(0)

    def isVisible(self) -> bool:                  # noqa: N802
        it = self.item
        while it is not None:
            if it.isHidden():
                return False
            it = it.parent()
        return True


class PlaylistPicker(BaseDialog):
    """Cocher une ou plusieurs playlists, ou en créer une. `on_ok(liste d'identifiants)`.
    1.2.1 (C02) : arborescence avec les dossiers comme dans Rekordbox, recherche qui garde les
    dossiers parents visibles, création dans le dossier sélectionné."""

    def __init__(self, parent: Any, controller: Any, title: str, confirm_text: str,
                 on_ok: Callable[[List[int]], None], multi: bool = True, preselect: Sequence[int] = (),
                 new_name: str = "", exclude: Sequence[int] = (), allow_empty: bool = False,
                 subtitle: str = "", none_text: str = "") -> None:

        super().__init__(parent, title, 460, 560)
        self.ctrl = controller
        self._on_ok, self._multi, self._allow_empty = on_ok, multi, allow_empty
        self._exclude = set(exclude)
        self._checked: set = set(preselect)
        self._vars: Dict[int, _CheckItem] = {}
        self._folders: Dict[int, Any] = {}
        self._filling = False
        # 1.4.2 (B112) : « Aucune playlist : bibliothèque seulement » seulement quand on télécharge (allow_empty)
        self._none_text = none_text or (t("picker.selected_none") if allow_empty else t("picker.selected_nothing"))
        self.heading(title, subtitle)
        # 1.4.2 (C149) : bandeau « Sélectionnées » : une pastille par playlist cochée, toujours visible
        from .widgets import FlowLayout

        self._chips_box = QWidget()
        self._chips = FlowLayout(self._chips_box, spacing=theme.px(4))
        self._chips_title = label(t("picker.selected"), "section")
        self.body.addWidget(self._chips_title)
        self.body.addWidget(self._chips_box)
        self._filter = QLineEdit()
        self._filter.setPlaceholderText(t("picker.search"))
        self._filter.setClearButtonEnabled(True)
        self._filter.textChanged.connect(self._apply_filter)
        self.body.addWidget(self._filter)
        self._tree = RowTree()
        self._tree.setHeaderHidden(True)
        self._tree.setRootIsDecorated(True)
        self._tree.setUniformRowHeights(True)
        self._tree.itemChanged.connect(self._item_changed)
        self._tree.itemClicked.connect(self._item_clicked)        # 1.2.3 : un clic sur le nom coche / décoche
        self._box_toggled: Any = None
        self.body.addWidget(self._tree, 1)
        self._empty = label(t("picker.none"), "faint")
        self._empty.hide()
        self.body.addWidget(self._empty)
        row = hbox()
        self._new = QLineEdit(new_name)
        self._new.setPlaceholderText(t("picker.new_name"))
        self._new.returnPressed.connect(self._create)
        row.addWidget(self._new, 1)
        row.addWidget(button(t("action.create"), self._create, icon="plus"))
        self.body.addLayout(row)
        self._where = label("", "faint")
        self.body.addWidget(self._where)
        self._tree.currentItemChanged.connect(lambda *_: self._show_where())
        self._ok_btn = self.footer(confirm_text, self._confirm, stretch=False)
        self.show_dialog()
        self._reload()

    # ------------------------------------------------------------------ arbre
    @staticmethod
    def _paths(playlists: List[PlaylistInfo], exclude: set) -> List[tuple]:
        """(chemin « Dossier / Playlist », playlist) des playlists où l'on peut ajouter, triés."""
        by_id = {p.playlist_id: p for p in playlists}

        def path(p: PlaylistInfo) -> str:
            parts, cur, guard = [p.name], p, 0
            while cur.parent_id and cur.parent_id in by_id and guard < 10:
                cur = by_id[cur.parent_id]
                parts.append(cur.name)
                guard += 1
            return " / ".join(reversed(parts))

        rows = [(path(p), p) for p in playlists if not p.is_folder and p.playlist_id not in exclude and p.is_editable]
        return sorted(rows, key=lambda r: r[0].lower())

    def _reload(self, tick: Optional[int] = None) -> None:
        from PySide6.QtWidgets import QTreeWidgetItem

        def show(playlists: List[PlaylistInfo]) -> None:
            if self._closed:
                return
            if tick is not None:
                self._checked = {tick} if not self._multi else self._checked | {tick}
            self._filling = True
            self._tree.clear()
            self._vars.clear()
            self._folders.clear()
            by_parent: Dict[int, List[PlaylistInfo]] = {}
            for p in playlists:
                by_parent.setdefault(p.parent_id, []).append(p)
            usable = {p.playlist_id for _path, p in self._paths(playlists, self._exclude)}

            def add(parent_item: Any, parent_id: int, depth: int = 0) -> bool:
                any_child = False
                kids = sorted(by_parent.get(parent_id, []), key=lambda p: (not p.is_folder, p.sequence, p.name.lower()))
                for p in kids:
                    if depth > 12:
                        break
                    if p.is_folder:
                        item = QTreeWidgetItem([p.name])
                        item.setData(0, Qt.UserRole, ("folder", p.playlist_id))
                        item.setFlags((item.flags() | Qt.ItemIsEnabled | Qt.ItemIsSelectable) & ~Qt.ItemIsUserCheckable)
                        (parent_item.addChild if parent_item is not None else self._tree.addTopLevelItem)(item)
                        if add(item, p.playlist_id, depth + 1):
                            any_child = True
                        self._folders[p.playlist_id] = item
                    elif p.playlist_id in usable:
                        item = QTreeWidgetItem([f"{p.name}   ·   {p.track_count}"])
                        item.setData(0, Qt.UserRole, ("playlist", p.playlist_id))
                        item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                        item.setCheckState(0, Qt.Checked if p.playlist_id in self._checked else Qt.Unchecked)
                        (parent_item.addChild if parent_item is not None else self._tree.addTopLevelItem)(item)
                        self._vars[p.playlist_id] = _CheckItem(item)
                        any_child = True
                return any_child

            add(None, 0)
            self._tree.expandAll()
            self._filling = False
            self._empty.setVisible(not self._vars)
            self._apply_filter()
            self._fit_height(len(playlists))                    # 1.4.2 (C149)
            if tick is not None and tick in self._vars:
                self._tree.scrollToItem(self._vars[tick].item)
            else:                                               # C149 : jusqu'à la première playlist cochée
                first = next((cb.item for _pid, cb in self._vars.items() if cb.isChecked()), None)
                if first is not None:
                    self._tree.scrollToItem(first)
            self._refresh_ok()

        self.ctrl.fetch_playlists(show)

    def _apply_filter(self, text: str = "") -> None:
        words = (text or self._filter.text()).lower().split()

        def visit(item: Any) -> bool:
            kind, _pid = item.data(0, Qt.UserRole) or ("", 0)
            if kind == "playlist":
                cb = _CheckItem(item)
                path = item.text(0).lower()
                parent = item.parent()
                while parent is not None:                     # le nom du dossier compte aussi
                    path = parent.text(0).lower() + " " + path
                    parent = parent.parent()
                show = cb.isChecked() or all(w in path for w in words)
            else:
                show = False
                for i in range(item.childCount()):
                    show = visit(item.child(i)) or show
                show = show or (not words and item.childCount() == 0)
            item.setHidden(not show)
            return show

        for i in range(self._tree.topLevelItemCount()):
            visit(self._tree.topLevelItem(i))

    def _item_changed(self, item: Any, _col: int) -> None:
        if self._filling:
            return
        kind, pid = item.data(0, Qt.UserRole) or ("", 0)
        if kind == "playlist":
            self._box_toggled = item                   # clic sur la case : Qt l'a déjà cochée
            self._toggled(pid, item.checkState(0) == Qt.Checked)

    def _item_clicked(self, item: Any, _col: int) -> None:
        """Clic n'importe où sur la ligne d'une playlist : cocher / décocher (comme la case)."""
        toggled, self._box_toggled = self._box_toggled, None
        kind, _pid = item.data(0, Qt.UserRole) or ("", 0)
        if kind != "playlist" or toggled is item:
            return
        cb = _CheckItem(item)
        cb.setChecked(not cb.isChecked())
        self._box_toggled = None

    def _target_folder(self) -> int:
        """Dossier où créer une playlist : le dossier sélectionné, ou celui de la playlist sélectionnée."""
        item = self._tree.currentItem()
        while item is not None:
            kind, pid = item.data(0, Qt.UserRole) or ("", 0)
            if kind == "folder":
                return int(pid)
            item = item.parent()
        return 0

    def _show_where(self) -> None:
        folder = self._target_folder()
        item = self._folders.get(folder)
        self._where.setText(t("picker.create_in", folder=item.text(0)) if item is not None else "")

    def _toggled(self, pid: int, on: bool) -> None:
        if on:
            if not self._multi:
                self._filling = True
                for other, cb in self._vars.items():
                    if other != pid and cb.isChecked():
                        cb.setChecked(False)
                self._filling = False
            self._checked = {pid} if not self._multi else self._checked | {pid}
        else:
            self._checked.discard(pid)
        self._refresh_ok()

    def _selected(self) -> List[int]:
        return [pid for pid, cb in self._vars.items() if cb.isChecked()]

    def _refresh_ok(self) -> None:
        self._ok_btn.setEnabled(self._allow_empty or bool(self._selected()))
        self._refresh_chips()

    # ------------------------------------------------- 1.4.2 (C149) : sélection visible, hauteur adaptée
    def _refresh_chips(self) -> None:
        while self._chips.count():
            item = self._chips.takeAt(0)
            if item is not None and item.widget() is not None:
                item.widget().deleteLater()
        names = {pid: cb.item.text(0).split("   ·   ")[0] for pid, cb in self._vars.items()}
        chosen = [pid for pid in self._selected() if pid in names]
        if not chosen:
            self._chips.addWidget(label(self._none_text, "faint"))
        for pid in chosen:
            b = button(names[pid], lambda _c=False, p=pid: self._unpick(p), kind="flat", icon="close",
                       tooltip=t("picker.unselect"))
            b.setProperty("chip", True)
            # 1.4.2 (B112) : pastille contrastée (couleur d'accent, texte clair), lisible sur tous les thèmes
            b.setIcon(qicon("close", 12, theme.ON_ACCENT))
            b.setStyleSheet(f"QPushButton {{ background: {theme.ACCENT}; color: {theme.ON_ACCENT}; "
                            f"border: 1px solid {theme.ACCENT}; border-radius: {theme.px(11)}px; "
                            f"padding: {theme.px(2)}px {theme.px(10)}px; font-weight: 600; }}")
            self._chips.addWidget(b)
        self._chips_box.updateGeometry()

    def chip_names(self) -> List[str]:
        out = []
        for i in range(self._chips.count()):
            w = self._chips.itemAt(i).widget()
            if isinstance(w, QPushButton):
                out.append(w.text())
        return out

    def _unpick(self, pid: int) -> None:
        cb = self._vars.get(pid)
        if cb is not None:
            cb.setChecked(False)                       # _item_changed suit (décoche et met à jour)

    def _fit_height(self, n: int) -> None:
        """La fenêtre grandit avec le nombre de playlists, jusqu'à 80 % de la hauteur de l'écran (puis la liste
        défile)."""
        if self._host is not None or getattr(self, "_fitted", False):
            return
        self._fitted = True
        screen = self.screen() if hasattr(self, "screen") else None
        avail = screen.availableGeometry().height() if screen is not None else 800
        row = max(self._tree.sizeHintForRow(0), theme.px(22)) if self._tree.topLevelItemCount() else theme.px(22)
        want = self.sizeHint().height() - self._tree.sizeHint().height() + row * (n + 1) + theme.px(12)
        height = max(theme.px(420), min(int(avail * 0.8), want))
        self.resize(self.width(), height)
        self._place(screen)

    def _place(self, screen: Any = None) -> None:
        """1.4.2 (B109) : centrée sur la fenêtre de DJSync et entière dans l'écran (elle prenait sa hauteur après
        avoir été placée et débordait en bas)."""
        screen = screen or (self.screen() if hasattr(self, "screen") else None)
        if screen is None:
            return
        geo = screen.availableGeometry()
        frame = self.frameGeometry()
        extra = max(0, frame.height() - self.height())             # barre de titre
        if self.height() + extra > geo.height():
            self.resize(self.width(), max(theme.px(320), geo.height() - extra))
        owner = self.parentWidget().window() if self.parentWidget() is not None else None
        centre = owner.frameGeometry().center() if owner is not None else geo.center()
        w, h = self.frameGeometry().width(), self.height() + extra
        x = min(max(centre.x() - w // 2, geo.left()), geo.right() - w + 1)
        y = min(max(centre.y() - h // 2, geo.top()), geo.bottom() - h + 1)
        self.move(x, y)

    def _create(self) -> None:
        name = self._new.text().strip()
        if not name:
            return
        self._new.setEnabled(False)

        def done(pid: Any) -> None:
            if not self._closed:
                self._new.setEnabled(True)
                self._new.clear()
                self._reload(tick=getattr(pid, "playlist_id", pid))

        def fail(exc: BaseException) -> None:
            if not self._closed:
                self._new.setEnabled(True)
            self.ctrl._on_error(exc)

        self.ctrl.create_playlist(name, self._target_folder(), ok=done, err=fail)

    def _confirm(self) -> None:
        ids = self._selected()
        if not ids and not self._allow_empty:
            return
        self.close()
        self._on_ok(ids)


class HqFiltersPopup(BaseDialog):
    """1.4.1 (C134) : filtres de la page Haute qualité (sources, album ou titre, format, débit, durée, et pour
    Soulseek place libre et vitesse). Les filtres sans objet sont masqués (Soulseek coupé : pas de pair).
    Un seul modèle : `core.search.ResultFilter` ; `on_apply(filtre)`."""

    KBPS = (0, 192, 256, 320)
    SPEEDS = (0, 100, 500, 1000)

    def __init__(self, parent: Any, current: Any, on_apply: Callable[[Any], None], sources: Sequence[str],
                 soulseek: bool) -> None:
        from PySide6.QtWidgets import QCheckBox, QComboBox, QLineEdit, QSpinBox

        from ..core.search import FAMILIES, ResultFilter
        from .search_progress import SOURCE_NAMES

        super().__init__(parent, t("filters.title"), 440)
        self._on_apply, self._cls = on_apply, ResultFilter
        self.heading(t("filters.title"))
        self.body.addWidget(label(t("hq.filter_sources"), "dim"))
        self._sources: Dict[str, Any] = {}
        row = hbox(spacing=theme.px(10))
        for key in list(sources) + (["soulseek"] if soulseek else []):
            box = QCheckBox(SOURCE_NAMES.get(key, key))
            box.setChecked(not current.sources or key in current.sources)
            row.addWidget(box)
            self._sources[key] = box
        row.addStretch(1)
        self.body.addLayout(row)
        self.body.addWidget(label(t("hq.filter_kind"), "dim"))
        self._kind = QComboBox()
        self._kinds = {"all": t("hq.kind_all"), "album": t("hq.kind_albums"), "track": t("hq.kind_tracks")}
        self._kind.addItems(list(self._kinds.values()))
        self._kind.setCurrentText(self._kinds.get(current.kind, self._kinds["all"]))
        self.body.addWidget(self._kind)
        self.body.addWidget(label(t("hq.filter_format"), "dim"))
        self._families: Dict[str, Any] = {}
        row = hbox(spacing=theme.px(10))
        for fam in FAMILIES:
            box = QCheckBox(t(f"hq.family_{fam}"))
            box.setChecked(not current.families or fam in current.families)
            row.addWidget(box)
            self._families[fam] = box
        row.addStretch(1)
        self.body.addLayout(row)
        self.body.addWidget(label(t("hq.filter_kbps"), "dim"))
        self._kbps = QComboBox()
        self._kbps_labels = {k: (t("hq.kbps_any") if k == 0 else t("hq.kbps_min", n=k)) for k in self.KBPS}
        self._kbps.addItems(list(self._kbps_labels.values()))
        self._kbps.setCurrentText(self._kbps_labels.get(current.min_kbps, self._kbps_labels[0]))
        self._kbps.setToolTip(t("hq.kbps_tip"))
        self.body.addWidget(self._kbps)
        self.body.addWidget(label(t("hq.filter_duration"), "dim"))
        row = hbox(spacing=theme.px(8))
        self._duration = QLineEdit(_mmss(current.duration_s) if current.duration_s else "")
        self._duration.setPlaceholderText(t("hq.duration_placeholder"))
        row.addWidget(self._duration, 1)
        row.addWidget(label("±", "dim"))
        self._tolerance = QSpinBox()
        self._tolerance.setRange(1, 60)
        self._tolerance.setSuffix(" s")
        self._tolerance.setValue(current.tolerance_s or 5)
        row.addWidget(self._tolerance)
        self.body.addLayout(row)
        self._free = QCheckBox(t("hq.filter_free_slot"))
        self._free.setChecked(current.free_slot)
        self._speed = QComboBox()
        self._speed_labels = {k: (t("hq.speed_any") if k == 0 else t("hq.speed_min", n=k)) for k in self.SPEEDS}
        self._speed.addItems(list(self._speed_labels.values()))
        self._speed.setCurrentText(self._speed_labels.get(current.min_speed_kbs, self._speed_labels[0]))
        if soulseek:
            self.body.addWidget(label(t("hq.filter_peer"), "dim"))
            self.body.addWidget(self._free)
            self.body.addWidget(self._speed)
        self.soulseek_fields = soulseek
        ok = self.footer(t("action.apply"), self._apply)
        row = self.body.itemAt(self.body.count() - 1).layout()
        row.insertWidget(0, button(t("hq.filter_reset"), self._reset, kind="flat"))
        self.ok_btn = ok
        self.show_dialog()

    def value(self) -> Any:
        sources = tuple(k for k, b in self._sources.items() if b.isChecked())
        fams = tuple(k for k, b in self._families.items() if b.isChecked())
        f = self._cls()
        f.sources = () if len(sources) == len(self._sources) else sources
        f.families = () if len(fams) == len(self._families) else fams
        f.kind = next((k for k, v in self._kinds.items() if v == self._kind.currentText()), "all")
        f.min_kbps = next((k for k, v in self._kbps_labels.items() if v == self._kbps.currentText()), 0)
        f.duration_s = _parse_mmss(self._duration.text())
        f.tolerance_s = self._tolerance.value()
        if self.soulseek_fields:
            f.free_slot = self._free.isChecked()
            f.min_speed_kbs = next((k for k, v in self._speed_labels.items() if v == self._speed.currentText()), 0)
        return f

    def _apply(self) -> None:
        f = self.value()
        self.close()
        self._on_apply(f)

    def _reset(self) -> None:
        self.close()
        self._on_apply(self._cls())


def _mmss(seconds: int) -> str:
    return f"{seconds // 60}:{seconds % 60:02d}"


def _parse_mmss(text: str) -> int:
    """« 4:28 » -> 268 ; « 268 » -> 268 ; vide ou illisible -> 0."""
    text = (text or "").strip()
    try:
        if ":" in text:
            m, s = text.split(":", 1)
            return int(m) * 60 + int(s)
        return int(text) if text else 0
    except ValueError:
        return 0


class FiltersPopup(BaseDialog):
    """Options de recherche avancées : mots à exclure, type de résultat ; 1.2.1 (C08) : durée
    maximale et « masquer ce qui est déjà dans la bibliothèque ». `on_apply(mots, type, minutes,
    masquer)` ; le champ (Tout / Titre / Artiste / Album) est à côté de la barre de recherche."""

    MINUTES = (0, 6, 8, 10, 15, 20)

    def __init__(self, parent: Any, exclude_words: str, mode: str, on_apply: Callable[..., None],
                 max_minutes: int = 0, hide_owned: bool = False, field: str = "",
                 fields: Optional[Dict[str, str]] = None) -> None:
        super().__init__(parent, t("filters.title"), 420)
        self._on_apply = on_apply
        self.heading(t("filters.title"))
        self._fields = fields or {}
        self._field: Optional[QComboBox] = None
        if self._fields:                              # 1.3.1 (C33) : « chercher dans » en tête du panneau
            self.body.addWidget(label(t("search.field_label"), "dim"))
            self._field = QComboBox()
            self._field.setToolTip(t("search.field_tip"))
            self._field.addItems(list(self._fields.values()))
            self._field.setCurrentText(self._fields.get(field, next(iter(self._fields.values()))))
            self.body.addWidget(self._field)
        self.body.addWidget(label(t("filters.exclude"), "dim"))
        self._words = QLineEdit(exclude_words)
        self._words.setPlaceholderText(t("filters.exclude_placeholder"))
        self._words.returnPressed.connect(self._apply)
        self.body.addWidget(self._words)
        self.body.addWidget(label(t("filters.exclude_hint"), "faint", wrap=True))
        self.body.addWidget(label(t("filters.type"), "dim"))
        self._labels = {m.value: SEARCH_MODE_LABELS[m] for m in SearchMode if m != SearchMode.ARTISTS}
        self._menu = QComboBox()
        self._menu.addItems(list(self._labels.values()))
        self._menu.setCurrentText(self._labels.get(mode, SEARCH_MODE_LABELS[SearchMode.ALL]))
        self.body.addWidget(self._menu)
        self.body.addWidget(label(t("filters.max_duration"), "dim"))
        self._minutes = QComboBox()
        self._minute_labels = {m: (t("filters.any_duration") if m == 0 else t("filters.under_minutes", n=m))
                               for m in self.MINUTES}
        self._minutes.addItems(list(self._minute_labels.values()))
        self._minutes.setCurrentText(self._minute_labels.get(max_minutes, self._minute_labels[0]))
        self.body.addWidget(self._minutes)
        self._hide_owned = QCheckBox(t("filters.hide_owned"))
        self._hide_owned.setChecked(hide_owned)
        self.body.addWidget(self._hide_owned)
        self.footer(t("action.apply"), self._apply)
        self.show_dialog()

    def _apply(self) -> None:
        text = self._menu.currentText()
        value = next((k for k, v in self._labels.items() if v == text), SearchMode.ALL.value)
        minutes = next((k for k, v in self._minute_labels.items() if v == self._minutes.currentText()), 0)
        words = self._words.text().strip()
        field = ""
        if self._field is not None:
            field = next((k for k, v in self._fields.items() if v == self._field.currentText()), "all")
        self.close()
        if self._fields:
            self._on_apply(words, value, minutes, self._hide_owned.isChecked(), field)
        else:
            self._on_apply(words, value, minutes, self._hide_owned.isChecked())



class ErrorReportDialog(BaseDialog):
    """1.2.3 : « Une erreur est survenue : envoyer un rapport à l'auteur ? » (non bloquant)."""

    modal = False

    def __init__(self, parent: Any, summary: str, answer: Callable[[bool], None],
                 on_always: Optional[Callable[[], None]] = None) -> None:
        from PySide6.QtWidgets import QCheckBox

        super().__init__(parent, t("err_report.title"), 460)
        self._answer: Optional[Callable[[bool], None]] = answer
        self._on_always = on_always
        self.heading(t("err_report.title"), t("err_report.sub"))
        self.body.addWidget(label(summary, "faint", wrap=True))
        self.body.addWidget(label(t("err_report.what"), "dim", wrap=True))
        self.always = QCheckBox(t("err_report.always"))
        self.body.addWidget(self.always)
        self.footer(t("err_report.send"), self._send, cancel_text=t("err_report.dont"))
        self.show_dialog()

    def _send(self) -> None:
        answer, self._answer = self._answer, None
        if self.always.isChecked() and self._on_always is not None:
            self._on_always()
        self.close()
        if answer:
            answer(True)

    def closeEvent(self, e: Any) -> None:         # noqa: N802
        answer, self._answer = self._answer, None
        super().closeEvent(e)
        if answer:
            answer(False)

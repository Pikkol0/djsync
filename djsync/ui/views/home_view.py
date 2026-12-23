"""Vue Accueil : barre de recherche / lien (« omnibar ») et clés USB détectées.

Une ligne par clé : nom, chemin, espace libre, contenu (titres, playlists, non analysés),
export.pdb, et l'action utile (connecter, ouvrir la bibliothèque, analyser).
"""
from __future__ import annotations

import logging

from typing import Any, List

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import QProgressBar, QPushButton, QWidget

from ...i18n import plural, t
from .. import theme
from ..ctrl.library_ops import DriveSummary
from ..icons import qicon
from ..widgets import ColumnsBox, FlowLayout, button, chip, hbox, icon_label, label, line_edit, panel, vbox
from .common import View, human_size
from ..text_density import detail as secondary, help_text, metric  # 1.5.0-rc.7 (C352, C353)

log = logging.getLogger(__name__)


# 1.4.2 (C182) : « À régler » : onglets du Diagnostic avec leur compteur
TODO_TILES = (("missing", "warn"), ("dup", "duplicates"), ("quality", "wave"), ("uniformize", "tag"))


def art_tile(icon: str, size: int, color: str, solid: bool = False) -> Any:
    """1.5.0-rc.5 (C314) : vignette d'icône de Liquid (maquette) : carré arrondi en dégradé de `color` vers un ton
    sombre (ou plein), ombre douce, icône blanche au centre. Dessinée par le code, nette en x2."""
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPixmap
    from PySide6.QtWidgets import QLabel

    px = theme.px(size)
    pad = theme.px(4)
    pm = QPixmap((px + 2 * pad) * 2, (px + 2 * pad) * 2)
    pm.setDevicePixelRatio(2.0)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    r = QRectF(pad, pad, px, px)
    dark = theme.luminance(theme.BG) < 0.5
    clear = theme.is_ios() and color != theme.ACCENT                        # 1.5.0-rc.7 (C339) : tuile neutre = verre
    radius = max(theme.px(4), px * (0.2 if clear else 0.08))
    for i in range(0 if clear else 4, 0, -1):                                       # ombre douce
        shade = QColor(0, 0, 0, 22)
        p.setPen(Qt.NoPen)
        p.setBrush(shade)
        p.drawRoundedRect(r.adjusted(-i * 0.6, i * 0.9, i * 0.6, i * 1.4), radius + i, radius + i)
    if clear:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 26 if dark else 120))
    elif solid:
        p.setBrush(QColor(color))
    else:
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor(color))
        g.setColorAt(1, QColor(theme.mix(color, "#0B0B12", 0.72)))
        p.setBrush(g)
    p.drawRoundedRect(r, radius, radius)
    if clear:
        from ..glass import draw_rim

        draw_rim(p, r.adjusted(0.5, 0.5, -0.5, -0.5), radius, dark)
    k = int(px * 0.46)
    ic = qicon(icon, max(12, k), "#FFFFFF" if dark or not clear else theme.TEXT).pixmap(k, k)
    p.drawPixmap(int(r.center().x() - k / 2), int(r.center().y() - k / 2), ic)
    p.end()
    lab = QLabel()
    lab.setPixmap(pm)
    lab.setFixedSize(px + 2 * pad, px + 2 * pad)
    lab.setStyleSheet("background: transparent;")
    return lab


class _ActionTile(QPushButton):
    """1.4.2 (A2-17) : tuile d'action de l'Accueil : icône, titre en gras, sous-titre en gris normal."""

    def __init__(self, icon: str, title: str, sub: str, icon_size: int = 24) -> None:
        super().__init__()
        from PySide6.QtWidgets import QSizePolicy

        self.setProperty("kind", "tile")
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)      # même hauteur pour les 4
        lay = hbox(self, margins=theme.px(12), spacing=theme.px(10))
        if theme.is_ios():                                  # 1.5.0-rc.5 (C314) : vignette d'icône (maquette)
            art = art_tile(icon, 56, theme.ACCENT if icon == "play" else theme.mix(theme.SURFACE, theme.TEXT, 0.16),
                           solid=True)
            art.setAttribute(Qt.WA_TransparentForMouseEvents)
            lay.setSpacing(theme.px(12))
        else:
            art = icon_label(icon, icon_size, theme.ACCENT)
        lay.addWidget(art, 0, Qt.AlignVCenter)
        self._art = art
        text = vbox(spacing=theme.px(1))
        self.title_lbl = label(title, wrap=True)                 # 1.5.0-rc.7 (C340) : trois tuiles sur une ligne
        self.title_lbl.setStyleSheet(f"font-size: {theme.font_pt(2):.1f}pt; font-weight: 600; background: transparent;")
        self.sub_lbl = help_text(label(sub, "dim", wrap=True))
        self.sub_lbl.setStyleSheet(f"font-size: {theme.font_pt(0.5):.1f}pt; font-weight: 400; background: transparent;")
        for w in (self.title_lbl, self.sub_lbl):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
            text.addWidget(w)
        lay.addLayout(text, 1)
        self._title = title
        self.hover_play = None                                   # 1.5.0-rc.5 (C315) : bouton lecture rond au survol

    def add_hover_play(self, tip: str) -> Any:
        """1.5.0-rc.5 (C314, C315) : bouton lecture rond de la couleur choisie, en bas à droite de la tuile, montré au
        survol (animations « Toutes ») ; un clic fait comme un clic sur la tuile."""
        from PySide6.QtWidgets import QToolButton

        from ..icons import qicon

        b = QToolButton(self)
        b.setObjectName("hover_play")
        size = theme.px(44)
        b.setFixedSize(size, size)
        b.setIcon(qicon("play", 18, theme.ON_ACCENT))
        b.setIconSize(QSize(theme.px(18), theme.px(18)))
        b.setToolTip(tip)
        b.setAccessibleName(tip)
        b.setCursor(Qt.PointingHandCursor)
        b.setStyleSheet(f"QToolButton#hover_play {{ background: {theme.ACCENT}; border: 0; border-radius: {size // 2}px; }}"
                        f"QToolButton#hover_play:hover {{ background: {theme.mix(theme.ACCENT, '#FFFFFF', 0.12)}; }}")
        b.clicked.connect(self.click)
        b.hide()
        self.hover_play = b
        return b

    def _place_play(self) -> None:
        b = self.hover_play
        if b is not None:
            m = theme.px(14)
            b.move(self.width() - b.width() - m, self.height() - b.height() - m)

    def enterEvent(self, e: Any) -> None:  # noqa: N802
        super().enterEvent(e)
        from .. import motion

        if self.hover_play is not None and motion.rich():
            self._place_play()
            self.hover_play.show()
            self.hover_play.raise_()
            motion.slide_in(self.hover_play, dy=theme.px(8))

    def leaveEvent(self, e: Any) -> None:  # noqa: N802
        super().leaveEvent(e)
        if self.hover_play is not None:
            self.hover_play.hide()

    def text(self) -> str:  # noqa: D401 - lisible par les tests et l'accessibilité
        return f"{self._title}\n{self.sub_lbl.text()}"

    # Hauteur selon la largeur, mais sans « heightForWidth » (sinon la rangée donne à chaque tuile une
    # hauteur différente) : les quatre tuiles prennent la hauteur de la plus haute.
    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return False

    def _height(self) -> int:
        lay = self.layout()
        w = self.width() if self.width() > 50 else lay.sizeHint().width()
        return max(lay.minimumSize().height(), lay.totalHeightForWidth(w) if lay.hasHeightForWidth() else 0)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.layout().sizeHint().width(), self._height())

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.layout().minimumSize().width(), self._height())

    def resizeEvent(self, e: Any) -> None:  # noqa: N802
        super().resizeEvent(e)
        self._place_play()
        if e.oldSize().width() != e.size().width():
            # 1.5.0-rc.7 (C340) : fenêtre étroite : titre seul, sans vignette (le détail reste dans la bulle)
            self._art.setVisible(e.size().width() >= theme.px(230))
            self.sub_lbl.setVisible(e.size().width() >= theme.px(200))
            self.updateGeometry()


class HomeView(View):
    def __init__(self, parent: Any, controller: Any, loader: Any) -> None:
        super().__init__(parent, controller, loader)
        # 1.4.2 (A2-17) : la page défile quand la fenêtre est basse (860 × 560) : les pastilles et les boutons
        # des cartes passent à la ligne au lieu de se chevaucher
        from PySide6.QtWidgets import QFrame, QScrollArea

        outer = self.root
        outer.setContentsMargins(0, 0, 0, 0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("home_inner")
        self.root = vbox(inner, margins=theme.px(18), spacing=theme.px(8))
        self.scroll.setWidget(inner)
        outer.addWidget(self.scroll)
        self._summaries: List[DriveSummary] = []
        self._pending_diag: str = ""          # bibliothèque à diagnostiquer dès qu'elle est ouverte
        self.root.setSpacing(theme.px(10))
        # 1.5.0-rc.4 (C305) : titre et recherche dans un même bloc (haut de page collé en Liquid, `sticky_top`)
        self.top = QWidget()
        top_lay = vbox(self.top, spacing=theme.px(10))
        top_lay.addWidget(label(t("home.title"), "title"))     # 1.4.2 (A2-17) : « Accueil »
        self.root.addWidget(self.top)

        row = hbox(spacing=theme.px(8))
        self.omnibar = line_edit(t("home.omnibar"), "search", big=True)
        self.omnibar.returnPressed.connect(self._go)
        self.omnibar.textChanged.connect(lambda _t: self._typed())
        row.addWidget(self.omnibar, 1)
        self.go_btn = button("", self._go, kind="primary", icon="go", tooltip=t("action.search"))
        self.go_btn.setMinimumHeight(self.omnibar.sizeHint().height())
        if theme.is_ios():                                  # 1.5.0-rc.5 (C314) : bouton rond, comme la maquette
            h = self.omnibar.sizeHint().height()
            self.go_btn.setFixedSize(h, h)
            self.go_btn.setObjectName("home_go")
            self.go_btn.setStyleSheet(f"QPushButton#home_go {{ border-radius: {h // 2}px; padding: 0; }}")
        row.addWidget(self.go_btn)
        top_lay.addLayout(row)

        head = hbox()
        head.addWidget(label(t("home.drives"), "h2"))
        head.addStretch(1)
        head.addWidget(button(t("action.refresh"), self.ctrl.refresh_drives, kind="flat", icon="refresh"))
        self.root.addSpacing(theme.px(8))
        self.root.addLayout(head)
        self.cards = QWidget()
        from PySide6.QtWidgets import QGridLayout

        self.cards_lay = QGridLayout(self.cards)
        self.cards_lay.setContentsMargins(0, 0, 0, 0)
        self.cards_lay.setSpacing(theme.px(8))
        self._cards_wide = True
        self._wide_need = theme.px(820)                 # largeur à partir de laquelle les boutons tiennent à droite
        self.root.addWidget(self.cards)

        # 1.5.0 (C275) : « Que voulez-vous faire ? » retiré (chaque action a déjà sa place : recherche, cartes,
        # « À régler », Bibliothèque) ; le Mode live prend sa place, en grand, à la couleur d'accent (pas en rouge)
        self.root.addSpacing(theme.px(8))
        self.live_card = _ActionTile("play", t("home.act_live"), t("home.live_card_sub"), icon_size=32)
        self.live_card.setProperty("kind", "live_tile")
        self.live_card.setObjectName("home_live")
        self.live_card.title_lbl.setProperty("role", "h2")
        self.live_card.setToolTip(t("home.act_live_tip"))
        self.live_card.clicked.connect(lambda _c=False: self.act_live())
        self.live_card.add_hover_play(t("home.live_play"))                  # 1.5.0-rc.5 (C315)
        # 1.5.0-rc.2 (C296) : « Transférer et synchroniser » à côté du Mode live, même taille et même style ;
        # 1.5.0-rc.7 (C340) : les trois toujours côte à côte (tuiles plus compactes si la fenêtre est étroite)
        self.transfer_card = _ActionTile("copy", t("home.act_transfer"), t("home.act_transfer_sub"), icon_size=32)
        self.transfer_card.setProperty("kind", "live_tile")
        self.transfer_card.setObjectName("home_transfer")
        self.transfer_card.title_lbl.setProperty("role", "h2")
        self.transfer_card.setToolTip(t("home.act_transfer_tip"))
        self.transfer_card.clicked.connect(lambda _c=False: self.act_transfer())
        self.big_tiles = ColumnsBox(spacing=8, one_row=True)     # 1.5.0-rc.7 (C340) : Mode live visible dès l'ouverture
        self.big_tiles.add(self.transfer_card)
        # 1.5.0-rc.7 (C331) : préparer les nouveaux sons (grilles et cues à la chaîne)
        self.prepare_card = _ActionTile("grid", t("prep.title"), t("prep.card_sub"), icon_size=32)
        self.prepare_card.setProperty("kind", "live_tile")
        self.prepare_card.setObjectName("home_prepare")
        self.prepare_card.title_lbl.setProperty("role", "h2")
        self.prepare_card.setToolTip(t("prep.sub"))
        self.prepare_card.clicked.connect(lambda _c=False: self.ctrl._emit("open_prepare"))
        self.big_tiles.add(self.prepare_card)
        self.big_tiles.add(self.live_card)
        self.root.addWidget(self.big_tiles)
        self._tiles_first = False
        self._tiles_timer = QTimer(self)
        self._tiles_timer.setSingleShot(True)
        self._tiles_timer.setInterval(0)
        self._tiles_timer.timeout.connect(self._keep_tiles_in_sight)
        self.cards.installEventFilter(self)
        self.scroll.viewport().installEventFilter(self)
        self.actions: dict = {"live": self.live_card, "transfer": self.transfer_card, "prepare": self.prepare_card}

        # 1.4.2 (C182, A06) : les tuiles Outils (doublons du volet) laissent la place aux compteurs du Diagnostic
        self.root.addSpacing(theme.px(8))
        self.todo_title = label(t("home.todo"), "h2")
        foot = hbox()                                      # 1.5.0-rc.7 (C340) : version sur cette ligne, plus en bas
        foot.addWidget(self.todo_title)
        foot.addStretch(1)
        self.root.addLayout(foot)
        self.todo_row = ColumnsBox(spacing=8)              # 1.4.2 (A2-17) : 2 colonnes si la place manque
        self.todo: dict = {}
        for key, icon in TODO_TILES:
            b = button("", lambda k=key: self._open_todo(k), icon=icon)
            b.setIcon(qicon(icon, 16, theme.ACCENT))
            b.setProperty("kind", "chip")                       # 1.5.0-rc.5 (C314) : puce en Liquid (maquette)
            self.todo_row.add(b)
            self.todo[key] = b
        self.root.addWidget(self.todo_row)
        self.todo_hint = help_text(label(t("home.todo_none"), "dim", wrap=True))     # 1.5.0-rc.7 (C353)
        self.root.addWidget(self.todo_hint)
        self._todo_refresh()
        controller.on("diag_counts", self._todo_refresh)
        self.root.addStretch(1)
        # 1.3.2 (C73) : version de DJSync, discrète ; cliquable vers Paramètres ▸ DJSync
        self.version_btn = button("", self._open_about, kind="flat", tooltip=t("home.version_tip"))
        self.version_btn.setObjectName("home_version")
        foot.addWidget(self.version_btn)
        self._show_version()
        controller.on("app_update_state", self._show_version)

        controller.on("drives", self.refresh)
        controller.on("drive", self.refresh)
        controller.on("library", self.refresh)

    def sticky_top(self) -> Any:
        """1.5.0-rc.4 (C305) : en Liquid, titre et recherche restent en haut (barre en verre), l'Accueil défile
        dessous."""
        m = self.root.contentsMargins()
        return self.top, self.scroll, [], (m.left(), m.top(), m.right())

    def _show_version(self) -> None:
        from ... import full_version

        v = full_version()
        text = t("home.version", version=v) + (f"  ·  {t('home.version_test')}" if "-" in v else "")
        upd = getattr(self.ctrl, "available_update", None)
        if upd is not None:
            text += "  ·  " + t("home.version_new", version=upd.version)
        try:
            self.version_btn.setText(text)
        except RuntimeError:                       # vue reconstruite
            pass

    def _open_about(self) -> None:
        self.ctrl._emit("navigate", "settings")
        app = self.window()
        view = getattr(app, "views", {}).get("settings")
        if view is not None and hasattr(view, "show_section"):
            view.show_section("djsync")

    # ------------------------------------------------------------------ omnibar
    def focus_omnibar(self) -> None:
        self.omnibar.setFocus()
        self.omnibar.selectAll()

    def _typed(self) -> None:
        url = self.ctrl.is_url(self.omnibar.text())
        self.go_btn.setIcon(qicon("import" if url else "go", 16, theme.ON_ACCENT))
        self.go_btn.setToolTip(t("import.read_link") if url else t("action.search"))

    def _go(self) -> None:
        text = self.omnibar.text().strip()
        if not text:
            return
        app = self.window()
        if self.ctrl.is_url(text):
            app.show_view("import")
            app.views["import"].open_url(text)
        else:
            app.show_view("search")
            app.views["search"].search_for(text)

    def open_space(self) -> None:
        app = self.window()
        app.show_view("settings")
        app.views["settings"].show_space()

    def open_settings(self, section: str) -> None:
        app = self.window()
        app.show_view("settings")
        app.views["settings"].show_section(section, highlight=True)           # 1.4.4 (C220)

    # ------------------------------------------------------------------- clés
    def on_show(self) -> None:
        self.refresh()
        self._todo_refresh()
        try:
            counted = "missing" in self.ctrl.diag_counts
        except Exception:  # noqa: BLE001
            log.debug("Handled error in on_show", exc_info=True)  # 1.4.3 (A3-4)
            counted = True
        # 1.4.2 (B103) : seulement avec « Analyser à l'ouverture » ; sinon les derniers chiffres retenus
        if self.ctrl.has_library and not counted and self.ctrl.diag_auto():
            self.ctrl.diag_quick_counts()           # C182 : compte rapide (sans lire les sons)

    # ------------------------------------------------- 1.4.2 (C182) : « À régler »
    def _todo_refresh(self) -> None:
        try:
            counts = dict(self.ctrl.diag_counts)
        except Exception:  # noqa: BLE001
            log.debug("Handled error in _todo_refresh", exc_info=True)  # 1.4.3 (A3-4)
            counts = {}
        has = bool(self.ctrl.has_library)
        try:
            self.todo_title.setVisible(has)
            self.todo_row.setVisible(has)
            self.todo_hint.setVisible(not has)
        except RuntimeError:                       # vue reconstruite
            return
        for key, b in self.todo.items():
            n = counts.get(key)
            # 1.5.0-rc.7 (C341) : le nom seul tant que rien n'est compté (« pas vérifié » dans la bulle)
            b.setText(t(f"diagtab.{key}") + ("  ·  " + t("home.todo_count", n=n) if n is not None else ""))
            b.setToolTip(t("home.todo_tip") if n is not None else t("home.todo_unknown_tip"))
            b.setProperty("todo", bool(n))

    def _open_todo(self, key: str) -> None:
        if not self.ctrl.has_library:
            self.ctrl.message("error", t("msg.no_drive"))
            return
        self.window().open_diagnostic(key)

    def refresh(self) -> None:
        self.ctrl.drive_summaries(self._show)
        self._todo_refresh()
        if self._pending_diag and self.ctrl.has_library and self.ctrl.drive is not None \
                and str(self.ctrl.drive.db_path) == self._pending_diag:
            self._pending_diag = ""
            self._open_diagnostic()

    def _show(self, summaries: List[DriveSummary]) -> None:
        if not self.winfo_exists():
            return
        self._summaries = summaries
        while self.cards_lay.count():
            item = self.cards_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._cards_wide = self._wide()
        unprepared = list(getattr(self.ctrl, "unprepared", []) or [])
        if not summaries and not unprepared:
            box = panel()
            lay = hbox(box, margins=theme.px(14), spacing=theme.px(12))
            lay.addWidget(icon_label("usb", 28, theme.FAINT))
            text = vbox(spacing=theme.px(2))
            text.addWidget(label(t("home.no_drive_title"), "h2"))
            text.addWidget(help_text(label(t("home.no_drive_sub"), "dim", wrap=True)))
            # 1.4.2 (A2-10) : depuis C24 une clé vierge suffit ; lien vers les Premiers pas de l'aide
            start = button(t("start.tab"), lambda: self.window().open_help(start=True), kind="flat", icon="go")
            text.addWidget(start, 0, Qt.AlignLeft)
            lay.addLayout(text, 1)
            self._place_cards([box])
            return
        # T02 : les clés sans bibliothèque viennent après les bibliothèques utilisables
        self._place_cards([self._card(s) for s in summaries] + [self._unprepared_card(u) for u in unprepared])

    def _wide(self) -> bool:
        """1.5.0-rc.7 (C341) : boutons à droite de la carte quand la largeur le permet, sinon dessous."""
        return self.scroll.viewport().width() >= self._wide_need

    def _place_cards(self, boxes: List[QWidget]) -> None:
        """1.5.0-rc.7 (C341) : les bibliothèques l'une au-dessus de l'autre, sur toute la largeur."""
        wide = self._cards_wide
        for i, box in enumerate(boxes):
            self.cards_lay.addWidget(box, i, 0)
        need = max((b.minimumSizeHint().width() for b in boxes), default=0) + 2 * theme.px(18)
        if wide and need > self.scroll.viewport().width() and self._summaries:
            # noms, alertes ou boutons plus longs que prévu (langue, zoom, style) : boutons sous la carte
            self._wide_need = need
            self._show(self._summaries)

    def _rearrange_cards(self) -> None:
        if self._summaries and self._wide() != self._cards_wide:
            self._show(self._summaries)

    def _unprepared_card(self, u: Any) -> QWidget:
        """1.2.4 (T02) : clé branchée sans bibliothèque, avec ce qu'il faut faire."""
        from ...db.usb import filesystem_compat

        box = panel()
        lay = hbox(box, margins=theme.px(14), spacing=theme.px(14))
        lay.addWidget(icon_label("usb", 28, theme.FAINT), 0, Qt.AlignTop)
        mid = vbox(spacing=theme.px(6))
        top = hbox(spacing=theme.px(8))
        top.addWidget(label(u.drive.label or str(u.drive.root), "h2"))
        top.addWidget(chip(t("recover.chip" if u.kind == "damaged" else "home.unprepared_chip"), "chip_warn"))
        compat = filesystem_compat(u.filesystem)
        if u.filesystem:
            fs = chip(u.filesystem if compat == "ok" else f"{u.filesystem} ⚠", "chip" if compat == "ok" else "chip_warn")
            tips = {"ok": "home.fs_ok", "recent_only": "home.fs_recent_only", "unsupported": "home.fs_unsupported"}
            fs.setToolTip(t(tips.get(compat, "home.fs_ok"), fs=u.filesystem))
            top.addWidget(fs)
        top.addStretch(1)
        mid.addLayout(top)
        key = {"legacy": "home.unprepared_legacy", "damaged": "home.unprepared_damaged"}.get(
            u.kind, "home.unprepared_blank")
        mid.addWidget(help_text(label(t(key), "dim", wrap=True)))
        if u.kind == "damaged":                                # 1.4.3 (A6-1) : base perdue pendant un remplacement
            actions = hbox()
            back = button(t("recover.restore_btn"), lambda _c=False, d=u: self.ctrl.restore_damaged_drive(d.drive.root),
                          kind="primary", icon="back")
            back.setToolTip(t("recover.restore_tip"))
            back.setObjectName("restore_damaged")
            actions.addWidget(back)
            folder = button(t("recover.open_btn"), lambda _c=False, d=u: self.ctrl.open_backups_folder(d.drive.root),
                            icon="folder")
            actions.addWidget(folder)
            actions.addStretch(1)
            mid.addLayout(actions)
        if u.kind == "legacy":                                 # 1.4.2 (C24) : quoi faire, en clair
            mid.addWidget(label(t("home.unprepared_legacy_todo"), wrap=True))
        if compat == "unsupported":
            mid.addWidget(secondary(label(t("home.unprepared_fs", fs=u.filesystem), "dim", wrap=True)))   # C353
        elif u.kind == "blank":                                # 1.4.2 (C24) : « Préparer cette clé »
            actions = hbox()
            prep = button(t("prepare.button"), lambda _c=False, d=u: self.prepare_drive(d), kind="primary", icon="usb")
            prep.setToolTip(t("prepare.button_tip"))
            prep.setObjectName("prepare_drive")
            actions.addWidget(prep)
            actions.addStretch(1)
            mid.addLayout(actions)
        lay.addLayout(mid, 1)
        return box

    def eventFilter(self, obj: Any, e: Any) -> bool:  # noqa: N802 (API Qt)
        from PySide6.QtCore import QEvent

        if e.type() in (QEvent.Resize, QEvent.Show):
            try:
                self._tiles_timer.start()
            except RuntimeError:                       # interface en cours de reconstruction
                pass
        return super().eventFilter(obj, e)

    def _keep_tiles_in_sight(self) -> None:
        """1.5.0-rc.7 (C340) : Mode live visible dès l'ouverture, sans défiler : la rangée des trois tuiles reste sous les
        bibliothèques, et passe au-dessus si elle tombait plus bas que l'écran (fenêtre basse, 3 bibliothèques ou plus)."""
        if not self.isVisible():
            return
        self._rearrange_cards()
        room = self.scroll.viewport().height() - (getattr(self.window(), "_float_space", 0) or 0)
        # bas de la rangée si elle était sous les cartes : même calcul dans les deux positions (pas de va-et-vient)
        top = self.cards.y() - (self.big_tiles.height() + self.root.spacing() if self._tiles_first else 0)
        need = top + self.cards.height() + self.big_tiles.height() + 2 * self.root.spacing() + theme.px(8)
        first = need > room - (theme.px(24) if self._tiles_first else 0)
        if first == self._tiles_first:
            return
        self._tiles_first = first
        self.root.removeWidget(self.big_tiles)
        self.root.insertWidget(self.root.indexOf(self.top) + 1 if first else self.root.indexOf(self.cards) + 2, self.big_tiles)

    def act_live(self) -> None:
        """1.4.4 (C15) : mode live."""
        win = self.window()
        if hasattr(win, "open_live"):
            win.open_live()

    def act_transfer(self, summary: Any = None) -> None:
        """1.4.3 (C203) : « Transférer et synchroniser des playlists ». Depuis la carte d'une bibliothèque :
        ouverture sur « Synchroniser les deux » (sinon le sens unique habituel)."""
        win = self.window()
        if not hasattr(win, "open_transfer"):
            return
        key = None
        if summary is not None:
            key = "local" if summary.is_local else str(summary.drive.root)
        win.open_transfer((), key)

    def prepare_drive(self, u: Any) -> None:
        """1.4.2 (C24) : confirmation avec le nom et le lecteur, puis le gabarit de clé vide est posé."""
        from ..dialogs import ConfirmDialog

        drive = u.drive
        letter = getattr(drive, "letter", "")
        where = f"{letter}:" if letter else str(drive.root)
        name = drive.label or where
        ConfirmDialog(self, t("prepare.title"), t("prepare.confirm", name=name, where=where),
                      lambda: self.ctrl.prepare_blank_drive(drive.root), confirm_text=t("prepare.ok"),
                      detail=t("prepare.detail"))

    def _card(self, s: DriveSummary) -> QWidget:
        box = panel()
        box.setProperty("hoverlit", True)                       # 1.5.0-rc.5 (C314) : la carte s'éclaire au survol
        box.setAttribute(Qt.WA_Hover, True)
        lay = hbox(box, margins=theme.px(14), spacing=theme.px(14))
        icon = "computer" if s.is_local else "usb"
        if theme.is_ios():                                  # 1.5.0-rc.5 (C314) : grande vignette (maquette)
            lay.setContentsMargins(theme.px(14), theme.px(12), theme.px(16), theme.px(12))
            lay.addWidget(art_tile(icon, 64, theme.ACCENT if s.connected else theme.FAINT), 0, Qt.AlignVCenter)
        else:
            lay.addWidget(icon_label(icon, 28, theme.ACCENT if s.connected else theme.FAINT), 0, Qt.AlignTop)

        mid = vbox(spacing=theme.px(5))
        top = hbox(spacing=theme.px(10))
        # 1.5.0-rc.7 (C341) : carte lisible : nom en grand, une ligne d'infos en clair au lieu des pastilles grises
        name = label(s.drive.label or str(s.drive.root), "h2")
        name.setStyleSheet(f"font-size: {theme.font_pt(5):.1f}pt; background: transparent;")
        top.addWidget(name)
        kind = t("local.collection") if s.is_local else t("home.kind_usb")
        state = secondary(label(f"{kind}, {t('home.connected') if s.connected else t('home.detected')}", "dim"))   # C353
        state.setObjectName("home_state")
        state.setStyleSheet(f"font-size: {theme.font_pt(0.5):.1f}pt; background: transparent;")
        state_tip = []
        if s.connected and not s.is_local and s.has_pdb and s.pdb_state != "stale":
            state_tip.append(t("home.pdb_yes"))        # 1.4.4 (C232) : « export.pdb à jour » dans la bulle
        top.addWidget(state)
        if s.busy:
            busy = chip(t("local.rekordbox_open"), "chip_warn")
            busy.setToolTip(t("local.rekordbox_open_tip"))
            top.addWidget(busy)
        top.addStretch(1)
        mid.addLayout(top)
        bits = []
        if s.tracks >= 0:
            bits += [plural("lib.tracks_one", "lib.tracks_many", s.tracks),
                     plural("home.playlists_one", "home.playlists_many", s.playlists)]
        elif not s.connected:
            bits.append(t("home.open_to_see"))
        # 1.5.0-rc.7 (C353) : les compteurs sont des chiffres (cachés en minimaliste) ; l'alerte « à analyser » à part
        line = hbox(spacing=theme.px(10))
        if bits:
            info = metric(label("  ·  ".join(bits), "", wrap=True))
            info.setObjectName("home_info")
            info.setStyleSheet(f"font-size: {theme.font_pt(1.5):.1f}pt; background: transparent;")
            line.addWidget(info)
        if s.unanalysed > 0:
            warn = label(plural("home.unanalysed_one", "home.unanalysed_many", s.unanalysed), "", wrap=True)
            warn.setObjectName("home_unanalysed")
            warn.setStyleSheet(f"font-size: {theme.font_pt(1.5):.1f}pt; color: {theme.WARN}; font-weight: 600;"
                               " background: transparent;")
            line.addWidget(warn)
        if bits or s.unanalysed > 0:
            line.addStretch(1)
            mid.addLayout(line)
        chips = FlowLayout(spacing=theme.px(6))        # alertes seulement (export.pdb, système de fichiers)
        alerts = 0
        stale_detail = None                         # 1.3.0-rc.3 (C36) : export.pdb pas à jour sur cette clé
        if not s.is_local:
            pdb = None
            if not s.has_pdb:                       # 1.3.0 (T01) : anciennes platines sans playlists
                pdb = chip(t("home.pdb_short_no"), "chip_warn")
                pdb.setToolTip(t("home.pdb_no_tip"))
            elif s.connected and s.pdb_state == "stale":
                pdb = chip(t("home.pdb_stale"), "chip_warn")
                pdb.setToolTip(t("home.pdb_stale_tip", detail=s.pdb_problem or "?"))
                stale_detail = s.pdb_problem
            # 1.4.4 (C232) : export.pdb à jour -> plus de pastille (seulement dans la bulle de « Connectée »)
            if pdb is not None:
                pdb.setCursor(Qt.PointingHandCursor)          # 1.3.1 (C28) : ouvre la section des réglages
                pdb.mousePressEvent = lambda _e: self.open_settings("pdb")      # 1.3.1 (C90) ; 1.4.4 (C225) : carte visée
                chips.addWidget(pdb)
                alerts += 1
            if s.filesystem:
                from ...db.usb import filesystem_compat

                compat = filesystem_compat(s.filesystem)
                tips = {"ok": "home.fs_ok", "recent_only": "home.fs_recent_only", "unsupported": "home.fs_unsupported"}
                tip = t(tips.get(compat, "home.fs_ok"), fs=s.filesystem)
                if compat == "ok":                  # rien à signaler : dans la bulle de l'état
                    state_tip.append(tip)
                else:
                    fs = chip(f"{s.filesystem} ⚠", "chip_warn")
                    fs.setToolTip(tip)
                    chips.addWidget(fs)
                    alerts += 1
        state.setToolTip("\n".join(state_tip))
        if alerts:
            mid.addLayout(chips)
        if stale_detail is not None:
            detail = label(t("home.pdb_detail", detail=stale_detail or "?"), "dim")
            detail.setWordWrap(True)
            mid.addWidget(detail)
        wide = self._cards_wide
        actions: Any = hbox(spacing=theme.px(8)) if wide else FlowLayout(spacing=theme.px(6))
        if s.connected:
            actions.addWidget(button(t("action.connect"), lambda: self.ctrl._emit("navigate", "library"),
                                     kind="primary", icon="library"))
            if s.unanalysed > 0:
                actions.addWidget(button(t("action.analyse"), lambda: self.ctrl._emit("show_unanalysed"), icon="wave"))
            if not s.is_local:                                   # 1.4.2 (C67) : « Prêt pour le set ? »
                ready = button(t("set.button"), self.set_check, icon="check")
                ready.setToolTip(t("set.button_tip"))
                actions.addWidget(ready)
            if stale_detail is not None:
                upd = button(t("home.pdb_update"), icon="refresh")
                upd.setToolTip(t("home.pdb_update_tip"))
                upd.clicked.connect(lambda _c=False, b=upd: self._update_pdb(b))
                actions.addWidget(upd)
            if not s.is_local:                                   # 1.5.0-rc.7 (C341) : geste final, écrit en clair
                out = button(t("action.eject"), self.ctrl.eject, icon="eject")
                out.setObjectName("home_eject")
                out.setToolTip(t("eject.hint"))
                actions.addWidget(out)
        elif self.ctrl.is_ejecting(s.drive):                     # 1.5.1 (B167) : pas de « Ouvrir » avant la fin
            wait = button(t("eject.busy"), icon="eject")
            wait.setObjectName("home_ejecting")
            wait.setEnabled(False)
            actions.addWidget(wait)
        else:
            actions.addWidget(button(t("action.connect"), lambda d=s.drive: self.ctrl.connect(d), kind="primary",
                                     icon=icon))
        # 1.4.3-rc.2 (C217) : plus de bouton « Transférer et synchroniser » sur les cartes (aussi dans la
        # Bibliothèque : menu ☰ et clic droit sur une playlist). 1.5.0 (C275) : plus de bouton « Diagnostic »
        # (doublon de l'entrée du volet et de « À régler »)
        lay.addLayout(mid, 1)
        if wide:
            lay.addLayout(actions)

        if s.total:                                          # 1.5.0-rc.7 (C340) : espace en une ligne, en bas de la carte
            side = hbox(spacing=theme.px(10))
            used = 1 - s.free / s.total
            bar = QProgressBar()
            bar.setTextVisible(False)
            bar.setRange(0, 1000)
            bar.setValue(int(used * 1000))
            bar.setMinimumWidth(theme.px(60))
            bar.setMaximumWidth(theme.px(180))
            secondary(bar)                                       # 1.5.0-rc.7 (C353) : barre d'espace : détail
            free = metric(label(t("nav.free_space", free=human_size(s.free), total=human_size(s.total))))
            free.setStyleSheet(f"font-size: {theme.font_pt(0.5):.1f}pt; background: transparent;")
            if s.connected:                                   # 1.3.1 (C27) : détail de l'espace
                for w in (free, bar):
                    w.setCursor(Qt.PointingHandCursor)
                    w.setToolTip(t("home.space_tip"))
                    w.mousePressEvent = lambda _e: self.open_space()
            side.addWidget(bar, 1)
            side.addWidget(free)
            side.addStretch(1)
            mid.addLayout(side)
        if not wide:
            mid.addLayout(actions)
        box.setToolTip(str(s.drive.db_dir) if s.is_local else str(s.drive.root))
        return box

    def _update_pdb(self, btn: Any) -> None:
        """1.3.0-rc.3 (C36) : « Mettre à jour export.pdb » depuis la carte de la clé."""
        btn.setEnabled(False)
        btn.setText(t("home.pdb_updating"))

        def restore(_x: Any = None) -> None:
            try:
                btn.setEnabled(True)
                btn.setText(t("home.pdb_update"))
            except RuntimeError:                    # carte déjà redessinée
                pass

        self.ctrl.pdb_sync_now(ok=restore, failed=restore)

    # ------------------------------------------------- 1.4.2 (C178) : actions principales
    def act_download(self) -> None:
        win = self.window()
        if hasattr(win, "show_view"):
            win.show_view("search")

    def act_prepare(self) -> None:
        """« Préparer une clé » : une clé vierge branchée est préparée (C24, avec confirmation) ; sinon la clé
        ouverte est vérifiée (« Prêt pour le set ? ») ; sans clé, Paramètres ▸ Bibliothèques."""
        blank = [u for u in (getattr(self.ctrl, "unprepared", []) or []) if u.kind == "blank"]
        if blank:                                              # 1.4.2 (C24) : une clé vierge est branchée
            from ...db.usb import filesystem_compat

            ready = [u for u in blank if filesystem_compat(u.filesystem) != "unsupported"]
            if len(ready) == 1:
                self.prepare_drive(ready[0])
            else:                                              # plusieurs, ou à reformater : voir les cartes
                self.ctrl.message("info", t("prepare.see_cards" if ready else "prepare.reformat_first"))
            return
        lib = self.ctrl.library
        if lib is not None and not getattr(self.ctrl, "is_local", False):
            self.set_check()
            return
        self.ctrl.message("info", t("home.prepare_no_drive"))
        self.open_settings("libraries")

    # ------------------------------------------------------------------- outils
    def set_check(self) -> None:
        from ..set_check_dialog import open_set_check

        open_set_check(self, self.ctrl)

    def diagnose(self, drive: Any, connected: bool) -> None:
        """Bouton « Diagnostic » d'une carte : ouvre d'abord cette bibliothèque si besoin."""
        if connected and self.ctrl.has_library:
            self._open_diagnostic()
            return
        self._pending_diag = str(drive.db_path)
        self.ctrl.connect(drive)

    def _open_diagnostic(self) -> None:
        self.window().open_diagnostic()                 # 1.3.2-rc.3 (C127) : rouvre sur le dernier onglet

    def _analysis(self) -> None:
        self.ctrl._emit("show_unanalysed")

    def _uniformize(self) -> None:
        """1.3.0 (C25) : Uniformiser depuis l'Accueil, portée au choix."""
        if not self.ctrl.has_library:
            self.ctrl.message("error", t("msg.no_drive"))
            return
        from ..uniformize_page import ScopeDialog

        ScopeDialog(self, self.ctrl)

    def _duplicates(self) -> None:
        if not self.ctrl.has_library:
            self.ctrl.message("error", t("msg.no_drive"))
            return
        self.window().open_diagnostic("dup")


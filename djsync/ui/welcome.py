"""Premier lancement (1.3.2, C54 ; pas après une mise à jour).

1.5.0 (C272) : en PLEINE PAGE (par-dessus toute la fenêtre, pas une fenêtre à part), une seule chose montrée à
la fois, aperçu en direct (chaque choix est appliqué tout de suite et la page se redessine dans ses couleurs).
1.5.0-rc.2 (C290, C294) : 1) Langue. 2) Parcours : « Rapide » (Apparence) ou « Personnaliser » (Apparence,
qualité de téléchargement, forme d'onde ; 1.5.0-rc.3, C303 : la page Taille est retirée, le zoom reste dans les
Paramètres et Ctrl + molette). « Apparence » : le style (miniatures des vrais écrans, C288), les thèmes
prédéfinis, puis la personnalisation (couleur, fond, luminosité). 3) « Presque prêt » : raccourci, bulles d'aide,
mode léger, visite guidée (case) et « Commencer ». Chaque choix ne change que son propre réglage.
Navigation : « Étape 3 sur 7 · encore 4 » (recalculé selon le parcours), Retour, « Passer cette page » (valeur
par défaut de la page, puis la suivante), « Tout passer » (valeurs par défaut pour toutes les pages restantes,
pas de visite guidée : arrivée directe sur l'Accueil). Tout reste modifiable dans les Paramètres ; « revoir
l'accueil » (Paramètres ▸ Aide) relance le parcours. Anciens noms de pages (style, color, background, shortcut,
help, light) : `go()` mène à la page qui les contient.

Noms gardés pour la compatibilité (tests, appels) : `lang_buttons`, `theme_tiles`, `yt_buttons`, `more_toggle`,
`more_box`, `yt_warn`, `mp3_warn`, `shortcut`, `tour_box`, `star_btn`, `skip_btn` (« Tout passer »),
`start_btn` / `validate_btn` (« Commencer »), `_step` (numéro de la page affichée), `_pick`, `_choose`,
`_to_quality`, `_pick_yt`, `_pick_theme`, `_skip`, `_finish`, `close`, `winfo_exists`.
"""
from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import QEvent, QLocale, QObject, QSize, Qt, QTimer
from PySide6.QtWidgets import QFrame, QScrollArea, QToolButton, QWidget

from ..i18n import get_language, set_language, t
from . import theme
from .widgets import ShrinkCombo, WrapCheckBox, button, hbox, icon_label, label, vbox

log = logging.getLogger(__name__)

MP3_KEYS = ("mp3_320", "mp3_256", "mp3_192", "mp3_128")
QUALITY_OF = {"m4a": "original", "best": "yt_best", **{k: k for k in MP3_KEYS}}   # tuile → réglage

REPO = "https://github.com/Pikkol0/djsync"

# 1.5.0-rc.2 (C290, C294) : Style, Couleur et Fond réunis en « Apparence » ; Raccourci, Aide, Mode léger et
# « C'est prêt » réunis en une page finale (« Presque prêt »)
# 1.5.0-rc.5 (C317) : le style a sa page (quatre grandes miniatures en 2 × 2, page sans défilement), les couleurs la
# suivante (thèmes prêts, couleur d'accent, fond et luminosité, avec le sélecteur des Paramètres, B151)
QUICK = ("appearance", "colors")
CUSTOM = ("appearance", "colors", "quality", "waveform")      # 1.5.0-rc.3 (C303) : plus de page Taille (zoom)
ALIASES = {"style": "appearance", "color": "colors", "background": "colors",
           "shortcut": "ready", "help": "ready", "light": "ready"}


def system_language() -> str:
    try:
        return "fr" if QLocale.system().name().lower().startswith("fr") else "en"
    except Exception:  # noqa: BLE001
        log.debug("Handled error in system_language", exc_info=True)  # 1.4.3 (A3-4)
        return "en"


def _set_scroll(area: Any, value: int) -> None:
    try:
        area.verticalScrollBar().setValue(value)
    except RuntimeError:
        pass


class _Follow(QObject):
    """Garde la page à la taille de la fenêtre."""

    def __init__(self, page: "WelcomeDialog") -> None:
        super().__init__(page)
        self.page = page

    def eventFilter(self, _obj: Any, e: Any) -> bool:  # noqa: N802 (API Qt)
        if e.type() == QEvent.Resize:
            self.page.fit_window()
        return False


class WelcomeDialog(QFrame):
    """Premier lancement en pleine page (C272)."""

    def __init__(self, parent: Any, controller: Any, step: int = 1) -> None:
        win = parent.window() if parent is not None else None
        super().__init__(win)
        self.setObjectName("welcomePage")
        self.setAutoFillBackground(True)
        self.ctrl = controller
        self._win = win
        self._closed = False
        self._path = "quick"
        self._yt: Optional[str] = None
        self._shortcut_pref: Optional[bool] = None
        self._tour_pref: Optional[bool] = None
        self._key = "lang"
        pre = get_language() if self.ctrl.settings.language != "en" else system_language()
        self._lang = pre
        if pre != self.ctrl.settings.language:           # 1.4.2 (A2-11) : langue du système appliquée d'office
            self._apply_language(pre, rebuild=False)
        if win is not None:
            win._welcome_page = self                     # type: ignore[attr-defined]
            self._follow = _Follow(self)
            win.installEventFilter(self._follow)
        self.outer = vbox(self, margins=0, spacing=0)
        self._build()
        self.fit_window()
        self.show()
        self.raise_()
        self.setFocus()

    # ------------------------------------------------------------------ parcours
    def keys(self) -> List[str]:
        return ["lang", "path"] + list(CUSTOM if self._path == "custom" else QUICK) + ["ready"]

    @property
    def _step(self) -> int:
        return self.keys().index(self._key) + 1 if self._key in self.keys() else 1

    @_step.setter
    def _step(self, value: int) -> None:
        keys = self.keys()
        self._key = keys[max(0, min(len(keys) - 1, int(value) - 1))]

    def current_key(self) -> str:
        return self._key

    def progress_text(self) -> str:
        n, i = len(self.keys()), self._step
        return t("welcome.progress", i=i, n=n, left=n - i)

    def go(self, key: str) -> None:
        self._remember()
        key = ALIASES.get(key, key)
        self._key = key if key in self.keys() else self.keys()[0]
        self._scroll_to = 0
        self._build()

    def next_page(self) -> None:
        keys = self.keys()
        i = keys.index(self._key)
        if i + 1 < len(keys):
            self.go(keys[i + 1])
        else:
            self._finish()

    def back(self) -> None:
        keys = self.keys()
        i = keys.index(self._key)
        if i > 0:
            self.go(keys[i - 1])

    def skip_page(self) -> None:
        """« Passer cette page » : la valeur par défaut de la page, puis la suivante."""
        self._reset(self._key)
        self.next_page()

    def _skip(self) -> None:
        """« Tout passer » : valeurs par défaut pour cette page et les suivantes, pas de visite guidée,
        arrivée directe sur l'Accueil."""
        keys = self.keys()
        for key in keys[keys.index(self._key):]:
            self._reset(key, restyle=False)
        self._yt = None
        self._tour_pref = False
        tour_box = getattr(self, "tour_box", None)
        if tour_box is not None:
            try:
                tour_box.setChecked(False)
            except RuntimeError:
                pass
        self.ctrl._emit("restyle")
        self._finish(go_home=True)

    def _reset(self, key: str, restyle: bool = True) -> None:
        """Valeur par défaut d'une page (comme dans un réglage tout neuf)."""
        from ..settings import Settings

        fresh, s = Settings.fresh(), self.ctrl.settings          # 1.5.0-rc.4 (C306) : Liquid
        changed_look = False
        if key == "lang":
            code = system_language()
            if code != s.language:
                self._lang = code
                self._apply_language(code, rebuild=False)
        elif key == "path":
            self._path = "quick"
        elif key in ("appearance", "colors"):                # 1.5.0-rc.2 (C290) : style, couleur, fond, luminosité
            from .looks import reset

            changed_look = (s.ui_style, s.theme, s.background, s.brightness) != \
                (fresh.ui_style, fresh.theme, fresh.background, fresh.brightness)
            reset(s, fresh.ui_style)
        elif key == "quality":
            self._yt = None
            s.download_quality = fresh.download_quality or "original"
            s.youtube_best = False
        elif key == "waveform":
            s.waveform_style = fresh.waveform_style
            self.ctrl._emit("waveform_style")
        elif key == "ready":                                 # 1.5.0-rc.2 (C294) : raccourci, aide, mode léger, visite
            self._shortcut_pref = None                       # pas de raccourci sans l'avoir choisi
            self._set_tooltips(fresh.show_tooltips)
            self._set_light(fresh.light_mode)
            self._tour_pref = None
        s.save()
        if changed_look and restyle:
            self._restyle()

    # ------------------------------------------------------------------ fenêtre
    def fit_window(self) -> None:
        if self._win is not None:
            try:
                self.setGeometry(self._win.rect())
                self.raise_()
            except RuntimeError:
                pass

    def winfo_exists(self) -> bool:
        from shiboken6 import isValid

        return not self._closed and isValid(self)

    def close(self) -> bool:                      # noqa: D401
        if self._closed:
            return True
        self._closed = True
        if self._win is not None:
            try:
                self._win.removeEventFilter(self._follow)
                if getattr(self._win, "_welcome_page", None) is self:
                    self._win._welcome_page = None
            except RuntimeError:
                pass
        self.hide()
        self.deleteLater()
        return True

    def keyPressEvent(self, e: Any) -> None:      # noqa: N802
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.next_page()
            return
        if e.key() == Qt.Key_Escape and self._step > 1:
            self.back()
            return
        super().keyPressEvent(e)

    # ------------------------------------------------------------------ construction
    def _clear(self) -> None:
        def drop(lay: Any) -> None:
            while lay.count():
                item = lay.takeAt(0)
                if item.widget() is not None:
                    w = item.widget()
                    w.hide()
                    w.setParent(None)
                    w.deleteLater()
                elif item.layout() is not None:
                    drop(item.layout())

        drop(self.outer)
        for name in ("lang_buttons", "theme_tiles", "style_tiles", "style_lines", "yt_buttons", "color_buttons",
                     "wave_buttons",
                     "light_buttons"):
            setattr(self, name, {})
        for name in ("more_toggle", "more_box", "yt_warn", "mp3_warn", "shortcut", "tour_box",
                     "tooltips_box", "light_menu", "wave_menu", "bg_menu", "brightness_menu", "start_btn",
                     "validate_btn", "star_btn", "quality_table", "scroll", "more_colors", "colors_box",
                     "accent_picker", "bg_picker", "style_grid"):
            setattr(self, name, None)

    def _build(self) -> None:
        self._clear()
        self.setStyleSheet(f"QFrame#welcomePage {{ background: {theme.BG}; }}")
        # en-tête : logo, nom, indicateur de progression
        top = QWidget()
        head = hbox(top, spacing=theme.px(10))
        head.setContentsMargins(theme.px(24), theme.px(16), theme.px(24), theme.px(8))
        from PySide6.QtWidgets import QLabel

        from .logo import logo_pixmap

        logo = QLabel()
        logo.setPixmap(logo_pixmap(theme.px(28), theme.ACCENT))
        head.addWidget(logo)
        head.addWidget(label("DJSync", "h2"))
        head.addStretch(1)
        self.progress_lbl = label(self.progress_text(), "dim")
        head.addWidget(self.progress_lbl)
        self.outer.addWidget(top)
        # dots : une pastille par page
        dots = QWidget()
        dl = hbox(dots, spacing=theme.px(4))
        dl.setContentsMargins(theme.px(24), 0, theme.px(24), 0)
        for i, _k in enumerate(self.keys(), start=1):
            d = QFrame()
            d.setFixedHeight(theme.px(4))
            on = i <= self._step
            d.setStyleSheet(f"background: {theme.ACCENT if on else theme.BORDER}; border-radius: {theme.px(2)}px;")
            dl.addWidget(d, 1)
        self.outer.addWidget(dots)
        # corps : colonne centrée, défilante si la fenêtre est basse
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        self.scroll = scroll
        holder = QWidget()
        hl = hbox(holder, margins=theme.px(24))
        # 1.5.0-rc.5 (C317) : la page s'agrandit avec la fenêtre : marges proportionnelles, plus de largeur fixe
        side = max(theme.px(24), int(self._win_width() * 0.05))
        hl.setContentsMargins(side, theme.px(12), side, theme.px(12))
        col = QWidget()
        # 1.5.0-rc.2 : pages sans défilement ; 1.5.0-rc.4 (B146) : un peu plus serré en Liquid (police de Windows 11)
        self.body = vbox(col, spacing=theme.px(6 if theme.is_ios() else 8))
        hl.addWidget(col, 1)
        scroll.setWidget(holder)
        self.outer.addWidget(scroll, 1)
        self._fills = False                              # C317 : la page remplit la hauteur (grandes miniatures)
        getattr(self, f"_page_{self._key}")()
        if not self._fills:
            self.body.addStretch(1)
        # pied : Retour, Passer cette page, Tout passer … Suivant / Commencer
        foot_w = QFrame()
        foot_w.setObjectName("welcomeFoot")
        foot_w.setStyleSheet(f"QFrame#welcomeFoot {{ background: {theme.SURFACE}; border: 0; "
                             f"border-top: 1px solid {theme.BORDER}; }}")
        foot = hbox(foot_w, spacing=theme.px(8))
        foot.setContentsMargins(theme.px(24), theme.px(12), theme.px(24), theme.px(12))
        self.back_btn = button(t("welcome.back"), self.back, icon="back")
        self.back_btn.setEnabled(self._step > 1)
        foot.addWidget(self.back_btn)
        foot.addStretch(1)
        last = self._key == "ready"
        self.skip_page_btn = button(t("welcome.skip_page"), self.skip_page, kind="flat")
        self.skip_page_btn.setToolTip(t("welcome.skip_page_tip"))
        foot.addWidget(self.skip_page_btn)
        self.skip_page_btn.setVisible(not last)          # B152 : après addWidget (sinon fenêtre éclair)
        self.skip_btn = button(t("welcome.skip_all"), self._skip, icon="next")
        self.skip_btn.setToolTip(t("welcome.skip_all_tip"))
        foot.addWidget(self.skip_btn)
        self.skip_btn.setVisible(not last)          # B152 : après addWidget (sinon fenêtre éclair)
        if last:
            self.next_btn = button(t("welcome.start"), self._finish, kind="primary", icon="go")
            self.start_btn = self.validate_btn = self.next_btn
        else:
            self.next_btn = button(t("welcome.next"), self.next_page, kind="primary", icon="go")
        self.next_btn.setDefault(True)
        foot.addWidget(self.next_btn)
        if self._key in ("appearance", "colors"):            # 1.5.0-rc.5 (C317) : un peu plus grands, sans gêner
            for b in (self.back_btn, self.skip_page_btn, self.skip_btn, self.next_btn):   # les pages longues
                b.setMinimumHeight(theme.px(36))
        self.outer.addWidget(foot_w)
        back_to = getattr(self, "_scroll_to", 0)             # 1.5.0-rc.2 (C290) : la page longue reste où elle était
        if back_to:
            QTimer.singleShot(0, lambda v=back_to, sc=scroll: _set_scroll(sc, v))

    def _win_width(self) -> int:
        try:
            return (self._win.width() if self._win is not None else self.width()) or 1280
        except RuntimeError:
            return 1280

    def _title(self, key: str, sub: str = "") -> None:
        title = label(t(key), "title", wrap=True)
        # 1.5.0-rc.4 (B146) : pas de très grand titre d'iPad ici ; 1.5.0-rc.5 (C317) : plus grand sur les pages
        # Style et Couleurs (les autres gardent leur taille : elles tiennent sans défiler en 1280 × 690)
        big = self._key in ("appearance", "colors")
        if big or theme.is_ios():
            title.setStyleSheet(f"font-size: {theme.font_pt(11 if big else 9):.1f}pt; font-weight: {800 if big else 700};")
        self.body.addWidget(title)
        if sub:
            lead = label(t(sub), "dim", wrap=True)
            if big:
                lead.setStyleSheet(f"font-size: {theme.font_pt(1.5):.1f}pt;")
            self.body.addWidget(lead)

    def _choice(self, text: str, on: bool, fn: Callable[[], None], height: int = 0) -> Any:
        b = button(text, fn, kind="primary" if on else "tile")
        b.setCheckable(True)
        b.setChecked(on)
        if height:
            b.setMinimumHeight(theme.px(height))
        return b

    # ------------------------------------------------------------------ pages
    def _page_lang(self) -> None:
        self._title("welcome.lang_title")
        self.body.addWidget(label(t("welcome.lead"), "h2", wrap=True))
        for icon, key in (("search", "welcome.point_find"), ("wave", "welcome.point_analyse"),
                          ("usb", "welcome.point_free")):
            line = hbox(spacing=theme.px(10))
            line.addWidget(icon_label(icon, 18, theme.ACCENT), 0, Qt.AlignTop)
            line.addWidget(label(t(key), wrap=True), 1)
            self.body.addLayout(line)
        self.body.addSpacing(theme.px(8))
        row = hbox(spacing=theme.px(8))
        row.addWidget(label(t("welcome.lang_label"), "dim"))
        for code, name in (("en", "English"), ("fr", "Français")):
            b = self._choice(name, code == self._lang, lambda c=code: self._pick(c))
            row.addWidget(b)
            self.lang_buttons[code] = b
        row.addStretch(1)
        self.body.addLayout(row)
        star = button("⭐  " + t("welcome.star"), lambda: self.ctrl._emit("open_url", REPO), kind="flat",
                      tooltip=t("welcome.star_why"))
        self.star_btn = star
        # 1.5.0-rc.6 (B155) : l'étoile (emoji) était mal mesurée par Qt : texte coupé (« GitHut ») ; marge ajoutée
        star.setMinimumWidth(star.fontMetrics().horizontalAdvance(star.text()) + theme.px(40))
        self.body.addWidget(star, 0, Qt.AlignLeft)

    def _page_path(self) -> None:
        self._title("welcome.path_title", "welcome.path_sub")
        self.path_buttons = {}
        for key in ("quick", "custom"):
            b = self._choice(f"{t('welcome.path_' + key)}\n{t('welcome.path_' + key + '_sub')}", key == self._path,
                             lambda k=key: self._pick_path(k), height=72)
            self.body.addWidget(b)
            self.path_buttons[key] = b

    def _section(self, key: str) -> None:
        """Titre d'une partie de page (petites capitales)."""
        self.body.addSpacing(theme.px(6))
        self.body.addWidget(label(t(key).upper(), "section"))

    def _page_appearance(self) -> None:
        """1.5.0-rc.5 (C317) : le style seul, en quatre grandes miniatures 2 × 2 qui se partagent la page (chacune avec
        les couleurs de son style, C297), une ligne sous chaque nom ; la page ne défile pas, même en 1280 × 720."""
        from .looks import look_of
        from .settings_kit import StyleGrid

        self._title("welcome.style_title", "welcome.style_sub")
        s = self.ctrl.settings
        width = max(theme.px(260), int(self._win_width() * 0.32))      # miniature nette même en grand
        self.style_grid = StyleGrid(s.ui_style, self._pick_style, {k: look_of(s, k) for k in theme.STYLES},
                                    width=width, big=True)
        for tile in self.style_grid.tiles.values():
            tile.setIconSize(QSize(theme.px(200), theme.px(118)))       # taille souhaitée modeste : la place décide
        self.style_tiles = self.style_grid.tiles
        self.style_lines = {k: tile for k, tile in self.style_tiles.items()}
        self.body.addSpacing(theme.px(6))
        self.body.addWidget(self.style_grid, 1)
        self._fills = True

    def _page_colors(self) -> None:
        """1.5.0-rc.5 (C317, B151) : thèmes prêts, couleur d'accent et fond (le sélecteur des Paramètres : pastilles,
        « Toutes les couleurs », « Autre… »), luminosité ; couleurs retenues par style (ui/looks.py)."""
        from .palettes import THEMES
        from .settings_kit import Segmented, accent_picker, background_picker
        from .views.settings_view import theme_tiles
        from .widgets import FlowLayout

        self._title("welcome.colors_title", "welcome.colors_sub")
        s = self.ctrl.settings
        self._section("settings.themes")
        tiles = FlowLayout(spacing=theme.px(8))
        self.theme_tiles = theme_tiles(tiles, self._pick_theme, list(THEMES)[:6])
        self.body.addLayout(tiles)
        self._section("settings.theme")
        self.accent_picker = accent_picker(s.theme, self._pick_color, self, unfolded=False)   # accueil : replié (tient sans défiler)
        self.color_buttons = self.accent_picker.buttons
        self.more_colors = self.accent_picker.all_btn
        self.colors_box = self.accent_picker.drawer
        if getattr(self, "_colors_open", False):
            self.accent_picker.show_all(True)
        self.more_colors.toggled.connect(lambda on: setattr(self, "_colors_open", bool(on)))
        self.body.addWidget(self.accent_picker)
        self._section("settings.background")
        self._bg_labels = {k: t(f"settings.background_{k}") for k in theme.TINTS}
        self.bg_picker = background_picker(s.background, s.brightness, self._pick_tint_key, self, unfolded=False)
        self.body.addWidget(self.bg_picker)
        self._section("settings.brightness")
        self._bright_labels = {k: t(f"settings.brightness_{k}") for k in theme.BRIGHTNESSES}
        self.brightness_menu = Segmented()
        for k, text in self._bright_labels.items():
            self.brightness_menu.addItem(text, k)
        self.brightness_menu.setCurrentText(self._bright_labels.get(s.brightness, self._bright_labels["dark"]))
        self.brightness_menu.currentTextChanged.connect(self._pick_brightness)
        row = hbox()
        row.addWidget(self.brightness_menu)
        row.addStretch(1)
        self.body.addLayout(row)

    def _fold_colors(self, shown: bool) -> None:
        self._colors_open = bool(shown)
        try:
            if getattr(self, "accent_picker", None) is not None:
                self.accent_picker.show_all(bool(shown))
        except RuntimeError:
            pass

    def _page_quality(self) -> None:
        self._title("welcome.yt_title", "welcome.yt_sub")
        self._build_quality()

    def _page_waveform(self) -> None:
        """1.5.0-rc.2 (C293) : chaque type avec un même extrait dessiné dans ce type."""
        self._title("welcome.wave_title", "settings.waveform_style_hint")
        from PySide6.QtWidgets import QLabel

        from .previews import wave_preview

        self.wave_buttons = {}
        for key in ("blue", "rgb", "3band"):
            b = button("", lambda k=key: self._pick_wave(k), kind="tile")
            b.setCheckable(True)
            b.setChecked(key == self.ctrl.settings.waveform_style)
            b.setMinimumHeight(theme.px(64))
            lay = hbox(b, margins=theme.px(10), spacing=theme.px(12))
            name = label(t(f"settings.waveform_{key}"))
            name.setAttribute(Qt.WA_TransparentForMouseEvents)
            name.setMinimumWidth(theme.px(110))
            lay.addWidget(name)
            pic = QLabel()
            pic.setAttribute(Qt.WA_TransparentForMouseEvents)
            pic.setPixmap(wave_preview(key, theme.px(300), theme.px(40)))
            lay.addWidget(pic, 1)
            b.setAccessibleName(t(f"settings.waveform_{key}"))
            self.body.addWidget(b)
            self.wave_buttons[key] = b

    def _page_ready(self) -> None:
        """1.5.0-rc.2 (C294) : dernière page : raccourci, bulles d'aide, mode léger, visite guidée, Commencer."""
        self._title("welcome.ready_title", "welcome.ready_sub")
        from ..core import shortcut
        from ..core.machine import MODES, machine_info

        self._section("welcome.shortcut_title")
        self.shortcut = WrapCheckBox(t("welcome.shortcut"))        # A2-3 : texte à la ligne, plus coupé
        self.shortcut.setEnabled(shortcut.target() is not None)
        self.shortcut.setChecked(shortcut.target() is not None if self._shortcut_pref is None
                                 else self._shortcut_pref)
        self.shortcut.toggled.connect(lambda v: setattr(self, "_shortcut_pref", v))
        self.body.addWidget(self.shortcut)
        self._section("welcome.help_title")
        self.tooltips_box = WrapCheckBox(t("settings.show_tooltips"))
        self.tooltips_box.setChecked(bool(self.ctrl.settings.show_tooltips))
        self.tooltips_box.toggled.connect(self._set_tooltips)
        self.body.addWidget(self.tooltips_box)
        # 1.5.0-rc.7 (C352) : quantité de texte à l'écran, choisie dès le premier lancement
        from .settings_kit import Segmented

        self._density_labels = {k: t(f"settings.density_{k}") for k in ("all", "metrics", "help", "minimal")}
        self.density_menu = Segmented()
        for key, text in self._density_labels.items():
            self.density_menu.addItem(text, key)
        self.density_menu.setCurrentText(self._density_labels.get(getattr(self.ctrl.settings, "text_density", "all"),
                                                                  self._density_labels["all"]))
        self.density_menu.currentTextChanged.connect(self._set_density)
        drow = hbox(spacing=theme.px(8))
        drow.addWidget(label(t("settings.density"), "dim"))
        drow.addWidget(self.density_menu)
        drow.addStretch(1)
        self.body.addLayout(drow)
        self.body.addWidget(label(t("settings.density_tip"), "faint", wrap=True))
        self.body.addWidget(label(t("welcome.help_more"), "faint", wrap=True))
        self._section("welcome.light_title")
        self._light_labels = {m: t(f"settings.light_{m}") for m in MODES}
        self.light_menu = ShrinkCombo()
        self.light_menu.addItems(list(self._light_labels.values()))
        self.light_menu.setCurrentText(self._light_labels.get(self.ctrl.settings.light_mode, self._light_labels["auto"]))
        self.light_menu.currentTextChanged.connect(
            lambda text: self._set_light(next((m for m, v in self._light_labels.items() if v == text), "auto")))
        row = hbox(spacing=theme.px(8))
        row.addWidget(self.light_menu)
        row.addStretch(1)
        self.body.addLayout(row)
        try:
            self.body.addWidget(label(machine_info().describe_ui() + " · " + t("settings.light_tip"), "faint", wrap=True))
        except Exception:  # noqa: BLE001
            log.debug("machine_info", exc_info=True)
        from . import tour

        self._section("welcome.start_title")
        self.tour_box = None
        if tour.should_offer(self.ctrl.settings):
            self.tour_box = WrapCheckBox(t("welcome.tour"))
            self.tour_box.setChecked(True if self._tour_pref is None else self._tour_pref)
            self.tour_box.toggled.connect(lambda v: setattr(self, "_tour_pref", v))
            self.body.addWidget(self.tour_box)
        self.body.addWidget(button(t("welcome.first_steps"), self._first_steps, kind="flat", icon="help"),
                            0, Qt.AlignLeft)
        self.body.addWidget(label(t("welcome.again"), "faint", wrap=True))

    # ------------------------------------------------------------------ qualité (C146, B106)
    def _build_quality(self) -> None:
        self.yt_buttons = {}
        for key, title, sub in (("m4a", t("welcome.yt_m4a"), t("welcome.yt_m4a_sub")),
                                ("best", t("welcome.yt_best"), t("welcome.yt_best_sub"))):
            b = button(f"{title}\n{sub}", lambda k=key: self._pick_yt(k), kind="tile")
            b.setCheckable(True)
            b.setMinimumHeight(theme.px(50))
            self.body.addWidget(b)
            self.yt_buttons[key] = b
        from .views.settings_view import QUALITY_KBPS
        from ..i18n import num

        self.more_toggle = QToolButton()
        self.more_toggle.setText(t("welcome.more_qualities"))
        self.more_toggle.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.more_toggle.setAutoRaise(True)
        self.more_toggle.setCheckable(True)
        self.more_toggle.setCursor(Qt.PointingHandCursor)
        self.body.addWidget(self.more_toggle)
        self.more_box = QWidget()
        from PySide6.QtWidgets import QGridLayout

        more_lay = QGridLayout(self.more_box)                # 1.5.0-rc.2 : 2 × 2, la page tient sans défiler
        more_lay.setContentsMargins(0, 0, 0, 0)
        more_lay.setSpacing(theme.px(6))
        for i, key in enumerate(MP3_KEYS):
            per_min = t("settings.quality_per_min", mb=num(QUALITY_KBPS[key] * 60 / 8 / 1000, ".1f"))
            b = button(f"{t('settings.quality_' + key)}\n{per_min}", lambda k=key: self._pick_yt(k), kind="tile")
            b.setCheckable(True)
            b.setMinimumHeight(theme.px(46))
            more_lay.addWidget(b, i // 2, i % 2)
            self.yt_buttons[key] = b
        self.body.addWidget(self.more_box)
        self.more_toggle.toggled.connect(self._fold_more)
        self.yt_warn = label(t("yt.settings_best_hint"), "dim", wrap=True)
        self.yt_warn.setStyleSheet(f"color: {theme.WARN};")
        self.body.addWidget(self.yt_warn)
        self.mp3_warn = label(t("quality.mp3_warning"), "dim", wrap=True)
        self.mp3_warn.setStyleSheet(f"color: {theme.WARN};")
        self.body.addWidget(self.mp3_warn)
        # 1.5.0-rc.2 : « modifiable plus tard » retiré (dit sur la page Apparence) : la page tient sans défiler
        current = self._yt or {v: k for k, v in QUALITY_OF.items()}.get(self.ctrl.settings.download_quality, "m4a")
        self.more_toggle.setChecked(True)                    # 1.5.0-rc.2 (C292) : dépliées par défaut
        self._fold_more(True)
        self._pick_yt(current)
        # 1.5.0-rc.2 (C292) : le tableau des qualités réelles (le même que dans les Paramètres)
        from .views.settings_view import quality_grid

        self.body.addWidget(label(t("welcome.real_quality"), "section"))
        self.quality_table = quality_grid(t("quality.real_rows"))
        self.body.addWidget(self.quality_table)

    def _fold_more(self, shown: bool) -> None:
        if self.more_toggle is None:
            return
        self.more_toggle.setArrowType(Qt.DownArrow if shown else Qt.RightArrow)
        self.more_box.setVisible(shown)

    def _pick_yt(self, key: str) -> None:
        self._yt = key
        if not self.yt_buttons:
            return
        for k, b in self.yt_buttons.items():
            b.setChecked(k == key)
            b.setProperty("kind", "primary" if k == key else "tile")
            b.style().unpolish(b)
            b.style().polish(b)
        if self.yt_warn is not None:
            self.yt_warn.setVisible(key == "best")
        if self.mp3_warn is not None:
            self.mp3_warn.setVisible(key in MP3_KEYS)

    # ------------------------------------------------------------------ choix
    def _restyle(self) -> None:
        """Choix d'apparence appliqué tout de suite : l'application et cette page se redessinent (1.5.0-rc.2, C290 :
        à la même hauteur de défilement)."""
        self._remember()
        try:
            self._scroll_to = self.scroll.verticalScrollBar().value() if self.scroll is not None else 0
        except RuntimeError:
            self._scroll_to = 0
        self.ctrl._emit("restyle")
        self._build()
        self.fit_window()
        QTimer.singleShot(0, self.fit_window)

    def _pick(self, code: str) -> None:
        """Un clic choisit la langue (appliquée tout de suite, la page est retraduite) ; Suivant passe à la suite."""
        self._lang = code
        if code != self.ctrl.settings.language:
            self._apply_language(code)
        self._build()

    def _choose(self, code: str) -> None:
        """Compatibilité : choisit la langue et passe à la page suivante."""
        if code != self.ctrl.settings.language:
            self._apply_language(code)
        self._lang = code
        self.go("path")

    def _to_quality(self) -> None:
        """Compatibilité : page de la qualité des téléchargements (parcours Personnaliser)."""
        self._path = "custom"
        self.go("quality")

    def _apply_language(self, code: str, rebuild: bool = True) -> None:
        s = self.ctrl.settings
        s.language = code
        set_language(code)
        s.save()
        self.ctrl._emit("rebuild_ui")
        if rebuild:
            QTimer.singleShot(0, self.fit_window)

    def _pick_path(self, key: str) -> None:
        self._path = key
        self._build()

    def _pick_style(self, key: str) -> None:
        """1.5.0-rc.2 (C297) : le style propose ses couleurs (ou reprend celles qu'on y avait choisies)."""
        from .looks import switch

        s = self.ctrl.settings
        if switch(s, key):
            s.save()
        self._restyle()

    def _pick_color(self, name: str) -> None:
        s = self.ctrl.settings
        if s.theme != name:
            s.theme = name
            s.save()
        self._restyle()

    def _pick_theme(self, key: str) -> None:
        """1.4.4 (C227) : thème prêt (fond, luminosité, couleur) appliqué tout de suite."""
        from .palettes import THEMES

        bg, light, accent = THEMES[key]
        s = self.ctrl.settings
        s.background, s.brightness, s.theme = bg, light, accent
        s.save()
        self._restyle()

    def _pick_tint(self, text: str) -> None:
        self._pick_tint_key(next((k for k, v in self._bg_labels.items() if v == text), "default"))

    def _pick_tint_key(self, name: str) -> None:
        """1.5.0-rc.5 (B151) : fond choisi (pastille, « Tous les fonds » ou « Autre… »)."""
        if name != self.ctrl.settings.background:
            self.ctrl.settings.background = name
            self.ctrl.settings.save()
            self._restyle()

    def _pick_brightness(self, text: str) -> None:
        name = next((k for k, v in self._bright_labels.items() if v == text), "dark")
        if name != self.ctrl.settings.brightness:
            self.ctrl.settings.brightness = name
            self.ctrl.settings.save()
            self._restyle()

    def _pick_wave(self, key: str) -> None:
        s = self.ctrl.settings
        if s.waveform_style != key:
            s.waveform_style = key
            s.save()
            self.ctrl._emit("waveform_style")
        for k, b in self.wave_buttons.items():               # 1.5.0-rc.2 : sans redessiner la page
            b.setChecked(k == key)

    def _set_tooltips(self, on: bool) -> None:
        from .widgets import set_tooltips_enabled

        self.ctrl.settings.show_tooltips = bool(on)
        self.ctrl.settings.save()
        set_tooltips_enabled(bool(on))

    def _set_density(self, text: str) -> None:
        """1.5.0-rc.7 (C352)."""
        from . import text_density

        level = next((k for k, v in self._density_labels.items() if v == text), "all")
        self.ctrl.settings.text_density = level
        self.ctrl.settings.save()
        text_density.set_level(level)

    def _set_light(self, mode: str, rebuild: bool = False) -> None:
        s = self.ctrl.settings
        if s.light_mode != mode:
            s.light_mode = mode
            try:
                self.ctrl.apply_settings()
            except Exception:  # noqa: BLE001 - le choix reste enregistré
                log.debug("apply_settings", exc_info=True)
                s.save()
        if rebuild:
            self._build()

    def _pick_theme_key(self) -> Tuple[str, str, str]:
        s = self.ctrl.settings
        return s.background, s.brightness, s.theme

    def _remember(self) -> None:
        """Choix des cases gardés quand la page est redessinée."""
        for name, attr in (("shortcut", "_shortcut_pref"), ("tour_box", "_tour_pref")):
            box = getattr(self, name, None)
            try:
                if box is not None:
                    setattr(self, attr, box.isChecked())
            except RuntimeError:
                pass

    # ------------------------------------------------------------------ fin
    def _first_steps(self) -> None:
        self._finish()
        from .help_dialog import HelpDialog

        HelpDialog(self._win, start=True)

    def _finish(self, go_home: bool = False) -> None:
        s = self.ctrl.settings
        s.welcome_done = True
        self._remember()
        from ..core import shortcut

        wanted = getattr(self, "_shortcut_wanted", None)
        if wanted is None:
            wanted = self._shortcut_pref if self._shortcut_pref is not None else False
            wanted = bool(wanted and shortcut.target() is not None)
        if wanted:
            s.start_menu_shortcut = True
            self.ctrl.refresh_shortcut()
        if self._yt:                                         # 1.4.0-rc.4 (C146), 1.4.2 (B106)
            s.download_quality = QUALITY_OF.get(self._yt, "original")
            s.youtube_best = s.download_quality == "yt_best"
        from . import tour

        go_tour = False
        win = self._win
        if tour.should_offer(s):
            # visite guidée : seulement depuis « C'est prêt », case cochée (par défaut), jamais après « Tout passer »
            go_tour = not go_home and self._key == "ready" and self._tour_pref is not False
            s.tour_state = "done" if go_tour else "later"
            if win is not None:
                win._tour_asked = True                       # pas de seconde proposition ce lancement-ci
        s.save()
        self.close()
        if win is not None and go_home and hasattr(win, "show_view"):
            try:
                win.show_view("home")
            except Exception:  # noqa: BLE001
                log.debug("show_view home", exc_info=True)
        if go_tour and win is not None:
            QTimer.singleShot(300, lambda: tour.start(win))

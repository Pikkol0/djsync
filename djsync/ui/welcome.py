"""Premier lancement (1.3.2, C54 ; pas après une mise à jour).

1.5.0 (C272) : en PLEINE PAGE (par-dessus toute la fenêtre, pas une fenêtre à part), une seule chose montrée à
la fois, aperçu en direct (chaque choix est appliqué tout de suite et la page se redessine dans ses couleurs).
1) Langue. 2) Parcours : « Rapide » (style reCOREdbox / Vibe, puis couleur d'accent) ou « Personnaliser » (une
page par réglage : style, couleur, fond et luminosité, taille, qualité de téléchargement, forme d'onde,
raccourci, infobulles, mode léger). 3) « C'est prêt » : visite guidée (case) et « Commencer ».
Navigation : « Étape 3 sur 9 · encore 6 » (recalculé selon le parcours), Retour, « Passer cette page » (valeur
par défaut de la page, puis la suivante), « Tout passer » (valeurs par défaut pour toutes les pages restantes,
pas de visite guidée : arrivée directe sur l'Accueil). Tout reste modifiable dans les Paramètres ; « revoir
l'accueil » (Paramètres ▸ Aide) relance le parcours.

Noms gardés pour la compatibilité (tests, appels) : `lang_buttons`, `theme_tiles`, `yt_buttons`, `more_toggle`,
`more_box`, `yt_warn`, `mp3_warn`, `zoom_lbl`, `shortcut`, `tour_box`, `star_btn`, `skip_btn` (« Tout passer »),
`start_btn` / `validate_btn` (« Commencer »), `_step` (numéro de la page affichée), `_pick`, `_choose`,
`_to_quality`, `_pick_yt`, `_pick_theme`, `_zoom`, `_skip`, `_finish`, `close`, `winfo_exists`.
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

QUICK = ("style", "color")
CUSTOM = ("style", "color", "background", "size", "quality", "waveform", "shortcut", "help", "light")


def system_language() -> str:
    try:
        return "fr" if QLocale.system().name().lower().startswith("fr") else "en"
    except Exception:  # noqa: BLE001
        log.debug("Handled error in system_language", exc_info=True)  # 1.4.3 (A3-4)
        return "en"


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
        self._key = key if key in self.keys() else self.keys()[0]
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

        fresh, s = Settings(), self.ctrl.settings
        changed_look = False
        if key == "lang":
            code = system_language()
            if code != s.language:
                self._lang = code
                self._apply_language(code, rebuild=False)
        elif key == "path":
            self._path = "quick"
        elif key == "style":
            changed_look = s.ui_style != fresh.ui_style
            s.ui_style = fresh.ui_style
        elif key == "color":
            changed_look = s.theme != fresh.theme
            s.theme = fresh.theme
        elif key == "background":
            changed_look = (s.background, s.brightness) != (fresh.background, fresh.brightness)
            s.background, s.brightness = fresh.background, fresh.brightness
        elif key == "size":
            changed_look = s.zoom != fresh.zoom
            s.zoom = fresh.zoom
        elif key == "quality":
            self._yt = None
            s.download_quality = fresh.download_quality or "original"
            s.youtube_best = False
        elif key == "waveform":
            s.waveform_style = fresh.waveform_style
            self.ctrl._emit("waveform_style")
        elif key == "shortcut":
            self._shortcut_pref = None                       # pas de raccourci sans l'avoir choisi
        elif key == "help":
            self._set_tooltips(fresh.show_tooltips)
        elif key == "light":
            self._set_light(fresh.light_mode)
        elif key == "ready":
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
        for name in ("lang_buttons", "theme_tiles", "style_tiles", "yt_buttons", "color_buttons"):
            setattr(self, name, {})
        for name in ("more_toggle", "more_box", "yt_warn", "mp3_warn", "zoom_lbl", "shortcut", "tour_box",
                     "tooltips_box", "light_menu", "wave_menu", "bg_menu", "brightness_menu", "start_btn",
                     "validate_btn", "star_btn"):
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
        holder = QWidget()
        hl = hbox(holder, margins=theme.px(24))
        hl.addStretch(1)
        col = QWidget()
        col.setMaximumWidth(theme.px(680))
        col.setMinimumWidth(min(theme.px(420), max(theme.px(280), self.width() - theme.px(80))))
        self.body = vbox(col, spacing=theme.px(12))
        hl.addWidget(col, 3)
        hl.addStretch(1)
        scroll.setWidget(holder)
        self.outer.addWidget(scroll, 1)
        getattr(self, f"_page_{self._key}")()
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
        self.skip_page_btn.setVisible(not last)
        foot.addWidget(self.skip_page_btn)
        self.skip_btn = button(t("welcome.skip_all"), self._skip, icon="next")
        self.skip_btn.setToolTip(t("welcome.skip_all_tip"))
        self.skip_btn.setVisible(not last)
        foot.addWidget(self.skip_btn)
        if last:
            self.next_btn = button(t("welcome.start"), self._finish, kind="primary", icon="go")
            self.start_btn = self.validate_btn = self.next_btn
        else:
            self.next_btn = button(t("welcome.next"), self.next_page, kind="primary", icon="go")
        self.next_btn.setDefault(True)
        foot.addWidget(self.next_btn)
        self.outer.addWidget(foot_w)

    def _title(self, key: str, sub: str = "") -> None:
        self.body.addWidget(label(t(key), "title", wrap=True))
        if sub:
            self.body.addWidget(label(t(sub), "dim", wrap=True))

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
        self.body.addWidget(star, 0, Qt.AlignLeft)

    def _page_path(self) -> None:
        self._title("welcome.path_title", "welcome.path_sub")
        self.path_buttons = {}
        for key in ("quick", "custom"):
            b = self._choice(f"{t('welcome.path_' + key)}\n{t('welcome.path_' + key + '_sub')}", key == self._path,
                             lambda k=key: self._pick_path(k), height=72)
            self.body.addWidget(b)
            self.path_buttons[key] = b

    def _page_style(self) -> None:
        self._title("welcome.style_title", "welcome.style_sub")
        from .views.settings_view import style_tiles
        from .widgets import FlowLayout

        flow = FlowLayout(spacing=theme.px(8))
        self.style_tiles = style_tiles(flow, self._pick_style, self.ctrl.settings.ui_style)
        for b in self.style_tiles.values():
            b.setIconSize(QSize(int(theme.px(56) * 1.6), theme.px(56)))
            from .views.settings_view import style_preview

            b.setIcon(style_preview([k for k, v in self.style_tiles.items() if v is b][0], theme.px(56)))
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.body.addLayout(flow)
        self.body.addWidget(label(t("welcome.style_more"), "faint", wrap=True))

    def _page_color(self) -> None:
        self._title("welcome.color_title", "welcome.color_sub")
        from .logo import swatch_pixmap
        from .palettes import FAMILIES, FEATURED, PALETTES
        from .widgets import FlowLayout

        def swatch(name: str, size: int) -> QToolButton:
            b = QToolButton()
            b.setIcon(swatch_pixmap(theme.px(size), PALETTES[name]))
            b.setIconSize(QSize(theme.px(size), theme.px(size)))
            b.setAutoRaise(True)
            b.setCheckable(True)
            b.setChecked(name == theme.CURRENT_THEME)
            b.setToolTip(t(f"theme.{name}"))
            b.setAccessibleName(t(f"theme.{name}"))
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _c=False, n=name: self._pick_color(n))
            self.color_buttons.setdefault(name, b)
            return b

        flow = FlowLayout(spacing=theme.px(4))
        for name in FEATURED:
            flow.addWidget(swatch(name, 34))
        self.body.addLayout(flow)
        self.body.addWidget(label(t(f"theme.{theme.CURRENT_THEME}"), "accent"))
        self.body.addWidget(label(t("welcome.color_all").upper(), "section"))
        for fam in FAMILIES.values():
            f = FlowLayout(spacing=theme.px(2))
            for name in fam:
                if name not in FEATURED:
                    f.addWidget(swatch(name, 20))
            self.body.addLayout(f)

    def _page_background(self) -> None:
        self._title("welcome.background_title", "welcome.background_sub")
        from .palettes import THEMES
        from .views.settings_view import theme_tiles
        from .widgets import FlowLayout

        self.body.addWidget(label(t("settings.themes"), "dim"))
        tiles = FlowLayout(spacing=theme.px(6))
        self.theme_tiles = theme_tiles(tiles, self._pick_theme, list(THEMES)[:6])
        self.body.addLayout(tiles)
        s = self.ctrl.settings
        self._bg_labels = {k: t(f"settings.background_{k}") for k in theme.TINTS}
        self.bg_menu = ShrinkCombo()
        self.bg_menu.addItems(list(self._bg_labels.values()))
        self.bg_menu.setCurrentText(self._bg_labels.get(s.background, self._bg_labels["default"]))
        self.bg_menu.currentTextChanged.connect(self._pick_tint)
        self._bright_labels = {k: t(f"settings.brightness_{k}") for k in theme.BRIGHTNESSES}
        self.brightness_menu = ShrinkCombo()
        self.brightness_menu.addItems(list(self._bright_labels.values()))
        self.brightness_menu.setCurrentText(self._bright_labels.get(s.brightness, self._bright_labels["dark"]))
        self.brightness_menu.currentTextChanged.connect(self._pick_brightness)
        for text, w in ((t("settings.background"), self.bg_menu), (t("settings.brightness"), self.brightness_menu)):
            row = hbox(spacing=theme.px(8))
            row.addWidget(label(text, "dim"))
            row.addWidget(w)
            row.addStretch(1)
            self.body.addLayout(row)

    def _page_size(self) -> None:
        self._title("welcome.size_title", "welcome.size_sub")
        from .widgets import icon_button

        row = hbox(spacing=theme.px(8))
        row.addWidget(label(t("settings.zoom"), "dim"))
        row.addWidget(icon_button("minus", lambda: self._zoom(-1), t("settings.zoom_out")))
        self.zoom_lbl = label(f"{self.ctrl.settings.zoom} %", "accent")
        row.addWidget(self.zoom_lbl)
        row.addWidget(icon_button("plus", lambda: self._zoom(1), t("settings.zoom_in")))
        row.addStretch(1)
        self.body.addLayout(row)
        self.body.addWidget(label(t("welcome.size_sample"), "", wrap=True))

    def _page_quality(self) -> None:
        self._title("welcome.yt_title", "welcome.yt_sub")
        self._build_quality()

    def _page_waveform(self) -> None:
        self._title("welcome.wave_title", "settings.waveform_style_hint")
        self.wave_buttons = {}
        for key in ("blue", "rgb", "3band"):
            b = self._choice(t(f"settings.waveform_{key}"), key == self.ctrl.settings.waveform_style,
                             lambda k=key: self._pick_wave(k), height=44)
            self.body.addWidget(b)
            self.wave_buttons[key] = b

    def _page_shortcut(self) -> None:
        self._title("welcome.shortcut_title")
        from ..core import shortcut

        self.shortcut = WrapCheckBox(t("welcome.shortcut"))        # A2-3 : texte à la ligne, plus coupé
        self.shortcut.setEnabled(shortcut.target() is not None)
        self.shortcut.setChecked(shortcut.target() is not None if self._shortcut_pref is None
                                 else self._shortcut_pref)
        self.shortcut.toggled.connect(lambda v: setattr(self, "_shortcut_pref", v))
        self.body.addWidget(self.shortcut)

    def _page_help(self) -> None:
        self._title("welcome.help_title", "welcome.help_sub")
        self.tooltips_box = WrapCheckBox(t("settings.show_tooltips"))
        self.tooltips_box.setChecked(bool(self.ctrl.settings.show_tooltips))
        self.tooltips_box.toggled.connect(self._set_tooltips)
        self.body.addWidget(self.tooltips_box)
        self.body.addWidget(label(t("welcome.help_more"), "faint", wrap=True))

    def _page_light(self) -> None:
        self._title("welcome.light_title", "settings.light_tip")
        from ..core.machine import MODES, machine_info

        self.light_buttons = {}
        for m in MODES:
            b = self._choice(t(f"settings.light_{m}"), m == self.ctrl.settings.light_mode,
                             lambda k=m: self._set_light(k, rebuild=True), height=40)
            self.body.addWidget(b)
            self.light_buttons[m] = b
        try:
            self.body.addWidget(label(machine_info().describe_ui(), "faint", wrap=True))
        except Exception:  # noqa: BLE001
            log.debug("machine_info", exc_info=True)

    def _page_ready(self) -> None:
        self._title("welcome.ready_title", "welcome.ready_sub")
        from . import tour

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
            b.setMinimumHeight(theme.px(64))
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
        more_lay = vbox(self.more_box, spacing=theme.px(6))
        for key in MP3_KEYS:
            per_min = t("settings.quality_per_min", mb=num(QUALITY_KBPS[key] * 60 / 8 / 1000, ".1f"))
            b = button(f"{t('settings.quality_' + key)}\n{per_min}", lambda k=key: self._pick_yt(k), kind="tile")
            b.setCheckable(True)
            b.setMinimumHeight(theme.px(52))
            more_lay.addWidget(b)
            self.yt_buttons[key] = b
        self.body.addWidget(self.more_box)
        self.more_toggle.toggled.connect(self._fold_more)
        self.yt_warn = label(t("yt.settings_best_hint"), "dim", wrap=True)
        self.yt_warn.setStyleSheet(f"color: {theme.WARN};")
        self.body.addWidget(self.yt_warn)
        self.mp3_warn = label(t("quality.mp3_warning"), "dim", wrap=True)
        self.mp3_warn.setStyleSheet(f"color: {theme.WARN};")
        self.body.addWidget(self.mp3_warn)
        self.body.addWidget(label(t("welcome.yt_later"), "faint", wrap=True))
        current = self._yt or {v: k for k, v in QUALITY_OF.items()}.get(self.ctrl.settings.download_quality, "m4a")
        self.more_toggle.setChecked(current in MP3_KEYS)
        self._fold_more(current in MP3_KEYS)
        self._pick_yt(current)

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
        """Choix d'apparence appliqué tout de suite : l'application et cette page se redessinent."""
        self._remember()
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
        s = self.ctrl.settings
        if s.ui_style != key:
            s.ui_style = key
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
        name = next((k for k, v in self._bg_labels.items() if v == text), "default")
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

    def _zoom(self, delta: int) -> None:
        from ..settings import ZOOM_STEP
        from .zoom import clamp

        s = self.ctrl.settings
        z = clamp(s.zoom + delta * ZOOM_STEP)
        if z != s.zoom:
            s.zoom = z
            s.save()
            self._restyle()

    def _pick_wave(self, key: str) -> None:
        s = self.ctrl.settings
        if s.waveform_style != key:
            s.waveform_style = key
            s.save()
            self.ctrl._emit("waveform_style")
        self._build()

    def _set_tooltips(self, on: bool) -> None:
        from .widgets import set_tooltips_enabled

        self.ctrl.settings.show_tooltips = bool(on)
        self.ctrl.settings.save()
        set_tooltips_enabled(bool(on))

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

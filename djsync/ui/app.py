"""Fenêtre principale (V0.3.0, Qt) : barre latérale (repliable), zone de contenu, barre d'état, lecteur.

Onglets, dans cet ordre : Accueil, Recherche, Bibliothèque, Téléchargements récents, Import URL,
Paramètres.
  * Le zoom (Paramètres) et la couleur d'accent s'appliquent à chaud : nouvelle feuille de style,
    sans reconstruire les vues (`restyle`). La taille de la fenêtre ne change PLUS le zoom.
  * La langue reconstruit les vues (`rebuild_ui`), sans redémarrer.
"""
from __future__ import annotations

import logging
import os
import shutil
import sys
from typing import Any, Callable, Dict, List, Optional, Sequence

from PySide6.QtCore import QByteArray, QCoreApplication, QEvent, QObject, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QFrame, QLabel, QLineEdit, QMainWindow, QPlainTextEdit, QProgressBar, QPushButton, QStackedWidget, QWidget,
)

from .. import i18n
from ..i18n import date_text, t
from ..settings import Settings
from . import theme
from .controller import AppController
from .covers import CoverLoader
from .icons import qicon, reset_icons
from .logo import logo_pixmap
from .player_bar import PlayerBar
from .runner import UiDispatcher
from .views.common import View, human_size
from .views.feedback_view import FeedbackView
from .views.downloads_view import DownloadsView
from .views.home_view import HomeView
from .views.hq_view import HqView
from .views.import_view import ImportView
from .views.library_view import LibraryView
from .views.search_view import SearchView
from .views.settings_view import SettingsView
from .widgets import ElidedLabel, button, hbox, icon_button, icon_label, label, panel, restyle, vbox
from .text_density import detail, metric  # 1.5.0-rc.7 (C352, C353)

log = logging.getLogger(__name__)

SIDEBAR_WIDTH = 190
SIDEBAR_COMPACT = 56          # 1.4.0-rc.5 (C161) : 52 → 56, anneaux et icônes un peu plus gros
COMPACT_BELOW = 1000            # largeur (pixels logiques) sous laquelle la barre latérale passe en icônes
MIN_W, MIN_H = 760, 500
DEFAULT_W, DEFAULT_H = 1240, 780
TABS = [  # (clé, clé i18n, icône, classe)
    ("home", "tab.home", "home", HomeView),
    ("search", "tab.search", "search", SearchView),
    ("hq", "tab.hq", "gem", HqView),                            # 1.4.1 (C133, D9) : page Haute qualité
    ("library", "tab.library", "library", LibraryView),
    ("downloads", "tab.downloads", "downloads", DownloadsView),
    ("import", "tab.import", "import", ImportView),
    ("settings", "tab.settings", "settings", SettingsView),
    ("feedback", "tab.feedback", "chat", FeedbackView),         # 1.2.1 (C18)
]
# 1.4.2 (C182, structure B d'A06) : volet court, 6 destinations. « Rechercher » regroupe Recherche, Haute qualité
# et Lien ou playlist (onglets en haut de ces pages) ; « Diagnostic » n'est pas une vue (il ouvre ses pages) ;
# Retours passe sur la ligne du bas, avec l'Aide.
NAV = [("home", "tab.home", "home"), ("search", "nav.find", "search"), ("library", "tab.library", "library"),
       ("live", "live.title", "live"),                     # 1.5.0-rc.7 (C341) : ouvre la page Mode live
       ("downloads", "nav.downloads", "downloads"), ("diagnostic", "nav.diagnostic", "diagnostic"),
       ("settings", "tab.settings", "settings")]
DIAG_ALERTS = ("missing", "dup", "quality")             # 1.4.2 (A2-15) : compteur du volet
NAV_OF = {"hq": "search", "import": "search"}           # vue -> entrée du volet cochée
# 1.4.2 (C182) : raccourcis Ctrl+chiffre attachés aux pages (plus à leur position dans le volet)
SHORTCUT_KEYS = {"home": 1, "search": 2, "library": 3, "downloads": 4, "diagnostic": 5, "settings": 6,
                 "hq": 7, "import": 8, "feedback": 9}


def nav_key(view: Optional[str]) -> Optional[str]:
    return NAV_OF.get(view or "", view)
_ROLE = {"info": "dim", "ok": "accent", "warn": "warn", "error": "err"}


def _safe(fn: Callable[[], Any]) -> None:
    try:
        fn()
    except RuntimeError:                  # widget détruit (interface reconstruite)
        pass


def status_role(kind: str) -> str:
    return _ROLE.get(kind, "dim")


WINDOW_WATCH_S = 3.0            # 1.3.0-rc.9 (B32) : surveillance des fenêtres après l'ouverture d'une page
WINDOW_WATCH_TICK_MS = 40
_WINDOW_TYPES = {Qt.Window: "Window", Qt.Dialog: "Dialog", Qt.Sheet: "Sheet", Qt.Drawer: "Drawer",
                 Qt.Popup: "Popup", Qt.Tool: "Tool", Qt.ToolTip: "ToolTip", Qt.SplashScreen: "SplashScreen",
                 Qt.Desktop: "Desktop", Qt.SubWindow: "SubWindow", Qt.ForeignWindow: "ForeignWindow",
                 Qt.CoverWindow: "CoverWindow", Qt.Widget: "Widget"}


def window_type_name(flags: Any) -> str:
    kind = Qt.WindowType(int(flags) & int(Qt.WindowType_Mask))
    return _WINDOW_TYPES.get(kind, hex(int(kind)))


def window_state_name(state: Any) -> str:
    st = int(state.value if hasattr(state, "value") else state)
    names = [n for flag, n in ((Qt.WindowMinimized, "minimized"), (Qt.WindowMaximized, "maximized"),
                               (Qt.WindowFullScreen, "fullscreen"), (Qt.WindowActive, "active"))
             if st & int(flag.value if hasattr(flag, "value") else flag)]
    return "+".join(names) or "normal"


def stray_windows(main: Any) -> list:
    """1.3.0-rc.9 (B32) : fenêtres natives visibles autres que la fenêtre principale (les bulles d'aide
    exclues). Passe par QGuiApplication.allWindows() : couvre aussi les fenêtres qui ne sont pas des QWidget."""
    from PySide6.QtGui import QGuiApplication

    own = main.windowHandle()
    return [w for w in QGuiApplication.allWindows()
            if w is not own and w.isVisible() and window_type_name(w.flags()) != "ToolTip"]


def describe_window(win: Any) -> str:
    """Type, classe du widget, titre, taille, parent et premiers textes : de quoi reconnaître la fenêtre."""
    widget = next((w for w in QApplication.topLevelWidgets() if w.windowHandle() is win), None)
    parts = [window_type_name(win.flags()), type(widget).__name__ if widget is not None else type(win).__name__]
    if widget is not None and widget.objectName():
        parts.append(f"name={widget.objectName()}")
    if win.title():
        parts.append(f"title={win.title()[:40]!r}")
    parts.append(f"{win.width()}x{win.height()}")
    if widget is not None:
        parent = widget.parentWidget()
        if parent is not None:
            parts.append(f"parent={type(parent).__name__}")
        texts = [lbl.text()[:30] for lbl in widget.findChildren(QLabel) if lbl.text()][:2]
        if texts:
            parts.append(f"texts={texts!r}")
    return " ".join(parts)


def qt_app() -> QApplication:
    """L'application Qt (créée au besoin, style Fusion : rendu identique sur tous les systèmes)."""
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv[:1])
        app.setStyle("Fusion")
        app.setApplicationName("DJSync")
    return app  # type: ignore[return-value]


DIAG_PAGE_TYPES = ("QualityPage", "DuplicatesDialog", "MissingFilesDialog", "CheckPage")   # 1.3.1 (C41), B58


class _ClickFilter(QObject):
    """1.4.2 (C182) : un clic sur un cadre (carte « Bibliothèque active ») lance une action ; les boutons de la
    carte (Éjecter) gardent leur propre clic."""

    def __init__(self, widget: QWidget, fn: Callable[[], None]) -> None:
        super().__init__(widget)
        self.fn = fn
        widget.installEventFilter(self)

    def eventFilter(self, obj: Any, e: Any) -> bool:  # noqa: N802 (API Qt)
        if e.type() == QEvent.MouseButtonRelease and e.button() == Qt.LeftButton:
            self.fn()
            return True
        return False


class DJSyncApp(QMainWindow):
    def __init__(self, settings: Optional[Settings] = None, controller: Optional[AppController] = None,
                 splash: Any = None) -> None:
        self.qapp = qt_app()
        settings = settings or Settings.load()
        i18n.set_language(settings.language)
        theme.apply_style(getattr(settings, "ui_style", theme.DEFAULT_STYLE))           # 1.5.0 (C267)
        theme.apply_background(getattr(settings, "background", "default"),
                               getattr(settings, "brightness", "dark"))      # 1.4.3 (C53), 1.4.4 (C238)
        theme.apply_palette(settings.theme)
        theme.apply(self.qapp, settings.zoom)
        reset_icons()
        from .widgets import set_tooltips_enabled

        set_tooltips_enabled(getattr(settings, "show_tooltips", True))            # 1.4.4 (C219)
        from . import text_density

        text_density.set_level(getattr(settings, "text_density", "all"))           # 1.5.0-rc.7 (C352)
        super().__init__()
        self.setWindowTitle("DJSync")
        self.setWindowIcon(QIcon(logo_pixmap(64, theme.ACCENT)))

        self.dispatcher = UiDispatcher()
        self.ctrl = controller or AppController(settings, self.dispatcher)
        # 1.3.2-rc.5 (B50) : pas de ramassage complet de la mémoire pendant la lecture
        self.dispatcher.gc_busy = lambda: getattr(getattr(self.ctrl, "player", None), "state", None) == "playing"
        self.loader = CoverLoader(self.dispatcher)
        self._current: Optional[str] = None
        self._compact: Optional[bool] = None
        self._nav: Dict[str, QPushButton] = {}
        self._nav_entry: Optional[str] = None                 # entrée du volet allumée (C341)
        self.views: Dict[str, View] = {}
        self._status_timer = QTimer(self)
        self._status_timer.setSingleShot(True)
        self._status_timer.timeout.connect(self._hide_toast)
        self._watch_timer = QTimer(self)                     # 1.4.0 (C10.3) : dossier surveillé
        self._watch_timer.setInterval(8000)
        self._watch_timer.timeout.connect(self.ctrl.watch_tick)
        self._watch_timer.start()

        # écouteurs de la FENÊTRE d'abord : ceux des vues (ajoutés ensuite) sont oubliés à chaque
        # reconstruction de l'interface (langue)
        self.ctrl.on("message", self._message)
        self.ctrl.on("message_action", self._message_action)
        self.ctrl.on("open_diagnostic", lambda tab: self.open_diagnostic(tab))
        self.ctrl.on("navigate", self.show_view)
        self.ctrl.on("drive", self._drive_changed)
        self.ctrl.on("drives", self._drive_changed)
        self.ctrl.on("downloads", self._badge)
        self.ctrl.on("download_update", lambda _j: self._badge())
        self.ctrl.on("library", self._library_changed)
        self.ctrl.on("ejected", self._ejected)                                  # 1.5.0 (C269)
        # 1.5.0-rc.2 (C289) : demandés depuis un widget (clic sur une couleur…) : voile tout de suite, interface
        # refaite juste après, hors du clic (l'ancienne interface peut alors être détruite avant la feuille de style)
        self.ctrl.on("rebuild_ui", lambda: self._soon(self.rebuild_ui))
        self.ctrl.on("restyle", lambda: self._soon(self.restyle))
        self.ctrl.on("zoom", lambda *_a: self._soon(self.restyle))
        self.ctrl.on("tasks", self._analysis_changed)                           # 1.4.1 (C145)
        self.ctrl.on("open_grid", self.open_grid_editor)
        self.ctrl.on("open_prepare", lambda *a: self.open_prepare(*a))                    # 1.5.0-rc.7 (C331)
        self.ctrl.on("open_uniformize", self.open_uniformize)
        self.ctrl.on("open_uniformize_choose", self._open_uniformize_choose)                     # 1.4.2 (C198)
        self.ctrl.on("error_report_ask", self._ask_error_report)
        self.ctrl.on("engine_offer", self._engine_offer)
        self.ctrl.on("app_update", self._app_update)
        self.ctrl.on("app_update_ready", self._app_update_ready)
        self.ctrl.on("open_url", self._open_url)
        self.ctrl.on("open_settings_section", self._open_settings_section)        # 1.4.0-rc.2 (B66)
        self.ctrl.on("local_offer", self._local_offer)
        self.ctrl.on("eject_own", self._eject_own)
        self.ctrl.on("open_space", self.open_space)                               # 1.4.2 (A6-6)
        self.ctrl.on("key_full_delete", self._key_full_delete)
        self.ctrl.on("key_full_open", self._key_full_open)
        self.ctrl.on("pdb_locked_ask", self._pdb_locked_ask)            # 1.4.4 (B134)
        self.ctrl.on("quit", self.close)
        self._listener_mark = self.ctrl.listener_mark()
        self._build()
        QTimer.singleShot(0, self._name_buttons)                 # 1.4.3 (A2-20)
        self._remember_built()
        self._bind_shortcuts()
        from .glass import make_popup_filter                  # 1.5.0-rc.3 (C299) : menus et bulles en verre

        self._popup_glass = make_popup_filter(theme.is_ios, self)
        self._popup_glass_on = False
        self._sync_popup_glass()
        self._place_window(settings)

        self.show_view("home")
        self._drive_changed()
        self._splash = splash
        QTimer.singleShot(150, self.ctrl.startup)
        # 1.4.0-rc.4 (C155) : fenêtres de démarrage l'une après l'autre (accueil d'abord)
        self._startup_queue: list = []
        self._startup_timer = QTimer(self)
        self._startup_timer.setInterval(400)
        self._startup_timer.timeout.connect(self._pump_startup)
        try:                                                # 1.5.0-rc.3 (B144) : de quoi comprendre un accueil absent
            from ..settings import settings_dir

            log.info("Settings: folder %s, first run %s, welcome done %s", settings_dir(),
                     getattr(self.ctrl.settings, "first_run", False), self.ctrl.settings.welcome_done)
        except Exception:  # noqa: BLE001 - information seulement
            log.debug("Settings folder not logged", exc_info=True)
        if getattr(self.ctrl.settings, "first_run", False) and not self.ctrl.settings.welcome_done:
            self.queue_startup("welcome", self._welcome)    # 1.3.2 (C54) : tout premier lancement
        from . import tour

        if tour.should_offer(self.ctrl.settings):          # 1.4.2 (C178) : visite guidée proposée (une fois)
            # 1.4.2 (A2-11) : au premier lancement, la case de l'accueil a déjà posé la question
            self.queue_startup("tour", lambda: None if getattr(self, "_tour_asked", False) else tour.offer(self))

    # ----------------------------------------------------------------- fenêtre à l'écran
    def _place_window(self, settings: Settings) -> None:
        """Taille et position de départ TOUJOURS dans l'écran : la géométrie enregistrée est
        réduite/recentrée si besoin (autre écran, autre DPI) ; sinon 1240 x 780 au plus, 90 % de
        la largeur et 85 % de la hauteur de l'écran disponible, centrée."""
        screen = self.qapp.primaryScreen()
        area = screen.availableGeometry() if screen is not None else QRect(0, 0, 1280, 800)
        max_w, max_h = int(area.width() * 0.9), int(area.height() * 0.85)
        self.setMinimumSize(min(MIN_W, max_w), min(MIN_H, max_h))
        restored = False
        if settings.geometry and not settings.geometry[0].isdigit():
            try:
                restored = self.restoreGeometry(QByteArray.fromBase64(settings.geometry.encode()))
            except Exception:  # noqa: BLE001 - ancienne valeur (format Tk)
                log.debug("Handled error in _place_window", exc_info=True)  # 1.4.3 (A3-4)
                restored = False
        if restored:
            g = self.geometry()
            if not any(s.availableGeometry().intersects(g) for s in self.qapp.screens()):
                restored = False
        if not restored:
            w, h = min(DEFAULT_W, max_w), min(DEFAULT_H, max_h)
            self.resize(w, h)
            self.move(area.x() + (area.width() - w) // 2, area.y() + max(0, (area.height() - h) // 3))
        # 1.3.2-rc.3 (C123) : tout premier lancement (aucune taille enregistrée) : fenêtre agrandie
        self._start_maximized = bool(settings.maximized) or not settings.geometry

    def reveal(self) -> None:
        """Affiche la fenêtre (agrandie si elle l'était) puis ferme l'écran de démarrage."""
        if self._start_maximized:
            self.showMaximized()
        else:
            self.show()
        self.raise_()
        self.activateWindow()
        from .foreground import ensure_front

        ensure_front(self, QTimer.singleShot)                    # 1.3.2 (B36) : Windows, devant l'Explorateur
        if not getattr(self, "_app_state_watched", False):     # 1.3.0-rc.9 (B32)
            self._app_state_watched = True
            self._watch_app_state()
            if sys.platform == "darwin":
                # 1.5.1 (B164) : passage clair / sombre du système : Qt reprend ses tailles de texte, on remet les nôtres
                qapp = self.qapp
                qapp.styleHints().colorSchemeChanged.connect(
                    lambda *_a: QTimer.singleShot(0, lambda: theme.same_font_everywhere(qapp)))
        splash, self._splash = self._splash, None
        if splash is not None:
            splash.close()
        from .splash import close_native
        from .startup import attach, ready

        close_native()
        attach(None)
        ready()                                                  # 1.5.0-rc.4 (C311) : l'écran du lanceur se ferme
        # 1.4.0-rc.4 (B76) : volet replié refait une fois la fenêtre à sa taille et son zoom définitifs
        # (au lancement, la mise en forme était faite trop tôt : icônes serrées jusqu'à déplier / replier)
        def relayout() -> None:
            self._compact = None
            self._update_compact()
        QTimer.singleShot(0, relayout)
        if not getattr(self, "_live_checked", False):           # 1.4.4 (C15) : live pas rangé
            self._live_checked = True
            if not os.environ.get("PYTEST_CURRENT_TEST"):
                self.queue_startup("live", self._live_pending)
        if not getattr(self, "_light_checked", False):          # 1.4.0 (C65) : PC modeste ?
            self._light_checked = True
            from ..core.machine import light_active, machine_info, should_offer

            info = machine_info()
            from .shine import set_enabled as _shine

            _shine(not light_active(self.ctrl.settings, info))     # 1.4.1 (C141) : reflet coupé en mode léger
            from . import motion as _motion

            _motion.set_light(light_active(self.ctrl.settings, info))   # 1.5.0 (C268, C269)
            _motion.set_level(getattr(self.ctrl.settings, "animations", "all"))   # 1.5.0-rc.5 (C315)
            log.info("Machine: %s, light mode %s (%s)", info.describe(),
                     "on" if light_active(self.ctrl.settings, info) else "off", self.ctrl.settings.light_mode)
            try:                                       # 1.4.3-rc.3 (B126) : partie compilée de rapidfuzz présente ?
                from ..core.fuzzy import describe     # 1.4.3-rc.4 : avec l'erreur d'import si Python pur

                backend = describe()
                (log.info if backend == "compiled" else log.warning)("Fuzzy matching (rapidfuzz): %s", backend)
            except Exception:  # noqa: BLE001 - information seulement
                log.debug("Fuzzy backend not checked", exc_info=True)
            if should_offer(self.ctrl.settings, info):
                self.queue_startup("light_mode", lambda: self.offer_light_mode(info))
            elif light_active(self.ctrl.settings, info):
                # 1.4.2 (C174) : à chaque lancement où le mode léger est actif, un rappel discret (bulle)
                QTimer.singleShot(2500, lambda: _safe(lambda: self.light_notice(info)))

    # ----------------------------------------------------- fenêtres de démarrage (C155)
    def queue_startup(self, name: str, show: Any) -> None:
        """1.4.0-rc.4 (C155) : une fenêtre de démarrage attend son tour : jamais deux en même temps,
        jamais par-dessus une fenêtre déjà ouverte ; l'accueil passe toujours en premier."""
        if any(n == name for n, _f in self._startup_queue):
            return
        item = (name, show)
        if name == "welcome":
            self._startup_queue.insert(0, item)
        else:
            self._startup_queue.append(item)
        if not self._startup_timer.isActive():
            self._startup_timer.start()

    def startup_dialog_open(self) -> bool:
        """Une fenêtre (accueil, question, page de dialogue) est-elle ouverte ?"""
        from .dialogs import BaseDialog

        if self.qapp.activeModalWidget() is not None:
            return True
        page = getattr(self, "_welcome_page", None)                 # 1.5.0 (C272) : accueil en pleine page
        # 1.5.0-rc.3 (B144) : un accueil qui n'a pas pu s'afficher ne bloque plus les fenêtres suivantes
        if page is not None and page.winfo_exists() and page.isVisible():
            return True
        return any(isinstance(w, BaseDialog) and w.isVisible() and not getattr(w, "_closed", False)
                   and w.window() is not self for w in self.qapp.topLevelWidgets())

    def _pump_startup(self) -> None:
        if not self._startup_queue:
            self._startup_timer.stop()
            return
        if not self.isVisible() or self.startup_dialog_open():
            return
        name, show = self._startup_queue.pop(0)
        log.info("Startup window: %s", name)
        try:
            show()
        except Exception:  # noqa: BLE001 - 1.5.0-rc.3 (B144) : une fenêtre en échec n'arrête pas les suivantes
            log.exception("Startup window failed: %s", name)
            if name == "welcome":
                page = getattr(self, "_welcome_page", None)
                self._welcome_page = None
                if page is not None:
                    try:
                        page.hide()
                        page.deleteLater()
                    except RuntimeError:
                        pass

    def offer_light_mode(self, info: Any) -> Any:
        """1.4.0 (C65) : une fois, sur un PC modeste : explique le mode léger (gardé ou désactivé)."""
        from PySide6.QtWidgets import QCheckBox

        from .dialogs import BaseDialog

        s = self.ctrl.settings
        from ..core.machine import machine_id

        mid = machine_id()                              # 1.4.2 (C174) : une fois par PC
        if mid not in s.light_offered:
            s.light_offered = (list(s.light_offered) + [mid])[-50:]
            self.ctrl.save_settings_quiet()
        dlg = BaseDialog(self, t("light.title"), 460)
        dlg.heading(t("light.title"))
        dlg.body.addWidget(label(t("light.text", machine=info.describe_ui()), wrap=True))
        never = QCheckBox(t("light.never"))
        dlg.body.addWidget(never)

        def done(mode: str) -> None:
            s.light_mode = mode
            s.light_prompt_off = never.isChecked() or mode == "off"
            s.save()
            dlg.close()

        dlg.body.addStretch(1)
        row = hbox(spacing=theme.px(6))
        row.addStretch(1)
        row.addWidget(button(t("light.off"), lambda: done("off")))
        keep = button(t("light.keep"), lambda: done("auto"), kind="primary")
        keep.setDefault(True)
        row.addWidget(keep)
        dlg.body.addLayout(row)
        dlg.never_box = never
        dlg.show_dialog()
        return dlg

    def light_notice(self, info: Any) -> None:
        """1.4.2 (C174) : « Mode léger actif sur ce PC », avec un lien vers son réglage."""
        if getattr(self.ctrl.settings, "first_run", False) and not self.ctrl.settings.welcome_done:
            return
        self._message("info", t("light.notice", machine=info.describe_ui()))
        self._message_action(t("light.notice_settings"), lambda: self._open_settings_section("general"))

    # ------------------------------------------------------------------ construction
    def _build(self, lazy: bool = False) -> None:
        central = QWidget()
        outer = vbox(central, spacing=0)
        self._outer = outer                                  # 1.4.0-rc.4 (C155) : bandeau de mise à jour
        body = hbox(spacing=0)
        outer.addLayout(body, 1)
        self.sidebar = self._build_sidebar()
        body.addWidget(self.sidebar)
        self.stack = QStackedWidget()
        self.stack.currentChanged.connect(lambda _i: QTimer.singleShot(0, self._place_toast))   # 1.4.2 (A2-5)
        body.addWidget(self.stack, 1)
        # messages : petite bulle en bas à droite de la page, qui disparaît seule
        self.toast = panel(self.stack, role="toast")
        tl = hbox(self.toast, margins=theme.px(10), spacing=theme.px(8))
        self.toast_icon = label()
        self.status = label("", "dim")
        self.status.setWordWrap(True)
        self.status.setMaximumWidth(theme.px(520))
        tl.addWidget(self.toast_icon)
        tl.addWidget(self.status, 1)
        self.toast_action = button("", lambda: self._toast_clicked(), kind="flat")   # 1.3.1 : lien d'un message
        self.toast_action.hide()
        self._toast_fn: Optional[Callable[[], None]] = None
        tl.addWidget(self.toast_action)
        # 1.3.1 (C61) : une erreur reste affichée (bulle plus large, texte entier) : Copier et Fermer
        self.toast_copy = button(t("toast.copy"), self._copy_toast, kind="flat")
        self.toast_copy.hide()
        tl.addWidget(self.toast_copy)
        self.toast_close = icon_button("close", self._hide_toast, t("toast.close"))
        tl.addWidget(self.toast_close)
        self.toast.hide()
        self.grid_editor: Any = None
        self._grid_return: Any = None                     # nom d'onglet, ou page d'origine (B29)
        # 1.5.0-rc.2 (C289) : vues construites à la demande (toutes au démarrage, seulement la vue affichée
        # après un changement d'apparence ; les autres à leur ouverture)
        from .lazy_views import LazyViews
        from .startup import building

        classes = {key: cls for key, _label, _icon, cls in TABS}
        stack = self.stack

        def make(key: str) -> View:
            view = classes[key](stack, self.ctrl, self.loader)
            self._add_page(view)
            building(len(self.views.values()) + 1, len(TABS))        # 1.5.1 (B165) : écran de démarrage, sur Mac
            return view

        self._float_space = 0
        self.views = LazyViews([key for key, *_rest in TABS], make)
        if not lazy:
            self.views.build_all()
        self.player_bar = PlayerBar(central, self.ctrl, self.loader)
        if theme.is_ios():                         # 1.5.0-rc.3 (C299) : lecteur flottant sur le contenu (LiquiDJ)
            self._float_player(central)
        else:
            outer.addWidget(self.player_bar)
        self.setCentralWidget(central)
        self._compact = None
        self._card_lines = None                              # 1.4.1 (C140) : décidé de nouveau
        self._update_compact()

    def _build_sidebar(self) -> QWidget:
        bar = panel(role="sidebar")
        lay = vbox(bar, margins=theme.gap(10), spacing=theme.gap(3))           # 1.5.0-rc.2 (C295) : plus serré
        head = hbox(spacing=theme.px(10))
        head.setContentsMargins(theme.px(6), theme.px(6), 0, 0)
        self.logo = label()
        self.logo.setPixmap(logo_pixmap(theme.px(28), theme.ACCENT))
        head.addWidget(self.logo)
        self.logo_text = label("DJSync", "h2")
        head.addWidget(self.logo_text)
        head.addStretch(1)
        lay.addLayout(head)
        lay.addSpacing(theme.px(12))                         # 1.4.1 (C140) : 18 → 12, place pour les entrées

        # 1.4.1 (C140, socle du volet, D19) : les entrées sont dans une zone qui défile quand la hauteur manque
        # (petit écran, zoom, tâches en cours) au lieu d'être écrasées ; cartes et bas du volet restent visibles.
        from PySide6.QtWidgets import QScrollArea

        area = QScrollArea()
        area.setFrameShape(QFrame.NoFrame)
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        area.setObjectName("navArea")
        inner = QWidget()
        inner.setObjectName("navInner")
        area.viewport().setObjectName("navViewport")
        area.setStyleSheet("#navArea, #navViewport, #navInner { background: transparent; }")
        nav_lay = vbox(inner, spacing=theme.px(3))
        for key, text_key, icon_name in NAV:
            if key == "diagnostic":                       # 1.4.1 (C140) : une entrée, sans sous-entrées
                b = button(t(text_key), lambda: self.open_diagnostic(), kind="nav")
            elif key == "live":                           # 1.5.0-rc.7 (C341)
                b = button(t(text_key), lambda: self._nav_live(), kind="nav")
            else:
                b = button(t(text_key), lambda k=key: self._nav_go(k), kind="nav")
            b.setCheckable(True)
            b.setIcon(qicon(icon_name, 18, theme.DIM))
            b.setIconSize(QSize(theme.px(theme.nav_icon()), theme.px(theme.nav_icon())))
            b._icon_name = icon_name  # type: ignore[attr-defined]
            nav_lay.addWidget(b)
            self._nav[key] = b
        nav_lay.addStretch(1)
        area.setWidget(inner)
        area.setMinimumHeight(theme.px(40))
        from PySide6.QtWidgets import QSizePolicy

        area.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)  # prend la place qui reste, défile sinon
        self.nav_area, self.nav_inner = area, inner
        lay.addWidget(area, 1)
        self.ctrl.on("diag_counts", self._badge)

        # ---- tâches longues (visible depuis tous les onglets) : 1.4.1 (C145), une carte par tâche en cours du
        # registre `ctrl.tasks` (analyse, téléchargements, Doublons, Uniformiser…), qui remplace la carte
        # « Activité ». Les anciens noms désignent les cartes de l'analyse et des téléchargements.
        from .mini_ring import MiniRing
        from .task_strip import TaskStrip

        strip = TaskStrip(self.ctrl.tasks, self._open_task_page)
        self.task_strip = self.an_box = strip
        ana, dl = strip.card("analysis"), strip.card("downloads")
        self.an_title, self.an_open, self.an_stop, self.an_pause = ana.title, ana.open, ana.stop, ana.pause
        self.an_label, self.an_bar, self.an_ring = ana.label, ana.bar, ana.ring
        self.dl_label, self.dl_bar, self.dl_ring = dl.label, dl.bar, dl.ring
        lay.addWidget(strip)

        # ---- clé active + remplissage
        usb = panel()
        self.usb_box = usb
        ul = vbox(usb, margins=theme.px(10), spacing=theme.px(4))
        uh = hbox(spacing=theme.px(6))
        self.usb_icon = icon_label("usb", 14, theme.FAINT)
        uh.addWidget(self.usb_icon)
        self.usb_title = label(t("nav.active_drive").upper(), "section")
        uh.addWidget(self.usb_title, 1)
        self.usb_line = ElidedLabel("", "accent")        # 1.4.1 (C140) : carte en une ligne (nom · libre)
        uh.addWidget(self.usb_line, 1)
        self.usb_line.hide()
        self.eject_btn = icon_button("eject", self.ctrl.eject, t("eject.hint"), size=12)
        self.eject_btn.hide()
        uh.addWidget(self.eject_btn)
        ul.addLayout(uh)
        # 1.5.0-rc.7 (C341) : « Éjecter » écrit, sous la jauge ; l'icône ne sert plus que sur la carte en une ligne
        self.eject_text_btn = button(t("action.eject"), self.ctrl.eject, icon="eject")
        self.eject_text_btn.setToolTip(t("eject.hint"))
        self.eject_text_btn.hide()
        self._usb_head = uh                                 # 1.4.2 (C182) : sa largeur compte pour celle du volet
        self.usb_label = label("", wrap=True)
        self.usb_bar = QProgressBar()
        self.usb_bar.setRange(0, 1000)
        self.usb_bar.setTextVisible(False)
        detail(self.usb_bar)                                # 1.5.0-rc.7 (C353) : jauge : détail
        self.usb_free = metric(label("", "dim", wrap=True))
        for w in (self.usb_label, self.usb_bar, self.usb_free, self.eject_text_btn):
            ul.addWidget(w)
        # 1.4.2 (C182) : carte cliquable (Espace, Sauvegardes, Éjecter) ; replié, l'anneau ouvre le même menu
        self.usb_ring = MiniRing("usb", lambda: self.drive_menu(self.usb_ring))   # B73
        ul.addWidget(self.usb_ring, 0, Qt.AlignHCenter)
        self.usb_ring.hide()
        usb.setCursor(Qt.PointingHandCursor)
        self._usb_click = _ClickFilter(usb, lambda: self.drive_menu(self.usb_box))
        lay.addSpacing(theme.px(6))
        lay.addWidget(usb)
        # 1.5.0 (C276) : les autres bibliothèques détectées, juste dessous : un clic pour basculer
        from .library_switch import LibrarySwitch

        self.lib_switch = LibrarySwitch(self.ctrl)
        lay.addWidget(self.lib_switch)

        # 1.4.2 (C182) : Retours sur la ligne du bas, avec l'Aide (libellé court, détail dans la bulle) et Réduire
        self.feedback_btn = button(t("tab.feedback"), lambda: self.show_view("feedback"), kind="nav")
        self.feedback_btn.setCheckable(True)
        self.feedback_btn.setIcon(qicon("chat", 18, theme.DIM))
        self.feedback_btn.setIconSize(QSize(theme.px(theme.nav_icon()), theme.px(theme.nav_icon())))
        self.feedback_btn._icon_name = "chat"  # type: ignore[attr-defined]
        self.help_btn = button("", self.open_help, kind="nav")          # C182 : icône « ? » seule (largeur du volet)
        self.help_btn.setIcon(qicon("help", 18, theme.DIM))
        self.help_btn.setIconSize(QSize(theme.px(theme.nav_icon()), theme.px(theme.nav_icon())))
        self.help_btn.setToolTip(t("help.button") + " (F1)")
        lay.addSpacing(theme.px(4))
        lay.addWidget(self.feedback_btn)                  # 1.5.0-rc.7 (C342) : « Signaler / proposer » sur sa ligne
        # 1.2.0-rc.4 (B09) : la barre se replie seule quand la fenêtre est étroite ; ce bouton la
        # déplie ou la replie à la demande (choix retenu dans les réglages).
        self.fold_btn = button("", self._toggle_sidebar, kind="nav")
        self.fold_btn.setIconSize(QSize(theme.px(theme.nav_icon()), theme.px(theme.nav_icon())))
        # 1.4.1 (C140, socle) : Aide et Réduire sur une ligne (l'une sous l'autre en volet replié, faute de largeur)
        from PySide6.QtWidgets import QBoxLayout

        self.bottom_row = QBoxLayout(QBoxLayout.LeftToRight)
        self.bottom_row.setSpacing(theme.px(3))
        self.bottom_row.addWidget(self.help_btn)
        self.bottom_row.addStretch(1)
        self.bottom_row.addWidget(self.fold_btn)
        lay.addLayout(self.bottom_row)
        return bar

    # ------------------------------------------------------- 1.5.0-rc.3 (C299) : lecteur flottant (LiquiDJ)
    FLOAT_MARGIN = 14                       # écart de la capsule aux bords (pixels à 100 %)
    FLOAT_BOTTOM = 12

    def _float_player(self, central: QWidget) -> None:
        """La capsule du lecteur flotte au-dessus du bas des pages, contenu flouté derrière (verre) ; chaque page
        garde en bas la place de la capsule (rien n'est caché dessous), sauf la table de la Bibliothèque qui défile
        sous la capsule avec une marge de fin de liste (on peut toujours amener la dernière ligne au-dessus)."""
        from PySide6.QtCore import QEvent, QObject

        bar = self.player_bar
        bar.layout().setContentsMargins(0, 0, 0, 0)
        bar.box.set_source(self.stack, radius=theme.px(26))        # 1.5.0-rc.5 (C314) : capsule de la maquette
        dark = theme.luminance(theme.BG) < 0.5
        from PySide6.QtGui import QColor

        bar.box.tint_top = QColor(theme.BG)
        bar.box.tint_bottom = QColor(theme.BG)
        bar.box.tint_top.setAlpha(38 if dark else 60)            # 1.5.0-rc.7 (C339) : comme iOS, juste de quoi lire
        bar.box.tint_bottom.setAlpha(64 if dark else 90)
        bar.box.lens = theme.px(18)                              # C339 : fond déformé près du bord, reflets
        bar.box.rim = QColor(255, 255, 255, 36) if dark else QColor(0, 0, 0, 30)
        bar.box.sheen = QColor(255, 255, 255, 56) if dark else QColor(255, 255, 255, 200)     # C314 : reflet du verre
        bar.box.base_tints = (QColor(bar.box.tint_top), QColor(bar.box.tint_bottom))   # C320 : teinte de la pochette
        bar.apply_cover_tint()
        bar.on_idle_changed = self._place_player                  # 1.5.0-rc.7 (C345)
        self._float_space = bar.full_height() + theme.px(self.FLOAT_BOTTOM) + theme.px(6)

        class _Follow(QObject):
            def eventFilter(self_, _obj: Any, e: Any) -> bool:  # noqa: N802,N805 (API Qt)
                if e.type() == QEvent.Resize:
                    self._place_player()
                return False

        self._float_follow = _Follow(central)
        central.installEventFilter(self._float_follow)
        self.stack.installEventFilter(self._float_follow)            # volet replié ou déplié
        from .liquid import StickyTops

        self._sticky = StickyTops(self, central, self.stack)        # 1.5.0-rc.4 (C305) : haut de page collé
        for i in range(self.stack.count()):
            self._reserve_float(self.stack.widget(i))
        bar.raise_()
        QTimer.singleShot(0, self._place_player)

    def _add_page(self, page: Any) -> None:
        """Ajoute une page à la pile. 1.5.1 (C354) : place du lecteur flottant gardée ici, sans le signal `widgetAdded`
        de Qt, absent de Qt 6.7 (version Mac Intel)."""
        self.stack.addWidget(page)
        self._reserve_float(page)

    def _reserve_float(self, page: Any) -> None:
        """Bas d'une page sous la capsule. 1.5.0-rc.4 (C304) : les listes de toutes les pages défilent sous la capsule
        (marge de fin de liste) ; une page sans liste en bas garde la place de la capsule (ui/liquid.py)."""
        space = self._float_space
        if page is None or not space or page.property("floatReserved"):
            return
        page.setProperty("floatReserved", True)
        sticky = getattr(self, "_sticky", None)
        if sticky is not None:
            sticky.adopt(page)                                       # C305 : haut collé, en verre
        if hasattr(page, "float_under"):
            page.float_under(space)
            return
        from .liquid import reserve

        reserve(page, space)

    def _place_player(self) -> None:
        bar = getattr(self, "player_bar", None)
        if bar is None or not self._float_space:
            return
        try:
            central = bar.parentWidget()
            top_left = self.stack.mapTo(central, self.stack.rect().topLeft())
            m = theme.px(self.FLOAT_MARGIN)
            h = bar.sizeHint().height()
            bar.setGeometry(top_left.x() + m, central.height() - h - theme.px(self.FLOAT_BOTTOM),
                            max(theme.px(300), self.stack.width() - 2 * m), h)
            bar.box.refresh()
        except RuntimeError:
            pass

    def _toggle_sidebar(self) -> None:
        s = self.ctrl.settings
        s.sidebar_compact = "off" if self._compact else "on"
        try:
            s.save()
        except OSError:
            log.debug("Ignored error in _toggle_sidebar", exc_info=True)  # 1.4.3 (A3-4)
        self._compact = None
        self._update_compact()

    def rebuild_ui(self) -> None:
        """Reconstruit toute l'interface (changement de langue, de couleur, de style, de fond ou de zoom), sans
        redémarrer. La clé, la file de téléchargements et la lecture en cours sont conservées (contrôleur).
        1.5.0-rc.2 (C289, C291) : un voile « Application… » s'affiche d'abord ; l'ancienne interface n'est plus
        redessinée (elle part) ; seule la vue affichée est reconstruite, les autres à leur première ouverture."""
        current = self._current or "home"
        self._veil(True)
        self._app_filters(False)                     # 1.5.0-rc.4 (C310)
        try:
            i18n.set_language(self.ctrl.settings.language)
            theme.apply_style(getattr(self.ctrl.settings, "ui_style", theme.DEFAULT_STYLE))   # 1.5.0 (C267)
            theme.apply_background(getattr(self.ctrl.settings, "background", "default"),
                                   getattr(self.ctrl.settings, "brightness", "dark"))
            theme.apply_palette(self.ctrl.settings.theme)
            self._veil(True)                         # 1.5.0-rc.6 (B153) : voile repeint dans la nouvelle couleur
            from .widgets import InfoDot, set_tooltips_enabled

            InfoDot.close_any()
            set_tooltips_enabled(getattr(self.ctrl.settings, "show_tooltips", True))   # 1.4.4 (C219)
            self.ctrl.reset_listeners(self._listener_mark)
            old = self.centralWidget()
            if old is not None:
                # 1.5.0-rc.4 (C310) : détruite sur place, sans takeCentralWidget (qui la détachait d'abord en fenêtre
                # cachée : toute l'arborescence repassait par le style, ≈ 90 ms dans le cloud)
                old.hide()
                old.deleteLater()
                # C289 : détruite tout de suite quand on n'est pas dans un clic de cette interface (Qt s'en charge
                # sinon au retour dans la boucle) : la feuille de style ne repasse plus sur l'ancienne interface
                QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self._sync_popup_glass()
            self._apply_theme()
            self._nav = {}
            self._build(lazy=True)
            QTimer.singleShot(0, self._name_buttons)                 # 1.4.3 (A2-20)
            self._remember_built()
            if getattr(self, "_icon_accent", None) != theme.ACCENT:      # 1.5.0-rc.6 (B153) : seulement si elle change
                self._icon_accent = theme.ACCENT
                self.setWindowIcon(QIcon(logo_pixmap(64, theme.ACCENT)))
            self.show_view(current)
            self._drive_changed()
            self._badge()
            self._analysis_changed()
        finally:
            self._app_filters(True)
            self._veil(False)

    def _sync_popup_glass(self) -> None:
        """1.5.0-rc.4 (C310, B148) : le filtre des menus en verre n'écoute l'application qu'en Liquid (il voyait passer
        chaque évènement de l'app, dans tous les styles)."""
        want = theme.is_ios()
        if want != self._popup_glass_on:
            if want and not self._filters_off:
                self.qapp.installEventFilter(self._popup_glass)
            elif not want:
                self.qapp.removeEventFilter(self._popup_glass)
            self._popup_glass_on = want

    _filters_off = False

    def _app_filters(self, on: bool) -> None:
        """1.5.0-rc.4 (C310) : filtres d'évènements de l'application (molette du zoom, menus en verre) retirés pendant
        une reconstruction : des dizaines de milliers d'évènements ne repassent plus par Python."""
        from . import zoom as _zoom

        self._filters_off = not on
        filters = [getattr(_zoom._AppFilter, "_instance", None)]
        if getattr(self, "_popup_glass_on", False):
            filters.append(self._popup_glass)
        for flt in filters:
            if flt is not None:
                (self.qapp.installEventFilter if on else self.qapp.removeEventFilter)(flt)

    def _soon(self, fn: Callable[[], None]) -> None:
        """1.5.0-rc.2 (C289) : une reconstruction demandée par un évènement part au prochain tour de boucle
        (plusieurs demandes rapprochées n'en font qu'une) ; le voile s'affiche tout de suite."""
        pending = getattr(self, "_soon_fns", None)
        if pending is None:
            pending = self._soon_fns = []
        if fn == self.rebuild_ui and self.restyle in pending:
            pending.remove(self.restyle)
        if fn == self.restyle and self.rebuild_ui in pending:
            return
        if fn not in pending:
            pending.append(fn)
        if len(pending) == 1 and fn == pending[0]:
            if fn == self.rebuild_ui or self._restyle_needs_rebuild():
                self._veil(True)
            QTimer.singleShot(0, self._run_soon)

    def _run_soon(self) -> None:
        fns, self._soon_fns = list(getattr(self, "_soon_fns", None) or []), []
        try:
            for fn in fns:
                fn()
        finally:
            self._veil(False)

    def _look_key(self) -> tuple:
        s = self.ctrl.settings
        return (getattr(s, "ui_style", ""), getattr(s, "background", ""), getattr(s, "brightness", ""), s.theme,
                s.zoom, s.language)

    def _restyle_needs_rebuild(self) -> bool:
        return self._look_key() != getattr(self, "_built_key", None)

    def _window_chrome(self) -> None:
        """1.5.0-rc.2 (C299) : barre de titre native accordée au style (Windows 11)."""
        from .glass import apply_window_chrome

        # 1.5.0-rc.6 (B153) : cadre Windows réappliqué seulement s'il change (sinon la barre de titre se redessinait et
        # tremblait à chaque changement de couleur)
        want = (theme.CURRENT_STYLE == "ios", theme.luminance(theme.BG) < 0.5)
        if getattr(self, "_chrome_applied", None) == want:
            return
        if apply_window_chrome(self, theme.CURRENT_STYLE, want[1]):
            self._chrome_applied = want

    def _remember_built(self) -> None:
        self._built_accent = theme.ACCENT          # 1.3.0-rc.4 (B23)
        self._built_background = (theme.CURRENT_BACKGROUND, theme.CURRENT_BRIGHTNESS,
                                  theme.CURRENT_STYLE)      # 1.4.3 (C53), C238, 1.5.0 (C267)
        self._built_zoom = self.ctrl.settings.zoom          # 1.5.0-rc.2 (C291)
        self._built_key = self._look_key()
        if not os.environ.get("PYTEST_CURRENT_TEST") or os.environ.get("DJSYNC_HOME"):
            from .startup import write_look

            write_look()                                         # 1.5.0-rc.4 (C311) : couleurs du prochain écran
        try:
            self._window_chrome()
        except Exception:  # noqa: BLE001
            log.debug("window chrome", exc_info=True)

    def _apply_theme(self) -> None:
        """Feuille de style et police de l'application. 1.5.0-rc.2 (C289) : le filtre de la molette (zoom) est
        retiré le temps que Qt repasse sur chaque widget (≈ 120 000 appels Python évités)."""
        from . import zoom as _zoom

        flt = None if self._filters_off else getattr(_zoom._AppFilter, "_instance", None)
        if flt is not None:
            self.qapp.removeEventFilter(flt)
        try:
            theme.apply(self.qapp, self.ctrl.settings.zoom)
        finally:
            if flt is not None:
                self.qapp.installEventFilter(flt)
        from . import motion

        motion._sync_qt_effects()                       # 1.5.0-rc.5 (C315) : menus qui glissent (fondu en Liquid)

    def _veil(self, on: bool) -> None:
        """1.5.0-rc.2 (C289) : voile « Application… » (logo et texte) pendant que l'interface se refait."""
        veil = getattr(self, "_veil_w", None)
        if not on:
            if veil is not None:
                try:
                    veil.hide()
                except RuntimeError:
                    pass
            return
        if not self.isVisible():
            return
        if veil is None:
            from PySide6.QtWidgets import QLabel

            veil = self._veil_w = QFrame(self)
            veil.setObjectName("busyVeil")
            lay = vbox(veil, spacing=theme.px(10))
            lay.addStretch(1)
            veil._logo = QLabel()                              # type: ignore[attr-defined]
            veil._logo.setAlignment(Qt.AlignCenter)            # type: ignore[attr-defined]
            lay.addWidget(veil._logo)                          # type: ignore[attr-defined]
            veil._text = QLabel()                              # type: ignore[attr-defined]
            veil._text.setAlignment(Qt.AlignCenter)            # type: ignore[attr-defined]
            lay.addWidget(veil._text)                          # type: ignore[attr-defined]
            lay.addStretch(1)
        veil.setStyleSheet(f"QFrame#busyVeil {{ background: {theme.BG}; }} "
                           f"QLabel {{ background: transparent; color: {theme.DIM}; font-size: {theme.font_pt(1):.1f}pt; }}")
        veil._logo.setPixmap(logo_pixmap(theme.px(48), theme.ACCENT))   # type: ignore[attr-defined]
        veil._text.setText(t("app.applying"))                            # type: ignore[attr-defined]
        veil.setGeometry(self.rect())
        veil.show()
        veil.raise_()
        page = getattr(self, "_welcome_page", None)            # l'accueil reste devant (il se redessine seul)
        if page is not None:
            try:
                page.raise_()
            except RuntimeError:
                pass
        veil.repaint()

    def restyle(self) -> None:
        """Couleur d'accent, style, fond, zoom ou barre latérale changés. 1.5.0-rc.2 (C291) : le zoom passe lui
        aussi par la reconstruction rapide (vue affichée seulement) : repasser la feuille de style sur toutes les
        vues prenait plus d'une seconde."""
        s = self.ctrl.settings
        theme.apply_style(getattr(s, "ui_style", theme.DEFAULT_STYLE))                  # 1.5.0 (C267)
        theme.apply_background(getattr(s, "background", "default"), getattr(s, "brightness", "dark"))
        theme.apply_palette(s.theme)
        now = (theme.CURRENT_BACKGROUND, theme.CURRENT_BRIGHTNESS, theme.CURRENT_STYLE)
        if theme.ACCENT != getattr(self, "_built_accent", theme.ACCENT) or \
                now != getattr(self, "_built_background", now) or \
                s.zoom != getattr(self, "_built_zoom", s.zoom):
            # 1.3.0-rc.4 (B23) : nouvelle couleur -> les vues sont reconstruites, comme pour un changement de
            # langue. Icônes, pastilles, formes d'onde, logo… sont dessinés à leur création dans la couleur du
            # moment : les reprendre une à une en oubliait (Outils de l'Accueil).
            self.rebuild_ui()
            return
        self._compact = None                                 # barre latérale seulement
        self._update_compact()
        if self._current:
            self.show_view(self._current)

    def _analysis_changed(self) -> None:
        """Bandeau des tâches du volet (1.4.1, C145 ; avant : carte « Activité », 1.2.1 C21)."""
        strip = getattr(self, "task_strip", None)
        if strip is not None:
            strip.refresh(bool(self._compact), getattr(self, "_card_margin", None))
            if not getattr(self, "_fitting", False):
                QTimer.singleShot(0, self._fit_sidebar)      # C140 : une carte de plus ou de moins

    def _open_task_page(self, key: str) -> None:
        """→ d'une tâche du volet : une vue (Téléchargements…), la page Uniformiser en cours, ou un outil du
        Diagnostic (la page encore ouverte revient telle quelle, B63)."""
        if key in self.views:
            self.show_view(key)
            return
        page = getattr(self, "uniformize_page", None)
        if key == "uniformize" and page is not None and page.winfo_exists():
            self._show_page(page)
            return
        if key == "transfer":                                       # 1.4.2 (C23)
            self.open_transfer()
            return
        self.open_diagnostic(key)

    # --------------------------------------------------------------- barre repliable
    def _update_compact(self) -> None:
        width = self.width() if self.isVisible() else DEFAULT_W
        mode = self.ctrl.settings.sidebar_compact
        compact = mode == "on" or (mode == "auto" and width < COMPACT_BELOW)
        if compact == self._compact:
            return
        self._compact = compact
        self._compact_small = False                                 # C182 : décidé de nouveau (_fit_sidebar)
        labels = {k: l for k, l, _i in NAV}
        # 1.4.0-rc.3 (B70) : en volet replié, boutons carrés centrés (le fond suivait la marge du mode large)
        square = "padding: 0px; text-align: center;" if compact else ""
        # 1.4.0-rc.6 (B94) : volet replié borné : jamais plus petit qu'à 100 % (à 80 %, anneaux coupés et
        # boutons écrasés), marges refaites au zoom courant (elles restaient celles du lancement)
        cpx = (lambda n: max(int(n), theme.px(n))) if compact else theme.px
        side = cpx(SIDEBAR_COMPACT - 12)               # 1.4.0-rc.4 (B76) : un peu plus d'air entre les icônes
        for key, b in self._nav.items():
            b.setText("" if compact else self._nav_text(key, labels[key]))
            b.setToolTip(t(labels[key]) if compact else "")
            b.setStyleSheet(square)
            b.setFixedHeight(side) if compact else b.setMinimumHeight(0)
            b.setMaximumHeight(side if compact else 16777215)
            icon = cpx(20 if compact else 18)                       # 1.4.0-rc.5 (C161) : un peu plus gros replié
            b.setIconSize(QSize(icon, icon))
        self.feedback_btn.setStyleSheet(square)
        for b in (self.help_btn, self.fold_btn):                       # icônes seules : toujours centrées
            b.setStyleSheet("padding: 0px; text-align: center;")
            # 1.4.2 (B104) : replié, même taille et même centrage que les icônes du haut (la largeur minimale
            # dépassait de 8 px la place du volet : « ? » et la flèche étaient poussés à droite)
            b.setMinimumWidth(0 if compact else cpx(SIDEBAR_COMPACT - 12))
        for b in (self.feedback_btn, self.help_btn, self.fold_btn):
            if compact:
                b.setFixedHeight(side)
            else:
                b.setMinimumHeight(0)
                b.setMaximumHeight(16777215)
        self.feedback_btn.setText("" if compact else t("tab.feedback"))
        self.feedback_btn.setToolTip(t("tab.feedback") if compact else "")
        from PySide6.QtWidgets import QBoxLayout

        self.bottom_row.setDirection(QBoxLayout.TopToBottom if compact else QBoxLayout.LeftToRight)
        from .mini_ring import ring_px

        margin, card = cpx(10), cpx(1 if compact else 10)
        self.sidebar.layout().setContentsMargins(margin, margin, margin, margin)
        # C140 : volet replié, pas de barre de défilement (elle mangerait la largeur des icônes) : molette seule
        self.nav_area.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff if compact else Qt.ScrollBarAsNeeded)
        self.usb_ring.rescale()
        self.task_strip.rescale()                                          # 1.4.1 (C145) : un anneau par carte
        # largeur : au moins un anneau dans sa carte, avec les marges (jamais coupé)
        width = max(cpx(SIDEBAR_COMPACT), ring_px() + 2 * (margin + card))
        self.help_btn.setText("")                                        # C182 : « ? » seul, détail dans la bulle
        if not compact:          # au moins le plus long libellé (langue, zoom), et la ligne du bas (C182)
            bottom = sum(max(b.sizeHint().width(), b.minimumWidth())
                         for b in (self.help_btn, self.fold_btn)) \
                + self.bottom_row.spacing() + 2 * margin
            head = self.usb_icon.sizeHint().width() + self.usb_title.sizeHint().width() \
                + self.eject_btn.sizeHint().width() + 2 * self._usb_head.spacing() + 2 * (margin + cpx(10))
            width = max([theme.px(SIDEBAR_WIDTH), bottom, head]
                        + [b.sizeHint().width() + theme.px(24) for b in self._nav.values()]
                        + [self.feedback_btn.sizeHint().width() + 2 * margin])
        self.sidebar.setFixedWidth(width)
        self.logo_text.setVisible(not compact)
        self.fold_btn.setIcon(qicon("go" if compact else "back", 18, theme.DIM))
        self.fold_btn.setText("")                                       # C140 : icône seule, à droite de l'Aide
        self.fold_btn.setToolTip(t("nav.expand") if compact else t("nav.collapse"))
        self.fold_btn.setAccessibleName(t("nav.expand") if compact else t("nav.collapse"))
        for w in (self.usb_title, self.usb_label, self.usb_free, self.usb_icon):
            w.setVisible(not compact)
        if compact:
            self.usb_line.hide()
        self.usb_ring.setVisible(compact)                                  # B73
        self.usb_box.layout().setContentsMargins(*([card] * 4))                            # C161
        self._card_margin = card                                           # C145 : cartes des tâches
        # C140 : les entrées gardent leur hauteur dans la zone qui défile (jamais écrasées)
        self.nav_inner.setMinimumHeight(self.nav_inner.layout().sizeHint().height())
        self._analysis_changed()
        self._drive_changed()
        self._badge()

    # ------------------------------------------------- 1.4.1 (C140, D19) : socle du volet
    def _sidebar_need(self) -> int:
        """Hauteur que demanderait le volet avec toutes ses entrées et les cartes entières."""
        lay = self.sidebar.layout()
        m = lay.contentsMargins()
        width = max(1, self.sidebar.width() - m.left() - m.right())
        total, items = m.top() + m.bottom(), 0
        for i in range(lay.count()):
            item = lay.itemAt(i)
            w = item.widget()
            if w is not None and w.isHidden():
                continue
            if w is self.nav_area:
                h = self.nav_inner.sizeHint().height()
            elif item.hasHeightForWidth():
                h = item.heightForWidth(width)
            else:
                h = item.sizeHint().height()
            total += h
            items += 1
        return total + lay.spacing() * max(0, items - 1)

    def _fit_sidebar(self) -> None:
        """Cartes des tâches et de la bibliothèque en une ligne quand la hauteur manque (détail dans la
        bulle) ; la zone des entrées défile ensuite si cela ne suffit pas. La décision ne dépend que de la
        hauteur demandée par les cartes entières : aucun aller-retour d'un mode à l'autre."""
        if getattr(self, "_fitting", False) or not self._nav or self._compact is None:
            return
        self._fitting = True
        try:
            line = False
            if not self._compact:
                self._set_card_lines(False)
                line = self._sidebar_need() > self.sidebar.height()
            self._set_card_lines(line)
            # 1.4.2 (C182) : volet replié, icônes réduites quand la hauteur manque (petit écran, fort zoom)
            small = False
            if self._compact:
                self._set_compact_small(False)
                small = self._sidebar_need() > self.sidebar.height()
            self._set_compact_small(small)
        except RuntimeError:                       # 1.5.1 (C354) : fenêtre fermée entre-temps (Qt 6.7 appelle quand même)
            log.debug("Sidebar gone in _fit_sidebar", exc_info=True)
        finally:
            self._fitting = False

    def _set_compact_small(self, small: bool) -> None:
        if small == getattr(self, "_compact_small", False):
            return
        self._compact_small = small
        if not self._compact:
            return
        cpx = lambda n: max(int(n), theme.px(n))          # noqa: E731 (comme dans _update_compact)
        side, icon = (cpx(34), cpx(16)) if small else (cpx(SIDEBAR_COMPACT - 12), cpx(20))
        for b in self._nav.values():
            b.setFixedHeight(side)
            b.setIconSize(QSize(icon, icon))
        for b in (self.feedback_btn, self.help_btn, self.fold_btn):     # 1.4.2 (B104) : même taille qu'en haut
            b.setFixedHeight(side)
        self.nav_inner.setMinimumHeight(self.nav_inner.layout().sizeHint().height())
        self._relayout_sidebar()

    @property
    def compact_small(self) -> bool:
        return bool(self._compact and getattr(self, "_compact_small", False))

    def _set_card_lines(self, line: bool) -> None:
        if line == getattr(self, "_card_lines", None):
            return
        self._card_lines = line
        self.task_strip.refresh(line=line)
        self._drive_changed()
        self._relayout_sidebar()
        QTimer.singleShot(0, self._relayout_sidebar)

    def _relayout_sidebar(self) -> None:
        """Tailles gardées en cache par Qt après le passage d'une forme de carte à l'autre : à refaire, sinon
        les cartes gardent la hauteur de leur forme entière."""
        try:
            for w in list(self.task_strip.cards.values()) + [self.task_strip.inner, self.task_strip, self.usb_box]:
                if w.layout() is not None:
                    w.layout().invalidate()
                w.updateGeometry()
            self.sidebar.layout().invalidate()
            self.sidebar.layout().activate()
        except RuntimeError:                       # interface reconstruite entre-temps
            pass

    @property
    def card_lines(self) -> bool:
        return bool(getattr(self, "_card_lines", False))

    def resizeEvent(self, e: Any) -> None:     # noqa: N802
        super().resizeEvent(e)
        if getattr(self, "toast", None) is not None:
            self._place_toast()
            QTimer.singleShot(0, self._place_toast)          # 1.4.2 (A2-5) : après la mise en page
        if self._nav:
            self._update_compact()
            QTimer.singleShot(0, self._fit_sidebar)          # C140 : après la mise en page de la fenêtre

    # --------------------------------------------------------------------- navigation
    def _nav_text(self, key: str, text_key: str) -> str:
        text = t(text_key).replace("&", "&&")          # « & » affiché tel quel (pas de raccourci Qt)
        if key == "downloads" and self.ctrl.active_jobs:
            text += f"  ({self.ctrl.active_jobs})"
        if key == "diagnostic":
            n = self.diag_total()
            if n:
                text += f"  ({n})"
        return text

    def diag_total(self) -> Optional[int]:
        """1.4.1 (C140) : somme des compteurs déjà connus du Diagnostic (None si aucun) ; jamais de calcul
        lancé pour ce chiffre."""
        # 1.4.2 (A2-15) : seulement ce qui demande d'agir (introuvables, doublons, qualité) ; les sons
        # « à uniformiser » gonflaient le chiffre (12 sur 11 sons)
        try:
            counts = self.ctrl.diag_counts
            known = [counts.get(k) for k in DIAG_ALERTS if counts.get(k) is not None]
        except Exception:  # noqa: BLE001
            log.debug("Handled error in diag_total", exc_info=True)  # 1.4.3 (A3-4)
            return None
        return sum(known) if known else None

    def show_view(self, key: str) -> None:
        if key not in self.views:
            return
        from ..core.usage import count

        count("view." + key)                                     # 1.4.5 (C249) : compteurs locaux
        if self._current == "settings" and key != "settings" and not self._settings_ok(lambda: self.show_view(key)):
            return
        if self._current and self._current != key:
            self._previous = self._current                     # capture d'écran de l'onglet Retours
        self._current = key
        if key in ("search", "hq", "import") and getattr(self.ctrl.settings, "search_tab", "") != key:
            self.ctrl.settings.search_tab = key            # 1.4.3 (C202) : enregistré avec les autres réglages
            try:
                self.ctrl.settings.save()
            except Exception:  # noqa: BLE001
                log.debug("search tab not saved", exc_info=True)
        self._check_nav(nav_key(key))                       # 1.4.2 (C182) : Haute qualité, Lien -> Rechercher
        self.stack.setCurrentWidget(self.views[key])
        self._reveal_nav(nav_key(key) or key)
        self.views[key].on_show()
        self._badge()

    def _check_nav(self, entry: Optional[str]) -> None:
        """Coche l'entrée du volet `entry` (une seule à la fois ; Retours est sur la ligne du bas)."""
        self._nav_entry = entry
        for k, b in list(self._nav.items()) + [("feedback", self.feedback_btn)]:
            active = k == entry
            try:
                b.setChecked(active)
                b.setIcon(qicon(b._icon_name, 18, theme.nav_active_icon() if active else theme.DIM))  # type: ignore[attr-defined]
            except RuntimeError:                       # ancienne interface (changement de langue)
                pass

    def _nav_go(self, key: str) -> None:
        """1.4.3 (C202) : « Rechercher » rouvre le dernier onglet utilisé (Recherche, Haute qualité ou Lien)."""
        if key == "search":
            last = getattr(self.ctrl.settings, "search_tab", "search")
            key = last if last in self.views else "search"
        self.show_view(key)

    def _nav_live(self) -> None:
        """1.5.0-rc.7 (C341) : « Mode live » du volet ; l'entrée garde son état si la page ne s'ouvre pas."""
        self._check_nav(self._nav_entry)
        self.open_live()

    def go(self, key: str) -> None:
        """1.4.2 (C182) : une page par son nom (raccourcis Ctrl+chiffre) ; « diagnostic » ouvre ses pages."""
        if key == "diagnostic":
            self.open_diagnostic()
        else:
            self.show_view(key)

    @property
    def current(self) -> Optional[str]:
        return self._current

    def _badge(self) -> None:
        if "diagnostic" in self._nav:                      # 1.4.1 (C140) : compteur aussi dans la bulle (replié)
            n = self.diag_total()
            tip = t("nav.diagnostic") + (f" ({n})" if n else "")
            try:
                self._nav["diagnostic"].setToolTip(tip if self._compact else "")
            except RuntimeError:                           # ancienne interface (changement de langue)
                return
        if self._compact or "downloads" not in self._nav:
            return
        from . import motion

        for key, text_key in (("downloads", "nav.downloads"), ("diagnostic", "nav.diagnostic")):
            b = self._nav[key]
            text = self._nav_text(key, text_key)
            if text != b.text():
                if b.text():                                   # 1.5.0 (C269) : compteur changé : bref flash
                    motion.flash_text(b, theme.ACCENT, theme.TEXT if b.isChecked() else theme.DIM)
                b.setText(text)

    def _drive_changed(self) -> None:
        drive = self.ctrl.drive
        show_bar = False
        local = bool(getattr(drive, "is_local", False))
        self.usb_icon.setPixmap(qicon("computer" if local else "usb", 14, theme.FAINT)
                                .pixmap(QSize(theme.px(14), theme.px(14))))
        if drive:
            # 1.2.0-rc.4 (B06) : le nom de la bibliothèque du PC suit la langue de l'interface
            self.usb_label.setText(t("local.name") if local else (drive.label or str(drive.root)))
            self.usb_label.setProperty("role", "accent")
            try:
                from .ctrl.library_ops import existing_parent

                usage = shutil.disk_usage(existing_parent(drive.root))
                used = 1 - usage.free / max(usage.total, 1)
                from . import motion

                motion.glide(self.usb_bar, int(used * 1000))          # 1.5.0 (C269) : la jauge glisse
                self.usb_free.setText(t("nav.free_space", free=human_size(usage.free), total=human_size(usage.total)))
                show_bar = True
            except OSError:
                self.usb_free.setText("")
        elif self.ctrl.drives or self.ctrl.local is not None:
            self.usb_label.setText(t("nav.drive_not_connected"))
            self.usb_label.setProperty("role", "warn")
        else:
            self.usb_label.setText(t("nav.no_drive"))
            self.usb_label.setProperty("role", "dim")
        restyle(self.usb_label)
        line = self.card_lines and not self._compact                     # 1.4.1 (C140) : carte en une ligne
        self.usb_title.setVisible(not self._compact and not line)
        self.usb_label.setVisible(not self._compact and not line)
        self.usb_line.setVisible(line)
        if line:
            free = self.usb_free.text() if show_bar else ""
            self.usb_line.setText(self.usb_label.text() + (f"  ·  {free}" if free else ""))
            self.usb_line.setProperty("role", self.usb_label.property("role"))
            restyle(self.usb_line)
        can_eject = bool(drive) and not local and not self._compact
        self.eject_btn.setVisible(can_eject and line)
        self.eject_text_btn.setVisible(can_eject and not line)
        self.usb_bar.setVisible(show_bar and not self._compact and not line)
        self.usb_free.setVisible(show_bar and not self._compact and not line)
        self.usb_box.setToolTip(str(drive) if drive else self.usb_label.text())
        tip = self.usb_label.text() + (f" · {self.usb_free.text()}" if show_bar else "")      # B73
        if line:
            self.usb_box.setToolTip(tip)
        self.usb_ring.set(self.usb_bar.value() / 1000 if show_bar else 0.0,
                          "computer" if local else "usb", tip)
        switch = getattr(self, "lib_switch", None)
        if switch is not None:                          # 1.5.0 (C276)
            try:
                switch.refresh(bool(self._compact))
            except RuntimeError:                        # volet reconstruit
                pass
        for key in ("search", "hq"):                   # 1.4.1 (C133) : la page Haute qualité aussi
            view = self.views.get(key)
            if view is not None:
                view.refresh_duplicates()

    def _library_changed(self) -> None:
        search = self.views.get("search")
        if search is not None:
            search.refresh_duplicates()
        self._drive_changed()

    # ------------------------------------------------------------------- raccourcis
    def _typing(self) -> bool:
        return isinstance(self.qapp.focusWidget(), (QLineEdit, QPlainTextEdit))

    def _shortcut(self, seq: Any, fn: Any) -> None:
        sc = QShortcut(QKeySequence(seq), self)
        sc.setContext(Qt.ApplicationShortcut)
        sc.activated.connect(fn)

    def _bind_shortcuts(self) -> None:
        for key, i in SHORTCUT_KEYS.items():                 # 1.4.2 (C182) : attachés aux pages
            self._shortcut(f"Ctrl+{i}", lambda k=key: self.go(k))
        self._shortcut("Ctrl+K", self.focus_omnibar)
        self._shortcut("Ctrl+F", self._focus_filter)
        self._shortcut("Ctrl+,", lambda: self.show_view("settings"))
        self._shortcut("F1", self.open_help)
        from .zoom import ZoomKeys

        self.zoom_keys = ZoomKeys(self)                 # 1.4.0 (C102) : Ctrl/Cmd +, −, 0 et Ctrl/Cmd + molette
        self._shortcut("Ctrl+Right", self.ctrl.play_next)
        self._shortcut("Ctrl+Left", self.ctrl.play_previous)
        sc = QShortcut(QKeySequence(Qt.Key_Space), self)
        sc.activated.connect(self._space)
        # 1.2.0-rc.4 (B07) : touches multimédia du clavier quand DJSync est au premier plan (sur Mac,
        # F7-F9 sont pris par le système tant qu'une autre app joue du son).
        for key, fn in ((Qt.Key_MediaTogglePlayPause, self.ctrl.toggle_play), (Qt.Key_MediaPlay, self.ctrl.toggle_play),
                        (Qt.Key_MediaPause, self.ctrl.toggle_play), (Qt.Key_MediaNext, self.ctrl.play_next),
                        (Qt.Key_MediaPrevious, self.ctrl.play_previous)):
            self._shortcut(key, fn)

    def _space(self) -> None:
        """1.4.3 (A2-19) : Espace = lecture, sauf sur un bouton, une case ou une liste déroulante, qu'il
        active comme partout ailleurs."""
        from PySide6.QtWidgets import QAbstractButton, QComboBox

        focus = self.qapp.focusWidget()
        if isinstance(focus, QAbstractButton) and focus.isEnabled() and focus.isVisible():
            focus.animateClick()
            return
        if isinstance(focus, QComboBox) and focus.isEnabled() and focus.isVisible():
            focus.showPopup()
            return
        if not self._typing():
            self.ctrl.toggle_play()

    def focus_omnibar(self) -> None:
        self.show_view("home")
        self.views["home"].focus_omnibar()

    def _focus_filter(self) -> None:
        view = self.views.get(self._current or "")
        if view is not None:
            view.focus_filter()

    # ----------------------------------------------------------- éditeur de grille : une page
    def open_grid_editor(self, track: Any, run: Any = None) -> None:
        """Ouvre la page « Grille de temps » dans la zone de contenu. Changer d'onglet la cache sans la
        fermer : la rouvrir pour le même son retrouve les modifications en cours."""
        from .grid_editor import GridEditor

        ed = self.grid_editor
        back = None
        if ed is not None and ed.winfo_exists():
            if run is not None and ed.run is run:             # 1.5.0-rc.7 (C331) : son suivant, même page d'origine
                back = self._grid_return
            if run is None and ed.track.content_id == track.content_id:
                self._show_page(ed)
                return
            if ed.is_dirty():                 # 1.3.0 : modifications en cours -> on demande d'abord
                self._show_page(ed)
                ed._on_close = lambda: (self._grid_closed(), self.open_grid_editor(track, run))
                ed.close()
                return
            ed._on_close = None
            ed.close()
            self.stack.removeWidget(ed)
        self._grid_return = back or self._return_target("library")          # 1.3.1 (B29) : page d'origine
        self.grid_editor = GridEditor(self.stack, self.ctrl, track, on_close=self._grid_closed, run=run)
        self._add_page(self.grid_editor)
        self._show_page(self.grid_editor)

    def open_prepare(self, playlist_id: Optional[int] = None, ids: Optional[Sequence[int]] = None,
                     doubtful: bool = False) -> Any:
        """1.5.0-rc.7 (C331, C333) : « Préparer les nouveaux sons » (playlist, sons donnés ou toute la bibliothèque)."""
        from .prep_run import PrepareDialog

        if not self.ctrl.has_library:
            self.ctrl.message("error", t("msg.no_drive"))
            return None
        return PrepareDialog(self, self.ctrl, playlist_id=playlist_id, ids=ids, doubtful=doubtful)

    def _ask_error_report(self, summary: str, answer: Any) -> None:
        """1.2.3 : proposer d'envoyer le rapport d'une erreur inattendue (une fenêtre à la fois)."""
        from .dialogs import ErrorReportDialog

        current = getattr(self, "_error_report_dialog", None)
        if current is not None and current.winfo_exists():
            answer(False)
            return

        def always() -> None:
            self.ctrl.settings.error_reports = "always"
            self.ctrl.save_settings_quiet()

        self._error_report_dialog = ErrorReportDialog(self, summary, answer, on_always=always)

    def open_quality(self, ids: Optional[Sequence[int]] = None, name: str = "", focus: Optional[int] = None) -> None:
        """1.4.1 (C135) : onglet Qualité sur une sélection (`ids`) ou toute la bibliothèque ; `focus` : le
        détail de ce son s'ouvre dès qu'il est lu (« Un son », C140)."""
        from .quality_page import QualityPage

        def go() -> None:
            page = next((w for w in self._diag_pages() if isinstance(w, QualityPage)), None)
            if page is not None and page.winfo_exists():
                self.reopen_dialog_page(QualityPage)
                page.set_scope(ids, name)
            else:
                page = QualityPage(self, self.ctrl, ids=ids, scope_name=name)
            if focus is not None:
                page.focus_track(int(focus))

        current = self.stack.currentWidget()
        if current in self._diag_pages() and not isinstance(current, QualityPage):
            self._switch_diag_page(current, go)
        else:
            go()

    def open_uniformize(self, tracks: Any, scope: str, choose: bool = False) -> None:
        """1.2.2 (C14) : page « Uniformiser » dans la zone de contenu (comme l'éditeur de grille).
        1.4.2 (C198) : `choose` : portée choisie dans l'onglet, rien d'analysé avant « Commencer »."""
        from .uniformize_page import UniformizePage

        page = getattr(self, "uniformize_page", None)
        if page is not None and page.winfo_exists():
            page._leaving = True
            page.close()
        self._uni_return = self._current or "library"
        # 1.4.1-rc.2 (B99) : les autres onglets du Diagnostic restent ouverts derrière (tâche en cours gardée)
        self.uniformize_page = UniformizePage(self.stack, self.ctrl, list(tracks), scope, on_close=self._uni_closed,
                                              choose=choose)
        self._add_page(self.uniformize_page)
        self._show_page(self.uniformize_page)

    def _open_uniformize_choose(self) -> None:
        """1.4.2 (C198) : l'onglet Uniformiser déjà ouvert revient tel quel ; sinon il s'ouvre sur le choix."""
        page = getattr(self, "uniformize_page", None)
        if page is not None and page.winfo_exists():
            self._show_page(page)
            return
        self.open_uniformize([], "", choose=True)

    def _uni_closed(self) -> None:
        page, self.uniformize_page = getattr(self, "uniformize_page", None), None
        if page is not None:
            self.stack.removeWidget(page)
            page.deleteLater()
        self.show_view(getattr(self, "_uni_return", None) or "library")

    # ------------------------------------------------- 1.3.1 (C41/C43) : Diagnostic en onglets
    def _open_settings_section(self, section: str) -> None:
        self.show_view("settings")
        self.views["settings"].show_section(section, highlight=True)          # 1.4.4 (C220)

    # ------------------------------------------------- 1.4.2 (C182) : carte « Bibliothèque active »
    def drive_menu_entries(self) -> list:
        drive = self.ctrl.drive
        local = bool(getattr(drive, "is_local", False))
        entries: list = [(t("nav.space"), self.open_space, "usb")]
        if self.ctrl.backups_available:
            entries.append((t("nav.backups") + "…", self.open_backups, "back"))
        if drive and not local:
            entries += [None, (t("set.button"), self.open_set_check, "check"),         # 1.4.2 (C67)
                        (t("eject.hint"), self.ctrl.eject, "eject")]
        if drive:
            entries += [None, (t("transfer.menu") + "…", self.open_transfer, "copy")]  # 1.4.2 (C23)
        if not drive:
            entries = [(t("nav.libraries"), lambda: self._open_settings_section("libraries"), "library")]
        return entries

    def drive_menu(self, anchor: QWidget) -> None:
        from .table import popup_menu

        popup_menu(anchor, self.drive_menu_entries(), anchor.mapToGlobal(anchor.rect().topRight()))

    # ------------------------------------------------------------ 1.4.2 (A6-6) : clé pleine
    def _key_full_delete(self, n: int, point: Any, go: Callable[[], None]) -> None:
        """Règle 3 c : suppression sans la copie habituelle, avec le point de retour et sa date."""
        from .dialogs import ConfirmDialog

        when = point.created.strftime("%d/%m/%Y %H:%M")
        from ..i18n import plural

        ConfirmDialog(self, t("full.title"), plural("full.delete_one", "full.delete_many", n, date=when), go,
                      confirm_text=t("action.delete"), danger=True)

    def _pdb_locked_ask(self, lib: Any) -> None:
        """1.4.4 (B134) : clé ouverte dans Rekordbox : continuer (export.pdb rattrapé seul) ou annuler."""
        from .dialogs import ConfirmDialog

        ConfirmDialog(self, t("pdb_lock.title"), t("pdb_lock.message"),
                      lambda: self.ctrl.pdb_lock.answer(lib, True), confirm_text=t("pdb_lock.continue"),
                      detail=t("pdb_lock.detail"), on_cancel=lambda: self.ctrl.pdb_lock.answer(lib, False))

    def _key_full_open(self, drive: Any) -> None:
        """Règle 4 : la clé est pleine et ne s'ouvre plus : « Libérer de la place »."""
        from .dialogs import ConfirmDialog

        name = getattr(drive, "label", "") or str(getattr(drive, "root", drive))
        ConfirmDialog(self, t("full.title"), t("full.open_msg", drive=name),
                      lambda: self.ctrl.free_key_space(drive), confirm_text=t("full.free_button"),
                      detail=t("full.free_detail"))

    def open_space(self) -> None:
        """Paramètres ▸ Sauvegardes et espace (1.4.4, C225), carte « Espace » à l'écran (la mesure part quand elle
        est visible)."""
        self._open_settings_section("space")
        view = self.views["settings"]
        box = getattr(view, "space_box", None)

        def scroll() -> None:
            try:
                if box is not None and view.isVisible():
                    view.area.ensureWidgetVisible(box, 0, theme.px(20))
                    view._space_if_shown()
            except RuntimeError:
                pass
        QTimer.singleShot(0, scroll)

    def open_live(self) -> None:
        """1.4.4 (C15) : mode live (pas à pas la première fois)."""
        from .live_page import open_live

        open_live(self, self.ctrl)

    def _live_pending(self) -> None:
        """1.4.4 (C15) : live d'un jour précédent pas encore rangé : « Terminer le live » proposé au lancement."""
        live = getattr(self.ctrl, "live", None)
        s = live.pending() if live is not None else None
        if s is None:
            return
        from .dialogs import ConfirmDialog

        live.session = s
        ConfirmDialog(self, t("live.finish"), t("live.pending", date=date_text(s.date)), lambda: live.finish(),
                      confirm_text=t("live.finish"), detail=t("live.finish_detail"))

    def open_transfer(self, precheck: tuple = (), sync_from: Optional[str] = None) -> None:
        """1.4.2 (C23) : page « Transférer et synchroniser des playlists » (nom : 1.4.3, C203)."""
        from .transfer_page import open_transfer

        open_transfer(self, self.ctrl, tuple(precheck or ()), sync_from)

    def open_set_check(self) -> None:
        from .set_check_dialog import open_set_check

        open_set_check(self, self.ctrl)

    def open_backups(self) -> None:
        from .backups_dialog import BackupsDialog

        BackupsDialog(self, self.ctrl)

    def open_diagnostic(self, tab: Optional[str] = None, from_page: Optional[QWidget] = None) -> None:
        """Ouvre un onglet du Diagnostic. `from_page` : l'onglet quitté (fermé sans revenir à la vue
        d'origine ; le bouton Retour du nouvel onglet y ramène). 1.3.2-rc.3 (C127) : sans onglet précis
        (bouton « Diagnostic »), il rouvre sur le dernier utilisé."""
        if not self.ctrl.has_library:
            self.ctrl.message("error", t("msg.no_drive"))
            return
        s = self.ctrl.settings
        if tab is None:
            tab = getattr(s, "diag_tab", "") or "check"
        from .diag_tabs import ALIASES, DETAILS, TABS

        tab = ALIASES.get(tab, tab)                 # 1.4.1 (C135) : « improve » -> « quality »
        if tab not in TABS:                 # 1.4.0-rc.2 (B58) : une seule liste, « improve » compris
            tab = "check"
        # 1.5.0-rc.7 (C347) : un outil ouvert par « Voir » n'est pas retenu : le volet rouvre le résultat d'ensemble
        if tab not in DETAILS and getattr(s, "diag_tab", None) != tab:
            s.diag_tab = tab
            self.ctrl.save_settings_quiet()

        def go() -> None:
            if tab == "uniformize":
                from .uniformize_page import ScopeDialog

                ScopeDialog(self, self.ctrl)
                return
            if tab == "dup":
                from .duplicates_dialog import DuplicatesDialog as page_cls
            elif tab == "quality":                          # 1.4.1 (C135) : onglet « Qualité » unique
                from .quality_page import QualityPage as page_cls
            elif tab == "check":                            # 1.5.0-rc.7 (C347)
                from .check_page import CheckPage as page_cls
            else:
                from .missing_dialog import MissingFilesDialog as page_cls
            # 1.3.2 (C95), étendu à tous les onglets en 1.4.0-rc.2 (B63) : une page encore ouverte revient
            # telle quelle, avec la tâche qui a continué en arrière-plan, au lieu d'être recréée de zéro.
            if self.reopen_dialog_page(page_cls) is not None:
                return
            page_cls(self, self.ctrl)

        if self.ctrl.diag_auto():                   # 1.4.2 (B103) : plus de calcul à l'ouverture par défaut
            self.ctrl.diag_quick_counts()
        if from_page is None or tab == "uniformize":
            go()                      # Uniformiser : la page actuelle reste tant que la portée n'est pas choisie
            return
        self._switch_diag_page(from_page, go)

    def _switch_diag_page(self, from_page: QWidget, go: Callable[[], None]) -> None:
        """1.4.1-rc.2 (B99) : changer d'onglet du Diagnostic ne ferme plus l'onglet quitté : il reste ouvert
        derrière, avec sa tâche (Doublons repartait de zéro), comme en passant par un autre menu (B63). Le
        Retour du nouvel onglet ramène là d'où l'on était venu au Diagnostic, pas à l'onglet quitté."""
        if from_page is getattr(self, "uniformize_page", None):        # Uniformiser : fermé comme avant
            self._drop_diag_page(from_page, then=go)
            return
        returns = self.__dict__.setdefault("_page_returns", {})
        origin = returns.get(id(from_page))
        go()
        cur = self.stack.currentWidget()
        if origin is not None and cur is not from_page and cur in self._diag_pages():
            returns[id(cur)] = origin

    def _drop_diag_page(self, page: QWidget, then: Optional[Callable[[], None]] = None) -> None:
        """Ferme une page du Diagnostic sans revenir à la vue d'origine (changement d'onglet)."""
        if page is getattr(self, "uniformize_page", None):
            def closed() -> None:                       # après la question « enregistrer ? » éventuelle
                self.uniformize_page = None
                self.stack.removeWidget(page)
                page.deleteLater()
                if then:
                    then()
            page._on_close = closed                     # type: ignore[attr-defined]
            page.close()
            return
        self.__dict__.setdefault("_page_returns", {}).pop(id(page), None)
        page._host = None                               # type: ignore[attr-defined]
        try:
            self.stack.removeWidget(page)
        except RuntimeError:
            pass
        page.close()
        if then:
            then()

    def _diag_pages(self) -> List[QWidget]:
        from .duplicates_dialog import DuplicatesDialog
        from .missing_dialog import MissingFilesDialog
        from .check_page import CheckPage
        from .quality_page import QualityPage

        kinds = (QualityPage, DuplicatesDialog, MissingFilesDialog, CheckPage)   # B58, C135, C347
        return [w for w in (self.stack.widget(i) for i in range(self.stack.count())) if isinstance(w, kinds)]

    # ------------------------------------------------- 1.2.3 : Doublons, Diagnostic, Analyse en pages
    def reopen_dialog_page(self, page_cls: type) -> Optional[QWidget]:
        """1.3.2 (C95) : une page de cette sorte encore ouverte (cachée derrière l'Accueil, la Bibliothèque,
        Grille et cues…) revient au premier plan telle quelle, avec son travail en cours (la vérification
        des doublons a continué en arrière-plan) ; None s'il n'y en a pas."""
        for i in range(self.stack.count()):
            page = self.stack.widget(i)
            if type(page) is page_cls and getattr(page, "_host", None) is self and page.winfo_exists():
                self.__dict__.setdefault("_page_returns", {})[id(page)] = self._return_target("home", exclude=page)
                self._show_page(page)
                return page
        return None

    def open_dialog_page(self, page: QWidget) -> None:
        returns = self.__dict__.setdefault("_page_returns", {})
        # 1.4.1-rc.2 (B99) : les autres onglets du Diagnostic restent ouverts derrière (plus « un seul à la fois »)
        for i in reversed(range(self.stack.count())):            # une seule page de chaque sorte
            old = self.stack.widget(i)
            if old is not page and type(old) is type(page):
                returns.pop(id(old), None)
                old._host = None                                  # type: ignore[attr-defined]
                self.stack.removeWidget(old)
                old.close()
        returns[id(page)] = self._return_target("home", exclude=page)
        self._add_page(page)
        self._show_page(page)
        self.watch_windows(type(page).__name__)

    # ------------------------------------------- 1.3.0-rc.9 (B32) : quelle fenêtre s'ouvre en trop ?
    def watch_windows(self, what: str, seconds: float = WINDOW_WATCH_S) -> None:
        """Pendant `seconds` après l'ouverture d'une page, regarde toutes les 40 ms les fenêtres visibles
        autres que la fenêtre principale, et journalise chacune à son apparition et à sa disparition (avec
        le délai en ms). L'enregistrement d'écran du testeur Mac (rc.8) montre une fenêtre ouverte puis
        refermée en ~0,3 s, environ 0,4 s après l'ouverture de Doublons : en plein écran, macOS lui crée un
        espace (écran noir) puis retombe sur le bureau. Le contrôle unique à 400 ms de la rc.8 la ratait.
        Une surveillance limitée dans le temps plutôt qu'un filtre sur tous les événements Qt : celui-ci
        chargerait le thread Python en permanence (et donc le son, B33)."""
        from PySide6.QtCore import QElapsedTimer

        old = getattr(self, "_win_watch", None)
        if old is not None:
            old[0].stop()
        clock = QElapsedTimer()
        clock.start()
        timer = QTimer(self)
        timer.setInterval(WINDOW_WATCH_TICK_MS)
        seen: Dict[int, tuple] = {}
        self._win_watch = (timer, what, clock)
        self._win_watch_last = (what, clock)
        timer.timeout.connect(lambda: self._watch_tick(timer, what, clock, seen, seconds))
        timer.start()
        self._watch_tick(timer, what, clock, seen, seconds)

    def _watch_tick(self, timer: QTimer, what: str, clock: Any, seen: Dict[int, tuple], seconds: float) -> None:
        ms = clock.elapsed()
        try:
            visible = {id(w): w for w in stray_windows(self)}
        except RuntimeError:
            visible = {}
        for key, w in visible.items():
            if key not in seen:
                seen[key] = (ms, describe_window(w))
                log.info("Page %s: window shown after %d ms: %s", what, ms, seen[key][1])
        for key in [k for k in seen if k not in visible and seen[k][0] >= 0]:
            start, desc = seen[key]
            log.info("Page %s: window gone after %d ms (visible %d ms): %s", what, ms, ms - start, desc)
            seen[key] = (-1, desc)
        if ms >= seconds * 1000:
            timer.stop()
            timer.deleteLater()
            if getattr(self, "_win_watch", (None,))[0] is timer:
                self._win_watch = None

    def _watch_app_state(self) -> None:
        """1.3.0-rc.9 (B32) : journalise quand DJSync passe au second plan, quelle fenêtre prend le focus,
        et les entrées / sorties du plein écran (signaux de Qt : rien ne tourne entre deux)."""
        from PySide6.QtGui import QGuiApplication

        def since() -> str:
            last = getattr(self, "_win_watch_last", None)
            return f" ({last[1].elapsed()} ms after opening {last[0]})" if last is not None else ""

        def watching() -> bool:
            # 1.3.1-rc.2 (B38) : lignes « App state » / « Focus » seulement pendant les 3 s qui suivent
            # l'ouverture d'une page (ce qui sert pour B32) : sinon elles remplissaient le journal.
            last = getattr(self, "_win_watch_last", None)
            return last is not None and last[1].elapsed() <= WINDOW_WATCH_S * 1000

        def state(st: Any) -> None:
            name = {Qt.ApplicationActive: "active", Qt.ApplicationInactive: "inactive",
                    Qt.ApplicationHidden: "hidden", Qt.ApplicationSuspended: "suspended"}.get(st, str(st))
            if watching():
                log.info("App state: %s%s", name, since())

        def focus(win: Any) -> None:
            if win is None or win is self.windowHandle() or not watching():
                return
            log.info("Focus to another window: %s%s", describe_window(win), since())

        # 1.4.2 (C183) : signaux de l'application, qui survivent à la fenêtre : rien après sa destruction (tests)
        app = QGuiApplication.instance()
        guarded_state = lambda st: _safe(lambda: state(st))          # noqa: E731
        guarded_focus = lambda win: _safe(lambda: focus(win))        # noqa: E731
        app.applicationStateChanged.connect(guarded_state)
        app.focusWindowChanged.connect(guarded_focus)

        def unhook() -> None:
            for sig, fn in ((app.applicationStateChanged, guarded_state), (app.focusWindowChanged, guarded_focus)):
                try:
                    sig.disconnect(fn)
                except (RuntimeError, TypeError):
                    pass
        self.destroyed.connect(lambda *_a: unhook())
        handle = self.windowHandle()
        if handle is not None:
            handle.windowStateChanged.connect(
                lambda st: log.info("Main window state: %s%s", window_state_name(st), since()))

    def leave_dialog_page(self, page: QWidget) -> None:
        """1.3.2-rc.2 (B47) : Retour sans fermer la page (Doublons) : on revient d'où l'on vient, la page
        reste ouverte en arrière-plan avec son travail en cours, comme en passant par un autre menu."""
        back = self.__dict__.setdefault("_page_returns", {}).get(id(page)) or "home"
        self._go_back(back)

    def close_dialog_page(self, page: QWidget) -> None:
        back = self.__dict__.setdefault("_page_returns", {}).pop(id(page), None) or "home"
        try:
            self.stack.removeWidget(page)
        except RuntimeError:
            pass
        self._go_back(back)

    # 1.3.1 (B29) : Retour revient à la page d'où l'on vient, même si c'est une page ouverte par-dessus
    # un onglet (Doublons, Diagnostic, Analyser…), dans l'état où on l'a laissée ; sinon à l'onglet.
    def _return_target(self, default: str, exclude: Any = None) -> Any:
        cur = self.stack.currentWidget()
        if cur is not None and cur is not exclude and cur is not self.grid_editor \
                and cur not in self.views.values() and self.stack.indexOf(cur) >= 0:
            return cur
        return self._current or default

    def _go_back(self, target: Any) -> None:
        if isinstance(target, QWidget):
            try:
                alive = self.stack.indexOf(target) >= 0
            except RuntimeError:                                  # page détruite entre-temps
                alive = False
            if alive:
                self._show_page(target)
                return
            target = self._current or "home"
        self.show_view(target)

    def _settings_ok(self, then: Callable[[], None]) -> bool:
        """1.4.3 (A2-18, option A) : les réglages sont enregistrés dès qu'ils changent ; un champ encore en cours
        de saisie au moment de quitter la page est enregistré lui aussi. Plus de question : on part toujours."""
        view = self.views.get("settings")
        if view is None or self.stack.currentWidget() is not view:
            return True
        try:
            pending = view.unsaved()
            if pending:
                log.info("Settings saved on leaving: %s", ", ".join(pending))
                view.save_now()
        except Exception:  # noqa: BLE001 - jamais bloquer la navigation
            log.debug("Handled error in _settings_ok", exc_info=True)
        return True

    def _name_buttons(self) -> None:
        from .widgets import name_icon_buttons

        try:
            name_icon_buttons(self)
        except RuntimeError:                       # fenêtre détruite entre-temps
            log.debug("Buttons not named", exc_info=True)

    def _show_page(self, page: QWidget) -> None:
        from .diag_tabs import DiagTabs

        diag = page.findChild(DiagTabs) is not None        # 1.4.1 (C140) : toute page du Diagnostic
        # 1.4.2 (C182) : une page ouverte par-dessus une vue (Grille et cues, Uniformiser…) garde l'entrée d'origine
        if getattr(page, "no_nav", False):                  # 1.4.2 (A2-12) : page sans entrée du volet
            self._check_nav(None)
        else:
            # 1.5.0-rc.7 (C341) : le volet n'allume que la page où l'on est (Mode live, Diagnostic) ; rien pour une page
            # ouverte par-dessus (Transférer, Préparer, Grille et cues…)
            self._check_nav("diagnostic" if diag else getattr(page, "nav_entry", None))
        self.stack.setCurrentWidget(page)
        from .widgets import name_icon_buttons

        name_icon_buttons(page)                             # 1.4.3 (A2-20) : pages ouvertes à la demande
        if diag:
            self._reveal_nav("diagnostic")
        page.setFocus()

    def _reveal_nav(self, key: str) -> None:
        """1.4.1 (C140) : l'entrée cochée reste visible dans la zone des entrées qui défile."""
        b, area = self._nav.get(key), getattr(self, "nav_area", None)
        if b is not None and area is not None:
            QTimer.singleShot(0, lambda: _safe(lambda: area.ensureWidgetVisible(b, 0, theme.px(4))))

    def _grid_closed(self) -> None:
        ed, self.grid_editor = self.grid_editor, None
        if ed is not None:
            self.stack.removeWidget(ed)
        self._go_back(self._grid_return or "library")

    # ------------------------------------------------------------ questions (V0.5.0)
    def _engine_offer(self, release: Any, current: str) -> None:
        from .dialogs import ConfirmDialog

        ConfirmDialog(self, t("engine.offer_title"), t("engine.offer_msg", version=release.version),
                      lambda: self.ctrl.engine_install(release), confirm_text=t("engine.offer_ok"),
                      detail=t("engine.offer_detail", current=current or "?"))

    def _app_update(self, update: Any, current: str) -> None:
        """1.4.0-rc.4 (C155) : nouvelle version annoncée par un bandeau discret (plus de fenêtre au
        démarrage), affiché seulement après l'accueil ; « Mettre à jour » ouvre la question habituelle."""
        if getattr(self.ctrl.settings, "first_run", False) and not self.ctrl.settings.welcome_done:
            QTimer.singleShot(2000, lambda: self._app_update(update, current))
            return
        bar = getattr(self, "update_bar", None)
        if bar is None:
            from .widgets import panel

            bar = self.update_bar = panel(role="banner")
            row = hbox(bar, margins=theme.px(8), spacing=theme.px(8))
            row.addWidget(icon_label("download", 16, theme.ACCENT))
            self.update_text = label("", wrap=True)
            row.addWidget(self.update_text, 1)
            self.update_go = button(t("update.install"), lambda: None, kind="primary")
            row.addWidget(self.update_go)
            row.addWidget(button(t("update.later"), bar.hide, kind="flat"))
            self._outer.insertWidget(0, bar)
        self.update_text.setText(t("update.banner", version=update.version))
        try:
            self.update_go.clicked.disconnect()
        except (RuntimeError, TypeError):
            pass
        self.update_go.clicked.connect(lambda: (bar.hide(), self._app_update_dialog(update, current)))
        log.info("Update banner: %s", update.version)
        bar.show()

    def _app_update_dialog(self, update: Any, current: str) -> None:
        """Nouvelle version : 1.2.0-rc.4, installée depuis l'application quand c'est possible."""
        from .dialogs import ConfirmDialog

        if self.ctrl.can_self_update() and update.asset:
            ConfirmDialog(self, t("update.title"), t("update.msg", version=update.version),
                          lambda: self.ctrl.app_update_install(update), confirm_text=t("update.install"),
                          detail=t("update.detail_install_test" if update.prerelease else "update.detail_install",
                                   current=current))
            return
        ConfirmDialog(self, t("update.title"), t("update.msg", version=update.version),
                      lambda: self._open_url(update.url), confirm_text=t("update.ok"),
                      detail=t("update.detail_test" if update.prerelease else "update.detail", current=current))

    def _app_update_ready(self, version: str) -> None:
        from .dialogs import ConfirmDialog

        ConfirmDialog(self, t("update.ready_title"), t("update.ready_msg", version=version),
                      self.ctrl.app_update_restart, confirm_text=t("update.restart"),
                      detail=t("update.ready_detail"))

    def _open_url(self, url: str) -> None:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        QDesktopServices.openUrl(QUrl(url))

    def _local_offer(self, local: Any, host: str) -> None:
        # 1.5.0-rc.2 (B142) : passe par la file des fenêtres de démarrage, donc après l'accueil
        self.queue_startup("local_offer", lambda: self._show_local_offer(local, host))

    def _show_local_offer(self, local: Any, host: str) -> None:
        from .dialogs import ConfirmDialog

        if self.ctrl.library is not None:          # ouverte entre-temps (accueil, clé branchée) : plus de question
            return
        ConfirmDialog(self, t("local.offer_title"), t("local.offer_msg", host=host), self.ctrl.connect_local,
                      confirm_text=t("local.offer_ok"), detail=t("local.offer_detail"))

    def _eject_own(self, drive: Any) -> None:
        from .dialogs import ConfirmDialog

        ConfirmDialog(self, t("eject.own_title"), t("eject.own_msg", drive=drive.label or str(drive.root)),
                      self.close, confirm_text=t("eject.own_ok"))

    def _welcome(self) -> None:
        from .welcome import WelcomeDialog

        WelcomeDialog(self, self.ctrl)

    def open_help(self, start: bool = False) -> None:
        from .help_dialog import HelpDialog

        HelpDialog(self, start=start)

    # ------------------------------------------------------------------- état
    def _message(self, kind: str, text: str) -> None:
        self.toast_action.hide()
        self._toast_fn = None
        self.status.setText(text)
        self.status.setProperty("role", "" if kind == "info" else status_role(kind))
        error = kind == "error"
        width = self.stack.width() or theme.px(900)
        self.status.setMaximumWidth(int(width * 0.7) if error else theme.px(520))   # C61 : ~70 % pour une erreur
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse if error else Qt.NoTextInteraction)
        self.toast_copy.setVisible(error)
        restyle(self.status)
        icon, color = {"ok": ("check", theme.ACCENT), "warn": ("warn", theme.WARN),
                       "error": ("warn", theme.ERR)}.get(kind, ("info", theme.DIM))
        self.toast_icon.setPixmap(qicon(icon, 16, color).pixmap(QSize(theme.px(16), theme.px(16))))
        self.toast.show()
        self.toast.raise_()
        self._place_toast()
        if error:
            self._status_timer.stop()                  # C61 : reste jusqu'à « Fermer »
        else:
            self._status_timer.start(12000 if kind == "warn" else 5000)

    def _ejected(self, _drive: Any = None) -> None:
        """1.5.0 (C269) : clé prête à être retirée : la coche du message se dessine une fois."""
        from . import motion

        if self.toast.isVisible():
            motion.draw_check(self.toast_icon, theme.ACCENT, theme.px(16))

    def _message_action(self, text: str, fn: Callable[[], None]) -> None:
        """Bouton dans la bulle du dernier message (ex. « Voir dans le Diagnostic »)."""
        self._toast_fn = fn
        self.toast_action.setText(text)
        self.toast_action.show()
        self._place_toast()
        if self._status_timer.isActive():                # 1.3.2 (C82) : le temps de cliquer (Annuler…)
            self._status_timer.start(max(self._status_timer.remainingTime(), 11000))

    def _toast_clicked(self) -> None:
        fn, self._toast_fn = self._toast_fn, None
        self._hide_toast()
        if fn:
            fn()

    def _copy_toast(self) -> None:
        from PySide6.QtWidgets import QApplication

        QApplication.clipboard().setText(self.status.text())
        self.toast_copy.setText(t("toast.copied"))
        QTimer.singleShot(1500, lambda: self.toast_copy.setText(t("toast.copy")))

    def _hide_toast(self) -> None:
        self.status.setText("")
        self.toast.hide()

    def _place_toast(self) -> None:
        if not self.toast.isVisible():
            return
        self.toast.adjustSize()
        m = theme.px(16)
        area = self.stack.rect()
        x = area.right() - self.toast.width() - m
        # 1.4.2 (A2-5) : au-dessus de la dernière rangée de boutons de la page affichée (la hauteur fixe de 64 px
        # recouvrait « Télécharger » sur les pages qui ont une barre de plus, comme Haute qualité)
        self.toast.move(x, self._toast_bottom(x, x + self.toast.width()) - self.toast.height())
        self.toast.raise_()          # 1.5.0-rc.7 (B161) : la page affichée passe devant à chaque changement de page

    def _toast_bottom(self, left: int, right: int) -> int:
        """Bas de la bulle : juste au-dessus des boutons du bas de la page sous la bulle (bande de 160 px)."""
        from PySide6.QtCore import QPoint
        from PySide6.QtWidgets import QAbstractButton

        area = self.stack.rect()
        page = self.stack.currentWidget()
        limit = area.bottom() - theme.px(16) - getattr(self, "_float_space", 0)   # 1.5.0-rc.3 : au-dessus du lecteur
        if page is None:
            return limit
        band = area.bottom() - theme.px(160)
        for b in page.findChildren(QAbstractButton):
            if not b.isVisible() or b.window() is not self:
                continue
            top_left = b.mapTo(self.stack, QPoint(0, 0))
            bottom = top_left.y() + b.height()
            if bottom < band or top_left.x() > right or top_left.x() + b.width() < left:
                continue
            limit = min(limit, top_left.y() - theme.px(8))
        return limit

    def closeEvent(self, e: Any) -> None:      # noqa: N802
        # 1.4.2 (A2-18) : réglages pas encore enregistrés -> la question d'abord, la fermeture ensuite
        if self._current == "settings" and not self._settings_ok(self.close):
            e.ignore()
            return
        s = self.ctrl.settings
        try:
            s.maximized = self.isMaximized()
            s.geometry = bytes(self.saveGeometry().toBase64()).decode()
        except Exception:  # noqa: BLE001
            log.debug("Ignored error in closeEvent", exc_info=True)  # 1.4.3 (A3-4)
        self.ctrl.shutdown()
        super().closeEvent(e)

    # compatibilité (tests, anciens appels)
    def winfo_exists(self) -> bool:
        from shiboken6 import isValid

        return isValid(self)


def main() -> None:
    """Compatibilité : le lancement normal passe par ui/launcher.py (écran de démarrage)."""
    from .launcher import main as launch

    launch()


if __name__ == "__main__":
    sys.exit(main())

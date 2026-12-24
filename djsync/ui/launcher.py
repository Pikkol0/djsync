"""Lancement de DJSync : l'écran de démarrage s'affiche AVANT le chargement des modules lourds
(yt-dlp, SQLCipher, analyse…), puis la fenêtre principale le remplace dès qu'elle est prête."""
from __future__ import annotations

import logging
import sys

log = logging.getLogger(__name__)


def _setup_logging() -> None:
    """Journal dans le dossier des réglages (djsync.log, 1 Mo × 3) : l'exe Windows n'a pas de console,
    c'est la seule trace en cas de souci sur un autre PC. Plus la console quand il y en a une."""
    from logging.handlers import RotatingFileHandler

    from ..settings import settings_dir

    handlers: list = []
    try:
        folder = settings_dir()
        folder.mkdir(parents=True, exist_ok=True)
        handlers.append(RotatingFileHandler(folder / "djsync.log", maxBytes=1_000_000, backupCount=2,
                                            encoding="utf-8"))
    except OSError:
        pass                                  # clé en lecture seule : pas de journal
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        handlers=handlers or [logging.NullHandler()])
    from .. import full_version

    logging.getLogger("djsync").info("DJSync %s starting (%s)", full_version(), sys.executable)
    _setup_crash_trace()


CRASH_FILE = "djsync-crash.log"
CRASH_MAX_CHARS = 20_000


def _setup_crash_trace() -> None:
    """1.3.1-rc.2 (B38) : un plantage natif (Qt) tue le programme sans rien écrire dans le journal.
    `faulthandler` écrit alors la pile de chaque thread dans djsync-crash.log ; au lancement suivant,
    ce texte est recopié dans djsync.log (donc joint aux Retours) puis le fichier est vidé."""
    import faulthandler

    from ..settings import settings_dir

    try:
        path = settings_dir() / CRASH_FILE
        if path.is_file() and path.stat().st_size:
            text = path.read_text(encoding="utf-8", errors="replace")[-CRASH_MAX_CHARS:]
            logging.getLogger("djsync").error("Previous run crashed (native crash trace):\n%s", text.rstrip())
        stream = open(path, "w", encoding="utf-8")          # noqa: SIM115 - gardé ouvert toute la session
    except OSError:
        return
    faulthandler.enable(stream, all_threads=True)
    global _CRASH_STREAM
    _CRASH_STREAM = stream


_CRASH_STREAM = None


def _no_ver_console() -> None:
    """1.5.0-rc.7 (B156) : sous Windows, quand WMI ne répond pas, `platform` lance « cmd /c ver » pour lire la version
    du système : une console pouvait s'ouvrir un instant pendant le démarrage. Sans réponse de cette commande,
    Python lit la version par sys.getwindowsversion() (même résultat)."""
    if sys.platform != "win32":
        return
    import platform

    if hasattr(platform, "_syscmd_ver"):
        platform._syscmd_ver = lambda system="", release="", version="", *_a, **_k: (   # type: ignore[attr-defined]
            system, release, version)


def main() -> int:
    import os

    if os.environ.get("DJSYNC_SELFTEST"):           # CI / dépannage : autotest sans interface
        from ..selftest import run

        return run(os.environ["DJSYNC_SELFTEST"])
    from .. import portable

    if portable.translocated() and portable.leave_translocation():
        return 0                                    # macOS : relancé depuis la clé, sans quarantaine
    _no_ver_console()
    from . import startup                           # 1.5.0-rc.4 (C311) : avancement sur l'écran du lanceur

    startup.report(startup.STEP_MODULES, 10)
    _setup_logging()
    portable.prepare_environment()
    from ..core import usage                        # 1.4.5 (C246) : session fermée proprement ou non

    usage.get().session_start()
    from PySide6.QtWidgets import QApplication

    from . import splash

    # 1.3.0-rc.4 (B24, C31) : l'écran natif de l'exe (image fixe, sans réglage d'échelle) est fermé AVANT
    # que Qt ne déclare à Windows qu'il gère lui-même le zoom : sinon, à 150-200 %, Windows le recalait en
    # pixels réels et il glissait vers le haut à gauche. L'écran Qt (centré, net, version exacte du code
    # qui tourne, même après une mise à jour depuis l'app) prend le relais tout de suite.
    splash.close_native()
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setApplicationName("DJSync")
    # 1.5.0-rc.4 (C311) : un seul écran ; dans l'exe Windows, celui du lanceur (affiché dès le clic), sinon l'écran Qt
    screen = None if startup.launcher_window() else splash.show(app)
    startup.attach(screen)
    startup.report(startup.STEP_MODULES, 30)
    try:
        startup.load_modules(30, 64)                # 1.5.1 (B165) : Mac, un par un ; ailleurs : rien
        from .app import DJSyncApp      # import lourd : pendant que l'écran de démarrage est visible

        startup.report(startup.STEP_LIBRARY, 65)
        window = DJSyncApp(splash=screen)
        from ..core import error_reports            # 1.2.3 : exceptions non rattrapées -> rapport proposé

        error_reports.install(window.ctrl.error_reporter)
    except BaseException:
        if screen is not None:
            screen.close()
        splash.close_native()
        startup.ready()                             # l'écran du lanceur ne reste pas ouvert
        raise
    window.reveal()
    from .. import full_version
    from ..core.updates import REPO

    if window.ctrl.settings.count_usage:            # 1.5.0-rc.7 (C335)
        usage.get().ping_later(full_version(), REPO)    # 1.4.5 (C243–C245) : signal du jour, sans donnée personnelle
    try:
        return app.exec()
    finally:
        usage.get().session_end()


if __name__ == "__main__":
    sys.exit(main())

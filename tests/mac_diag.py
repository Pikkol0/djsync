"""B164, B165 : état des polices et moments du démarrage, comme ui/launcher.py (branche jetable)."""
import os
import sys
import time

T0 = float(os.environ.get("T0", time.time()))


def log(*a):
    print("DIAG", f"{time.time() - T0:6.2f}", *a, flush=True)


log("python up")
from djsync.settings import Settings  # noqa: E402

style = sys.argv[1]
Settings_load = Settings.load


def load(path=None):
    s = Settings()
    s.ui_style, s.welcome_done, s.zoom = style, True, 100
    s.save = lambda *a, **k: None
    return s


Settings.load = staticmethod(load)
from PySide6.QtCore import QEvent, QObject, QTimer, qVersion  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QWidget  # noqa: E402

log("qt imported", qVersion())
CL = ("QLabel", "QPushButton", "QCheckBox", "QMenu", "QListView", "QHeaderView", "QLineEdit", "QToolButton", "QTipLabel")


def fonts(when):
    app = QApplication.instance()
    log(style, when, "app", app.font().families(), app.font().pointSizeF(), "|",
        {c: round(QApplication.font(c).pointSizeF(), 2) for c in CL})
    count = {}
    for w in app.allWidgets():
        try:
            if w.isVisible() and isinstance(w, (QLabel, QPushButton)) and w.text():
                k = (type(w).__name__, w.property("role") or w.property("kind") or "", round(w.font().pointSizeF(), 1))
                count[k] = count.get(k, 0) + 1
        except RuntimeError:
            pass
    if count:
        log(style, when, "visible", count)


class Spy(QObject):
    def eventFilter(self, o, e):  # noqa: N802
        k = e.type()
        if k in (QEvent.ThemeChange, QEvent.ApplicationFontChange) and \
                (o is QApplication.instance() or (isinstance(o, QWidget) and o.isWindow())):
            log("EVENT", k.name, type(o).__name__)
        return False


from djsync.ui import launcher, splash, startup, theme  # noqa: E402

real_show = splash.show


def show(app):
    global spy
    spy = Spy()
    app.installEventFilter(spy)
    fonts("before the splash")
    s = real_show(app)
    log("splash.show returned; exposed", s.widget.windowHandle().isExposed())
    fonts("after the splash")
    return s


splash.show = show
real_apply = theme.apply


def apply(app, zoom=None):
    fonts("before theme.apply")
    real_apply(app, zoom)
    fonts("after theme.apply")


theme.apply = apply
real_report = startup.report


def report(step, pc):
    log("report", step, pc)
    real_report(step, pc)


startup.report = report


def hook():
    from djsync.ui.app import DJSyncApp

    real = DJSyncApp.reveal

    def reveal(self):
        log("window built")
        fonts("built")
        real(self)
        log("reveal returned")
        out = os.environ["MAC_OUT"]
        QTimer.singleShot(0, lambda: fonts("exec 0"))
        QTimer.singleShot(2500, lambda: (fonts("exec 2.5 s"), self.grab().save(f"{out}/start-{style}-1.png")))
        if os.environ.get("AGAIN"):
            QTimer.singleShot(3500, lambda: (theme.apply(QApplication.instance()), fonts("again"),
                                             self.grab().save(f"{out}/start-{style}-2.png")))
        from PySide6.QtGui import QGuiApplication

        log("dpi", QGuiApplication.primaryScreen().logicalDotsPerInch(), "scale", getattr(theme, "pt_scale", lambda: 0)())
        def shots():
            for v in ("home", "library", "settings"):
                self.show_view(v)
                end = time.time() + .4
                while time.time() < end:
                    QApplication.processEvents()
                self.grab().save(f"{out}/{style}-{v}.png")

        QTimer.singleShot(5400, shots)
        if os.environ.get("DARK"):
            import subprocess

            QTimer.singleShot(3200, lambda: log("osascript", subprocess.run(["osascript", "-e", 'tell app "System Events" to tell appearance preferences to set dark mode to not dark mode'], capture_output=True, text=True, timeout=4)))
            QTimer.singleShot(4800, lambda: fonts("after dark / light"))
        QTimer.singleShot(8000, lambda: os._exit(0))

    DJSyncApp.reveal = reveal


import djsync.ui.startup as st  # noqa: E402

old = st.report


def report2(step, pc):
    old(step, pc)
    if step == st.STEP_LIBRARY:
        hook()


st.report = report2
launcher.main()

"""Police de l'application au démarrage, comme le fait ui/launcher.py (branche jetable)."""
import sys
import time

from djsync.settings import Settings
from djsync.ui import looks, splash, theme


def main(style):
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")

    def say(when):
        f = app.font()
        print("FONT", style, when, f.families(), round(f.pointSizeF(), 2), "| wanted", theme.style_family(),
              round(theme.font_pt(), 2), flush=True)

    say("before")
    real = app.setFont
    t0 = time.time()
    app.fontChanged.connect(lambda f: print("FONT   changed", round(time.time() - t0, 2), f.families(),
                                            round(f.pointSizeF(), 2), flush=True)) if hasattr(app, "fontChanged") else None
    screen = splash.Splash(app)
    print("SPLASHTIME created", round(time.time() - t0, 2), flush=True)
    from djsync.ui.app import DJSyncApp

    s = Settings()
    s.ui_style, s.welcome_done = style, True
    s.save = lambda *a, **k: None
    w = DJSyncApp(s, splash=screen)
    say("built")
    w.reveal()
    say("revealed")
    end = time.time() + 3
    while time.time() < end:
        app.processEvents()
        time.sleep(.01)
    say("after 3 s")
    w.grab().save(f"{__import__('os').environ['MAC_OUT']}/start-{style}-1.png")
    theme.apply(app)
    say("applied again")
    end = time.time() + 1
    while time.time() < end:
        app.processEvents()
        time.sleep(.01)
    say("1 s later")
    w.grab().save(f"{__import__('os').environ['MAC_OUT']}/start-{style}-2.png")


main(sys.argv[1])

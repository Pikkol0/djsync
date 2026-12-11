"""Diagnostic B146 (branche ci/diag seulement, jamais fusionné)."""
from __future__ import annotations

import sys
import time

from .qt_util import pump
from .test_v122 import demo, usb  # noqa: F401
from .test_v150_rc3 import _use, quiet  # noqa: F401


def _p(*a):
    print("DIAG", *a, flush=True)


def _timeline(app, seconds, probe):
    from PySide6.QtWidgets import QApplication

    qapp = QApplication.instance()
    out, worst, t0 = [], 0.0, time.time()
    while time.time() - t0 < seconds:
        a = time.time()
        qapp.processEvents()
        worst = max(worst, time.time() - a)
        out.append((round(time.time() - t0, 2), probe()))
        time.sleep(0.01)
    changes = [out[0]] + [x for i, x in enumerate(out[1:], 1) if x[1] != out[i - 1][1]]
    return changes, round(worst, 3)


def test_env(quiet):  # noqa: F811
    from PySide6.QtGui import QFontDatabase, QGuiApplication

    from djsync.ui import theme

    fams = set(QFontDatabase.families())
    _p("platform", sys.platform, "app font", QGuiApplication.font().family(), QGuiApplication.font().pointSizeF())
    _p("fonts", [f for f in ("Segoe UI Variable Text", "Segoe UI", "Arial", "Liberation Sans", "Roboto", "Noto Sans",
                              "Cantarell", "DejaVu Sans", "Inter", "Tahoma", ".AppleSystemUIFont", "Helvetica Neue")
                 if f in fams])
    scr = quiet.screen()
    _p("screen", scr.availableGeometry().width(), scr.availableGeometry().height(), scr.devicePixelRatio())
    for st in ("recoredbox", "vibe", "ios", "vintage"):
        _use(quiet, st)
        _p("style", st, theme.style_family(), theme.font_pt())


def test_welcome_ios(quiet):  # noqa: F811
    from djsync.ui.welcome import WelcomeDialog

    quiet.resize(1280, 690)
    w = WelcomeDialog(quiet, quiet.ctrl)
    w._path = "custom"
    for style in ("vibe", "ios", "vintage"):
        w._pick_style(style)
        w.go("appearance")
        ch, worst = _timeline(quiet, 2.0, lambda: w.scroll.verticalScrollBar().maximum())
        holder = w.scroll.widget()
        _p("welcome", style, "scroll max timeline", ch, "worst pe", worst, "viewport", w.scroll.viewport().height(),
           "holder hint", holder.sizeHint().height(), "page h", w.height())
        lay = holder.layout()
        if lay is not None:
            _p("welcome items", style, [(lay.itemAt(i).widget().objectName() or type(lay.itemAt(i).widget()).__name__,
                                         lay.itemAt(i).widget().sizeHint().height())
                                        for i in range(lay.count()) if lay.itemAt(i).widget() is not None])
    w.close()


def test_family_box(demo):  # noqa: F811
    demo.show_view("settings")
    view = demo.views["settings"]
    box = view._family_box
    _p("family", "hint", box.sizeHint().width(), "avail", view.screen().availableGeometry().width(),
       "dir", box.layout().direction().name,
       "cols", [c.sizeHint().width() for c in view._family_cols])


def test_drag(tmp_path, monkeypatch):
    from .qt_util import close_window
    from .test_v131_rc2 import _demo_app, _library_table, _visible_in_order

    app, _usb = _demo_app(tmp_path, monkeypatch)
    try:
        table = _library_table(app)
        head = table.horizontalHeader()
        order = _visible_in_order(table)
        title = table.column_index("title")
        _p("drag before", [head.sectionSize(i) for i in order], "vp", table.viewport().width(),
           "vsb", table.verticalScrollBar().isVisible(), "hsb", table.horizontalScrollBar().isVisible(),
           "policy", table.horizontalScrollBarPolicy().name)
        b = head.sectionSize(title)
        head.resizeSection(title, b + 40)
        _p("drag right after", head.sectionSize(title))
        ch, worst = _timeline(app, 1.0, lambda: (head.sectionSize(title), table.viewport().width(),
                                                  table.verticalScrollBar().isVisible()))
        _p("drag timeline", b, ch, "worst", worst)
        _p("drag after", [head.sectionSize(i) for i in order])
    finally:
        close_window(app)


def test_flash_and_toast(demo, monkeypatch):  # noqa: F811
    from PySide6.QtWidgets import QLabel

    from djsync.ui import motion, theme
    from djsync.ui.dialogs import ConfirmDialog

    motion.force(True)
    try:
        lbl = QLabel("3", demo)
        lbl.show()
        t0 = time.time()
        motion.flash_text(lbl, theme.ACCENT, theme.DIM)
        _p("flash sync", round(time.time() - t0, 3), repr(lbl.styleSheet()))
        ch, worst = _timeline(demo, 1.0, lambda: "color" in lbl.styleSheet())
        _p("flash timeline", ch, "worst", worst)
    finally:
        motion.force(None)
    monkeypatch.setattr(demo.ctrl.settings, "save", lambda *a, **k: None)
    made = []
    real = ConfirmDialog.__init__

    def spy(self, *a, **k):
        real(self, *a, **k)
        made.append(self)

    monkeypatch.setattr(ConfirmDialog, "__init__", spy)
    demo.show_view("settings")
    demo.views["settings"]._reset_defaults()
    t0 = time.time()
    made[-1]._ok()
    _p("reset ok call", round(time.time() - t0, 3))
    ch, worst = _timeline(demo, 4.0, lambda: (demo.toast_action.isVisibleTo(demo), demo.toast.isVisibleTo(demo)))
    _p("toast timeline", ch, "worst", worst)

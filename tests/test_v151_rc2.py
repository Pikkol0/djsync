"""1.5.1-rc.2 : B177 (aide Mac, première ouverture), B178 (clé reformatée pendant que DJSync l'a ouverte)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

from djsync.i18n import t

from .qt_util import pump
from .test_v122 import demo, usb  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent
unix_only = pytest.mark.skipif(sys.platform == "win32", reason="Windows refuses to remove a file that is open")


def _format(ctrl, monkeypatch):
    """La clé est toujours là, sa bibliothèque non ; rend les messages et les rapports proposés."""
    said, reports = [], []
    monkeypatch.setattr(ctrl, "message", lambda kind, text: said.append((kind, text)))
    monkeypatch.setattr(ctrl.error_reporter, "report", lambda *a: reports.append(a))
    drive = ctrl.drive
    drive.db_path.rename(drive.db_path.with_name("parti.db"))
    assert drive.root.exists() and ctrl.base_gone() and not ctrl.drive_gone()
    return said, reports, [("warn", t("msg.drive_unplugged", drive=drive.label or str(drive.root)))]


@unix_only
def test_b178_seen_by_the_watch_then_late_errors_stay_hidden(demo, monkeypatch):  # noqa: F811
    from sqlcipher3 import dbapi2

    ctrl = demo.ctrl
    said, reports, expected = _format(ctrl, monkeypatch)
    ctrl._poll()
    assert pump(demo, 6, lambda: ctrl.library is None)
    ctrl._on_error(dbapi2.OperationalError("disk I/O error"))        # lecture lancée avant
    assert said == expected and not reports
    ctrl._on_error(ValueError("something else"))                     # une vraie erreur reste montrée
    assert said[-1][0] == "error" and len(reports) == 1


@unix_only
def test_b178_seen_by_an_error_before_the_watch(demo, monkeypatch):  # noqa: F811
    from sqlcipher3 import dbapi2

    ctrl = demo.ctrl
    said, reports, expected = _format(ctrl, monkeypatch)
    ctrl._on_error(dbapi2.OperationalError("disk I/O error"))
    ctrl._on_error(dbapi2.OperationalError("disk I/O error"))
    assert ctrl.library is None and said == expected and not reports


def test_b177_mac_help_covers_old_macos_and_the_computer():
    for name, words in {
        "docs/INSTALL.md": ("right-click", "System Preferences", "folder on your", "Open Anyway"),
        "docs/INSTALL.fr.md": ("clic droit", "Préférences Système", "dossier de votre Mac", "Ouvrir quand même"),
        "packaging/release_notes.py": ("right-click", "System Preferences", "folder on your Mac"),
        "site/index.html": ("right-click", "clic droit", "folder on your Mac", "dossier du Mac"),
        "site/guide.html": ("right-click", "clic droit", "System Preferences", "Préférences Système"),
    }.items():
        text = (ROOT / name).read_text(encoding="utf-8")
        assert all(w in text for w in words), name

"""Release notes for a GitHub release, built from the README (single source of truth).

    python packaging/release_notes.py v1.0.0 > notes.md      # also checks the tag against djsync.__version__

Takes the version's row of the README "Version history" table, adds the download and installation
steps (Windows, macOS, Linux). Exit code 1 if the tag does not match the version written in djsync/__init__.py
(a "-rc.1" / "-beta" suffix is allowed: it marks a pre-release of that version).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

INSTALL = """## Download
| Your computer | File |
|---|---|
| **Windows** 10 / 11 | **DJSync.exe** |
| **macOS** 14+ (Apple silicon: M1, M2, M3…) — *beta* | **DJSync-macOS.dmg** |
| **macOS** 11+ (Intel Mac) — *beta* | **DJSync-macOS-Intel.dmg** |
| **Linux** x86-64 — *beta* | **DJSync-Linux-x86_64.tar.gz** |

Put it on your USB drive (or anywhere on the computer) and open it: nothing is installed on the
computer, your settings stay next to DJSync and are kept across updates.

- **Windows**: double-click DJSync.exe. SmartScreen warns about an unknown publisher (unsigned app):
  *More info* ▸ *Run anyway*. The first launch takes a moment (DJSync prepares its files once).
- **macOS**: open the .dmg, drag DJSync onto your USB drive (Finder sidebar) or into a folder on your Mac, then
  open that copy, not the one in the .dmg. First time only (app not signed by Apple): *System Settings* ▸
  *Privacy & Security* ▸ **Open Anyway**; on macOS 11 or 12, right-click DJSync ▸ **Open**, or
  *System Preferences* ▸ *Security & Privacy* ▸ *General* ▸ **Open Anyway**.
- **Linux**: extract the DJSync folder to the drive and run `DJSync/DJSync`.

To update: from 1.2.0-rc.4, *Settings ▸ DJSync ▸ Update* does it in the app; otherwise replace DJSync with the new one. Close Rekordbox while DJSync writes to a library, and
keep a copy of your drive. SHA-256 checksums: the `.sha256` files.

Installation guide: [English](https://github.com/Pikkol0/djsync/blob/main/docs/INSTALL.md) ·
[français](https://github.com/Pikkol0/djsync/blob/main/docs/INSTALL.fr.md) · Testing DJSync:
[tester guide](https://github.com/Pikkol0/djsync/blob/main/docs/TESTING.md)
"""


def package_version() -> str:
    text = (ROOT / "djsync" / "__init__.py").read_text(encoding="utf-8")
    return re.search(r'__version__\s*=\s*"([^"]+)"', text).group(1)


def history_row(version: str) -> str:
    for line in (ROOT / "README.md").read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        # 1.4.3 : « **1.4.3** (rc.1) » est la ligne de la 1.4.3 (gras et précision entre parenthèses ignorés)
        name = cells[0].replace("*", "").split(" ", 1)[0] if cells else ""
        if len(cells) >= 2 and name == version:
            return cells[1]
    return ""


def as_list(changes: str) -> str:
    """1.3.2 : notes lisibles : une puce par rubrique (« **Duplicates**: … ») au lieu d'un seul paragraphe."""
    import re

    parts = [p.strip() for p in re.split(r"(?=\*\*[^*]{1,40}\*\*\s*[:(])", changes) if p.strip()]
    if len(parts) < 2:
        return changes
    return "\n".join(f"- {p.rstrip('.').strip()}." if not p.endswith(('.', '!', ')')) else f"- {p}" for p in parts)


def main(tag: str) -> int:
    wanted = tag.lstrip("v")
    base = wanted.split("-", 1)[0]
    current = package_version()
    if base != current:
        print(f"Tag {tag} does not match djsync.__version__ = {current}", file=sys.stderr)
        return 1
    # 1.4.0-rc.2 : la ligne de la rc elle-même (« 1.4.0-rc.2 ») si elle existe, sinon celle de la version
    changes = as_list(history_row(wanted) or history_row(current)) or "See the README version history."
    title = "Pre-release" if "-" in wanted else "Release"
    thanks = ""
    try:                                         # 1.3.1 (C55) : remerciements, même texte que le README
        sys.path.insert(0, str(ROOT))
        from djsync.credits import thanks_text

        thanks = f"\n\n<sub>{thanks_text('en')}</sub>"             # 1.4.5 : discret, sans emoji
    except Exception:  # noqa: BLE001 - les notes partent quand même
        pass
    print(f"**{title} {wanted}**\n\n## What's new\n{changes}{thanks}\n\n{INSTALL}")
    return 0


if __name__ == "__main__":
    # Windows writes redirected output in the ANSI code page (cp1252), which has no "▸" or "·":
    # always UTF-8, which is also what GitHub expects for the notes file.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else f"v{package_version()}"))

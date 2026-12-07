"""1.4.5 (C243–C246) : petits fichiers joints à chaque release ; l'app en télécharge un par jour
(djsync/core/usage.py) et GitHub compte les téléchargements de chacun. Aucune donnée personnelle.

Usage : python packaging/usage_assets.py <dossier>"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from djsync.core.usage import all_assets  # noqa: E402


def main(folder: str) -> int:
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    for name in all_assets():
        (out / name).write_text("DJSync usage signal (counted by GitHub, no personal data).\n", encoding="utf-8")
    print("\n".join(all_assets()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "usage"))

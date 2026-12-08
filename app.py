# Copyright (C) 2026 Pikkol0 - DJSync, GPL-3.0 (see LICENSE and NOTICE.md: the DJSync name is not covered by the GPL)
"""DJSync entry point:  python app.py   (or DJSync.exe once built)."""
from djsync.ui.launcher import main

if __name__ == "__main__":
    import multiprocessing

    multiprocessing.freeze_support()     # 1.4.3 (A1-6) : processus d'analyse de l'exe (Windows, macOS)
    raise SystemExit(main())

"""1.5.0 (B163) : un ancien DJSync encore ouvert ne bloque plus l'installation de la nouvelle version."""
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_b163_analysis_processes_really_stop_at_shutdown():
    from djsync.analysis import pool

    ex = pool._get_executor(1)
    ex.submit(time.sleep, 60)                       # un long son en cours d'analyse
    deadline = time.monotonic() + 30
    while not ex._processes and time.monotonic() < deadline:
        time.sleep(0.1)
    procs = list(ex._processes.values())
    assert procs
    t0 = time.monotonic()
    pool.shutdown()
    for p in procs:
        p.join(5)
        assert not p.is_alive()
    assert time.monotonic() - t0 < 10
    assert pool._executor is None
    pool.shutdown()                                 # deux fois : sans effet


def test_b163_launcher_waits_then_offers_to_close_the_old_app():
    src = (ROOT / "packaging" / "launcher" / "launcher.c").read_text(encoding="utf-8")
    assert "CreateToolhelp32Snapshot" in src and "QueryFullProcessImageNameW" in src
    assert "wait_app_closed(app, 10000)" in src and "MB_YESNO" in src
    # rien n'est effacé avant d'avoir libéré l'ancienne version
    assert src.index("free_old_app(app)") < src.index('swprintf(pattern, MAX_PATH * 2, L"%ls\\\\*", base);')
    # vrai code d'erreur, plus de conseil « clé pleine » pour un fichier verrouillé
    assert "g_rm_error" in src and "fail_plain(L\"A file of the previous version is still in use" in src
    assert "An older DJSync is still open: close it, then start DJSync again\", GetLastError()" not in src

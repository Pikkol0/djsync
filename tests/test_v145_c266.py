"""1.4.5 (C266 A) : photo quotidienne de popularité (tools/stats/popularity_snapshot.py)."""
from __future__ import annotations

import importlib.util
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location("popularity_snapshot", ROOT / "tools/stats/popularity_snapshot.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_c266_snapshot_keeps_history_and_separates_usage_files():
    m = _mod()
    old = {"days": [{"d": "2026-12-01", "views": 3, "views_u": 2}],
           "referrers_max": [{"referrer": "reddit.com", "count": 11, "uniques": 9}]}
    repo = {"stargazers_count": 15, "forks_count": 3, "subscribers_count": 0, "open_issues_count": 0,
            "created_at": "2026-10-19T06:02:50Z"}
    rels = [{"tag_name": "v1.4.5-rc.1", "published_at": "2026-12-07T18:59:04Z", "prerelease": True, "assets": [
        {"name": "DJSync.exe", "download_count": 6}, {"name": "DJSync.exe.sha256", "download_count": 9},
        {"name": "usage-windows-new-ok.txt", "download_count": 2}, {"name": "usage-linux-back-crash.txt", "download_count": 0}]}]
    views = {"views": [{"timestamp": "2026-12-08T00:00:00Z", "count": 40, "uniques": 20}]}
    refs = [{"referrer": "pikkol0.github.io", "count": 3, "uniques": 3}, {"referrer": "reddit.com", "count": 4, "uniques": 4}]
    doc = m.snapshot(old, repo, [{"starred_at": "2026-12-07T20:31:10Z"}], rels, views, {"clones": []}, refs, [],
                     datetime(2026, 12, 9, 5, 0, tzinfo=timezone.utc), "github-actions")
    days = {d["d"]: d for d in doc["days"]}
    assert days["2026-12-01"]["views"] == 3 and days["2026-12-08"]["views"] == 40   # historique gardé
    today = days["2026-12-09"]
    assert today["stars"] == 15 and today["dl_total"] == 6 and today["installs"] == 2
    assert today["use"] == {"v1.4.5-rc.1": {"windows-new-ok": 2}}
    best = {r["referrer"]: r["count"] for r in doc["referrers_max"]}
    assert best == {"reddit.com": 11, "pikkol0.github.io": 3} and doc["by"] == "github-actions"


def test_c265_site_star_placeholders_and_counter_hook():
    for name in ("index.html", "guide.html"):
        html = (ROOT / "site" / name).read_text(encoding="utf-8")
        assert "__STARS__" in html and "<!--GOATCOUNTER-->" in html
        assert html.count('class="en">Star on GitHub') == html.count('lang="fr">Étoile sur GitHub')
    wf = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8")
    assert "__STARS__" in wf and "GOATCOUNTER_CODE" in wf and "schedule" in wf


def test_b139_public_calls_use_the_builtin_token(monkeypatch):
    """B139 : étoiles, dépôt et releases avec PUBLIC_TOKEN ; trafic avec STATS_TOKEN (GH_TOKEN)."""
    import importlib.util
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("snap_b139", root / "tools/stats/popularity_snapshot.py")
    snap = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(snap)
    seen = []

    class Done:
        returncode = 0
        stdout = "[]"
        stderr = ""

    def fake_run(cmd, capture_output, text, env):
        seen.append((cmd[2], env.get("GH_TOKEN")))
        return Done()

    monkeypatch.setenv("GH_TOKEN", "stats")
    monkeypatch.setenv("PUBLIC_TOKEN", "builtin")
    monkeypatch.setattr(snap.subprocess, "run", fake_run)
    snap.gh("repos/x/stargazers", public=True)
    snap.gh("repos/x/traffic/views")
    assert seen == [("repos/x/stargazers", "builtin"), ("repos/x/traffic/views", "stats")]
    wf = (root / ".github/workflows/stats.yml").read_text(encoding="utf-8")
    assert "PUBLIC_TOKEN: ${{ github.token }}" in wf
    src = (root / "tools/stats/popularity_snapshot.py").read_text(encoding="utf-8")
    assert src.count("public=True") == 3

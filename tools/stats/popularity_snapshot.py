"""Photo quotidienne de la popularité du dépôt et des releases (1.4.5, C266 A).

    python tools/stats/popularity_snapshot.py <ancien.json|-> > nouveau.json

Lancé chaque jour par .github/workflows/stats.yml (jeton STATS_TOKEN : le trafic du dépôt demande
« Administration : lecture »), qui garde le résultat sur la branche `stats` (popularity.json). La page de
suivi (document meta/popularity) en est une copie.

<ancien.json> : la photo précédente (document nu, ou champ "data") ; "-" s'il n'y en a pas.
Garde l'historique : GitHub n'affiche les vues et clones que sur 14 jours, les téléchargements et étoiles
qu'au moment présent ; c'est ce cumul jour après jour qui donne les courbes.

C247 : les fichiers du signal d'usage (usage-<système>-<new|back>-<ok|crash>.txt, C243–C246) ne comptent pas
dans les téléchargements ; leurs totaux sont gardés à part, par release : days[].use = {tag: {"windows-new-ok": n}}.
- Installations = somme des « new » (un seul « new » par installation) ;
- Appareils actifs par jour = écart du total des signaux d'une photo à l'autre ;
- Plantages = part des « crash » parmi les signaux, par système et par version.
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

REPO = os.environ.get("GITHUB_REPOSITORY") or "Pikkol0/djsync"


def gh(path, accept=None, public=False):
    """B139 : les données publiques (dépôt, étoiles, releases) passent par PUBLIC_TOKEN (le jeton intégré
    d'Actions) ; un jeton « fine-grained » reçoit 403 sur la liste des étoiles. STATS_TOKEN (GH_TOKEN) ne sert
    plus qu'au trafic."""
    cmd = ["gh", "api", path] + (["-H", f"Accept: {accept}"] if accept else [])
    env = dict(os.environ)
    if public and env.get("PUBLIC_TOKEN"):
        env["GH_TOKEN"] = env["PUBLIC_TOKEN"]
    out = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if out.returncode:
        raise SystemExit(f"gh api {path}: {out.stderr.strip()}")
    return json.loads(out.stdout)


def load(path):
    if path == "-" or not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    return doc.get("data", doc) if isinstance(doc, dict) else {}


def is_usage(name):
    return name.startswith("usage-") and name.endswith(".txt")


def usage_key(name):
    """usage-windows-new-ok.txt -> windows-new-ok"""
    return name[len("usage-"):-len(".txt")]


def snapshot(old, repo, stars, rels, views, clones, refs, paths, now, by):
    days = {d["d"]: d for d in old.get("days", [])}
    today = now.strftime("%Y-%m-%d")
    for kind, data in (("views", views.get("views", [])), ("clones", clones.get("clones", []))):
        for x in data:                                    # 14 derniers jours : GitHub fait foi, on écrase
            rec = days.setdefault(x["timestamp"][:10], {"d": x["timestamp"][:10]})
            rec[kind], rec[kind + "_u"] = x["count"], x["uniques"]

    dl, use = {}, {}
    for r in rels:
        assets = r["assets"]
        dl[r["tag_name"]] = sum(a["download_count"] for a in assets
                                if not a["name"].endswith(".sha256") and not is_usage(a["name"]))
        u = {usage_key(a["name"]): a["download_count"] for a in assets if is_usage(a["name"]) and a["download_count"]}
        if u:
            use[r["tag_name"]] = u
    rec = days.setdefault(today, {"d": today})
    rec.update(stars=repo["stargazers_count"], forks=repo["forks_count"], watchers=repo["subscribers_count"],
               issues=repo["open_issues_count"], dl_total=sum(dl.values()), dl=dl, use=use,
               use_total=sum(sum(u.values()) for u in use.values()),
               installs=sum(n for u in use.values() for k, n in u.items() if "-new-" in k))

    seen = {x["referrer"]: x for x in old.get("referrers_max", [])}
    for x in refs:                                        # borne basse : le plus haut total sur 14 j déjà vu
        if x["count"] > seen.get(x["referrer"], {}).get("count", -1):
            seen[x["referrer"]] = x
    releases = [{"tag": r["tag_name"], "at": r["published_at"], "pre": r["prerelease"]} for r in rels if r.get("published_at")]
    return {
        "at": now.isoformat(timespec="seconds"), "by": by,
        "created": repo["created_at"], "stars_at": sorted(s["starred_at"] for s in stars),
        "days": sorted(days.values(), key=lambda d: d["d"]),
        "referrers": refs, "referrers_max": sorted(seen.values(), key=lambda x: -x["count"]),
        "paths": paths, "releases": releases,
    }


def main():
    old = load(sys.argv[1] if len(sys.argv) > 1 else "-")
    doc = snapshot(
        old,
        gh(f"repos/{REPO}", public=True),
        gh(f"repos/{REPO}/stargazers?per_page=100", "application/vnd.github.star+json", public=True),
        gh(f"repos/{REPO}/releases?per_page=100", public=True),
        gh(f"repos/{REPO}/traffic/views"),
        gh(f"repos/{REPO}/traffic/clones"),
        gh(f"repos/{REPO}/traffic/popular/referrers"),
        gh(f"repos/{REPO}/traffic/popular/paths"),
        datetime.now(timezone.utc),
        os.environ.get("SNAPSHOT_BY", "claude"),
    )
    print(json.dumps(doc, ensure_ascii=False))


if __name__ == "__main__":
    main()

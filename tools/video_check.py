"""OUTIL DE DÉVELOPPEMENT : contrôle d'une vidéo V01 (1.4.5, version 3).

    python tools/video_check.py video.mp4 events.voice.json out_dir/ [--per 12] [--speed 1.0]

* blancs : écart entre la fin d'une réplique et le début de la suivante (au plus 0,3 s) ;
* une image au milieu de chaque réplique, assemblées en planches numérotées (out_dir/sheet-NN.jpg) avec la
  réplique en légende, pour vérifier que ce qui est dit se voit au même moment.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("video", type=Path)
    ap.add_argument("events", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--per", type=int, default=12)
    ap.add_argument("--speed", type=float, default=0.0)
    ap.add_argument("--max-gap", type=float, default=0.3)
    args = ap.parse_args()
    import tour_voice

    if args.speed:
        tour_voice.SPEED = args.speed
    data = json.loads(args.events.read_text(encoding="utf-8"))
    lines = [(e["t"], e["text"], tour_voice.line(e["text"])[1]) for e in data["events"] if e["kind"] == "say"]
    args.out.mkdir(parents=True, exist_ok=True)
    bad = 0
    for (t0, a, d0), (t1, b, _d1) in zip(lines, lines[1:]):
        gap = t1 - (t0 + d0)
        if gap > args.max_gap + 0.02:
            bad += 1
            print(f"GAP {gap:4.1f} s at {t0 + d0:6.1f} s  after: {a[:50]!r}")
        elif gap < -0.05:
            bad += 1
            print(f"OVERLAP {-gap:4.1f} s at {t1:6.1f} s  before: {b[:50]!r}")
    print(f"{len(lines)} lines, {bad} gap/overlap problem(s), video {data['duration']:.1f} s")
    from PIL import Image, ImageDraw, ImageFont

    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    thumbs = []
    for i, (t0, text, d) in enumerate(lines):
        png = args.out / f"line-{i:03d}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t0 + d / 2:.2f}", "-i", str(args.video), "-frames:v",
                        "1", "-vf", "scale=640:-1", str(png)], check=True)
        thumbs.append((i, t0, text, png))
    for s, k in enumerate(range(0, len(thumbs), args.per)):
        group = thumbs[k:k + args.per]
        ims = [Image.open(p) for *_x, p in group]
        w, h = ims[0].size
        cols = 3 if h < w else 4
        rows = (len(ims) + cols - 1) // cols
        cap = 96
        sheet = Image.new("RGB", (cols * w, rows * (h + cap)), (20, 20, 24))
        d = ImageDraw.Draw(sheet)
        for j, ((i, t0, text, _p), im) in enumerate(zip(group, ims)):
            x, y = (j % cols) * w, (j // cols) * (h + cap)
            sheet.paste(im, (x, y))
            words, row, out = text.split(), "", []
            for wd in words:
                if len(row) + len(wd) > (48 if cols == 3 else 38):
                    out.append(row)
                    row = ""
                row += wd + " "
            out.append(row)
            d.text((x + 8, y + h + 4), f"#{i} {t0:.1f}s  " + "\n".join(out[:3]), fill=(230, 230, 230), font=font)
        sheet.save(args.out / f"sheet-{s:02d}.jpg", quality=80)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

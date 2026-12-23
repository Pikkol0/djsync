"""Planches des captures, écrites en base64 dans le journal (branche jetable)."""
import base64
import glob
import io
import os

from PIL import Image

os.chdir(os.environ["MAC_OUT"])


def sheet(name, files, cols, w):
    ims = [Image.open(f).convert("RGB") for f in files if os.path.exists(f)]
    ims = [i.resize((w, int(i.height * w / i.width)), Image.LANCZOS) for i in ims]
    h = max(i.height for i in ims)
    s = Image.new("RGB", (cols * w, -(-len(ims) // cols) * h))
    for k, i in enumerate(ims):
        s.paste(i, (k % cols * w, k // cols * h))
    b = io.BytesIO()
    s.save(b, "JPEG", quality=70)
    t = base64.b64encode(b.getvalue()).decode()
    for k in range(0, len(t), 4000):
        print(f"B64 {name} {t[k:k + 4000]}", flush=True)


S = ["recoredbox", "vibe", "ios", "vintage"]
sheet("lib", [f"{s}-library.png" for s in S], 2, 950)
sheet("home", [f"{s}-home.png" for s in S], 2, 800)
sheet("settings", [f"{s}-settings.png" for s in S], 2, 800)
sheet("start", sorted(glob.glob("start-*.jpg")), 5, 420)
sheet("icon", ["icon.png", "splash-10.png", "splash-60.png"], 3, 400)

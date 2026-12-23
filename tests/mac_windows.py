"""Fenêtres à l'écran pendant le démarrage (branche jetable) : mac_windows.py <nb> <commande...>."""
import os
import subprocess
import sys
import time

import Quartz

for n in range(1, int(sys.argv[1]) + 1):
    t0 = time.time()
    p = subprocess.Popen(sys.argv[2:], env={**os.environ, "T0": str(t0)})
    seen, shot = {}, set()
    while time.time() - t0 < 20 and p.poll() is None:
        for w in Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly, 0):
            if w["kCGWindowOwnerPID"] != p.pid:
                continue
            b = w["kCGWindowBounds"]
            k = f'{int(b["Width"])}x{int(b["Height"])}'
            now = time.time() - t0
            if k not in seen:
                seen[k] = [now, now]
            seen[k][1] = now
            if int(b["Width"]) == 320 and n == 1 and len(shot) < 3 and now - seen[k][0] >= len(shot) * .8 + .15:
                shot.add(len(shot))
                subprocess.run(["screencapture", "-x", "-t", "jpg", f"{os.environ['MAC_OUT']}/splash-{len(shot)}.jpg"])
        if "1024x684" in seen and time.time() - t0 - seen["1024x684"][0] > 6:
            break
        time.sleep(.02)
    print("LAUNCH", n, {k: [round(x, 2) for x in v] for k, v in seen.items()}, flush=True)
    if p.poll() is None:
        p.terminate()
        p.wait()
    time.sleep(1)

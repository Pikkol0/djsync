"""1.4.0 : tests d'interface sur la clé de démonstration (fixtures de test_v122)."""
from .test_v122 import demo, usb  # noqa: F401


# ------------------------------------------------------------------ C50 : choix de couleur discret
def test_color_choice_is_one_button_with_a_menu(demo):  # noqa: F811
    from PySide6.QtWidgets import QToolButton

    from djsync.ui import theme
    from djsync.ui.palettes import PALETTES, RETIRED

    from .qt_util import pump

    assert all(v in PALETTES for v in RETIRED.values())
    demo.show_view("settings")
    view = demo.views["settings"]
    view.show_section("accessibility")                         # 1.4.4 (C225) : couleurs dans Accessibilité
    pump(demo, 0.3)
    btn = view.theme_btn
    assert isinstance(btn, QToolButton) and len(view._swatches) == len(PALETTES)   # 1.4.2 (C205) : en colonnes
    assert btn.height() <= theme.px(48)                       # une ligne, plus une grille de 2 × 10
    red_text = view._swatches["red"].text()
    view._swatches["red"].trigger()
    pump(demo, 0.3)
    assert demo.ctrl.settings.theme == "red" and theme.ACCENT.upper() == PALETTES["red"].upper()
    assert demo.views["settings"].theme_btn.text() == red_text              # vue reconstruite (B23)


# ------------------------------------------------------------------ C10.2 : Soulseek (client simulé)
import shutil  # noqa: E402
import subprocess  # noqa: E402
from types import SimpleNamespace  # noqa: E402

import pytest  # noqa: E402


def _res(user, path, ext, bitrate=0, duration=269, free=True, queue=0, speed=1_000_000, size=30_000_000):
    from djsync.core.soulseek import SlskResult

    return SlskResult(user, path, size, ext, bitrate=bitrate, duration=duration, free_slot=free, queue=queue,
                      speed=speed, sample_rate=44100 if ext in ("flac", "wav") else 0,
                      bit_depth=16 if ext in ("flac", "wav") else 0)


def test_soulseek_results_are_parsed_and_ranked():
    from djsync.core.soulseek import from_aioslsk, rank

    item = SimpleNamespace(filename="@@music\\Bicep\\Isles\\03 - Bicep - Glue.flac", filesize=31_000_000,
                           extension="flac", attributes=[SimpleNamespace(key=1, value=269),
                                                         SimpleNamespace(key=4, value=44100),
                                                         SimpleNamespace(key=5, value=24)])
    peer = SimpleNamespace(username="a", has_free_slots=True, avg_speed=900_000, queue_size=0, shared_items=[item])
    [r] = from_aioslsk(peer)
    assert (r.ext, r.duration, r.bit_depth, r.lossless, r.name) == ("flac", 269, 24, True, "03 - Bicep - Glue.flac")
    assert r.quality_label() == "FLAC · 24 bit · 44.1 kHz" and r.folder == "Isles"
    pool = [
        _res("b", "x\\Bicep - Glue.mp3", "mp3", bitrate=128),
        _res("c", "x\\Bicep - Glue.mp3", "mp3", bitrate=320),
        _res("d", "x\\Bicep - Glue (Live).wav", "wav", duration=420),     # durée très différente : recule
        _res("e", "x\\Other - Song.flac", "flac"),                       # pas pertinent : retiré
        _res("f", "x\\Bicep - Glue.jpg", "jpg"),                         # pas de l'audio : retiré
        r,
    ]
    ranked = rank(pool, "Bicep Glue", duration=269)
    assert [x.username for x in ranked] == ["a", "c", "b", "d"]


def test_soulseek_track_name_from_the_file():
    from djsync.ui.ctrl.soulseek import track_of

    tr = track_of(_res("u", "@@a\\Isles\\03 - Bicep - Glue.flac", "flac"))
    assert (tr.artist, tr.title, tr.album, tr.source, tr.source_label) == ("Bicep", "Glue", "Isles", "soulseek", "Soulseek")
    assert tr.video_id.startswith("slsk:") and tr.slsk is not None


class FakeClient:
    def __init__(self, folder, files):
        from djsync.core.soulseek import Metrics

        self.folder, self.files, self.metrics = folder, files, Metrics()
        self.started = False

    @property
    def connected(self):
        return self.started

    def start(self):
        self.started = self.metrics.connected = True
        self.metrics.down.extend([0, 200_000, 800_000])
        self.metrics.up.extend([0, 0, 10_000])

    def stop(self):
        self.started = False

    def search(self, query, duration=0, on_partial=None):
        if on_partial:
            on_partial(self.files[:1])
        return list(self.files)

    def download(self, result, progress=None, should_stop=None, stall=0.0, **kw):
        if progress:
            progress(50.0, "downloading")
        src = self.made[result.path]
        out = self.folder / src.name
        shutil.copyfile(src, out)
        return out


def _flac(path, cutoff=0):
    tmp = path.with_suffix(".src.flac")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "anoisesrc=d=25:c=pink:a=0.3",
                    "-ar", "44100", str(tmp)], check=True)
    if cutoff:
        mp3 = path.with_suffix(".lossy.mp3")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(tmp), "-b:a", "128k", "-cutoff", str(cutoff),
                        str(mp3)], check=True)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(mp3), str(path)], check=True)
        mp3.unlink()
        tmp.unlink()
    else:
        tmp.replace(path)
    return path

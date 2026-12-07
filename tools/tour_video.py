"""OUTIL DE DÉVELOPPEMENT : visite complète de DJSync 1.4.5 en paysage (1920 x 1080), avec voix off, pour
YouTube (V01). Script et storyboard : doc « DJSync V01 — scripts et storyboards des vidéos (1.4.5) ».

    python tools/tour_video.py out/ [--only 0,3,7] [--fps 30] [--dry]

Chaque chapitre est tourné dans sa propre appli (données de démo neuves, tools/tour_demo.py) et donne
out/chNN.mp4 + out/chNN.mp4.voice.json ; puis tout est assemblé dans out/djsync-tour.mp4 avec la voix
(Kokoro), la musique et les bruitages (tools/tour_voice.py), et out/djsync-tour.srt. Vraie interface hors
écran, artistes inventés, aucun réseau ; le pointeur clique les vrais boutons.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

import video_kit as vk  # noqa: E402

CANVAS = (1920, 1080)
APP = (1600, 900)                     # fenêtre de l'appli (zoom 120 %), à l'échelle 1 dans le cadre
DISPLAY = (160, 76, 1600, 900)
BASE = Path("/tmp/djsync_tour")
THEME = "default"
CTA = "github.com/Pikkol0/djsync"


# ============================================================================ outils de scène
def say(s: vk.Studio, text: str) -> None:
    """Réplique de la voix off : attend la fin de la précédente, puis la note à cet instant."""
    s.pace()
    s.say(text)


def finish(s: vk.Studio, tail: float = 0.6) -> None:
    s.pace()
    s.hold(tail)


def nav(s: vk.Studio, app: Any, key: str, after: float = 0.6) -> None:
    s.click(app._nav[key], after=after)


def find_button(root: Any, text: str) -> Any:
    from PySide6.QtWidgets import QAbstractButton

    return next(b for b in root.findChildren(QAbstractButton) if b.isVisible() and b.text().startswith(text))


def ok_button(dlg: Any) -> Any:
    """Bouton principal (par défaut) d'une fenêtre."""
    from PySide6.QtWidgets import QPushButton

    return next(b for b in dlg.findChildren(QPushButton) if b.isVisible() and b.isDefault())


def row_rect(table: Any, title: str, key: str = "") -> Any:
    from PySide6.QtCore import QRect

    row = next(r for r in table.all_rows() if getattr(r.data, "title", None) == title)
    i = table._index_of(row.iid)
    col = table.column_index("title")
    table.scrollTo(table._model.index(i, col))
    if key:
        return table.visualRect(table._model.index(i, table.column_index(key)))
    first = table.visualRect(table._model.index(i, col))
    return QRect(0, first.y(), table.viewport().width(), first.height())


def nav_rect(lib: Any, iid: str) -> Any:
    return lib.nav.visualItemRect(lib._items[iid])


def playlist_iid(app: Any, name: str) -> str:
    pid = next(p.playlist_id for p in app.ctrl.playlists if p.name == name)
    return f"p{pid}"


def press_enter(widget: Any) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    QTest.keyClick(widget, Qt.Key_Return)


def type_lines(s: vk.Studio, widget: Any, text: str, cps: float = 30) -> None:
    """Comme Studio.type, avec des retours à la ligne (champ de liste)."""
    for k, part in enumerate(text.split("\n")):
        if k:
            if hasattr(widget, "insertPlainText"):
                widget.insertPlainText("\n")
            else:
                widget.setText(widget.text() + "\n")
        s.type(widget, part, cps=cps)


def frame_on(s: vk.Studio, widget: Any, width: float, dy: float = 0.4) -> None:
    s.pump(0.05)
    s.frame()
    s.focus(widget, width, dy=dy)


# ============================================================================ chapitres
def ch0_idea(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    """Le principe en dessins simplifiés (le même que la pub, en paysage)."""
    import idea_video

    idea_video.run(s)


def ch0_intro(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    home, lib = app.views["home"], app.views["library"]
    s.card(["DJSync", "From a playlist to your CDJs."], 2.2)
    s.cut()
    app.show_view("home")
    s.pump(0.5)
    s.zoom(250, 50, 1083, now=True)
    say(s, "You've got a playlist. You've got a USB drive. And a gig on Saturday.")
    s.click(home.omnibar, after=0.2)
    import tour_service

    s.type(home.omnibar, tour_service.SPOTIFY_PLAYLIST, cps=40)
    s.hold(0.6)
    s.cut()
    app.show_view("library")
    lib.nav.setCurrentItem(lib._items[playlist_iid(app, "Peak time")])
    s.pump(0.6)
    s.zoom(467, 75, 1133, now=True)
    say(s, "DJSync finds the tracks, downloads them, and analyses everything: BPM, key, beat grid and waveforms.")
    s.zoom(750, 75, 833)
    s.hold(2.6)
    s.cut()
    app.show_view("home")
    s.pump(0.4)
    s.full(now=True)
    say(s, "Then it writes them straight to your Rekordbox USB drive. Without Rekordbox.")
    s.focus(app.eject_btn, 700, dy=0.7)
    s.hold(1.0)
    s.click(app.eject_btn, after=1.2)
    s.cut()
    say(s, "It's free, it's open source, and it runs right from the drive. Let's take the full tour.")
    s.card(["Free · Open source", "Windows · macOS · Linux"], 4.0, cta=CTA)
    finish(s)


def ch1_install(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    from djsync.ui.welcome import WelcomeDialog

    s.voice_over_scenes = True
    say(s, "First, download one single file from the releases page on GitHub, and put it on your USB drive. "
           "Nothing to install on the computer.")
    s.choose_os(4.6, ("Download one file", "then copy it to your USB drive"),
                [("Windows", "DJSync.exe"), ("macOS", "DJSync.app"), ("Linux", "DJSync folder")])
    s.cut()
    s.plug(4.4, "EMPTY", "DJSync", ("Plug in the drive, open DJSync", "same drive, any computer"))
    s.cut()
    s.wait_until(lambda: s.dialog(WelcomeDialog) is not None, timeout=8)
    d = s.dialog(WelcomeDialog)
    frame_on(s, d, 1250, dy=0.42)
    say(s, "On first launch, you get one welcome screen. Pick your language, a ready-made theme, the zoom, "
           "and the YouTube quality.")
    s.click(find_button(d, "English"), after=0.5)
    s.click(find_button(d, "Neon"), after=0.9)
    s.click(find_button(d, "Club"), after=0.8)
    s.spot(d.zoom_lbl, pad=10)
    s.hold(1.2)
    s.unspot()
    say(s, "Don't worry: all of this can be changed later in Settings.")
    s.click(d.start_btn, after=0.8)
    s.pump(0.6)
    home = app.views["home"]
    s.full()
    s.hold(0.4)
    btn = find_button(home.cards, "Prepare this drive")
    s.focus(btn, 1300, dy=0.4)
    say(s, "A blank drive shows up with Prepare this drive. DJSync creates the PIONEER folder your players need, "
           "without Rekordbox, and it never touches your other files.")
    s.spot(btn.parentWidget(), pad=8)
    s.hold(1.4)
    s.unspot()
    s.click(btn, after=0.8)
    from djsync.ui.dialogs import ConfirmDialog

    cd = s.dialog(ConfirmDialog)
    if cd is not None:
        frame_on(s, cd, 1200)
        s.hold(1.0)
        s.click(ok_button(cd), after=1.0)
    s.wait_until(lambda: (ctx["empty"] / "PIONEER").exists(), timeout=8)
    s.sfx("ding")
    s.full()
    say(s, "A drive already prepared by Rekordbox 6 or 7 simply opens as it is.")
    s.hold(2.0)
    finish(s)


def ch2_home(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    home = app.views["home"]
    app.show_view("home")
    s.pump(0.5)
    s.full(now=True)
    cards = [home.cards_lay.itemAt(i).widget() for i in range(home.cards_lay.count())]
    cards = [c for c in cards if c is not None]
    say(s, "Home shows your libraries: each USB drive, and the Rekordbox collection of this computer. "
           "You can work on either.")
    s.focus(cards[0], 1000, dy=0.35)
    s.spot(cards[0])
    s.hold(2.4)
    if len(cards) > 1:
        s.spot(cards[1])
        s.hold(2.0)
    s.unspot()
    say(s, "The main actions are right here: download, analyse, prepare a drive, clean up your tags, "
           "transfer playlists, and live mode.")
    s.zoom(217, 317, 1250)
    s.spot(home.actions_row)
    s.hold(5.5)
    s.unspot()
    say(s, "The sidebar takes you everywhere, and Control K searches a track or pastes a link from any page.")
    s.full()
    s.spot(app.nav_area)
    s.hold(2.4)
    s.unspot()
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    app.show_view("library")
    s.pump(0.3)
    QTest.keyClick(app, Qt.Key_K, Qt.ControlModifier)
    s.pump(0.3)
    s.spot(home.omnibar)
    s.hold(1.6)
    s.unspot()
    finish(s)


def ch3_search(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    from djsync.ui.dialogs import PlaylistPicker

    search = app.views["search"]
    s.full(now=True)
    nav(s, app, "search")
    s.zoom(250, 0, 1350)
    say(s, "Type a title or an artist: results from YouTube Music come in as you type, "
           "and you can listen before downloading.")
    s.click(search.entry, after=0.2)
    s.type(search.entry, "mira vale")
    press_enter(search.entry)
    s.wait_until(lambda: len(search.table.displayed_iids()) >= 5)
    s.hold(0.6)
    s.click(search.table.viewport(), row_rect(search.table, "Open Window"), after=0.3)
    s.click(search.preview_btn, after=1.2)
    s.spot(app.player_bar)
    s.hold(1.8)
    s.unspot()
    app.ctrl.player.stop()
    say(s, "Press Download and choose the playlists. The track lands on the drive, tagged, with its artwork.")
    s.click(search.dl_btn, after=0.6)
    picker = s.dialog(PlaylistPicker)
    if picker is not None:
        frame_on(s, picker, 1300)
        warm = next(p.playlist_id for p in app.ctrl.playlists if p.name == "Warm-up")
        s.click(picker._vars[warm], after=0.5)
        s.click(picker._ok_btn, after=0.6)
    s.full()
    nav(s, app, "downloads", after=0.3)
    s.wait_until(lambda: bool(app.ctrl.jobs) and all(j.is_finished for j in app.ctrl.jobs), timeout=12)
    s.sfx("ding")
    s.hold(0.8)
    nav(s, app, "search", after=0.3)
    say(s, "The High quality tab looks for better sources: lossless archives, artists' free downloads, "
           "and Soulseek if you turn it on.")
    s.click(search.search_tabs.buttons["hq"], after=0.6)
    hq = app.views["hq"]
    if not hq.entry.text().strip():
        s.click(hq.entry, after=0.1)
        s.type(hq.entry, "mira vale")
    press_enter(hq.entry)
    s.wait_until(lambda: len(hq.table.displayed_iids()) >= 3, timeout=8)
    s.hold(2.4)
    say(s, "Paste a YouTube, SoundCloud, Deezer, Apple Music or Spotify link, tick what you want, and download.")
    s.click(app.stack.currentWidget().search_tabs.buttons["import"], after=0.5)
    imp = app.views["import"]
    s.click(imp.url, after=0.2)
    s.type(imp.url, "https://soundcloud.com/afro-selections/sets/demo", cps=36)
    s.click(imp.go, after=0.3)
    s.wait_until(lambda: len(getattr(imp, "direct_table", imp.sp_table).displayed_iids()) >= 3, timeout=8)
    s.hold(2.0)
    say(s, "You can even paste a list of tracks, one per line: DJSync searches them like a playlist.")
    imp.url.clear() if hasattr(imp.url, "clear") else None
    s.click(imp.url, after=0.2)
    type_lines(s, imp.url, "Kofi Brandt - Velvet Hours\nIris Okoye - Long Way Home\nLeon Varga - Blue Hour", cps=40)
    s.click(imp.go, after=0.4)
    s.wait_until(lambda: len(imp.sp_table.displayed_iids()) >= 3, timeout=10)
    s.hold(2.4)
    finish(s)

def attempt(what: str, fn: Callable[[], Any]) -> Any:
    """Étape facultative : si l'interface a changé, le tournage continue (message dans la console)."""
    try:
        return fn()
    except Exception as exc:  # noqa: BLE001
        print(f"  [tour] skipped: {what}: {exc!r}", flush=True)
        return None


def keys_card(s: vk.Studio, seconds: float, title: str, sub: str, keys: List[Tuple[str, str]]) -> None:
    """Carton : touches du clavier qui s'enfoncent l'une après l'autre (pas d'interface d'une autre appli)."""
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QPen

    def draw(p: Any, t: float) -> None:
        s.text_block(p, [(title, 80, "#FFFFFF", True), (sub, 40, s.accent, False)], t, s.H * 0.22, gap=14)
        n = len(keys)
        w, h, gap = 300, 170, 120
        x0 = (s.W - n * w - (n - 1) * gap) / 2
        for i, (a, b) in enumerate(keys):
            at = 0.8 + i * 1.2
            down = 0 <= t - at < 0.45
            appear = vk._ease((t - 0.3 - i * 0.25) / 0.35)
            if appear <= 0:
                continue
            x, y = x0 + i * (w + gap), s.H * 0.5 + (8 if down else 0)
            p.setOpacity(appear)
            p.setPen(QPen(QColor(s.accent if down else "#3A3A50"), 4))
            p.setBrush(QColor(255, 255, 255, 40 if down else 18))
            p.drawRoundedRect(QRectF(x, y, w, h), 24, 24)
            f = QFont()
            f.setPixelSize(64)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor("#FFFFFF"))
            p.drawText(QRectF(x, y, w, h), Qt.AlignCenter, f"{a} + {b}")
            if i < n - 1:
                f.setPixelSize(60)
                p.setFont(f)
                p.setPen(QColor("#8A8AA0"))
                p.drawText(QRectF(x + w, y, gap, h), Qt.AlignCenter, "→")
        p.setOpacity(1.0)

    times = [0.8 + i * 1.2 for i in range(len(keys))]
    start = s.t
    s.scene(seconds, draw)
    for k in times:                                       # clic de touche à l'instant où elle s'enfonce
        s.events.append({"t": round(start + k, 3), "kind": "sfx", "text": "click", "key": "click"})


def path_card(s: vk.Studio, seconds: float, title: str, steps: List[str]) -> None:
    """Carton : un chemin de menus (Rekordbox), étape par étape, sans dessiner l'appli."""
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QFontMetrics

    def draw(p: Any, t: float) -> None:
        s.text_block(p, [(title, 76, "#FFFFFF", True)], t, s.H * 0.25)
        f = QFont()
        f.setPixelSize(46)
        f.setBold(True)
        fm = QFontMetrics(f)
        widths = [fm.horizontalAdvance(x) + 70 for x in steps]
        arrow = 70
        total = sum(widths) + arrow * (len(steps) - 1)
        x = (s.W - total) / 2
        y = s.H * 0.5
        p.setFont(f)
        for i, (text, w) in enumerate(zip(steps, widths)):
            a = vk._ease((t - 0.5 - 0.6 * i) / 0.35)
            if a <= 0:
                break
            p.setOpacity(a)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(s.accent) if i == len(steps) - 1 else QColor(255, 255, 255, 26))
            p.drawRoundedRect(QRectF(x, y, w, 100), 22, 22)
            p.setPen(QColor("#10131C") if i == len(steps) - 1 else QColor("#FFFFFF"))
            p.drawText(QRectF(x, y, w, 100), Qt.AlignCenter, text)
            if i < len(steps) - 1:
                p.setPen(QColor("#8A8AA0"))
                p.drawText(QRectF(x + w, y, arrow, 100), Qt.AlignCenter, "›")
            x += w + arrow
        p.setOpacity(1.0)

    s.scene(seconds, draw)


def ch4_spotify(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    import tour_service
    from PySide6.QtWidgets import QApplication

    search, imp = app.views["search"], app.views["import"]
    s.full(now=True)
    nav(s, app, "search", after=0.4)
    s.click(app.stack.currentWidget().search_tabs.buttons["import"], after=0.5)
    s.zoom(250, 0, 1350)
    say(s, "New in 1.4.5. A public Spotify link only gives the first hundred tracks of a playlist. "
           "DJSync tells you, and shows you the way around it.")
    s.click(imp.url, after=0.2)
    s.type(imp.url, tour_service.SPOTIFY_PLAYLIST, cps=40)
    s.click(imp.go, after=0.4)
    s.wait_until(lambda: len(imp.sp_table.displayed_iids()) >= 50, timeout=14)
    s.hold(2.4)
    s.cut()
    say(s, "In the Spotify app, open the playlist, select every track with Control A, and copy them with "
           "Control C. On a Mac, it's Command A and Command C.")
    keys_card(s, 6.0, "In the Spotify app", "select all, then copy", [("Ctrl", "A"), ("Ctrl", "C")])
    s.cut()
    say(s, "Paste them into DJSync. Every track is read, with no limit.")
    imp.url.clear()
    QApplication.clipboard().setText(tour_service.spotify_clipboard())
    s.click(imp.url, after=0.2, action=lambda: (imp.url.setFocus(), imp.url.paste()))
    s.hold(0.6)
    s.click(imp.go, after=0.5)
    s.spot(app.task_strip)
    s.wait_until(lambda: len(imp.sp_table.displayed_iids()) >= 110, timeout=40)
    s.unspot()
    s.sfx("ding")
    say(s, "Then DJSync finds a match for each track, as usual, and you download what you want.")
    s.hold(3.0)
    finish(s)


def ch5_analysis(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    from djsync.ui.views.library_view import ALL, TODO

    lib = app.views["library"]
    s.full(now=True)
    nav(s, app, "library", after=0.4)
    say(s, "Downloaded tracks are analysed in the background: BPM, beat grid, key in Camelot notation, "
           "and Pioneer waveforms, just like Rekordbox.")
    s.zoom(0, 0, 1350)
    s.click(lib.nav.viewport(), nav_rect(lib, TODO), after=0.6)
    s.hold(1.0)
    say(s, "Library, Not analysed, lists what's left. Analysis uses several cores, and stays light on older laptops.")
    s.click(lib.analyse_btn, after=0.3)
    s.wait_until(lambda: lib._unanalysed_count() == 0, timeout=40)
    s.sfx("ding")
    s.click(lib.nav.viewport(), nav_rect(lib, ALL), after=0.6)
    say(s, "Tracks analysed by Rekordbox are left alone unless you ask. Analyse again lets you choose what is "
           "redone. Your cues are never touched, and Rekordbox's analysis can be restored at any time.")
    rr = row_rect(lib.table, "Glass Garden")
    s.click(lib.table.viewport(), rr, after=0.2)
    s.click(lib.table.viewport(), rr, right=True, after=0.4)
    if s.menu is not None:
        attempt("Analyse again", lambda: s.choose("Analyse again", after=0.8))
        d = s.visible_dialogs()
        if d:
            frame_on(s, d[0], 1300)
            s.hold(3.2)
            attempt("close", lambda: s.click(find_button(d[0], "Cancel"), after=0.4))
    finish(s)


def ch6_library(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    lib = app.views["library"]
    s.full(now=True)
    nav(s, app, "library", after=0.4)
    say(s, "The Library works like a mini Rekordbox: playlists and folders, and a built-in player with its waveform.")
    s.click(lib.nav.viewport(), nav_rect(lib, playlist_iid(app, "Warm-up")), after=0.5)
    rr = row_rect(lib.table, "Low Sun")
    s.click(lib.table.viewport(), rr, double=True, after=0.8)
    s.zoom(0, 900 - 1000 * 9 / 16, 1000)
    s.spot(app.player_bar)
    s.hold(2.8)
    s.unspot()
    app.ctrl.player.stop()
    s.zoom(250, 0, 1350)
    say(s, "Drag tracks into playlists, and change their order to build your set.")
    s.click(lib.table.viewport(), row_rect(lib.table, "Lantern"), after=0.3)
    s.click(lib.up_btn, after=0.4)
    s.click(lib.up_btn, after=0.4)
    attempt("save order", lambda: s.click(lib.save_btn, after=0.6) if lib.save_btn.isVisible() else None)
    say(s, "The harmonic filter shows what mixes in key, and column views switch from building a set to "
           "checking quality in one click.")
    from djsync.ui.views.library_view import ALL

    s.click(lib.nav.viewport(), nav_rect(lib, ALL), after=0.5)
    s.click(lib.table.viewport(), row_rect(lib.table, "Low Sun"), after=0.3)
    s.click(lib.harm_btn, after=2.6)
    s.click(lib.harm_btn, after=0.4)
    s.click(lib.view_btn, after=0.5)
    attempt("view menu", lambda: s.choose("Prepare a set", after=1.4))
    say(s, "Press I for the Info panel: tags, rating, and an energy level from one to ten.")
    s.click(lib.table.viewport(), row_rect(lib.table, "Low Sun"), after=0.2)
    QTest.keyClick(lib.table, Qt.Key_I)
    s.pump(0.5)
    attempt("info", lambda: s.spot(lib.info_panel))
    s.hold(3.0)
    s.unspot()
    finish(s)


def _open_grid(app: Any, s: vk.Studio, title: str) -> Any:
    lib = app.views["library"]
    track = next(x for x in app.ctrl.library.list_tracks() if x.title == title)
    rr = row_rect(lib.table, title)
    s.click(lib.table.viewport(), rr, after=0.2)
    app.open_grid_editor(track)
    s.wait_until(lambda: app.grid_editor is not None and app.grid_editor.isVisible()
                 and getattr(app.grid_editor, "_wave_state", "ready") != "loading", timeout=10)
    s.hold(0.6)
    return app.grid_editor


def leave_grid(app: Any, s: vk.Studio) -> None:
    """Ferme l'éditeur sans enregistrer (et sans laisser la question « Quitter sans enregistrer ? » à l'image)."""
    ge = app.grid_editor
    attempt("undo", lambda: ge.reset_btn.click())
    s.pump(0.2)
    ge.close()
    s.pump(0.3)
    for d in s.visible_dialogs():
        attempt("leave", lambda: find_button(d, "Leave without saving").click())
    s.pump(0.3)


def ch7_grid(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    from djsync.ui.views.library_view import ALL

    lib = app.views["library"]
    app.show_view("library")
    lib.nav.setCurrentItem(lib._items[ALL])
    s.pump(0.6)
    s.full(now=True)
    ge = _open_grid(app, s, "Static Bloom")
    s.zoom(250, 0, 1350)
    say(s, "Grid and cues is where a track gets ready for the decks.")
    s.hold(1.4)
    say(s, "If a grid lands between the kicks, shift it with the arrows, or by half a beat in one click.")
    s.click(ge.half_btn, after=1.0)
    s.click(ge.half_btn, after=0.8)
    s.click(find_button(ge.shift_box, "›"), after=0.5)
    s.click(find_button(ge.shift_box, "‹"), after=0.5)
    say(s, "Or put the cursor on a kick, press First kick here, then Second kick here further on: "
           "DJSync works out the exact BPM.")
    s.click(ge.kick_btn, after=0.6)
    r = s.rect_of(ge.canvas)
    from PySide6.QtCore import QRect

    s.click(ge.canvas, QRect(int(ge.canvas.width() * 0.79), int(ge.canvas.height() * 0.5), 4, 4), after=0.4)
    s.click(ge.kick2_btn, after=1.6)
    s.pace()
    s.hold(0.4)
    s.cut()
    leave_grid(app, s)
    ge = _open_grid(app, s, "Tidal Room (Live)")
    s.zoom(250, 0, 1350)
    say(s, "For live versions and beat switches, the tempo is split into passages: steady, ramp or free, "
           "each with its own BPM, and a grid that follows them.")
    s.spot(ge.tempo_zones)
    s.hold(4.0)
    s.unspot()
    say(s, "In the Cues tab: hot cues A to H in the Rekordbox colours, loops from one to sixteen beats, "
           "and memory cues with names.")
    s.click(find_button(ge.tabs_bar, "Cues"), after=0.8)
    s.spot(ge.cue_panel)
    s.hold(3.0)
    s.unspot()
    say(s, "Suggest cues proposes cues on the real parts of the track. Keep the ones you like. "
           "Nothing is written before you press Save.")
    s.click(ge.cue_panel.suggest_btn, after=1.6)
    for d in s.visible_dialogs():
        frame_on(s, d, 1400)
        s.hold(2.2)
        attempt("keep cues", lambda: s.click(ok_button(d), after=0.8))
    s.zoom(250, 0, 1350)
    s.click(app.grid_editor.save_btn, after=1.2)
    s.sfx("ding")
    finish(s)


def ch8_uniformise(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    home = app.views["home"]
    app.show_view("home")
    s.pump(0.4)
    s.full(now=True)
    say(s, "Uniformise cleans up titles, artists, album, year, genre and artwork, track by track, "
           "with a before and after view.")
    s.click(find_button(home.actions_row, "Uniformise"), after=1.0)
    page = app.stack.currentWidget()
    sb = page.scope_bar
    s.zoom(250, 0, 1350)
    s.click(sb.choice, after=0.3, action=lambda: sb.choice.setCurrentIndex(3))
    s.pump(0.4)
    names = [sb.playlists.itemText(i) for i in range(sb.playlists.count())]
    if "To clean" in names:
        s.click(sb.playlists, after=0.3, action=lambda: sb.playlists.setCurrentIndex(names.index("To clean")))
    s.click(sb.start_btn, after=2.0)
    s.hold(2.0)
    say(s, "New in 1.4.5: every suggested value shows where it comes from. Green is a sure match, "
           "orange needs a check, and grey comes from the title only.")
    s.hold(4.0)
    say(s, "Search all online asks Deezer again, then YouTube Music for what Deezer can't find. "
           "Those stay uncertain and unticked: nothing changes without you.")
    s.click(page.research_btn, after=0.5)
    s.hold(4.0)
    say(s, "Edit a field yourself if you like, then save everything at once.")
    s.focus(page.save_btn, 1200, dy=0.2)
    s.hold(1.0)
    s.click(page.save_btn, after=1.2)
    for d in s.visible_dialogs():
        attempt("confirm save", lambda: s.click(ok_button(d), after=1.2))
    s.sfx("ding")
    finish(s)


def ch9_diagnostic(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    s.full(now=True)
    nav(s, app, "diagnostic", after=1.0)
    page = app.stack.currentWidget()
    s.zoom(250, 0, 1350)
    say(s, "The Diagnostic finds duplicates by comparing the audio, not just the title, "
           "and keeps the hot cues of the version you choose.")
    s.click(find_button(page, "Duplicates"), after=1.0)
    page = app.stack.currentWidget()
    attempt("analyse now", lambda: s.click(find_button(page, "Analyse now"), after=0.6))
    s.hold(6.0)
    say(s, "The Quality tab measures every file and finds a better version, with the gain shown "
           "before anything is replaced.")
    s.click(find_button(page, "Quality"), after=1.0)
    page = app.stack.currentWidget()
    attempt("measure", lambda: s.click(find_button(page, "Analyse now"), after=0.6))
    s.hold(6.0)
    say(s, "And One track does everything on a single track: info, duplicates, quality, and the file itself.")
    s.click(find_button(page, "One track"), after=0.8)
    page = app.stack.currentWidget()
    s.click(page.entry, after=0.2)
    s.type(page.entry, "echo valley")
    s.hold(0.6)
    attempt("pick", lambda: s.click(page.list.viewport(), page.list.visualItemRect(page.list.item(0)), after=1.2))
    s.hold(2.4)
    finish(s)


def ch10_transfer(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    home = app.views["home"]
    app.show_view("home")
    s.pump(0.4)
    s.full(now=True)
    say(s, "DJSync also works on the Rekordbox collection of your computer, version 6 or 7. "
           "It only writes while Rekordbox is closed.")
    card = [home.cards_lay.itemAt(i).widget() for i in range(home.cards_lay.count())][1]
    s.focus(card, 1000, dy=0.35)
    s.spot(card)
    s.hold(2.4)
    s.unspot()
    say(s, "Transfer and sync keeps the same playlists on your drive and your computer, one way or both. "
           "You review everything first, and nothing is ever removed.")
    s.click(find_button(home.actions_row, "Transfer"), after=1.0)
    page = app.stack.currentWidget()
    s.zoom(250, 0, 1350)
    d = page.direction
    for i in range(d.count()):
        if d.itemText(i).startswith("Computer"):
            s.click(d, after=0.6, action=lambda i=i: d.setCurrentIndex(i))
            break
    s.hold(0.6)
    side = page.side_a
    tree = getattr(side, "tree", None) or next(iter(side.findChildren(__import__("PySide6.QtWidgets",
                                                                                  fromlist=["QTreeWidget"]).QTreeWidget)))
    items = [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]
    target = next((it for it in items if it.text(0).strip().startswith("Records to USB")), None)
    if target is not None:
        from PySide6.QtCore import Qt

        r = tree.visualItemRect(target)
        s.click(tree.viewport(), r, after=0.5, action=lambda: target.setCheckState(0, Qt.Checked))
    s.click(page.compare_btn, after=1.2)
    s.wait_until(lambda: page.pages.currentWidget() is page.review_page, timeout=10)
    s.hold(1.6)
    say(s, "New in 1.4.5: a track with no analysis is analysed on arrival, so it never reaches the drive "
           "without a BPM. Your rating, colour, label and comment come along too.")
    s.click(page.apply_btn, after=0.5)
    s.wait_until(lambda: page.pages.currentWidget() is page.summary_page, timeout=60)
    s.sfx("ding")
    s.hold(2.4)
    finish(s)


def ch11_live(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    s.full(now=True)
    say(s, "Someone asks for a track in the middle of your set. Rekordbox is open, and it stays open.")
    home = app.views["home"]
    app.show_view("home")
    s.pump(0.3)
    tile = find_button(home.actions_row, "Live mode")
    s.focus(tile, 1000, dy=0.4)
    s.hold(1.2)
    s.click(tile, after=1.0)
    page = app.stack.currentWidget()
    s.zoom(250, 0, 1350)
    say(s, "Type it in live mode. DJSync downloads it, analyses it, and sets the beat grid and the cues.")
    s.click(page.entry, after=0.2)
    s.type(page.entry, "moonwalk disco")
    s.click(page.search_btn, after=0.5)
    s.wait_until(lambda: page.found.topLevelItemCount() > 0, timeout=8)
    s.click(page.found.viewport(), page.found.visualItemRect(page.found.topLevelItem(0)), after=0.3)
    s.click(page.add_btn, after=0.5)
    s.wait_until(lambda: page.tracks.topLevelItemCount() > 0 and "ready" in page.tracks.topLevelItem(0).text(
        page.tracks.columnCount() - 1).lower(), timeout=40)
    s.sfx("ding")
    s.hold(1.4)
    s.cut()
    say(s, "And it shows up in Rekordbox, under rekordbox xml, DJSync Live. Ready in under a minute.")
    path_card(s, 6.0, "In Rekordbox", ["rekordbox xml", "DJSync Live", "Refresh"])
    s.cut()
    say(s, "Nothing is written to Rekordbox's library during the live. After the set, with Rekordbox closed, "
           "DJSync files the tracks in your collection, without duplicates.")
    s.card(["Live mode", "Ready in under a minute."], 7.0)
    finish(s)


def ch12_gig(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    home = app.views["home"]
    app.show_view("home")
    s.pump(0.4)
    s.full(now=True)
    say(s, "Before you leave, Ready for the gig checks the drive for the players at the venue, "
           "older CDJs included, with a fix button on every problem.")
    s.click(find_button(home.cards, "Ready for the gig"), after=2.4)
    s.zoom(250, 0, 1350)
    s.hold(3.4)
    say(s, "The drive's original library is kept forever, with regular backups and one-click restore.")
    attempt("backups", lambda: app.open_backups())
    s.pump(0.8)
    s.hold(3.4)
    say(s, "Then press Eject: everything is written and checked. Plug it into the decks.")
    s.full()
    s.focus(app.eject_btn, 760, dy=0.72)
    s.click(app.eject_btn, after=2.0)
    s.sfx("ding")
    finish(s)


def ch13_outro(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    say(s, "DJSync is free and open source. No account, no subscription, no server.")
    s.card(["DJSync", "Free · Open source · No account"], 4.6, cta=CTA)
    s.cut()
    say(s, "Download it on GitHub and tell us what you think. And if you have real CDJs, "
           "we'd love your test reports.")
    s.card(["Testers with real CDJs wanted", "github.com/Pikkol0/djsync"], 6.0)
    finish(s, 1.2)



CHAPTERS: List[Tuple[str, str, str, Callable[..., None], bool]] = [
    ("The idea", "", "", ch0_idea, False),
    ("Install and first launch", "One file on your drive", "Windows, macOS or Linux", ch1_install, True),
    ("Home and navigation", "Everything one click away", "", ch2_home, False),
    ("Search and download", "Find it, hear it, get it", "", ch3_search, False),
    ("Spotify playlists over 100 tracks", "New in 1.4.5", "", ch4_spotify, False),
    ("Analysis", "BPM, key, grid, waveforms", "", ch5_analysis, False),
    ("Library", "Like a mini Rekordbox", "", ch6_library, False),
    ("Grid & cues", "Ready for the decks", "", ch7_grid, False),
    ("Uniformise", "Clean tags, with colours", "", ch8_uniformise, False),
    ("Diagnostic", "Duplicates, quality, one track", "", ch9_diagnostic, False),
    ("Your computer and Transfer & sync", "Same playlists everywhere", "", ch10_transfer, False),
    ("Live mode", "A request during a set", "", ch11_live, False),
    ("Ready for the gig", "Check, back up, eject", "", ch12_gig, False),
    ("Outro", "", "", ch13_outro, False),
]


# ============================================================================ tournage
def shoot(i: int, out: Path, fps: int, dry: bool) -> Path:
    import tour_demo
    import tour_voice

    title, head, sub, fn, fresh = CHAPTERS[i]
    vk.install_menu_patch()
    app, ctx = tour_demo.build_app(BASE, APP, zoom=120, theme=THEME, fresh=fresh)
    path = out / f"ch{i:02d}.mp4"
    s = vk.Studio(app, str(path), fps, ctx["accent"], CANVAS, DISPLAY, APP, portrait=False, dry=dry,
                  voice_len=tour_voice.voice_len)
    s.pump(4 if not fresh else 1.5)
    s.voice_over_scenes = True                 # cartons dessinés : sous leur réplique, pas après
    try:
        if 0 < i < len(CHAPTERS) - 1:
            s.panel(f"{i}", title, head or sub, 2.4)
            s.cut()
            s.chapter(f"{i} · {title}")
        fn(app, s, ctx)
    finally:
        s.close()
        app.close()
    print(f"chapter {i}: {path} ({s.n / fps:.1f} s)", flush=True)
    return path


def assemble(out: Path, fps: int) -> Path:
    """Chapitres bout à bout (copie sans réencodage), répliques recalées, puis voix + musique + bruitages."""
    import tour_voice

    parts = sorted(out.glob("ch[0-9][0-9].mp4"))
    listing = out / "list.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in parts))
    silent = out / "tour-video.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy",
                    str(silent)], check=True)
    events: List[Dict[str, Any]] = []
    t0, chapters = 0.0, []
    for p in parts:
        data = json.loads(Path(str(p) + ".voice.json").read_text(encoding="utf-8"))
        i = int(p.stem[2:])
        chapters.append((t0, CHAPTERS[i][0]))
        events += [dict(e, t=round(e["t"] + t0, 3)) for e in data["events"]]
        t0 += data["duration"]
    merged = out / "tour.voice.json"
    merged.write_text(json.dumps({"lang": "en", "fps": fps, "duration": round(t0, 3), "events": events}, indent=1))
    final = out / "djsync-tour.mp4"
    tour_voice.mix(silent, merged, final)
    tour_voice.srt(merged, out / "djsync-tour.srt")
    (out / "chapters.txt").write_text("".join(f"{int(t // 60)}:{int(t % 60):02d} {n}\n" for t, n in chapters))
    return final


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--only", default="", help="chapter numbers, e.g. 0,3,7")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--assemble", action="store_true", help="only join the chapters already shot")
    args = ap.parse_args()
    if not shutil.which("ffmpeg"):
        print("FFmpeg is required.")
        return 1
    args.out.mkdir(parents=True, exist_ok=True)
    if not args.assemble:
        todo = [int(x) for x in args.only.split(",") if x.strip()] or list(range(len(CHAPTERS)))
        for i in todo:
            # une appli par chapitre : processus à part (Qt ne se relance pas proprement dans le même)
            cmd = [sys.executable, __file__, str(args.out), "--chapter", str(i), "--fps", str(args.fps)]
            if args.dry:
                cmd.append("--dry")
            subprocess.run(cmd, check=True)
    if not args.dry:
        print("tour:", assemble(args.out, args.fps))
        print((args.out / "chapters.txt").read_text())
    return 0


if __name__ == "__main__":
    if "--chapter" in sys.argv:
        k = sys.argv.index("--chapter")
        n = int(sys.argv[k + 1])
        fps = int(sys.argv[sys.argv.index("--fps") + 1]) if "--fps" in sys.argv else 30
        shoot(n, Path(sys.argv[1]), fps, "--dry" in sys.argv)
        sys.exit(0)
    sys.exit(main())

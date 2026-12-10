"""OUTIL DE DÉVELOPPEMENT : visite complète de DJSync en paysage (1920 x 1080), avec voix off, pour
YouTube (V01, version 3). Script et storyboard : doc « DJSync V01 — scripts et storyboards des vidéos (1.4.5) ».

    python tools/tour_video.py out/ [--only 0,3,7] [--fps 30] [--dry] [--assemble]

Plein cadre : l'appli occupe toute la largeur, le nom du chapitre est en petit en haut à gauche, une bande de
sous-titres en bas montre la réplique, le mot prononcé surligné. Chaque chapitre est tourné dans sa propre
appli (données de démo neuves, tools/tour_demo.py) et donne out/chNN.mp4 + out/chNN.mp4.voice.json ; tout est
ensuite assemblé dans out/djsync-tour.mp4 avec la voix (Kokoro), la musique et les bruitages
(tools/tour_voice.py), plus out/djsync-tour.srt et out/chapters.txt. Vraie interface hors écran, artistes
inventés, aucun réseau ; le pointeur clique les vrais boutons. Les attentes (chargement, téléchargement)
sont coupées au montage ; un zoom part du rectangle de l'élément cité et le garde entier (« CROP » sinon).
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
DISPLAY = (0, 0, 1920, 950)            # plein cadre au-dessus de la bande de sous-titres
APP = (1920, 950)                      # fenêtre de l'appli (zoom 120 %), à l'échelle 1 dans le cadre
BAND = (0, 950, 1920, 130)             # ~12 % de la hauteur
BASE = Path("/tmp/djsync_tour")
THEME = "default"                      # violet de base
CTA = "github.com/Pikkol0/djsync"
SPEED = 1.0                            # v4 : débit de la voix (Kokoro af_heart), plus posé


# ============================================================================ outils de scène
BREATH = 1.0                           # v4 : un temps entre deux répliques, pour suivre ce qui se passe


def say(s: vk.Studio, text: str) -> None:
    """Réplique de la voix off : attend la fin de la précédente, plus un temps (BREATH), puis la note à cet
    instant. Le projecteur de la réplique précédente reste allumé jusque-là."""
    s.pace()
    if s.voice_len is not None and s._voice_until > 0:
        extra = s._voice_until - 0.3 + BREATH - s.t
        if extra > 0:
            s.hold(extra)
    s.unspot()
    s.say(text)


def finish(s: vk.Studio, tail: float = 1.0) -> None:
    s.pace()
    s.unspot()
    if tail:
        s.hold(tail)


def start_on(s: vk.Studio, app: Any, view: str) -> None:
    """Début de chapitre : la page est déjà ouverte (hors image), la première réplique commence tout de suite."""
    app.show_view(view)
    s.pump(0.5)
    s.full(now=True)


def nav(s: vk.Studio, app: Any, key: str, after: float = 0.5) -> None:
    s.click(app._nav[key], after=after)


def find_button(root: Any, text: str) -> Any:
    from PySide6.QtWidgets import QAbstractButton

    return next(b for b in root.findChildren(QAbstractButton) if b.isVisible() and b.text().startswith(text))


def ok_button(dlg: Any) -> Any:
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


def header_rect(table: Any, key: str) -> Tuple[Any, Any]:
    from PySide6.QtCore import QRect

    h = table.horizontalHeader()
    c = table.column_index(key)
    return h, QRect(h.sectionViewportPosition(c), 0, h.sectionSize(c), h.height())


def column_rect(s: vk.Studio, table: Any, key: str, rows: int = 8) -> Any:
    """Colonne entière (en-tête + premières lignes), en coordonnées de l'image de l'appli."""
    from PySide6.QtCore import QRectF

    h, hr = header_rect(table, key)
    top = s.rect_of(h, hr)
    vh = table.verticalHeader().defaultSectionSize() if table.verticalHeader() else 30
    n = min(rows, table._model.rowCount())
    return QRectF(top.x(), top.y(), top.width(), top.height() + n * vh)


def play_row(s: vk.Studio, lib: Any, title: str) -> None:
    """Double-clic sur un son : il passe dans le lecteur (forme d'onde qui défile)."""
    row = next(r for r in lib.table.all_rows() if getattr(r.data, "title", None) == title)
    rr = row_rect(lib.table, title)
    s.click(lib.table.viewport(), rr, after=0.4, action=lambda: lib._play(row.iid))


def nav_rect(lib: Any, iid: str) -> Any:
    return lib.nav.visualItemRect(lib._items[iid])


def playlist(app: Any, name: str) -> Any:
    return next(p for p in app.ctrl.playlists if p.name == name)


def playlist_iid(app: Any, name: str) -> str:
    return f"p{playlist(app, name).playlist_id}"


def press_enter(widget: Any) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    QTest.keyClick(widget, Qt.Key_Return)


def press(widget: Any, key: Any, mod: Any = None) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    QTest.keyClick(widget, key, mod if mod is not None else Qt.NoModifier)


def type_lines(s: vk.Studio, widget: Any, text: str, cps: float = 30) -> None:
    for k, part in enumerate(text.split("\n")):
        if k:
            widget.insertPlainText("\n") if hasattr(widget, "insertPlainText") else widget.setText(widget.text() + "\n")
        s.type(widget, part, cps=cps)


def attempt(what: str, fn: Callable[[], Any]) -> Any:
    """Étape facultative : si l'interface a changé, le tournage continue (message dans la console)."""
    try:
        return fn()
    except Exception as exc:  # noqa: BLE001
        print(f"  [tour] skipped: {what}: {exc!r}", flush=True)
        return None


def close_dialogs(s: vk.Studio) -> None:
    """Fin propre : aucune fenêtre ouverte avant le plan suivant."""
    for d in s.visible_dialogs():
        attempt("close dialog", d.reject if hasattr(d, "reject") else d.close)
    s.pump(0.2)


def menu_item_rect(s: vk.Studio, text: str) -> Any:
    from PySide6.QtCore import QRectF

    menu = s.menu
    act = next(a for a in menu.actions() if text in a.text().replace("&", ""))
    g = menu.actionGeometry(act)
    mx, my = s._menu_pos()
    return QRectF(mx + g.x(), my + g.y(), g.width(), g.height())


def keys_card(s: vk.Studio, seconds: float, title: str, sub: str, keys: List[Tuple[str, str]],
              at: Any = None) -> None:
    """Carton : touches du clavier qui s'enfoncent l'une après l'autre (pas d'interface d'une autre appli)."""
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QPen

    def draw(p: Any, t: float) -> None:
        s.text_block(p, [(title, 80, "#FFFFFF", True), (sub, 40, s.accent, False)], t, s.H * 0.22, gap=14)
        n = len(keys)
        w, h, gap = 300, 170, 120
        x0 = (s.W - n * w - (n - 1) * gap) / 2
        for i, (a, b) in enumerate(keys):
            down = 0 <= t - times[i] < 0.45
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
                p.setPen(QColor("#8A8AA0"))
                p.drawText(QRectF(x + w, y, gap, h), Qt.AlignCenter, "→")
        p.setOpacity(1.0)

    start = s.t
    times = list(at) if at else [0.8 + i * 1.6 for i in range(len(keys))]
    seconds = max(seconds, s._voice_until - s.t - 0.3)     # le carton tient jusqu'au bout de sa réplique
    s.scene(seconds, draw)
    for k in times:
        s.events.append({"t": round(start + k, 3), "kind": "sfx", "text": "click", "key": "click"})


def path_card(s: vk.Studio, seconds: float, title: str, steps: List[str], start: float = 0.5,
              step: float = 0.6) -> None:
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
        x = (s.W - sum(widths) - arrow * (len(steps) - 1)) / 2
        y = s.H * 0.5
        p.setFont(f)
        for i, (text, w) in enumerate(zip(steps, widths)):
            a = vk._ease((t - start - step * i) / 0.35)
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


# ============================================================================ chapitres
def ch0_intro(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    """Le principe en dessins (~18 s), différent de la pub : problème → DJSync → la clé dans la platine."""
    import ad_video

    ad_video.run_intro(s)


def install_scenes(s: vk.Studio) -> None:
    """Téléchargement d'un seul fichier, la carte du système choisi glisse sur la clé, la clé se branche
    (la partie métal disparaît dans le port)."""
    from ad_video import Film, Q, _center
    from drawn import BORDER, DIM, ELEV, INK, SURFACE, TEXT, ease

    film = Film(s, ((s.W - 1440) / 2, 0, 1440, 1080), heads=False)
    film.first = True
    k = film.k
    picks = [("Windows", "DJSync.exe"), ("macOS", "DJSync.app"), ("Linux", "DJSync folder")]

    def cards(p: Any, t: float, W: Any, lit: Any, chosen: float, gone: float = 0.0) -> List[Any]:
        out = []
        for i, (name, file) in enumerate(picks):
            r = Q(110 + i * 430, 300, 360, 300)
            out.append(r)
            if i == 0 and gone > 0:
                continue
            on = lit(i)
            p.setOpacity(0.35 + 0.65 * on if chosen <= 0 or i == 0 else 0.35)
            k.box(p, r, SURFACE, 26, border=s.accent if (on or (i == 0 and chosen > 0)) else BORDER, bw=4)
            k.text(p, Q(r.x(), r.y() + 60, r.width(), 80), name, 52, TEXT, True, _center())
            k.text(p, Q(r.x(), r.y() + 170, r.width(), 60), file, 32, s.accent if on else DIM, False, _center())
            p.setOpacity(1)
        return out

    def a1(p: Any, t: float, W: Any) -> None:
        k.text(p, Q(0, 90, 1440, 90), "github.com/Pikkol0/djsync  ›  Releases", 46, TEXT, True, _center())
        words = ("Windows", "macOS", "Linux")
        rs = cards(p, t, W, lambda i: ease((t - W.at(words[i])) / 0.25), ease((t - W.at("Linux", end=True)) / 0.3))
        e = ease((t - W.at("Linux", end=True) + 0.4) / 0.5)
        c = rs[0].center()
        k.pointer(p, c.x() + (1 - e) * 500, c.y() + (1 - e) * 300, 1, t - W.at("Linux", end=True) - 0.1)

    def a2(p: Any, t: float, W: Any) -> None:
        """Le fichier choisi glisse sur la clé (les autres cartes s'effacent d'abord)."""
        fade = 1 - ease(t / 0.4)
        if fade > 0:
            p.setOpacity(fade)
            cards(p, t, W, lambda i: 0.0, 1.0, gone=1.0)
            p.setOpacity(1)
        key_x, key_cy = 820, 640
        k.usb(p, key_x, key_cy, 1.3, "DEMO")
        drag = ease((t - (W.at("USB") - 0.9)) / 0.9)
        start = Q(110, 300, 360, 300)
        f = Q(start.x() + (key_x + 60 - start.x()) * drag, start.y() + (key_cy - 220 - start.y()) * drag,
              360 - 120 * drag, 300 - 210 * drag)
        if t < W.at("USB") + 0.2:
            k.box(p, f, ELEV, 18, border=s.accent, bw=3)
            k.logo(p, f.x() + 50, f.center().y(), 56)
            k.text(p, f.adjusted(90, 0, -8, 0), "DJSync.exe", 26, TEXT, True)
            k.pointer(p, f.center().x(), f.center().y(), 1, t - (W.at("USB") - 0.9))
        else:
            k.check(p, key_x + 300, key_cy - 70, 32)
            k.text(p, Q(key_x - 120, key_cy + 90, 600, 60), "DJSync.exe is on the drive", 34, TEXT, True, _center())

    def a3(p: Any, t: float, W: Any) -> None:
        """La clé se branche sur un ordinateur (seule à l'image) : la partie métal disparaît dans le port."""
        lap = Q(320, 230, 640, 470)
        inner = k.laptop(p, lap, 1)
        port_x = lap.right() - 10
        ins = ease((t - W.at("Plug")) / 0.8)
        tip = 1400 + (port_x - 50 - 1400) * ins
        k.usb(p, tip, lap.y() + 380, 0.9, "DEMO", clip_x=port_x)
        if t > W.at("open") - 0.1:
            a = ease((t - W.at("open") + 0.1) / 0.4)
            p.setOpacity(a)
            k.box(p, inner, ELEV, 4)
            k.logo(p, inner.center().x(), inner.center().y() - 30, 110)
            k.text(p, Q(inner.x(), inner.bottom() - 80, inner.width(), 60), "DJSync", 38, TEXT, True, _center())
            p.setOpacity(1)
        if t > W.at("nothing") - 0.1:
            r = Q(420, 820, 600, 90)
            k.box(p, r, s.accent, 45)
            k.text(p, r, "Nothing to install", 40, INK, True, _center())

    film.plan("Download one single file from the releases page on GitHub: DJSync for Windows, macOS or Linux.", a1,
              "", [("Windows", "pop"), ("macOS", "pop"), ("Linux", "pop")], tail=0.8)
    film.plan("Copy this one file onto your USB drive.", a2, "", [("USB", "pop")], tail=1.0)
    film.plan("Plug the drive into any computer and open DJSync: there's nothing to install.", a3, "",
              [("Plug", "click"), ("nothing", "ding")], tail=1.0)


def ch1_install(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    from djsync.ui.welcome import WelcomeDialog

    install_scenes(s)
    s.cut(0.25)
    s.wait_quiet(lambda: s.dialog(WelcomeDialog) is not None, timeout=8)
    d = s.dialog(WelcomeDialog)
    s.show(d, margin=30, now=True)
    say(s, "On first launch, one welcome screen: pick your language, a ready-made theme, the zoom, "
           "and the YouTube quality.")
    s.until("language", offset=-0.5)
    s.click(find_button(d, "English"), after=0.1)
    s.until("theme", offset=-0.5)
    s.click(find_button(d, "Neon"), after=0.3)
    s.click(find_button(d, "Club"), after=0.1)
    s.until("zoom")
    s.spot(d.zoom_lbl, pad=10)
    s.until("YouTube")
    attempt("yt", lambda: s.spot(list(d.yt_buttons.values())[0], pad=6) if getattr(d, "yt_buttons", None) else None)
    say(s, "Don't worry: all of this can be changed later, in Settings.")
    s.click(d.start_btn, after=0.3)
    s.full()
    s.until("Settings")
    s.spot(app._nav["settings"], pad=6)
    home = app.views["home"]
    btn = find_button(home.cards, "Prepare this drive")
    card = btn.parentWidget()
    s.show(card, margin=60)
    say(s, "A blank drive shows up with Prepare this drive. DJSync creates the PIONEER folder your players need, "
           "without Rekordbox, and never touches your other files.")
    s.spot(card, pad=8)
    s.until("PIONEER", offset=-0.6)
    s.unspot()
    s.click(btn, after=0.3)
    from djsync.ui.dialogs import ConfirmDialog

    cd = s.dialog(ConfirmDialog)
    if cd is not None:
        s.show(cd, margin=40)
        s.until("never")
        s.spot(cd, pad=4)
        s.until("files", offset=-0.5)
        s.unspot()
        s.click(ok_button(cd), after=0.1)
    s.wait_quiet(lambda: (ctx["empty"] / "PIONEER").exists() and not s.visible_dialogs(), timeout=12)
    for d2 in s.visible_dialogs():
        print("  [tour] dialog after prepare:", type(d2).__name__, flush=True)
    s.wait_quiet(lambda: getattr(app.ctrl, "library", None) is not None, timeout=15)
    s.pump(1.0)
    s.sfx("ding")
    s.full(now=True)
    cards = [home.cards_lay.itemAt(i).widget() for i in range(home.cards_lay.count())]
    cards = [c for c in cards if c is not None and c.isVisible()]
    say(s, "Done: the drive is ready. A drive already prepared by Rekordbox 6 or 7 simply opens as it is.")
    if cards:
        s.show(cards[0], margin=60)
        s.spot(cards[0], pad=6)
    s.hold(1.0)
    finish(s)


def ch2_home(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    home = app.views["home"]
    app.show_view("home")
    s.pump(0.5)
    s.full(now=True)
    cards = [home.cards_lay.itemAt(i).widget() for i in range(home.cards_lay.count())]
    cards = [c for c in cards if c is not None and c.isVisible()]
    say(s, "Home shows your libraries: the USB drive, and the Rekordbox collection of this computer. "
           "You can work on either.")
    s.show(cards[0], margin=50)
    s.spot(cards[0])
    if len(cards) > 1:
        s.until("Rekordbox")
        s.show(cards[1], margin=50)
        s.spot(cards[1])
    say(s, "Live mode is right here, for a request in the middle of a set.")       # 1.5.0 (C275)
    s.show(home.live_card, margin=40)
    s.spot(home.live_card)
    say(s, "The sidebar takes you everywhere.")
    s.full()
    s.spot(app.nav_area)
    say(s, "And Control K searches a track or pastes a link, from any page.")
    from PySide6.QtCore import Qt

    nav(s, app, "library", after=0.2)
    s.until("Control")
    press(app, Qt.Key_K, Qt.ControlModifier)
    s.pump(0.3)
    s.show(home.omnibar, margin=60)
    s.spot(home.omnibar)
    s.hold(1.4)
    finish(s)


def ch3_search(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    from djsync.ui.dialogs import PlaylistPicker

    search = app.views["search"]
    start_on(s, app, "search")
    say(s, "Type a title or an artist: results from YouTube Music come in as you type, "
           "and you can listen before downloading.")
    s.show(search.entry, margin=40, min_w=1300, dy=0.2)
    s.click(search.entry, after=0.1)
    s.type(search.entry, "mira vale", cps=14)
    press_enter(search.entry)
    s.wait_quiet(lambda: len(search.table.displayed_iids()) >= 5)
    s.click(search.table.viewport(), row_rect(search.table, "Open Window"), after=0.2)
    s.until("listen", offset=-0.6)
    s.click(search.preview_btn, after=0.2)
    s.show(app.player_bar, margin=20)
    s.spot(app.player_bar)
    say(s, "Press Download and choose the playlists. The track lands on the drive, tagged, with its artwork.")
    app.player_bar.stop_btn.click()
    s.full()
    s.click(search.dl_btn, after=0.5)
    picker = s.dialog(PlaylistPicker)
    if picker is not None:
        s.show(picker, margin=40)
        warm = playlist(app, "Warm-up").playlist_id
        s.click(picker._vars[warm], after=0.4)
        s.click(picker._ok_btn, after=0.3)
    s.full()
    nav(s, app, "downloads", after=0.3)
    s.wait_quiet(lambda: bool(app.ctrl.jobs) and all(j.is_finished for j in app.ctrl.jobs), timeout=12)
    s.sfx("ding")
    s.hold(0.8)
    say(s, "The High quality tab looks for better sources: MP3 320, WAV and FLAC files, from lossless archives "
           "and artists' free downloads.")
    nav(s, app, "search", after=0.2)
    s.click(search.search_tabs.buttons["hq"], after=0.3)
    hq = app.views["hq"]
    if not hq.entry.text().strip():
        s.click(hq.entry, after=0.1)
        s.type(hq.entry, "mira vale", cps=16)
    press_enter(hq.entry)
    s.wait_quiet(lambda: len(hq.table.displayed_iids()) >= 3, timeout=8)
    s.show(hq.table, margin=20, min_w=1300, dy=0.3)
    s.spot(hq.table)
    s.hold(1.2)
    # Soulseek, au moment où l'on parle des sources de meilleure qualité
    sv = app.views["settings"]
    say(s, "And if you turn it on in Settings, DJSync can also search Soulseek, a legal peer-to-peer sharing "
           "network.")
    s.full()
    nav(s, app, "settings", after=0.2)
    sv.show_section("soulseek")
    s.pump(1.0)
    card = attempt("soulseek card", lambda: sv._card_of(sv.slsk_var)) or sv.slsk_var
    s.until("Soulseek", offset=-0.3)
    attempt("show", lambda: (s.show(card, margin=40, min_w=1200, dy=0.4), s.spot(card)))
    s.hold(0.6)
    say(s, "Not every file shared there is free to use: only download what you have the right to download.")
    s.spot(card)
    s.pace()
    s.hold(0.8)
    say(s, "Paste a link from Spotify, Apple Music, Deezer, YouTube or SoundCloud, tick what you want, and download.")
    s.full()
    nav(s, app, "search", after=0.2)
    s.click(app.stack.currentWidget().search_tabs.buttons["import"], after=0.3)
    imp = app.views["import"]
    s.click(imp.url, after=0.1)
    s.type(imp.url, "https://soundcloud.com/afro-selections/sets/demo", cps=40)
    s.click(imp.go, after=0.2)
    s.wait_quiet(lambda: len(getattr(imp, "direct_table", imp.sp_table).displayed_iids()) >= 3, timeout=8)
    s.hold(0.8)
    say(s, "You can even paste a list of tracks, one per line: DJSync searches them like a playlist.")
    imp.url.clear() if hasattr(imp.url, "clear") else None
    s.click(imp.url, after=0.1)
    type_lines(s, imp.url, "Kofi Brandt - Velvet Hours\nIris Okoye - Long Way Home\nLeon Varga - Blue Hour", cps=45)
    s.click(imp.go, after=0.2)
    s.wait_quiet(lambda: len(imp.sp_table.displayed_iids()) >= 3, timeout=10)
    s.hold(1.0)
    finish(s)


def ch4_downloads(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    """Nouveau (v3) : la page Downloads en action, puis les cartes des tâches dans le volet de gauche."""
    import tour_service
    from djsync.ui.dialogs import PlaylistPicker

    tour_service.DL_STEP = 0.35
    search = app.views["search"]
    start_on(s, app, "search")
    search.entry.setText("mira vale")
    press_enter(search.entry)
    s.wait_quiet(lambda: len(search.table.displayed_iids()) >= 5)
    s.pump(0.3)
    say(s, "Select several tracks at once, press Download, and they all queue up in the Downloads page.")
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    s.click(search.table.viewport(), row_rect(search.table, "Low Sun"), after=0.05)
    for title in ("Open Window", "Glasshouse"):
        rr = row_rect(search.table, title)
        s.click(search.table.viewport(), rr, after=0.05, action=lambda rr=rr: QTest.mouseClick(
            search.table.viewport(), Qt.LeftButton, Qt.ControlModifier, rr.center()))
    s.click(search.dl_btn, after=0.3)
    picker = s.dialog(PlaylistPicker)
    if picker is not None:
        s.click(picker._ok_btn, after=0.2)
    nav(s, app, "downloads", after=0.3)
    dv = app.views["downloads"]
    say(s, "Each track shows its progress, and its analysis starts right after: BPM, key, grid and waveforms.")
    s.show(dv.table, margin=30, min_w=1400, dy=0.35)
    s.spot(dv.table)
    s.until("analysis")
    s.show(dv.an_table, margin=30, min_w=1400, dy=0.4)
    s.spot(dv.an_table)
    say(s, "Each running task also gets a small card in the left panel, so you can follow it from any page.")
    s.full()
    s.until("card")
    s.show(app.task_strip, margin=40, min_w=900, dy=0.6)
    s.spot(app.task_strip)
    s.until("any")
    s.unspot()
    s.full()
    nav(s, app, "library", after=0.3)
    s.spot(app.task_strip)
    s.wait_quiet(lambda: all(j.is_finished for j in app.ctrl.jobs), timeout=30)
    tour_service.DL_STEP = 0.05
    finish(s)


def ch6_analysis(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    from djsync.ui.views.library_view import ALL, TODO

    lib = app.views["library"]
    start_on(s, app, "library")
    say(s, "Library, Not analysed, lists what's left. Press Analyse: it runs in the background, on several cores.")
    s.click(lib.nav.viewport(), nav_rect(lib, TODO), after=0.4)
    s.click(lib.analyse_btn, after=0.4)
    s.wait_quiet(lambda: lib._unanalysed_count() == 0, timeout=60)
    s.sfx("ding")
    lib.nav.setCurrentItem(lib._items[ALL])
    s.pump(0.6)
    s.full(now=True)
    s.hold(0.6)
    say(s, "Each track gets its BPM,")
    bpm = column_rect(s, lib.table, "bpm")
    s.show(rect=bpm, margin=40)
    s.spot(rect=bpm, pad=4)
    s.hold(0.3)
    say(s, "its key in Camelot notation, the wheel that tells which keys mix together,")
    s.unspot()
    keyr = column_rect(s, lib.table, "key")
    s.show(rect=keyr, margin=40, min_w=1100, dy=0.3)
    s.spot(rect=keyr, pad=4)
    s.overlay = lambda p: camelot_wheel(s, p, keyr)
    s.hold(0.3)
    say(s, "and the Pioneer waveforms, just like Rekordbox.")
    s.overlay = None
    s.unspot()
    s.full()
    play_row(s, lib, "Glass Garden")
    s.show(app.player_bar, margin=20)
    s.spot(app.player_bar)
    s.hold(0.3)
    say(s, "Tracks analysed by Rekordbox are left alone unless you ask. Analyse again lets you choose what is redone.")
    s.unspot()
    app.player_bar.stop_btn.click()
    s.full()
    rr = row_rect(lib.table, "Glass Garden")
    s.until("analyse", n=1, offset=-1.0)
    s.click(lib.table.viewport(), rr, after=0.3, action=lambda: lib.table._context(rr.center()))
    if s.menu is not None:
        attempt("Analyse again", lambda: s.choose("Analyse again", after=0.5))
        d = s.visible_dialogs()
        if d:
            s.show(d[0], margin=40)
            s.hold(2.0)
            attempt("close", lambda: s.click(find_button(d[0], "Cancel"), after=0.3))
    s.full()
    say(s, "Your cues are never touched, and Rekordbox's own analysis can be restored, from the same menu.")
    rr = row_rect(lib.table, "Glass Garden")
    s.click(lib.table.viewport(), rr, after=0.4, action=lambda: lib.table._context(rr.center()))
    if s.menu is not None:
        r = attempt("restore item", lambda: menu_item_rect(s, "Restore Rekordbox"))
        if r is not None:
            s.move_to(r.x() + min(80, r.width() / 3), r.center().y())
            s.spot(rect=r, pad=2)
            s.hold(1.8)
            s.unspot()
        s.menu.close()
        s.menu = None
    finish(s)


def camelot_wheel(s: vk.Studio, p: Any, key_col: Any) -> None:
    """Roue Camelot dessinée à côté de la colonne Key (12 couleurs, A dedans, B dehors)."""
    import math

    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QFont

    from drawn import CAMELOT

    r = s.to_canvas(key_col)
    a = vk._ease((s.t - s.spot_since) / 0.4)
    R = 210.0
    c = QPointF(min(s.W - R - 40, r.right() + R + 70), 475)
    p.setOpacity(a)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(12, 12, 16, 235))
    p.drawEllipse(c, R + 26, R + 26)
    f = QFont()
    f.setPixelSize(19)
    f.setBold(True)
    p.setFont(f)
    for i in range(12):
        ang = -math.pi / 2 + i * math.pi / 6
        for ring, rad in (("B", R * 0.82), ("A", R * 0.5)):
            col = QColor(CAMELOT[i])
            if ring == "A":
                col = col.darker(130)
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            pt = QPointF(c.x() + rad * math.cos(ang), c.y() + rad * math.sin(ang))
            p.drawEllipse(pt, 24, 24)
            p.setPen(QColor("#0E0E10"))
            p.drawText(QRectF(pt.x() - 24, pt.y() - 24, 48, 48), Qt.AlignCenter, f"{i + 1}{ring}")
    p.setOpacity(1.0)


def ch7_library(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    from djsync.ui.views.library_view import ALL

    lib = app.views["library"]
    start_on(s, app, "library")
    say(s, "The Library works like a mini Rekordbox: playlists and folders on the left,")
    s.show(lib.nav, margin=30, dy=0.4)
    s.spot(lib.nav)
    s.hold(0.4)
    say(s, "and a built-in player with its waveform.")
    s.unspot()
    s.full()
    s.click(lib.nav.viewport(), nav_rect(lib, playlist_iid(app, "Warm-up")), after=0.2)
    play_row(s, lib, "Low Sun")
    s.show(app.player_bar, margin=20)
    s.spot(app.player_bar)
    say(s, "To add a track to a playlist, just drag it from the list and drop it onto the playlist.")
    app.player_bar.stop_btn.click()
    s.full()
    s.click(lib.nav.viewport(), nav_rect(lib, ALL), after=0.2)
    target = playlist(app, "Closing")
    track = next(x for x in app.ctrl.library.list_tracks() if x.title == "Harbour Lights")
    s.drag(lib.table.viewport(), row_rect(lib.table, "Harbour Lights"), lib.nav.viewport(),
           nav_rect(lib, f"p{target.playlist_id}"), "Harbour Lights",
           lambda: lib._drop_on(target, [track.content_id]), after=0.3)
    say(s, "Select a track and move it up or down with the arrows to build your set, then save the new order.")
    s.click(lib.nav.viewport(), nav_rect(lib, playlist_iid(app, "Warm-up")), after=0.2)
    s.click(lib.table.viewport(), row_rect(lib.table, "Lantern"), after=0.2)
    s.click(lib.up_btn, after=0.3)
    s.click(lib.up_btn, after=0.3)
    attempt("save order", lambda: s.click(lib.save_btn, after=0.4) if lib.save_btn.isVisible() else None)
    say(s, "Pick a track, then Harmonic in the menu: only the tracks that mix in key with it stay in the list. "
           "Pick Harmonic again to see everything.")
    s.click(lib.table.viewport(), row_rect(lib.table, "Low Sun"), after=0.2)
    s.until("Harmonic", offset=-0.4)
    s.click(lib.tools_btn, after=0.2)
    attempt("harmonic", lambda: s.choose("Harmonic", after=1.6))
    s.until("again", offset=-1.0)
    s.click(lib.tools_btn, after=0.2)
    attempt("harmonic off", lambda: s.choose("Harmonic", after=0.3))
    say(s, "Column views switch the columns in one click: from building a set, to checking the quality of your "
           "files, and back.")
    s.click(lib.view_btn, after=0.3)
    attempt("view menu", lambda: s.choose("Quality and files", after=1.4))
    s.click(lib.view_btn, after=0.3)
    attempt("view back", lambda: s.choose("Essential", after=0.3))
    say(s, "Press I for the Info panel: every detail of the track, and you can edit them all.")
    s.click(lib.table.viewport(), row_rect(lib.table, "Low Sun"), after=0.2)
    from PySide6.QtCore import Qt

    press(lib.table, Qt.Key_I)
    s.pump(0.5)
    if lib.info_panel.isVisible():
        s.show(lib.info_panel, margin=30)
        s.spot(lib.info_panel)
    s.pace()
    s.unspot()
    attempt("close info", lambda: lib.show_info(False))


def leave_grid(app: Any, s: vk.Studio) -> None:
    """Ferme l'éditeur sans enregistrer (et sans laisser la question à l'image)."""
    ge = app.grid_editor
    attempt("undo", lambda: ge.reset_btn.click())
    s.pump(0.2)
    ge.close()
    s.pump(0.3)
    for d in s.visible_dialogs():
        attempt("leave", lambda: find_button(d, "Leave without saving").click())
    s.pump(0.3)


def ch8_grid(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    from PySide6.QtCore import QRect

    from djsync.ui.views.library_view import ALL

    lib = app.views["library"]
    app.show_view("library")
    lib.nav.setCurrentItem(lib._items[ALL])
    s.pump(0.6)
    s.full(now=True)
    say(s, "Grid and cues is where a track gets ready for the decks. Play a track, then press the Grid and cues "
           "button of the player.")
    s.until("Play", offset=-0.2)
    play_row(s, lib, "Tidal Room (Live)")
    s.show(app.player_bar.grid_btn, margin=200, min_w=900, dy=0.7)
    s.until("button", offset=-0.6)
    s.spot(app.player_bar.grid_btn, pad=6)
    s.until("player", offset=-0.7)
    s.unspot()
    s.click(app.player_bar.grid_btn, after=0.1)
    s.wait_quiet(lambda: app.grid_editor is not None and app.grid_editor.isVisible()
                 and getattr(app.grid_editor, "_wave_state", "ready") != "loading", timeout=12)
    ge = app.grid_editor
    s.full(now=True)
    say(s, "This live version does not keep one tempo, so DJSync splits it into passages: steady, ramp or free,")
    s.until("passages", offset=-0.3)
    s.spot(ge.canvas, QRect(0, 0, ge.canvas.width(), 64), pad=4)
    s.until("steady")
    s.show(ge.seg_tools.card, margin=40, min_w=1300, dy=0.5)
    s.spot(ge.seg_tools.card)
    say(s, "each with its own BPM: here the second passage is faster, and the grid follows it, beat after beat.")
    s.full()
    s.until("grid", offset=-0.4)
    s.show(ge.canvas, margin=20, dy=0.4)
    s.spot(ge.canvas)
    s.pace()
    s.unspot()
    s.cut()
    s.full(now=True)
    say(s, "In the Cues tab, set your own hot cues: put the cursor on a kick and press a pad, A, then B, "
           "in the Rekordbox colours.")
    s.click(find_button(ge.tabs_bar, "Cues"), after=0.3)
    s.until("cursor", offset=-0.3)
    s.click(ge.canvas, QRect(int(ge.canvas.width() * 0.22), int(ge.canvas.height() * 0.5), 4, 4), after=0.3)
    s.until("pad", offset=-0.2)
    pads = getattr(ge.cue_panel, "pads", None) or getattr(ge.cue_panel, "pad_btns", None)
    if pads:
        first = pads[0] if isinstance(pads, (list, tuple)) else list(pads.values())[0]
        s.click(first, after=0.2)
        s.click(ge.canvas, QRect(int(ge.canvas.width() * 0.55), int(ge.canvas.height() * 0.5), 4, 4), after=0.1)
        second = pads[1] if isinstance(pads, (list, tuple)) else list(pads.values())[1]
        s.click(second, after=0.2)
    else:
        print("  [tour] skipped: cue pads not found", flush=True)
    s.show(ge.cue_panel, margin=30, min_w=1300)
    s.spot(ge.cue_panel)
    say(s, "Or let Suggest cues propose cues on the real parts of the track. Nothing is written before you "
           "press Save.")
    s.full()
    s.click(ge.cue_panel.suggest_btn, after=0.6)
    for d in s.visible_dialogs():
        s.show(d, margin=30)
        s.hold(1.4)
        attempt("keep cues", lambda: s.click(ok_button(d), after=0.4))
    s.full()
    s.until("Save", offset=-0.7)
    s.click(app.grid_editor.save_btn, after=0.1)
    s.sfx("ding")
    if app.grid_editor is not None and app.grid_editor.isVisible():
        app.grid_editor.close()
    close_dialogs(s)
    finish(s)


def ch9_diagnostic(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    """Un seul chapitre : à quoi sert le Diagnostic, puis ses onglets dans l'ordre de l'écran."""
    s.full(now=True)
    say(s, "The Diagnostic finds what's wrong in your library, and fixes it with you, one tab per kind of problem.")
    nav(s, app, "diagnostic", after=0.6)
    page = app.stack.currentWidget()
    tabs = page.findChild(__import__("djsync.ui.diag_tabs", fromlist=["DiagTabs"]).DiagTabs)
    if tabs is not None:
        s.until("tab")
        s.show(tabs, margin=30, min_w=1300, dy=0.2)
        s.spot(tabs)
    # Un son
    say(s, "When a track acts strange, One track looks at everything about it: its info, duplicates, quality, "
           "and the file itself.")
    s.full()
    s.click(find_button(page, "One track"), after=0.3)
    page = app.stack.currentWidget()
    s.click(page.entry, after=0.1)
    s.type(page.entry, "echo valley", cps=20)
    s.pump(0.3)
    attempt("pick", lambda: s.click(page.list.viewport(), page.list.visualItemRect(page.list.item(0)), after=0.6))
    s.hold(0.4)
    # Fichiers introuvables
    say(s, "If a file was moved or renamed, Missing files finds it again and relinks it: playlists, grid and cues "
           "are kept.")
    s.click(find_button(page, "Missing files"), after=0.3)
    page = app.stack.currentWidget()
    attempt("analyse now", lambda: s.click(find_button(page, "Analyse now"), after=0.1))
    s.wait_quiet(lambda: getattr(page, "list", None) is not None and page.list.count() > 0, timeout=20)
    s.full(now=True)
    attempt("pick missing", lambda: s.click(page.list.viewport(), page.list.visualItemRect(page.list.item(0)),
                                            after=0.4))
    attempt("relink", lambda: s.click(find_button(page, "Use the file found here"), after=0.3))
    attempt("apply", lambda: s.click(page.apply_btn, after=0.4))
    close_dialogs(s)
    # Doublons
    say(s, "When the same track is there twice, Duplicates compares the audio, not just the title, and merges them, "
           "keeping the hot cues of the version you choose.")
    s.click(find_button(page, "Duplicates"), after=0.3)
    page = app.stack.currentWidget()
    attempt("analyse now", lambda: s.click(find_button(page, "Analyse now"), after=0.2))
    s.wait_quiet(lambda: not getattr(page, "_loading", False), timeout=30)
    s.full(now=True)
    s.hold(2.0)
    # Qualité
    say(s, "For low-quality files, Quality measures every file and finds a better version, with the gain shown "
           "before anything is replaced.")
    s.click(find_button(page, "Quality"), after=0.3)
    page = app.stack.currentWidget()
    attempt("measure", lambda: s.click(find_button(page, "Analyse now"), after=0.2))
    s.wait_quiet(lambda: False, timeout=4)
    s.full(now=True)
    s.hold(2.0)
    # Uniformiser
    say(s, "For messy titles, Uniformise suggests clean titles, artists, year, genre and artwork, track by track.")
    s.click(find_button(page, "Uniformise"), after=0.4)
    page = app.stack.currentWidget()
    sb = page.scope_bar
    s.click(sb.choice, after=0.2, action=lambda: sb.choice.setCurrentIndex(3))
    s.pump(0.3)
    names = [sb.playlists.itemText(i) for i in range(sb.playlists.count())]
    if "To clean" in names:
        s.click(sb.playlists, after=0.2, action=lambda: sb.playlists.setCurrentIndex(names.index("To clean")))
    s.click(sb.start_btn, after=0.2)
    s.wait_quiet(lambda: page.scan_bar.isHidden() or page.scan_bar.value() >= page.scan_bar.maximum(), timeout=30)
    s.full(now=True)
    s.hold(0.5)
    say(s, "Each value shows where it comes from: green is a sure match, orange needs a check, and grey comes "
           "from the title only.")
    from PySide6.QtWidgets import QLabel

    legend = attempt("legend", lambda: next(lb for lb in page.findChildren(QLabel)
                                            if lb.isVisible() and lb.text().startswith("Suggested values")).parentWidget())
    if legend is not None:
        s.show(legend, margin=40, min_w=1200, dy=0.3)
        s.spot(legend)
    say(s, "Validate the tracks that look right, then Save validated tracks.")
    s.full()
    vb = attempt("validate", lambda: next(b for b in page.findChildren(type(page.save_btn))
                                          if b.isVisible() and b is not page.save_btn
                                          and b.text().startswith(("Validate", "Valid"))))
    if vb is not None:
        s.until("Validate", offset=-0.2)
        s.click(vb, after=0.4)
    s.until("Save", offset=-0.6)
    s.show(page.save_btn, margin=60, min_w=1000, dy=0.4)
    s.click(page.save_btn, after=0.5)
    for d in s.visible_dialogs():
        attempt("confirm save", lambda: s.click(ok_button(d), after=0.6))
    s.sfx("ding")
    s.full()
    close_dialogs(s)
    finish(s)


def ch10_transfer(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    home = app.views["home"]
    app.show_view("home")
    s.pump(0.4)
    s.full(now=True)
    say(s, "DJSync also works on the Rekordbox collection of your computer, version 6 or 7. "
           "It only writes while Rekordbox is closed.")
    cards = [home.cards_lay.itemAt(i).widget() for i in range(home.cards_lay.count())]
    card = [c for c in cards if c is not None and c.isVisible()][1]
    s.until("Rekordbox", offset=-0.3)
    s.show(card, margin=50)
    s.spot(card)
    s.pace()
    s.hold(0.6)
    s.unspot()
    s.cut()
    sync_schema(s)
    s.cut()
    s.full(now=True)
    say(s, "Pick the playlists and compare: you review everything first, and nothing is ever removed.")
    nav(s, app, "library", after=0.2)                                  # 1.5.0 (C275) : tuile retirée
    s.click(app.views["library"].transfer_btn, after=0.5)
    page = app.stack.currentWidget()
    d = page.direction
    for i in range(d.count()):
        if d.itemText(i).startswith("Computer"):
            s.click(d, after=0.3, action=lambda i=i: d.setCurrentIndex(i))
            break
    from PySide6.QtWidgets import QTreeWidget

    side = page.side_a
    tree = getattr(side, "tree", None) or next(iter(side.findChildren(QTreeWidget)))
    items = [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]
    target = next((it for it in items if it.text(0).strip().startswith("Records to USB")), None)
    if target is not None:
        from PySide6.QtCore import Qt

        r = tree.visualItemRect(target)
        s.click(tree.viewport(), r, after=0.3, action=lambda: target.setCheckState(0, Qt.Checked))
    s.click(page.compare_btn, after=0.2)
    s.wait_quiet(lambda: page.pages.currentWidget() is page.review_page, timeout=10)
    s.show(page.review_page, margin=20, min_w=1400, dy=0.4)
    s.hold(1.4)
    say(s, "A track with no analysis is analysed on arrival, so it never reaches the drive "
           "without a BPM. Your rating, colour, label and comment come along too.")
    s.full()
    s.click(page.apply_btn, after=0.2)
    s.wait_quiet(lambda: page.pages.currentWidget() is page.summary_page, timeout=60)
    s.sfx("ding")
    s.show(page.summary_page, margin=20, min_w=1400, dy=0.4)
    s.hold(2.0)
    finish(s)


def sync_schema(s: vk.Studio) -> None:
    """Le principe de Transfert et synchro, dessiné : deux bibliothèques, les playlists qui passent d'un côté
    à l'autre, dans un sens ou dans les deux."""
    import drawn as dw
    from ad_video import Film, P, Q, _center
    from drawn import BG, BORDER, ELEV, FAINT, SURFACE, TEXT

    film = Film(s, ((s.W - 1440) / 2, 0, 1440, 1080), heads=False)
    k = film.k
    names = ("Warm-up", "Peak time", "Saturday", "Records to USB")

    def draw(p: Any, t: float, W: Any) -> None:
        both = t > W.at("both") - 0.1
        sync = (t - W.at("same")) / 1.4
        for side in (0, 1):
            r = Q(70 + side * 790, 130, 510, 760)
            k.box(p, r, SURFACE, 22, border=BORDER, bw=3)
            if side == 0:
                k.usb(p, r.x() + 40, r.y() + 80, 0.6, "")
                k.text(p, Q(r.x() + 230, r.y() + 40, 270, 80), "USB drive", 34, TEXT, True)
            else:
                k.laptop(p, Q(r.x() + 30, r.y() + 34, 150, 100), 0.5)
                k.text(p, Q(r.x() + 200, r.y() + 40, 300, 80), "This computer", 34, TEXT, True)
            for i, n in enumerate(names):
                have = (side == 0 and i < 3) or (side == 1 and i == 3) or (side == 1 and sync > 0.3 + i * 0.15) \
                    or (side == 0 and both and i == 3)
                rr = Q(r.x() + 30, r.y() + 190 + i * 120, r.width() - 60, 96)
                k.box(p, rr, ELEV if have else BG, 14, border=BORDER if have else FAINT, bw=2)
                k.text(p, rr.adjusted(26, 0, -10, 0), n, 30, TEXT if have else FAINT, have)
        if sync > 0:
            dirs = (0, 1) if both else (0,)
            for d in dirs:
                y = 470 + d * 140
                a0, b0 = (P(600, y), P(840, y)) if d == 0 else (P(840, y), P(600, y))
                k.arrow(p, a0, b0, s.accent, 8, 22)
                for j in range(3):
                    f = (max(0.0, sync) * 1.2 + j / 3) % 1.0
                    x = a0.x() + (b0.x() - a0.x()) * f
                    k.box(p, Q(x - 14, y - 42, 28, 22), dw.CAMELOT[(j * 4 + d) % 12], 6)
            k.text(p, Q(560, 690, 320, 60), "one way or both" if both else "one way", 28, s.accent, True, _center())

    film.plan("Transfer and sync keeps the same playlists on your drive and your computer, one way, or both ways.",
              draw, "", [("same", "whoosh"), ("both", "pop")], tail=1.0)


def ch11_live(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    from ad_video import Film, Q, _center
    from drawn import ELEV, GOOD, TEXT, ease

    home = app.views["home"]
    app.show_view("home")
    s.pump(0.3)
    s.full(now=True)
    say(s, "Someone asks for a track in the middle of your set. Rekordbox is open, and it stays open.")
    tile = home.live_card                                              # 1.5.0 (C275)
    s.show(tile, margin=60, min_w=900, dy=0.5)
    s.spot(tile, pad=6)
    s.hold(1.0)
    s.unspot()
    s.click(tile, after=0.4)
    page = app.stack.currentWidget()
    s.full()
    say(s, "Type it in live mode. DJSync downloads it, analyses it, and sets the beat grid and the cues.")
    s.click(page.entry, after=0.1)
    s.type(page.entry, "moonwalk disco", cps=18)
    s.click(page.search_btn, after=0.2)
    s.wait_quiet(lambda: page.found.topLevelItemCount() > 0, timeout=8)
    s.click(page.found.viewport(), page.found.visualItemRect(page.found.topLevelItem(0)), after=0.2)
    s.click(page.add_btn, after=0.3)
    s.show(page.tracks, margin=30, min_w=1300, dy=0.4)
    s.spot(page.tracks)
    s.wait_quiet(lambda: page.tracks.topLevelItemCount() > 0 and "ready" in page.tracks.topLevelItem(0).text(
        page.tracks.columnCount() - 1).lower(), timeout=40)
    say(s, "Ready in under a minute: the status says ready.")
    s.spot(page.tracks)
    s.sfx("ding")
    s.pace()
    s.hold(1.0)
    s.unspot()
    s.cut()
    say(s, "It works with Rekordbox: the track shows up there, in a DJSync Live playlist. The setup is explained "
           "step by step in the app, and it takes two seconds.")
    film = Film(s, ((s.W - 1440) / 2, 0, 1440, 1080), heads=False)
    k = film.k
    t_pl = (s.word_time("DJSync") or s.t + 2.0) - s.t
    t_set = (s.word_time("setup") or s.t + 4.0) - s.t

    def rb(p: Any, t: float) -> None:
        p.translate((s.W - 1440) / 2, 0)
        k.text(p, Q(0, 60, 1440, 90), "In Rekordbox", 64, TEXT, True, _center())
        R = Q(170, 200, 1100, 470)
        k.box(p, R, "#1B1D22", 16, border="#3A3E48", bw=3)
        k.box(p, Q(R.x(), R.y(), R.width(), 60), "#262932", 16)
        k.text(p, Q(R.x() + 24, R.y(), 600, 60), "Rekordbox", 28, TEXT, True)
        a = ease((t - t_pl + 0.2) / 0.4)
        p.setOpacity(a)
        r = Q(R.x() + 30, R.y() + 100, 330, 56)
        k.box(p, r, s.accent, 8, alpha=90)
        k.text(p, r.adjusted(16, 0, 0, 0), "DJSync Live", 28, TEXT, True)
        row = Q(R.x() + 400, R.y() + 100, R.width() - 430, 64)
        k.box(p, row, "#22252C", 10, border=GOOD, bw=3)
        k.text(p, row.adjusted(20, 0, 0, 0), "Moonwalk Disco  ·  Disco Pilots  ·  124 BPM", 26, TEXT, True)
        p.setOpacity(1)
        b = ease((t - t_set + 0.2) / 0.4)
        if b > 0:
            p.setOpacity(b)
            r2 = Q(370, 730, 700, 96)
            k.box(p, r2, ELEV, 48, border=GOOD, bw=3)
            k.text(p, r2, "Set up once  ·  2 seconds", 40, GOOD, True, _center())
            p.setOpacity(1)

    s.scene(max(0.5, s._voice_until - s.t + 0.8), rb)
    s.cut()
    s.full(now=True)
    say(s, "Nothing is written to Rekordbox's library during the live. After the set, close Rekordbox and press "
           "End the live: DJSync files the tracks in your collection, without duplicates.")
    s.full()
    s.until("close", offset=-0.2)
    s.spot(page.finish_btn, pad=6)
    s.until("End", offset=-0.2)
    s.unspot()
    s.click(page.finish_btn, after=0.4)
    for d in s.visible_dialogs():
        s.show(d, margin=30)
        s.hold(1.2)
        attempt("confirm end", lambda: s.click(ok_button(d), after=0.6))
    s.full()
    s.hold(0.8)
    close_dialogs(s)
    finish(s)


def ch12_backups(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    home = app.views["home"]
    app.show_view("home")
    s.pump(0.4)
    s.full(now=True)
    say(s, "Your drive is backed up. The library as it was before DJSync is kept forever,")
    attempt("backups", lambda: app.open_backups())
    s.pump(0.6)
    dlg = s.visible_dialogs()
    if dlg:
        d = dlg[0]
        s.show(d, margin=30)
        lst = getattr(d, "list", None)
        if lst is not None and lst.count():
            last = lst.item(lst.count() - 1)
            s.spot(lst.viewport(), lst.visualItemRect(last), pad=4)
        s.hold(0.6)
        say(s, "and DJSync keeps regular backups: yearly, monthly, weekly and recent ones.")
        s.unspot()
        if lst is not None:
            s.spot(lst)
        s.hold(0.6)
        say(s, "Pick one, and one click restores it.")
        s.unspot()
        if lst is not None and lst.count():
            s.click(lst.viewport(), lst.visualItemRect(lst.item(0)), after=0.3)
        s.spot(d.restore_btn, pad=6)
        s.move_to(*_center_of(s, d.restore_btn))
        s.until("restores", offset=0.3)
        s.unspot()
        d.reject()
        s.pump(0.2)
    close_dialogs(s)
    s.full()
    say(s, "Before you leave, Ready for the set checks the drive for the players at the venue, "
           "with a fix button on every problem.")
    s.click(find_button(home.cards, "Ready for the set"), after=0.3)
    s.wait_quiet(lambda: bool(s.visible_dialogs()), timeout=10)
    for d in s.visible_dialogs():
        s.show(d, margin=30)
    s.hold(2.4)
    close_dialogs(s)
    s.full()
    say(s, "Then press Eject: everything is written and checked. Plug it into the decks.")
    s.show(app.eject_btn, margin=140, min_w=800, dy=0.6)
    s.click(app.eject_btn, after=1.0)
    s.sfx("ding")
    finish(s)


def _center_of(s: vk.Studio, w: Any) -> Tuple[float, float]:
    r = s.rect_of(w)
    return r.center().x(), r.center().y()


def ch13_settings(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    """Un simple tour des menus des réglages : chaque rubrique est cliquée quand elle est nommée."""
    sv = app.views["settings"]
    start_on(s, app, "settings")
    names = [sv.sections.item(i).text().strip() for i in range(sv.sections.count())]
    say(s, "Settings groups everything you can change, topic by topic, in the list on the left.")
    s.show(sv.sections, margin=30, min_w=1100, dy=0.4)
    s.spot(sv.sections, pad=6)
    s.pace()
    s.hold(0.6)
    say(s, "General for the look and the language, Libraries, Download, Analysis, Accessibility, and Backups "
           "and space.")
    s.full()
    for word in ("General", "Libraries", "Download", "Analysis", "Accessibility", "Backups"):
        idx = next((k for k, n in enumerate(names) if n.lower().startswith(word.lower()[:6])), None)
        if idx is None:
            print(f"  [tour] skipped: section {word}", flush=True)
            continue
        s.until(word, offset=-0.25)
        r = sv.sections.visualItemRect(sv.sections.item(idx))
        s.click(sv.sections.viewport(), r, after=0.1)
        s.spot(sv.sections.viewport(), r, pad=4)
    s.pace()
    s.hold(1.2)
    finish(s)


def ch15_outro(app: Any, s: vk.Studio, ctx: Dict[str, Any]) -> None:
    s.chapter("")
    s.voice_over_scenes = True
    say(s, "DJSync is free and open source. No account, no subscription, no server.")
    s.card(["DJSync", "Free · Open source · No account"], 0.5, cta=CTA)
    s.cut()
    say(s, "Download it on GitHub and tell us what you think. And if you have real CDJs, "
           "we'd love your test reports.")
    s.card(["Testers with real CDJs wanted", "github.com/Pikkol0/djsync"], 0.5)
    s.hold(0.8)


CHAPTERS: List[Tuple[str, Callable[..., None], bool]] = [
    ("Intro", ch0_intro, False),
    ("Install and first launch", ch1_install, True),
    ("Home and navigation", ch2_home, False),
    ("Search and download", ch3_search, False),
    ("Downloads", ch4_downloads, False),
    ("Analysis", ch6_analysis, False),
    ("Library", ch7_library, False),
    ("Grid & cues", ch8_grid, False),
    ("Diagnostic", ch9_diagnostic, False),
    ("Your computer and Transfer & sync", ch10_transfer, False),
    ("Live mode", ch11_live, False),
    ("Backups and Ready for the set", ch12_backups, False),
    ("Settings", ch13_settings, False),
    ("Outro", ch15_outro, False),
]


# ============================================================================ tournage
def prepare_chapter(i: int, ctx: Dict[str, Any], app: Any) -> None:
    """Préparatifs propres à un chapitre (avant le tournage, hors image)."""
    if CHAPTERS[i][1] is ch6_analysis:                         # un son « analysé par Rekordbox » (démo)
        cid = next(x.content_id for x in app.ctrl.library.list_tracks() if x.title == "Glass Garden")
        type(app.ctrl).rekordbox_originals = property(lambda self: {cid})
    if CHAPTERS[i][1] is ch9_diagnostic:                       # un fichier déplacé : Fichiers introuvables
        lib = app.ctrl.library
        t = next(x for x in lib.list_tracks() if x.title == "Night Engine")
        src = Path(str(ctx["usb"]) + t.path)
        dst = ctx["usb"] / "Contents" / "Moved" / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_file():
            src.rename(dst)


def shoot(i: int, out: Path, fps: int, dry: bool) -> Path:
    import tour_demo
    import tour_voice

    tour_voice.SPEED = SPEED
    title, fn, fresh = CHAPTERS[i]
    vk.install_menu_patch()
    app, ctx = tour_demo.build_app(BASE, APP, zoom=120, theme=THEME, fresh=fresh)
    path = out / f"ch{i:02d}.mp4"
    s = vk.Studio(app, str(path), fps, ctx["accent"], CANVAS, DISPLAY, APP, portrait=False, dry=dry,
                  voice_len=tour_voice.voice_len, band=BAND, band_font=52, band_rows=1,
                  scene_box=(0, 0, DISPLAY[2], DISPLAY[3]), words=tour_voice.word_times)
    s.pump(4 if not fresh else 1.5)
    attempt("prepare", lambda: prepare_chapter(i, ctx, app))
    s.voice_over_scenes = True                 # cartons dessinés : sous leur réplique, pas après
    try:
        if 0 < i < len(CHAPTERS) - 1:
            s.chapter(title)
            s.sfx("whoosh")
        fn(app, s, ctx)
    finally:
        s.close()
        app.close()
    print(f"chapter {i}: {path} ({s.n / fps:.1f} s)", flush=True)
    return path


def assemble(out: Path, fps: int) -> Path:
    """Chapitres bout à bout (copie sans réencodage), répliques recalées, puis voix + musique + bruitages."""
    import tour_voice

    tour_voice.SPEED = SPEED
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
            if subprocess.run(cmd).returncode:
                print(f"chapter {i}: FAILED", flush=True)
    if not args.dry and (args.assemble or not args.only):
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

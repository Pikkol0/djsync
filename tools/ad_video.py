"""OUTIL DE DÉVELOPPEMENT : pub portrait de DJSync (V01, version 3) et intro dessinée de la visite.

Pub : 14 plans dessinés (tools/drawn.py), pensés en paysage 1440 x 1080 et posés en petit sur toute la
largeur du portrait ; gros titre en haut, sous-titres dynamiques sous l'animation, rien dans les 370 px du
bas (boutons des réseaux). Chaque plan dure sa réplique + 0,3 s : pas de blanc. Chaque élément apparaît
quand son mot est prononcé (horodatage des mots, tools/tour_voice.word_times).
"""
from __future__ import annotations

import math
from typing import Any, Callable, Sequence, Tuple

import drawn as dw
from drawn import BG, BORDER, DIM, ELEV, FAINT, GOOD, INK, SURFACE, TEXT, WARN, ERR, Words, ease

PORTRAIT_STAGE = (0, 450, 1080, 810)                 # animation (paysage en petit), 1440 x 1080 virtuels
PORTRAIT_BAND = (40, 1290, 1000, 260)                # sous-titres : sous l'animation, au-dessus des boutons
TRACKS = [("Low Sun", "Mira Vale", "118", "8A", "5:34"), ("Open Window", "Mira Vale", "123", "9A", "6:02"),
          ("Glasshouse", "Mira Vale & Teo Marlow", "120", "8B", "4:58"), ("Weightless", "Mira Vale", "122", "5A", "5:41")]
PLAYLIST = [("Low Sun", "Mira Vale"), ("Night Engine", "Vera Kask"), ("Kalimba Road", "Ayo Lagos"),
            ("Afterglow", "Nova Kale"), ("Static Bloom", "Kai Moreno"), ("Paper Boats", "Odessa Lane"),
            ("Red Room", "Olu Bassey"), ("Blue Hour", "Leon Varga")]


def Q(x: float, y: float, w: float, h: float) -> Any:
    from PySide6.QtCore import QRectF

    return QRectF(x, y, w, h)


def P(x: float, y: float) -> Any:
    from PySide6.QtCore import QPointF

    return QPointF(x, y)


class Film:
    def __init__(self, s: Any, stage: Tuple[float, float, float, float], heads: bool) -> None:
        self.s = s
        self.k = dw.Kit(s.accent)
        self.stage = stage
        self.heads = heads
        self.first = True
        self.tail = 0.7 if heads else 0.3            # pub : un temps après chaque réplique pour comprendre

    # ------------------------------------------------------------------ plan
    def plan(self, text: str, draw: Callable[[Any, float, Words], None], head: str = "",
             sfx: Sequence[Tuple[Any, str]] = (), tail: float = 0.0, lead: float = 0.0) -> None:
        s = self.s
        W = Words(text)
        tail = tail or self.tail
        if not self.first:
            s.cut(0.2)
        self.first = False
        start = s.t + lead
        s.events.append({"t": round(s.t, 3), "kind": "sfx", "text": "whoosh", "key": "whoosh"})
        for at, name in sfx:
            when = at if isinstance(at, (int, float)) else W.at(at)
            s.events.append({"t": round(start + when, 3), "kind": "sfx", "text": name, "key": name})
        sx, sy, sw, sh = self.stage
        u = sw / 1440

        def frame(p: Any, t: float) -> None:
            from PySide6.QtCore import QRectF

            if self.heads and head:
                a = ease((t + lead) / 0.35)
                p.setOpacity(a)
                px = 84.0
                while px > 40 and self.k.width(head, px, True) > s.W - 100:
                    px -= 4
                self.k.text(p, QRectF(40, sy - 250 + (1 - a) * 20, s.W - 80, 160), head, px, "#FFFFFF", True,
                            _center())
                p.setOpacity(1)
            p.save()
            p.setClipRect(QRectF(sx, sy, sw, sh))
            p.translate(sx, sy)
            p.scale(u, u)
            draw(p, t, W)
            p.restore()

        if lead > 0:
            s.scene(lead, lambda p, t: frame(p, t - lead))
        s.say(text)
        s.scene(W.dur + tail, lambda p, t: frame(p, t))

    def title(self, seconds: float, big: str, sub: str = "") -> None:
        """Carton muet (musique seule) : le sujet, le temps de le lire."""
        s = self.s
        sx, sy, sw, sh = self.stage
        u = sw / 1440

        def draw(p: Any, t: float) -> None:
            from PySide6.QtCore import QRectF

            p.save()
            p.translate(sx, sy)
            p.scale(u, u)
            a = ease((t - 0.2) / 0.6)
            p.setOpacity(a)
            self.k.text(p, QRectF(0, 330 + (1 - a) * 30, 1440, 200), big, 120, "#FFFFFF", True, _center())
            if sub:
                b = ease((t - 0.8) / 0.6)
                p.setOpacity(b)
                self.k.text(p, QRectF(0, 540, 1440, 100), sub, 60, s.accent, True, _center())
            p.restore()

        s.events.append({"t": round(s.t + 0.2, 3), "kind": "sfx", "text": "whoosh", "key": "whoosh"})
        s.scene(seconds, draw)
        self.first = False

    # ================================================================== pub
    def ad(self) -> None:
        k = self.k
        acc = self.s.accent
        self.title(2.4, "From playlist to decks", "without Rekordbox")

        # 1 — playlist, clé, platine
        def p1(p: Any, t: float, W: Words) -> None:
            a = ease((t - W.at("playlist") + 0.3) / 0.35)
            if a > 0:
                p.setOpacity(a)
                scr = k.phone(p, Q(110, 250, 270, 500), 1)
                k.text(p, Q(scr.x() + 10, scr.y() + 4, scr.width(), 50), "Saturday", 30, TEXT, True)
                for i in range(6):
                    y = scr.y() + 70 + i * 62
                    k.box(p, Q(scr.x() + 10, y, 42, 42), dw.CAMELOT[(i * 3) % 12], 8)
                    k.box(p, Q(scr.x() + 64, y + 6, 140 - (i % 3) * 22, 13), "#3A3A48", 6)
                    k.box(p, Q(scr.x() + 64, y + 26, 90 - (i % 2) * 20, 10), "#2A2A34", 5)
                p.setOpacity(1)
            b = ease((t - W.at("USB") + 0.25) / 0.35)
            if b > 0:
                p.setOpacity(b)
                k.usb(p, 560 - (1 - b) * 40, 500, 1.0, "DEMO")
                p.setOpacity(1)
            c = ease((t - W.at("DJ") + 0.3) / 0.4)
            if c > 0:
                p.setOpacity(c)
                k.deck(p, Q(1010, 170, 360, 506), 1, spin=t * 2)
                p.setOpacity(1)
            if b > 0:
                p.setOpacity(b)
                k.arrow(p, P(410, 500), P(530, 500), DIM, 6)
                p.setOpacity(1)
            if c > 0:
                p.setOpacity(c)
                k.arrow(p, P(860, 500), P(975, 500), DIM, 6)
                p.setOpacity(1)
            d = ease((t - W.at("Saturday")) / 0.3)
            if d > 0:
                p.setOpacity(d)
                r = Q(1060, 720 + (1 - d) * 20, 260, 70)
                k.box(p, r, acc, 35)
                k.text(p, r, "SAT · 23:00", 30, INK, True, _center())
                p.setOpacity(1)

        self.plan("You've got a playlist, a USB drive, and a DJ set on Saturday.", p1, "Saturday's set",
                  [("playlist", "pop"), ("USB", "pop"), ("DJ", "pop"), ("Saturday", "ding")], lead=0.5, tail=1.2)

        # 2 — le parcours habituel
        steps = [("finding", "Find each link"), ("downloading", "Download one by one"), ("filing", "File in a folder"),
                 ("importing", "Import into Rekordbox"), ("exporting", "Export to the drive")]

        def p2(p: Any, t: float, W: Words) -> None:
            slow = ease((t - W.at("That") + 0.2) / 0.5)
            for i, (word, label) in enumerate(steps):
                a = ease((t - W.at(word) + 0.15) / 0.35)
                if a <= 0:
                    continue
                x = 30 + i * 280
                r = Q(x, 150 + (1 - a) * 30, 250, 330)
                p.setOpacity(a * (1 - 0.45 * slow))
                k.box(p, r, SURFACE, 22, border=BORDER, bw=3)
                k.text(p, Q(r.x(), r.y() + 14, r.width(), 50), str(i + 1), 34, acc, True, _center())
                icon = Q(r.center().x() - 60, r.y() + 74, 120, 120)
                self._step_icon(p, i, icon, t - W.at(word))
                k.text(p, Q(r.x() + 14, r.y() + 210, r.width() - 28, 110), label, 30, TEXT, True,
                       _center() | _wrap())
                if i:
                    k.arrow(p, P(x - 26, 315), P(x - 6, 315), FAINT, 5, 10)
                p.setOpacity(1)
            if slow > 0:
                c = P(720, 760)
                p.setOpacity(slow)
                k.clock(p, c, 130 + 20 * slow, (t - W.at("That")) * 9, 1, WARN)
                k.text(p, Q(420, 910, 600, 70), "2 hours later…", 40, WARN, True, _center())
                p.setOpacity(1)

        self.plan("Usually, that means finding every track, downloading them one by one, filing them in a folder, "
                  "importing them into Rekordbox, then exporting to your drive. That takes ages.", p2, "The usual way",
                  [(w, "pop") for w, _l in steps] + [("ages", "click")], tail=1.2)

        # 3 — logo, clé, explorateur
        def p3(p: Any, t: float, W: Words) -> None:
            a = ease((t - W.at("Meet")) / 0.5)
            if a > 0:
                g = 0.5 + 0.5 * math.sin(t * 5)
                from PySide6.QtGui import QColor
                halo = QColor(acc)
                halo.setAlpha(int((40 + 40 * g) * a))
                p.setPen(_nopen())
                p.setBrush(halo)
                p.drawEllipse(P(720, 170), 110 * a, 110 * a)
                p.setOpacity(a)
                k.logo(p, 720, 170 - (1 - a) * 40, 170)
                p.setOpacity(1)
            b = ease((t - W.at("USB") + 0.2) / 0.35)
            if b > 0:
                p.setOpacity(b)
                k.usb(p, 40 - (1 - b) * 60, 560, 1.0, "DEMO")
                p.setOpacity(1)
            c = ease((t - W.at("lives") + 0.1) / 0.4)
            if c > 0:
                p.setOpacity(c)
                r = Q(350, 350 + (1 - c) * 30, 760, 420)
                k.explorer(p, r, 1, "DEMO (E:)", [("PIONEER", "folder"), ("Contents", "folder"),
                                                    ("DJSync.exe", "app")], hi=2, hi_a=ease((t - W.at("lives") - 0.4) / 0.3))
                k.arrow(p, P(320, 560), P(340, 560), DIM, 5, 10)
                p.setOpacity(1)
            d = ease((t - W.at("computer") + 0.2) / 0.35)
            if d > 0:
                p.setOpacity(d)

                def scr(pp: Any, r: Any) -> None:
                    k.logo(pp, r.center().x(), r.center().y() - 12, 56)
                    k.text(pp, Q(r.x(), r.bottom() - 34, r.width(), 30), "DJSync.exe", 18, TEXT, True, _center())

                k.laptop(p, Q(1150, 470 + (1 - d) * 30, 270, 200), 1, scr)
                p.setOpacity(1)

        self.plan("Meet DJSync: one small, free app that lives on your USB drive, or on your computer.", p3,
                  "Meet DJSync", [("Meet", "ding"), ("USB", "pop"), ("lives", "pop"), ("computer", "pop")])

        # 4 — recherche, playlist, téléchargement
        def p4(p: Any, t: float, W: Words) -> None:
            C = k.app(p, Q(30, 30, 1380, 1020), 1, "Search")
            y = k.page_title(p, C, 1, "Search", ("Search", "High quality", "Link or playlist"), 0)
            q = "mira vale"
            n = int(min(len(q), max(0, (t - 0.1) / max(0.1, W.at("track", end=True) - 0.1) * len(q))))
            k.field(p, Q(C.x(), y, C.width(), 64), 1, q[:n], "Search a track or paste a link", t < W.at("pick"))
            cols = k.header(p, Q(C.x(), y + 86, C.width(), 44), 1,
                            [("Title", .40), ("Artist", .30), ("Type", .1), ("Time", .1), ("", .1)])
            pick = W.at("pick") + 0.35
            for i, (title, artist, _b, _k, tm) in enumerate(TRACKS):
                a = ease((t - W.at("track") - 0.1 - i * 0.12) / 0.25)
                if a <= 0:
                    continue
                r = Q(C.x(), y + 140 + i * 66, C.width(), 60)
                p.setOpacity(a)
                if i == 0 and t > pick:
                    k.box(p, r, acc, 8, alpha=40)
                for (x, w), v in zip(cols, (title, artist, "Song", tm)):
                    k.text(p, Q(x, r.y(), w, r.height()), v, 23, TEXT, (x, w) == cols[0])
                x, w = cols[4]
                btn = Q(x + w - 60, r.y() + 8, 46, 44)
                dl = (t - W.at("download")) / 0.9 if i < 2 else -1
                if dl < 0:
                    k.box(p, btn, acc, 9, alpha=60, border=acc, bw=2)
                    k.text(p, btn, "↓", 26, acc, True, _center())
                elif dl < 1:
                    k.box(p, Q(x - 150, r.center().y() - 6, 190, 12), BORDER, 6)
                    k.box(p, Q(x - 150, r.center().y() - 6, 190 * max(0.0, dl - i * 0.25) / 0.75, 12), acc, 6)
                else:
                    k.check(p, btn.center().x(), btn.center().y(), 18)
                p.setOpacity(1)
            # choix de la playlist
            if W.at("pick") <= t < W.at("download") + 0.2:
                x, w = cols[4]
                target = P(x + w - 37, y + 170)
                e = ease((t - W.at("pick")) / 0.35)
                cur = P(target.x() + (1 - e) * 200, target.y() + (1 - e) * 300)
                if t > pick:
                    pop = Q(target.x() - 470, target.y() + 40, 420, 240)
                    k.box(p, pop, ELEV, 16, border=acc, bw=3)
                    k.text(p, Q(pop.x() + 24, pop.y() + 10, pop.width(), 50), "Add to playlists", 24, DIM, True)
                    for j, name in enumerate(("Warm-up", "Peak time", "Saturday")):
                        on = name == "Saturday" and t > W.at("playlist")
                        rr = Q(pop.x() + 24, pop.y() + 64 + j * 54, 30, 30)
                        k.box(p, rr, acc if on else SURFACE, 7, border=acc if on else FAINT, bw=2)
                        if on:
                            k.text(p, rr, "✓", 22, INK, True, _center())
                        k.text(p, Q(rr.right() + 16, rr.y() - 6, 300, 42), name, 26, TEXT, on)
                k.pointer(p, cur.x(), cur.y(), 1, t - pick)

        self.plan("Search a track, pick the playlist it goes into, and download.", p4, "Search and download",
                  [("pick", "click"), ("playlist", "click"), ("download", "pop")])

        # 5 — lien de playlist
        def p5(p: Any, t: float, W: Words) -> None:
            C = k.app(p, Q(30, 30, 1380, 1020), 1, "Search")
            y = k.page_title(p, C, 1, "Search", ("Search", "High quality", "Link or playlist"), 2)
            pasted = t > W.at("paste") + 0.1
            link = "https://open.spotify.com/playlist/saturday-set" if pasted else ""
            k.field(p, Q(C.x(), y, C.width() - 180, 64), 1, link, "Paste a link or a list of tracks", True)
            go = Q(C.right() - 160, y, 160, 64)
            k.box(p, go, acc, 12)
            k.text(p, go, "Read", 26, INK, True, _center())
            if pasted and t < W.at("paste") + 0.5:
                k.box(p, Q(C.x() + 18, y + 14, k.width(link, 24) + 10, 36), acc, 6, alpha=70)
            srcs = [("Spotify", "Spotify"), ("Apple Music", "Apple"), ("Deezer", "Deezer"), ("YouTube", "YouTube"),
                    ("SoundCloud", "SoundCloud"), ("+3", "more")]
            x = C.x()
            for name, word in srcs:
                on = bool(word) and t > W.at(word) - 0.05
                w = k.width(name, 22, True) + 44
                r = Q(x, y + 82, w, 46)
                k.box(p, r, acc if on else SURFACE, 23, border=acc if on else BORDER, bw=2)
                k.text(p, r, name, 22, INK if on else DIM, True, _center())
                x += w + 14
            if t > W.at("link"):
                n = min(len(PLAYLIST), int((t - W.at("link")) / 0.16) + 1)
                k.text(p, Q(C.x(), y + 146, C.width(), 44), f"Saturday set  ·  {n * 6} tracks found", 24, TEXT, True)
                for i in range(n):
                    title, artist = PLAYLIST[i]
                    r = Q(C.x(), y + 196 + i * 54, C.width(), 50)
                    k.box(p, Q(r.x(), r.y() + 13, 24, 24), acc, 6)
                    k.text(p, Q(r.x() + 40, r.y(), 400, r.height()), title, 22, TEXT, True)
                    k.text(p, Q(r.x() + 460, r.y(), 360, r.height()), artist, 22, DIM)
                    k.text(p, Q(r.right() - 150, r.y(), 150, r.height()), f"{98 - i * 3} %", 22, GOOD, True,
                           _right())

        self.plan("Or paste a playlist link from Spotify, Apple Music, Deezer, YouTube or SoundCloud, and more.", p5,
                  "Or paste a playlist", [("paste", "click"), ("Spotify", "pop"), ("Apple", "pop"), ("Deezer", "pop"),
                                          ("YouTube", "pop"), ("SoundCloud", "pop")])

        # 5 b — recherche haute qualité
        hq = [("Low Sun", "Mira Vale", "FLAC", "Internet Archive", "FLAC"), ("Open Window", "Mira Vale", "WAV",
              "Internet Archive", "WAV"), ("Weightless", "Mira Vale", "MP3 320", "Audius", "MP3"),
              ("Glasshouse", "Mira Vale & Teo Marlow", "FLAC", "Internet Archive", "FLAC")]

        def p5b(p: Any, t: float, W: Words) -> None:
            C = k.app(p, Q(30, 30, 1380, 1020), 1, "Search")
            y = k.page_title(p, C, 1, "Search", ("Search", "High quality", "Link or playlist"), 1)
            k.field(p, Q(C.x(), y, C.width(), 64), 1, "mira vale", "", False)
            cols = k.header(p, Q(C.x(), y + 86, C.width(), 44), 1,
                            [("Title", .34), ("Artist", .28), ("Quality", .16), ("Source", .22)])
            for i, (title, artist, q, src, word) in enumerate(hq):
                a = ease((t - W.at("further") - i * 0.12) / 0.3)
                if a <= 0:
                    continue
                p.setOpacity(a)
                r = Q(C.x(), y + 140 + i * 66, C.width(), 60)
                for (x, w), v in zip(cols, (title, artist, "", src)):
                    k.text(p, Q(x, r.y(), w, r.height()), v, 23, TEXT, (x, w) == cols[0])
                on = t > W.at(word) - 0.05
                x, w = cols[2]
                chip = Q(x, r.y() + 10, k.width(q, 22, True) + 30, 40)
                k.box(p, chip, GOOD if on else ELEV, 20, border=GOOD, bw=2)
                k.text(p, chip, q, 22, INK if on else GOOD, True, _center())
                p.setOpacity(1)

        self.plan("The High quality search goes further: MP3 320, WAV and FLAC files, from free sources.", p5b,
                  "High quality", [("MP3", "pop"), ("WAV", "pop"), ("FLAC", "pop")])

        # 6 — analyse
        def p6(p: Any, t: float, W: Words) -> None:
            C = k.app(p, Q(30, 30, 1380, 1020), 1, "Library")
            k.text(p, Q(C.x(), C.y(), C.width(), 50), "Saturday", 36, TEXT, True)
            cols = k.header(p, Q(C.x(), C.y() + 60, C.width(), 44), 1,
                            [("Title", .36), ("Artist", .30), ("BPM", .12), ("Key", .12), ("Time", .10)])
            scan = (t - W.at("analyses")) / 0.9
            for i, (title, artist, bpm, key, tm) in enumerate(TRACKS):
                r = Q(C.x(), C.y() + 110 + i * 58, C.width(), 54)
                if 0 < scan < 1.2 and abs(scan * 4 - i) < 0.7:
                    k.box(p, r, acc, 8, alpha=45)
                for j, v in ((0, title), (1, artist), (4, tm)):
                    x, w = cols[j]
                    k.text(p, Q(x, r.y(), w, r.height()), v, 22, TEXT, j == 0)
                a = ease((t - W.at("BPM") - i * 0.08) / 0.25)
                if a > 0:
                    p.setOpacity(a)
                    x, w = cols[2]
                    k.text(p, Q(x, r.y(), w, r.height()), bpm, 24, TEXT, True)
                    p.setOpacity(1)
                b = ease((t - W.at("key") - i * 0.08) / 0.25)
                if b > 0:
                    p.setOpacity(b)
                    x, w = cols[3]
                    k.chip(p, Q(x, r.y() + 12, 64, 30), key, 1)
                    p.setOpacity(1)
            wr = Q(C.x(), C.y() + 470, C.width(), 260)
            if t > W.at("beat") - 0.1:
                k.wave(p, wr, 1, ease((t - W.at("waveforms")) / 0.7), grid=ease((t - W.at("beat")) / 0.3),
                       cues=max(0.0, (t - W.at("cues")) / 0.7), head=(t - W.at("cues")) * 0.08 if t > W.at("cues") else -1)
                k.text(p, Q(wr.x(), wr.bottom() + 12, wr.width(), 36), "Low Sun  ·  118 BPM  ·  8A", 22, DIM, True)

        self.plan("DJSync analyses each track like Rekordbox: BPM, key, beat grid, waveforms and cues.", p6,
                  "Analysed like in Rekordbox", [("BPM", "pop"), ("key", "pop"), ("beat", "pop"), ("cues", "ding")])

        # 7 — la bibliothèque : playlists, ordre, infos
        def library(p: Any, C: Any, t: float, order: float) -> Any:
            tree = Q(C.x(), C.y(), 270, C.height())
            k.box(p, tree, SURFACE, 12, border=BORDER, bw=2)
            for i, name in enumerate(("All tracks", "Warm-up", "Peak time", "Saturday", "Closing")):
                on = name == "Saturday"
                rr = Q(tree.x() + 10, tree.y() + 14 + i * 50, tree.width() - 20, 42)
                if on:
                    k.box(p, rr, acc, 8, alpha=55)
                k.text(p, rr.adjusted(14, 0, 0, 0), name, 22, TEXT if on else DIM, on)
            T = Q(tree.right() + 20, C.y(), C.right() - tree.right() - 20, C.height())
            cols = k.header(p, Q(T.x(), T.y(), T.width(), 44), 1, [("#", .06), ("Title", .38), ("Artist", .30),
                                                                     ("BPM", .12), ("Key", .14)])
            rows = list(TRACKS)
            pos = [0, 1, 2, 3]
            if order > 0:                                  # « Weightless » monte en 2e position
                e = ease(order)
                pos = [0, 1 + e, 2 + e, 3 - 2 * e]
            for i, (title, artist, bpm, key, _tm) in enumerate(rows):
                r = Q(T.x(), T.y() + 52 + pos[i] * 56, T.width(), 52)
                if i == 3 and 0 < order < 1.4:
                    k.box(p, r, acc, 8, alpha=55)
                k.text(p, Q(cols[0][0], r.y(), cols[0][1], r.height()), str(int(round(pos[i])) + 1), 20, DIM)
                for j, v in ((1, title), (2, artist), (3, bpm)):
                    x, w = cols[j]
                    k.text(p, Q(x, r.y(), w, r.height()), v, 22, TEXT, j == 1)
                k.chip(p, Q(cols[4][0], r.y() + 11, 64, 30), key, 1)
            return T

        def p7(p: Any, t: float, W: Words) -> None:
            C = k.app(p, Q(30, 30, 1380, 1020), 1, "Library")
            T = library(p, C, t, (t - W.at("order")) / 0.6 if t > W.at("order") else 0)
            if t > W.at("playlists") - 0.1 and t < W.at("order"):
                k.box(p, Q(C.x() - 6, C.y() - 6, 282, 270), acc, 14, alpha=0, border=acc, bw=4)
            if t > W.at("every") - 0.2:                     # panneau Info : toutes les infos, modifiables
                a = ease((t - W.at("every") + 0.2) / 0.4)
                G = Q(T.right() - 470 * a, T.y() + 300, 470, 420)
                k.box(p, G, ELEV, 16, border=acc, bw=3)
                k.text(p, Q(G.x() + 24, G.y() + 12, 400, 48), "Info  ·  Weightless", 26, TEXT, True)
                for j, (lab, val) in enumerate((("Title", "Weightless"), ("Artist", "Mira Vale"),
                                                 ("Genre", "Deep House"), ("Year", "2024"), ("Rating", "★★★★"))):
                    rr = Q(G.x() + 24, G.y() + 74 + j * 66, G.width() - 48, 54)
                    edit = j == 2 and t > W.at("editable") - 0.1
                    k.box(p, rr, SURFACE, 10, border=acc if edit else BORDER, bw=2)
                    k.text(p, Q(rr.x() + 16, rr.y(), 110, rr.height()), lab, 20, DIM, True)
                    k.text(p, Q(rr.x() + 130, rr.y(), rr.width() - 146, rr.height()), val, 22, TEXT, True)

        self.plan("Your library is right there in DJSync: your playlists, the order of your tracks, and every "
                  "tag, editable.", p7, "Your library", [("playlists", "pop"), ("order", "whoosh"),
                                                         ("every", "pop"), ("editable", "click")])

        # 7 b — une grille décalée, corrigée en quelques clics
        def p7b(p: Any, t: float, W: Words) -> None:
            C = k.app(p, Q(30, 30, 1380, 1020), 1, "Library")
            G = Q(C.x(), C.y(), C.width(), C.height())
            k.box(p, G, ELEV, 16, border=BORDER, bw=2)
            k.text(p, Q(G.x() + 24, G.y() + 12, 700, 48), "Grid & cues  ·  Low Sun", 28, TEXT, True)
            wr = Q(G.x() + 24, G.y() + 110, G.width() - 48, 300)
            k.wave(p, wr, 1, 1.0, grid=0.0, seed=3)
            fix = ease((t - W.at("few") + 0.1) / 0.6)
            off = (1 - fix) * 46                            # grille décalée, puis sur les temps
            from PySide6.QtGui import QColor, QPen
            bw = wr.width() / 150
            for i in range(3, 150, 6):
                x = wr.x() + i * bw + off
                if x > wr.right():
                    continue
                strong = (i // 6) % 4 == 0
                p.setPen(QPen(QColor(ERR if fix < 1 else GOOD), 4 if strong else 2))
                p.drawLine(P(x, wr.y() + 4), P(x, wr.bottom() - 4))
            lab = "Grid off the beat" if fix < 1 else "Grid on the beat"
            k.text(p, Q(wr.x(), wr.bottom() + 20, 600, 50), lab, 30, ERR if fix < 1 else GOOD, True)
            for j, s_ in enumerate(("‹", "½", "›")):
                rr = Q(G.x() + 24 + j * 90, wr.bottom() + 100, 76, 60)
                hot = j == 0 and W.at("few") - 0.2 < t < W.at("few") + 0.6
                k.box(p, rr, acc if hot else SURFACE, 10, border=acc, bw=2)
                k.text(p, rr, s_, 30, INK if hot else TEXT, True, _center())
            if t > W.at("few") - 0.6:
                e = ease((t - W.at("few") + 0.6) / 0.4)
                k.pointer(p, G.x() + 62 + (1 - e) * 300, wr.bottom() + 130 + (1 - e) * 100, 1, t - W.at("few") + 0.1)

        self.plan("And if a beat grid is off, you fix it in a few clicks.", p7b, "Fix a beat grid",
                  [("off", "pop"), ("few", "click")])

        # 8 — écrit sur la clé, éjecter
        def p8(p: Any, t: float, W: Words) -> None:
            C = k.app(p, Q(20, 120, 760, 840), 0.62, "Library")
            k.text(p, Q(C.x(), C.y(), C.width(), 40), "Saturday", 26, TEXT, True)
            folder = Q(1000, 420, 380, 220)
            fly = W.at("written")
            for i in range(6):
                f = ease((t - fly - i * 0.16) / 0.6)
                src = Q(C.x(), C.y() + 56 + i * 52, C.width(), 44)
                if f >= 1:
                    continue
                r = Q(src.x() + (folder.x() + 40 - src.x()) * f, src.y() + (folder.y() + 90 - src.y()) * f,
                      src.width() * (1 - 0.8 * f), src.height() * (1 - 0.5 * f))
                k.box(p, r, ELEV, 8, border=dw.CAMELOT[(i * 5) % 12], bw=2)
                if f < 0.4:
                    k.text(p, r.adjusted(12, 0, 0, 0), PLAYLIST[i][0], 18, TEXT, True)
            k.usb(p, 1010, 250, 1.1, "DEMO")
            k.box(p, Q(folder.x(), folder.y() + 18, folder.width(), folder.height() - 18), "#E9C46A", 18)
            k.box(p, Q(folder.x(), folder.y(), 150, 40), "#E9C46A", 10)
            k.text(p, Q(folder.x(), folder.y() + 40, folder.width(), 70), "PIONEER", 40, INK, True, _center())
            got = sum(1 for i in range(6) if t - fly - i * 0.16 > 0.6)
            if got:
                k.text(p, Q(folder.x(), folder.y() + 110, folder.width(), 60), f"{got * 2} tracks", 30, INK, False,
                       _center())
            if t > W.at("format") - 0.05:
                for j, name in enumerate(("New players", "Older players", "Waveforms")):
                    a = ease((t - W.at("format") - j * 0.15) / 0.3)
                    p.setOpacity(a)
                    r = Q(960, 680 + j * 62, 460, 52)
                    k.box(p, r, SURFACE, 26, border=GOOD, bw=2)
                    k.check(p, r.x() + 30, r.center().y(), 15)
                    k.text(p, r.adjusted(58, 0, 0, 0), name, 24, TEXT, True)
                    p.setOpacity(1)

        self.plan("Everything is written to the USB drive, in the format the decks read.", p8, "On your drive",
                  [("written", "whoosh"), ("format", "pop")])

        # 8 b — éjecter depuis DJSync
        def p8b(p: Any, t: float, W: Words) -> None:
            k.usb(p, 420, 300, 1.6, "DEMO")
            ej = W.at("eject")
            b = Q(470, 560, 500, 100)
            done = t > W.at("saved") - 0.1
            k.box(p, b, GOOD if done else acc, 24)
            k.text(p, b, "✓  Saved" if done else "⏏  Eject", 40, "#FFFFFF" if done else INK, True, _center())
            if t > W.at("safe") - 0.1:
                r = Q(370, 720, 700, 90)
                k.box(p, r, SURFACE, 45, border=GOOD, bw=3)
                k.text(p, r, "Safe to unplug", 40, GOOD, True, _center())
            e = ease((t - ej + 0.6) / 0.5)
            k.pointer(p, b.center().x() + (1 - e) * 300, b.center().y() + (1 - e) * 220, 1, t - ej)

        self.plan("When you're done, eject it from DJSync: everything is saved, and it's safe to unplug.", p8b,
                  "Eject safely", [("eject", "click"), ("saved", "pop"), ("safe", "ding")])

        # 9 — la clé dans la platine
        def p9(p: Any, t: float, W: Words) -> None:
            R = Q(640, 20, 560, 788)
            kk = R.width() / 640
            port_x = R.x()
            port_cy = R.y() + 91 * kk
            ins = ease((t - W.at("Plug")) / 0.7)
            tip = 300 + (port_x + 50 - 300) * ins
            on = t > W.at("Plug") + 0.8

            def screen(pp: Any, r: Any) -> None:
                if not on:
                    return
                if t < W.at("playlists") - 0.1:
                    k.text(pp, r, "USB  ·  DEMO", 34 * kk, acc, True, _center())
                    return
                for i, name in enumerate(("Warm-up", "Peak time", "Saturday", "Closing")):
                    rr = Q(r.x() + 6, r.y() + 4 + i * r.height() / 4, r.width() - 12, r.height() / 4 - 4)
                    if name == "Saturday":
                        k.box(pp, rr, acc, 6)
                    k.text(pp, rr.adjusted(10, 0, 0, 0), name, 26 * kk, INK if name == "Saturday" else TEXT, True)

            k.deck(p, R, 1, screen, spin=max(0.0, t - W.at("playlists")) * 2.5, port_glow=1.0 if on else 0.0)
            k.usb(p, tip, port_cy, 0.8, "DEMO", clip_x=port_x + 2, right=True)

        self.plan("Plug it into the decks. Your playlists are there.", p9, "On the decks",
                  [(0.5, "click"), ("playlists", "ding")])

        # 10 — l'ordinateur aussi, mêmes playlists
        def p10(p: Any, t: float, W: Words) -> None:
            names = ("Warm-up", "Peak time", "Saturday", "Records")
            sync = (t - W.at("keeps")) / 1.2
            for side in (0, 1):
                a = 1.0 if side == 0 else ease((t - W.at("computer's") + 0.2) / 0.4)
                if a <= 0:
                    continue
                p.setOpacity(a)
                r = Q(70 + side * 790, 130, 510, 700)
                k.box(p, r, SURFACE, 22, border=BORDER, bw=3)
                if side == 0:
                    k.usb(p, r.x() + 40, r.y() + 80, 0.6, "")
                    k.text(p, Q(r.x() + 230, r.y() + 40, 270, 80), "USB drive", 32, TEXT, True)
                else:
                    k.laptop(p, Q(r.x() + 30, r.y() + 34, 150, 100), 0.5)
                    k.text(p, Q(r.x() + 200, r.y() + 40, 300, 80), "This computer", 32, TEXT, True)
                for i, n in enumerate(names):
                    have = side == 0 and i != 3 or side == 1 and i != 2 or sync > (0.3 + i * 0.12)
                    rr = Q(r.x() + 30, r.y() + 190 + i * 110, r.width() - 60, 90)
                    k.box(p, rr, ELEV if have else BG, 14, border=BORDER if have else FAINT, bw=2)
                    k.text(p, rr.adjusted(26, 0, 0, 0), n, 30, TEXT if have else FAINT, have)
                    if have and sync > 1.1:
                        k.check(p, rr.right() - 40, rr.center().y(), 18)
                p.setOpacity(1)
            if sync > 0:
                for d in (0, 1):
                    y = 440 + d * 120
                    a0, b0 = (P(600, y), P(840, y)) if d == 0 else (P(840, y), P(600, y))
                    k.arrow(p, a0, b0, acc, 8, 22)
                    for j in range(3):
                        f = (sync * 1.4 + j / 3) % 1.0
                        x = a0.x() + (b0.x() - a0.x()) * f
                        k.box(p, Q(x - 14, y - 40, 28, 22), dw.CAMELOT[(j * 4 + d) % 12], 6)

        self.plan("It works with your computer's Rekordbox too, and keeps the same playlists on both.", p10,
                  "Your computer too", [("computer's", "pop"), ("keeps", "whoosh"), ("both", "ding")])

        # 11 — mode live
        def p11(p: Any, t: float, W: Words) -> None:
            a = ease((t - W.at("request") + 0.3) / 0.5)
            ph = Q(1110 + (1 - a) * 400, 120, 280, 520)
            scr = k.phone(p, ph, 1)
            bub = Q(scr.x() + 4, scr.y() + 40, scr.width() - 8, 190)
            k.box(p, bub, acc, 22)
            k.text(p, bub.adjusted(16, 8, -16, -8), "Can you play\nMoonwalk Disco?", 28, INK, True,
                   _center() | _wrap())
            lv = W.at("Live")
            if t > lv - 0.15:
                L = Q(60, 90, 640, 540)
                k.box(p, L, BG, 18, border=acc, bw=3)
                k.text(p, Q(L.x() + 26, L.y() + 16, 400, 54), "Live mode", 32, TEXT, True)
                q = "moonwalk disco"
                n = int(min(len(q), max(0, (t - lv) * 22)))
                k.field(p, Q(L.x() + 26, L.y() + 86, L.width() - 52, 60), 1, q[:n], "", n < len(q))
                for j, name in enumerate(("Downloaded", "Analysed", "Grid & cues", "Ready")):
                    done = t > lv + 0.8 + j * 0.45
                    rr = Q(L.x() + 26, L.y() + 176 + j * 84, L.width() - 52, 70)
                    k.box(p, rr, SURFACE, 12)
                    if done:
                        k.check(p, rr.x() + 36, rr.center().y(), 18)
                    else:
                        k.box(p, Q(rr.x() + 18, rr.center().y() - 18, 36, 36), BORDER, 18)
                    k.text(p, rr.adjusted(76, 0, 0, 0), name, 26, TEXT if done else DIM, done)
                frac = min(1.0, (t - lv) / max(0.5, W.at("minute") - lv)) * 0.7
                secs = int(60 * frac)
                k.timer(p, P(890, 360), 120, frac, f"0:{secs:02d}", 1)
                if t > W.at("under") - 0.1:
                    k.text(p, Q(740, 500, 300, 60), "< 1 min", 34, GOOD, True, _center())
            if t > W.at("ready") - 0.1:
                b = ease((t - W.at("ready") + 0.1) / 0.4)
                p.setOpacity(b)
                R = Q(240, 690 + (1 - b) * 40, 960, 330)
                k.box(p, R, "#1B1D22", 14, border="#3A3E48", bw=2)
                k.box(p, Q(R.x(), R.y(), R.width(), 50), "#262932", 14)
                k.text(p, Q(R.x() + 20, R.y(), 600, 50), "Rekordbox", 24, TEXT, True)
                k.text(p, Q(R.x() + 24, R.y() + 70, 330, 40), "▾ rekordbox xml", 22, DIM)
                k.box(p, Q(R.x() + 40, R.y() + 116, 300, 44), acc, 8, alpha=80)
                k.text(p, Q(R.x() + 56, R.y() + 116, 300, 44), "DJSync Live", 22, TEXT, True)
                row = Q(R.x() + 380, R.y() + 116, R.width() - 400, 50)
                k.box(p, row, ELEV, 8, border=GOOD, bw=2)
                k.text(p, row.adjusted(16, 0, 0, 0), "Moonwalk Disco  ·  Disco Pilots", 22, TEXT, True)
                k.chip(p, Q(row.right() - 90, row.y() + 10, 70, 30), "8A", 1)
                p.setOpacity(1)

        self.plan("A request in the middle of your set? Live mode gets it ready in under a minute.", p11, "Live mode",
                  [("request", "pop"), ("Live", "click"), ("ready", "ding")])

        # 12 — doublons, fichiers introuvables, tags
        def p12(p: Any, t: float, W: Words) -> None:
            titles = (("duplicates", "Duplicates"), ("missing", "Missing files"), ("cleans", "Messy tags"))
            for i, (word, name) in enumerate(titles):
                a = ease((t - W.at(word) + 0.25) / 0.3)
                if a <= 0:
                    continue
                p.setOpacity(a)
                r = Q(30 + i * 470, 100, 440, 800)
                k.box(p, r, SURFACE, 22, border=BORDER, bw=3)
                k.text(p, Q(r.x(), r.y() + 20, r.width(), 60), name, 34, TEXT, True, _center())
                f = ease((t - W.at(word) - 0.3) / 0.6)
                if i == 0:
                    a1 = Q(r.x() + 24, r.y() + 140, r.width() - 48, 90)
                    a2 = Q(r.x() + 24, r.y() + 260 - 120 * f, r.width() - 48, 90)
                    for rr, lab in ((a2, "Low Sun (1)"), (a1, "Low Sun")):
                        k.box(p, rr, ELEV, 14, border=WARN if f < 1 else GOOD, bw=2)
                        k.text(p, rr.adjusted(20, 0, 0, 0), lab, 26, TEXT, True)
                    if f >= 1:
                        k.check(p, r.center().x(), r.y() + 400, 40)
                        k.text(p, Q(r.x(), r.y() + 460, r.width(), 90), "Merged,\ncues kept", 28, GOOD, True,
                               _center() | _wrap())
                elif i == 1:
                    rr = Q(r.x() + 24, r.y() + 140, r.width() - 48, 110)
                    found = f >= 1
                    k.box(p, rr, ELEV, 14, border=GOOD if found else ERR, bw=2)
                    k.text(p, rr.adjusted(20, 8, 0, -50), "Night Engine", 26, TEXT, True)
                    k.text(p, rr.adjusted(20, 54, 0, 0), "Found again" if found else "File not found", 22,
                           GOOD if found else ERR, True)
                    c = P(r.center().x() + 60 * math.sin(f * 6), r.y() + 420)
                    from PySide6.QtGui import QColor, QPen
                    p.setPen(QPen(QColor(GOOD if found else TEXT), 10))
                    p.setBrush(_nobrush())
                    p.drawEllipse(c, 60, 60)
                    p.drawLine(P(c.x() + 42, c.y() + 42), P(c.x() + 90, c.y() + 90))
                else:
                    messy = "Nova Kale - Northern Glow (Official Video) [a1B2c3D4]"
                    rr = Q(r.x() + 24, r.y() + 130, r.width() - 48, 170)
                    p.setOpacity(a * (1 - f))
                    k.box(p, rr, ELEV, 14, border=WARN, bw=2)
                    k.text(p, rr.adjusted(18, 10, -18, -10), messy, 24, TEXT, False, _wrap() | _vcenter())
                    p.setOpacity(a * f)
                    for j, (lab, val) in enumerate((("Title", "Northern Glow"), ("Artist", "Nova Kale"),
                                                     ("Year", "2025"), ("Genre", "Melodic House"))):
                        r2 = Q(r.x() + 24, r.y() + 130 + j * 80, r.width() - 48, 66)
                        k.box(p, r2, ELEV, 12, border=GOOD, bw=2)
                        k.text(p, r2.adjusted(18, 0, 0, 0), lab, 20, DIM, True)
                        k.text(p, r2.adjusted(130, 0, 0, 0), val, 24, TEXT, True)
                p.setOpacity(1)

        self.plan("DJSync also finds duplicates and missing files, and cleans up messy tags.", p12, "Clean-up",
                  [("duplicates", "pop"), ("missing", "pop"), ("cleans", "pop")])

        # 13 — sauvegardes
        def p13(p: Any, t: float, W: Words) -> None:
            k.usb(p, 590, 200, 1.0, "DEMO", shield=ease((t - W.at("backs")) / 0.35))
            stops = ("Original", "Monthly", "Weekly", "Yesterday", "Today")
            p.setPen(_pen(BORDER, 8))
            a0 = ease((t - W.at("backs") - 0.2) / 0.6)
            p.drawLine(P(180, 560), P(180 + 1080 * a0, 560))
            for i, name in enumerate(stops):
                a = ease((t - W.at("backs") - 0.25 - i * 0.15) / 0.25)
                if a <= 0:
                    continue
                x = 180 + i * 270
                p.setOpacity(a)
                p.setPen(_nopen())
                from PySide6.QtGui import QColor
                p.setBrush(QColor(GOOD if i == 0 else self.s.accent))
                p.drawEllipse(P(x, 560), 22, 22)
                k.text(p, Q(x - 130, 600, 260, 50), name, 28, TEXT, True, _center())
                if i == 0:
                    k.text(p, Q(x - 130, 646, 260, 40), "kept forever", 22, GOOD, False, _center())
                p.setOpacity(1)
            rs = W.at("restore")
            if t > rs - 0.6:
                b = Q(720 - 200, 760, 400, 90)
                done = t > rs + 0.35
                k.box(p, b, GOOD if done else self.s.accent, 22)
                k.text(p, b, "✓  Restored" if done else "Restore", 34, "#FFFFFF" if done else INK, True, _center())
                e = ease((t - rs + 0.6) / 0.45)
                k.pointer(p, b.center().x() + (1 - e) * 260, b.center().y() + (1 - e) * 120, 1, t - rs)
                p.setPen(_pen(self.s.accent, 4))
                p.drawLine(P(990, 590), P(800, 760))

        self.plan("And DJSync backs up your library, with one-click restore.", p13, "Backups",
                  [("backs", "pop"), ("restore", "ding")])

        # 14 — mot de la fin (gardé à l'écran), puis le logo et le carton dessous
        def p14(p: Any, t: float, W: Words) -> None:
            for i, (text, at) in enumerate((("Less time preparing,", W.at("Less")),
                                            ("more time playing.", W.at("more")))):
                b = ease((t - at) / 0.35)
                p.setOpacity(b)
                k.text(p, Q(0, 60 + i * 130 + (1 - b) * 20, 1440, 130), text, 92, TEXT if i == 0 else acc, True,
                       _center())
            p.setOpacity(1)
            dj = W.at("DJSync")
            a = ease((t - dj + 0.1) / 0.4)
            if a <= 0:
                return
            p.setOpacity(a)
            k.logo(p, 720, 450, 170 * (1 + 0.03 * math.sin(t * 6)))
            p.setOpacity(1)
            rows = [("DJSync", 90, TEXT, dj), ("Free · Open source · No account", 46, acc, W.at("free")),
                    ("Windows · macOS · Linux", 40, DIM, W.at("open")),
                    ("github.com/Pikkol0/djsync", 40, TEXT, W.at("source"))]
            y = 560
            for text, px, col, at in rows:
                b = ease((t - at) / 0.35)
                p.setOpacity(b)
                k.text(p, Q(0, y + (1 - b) * 20, 1440, px * 1.5), text, px, col, True, _center())
                y += px * 1.5 + 16
            p.setOpacity(1)

        self.plan("Less time preparing, more time playing. DJSync: free and open source.", p14, "",
                  [("Less", "pop"), ("DJSync", "ding")], tail=3.0)

    # ------------------------------------------------------------------ icônes du parcours habituel
    def _step_icon(self, p: Any, i: int, r: Any, t: float) -> None:
        k = self.k
        c = r.center()
        from PySide6.QtGui import QColor
        if i == 0:                                         # loupe sur un lien
            k.box(p, Q(r.x(), r.y() + 30, r.width(), 46), ELEV, 23, border=BORDER, bw=2)
            k.text(p, Q(r.x() + 12, r.y() + 30, r.width(), 46), "https://…", 18, DIM)
            p.setPen(_pen(TEXT, 8))
            p.setBrush(_nobrush())
            p.drawEllipse(P(c.x() + 22, c.y() + 18), 26, 26)
            p.drawLine(P(c.x() + 40, c.y() + 36), P(c.x() + 58, c.y() + 56))
        elif i == 1:                                       # un par un
            n = 1 + int(max(0.0, t) * 2.2) % 30
            k.arrow(p, P(c.x(), r.y() + 6), P(c.x(), r.y() + 76), TEXT, 9, 24)
            k.text(p, Q(r.x() - 20, r.y() + 84, r.width() + 40, 40), f"{n} / 30", 26, WARN, True, _center())
        elif i == 2:                                       # dossier
            k.box(p, Q(r.x() + 4, r.y() + 30, r.width() - 8, 80), "#E9C46A", 10)
            k.box(p, Q(r.x() + 4, r.y() + 20, 50, 20), "#E9C46A", 5)
        elif i == 3:                                       # importer
            k.box(p, Q(r.x() - 10, r.y() + 10, r.width() + 20, 100), "#1B1D22", 8, border="#3A3E48", bw=2)
            k.text(p, Q(r.x() - 10, r.y() + 10, r.width() + 20, 34), "Rekordbox", 18, TEXT, True, _center())
            k.arrow(p, P(c.x(), r.y() + 50), P(c.x(), r.y() + 100), DIM, 6, 14)
        else:                                              # exporter sur la clé
            k.usb(p, r.x() - 20, c.y() + 10, 0.6, "")
        p.setPen(QColor(0, 0, 0, 0))

    # ================================================================== intro de la visite (~18 s)
    def intro(self) -> None:
        """Intro de la visite (~25 s), une idée par plan : le détour, le temps perdu, le chemin court, la clé dans
        la platine."""
        k = self.k
        acc = self.s.accent
        stops = [(130, 560, "Playlist"), (430, 330, "Find links"), (720, 760, "Download"), (1010, 330, "Rekordbox"),
                 (1310, 560, "USB drive")]

        def i1(p: Any, t: float, W: Words) -> None:
            k.text(p, Q(0, 60, 1440, 90), "The long way", 64, TEXT, True, _center())
            span = max(0.5, W.dur - 0.6)
            prog = max(0.0, t - 0.3) / span * (len(stops) - 1)
            for j in range(len(stops) - 1):
                f = max(0.0, min(1.0, prog - j))
                if f <= 0:
                    break
                (x1, y1), (x2, y2) = stops[j][:2], stops[j + 1][:2]
                p.setPen(_pen(FAINT, 8, dash=True))
                p.drawLine(P(x1, y1), P(x1 + (x2 - x1) * f, y1 + (y2 - y1) * f))
            for j, (x, y, name) in enumerate(stops):
                a = ease((prog - j + 0.6) / 0.6)
                if a <= 0:
                    continue
                p.setOpacity(a)
                r = Q(x - 120, y - 60, 240, 120)
                k.box(p, r, SURFACE, 20, border=acc if j in (0, 4) else BORDER, bw=3)
                k.text(p, r, name, 32, TEXT, True, _center())
                p.setOpacity(1)

        def i2(p: Any, t: float, W: Words) -> None:
            a = ease(t / 0.4)
            p.setOpacity(a)
            k.clock(p, P(720, 470), 190, t * 7, 1, WARN)
            k.text(p, Q(0, 720, 1440, 90), "Track after track, step after step", 48, WARN, True, _center())
            p.setOpacity(1)

        def i3(p: Any, t: float, W: Words) -> None:
            k.text(p, Q(0, 60, 1440, 90), "The short way", 64, TEXT, True, _center())
            k.box(p, Q(60, 460, 280, 120), SURFACE, 20, border=acc, bw=3)
            k.text(p, Q(60, 460, 280, 120), "Playlist", 34, TEXT, True, _center())
            a = ease((t - W.at("DJSync")) / 0.4)
            p.setOpacity(a)
            k.logo(p, 720, 520, 200)
            p.setOpacity(1)
            f = ease((t - W.at("search")) / 0.6)
            if f > 0:
                k.arrow(p, P(360, 520), P(360 + 220 * f, 520), acc, 8, 22)
                k.text(p, Q(330, 600, 300, 50), "search or link", 28, DIM, True, _center())
            b = ease((t - W.at("search") - 0.3) / 0.5)
            p.setOpacity(b)
            k.usb(p, 1100, 520, 1.0, "DEMO")
            p.setOpacity(1)

        def i4(p: Any, t: float, W: Words) -> None:
            k.text(p, Q(0, 60, 1440, 90), "On the drive, ready", 64, TEXT, True, _center())
            k.logo(p, 300, 520, 160)
            k.usb(p, 1060, 520, 1.1, "DEMO")
            g = ease((t - W.at("land")) / 0.5)
            if g > 0:
                for j in range(4):
                    ff = ((t - W.at("land")) * 0.5 + j / 4) % 1.0
                    x = 420 + (1020 - 420) * ff
                    k.box(p, Q(x - 22, 498, 44, 44), dw.CAMELOT[j * 3], 9)
            if t > W.at("analysed") - 0.1:
                for j, (txt, col) in enumerate((("118 BPM", TEXT), ("8A", dw.key_color("8A")), ("Grid ✓", GOOD))):
                    b = ease((t - W.at("analysed") - j * 0.2) / 0.3)
                    p.setOpacity(b)
                    r = Q(430 + j * 200, 720, 180, 70)
                    k.box(p, r, ELEV, 35, border=col, bw=3)
                    k.text(p, r, txt, 30, col, True, _center())
                    p.setOpacity(1)

        def i5(p: Any, t: float, W: Words) -> None:
            R = Q(640, 30, 520, 732)
            kk = R.width() / 640
            ins = ease((t - W.at("Plug")) / 0.8)
            tip = 280 + (R.x() + 46 - 280) * ins
            on = t > W.at("Plug") + 0.9

            def screen(pp: Any, r: Any) -> None:
                if on:
                    for i, name in enumerate(("Warm-up", "Peak time", "Saturday")):
                        rr = Q(r.x() + 6, r.y() + 4 + i * r.height() / 3, r.width() - 12, r.height() / 3 - 6)
                        if i == 2:
                            k.box(pp, rr, acc, 6)
                        k.text(pp, rr.adjusted(10, 0, 0, 0), name, 28 * kk, INK if i == 2 else TEXT, True)

            k.deck(p, R, 1, screen, spin=max(0.0, t - W.at("play")) * 3, port_glow=1.0 if on else 0.0)
            k.usb(p, tip, R.y() + 91 * kk, 0.75, "DEMO", clip_x=R.x() + 2, right=True)

        self.plan("Getting your tracks onto a Rekordbox USB drive usually means a long detour.", i1, "",
                  [(0.3, "pop")], lead=0.4, tail=1.0)
        self.plan("Finding each link, downloading, importing, exporting: track after track, it takes hours.", i2,
                  "", [(0.2, "click")], tail=0.8)
        self.plan("DJSync takes the short way: search a track or paste a link,", i3, "",
                  [("DJSync", "ding"), ("search", "whoosh")], tail=0.6)
        self.plan("and your tracks land on the drive, analysed and ready to play.", i4, "",
                  [("land", "whoosh"), ("analysed", "pop")], tail=0.8)
        self.plan("Plug the drive into the decks, and play. Let's see how it all works.", i5, "",
                  [(0.5, "click")], tail=0.8)


# ---------------------------------------------------------------------- petites aides Qt
def _center() -> Any:
    from PySide6.QtCore import Qt

    return Qt.AlignCenter


def _right() -> Any:
    from PySide6.QtCore import Qt

    return Qt.AlignRight | Qt.AlignVCenter


def _wrap() -> Any:
    from PySide6.QtCore import Qt

    return Qt.TextWordWrap


def _vcenter() -> Any:
    from PySide6.QtCore import Qt

    return Qt.AlignVCenter | Qt.AlignLeft


def _nopen() -> Any:
    from PySide6.QtCore import Qt

    return Qt.NoPen


def _nobrush() -> Any:
    from PySide6.QtCore import Qt

    return Qt.NoBrush


def _pen(color: str, w: float, dash: bool = False) -> Any:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QPen

    pen = QPen(QColor(color), w, Qt.DashLine if dash else Qt.SolidLine, Qt.RoundCap)
    return pen


def run_ad(s: Any) -> None:
    Film(s, PORTRAIT_STAGE, heads=True).ad()


def run_intro(s: Any) -> None:
    Film(s, ((s.W - 1440) / 2, 0, 1440, 1080), heads=False).intro()

"""Barre de lecture fixée en bas : pochette, titre/artiste, pastille Camelot + BPM, Précédent /
Lecture-Pause / Suivant, progression (mini forme d'onde ANLZ cliquable si le son est analysé,
sinon curseur), volume.
"""
from __future__ import annotations

import logging

from pathlib import Path
from typing import Any, List, Optional, Tuple

from PySide6.QtCore import QPointF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QSlider, QWidget

from ..audio.covers import placeholder
from ..audio.player import LOADING, PAUSED, PLAYING, STOPPED, NowPlaying
from ..i18n import num, t
from ..models import format_duration
from . import theme
from .covers import CoverLoader, CoverRef, file_cover, url_cover
from .icons import qicon, to_qpixmap
from .widgets import CamelotPill, hbox, icon_button, label, popup_menu, vbox

log = logging.getLogger(__name__)

COVER_PX = 64                  # 1.4.4 (C215) : 52 → 64 (pochette plus grande)
COVER_TINT = 0.30              # 1.5.0-rc.5 (C320) : part de la couleur de la pochette dans le verre du lecteur


def dominant_color(img: Any) -> Optional[str]:
    """1.5.0-rc.5 (C320) : couleur dominante d'une pochette (image PIL) : moyenne des pixels assez colorés d'une
    réduction à 24 × 24 (les gris et les noirs ne comptent que s'il n'y a rien d'autre) ; None sans image."""
    try:
        small = img.convert("RGB").resize((24, 24))
        px = list(small.getdata())
    except Exception:  # noqa: BLE001 - pas d'image lisible : pas de teinte
        return None
    if not px:
        return None

    def sat(c: Tuple[int, int, int]) -> int:
        return max(c) - min(c)

    vivid = [c for c in px if sat(c) > 40 and max(c) > 50]
    use = vivid if len(vivid) >= len(px) // 10 else px
    n = len(use)
    r, g, b = (sum(c[i] for c in use) // n for i in range(3))
    return f"#{r:02X}{g:02X}{b:02X}"
WAVE_H = 28


SCROLL_H = 46


# 1.5.0-rc.7 (C332) : lecteur moins haut en Liquid (pochette, formes d'onde, marges) ; ailleurs, rien ne change
def cover_px() -> int:
    return 46 if theme.is_ios() else COVER_PX


def wave_h() -> int:
    return 20 if theme.is_ios() else WAVE_H


def scroll_h() -> int:
    return 34 if theme.is_ios() else SCROLL_H


SCROLL_SECONDS = 8.0          # largeur de la forme d'onde défilante (± 4 s autour de la tête de lecture)


def play_error_text(raw: str, meta: Any = None) -> str:
    """1.3.2-rc.2 (B41) : « Cannot play: ('failed to init decoder', -1) » -> message clair, la cause brute
    entre parenthèses (utile dans un rapport). Le fichier existe (sinon : message « introuvable », B20)
    mais ne peut pas être décodé : abîmé, incomplet ou format non lu."""
    name = ""
    try:
        name = Path(getattr(meta, "path", "") or "").name
    except Exception:  # noqa: BLE001
        log.debug("Handled error in play_error_text", exc_info=True)  # 1.4.3 (A3-4)
        name = ""
    detail = raw.removeprefix("Cannot play: ").strip()
    return t("player.unreadable", name=name or "?") + (f"  ({detail})" if detail else "")


class ScrollingWave(QWidget):
    """1.2.3 (retour testeur) : forme d'onde détaillée qui défile sous une tête de lecture FIXE au centre,
    comme dans Rekordbox, avec les temps et les débuts de mesure. Sons analysés seulement."""

    RATE = 150                # colonnes ANLZ par seconde

    def __init__(self, position: Any) -> None:
        super().__init__()
        self._detail: List[Tuple[float, str]] = []
        self._beats: List[Tuple[int, int, int]] = []
        self._position = position            # () -> secondes (lecteur)
        self._pos = 0.0
        self.setFixedHeight(theme.px(scroll_h()))
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._advance)
        from .cursor import FrameMeter, Monotonic

        self._mono = Monotonic()                 # 1.3.2 (C52) : jamais en arrière pendant la lecture
        self._meter = FrameMeter("player")
        self._cache: Any = None                  # (clé, première colonne, image) : forme d'onde en mémoire

    @property
    def has_data(self) -> bool:
        return bool(self._detail)

    def set_data(self, detail: List[Tuple[float, str]], beats: List[Tuple[int, int, int]]) -> None:
        self._detail, self._beats = detail, beats
        self._cache = None
        self._mono.reset()
        self.update()

    def set_running(self, running: bool) -> None:
        if running and self.isVisible() and self._detail:
            if not self._timer.isActive():
                self._timer.start(16)                      # 1.3.2 (C52) : ~60 images/s pendant la lecture
        else:
            self._timer.stop()
            self._meter.stop()
            self._mono.reset()
            self._advance()

    def _advance(self) -> None:
        try:
            pos = float(self._position())
        except Exception:  # noqa: BLE001
            log.debug("Handled error in _advance", exc_info=True)  # 1.4.3 (A3-4)
            return
        running = self._timer.isActive()
        self._pos = self._mono(pos * 1000.0) / 1000.0 if running else pos
        self.update()

    def _band_image(self, w: int, h: int) -> Any:
        """1.3.2 (C52) : forme d'onde et repères des temps dessinés UNE fois dans une image trois fois plus
        large que la vue, puis recopiée décalée à chaque image (avant : tout redessiné 30 fois par seconde,
        saccades sur Mac). Refaite à la taille, au changement de son, ou quand la vue sort de l'image."""
        from PySide6.QtGui import QPixmap

        dpr = self.devicePixelRatioF()
        span = SCROLL_SECONDS * self.RATE                    # colonnes visibles
        start = self._pos * self.RATE - span / 2
        key = (w, h, id(self._detail), id(self._beats), dpr)
        c = self._cache
        if c is not None and c[0] == key and c[1] <= start and start + span <= c[1] + 3 * span:
            return c
        first = start - span
        pm = QPixmap(int(3 * w * dpr), int(h * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(QColor(theme.mix(theme.SURFACE, "#000000", 0.35)))
        q = QPainter(pm)
        per_px = span / w
        mid = h / 2
        n = len(self._detail)
        for x in range(3 * w):
            a = int(first + x * per_px)
            b = int(first + (x + 1) * per_px)
            if b <= 0 or a >= n:
                continue
            a, b = max(0, a), min(n, max(a + 1, b))
            v, color = max(self._detail[a:b], key=lambda d: d[0])
            half = max(1.0, v * (h / 2 - 2))
            q.fillRect(x, int(mid - half), 1, max(1, int(2 * half)), QColor(color))
        t0 = first / self.RATE
        for n_beat, _tempo, ms in self._beats:
            tx = (ms / 1000.0 - t0) / SCROLL_SECONDS * w
            if 0 <= tx < 3 * w:
                bar = n_beat == 1
                col = QColor("#FF4D4D" if bar else theme.mix(theme.TEXT, theme.SURFACE, 0.5))
                q.fillRect(int(tx), 0, 1, theme.px(7 if bar else 4), col)
                q.fillRect(int(tx), h - theme.px(7 if bar else 4), 1, theme.px(7 if bar else 4), col)
        q.end()
        self._cache = (key, first, pm)
        return self._cache

    def paintEvent(self, _e: Any) -> None:          # noqa: N802
        import time

        w, h = self.width(), self.height()
        if w < 8:
            return
        t0 = time.perf_counter()
        p = QPainter(self)
        p.fillRect(0, 0, w, h, QColor(theme.mix(theme.SURFACE, "#000000", 0.35)))
        if self._detail:
            _key, first, pm = self._band_image(w, h)
            start = self._pos * self.RATE - SCROLL_SECONDS * self.RATE / 2
            p.drawPixmap(QPointF((first - start) * w / (SCROLL_SECONDS * self.RATE), 0), pm)
        from .cursor import draw_cursor

        draw_cursor(p, w / 2, 0, h)                          # 1.3.2 (C52)
        p.end()
        if self._timer.isActive():
            self._meter.frame((time.perf_counter() - t0) * 1000.0)


class WaveformBar(QWidget):
    """Mini forme d'onde (aperçu ANLZ) : partie lue en couleur d'accent ; clic/glisser = position."""

    def __init__(self, on_seek: Any) -> None:
        super().__init__()
        self._data: List[Tuple[float, str]] = []
        self._ratio = 0.0
        self._on_seek = on_seek
        self.setFixedHeight(theme.px(wave_h()))
        self.setCursor(Qt.PointingHandCursor)

    def set_data(self, data: List[Tuple[float, str]]) -> None:
        self._data = data
        self.update()

    @property
    def has_data(self) -> bool:
        return bool(self._data)

    def set_ratio(self, ratio: float) -> None:
        if abs(ratio - self._ratio) * max(1, self.width()) >= 1:
            self._ratio = ratio
            self.update()

    def paintEvent(self, _e: Any) -> None:          # noqa: N802
        w, h = self.width(), self.height()
        if w < 4 or not self._data:
            return
        p = QPainter(self)
        n = len(self._data)
        step = max(2, theme.px(3))
        cols = max(1, w // step)
        played = self._ratio * w
        mid = h / 2
        on, off = QColor(theme.ACCENT), QColor(theme.mix(theme.SURFACE, theme.DIM, 0.55))
        for c in range(cols):
            a = c * n // cols
            b = max(a + 1, (c + 1) * n // cols)
            v = max(x[0] for x in self._data[a:b])
            x = c * step
            half = max(1.0, v * (h / 2 - 1))
            p.fillRect(int(x), int(mid - half), step - 1, max(1, int(2 * half)), on if x < played else off)
        from .cursor import draw_cursor

        draw_cursor(p, played, 0, h, glow=False)             # 1.3.2 (C52)
        p.end()

    def _seek(self, e: Any) -> None:
        self._on_seek(min(1.0, max(0.0, e.position().x() / max(1, self.width()))))

    def mousePressEvent(self, e: Any) -> None:      # noqa: N802
        self._seek(e)

    def mouseMoveEvent(self, e: Any) -> None:       # noqa: N802
        if e.buttons() & Qt.LeftButton:
            self._seek(e)


class JumpSlider(QSlider):
    """1.2.0-rc.4 (B08) : un clic n'importe où sur la barre va à ce point (un QSlider standard avance
    seulement d'un cran) ; on peut ensuite glisser sans relâcher."""

    def mousePressEvent(self, e: Any) -> None:      # noqa: N802
        if e.button() == Qt.LeftButton and self.maximum() > self.minimum():
            from PySide6.QtWidgets import QStyle, QStyleOptionSlider

            opt = QStyleOptionSlider()
            self.initStyleOption(opt)
            handle = self.style().subControlRect(QStyle.CC_Slider, opt, QStyle.SC_SliderHandle, self)
            if not handle.contains(e.position().toPoint()):
                groove = self.style().subControlRect(QStyle.CC_Slider, opt, QStyle.SC_SliderGroove, self)
                span = max(1, groove.width() - handle.width())
                x = int(e.position().x()) - groove.x() - handle.width() // 2
                self.setValue(QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), x, span))
        super().mousePressEvent(e)


class VuMeter(QWidget):
    """1.5.0-rc.5 (C322) : vu-mètre gauche / droite du style Analog : segments vert → jaune → rouge, crête maintenue
    (1 s, puis elle redescend). Niveau lu sur l'audio déjà décodé (`AudioPlayer.levels`), ≈ 30 fois par seconde
    pendant la lecture ; figé (à zéro) en mode léger et avec Animations = Aucune."""

    SEGMENTS = 14
    HOLD_S = 1.0

    def __init__(self, player: Any) -> None:
        super().__init__()
        self.player = player
        self.level = [0.0, 0.0]
        self.peak = [0.0, 0.0]
        self._peak_t = [0.0, 0.0]
        self.setFixedSize(theme.px(96), theme.px(22))
        self.setToolTip(t("player.vu"))
        self.setAccessibleName(t("player.vu"))
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self.tick)
        try:
            player.meter = True
        except AttributeError:
            pass

    def live(self) -> bool:
        from . import motion

        return motion.enabled()

    def set_running(self, running: bool) -> None:
        if running and self.live():
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
            self.level, self.peak = [0.0, 0.0], [0.0, 0.0]
            self.update()

    def tick(self, levels: Any = None) -> None:
        import time

        if not self.live():
            self.set_running(False)
            return
        try:
            lv = levels if levels is not None else self.player.levels()
        except Exception:  # noqa: BLE001 - lecteur sans niveau : vu-mètre au repos
            lv = (0.0, 0.0)
        now = time.monotonic()
        for i in (0, 1):
            v = max(0.0, min(1.0, float(lv[i])))
            self.level[i] = v if v >= self.level[i] else self.level[i] * 0.82 + v * 0.18   # monte vite, retombe doucement
            if self.level[i] >= self.peak[i] or now - self._peak_t[i] > self.HOLD_S:
                if self.level[i] >= self.peak[i]:
                    self._peak_t[i] = now
                    self.peak[i] = self.level[i]
                else:
                    self.peak[i] = max(self.level[i], self.peak[i] - 0.04)
        self.update()

    @staticmethod
    def segment_color(i: int, n: int) -> str:
        k = i / max(1, n - 1)
        return "#E5484D" if k > 0.85 else "#F2C94C" if k > 0.62 else "#4CC38A"

    def paintEvent(self, _e: Any) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#0D1110"))
        p.drawRoundedRect(0, 0, w, h, theme.px(3), theme.px(3))
        n = self.SEGMENTS
        gap = max(1, theme.px(1))
        pad = theme.px(3)
        seg_w = (w - 2 * pad - (n - 1) * gap) / n
        bar_h = (h - 2 * pad - gap) / 2
        for ch in (0, 1):
            y = pad + ch * (bar_h + gap)
            lit = int(round(self.level[ch] * n))
            pk = min(n - 1, int(round(self.peak[ch] * n)) - 1)
            for i in range(n):
                c = QColor(self.segment_color(i, n))
                if i >= lit and i != pk:
                    c.setAlpha(46)
                p.setBrush(c)
                p.drawRect(int(pad + i * (seg_w + gap)), int(y), max(1, int(seg_w)), max(1, int(bar_h)))
        p.end()


class PlayerBar(QWidget):
    def __init__(self, parent: Any, controller: Any, loader: CoverLoader) -> None:
        super().__init__(parent)
        self.ctrl, self.loader = controller, loader
        self.player = controller.player
        self._dragging = False
        self._cover_token = 0
        self._wave_token = 0

        outer = hbox(self)
        # 1.5.0-rc.3 (C299) : cadre en verre ; en LiquiDJ, la fenêtre fait flotter le lecteur sur le contenu (capsule
        # de verre, contenu flouté derrière, voir app._float_player) ; ailleurs, un bandeau ordinaire
        from .glass import glass_frame

        box = self.box = glass_frame()
        box.setProperty("role", "bar")
        outer.addWidget(box)
        pad_x = theme.px(22) if theme.is_ios() else theme.px(8)
        pad_y = theme.px(5) if theme.is_ios() else theme.px(8)                 # 1.5.0-rc.7 (C332)
        col = vbox(box, margins=theme.px(8), spacing=theme.px(4 if theme.is_ios() else 6))
        col.setContentsMargins(pad_x, pad_y, pad_x, pad_y)
        self.scroll_wave = ScrollingWave(lambda: min(self.player.position(), self.player.duration or 1e9))
        self.scroll_wave.hide()
        col.addWidget(self.scroll_wave)
        # 1.3.2 (C51) : la vue d'ensemble 3 bandes de la page « Grille et cues » est dans la page elle-même ;
        # le lecteur garde sa forme d'onde habituelle (la forme défilante est masquée pendant la page)
        self._grid_editor: Any = None
        controller.on("grid_page", self._grid_page)
        controller.on("waveform_style", self._wave_style_changed)          # 1.4.1 (C77)
        controller.on("energy_changed", lambda: self._show_energy(getattr(self, "_shown_track", None)))  # C108
        # 1.5.0-rc.7 (C345) : tant que rien n'a été joué, le lecteur tient en une ligne
        self.idle_line = QWidget()
        idle = hbox(self.idle_line, spacing=theme.px(8))
        note = QLabel()
        note.setPixmap(qicon("music", 16, theme.DIM).pixmap(QSize(theme.px(16), theme.px(16))))
        idle.addWidget(note)
        idle.addWidget(label(t("player.nothing"), "dim"), 1)
        self.idle_line.setMinimumHeight(theme.px(24))
        col.addWidget(self.idle_line)
        self.full = QWidget()
        col.addWidget(self.full)
        self.on_idle_changed: Any = None                    # la fenêtre replace la capsule (Liquid)
        self._idle = False
        row = hbox(self.full, spacing=theme.px(10))

        # 1.3.1 (C34) : trois zones, gauche et droite de MÊME largeur (taille souhaitée ignorée), pour que
        # boutons et progression tombent au centre de la fenêtre quelle que soit sa largeur
        def side() -> Tuple[QWidget, Any]:
            w = QWidget()
            w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            w.setMinimumWidth(theme.px(230))
            return w, hbox(w, spacing=theme.px(10))
        left_side, left_row = side()
        right_side, right_row = side()

        # ---- gauche : pochette + titre + tonalité/BPM
        self.cover = QLabel()
        self.cover.setFixedSize(theme.px(cover_px()), theme.px(cover_px()))
        self.cover.setScaledContents(True)
        left_row.addWidget(self.cover)
        text = vbox(spacing=theme.px(1))
        self.title = label(t("player.nothing"))
        self.title.setStyleSheet("font-weight:600;")
        # 1.5.0-rc.3 (C302) : le clic sur le titre (C282) est retiré ; « Afficher dans la bibliothèque » reste dans
        # le menu du son (⋯)
        self.artist = label("", "dim")
        meta = hbox(spacing=theme.px(6))
        self.key_pill = CamelotPill()
        self.bpm = label("", "dim")
        self.energy_lbl = label("", "dim")                    # 1.4.4 (C108) : énergie du son (1 à 10)
        meta.addWidget(self.key_pill)
        meta.addWidget(self.bpm)
        meta.addWidget(self.energy_lbl)
        meta.addStretch(1)
        text.addWidget(self.title)
        text.addWidget(self.artist)
        text.addLayout(meta)
        # 1.5.0-rc.3 (C300) : titre, artiste, tonalité et BPM dans un cadre (afficheur LCD vert en Vintage ; sans
        # dessin dans les autres styles), à la même place
        left = QFrame()
        left.setProperty("role", "lcd")
        if theme.is_vintage():
            text.setContentsMargins(theme.px(10), theme.px(4), theme.px(10), theme.px(4))
        left.setLayout(text)
        left.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        left_row.addWidget(left, 1)
        row.addWidget(left_side, 1)

        # ---- centre : boutons + progression
        mid = vbox(spacing=theme.px(2))
        buttons = hbox(spacing=theme.px(2))
        buttons.addStretch(1)
        self.prev_btn = icon_button("prev", self.ctrl.play_previous, t("player.previous"))
        self.play_btn = icon_button("play", self.ctrl.toggle_play, t("player.play_pause"), size=18,
                                    color=theme.play_icon())
        self.play_btn.setProperty("kind", "primary")
        self.play_btn.setFixedSize(theme.px(theme.play_size()), theme.px(theme.play_size()))
        self.next_btn = icon_button("next", self.ctrl.play_next, t("player.next"))
        self.stop_btn = icon_button("stop", self.player.stop, t("player.stop"))
        pad = QWidget()                                    # C34 : contrepoids de Stop, Lecture pile au centre
        pad.setFixedSize(self.stop_btn.sizeHint())
        for b in (pad, self.prev_btn, self.play_btn, self.next_btn, self.stop_btn):
            buttons.addWidget(b)
        buttons.addStretch(1)
        mid.addLayout(buttons)
        prog = hbox(spacing=theme.px(6))
        self.elapsed = label("0:00", "dim")
        self.total = label("0:00", "dim")
        for lbl in (self.elapsed, self.total):
            lbl.setMinimumWidth(theme.px(34))
            lbl.setAlignment(Qt.AlignCenter)
        self.seek = JumpSlider(Qt.Horizontal)
        self.seek.setRange(0, 1000)
        self.seek.sliderPressed.connect(lambda: setattr(self, "_dragging", True))
        self.seek.sliderReleased.connect(self._seek_release)
        self.seek.sliderMoved.connect(self._seek_moved)
        self.wave = WaveformBar(self._wave_seek)
        self.wave.hide()
        prog.addWidget(self.elapsed)
        prog.addWidget(self.seek, 1)
        prog.addWidget(self.wave, 1)
        prog.addWidget(self.total)
        mid.addLayout(prog)
        mid_box = QWidget()
        mid_box.setLayout(mid)
        mid_box.setMaximumWidth(theme.px(860))             # progression lisible sur grand écran
        mid_box.setMinimumWidth(theme.px(320))
        row.addWidget(mid_box, 2)

        # ---- droite : outils du son en cours + volume
        self.grid_btn = icon_button("grid", self._edit_grid, t("player.edit_grid"))
        self.more_btn = icon_button("menu", self._track_menu, t("player.track_options"))
        right_row.addStretch(1)
        self.vu: Optional[VuMeter] = None
        try:
            self.player.meter = False
        except AttributeError:
            pass
        if theme.is_vintage():                          # 1.5.0-rc.5 (C322) : vu-mètre d'Analog
            self.vu = VuMeter(self.player)
            right_row.addWidget(self.vu)
        right_row.addWidget(self.grid_btn)
        right_row.addWidget(self.more_btn)
        vol = QLabel()
        vol.setPixmap(qicon("volume", 16, theme.DIM).pixmap(QSize(theme.px(16), theme.px(16))))
        right_row.addWidget(vol)
        self.volume = QSlider(Qt.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setFixedWidth(theme.px(90))
        self.volume.setValue(int(self.player.volume * 100))
        self.volume.valueChanged.connect(lambda v: self.player.set_volume(v / 100))
        right_row.addWidget(self.volume)
        row.addWidget(right_side, 1)
        m = max(theme.px(230), left_side.minimumSizeHint().width(), right_side.minimumSizeHint().width())
        for w in (left_side, right_side):                  # même minimum des deux côtés : centre exact
            w.setMinimumWidth(m)

        self._set_placeholder()
        controller.on("player", self._on_player)
        controller.on("queue", self._refresh_nav)
        self._refresh_nav()
        self._set_idle(self.player.meta is None)
        if self.player.meta is not None:          # reconstruction de l'interface pendant une lecture
            self._show_meta(self.player.meta, self.player.duration)
            self._refresh_state(self.player.state)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(250)

    @property
    def idle(self) -> bool:
        return self._idle

    def _set_idle(self, idle: bool) -> None:
        """1.5.0-rc.7 (C345) : une ligne avant la première écoute, lecteur complet ensuite (et jusqu'à la fermeture)."""
        self._idle = idle
        self.idle_line.setVisible(idle)
        self.full.setVisible(not idle)
        self.layout().invalidate()
        self.updateGeometry()
        if self.on_idle_changed is not None:
            self.on_idle_changed()

    def full_height(self) -> int:
        """Hauteur du lecteur complet, même affiché en une ligne (place gardée en bas des pages en Liquid)."""
        if not self._idle:
            return self.sizeHint().height()
        m = self.box.layout().contentsMargins()
        o = self.layout().contentsMargins()
        return self.full.sizeHint().height() + m.top() + m.bottom() + o.top() + o.bottom()

    def winfo_exists(self) -> bool:
        from shiboken6 import isValid

        return isValid(self)

    # ---------------------------------------------------------------- actions
    def _seek_moved(self, value: int) -> None:
        if self.player.duration > 0:
            self.elapsed.setText(format_duration(int(value / 1000 * self.player.duration)))

    def _seek_release(self) -> None:
        if self.player.duration > 0:
            self.player.seek(self.seek.value() / 1000 * self.player.duration)
        self._dragging = False

    def _wave_seek(self, ratio: float) -> None:
        if self.player.duration > 0 and self.player.state in (PLAYING, PAUSED):
            self.player.seek(ratio * self.player.duration)
            self.wave.set_ratio(ratio)

    def _refresh_nav(self) -> None:
        if not self.winfo_exists():
            return
        self.prev_btn.setEnabled(self.ctrl.current_item is not None)
        self.next_btn.setEnabled(bool(self.ctrl.has_next))
        on_drive = self.ctrl.current_library_id() is not None
        self.grid_btn.setEnabled(on_drive)
        self.more_btn.setEnabled(on_drive)

    # ------------------------------------------------- outils du son en cours
    def _with_track(self, action: Any) -> None:
        """Relit le son en cours dans la base (analyse, BPM, tonalité à jour) puis lance l'action."""
        cid = self.ctrl.current_library_id()
        if cid is None:
            self.ctrl.message("info", t("player.not_on_drive"))
            return
        self.ctrl.fresh_track(cid, lambda track: action(track) if self.winfo_exists() else None)

    def _edit_grid(self) -> None:
        def go(track: Any) -> None:
            if not track.is_analysed:
                self.ctrl.message("info", t("grid.not_analysed"))
                return
            self.ctrl._emit("open_grid", track)

        self._with_track(go)


    def _track_menu(self) -> None:
        def show(track: Any) -> None:
            from .track_menu import track_entries          # 1.4.2 (C182) : le même menu partout

            entries = track_entries(self, self.ctrl, [track], where="player", harmonic=self._compatible)
            b = self.more_btn
            popup_menu(b, entries, b.mapToGlobal(b.rect().topLeft()))

        self._with_track(show)

    def _edit_metadata(self, track: Any) -> None:
        from .track_info_dialog import TrackInfoDialog

        TrackInfoDialog(self, self.ctrl, track)

    def _library_view(self) -> Any:
        self.ctrl._emit("navigate", "library")
        return getattr(self.window(), "views", {}).get("library")

    def _compatible(self, track: Any) -> None:
        view = self._library_view()
        if view is not None:
            view.set_harmonic(track)

    def _show_in_library(self, track: Any) -> None:
        view = self._library_view()
        if view is not None:
            view.reveal(track.content_id)

    # ---------------------------------------------------------------- évènements
    def _on_player(self, kind: str, payload: Any) -> None:
        if not self.winfo_exists():
            return
        if kind == "state":
            self._refresh_state(payload)
        elif kind == "loaded":
            meta, duration = payload if isinstance(payload, tuple) else (payload, self.player.duration)
            self._show_meta(meta, float(duration or 0))
        elif kind == "error":
            self.ctrl.message("error", play_error_text(str(payload), getattr(self.player, "meta", None)))
        elif kind == "ended":
            self._reset_progress()

    def _reset_progress(self) -> None:
        self.seek.setValue(0)
        self.wave.set_ratio(0)
        self.elapsed.setText("0:00")

    def _spinner_icon(self) -> Any:
        """Cercle qui tourne dans le bouton lecture pendant le chargement (1.2.0-rc.4, C01)."""
        from PySide6.QtGui import QIcon, QPen, QPixmap

        size = theme.px(18)
        ratio = 2
        pix = QPixmap(size * ratio, size * ratio)
        pix.setDevicePixelRatio(ratio)
        pix.fill(Qt.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor(theme.play_icon()))
        pen.setWidthF(max(1.5, size / 9))
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        m = size / 6
        p.drawArc(int(m), int(m), int(size - 2 * m), int(size - 2 * m), int(-self._spin * 16), 270 * 16)
        p.end()
        return QIcon(pix)

    def _spin_tick(self) -> None:
        if self.player.state != LOADING:
            self._spin_timer.stop()
            self.play_btn.setIcon(qicon("pause" if self.player.state == PLAYING else "play", 18, theme.play_icon()))
            return
        self._spin = (self._spin + 30) % 360
        self.play_btn.setIcon(self._spinner_icon())

    def _refresh_state(self, state: str) -> None:
        playing = state == PLAYING
        self.scroll_wave.set_running(playing)
        if self.vu is not None:                              # 1.5.0-rc.5 (C322)
            self.vu.set_running(playing)
        if state == STOPPED:
            self.scroll_wave.hide()
        self.play_btn.setIcon(qicon("pause" if playing else "play", 18, theme.play_icon()))
        if not hasattr(self, "_spin_timer"):
            self._spin = 0
            self._spin_timer = QTimer(self)
            self._spin_timer.timeout.connect(self._spin_tick)
        if state == LOADING:
            self._spin_timer.start(70)
            self.play_btn.setIcon(self._spinner_icon())
            self.play_btn.setToolTip(t("player.loading"))
        else:
            self._spin_timer.stop()
            self.play_btn.setToolTip(t("player.play_pause"))
        if state == LOADING and self.player.meta:
            self._show_meta(self.player.meta, 0.0)
            self.artist.setText(f"{self.player.meta.artist}  ·  {t('player.loading')}")
        elif state == STOPPED:
            self._reset_progress()
            if self.player.meta:
                self.artist.setText(self.player.meta.artist)
        self._refresh_nav()

    def _show_meta(self, meta: NowPlaying, duration: float) -> None:
        if self._idle:
            self._set_idle(False)
        self.title.setText(meta.title or t("player.untitled"))
        self.artist.setText(meta.artist or "")
        self.total.setText(format_duration(int(duration)))
        self._set_cover(self._cover_ref(meta))
        item = self.ctrl.current_item
        track = item.library_track if item is not None else None
        if track is not None and track.path and str(meta.path).replace("\\", "/").endswith(track.path.lstrip("/")):
            self._show_track_info(track)
        else:
            self._show_track_info(None)

    def _wave_style_changed(self, *_a: Any) -> None:
        """1.4.1 (C77) : nouveau type de forme d'onde : l'aperçu du son en cours est relu, sans redémarrer."""
        self._shown_track = getattr(self, "_shown_track", None)
        if self._shown_track is not None and self.winfo_exists():
            self._show_track_info(self._shown_track)

    def _show_energy(self, track: Any) -> None:
        """1.4.4 (C108) : « Énergie 7 » à côté du BPM (rien si inconnue)."""
        from .energy_service import energy_of

        value, manual = energy_of(track) if track is not None else (0, False)
        self.energy_lbl.setText(t("energy.player", n=value) if value else "")
        self.energy_lbl.setToolTip(t("energy.tip_manual" if manual else "energy.tip_auto", n=value) if value else "")

    def _show_track_info(self, track: Any) -> None:
        self._shown_track = track
        self.key_pill.set(track.camelot if track is not None else None)
        if track is not None and track.bpm:
            self.bpm.setText(f"{num(round(track.bpm, 1))} BPM")
        else:
            self.bpm.setText("")
        self._show_energy(track)                              # 1.4.4 (C108)
        self._wave_token += 1
        token = self._wave_token
        if track is None or not track.analysis_path:
            self._use_wave(False)
            self._use_scroll(None)
            return

        def show(data: list) -> None:
            if token != self._wave_token or not self.winfo_exists():
                return
            self.wave.set_data(data)
            self._use_wave(bool(data))

        self.ctrl.load_overview(track, show)

        # 1.3.2-rc.2 (C85) : plus de forme d'onde défilante au-dessus du lecteur ; elle n'existe que dans
        # la page Grille et cues (demande du testeur Mac et de l'auteur).
        self._use_scroll(None)

    def _use_wave(self, on: bool) -> None:
        self.wave.setVisible(on)
        self.seek.setVisible(not on)

    def _grid_page(self, editor: Any) -> None:
        """La page Grille et cues s'ouvre (editor) ou se ferme (None)."""
        self._grid_editor = editor
        self.scroll_wave.hide()                            # C85 : jamais au-dessus du lecteur

    def _use_scroll(self, data: Any) -> None:
        detail, beats = data if data else ([], [])
        self.scroll_wave.set_data(detail, beats)
        self.scroll_wave.setVisible(bool(detail) and self._grid_editor is None)
        self.scroll_wave.set_running(self.player.state == PLAYING)

    @staticmethod
    def _cover_ref(meta: NowPlaying) -> Optional[CoverRef]:
        if meta.cover_url:
            return url_cover(meta.cover_url)
        return file_cover(Path(meta.cover_path) if meta.cover_path else None, Path(meta.path), f"bar:{meta.path}")

    def _set_placeholder(self) -> None:
        self.cover.setPixmap(to_qpixmap(placeholder(theme.px(cover_px()) * 2)))
        if getattr(self, "cover_color", None):
            self.cover_color = None
            self.apply_cover_tint()

    def apply_cover_tint(self) -> bool:
        """1.5.0-rc.5 (C320) : en Liquid, la capsule du lecteur est légèrement teintée par la couleur dominante de la
        pochette en cours ; coupé en mode léger (et sans pochette : le verre d'origine). Renvoie True si teintée."""
        from PySide6.QtGui import QColor

        from . import motion

        box = self.box
        base = getattr(box, "base_tints", None)
        if base is None:
            return False
        color = getattr(self, "cover_color", None)
        on = bool(color) and theme.is_ios() and not motion.light()
        tops = []
        for b in base:
            c = QColor(b)
            if on:
                mixed = QColor(theme.mix(c.name(), color, COVER_TINT))
                mixed.setAlpha(c.alpha())
                c = mixed
            tops.append(c)
        box.tint_top, box.tint_bottom = tops
        box.tinted = on                                                     # type: ignore[attr-defined]
        box.update()
        return on

    def _set_cover(self, ref: Optional[CoverRef]) -> None:
        """Pochette chargée/décodée en arrière-plan ; un jeton ignore les réponses périmées."""
        self._cover_token += 1
        token = self._cover_token
        self._set_placeholder()

        def show(img: Any) -> None:
            if token != self._cover_token or not self.winfo_exists():
                return
            self.cover.setPixmap(to_qpixmap(img))
            self.cover_color = dominant_color(img)                   # 1.5.0-rc.5 (C320) : une fois par son
            self.apply_cover_tint()

        self.loader.load_pil(ref, theme.px(cover_px()) * 2, show)

    def on_scale(self) -> None:
        self.cover.setFixedSize(theme.px(cover_px()), theme.px(cover_px()))
        self.wave.setFixedHeight(theme.px(wave_h()))
        self.scroll_wave.setFixedHeight(theme.px(scroll_h()))
        self.play_btn.setFixedSize(theme.px(theme.play_size()), theme.px(theme.play_size()))     # 1.3.2-rc.2 (B46) : reste rond après un zoom
        self.play_btn.setIconSize(QSize(theme.px(18), theme.px(18)))
        self.play_btn.setIcon(qicon("pause" if self.player.state == PLAYING else "play", 18, theme.play_icon()))
        self.wave.update()

    # ---------------------------------------------------------------- timer
    def _tick(self) -> None:
        # 1.3.2 (C52) : ~30 mises à jour par seconde pendant la lecture (curseur fluide), 4 au repos
        want = 33 if self.player.state == PLAYING else 250
        if self._timer.interval() != want:
            self._timer.setInterval(want)
        self.player.poll()
        if self.player.state in (PLAYING, PAUSED) and self.player.duration > 0 and not self._dragging:
            pos = min(self.player.position(), self.player.duration)
            ratio = pos / self.player.duration
            self.seek.setValue(int(ratio * 1000))
            self.wave.set_ratio(ratio)
            self.elapsed.setText(format_duration(int(pos)))
            if self.player.state == PAUSED and self.scroll_wave.isVisible():
                self.scroll_wave._advance()

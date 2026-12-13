"""1.5.0-rc.5 (C319) : image de l'en-tête de la Bibliothèque (styles Liquid et Classic).

- playlist : mosaïque de 4 vraies pochettes prises dans la liste (1.5.0-rc.6, C326 ; 1 à 3 : la première en grand) ;
- moins de 4 sons, « Tous les sons » et listes automatiques : dégradé de la couleur choisie avec une icône ;
- « Changer l'image… » (clic sur l'image) : une photo choisie, gardée seulement dans les données de DJSync
  (dossier des réglages, `playlist_images/`), jamais écrite dans Rekordbox ni sur la clé ; « Revenir aux pochettes ».
"""
from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Any, Callable, List, Optional, Sequence

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QLabel

from ..i18n import t
from . import theme

log = logging.getLogger(__name__)

FOLDER = "playlist_images"


def shown_in_style() -> bool:
    return theme.CURRENT_STYLE in ("ios", "vibe")


def images_dir() -> Path:
    from ..settings import settings_dir

    return settings_dir() / FOLDER


def image_key(drive_key: str, playlist_id: Any) -> str:
    """Clé d'une playlist (bibliothèque + numéro), sans chemin lisible dans le nom du fichier."""
    return hashlib.sha1(f"{drive_key}|{playlist_id}".encode("utf-8")).hexdigest()[:16]


def save_image(source: Path, key: str, size: int = 600) -> Optional[Path]:
    """Copie carrée (recadrée au centre) de l'image choisie dans les données de DJSync ; None si illisible."""
    try:
        from PIL import Image

        with Image.open(source) as im:
            im = im.convert("RGB")
            w, h = im.size
            side = min(w, h)
            im = im.crop(((w - side) // 2, (h - side) // 2, (w + side) // 2, (h + side) // 2)).resize((size, size))
            folder = images_dir()
            folder.mkdir(parents=True, exist_ok=True)
            out = folder / f"{key}.jpg"
            im.save(out, "JPEG", quality=90)
            return out
    except Exception:  # noqa: BLE001 - image illisible : rien n'est gardé
        log.info("Playlist image not readable: %s", source, exc_info=True)
        return None


def gradient_pixmap(size: int, icon: str, radius: int) -> QPixmap:
    from .icons import qicon

    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2.0)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    r = QRectF(0, 0, size, size)
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, QColor(theme.ACCENT))
    g.setColorAt(1, QColor(theme.mix(theme.ACCENT, "#0B0B14", 0.72)))
    path = QPainterPath()
    path.addRoundedRect(r, radius, radius)
    p.fillPath(path, g)
    k = int(size * 0.4)
    p.drawPixmap(int((size - k) / 2), int((size - k) / 2), qicon(icon, max(12, k), "#FFFFFF").pixmap(k, k))
    p.end()
    return pm


def mosaic_pixmap(size: int, images: Sequence[Any], radius: int, single: bool = False) -> QPixmap:
    """4 images (QPixmap) en 2 × 2, coins arrondis ; `single` : la première image seule, en grand (C326)."""
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2.0)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, size, size), radius, radius)
    p.setClipPath(path)
    if single and images:
        img = list(images)[0]
        p.drawPixmap(QRectF(0, 0, size, size), img, QRectF(img.rect()))
        p.end()
        return pm
    half = size / 2
    for i, img in enumerate(list(images)[:4]):
        target = QRectF((i % 2) * half, (i // 2) * half, half, half)
        p.drawPixmap(target, img, QRectF(img.rect()))
    p.end()
    return pm


def photo_pixmap(size: int, path: Path, radius: int) -> Optional[QPixmap]:
    src = QPixmap(str(path))
    if src.isNull():
        return None
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2.0)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, size, size), radius, radius)
    p.setClipPath(clip)
    p.drawPixmap(QRectF(0, 0, size, size), src, QRectF(src.rect()))
    p.end()
    return pm


class PlaylistArt(QLabel):
    """Image de l'en-tête ; un clic propose « Changer l'image… » / « Revenir aux pochettes » (playlists)."""

    def __init__(self, on_menu: Callable[[], None]) -> None:
        super().__init__()
        self.on_menu = on_menu
        self.size_px = theme.px(132 if theme.is_ios() else 96)
        self.radius = theme.px(6 if theme.is_ios() else 8)
        self.setFixedSize(self.size_px, self.size_px)
        self.setStyleSheet("background: transparent;")
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(t("lib.cover_tip"))
        self.kind = ""                       # « photo », « mosaic » ou « gradient » (tests, captures)
        self._key: Any = None
        self._token = 0
        self.clickable = False

    def mousePressEvent(self, e: Any) -> None:  # noqa: N802
        if e.button() == Qt.LeftButton and self.clickable:
            self.on_menu()
            return
        super().mousePressEvent(e)

    def show_gradient(self, icon: str) -> None:
        key = ("g", icon, theme.ACCENT, self.size_px)
        if key == self._key:
            return
        self._token += 1                                   # une mosaïque en cours de chargement est abandonnée
        self._key, self.kind = key, "gradient"
        self.setPixmap(gradient_pixmap(self.size_px, icon, self.radius))

    def show_photo(self, path: Path) -> bool:
        key = ("p", str(path), path.stat().st_mtime if path.is_file() else 0, self.size_px)
        if key == self._key:
            return True
        pm = photo_pixmap(self.size_px, path, self.radius) if path.is_file() else None
        if pm is None:
            return False
        self._token += 1
        self._key, self.kind = key, "photo"
        self.setPixmap(pm)
        return True

    def show_mosaic(self, refs: List[Any], loader: Any, key: Any) -> None:
        """1.5.0-rc.6 (C326) : `refs` = pochettes candidates (dans l'ordre de la liste) ; seules les vraies pochettes
        comptent (plus de cases grises) : 4 trouvées -> mosaïque, 1 à 3 -> la première en grand, aucune -> dégradé."""
        full = ("m", key, self.size_px)
        if full == self._key:
            return
        self._key = full
        self._token += 1
        token = self._token
        half = self.size_px                   # chaque case à 2x de sa taille affichée (net)
        got: dict = {}
        from .icons import to_qpixmap

        def finish() -> None:
            found = [got[k] for k in sorted(got) if got[k] is not None][:4]
            if len(found) >= 4:
                self.kind = "mosaic"
                self.setPixmap(mosaic_pixmap(self.size_px, found, self.radius))
            elif found:
                self.kind = "cover"
                self.setPixmap(mosaic_pixmap(self.size_px, found[:1], self.radius, single=True))
            else:
                self.kind = "gradient"
                self.setPixmap(gradient_pixmap(self.size_px, "playlist", self.radius))

        def one(i: int) -> Callable[[Any], None]:
            def ok(img: Any) -> None:
                if token != self._token:
                    return
                try:
                    got[i] = to_qpixmap(img) if img is not None else None
                    head = []                    # résultats arrivés sans trou depuis le début de la liste
                    for k in range(len(refs)):
                        if k not in got:
                            break
                        head.append(got[k])
                    if sum(v is not None for v in head) >= 4 or len(got) == len(refs):
                        finish()
                except RuntimeError:
                    return
            return ok

        if self.kind not in ("mosaic", "cover"):
            self.setPixmap(gradient_pixmap(self.size_px, "playlist", self.radius))
        if not refs:
            finish()
            return
        for i, ref in enumerate(refs):
            loader.load_pil_or_none(ref, half, one(i))

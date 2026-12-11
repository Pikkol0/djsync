"""1.5.0-rc.2 (C297) : couleurs proposées par chaque style, retenues par style.

Chaque style propose ses couleurs (1.5.0-rc.3 : reCOREdbox, gris et bleu de Rekordbox ; Vibe, « Presque noir » et
violet de DJSync ; iOS, noir et bleu système ; Vintage, métal brossé et bleu). On peut ensuite les changer : le fond,
la luminosité et la couleur choisis sont retenus pour CE style. Changer de style ne perd donc rien : on retrouve, en
revenant à un style, les couleurs qu'on y avait.
"""
from __future__ import annotations

from typing import Any, List, Tuple

from . import theme


def default_look(style: str) -> Tuple[str, str, str]:
    """(fond, luminosité, couleur) proposés par le style."""
    return theme.STYLE_LOOKS.get(style, theme.STYLE_LOOKS[theme.DEFAULT_STYLE])


def look_of(settings: Any, style: str) -> Tuple[str, str, str]:
    """Couleurs retenues pour `style` (sinon celles qu'il propose)."""
    looks = getattr(settings, "style_looks", None) or {}
    saved: List[str] = looks.get(style) or []
    if len(saved) >= 3 and (saved[0] in theme.TINTS or theme.is_hex(saved[0])) and saved[1] in theme.BRIGHTNESSES:
        return saved[0], saved[1], saved[2]
    return default_look(style)


def remember(settings: Any) -> None:
    """Retient les couleurs actuelles pour le style actuel."""
    looks = dict(getattr(settings, "style_looks", None) or {})
    looks[settings.ui_style] = [settings.background, settings.brightness, settings.theme]
    settings.style_looks = looks


def switch(settings: Any, style: str) -> bool:
    """Passe à `style` : les couleurs du style quitté sont retenues, celles du nouveau style reprises (ou proposées).
    Renvoie True si quelque chose a changé."""
    style = theme.LEGACY_STYLES.get(style, style)
    if style not in theme.STYLES or style == settings.ui_style:
        return False
    remember(settings)
    settings.ui_style = style
    settings.background, settings.brightness, settings.theme = look_of(settings, style)
    return True


def reset(settings: Any, style: str = theme.DEFAULT_STYLE) -> None:
    """Valeurs d'un réglage neuf : le style par défaut et ses couleurs, plus aucune couleur retenue."""
    settings.style_looks = {}
    settings.ui_style = style
    settings.background, settings.brightness, settings.theme = default_look(style)

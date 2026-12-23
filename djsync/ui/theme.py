"""Thème Qt (V0.3.1) : fond sombre neutre, UNE couleur d'accent, icônes, coins arrondis.

Style Qt « Fusion », coins arrondis (6 px boutons et champs, 8 px listes, 10 px cartes), bordures de 1 px, pas
d'ombre, pas d'animation, pas de dégradé. Toute l'apparence tient dans UNE feuille de style
générée ici (`stylesheet()`), appliquée à l'application : changer de couleur ou de zoom la
régénère et Qt redessine, sans reconstruire les fenêtres.

Zoom (Paramètres, 80-200 %) : taille de la police de l'application + marges de la feuille de
style. Le facteur DPI de l'écran (Windows 125-150 %) est géré par Qt lui-même. Le zoom ne suit
plus la taille de la fenêtre (V0.3.0 : c'était la cause des redessins pendant un
redimensionnement).
"""
from __future__ import annotations

import sys
from typing import Any, Optional, Tuple

from .palettes import DEFAULT_THEME, PALETTES

# ---- couleurs neutres (identiques pour tous les thèmes)
BG = "#0E0E10"
SURFACE = "#151518"
ELEV = "#1C1C21"
BORDER = "#2A2A31"
TEXT = "#E6E6EA"
DIM = "#9A9AA5"
FAINT = "#62626C"
WARN = "#E9A23B"
ERR = "#E5575C"
# 1.3.1 (C29) : échelle de qualité commune, indépendante de la couleur d'accent, toujours doublée d'un mot
GOOD = "#4CC38A"          # bon
FAIR = "#D2BE4E"          # moyen
GOLD, SILVER = "#E2B84A", "#8DB4E2"     # 1.4.0 (C10) : sans perte (doré), 320 kbps (argenté)
# 1.4.1-rc.2 (C190) : l'« argent » devient un bleu acier métallisé (l'argent se confondait avec le gris et le blanc)
SKY = "#5AA9E6"           # 1.3.2-rc.2 (C56) : « Hors playlist » dans la Bibliothèque
LEVELS = {"good": GOOD, "fair": FAIR, "warn": WARN, "bad": ERR, "neutral": DIM, "gold": GOLD, "silver": SILVER}

ACCENT = ON_ACCENT = ACCENT_DIM = ""
SELECT = ""               # 1.5.0 (C267) : fond d'une ligne sélectionnée (pleine en reCOREdbox)
SELECT_TEXT = ""          # 1.5.0-rc.3 (C297) : texte d'une ligne sélectionnée (blanc sur la sélection pleine)
CURRENT_THEME = DEFAULT_THEME
INK = "#0E0E10"           # 1.4.3 (C53) : texte sombre posé sur une couleur claire (quel que soit le fond)

# 1.4.3 (C53) : fonds au choix (Paramètres ▸ Apparence) : (BG, SURFACE, ELEV, BORDER, TEXT, DIM, FAINT)
# 1.4.4 (C238) : teinte du fond × luminosité (Sombre, OLED noir pur, Clair), choisies à part. Le tableau donne la
# version Sombre de chaque teinte ; OLED et Clair en sont tirées (`background_colors`), sauf exceptions écrites.
TINTS = {
    # 1.5.0-rc.2 (C290) : gris neutre (celui de reCOREdbox en 1.5.0-rc.1), devenu un fond à part entière : le style
    # ne change plus le fond
    # 1.5.0-rc.2 (C295) : gris purs, comme Rekordbox (plus de reflet violet)
    "neutral": ("#19191A", "#1E1E1F", "#2A2A2C", "#343436", "#E3E3E4", "#9D9D9F", "#6D6D70"),
    "default": ("#0E0E10", "#151518", "#1C1C21", "#2A2A31", "#E6E6EA", "#9A9AA5", "#62626C"),
    # 1.5.0-rc.3 : fonds proposés par les styles. Rekordbox (C297) : fenêtre #0E0E0E, lignes #151515 / #1C1C1C,
    # en-têtes #262626, texte secondaire #A0A0A0 ; iOS sombre (C299) : #000000, #1C1C1E, #2C2C2E, séparateurs,
    # #98989D ; Vintage (C300) : métal brossé sombre (#3A3F46 -> #1C1F23), listes creusées plus sombres
    "rekordbox": ("#0E0E0E", "#151515", "#262626", "#3A3A3A", "#DADADA", "#A0A0A0", "#6A6A6A"),
    # 1.5.0-rc.5 (C314) : Liquid repris d'après le moodboard rc.5 : fond #121212, cartes #181818, éclairées #282828,
    # texte secondaire #B3B3B3, contours #727272 (le volet est noir, `_ios_rules`)
    "ios": ("#121212", "#181818", "#282828", "#2A2A2A", "#FFFFFF", "#B3B3B3", "#727272"),
    "vintage": ("#2A2E33", "#15171A", "#3A3F46", "#0E1012", "#E6E8EB", "#A3AAB3", "#6E757E"),
    "high_contrast": ("#000000", "#0A0A0A", "#161616", "#8A8A8A", "#FFFFFF", "#DADADA", "#ABABAB"),
    # 1.4.4 (C226) : fonds foncés teintés (toute couleur d'accent reste lisible)
    "navy": ("#0B0F1A", "#111727", "#182036", "#283353", "#E6E9F2", "#97A0B8", "#5F6884"),
    "brown": ("#14100D", "#1C1713", "#251E19", "#3A3028", "#EEE8E2", "#A89C90", "#6E6358"),
    "fir": ("#0B1410", "#111C17", "#17251F", "#253A31", "#E4EEE9", "#93A89E", "#5C7066"),
    "prune": ("#140D14", "#1C131C", "#251A26", "#3A2A3B", "#EEE4EE", "#A898A8", "#6E5E6E"),
    # 1.4.4 (C238) : plus de teintes
    "graphite": ("#101112", "#17191B", "#1F2124", "#33363B", "#E8EAEC", "#9DA1A7", "#64686E"),
    "slate": ("#0E1215", "#151B20", "#1C242B", "#2E3A45", "#E4EAEF", "#97A3AE", "#5E6A75"),
    "lagoon": ("#0A1415", "#101D1F", "#16272A", "#243E42", "#E2EFEF", "#91AAAC", "#5A7173"),
    "wine": ("#150C0F", "#1E1216", "#28191E", "#402830", "#F0E4E7", "#AB959B", "#715C62"),
    "olive": ("#11120B", "#191A11", "#212318", "#363927", "#ECEDE2", "#A2A48F", "#6A6C58"),
    "indigo": ("#0F0D1A", "#161327", "#1E1A35", "#302A52", "#E8E6F4", "#9C97B9", "#646084"),
    "rust": ("#150F0B", "#1E1610", "#281D16", "#412F23", "#F0E8E1", "#AD9E91", "#736356"),
    "ocean": ("#0A111A", "#0F1926", "#152234", "#223752", "#E2EBF5", "#91A3BA", "#5A6C84"),
    "moss": ("#0E120C", "#151B12", "#1C2419", "#2E3A28", "#E7EEE4", "#9BA894", "#62705B"),
    "rose": ("#160F12", "#1F161A", "#2A1D23", "#432F38", "#F2E6EB", "#AE9AA3", "#74626A"),
}
BRIGHTNESSES = ("dark", "oled", "light")
# exceptions (teinte, luminosité) -> couleurs écrites à la main
_FIXED = {
    ("default", "oled"): ("#000000", "#08080A", "#111114", "#202026", "#E6E6EA", "#9A9AA5", "#62626C"),
    ("default", "light"): ("#EEEEF2", "#FFFFFF", "#E4E4EA", "#C9C9D2", "#16161B", "#4E4E5A", "#7C7C88"),
    ("high_contrast", "oled"): ("#000000", "#000000", "#101010", "#8A8A8A", "#FFFFFF", "#DADADA", "#ABABAB"),
    ("high_contrast", "light"): ("#FFFFFF", "#FFFFFF", "#F0F0F0", "#3A3A3A", "#000000", "#1E1E1E", "#4A4A4A"),
}
# fonds d'avant (réglages 1.4.3) : nom -> (teinte, luminosité)
LEGACY_BACKGROUNDS = {"oled": ("default", "oled"), "bright": ("default", "light"),
                      # 1.5.0-rc.3 : fonds des styles provisoires de la rc.2
                      "core": ("default", "dark"), "macos": ("ios", "dark")}


# 1.5.0 (C267) : styles au choix ; 1.5.0-rc.3 : quatre styles (moodboard validé le 10/12). Un style change la
# matière (formes, densité, polices, reliefs), jamais l'emplacement ni le fonctionnement d'une fonction :
#   « reCOREdbox » (défaut, C297) : le look de Rekordbox 6/7 (noir, Arial 11 px, lignes de 17 px, sélection
#     bleue pleine, sons chargés en vert), disposition de DJSync ;
#   « Vibe » (C301) : le style initial de DJSync (jusqu'à la 1.4.5), gardé tel quel : la feuille de base seule ;
#   « LiquiDJ » (clé « ios », C299) : Liquid Glass d'iPadOS 26 (barre latérale à pilule bleue, grand titre, listes en encart,
#     boutons et menus en verre, lecteur en capsule de verre flottant sur le contenu flouté) ;
#   « Vintage » (C300) : logiciels des années 2000, version sombre (métal brossé, boutons métallisés en 3D,
#     listes creusées, en-têtes brillants, bille de verre, afficheur LCD, vu-mètre).
# Chaque style propose ses couleurs (fond, luminosité, couleur), modifiables ensuite et retenues par style.
STYLES = ("recoredbox", "vibe", "ios", "vintage")
LEGACY_STYLES = {"core": "vibe", "macos": "ios"}          # styles provisoires de la rc.2
DEFAULT_STYLE = "recoredbox"
STYLE_LOOKS = {"recoredbox": ("rekordbox", "dark", "rekordbox_blue"), "vibe": ("default", "dark", "violet"),
               "ios": ("ios", "dark", "violet"), "vintage": ("vintage", "dark", "electric_blue")}
CURRENT_STYLE = DEFAULT_STYLE
# fond par défaut (sombre) du style reCOREdbox en 1.5.0-rc.2 : (BG, SURFACE, ELEV, BORDER, TEXT, DIM, FAINT)
RECOREDBOX_DARK = ("#19191A", "#1E1E1F", "#2A2A2C", "#343436", "#E3E3E4", "#9D9D9F", "#6D6D70")   # = TINTS["neutral"]
LOADED = "#3DCB4A"        # 1.5.0-rc.3 (C297) : son chargé dans le lecteur, en vert comme dans Rekordbox


def apply_style(name: str) -> str:
    """1.5.0 (C267) : style actif (inconnu -> reCOREdbox). Suivi de apply_background et apply_palette."""
    global CURRENT_STYLE
    name = LEGACY_STYLES.get(name, name)
    CURRENT_STYLE = name if name in STYLES else DEFAULT_STYLE
    return CURRENT_STYLE


def is_recoredbox() -> bool:
    return CURRENT_STYLE == "recoredbox"


def is_ios() -> bool:
    return CURRENT_STYLE == "ios"


def is_vintage() -> bool:
    return CURRENT_STYLE == "vintage"


def row_factor() -> float:
    """Hauteur d'une ligne de table, en hauteurs de texte (Vibe : 2,0 comme en 1.4.5). reCOREdbox : voir
    `row_height` (17 px comme Rekordbox) ; Liquid : 2,0 (1.5.0-rc.7, C332 ; 2,2 en rc.6) ; Vintage : un peu serré."""
    return {"recoredbox": 1.3, "ios": 2.0, "vintage": 1.6}.get(CURRENT_STYLE, 2.0)


def row_height(text_height: int) -> int:
    """1.5.0-rc.3 (C297) : hauteur d'une ligne de table au zoom courant. reCOREdbox : 17 px (Rekordbox), jamais
    moins que le texte + 3 px ; ailleurs : `row_factor` hauteurs de texte."""
    if CURRENT_STYLE == "recoredbox":
        return max(px(17), text_height + px(3))
    return int(text_height * row_factor())


def gap(n: float) -> int:
    """1.5.0-rc.2 (C295) : marge ou espacement d'une page au zoom courant ; reCOREdbox serre tout (×0,6), iOS
    aère (×1,1, ergonomie iPad), Vintage serre un peu (×0,85)."""
    return px(n * {"recoredbox": 0.6, "ios": 1.0, "vintage": 0.85}.get(CURRENT_STYLE, 1.0))


def nav_icon() -> int:
    """1.5.0-rc.2 (C295) : taille des icônes du volet (plus petites en reCOREdbox, plus grandes en iOS)."""
    return {"recoredbox": 15, "ios": 18, "vintage": 16}.get(CURRENT_STYLE, 18)


def is_hex(value: Any) -> bool:
    """1.5.0-rc.5 (B151) : couleur libre « #RRGGBB » (bouton « Autre… » de la couleur d'accent et du fond)."""
    if not isinstance(value, str) or len(value) != 7 or not value.startswith("#"):
        return False
    try:
        int(value[1:], 16)
        return True
    except ValueError:
        return False


def custom_tint(color: str) -> Tuple[str, ...]:
    """1.5.0-rc.5 (B151) : fond « Autre… » : la couleur choisie, assombrie jusqu'à rester un fond lisible, puis les
    surfaces tirées d'elle (version Sombre ; OLED et Clair en sont tirées comme pour les autres teintes)."""
    bg = color
    for _ in range(40):
        if luminance(bg) <= 0.03:
            break
        bg = mix(bg, "#000000", 0.15)
    return (bg, mix(bg, "#FFFFFF", 0.035), mix(bg, "#FFFFFF", 0.07), mix(bg, "#FFFFFF", 0.14), "#ECECEF",
            mix("#A0A0A8", color, 0.12), mix("#666670", color, 0.12))


def background_colors(tint: str, brightness: str = "dark", style: Optional[str] = None) -> Tuple[str, ...]:
    """1.4.4 (C238) : (BG, SURFACE, ELEV, BORDER, TEXT, DIM, FAINT) d'une teinte à une luminosité.
    1.5.0-rc.2 (C290) : le style n'y est plus pour rien (`style` gardé pour la compatibilité, ignoré).
    1.5.0-rc.5 (B151) : une couleur libre (« #RRGGBB ») est aussi une teinte."""
    dark = custom_tint(tint) if is_hex(tint) else (TINTS.get(tint) or TINTS["default"])
    fixed = _FIXED.get((tint, brightness))
    if fixed is not None:
        return fixed
    bg, surface, elev, border, text, dim, faint = dark
    if brightness == "oled":
        return ("#000000", mix("#000000", surface, 0.55), mix("#000000", elev, 0.75), mix("#000000", border, 0.85),
                text, dim, faint)
    if brightness == "light":
        return (mix("#EEEEF2", border, 0.12), mix("#FFFFFF", border, 0.03), mix("#E4E4EA", border, 0.14),
                mix("#C9C9D2", border, 0.22), mix("#16161B", bg, 0.4), mix("#4E4E5A", border, 0.3),
                mix("#7C7C88", border, 0.25))
    return dark


BACKGROUNDS = TINTS                                   # nom d'avant (tests, tuiles de thème)
CURRENT_BACKGROUND = "default"
CURRENT_BRIGHTNESS = "dark"


def apply_background(name: str, brightness: Optional[str] = None) -> str:
    """1.4.3 (C53) : couleurs neutres du fond choisi (inconnu -> sombre par défaut). La couleur d'accent est
    ensuite réappliquée (apply_palette) : sur un fond clair, elle est assombrie jusqu'à rester lisible.
    1.4.4 (C238) : `name` = teinte, `brightness` = dark | oled | light (anciens « oled » / « bright » repris)."""
    global BG, SURFACE, ELEV, BORDER, TEXT, DIM, FAINT, CURRENT_BACKGROUND, CURRENT_BRIGHTNESS
    if name in LEGACY_BACKGROUNDS:
        name, legacy = LEGACY_BACKGROUNDS[name]
        brightness = brightness if brightness in ("oled", "light") else legacy
    if name not in TINTS and not is_hex(name):            # 1.5.0-rc.5 (B151) : « Autre… »
        name = "default"
    if brightness not in BRIGHTNESSES:
        brightness = "dark"
    BG, SURFACE, ELEV, BORDER, TEXT, DIM, FAINT = background_colors(name, brightness)
    CURRENT_BACKGROUND, CURRENT_BRIGHTNESS = name, brightness
    return name


def is_bright() -> bool:
    return luminance(BG) > 0.5

ZOOM_MIN, ZOOM_MAX = 80, 200
BASE_PT = 10.0            # taille de police de base (points) à 100 %
_ZOOM = 1.0


def _rgb(color: str) -> Tuple[int, int, int]:
    c = color.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def mix(a: str, b: str, ratio: float) -> str:
    """Mélange de deux couleurs « #RRGGBB » : ratio 0 -> a, 1 -> b."""
    ra, rb = _rgb(a), _rgb(b)
    return "#%02X%02X%02X" % tuple(round(x + (y - x) * ratio) for x, y in zip(ra, rb))


def luminance(color: str) -> float:
    def lin(v: int) -> float:
        v_ = v / 255
        return v_ / 12.92 if v_ <= 0.03928 else ((v_ + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(v) for v in _rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def rgba(color: str, alpha: float) -> str:
    """1.5.0-rc.3 (C299) : « rgba(r, g, b, a) » d'une couleur « #RRGGBB » (verre translucide)."""
    r, g, b = _rgb(color)
    return f"rgba({r}, {g}, {b}, {alpha:.2f})"


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def on_color(background: str) -> str:
    """Texte (noir du thème ou blanc) le plus lisible posé sur `background`."""
    return INK if contrast(background, INK) >= contrast(background, "#FFFFFF") else "#FFFFFF"


def readable_accent(accent: str, surface: Optional[str] = None) -> str:
    """1.4.3 (C53) : accent assez contrasté sur le fond des cartes (assombri sur un fond clair)."""
    from .palettes import MIN_CONTRAST

    surface = surface or SURFACE
    if luminance(surface) <= 0.5 or contrast(accent, surface) >= MIN_CONTRAST:
        return accent
    for k in range(1, 20):
        darker = mix(accent, "#000000", k * 0.05)
        if contrast(darker, surface) >= MIN_CONTRAST:
            return darker
    return mix(accent, "#000000", 0.6)


def palette_colors(accent: str) -> dict:
    dim = mix(SURFACE, accent, 0.22)
    # 1.5.0-rc.3 : sélection selon le style. reCOREdbox (C297) : pleine, de la couleur choisie, texte blanc ou noir
    # (le plus lisible), comme Rekordbox ; iOS : bleutée ; Vintage : base du dégradé (table.py) ; Vibe : comme en 1.4.5
    if CURRENT_STYLE == "recoredbox":
        return {"ACCENT": accent, "ON_ACCENT": on_color(accent), "ACCENT_DIM": dim, "SELECT": accent,
                "SELECT_TEXT": on_color(accent)}
    strength = {"ios": 0.4, "vintage": 0.55}.get(CURRENT_STYLE, 0.22)
    select = dim if luminance(SURFACE) > 0.5 else mix(SURFACE, accent, strength)
    return {"ACCENT": accent, "ON_ACCENT": on_color(accent), "ACCENT_DIM": dim, "SELECT": select, "SELECT_TEXT": TEXT}


def apply_palette(name: str) -> str:
    """Active une palette (identifiant inconnu -> défaut). Renvoie l'identifiant appliqué."""
    global ACCENT, ON_ACCENT, ACCENT_DIM, SELECT, SELECT_TEXT, CURRENT_THEME
    from .palettes import RETIRED

    name = RETIRED.get(name, name)
    if name not in PALETTES and not is_hex(name):          # 1.5.0-rc.5 (B151) : « Autre… » = couleur libre
        name = DEFAULT_THEME
    c = palette_colors(readable_accent(accent_color(name)))
    ACCENT, ON_ACCENT, ACCENT_DIM, SELECT = c["ACCENT"], c["ON_ACCENT"], c["ACCENT_DIM"], c["SELECT"]
    SELECT_TEXT = c["SELECT_TEXT"]
    CURRENT_THEME = name
    return name


def accent_color(name: str) -> str:
    """1.5.0-rc.5 (B151) : couleur d'un identifiant de palette, ou la couleur libre elle-même."""
    return name.upper() if is_hex(name) else PALETTES.get(name, PALETTES[DEFAULT_THEME])


def accent_name(name: str) -> str:
    """1.5.0-rc.5 (B151) : nom affiché d'une couleur d'accent (« Autre (#12AB34) » pour une couleur libre)."""
    from ..i18n import t

    return t("theme.custom", color=name.upper()) if is_hex(name) else t(f"theme.{name}")


def background_name(name: str) -> str:
    """1.5.0-rc.5 (B151) : nom affiché d'un fond."""
    from ..i18n import t

    return t("theme.custom", color=name.upper()) if is_hex(name) else t(f"settings.background_{name}")


apply_palette(DEFAULT_THEME)


# ------------------------------------------------------------------------------ zoom
def set_zoom(percent: float) -> float:
    global _ZOOM
    _ZOOM = max(ZOOM_MIN, min(ZOOM_MAX, float(percent))) / 100.0
    return _ZOOM


def zoom() -> float:
    return _ZOOM


def px(n: float) -> int:
    """Taille en pixels logiques au zoom courant (Qt ajoute lui-même le facteur DPI)."""
    return max(1, int(round(n * _ZOOM)))


def font_pt(rel: float = 0.0) -> float:
    """Taille de police (points) : base x zoom, + `rel` points (titres). Vibe garde 10 pt (1.4.5). 1.5.0-rc.3 :
    reCOREdbox 8,25 pt = 11 px (C297, Rekordbox), iOS 10,5 pt (ergonomie iPad), Vintage 9 pt (Tahoma 12 px)."""
    return (base_pt() + rel) * _ZOOM * pt_scale()


def pt_scale() -> float:
    """1.5.1 (B164) : un point vaut 1 px sur Mac (72 par pouce), 1,33 px ailleurs (96) : les tailles en points sont
    converties pour que le texte ait la même hauteur en pixels que sous Windows et Linux (1 : rien à convertir)."""
    if sys.platform != "darwin":
        return 1.0
    dpi = 72.0
    try:
        from PySide6.QtGui import QGuiApplication

        screen = QGuiApplication.primaryScreen() if QGuiApplication.instance() is not None else None
        if screen is not None:
            dpi = screen.logicalDotsPerInchY() or dpi
    except Exception:  # noqa: BLE001 - valeur normale d'un Mac
        pass
    return 96.0 / dpi


def base_pt() -> float:
    """1.5.0-rc.3 : taille du texte de base du style à 100 % (points)."""
    return {"recoredbox": 8.25, "ios": 9.0, "vintage": 9.0}.get(CURRENT_STYLE, BASE_PT)


# ---- roue Camelot (1 -> 12) : teinte par position, comme Mixed In Key / Rekordbox
CAMELOT_COLORS = ["#4DE3B5", "#6BE36B", "#B6E34D", "#E3D94D", "#F2B24D", "#F2844D",
                  "#F25C6E", "#E35CB4", "#B05CE3", "#7A6BF2", "#4D9CF2", "#4DCFE3"]


def camelot_color(code: Optional[str]) -> str:
    try:
        n = int((code or "")[:-1])
    except ValueError:
        return FAINT
    return CAMELOT_COLORS[(n - 1) % 12]


# ----------------------------------------------------------------------- feuille de style
def check_image(color: str) -> str:
    """1.4.2 (A2-14) : image de la coche des cases cochées (la feuille de style ne sait pas dessiner une coche).
    PNG grand (réduit par Qt, net à 125-200 %), écrit une fois par couleur dans le dossier temporaire ;
    Pillow, pour ne pas dépendre de QApplication ni du module SVG (absent de l'exécutable)."""
    import tempfile
    from pathlib import Path

    folder = Path(tempfile.gettempdir()) / "djsync-ui"
    path = folder / f"check_{color.lstrip('#').lower()}.png"
    if not path.is_file():
        try:
            from PIL import Image, ImageDraw

            big, out = 256, 64
            img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            pts = [(big * 0.24, big * 0.53), (big * 0.43, big * 0.72), (big * 0.77, big * 0.32)]
            width = int(big * 0.13)
            draw.line(pts, fill=_rgb(color) + (255,), width=width, joint="curve")
            for x, y in (pts[0], pts[-1]):                  # bouts arrondis
                draw.ellipse((x - width / 2, y - width / 2, x + width / 2, y + width / 2), fill=_rgb(color) + (255,))
            folder.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            img.resize((out, out), Image.LANCZOS).save(tmp, "PNG")
            tmp.replace(path)
        except (OSError, ImportError, ValueError):
            return ""
    return path.as_posix()


def stylesheet() -> str:
    """Feuille de style de toute l'application (couleurs + marges au zoom courant)."""
    p = px
    rec = CURRENT_STYLE == "recoredbox"
    # coins arrondis : boutons et champs / listes / cartes ; 1.5.0-rc.2 (C295) : droits en reCOREdbox
    r6, r8, r10 = (p(2), 0, p(2)) if rec else (p(6), p(8), p(10))
    hover = mix(ELEV, TEXT, 0.07)
    row_hover = mix(SURFACE, TEXT, 0.045)
    accent_hover = mix(ACCENT, "#FFFFFF", 0.15)
    box_border = mix(FAINT, DIM, 0.55)          # 1.4.2 (A2-14) : case non cochée visible sur fond sombre
    check_png = check_image(ON_ACCENT or BG)    # 1.4.2 (A2-14) : coche dessinée dans la case cochée
    check_rule = f'QCheckBox::indicator:checked, QTreeView::indicator:checked, QListView::indicator:checked {{ image: url("{check_png}"); }}' if check_png else ""
    seg_r = p(2) if rec else p(15)               # 1.5.0-rc.5 (C323) : segments (pilules ; droits en Pro)
    pill_r = p(2) if rec else p(14)
    return f"""
* {{ outline: 0; }}
QWidget {{ background: {BG}; color: {TEXT}; }}
QToolTip {{ background: {ELEV}; color: {TEXT}; border: 1px solid {BORDER}; border-radius: {r6}px; padding: {p(4)}px {p(6)}px; }}
QLabel {{ background: transparent; }}
QLabel[role="title"] {{ font-size: {font_pt(7):.1f}pt; font-weight: 700; }}
QLabel[role="h2"] {{ font-size: {font_pt(2):.1f}pt; font-weight: 600; }}
QLabel[role="dim"] {{ color: {DIM}; }}
QLabel[role="faint"] {{ color: {FAINT}; }}
QLabel[role="section"] {{ color: {FAINT}; font-size: {font_pt(-1.5):.1f}pt; font-weight: 700; }}
QLabel[role="warn"] {{ color: {WARN}; }}
QLabel[role="err"] {{ color: {ERR}; }}
QLabel[role="accent"] {{ color: {ACCENT}; }}
QLabel[role="chip"], QFrame[role="panel"] QLabel[role="chip"] {{ background: {ELEV}; color: {DIM}; border-radius: {p(9)}px; padding: {p(2)}px {p(9)}px; }}
QLabel[role="chip_warn"], QFrame[role="panel"] QLabel[role="chip_warn"] {{ background: {mix(SURFACE, WARN, 0.18)}; color: {WARN}; border-radius: {p(9)}px; padding: {p(2)}px {p(9)}px; }}
QLabel[role="chip_ok"], QFrame[role="panel"] QLabel[role="chip_ok"] {{ background: {ACCENT_DIM}; color: {ACCENT}; border-radius: {p(9)}px; padding: {p(2)}px {p(9)}px; }}
QLabel[role="chip_good"], QFrame[role="panel"] QLabel[role="chip_good"] {{ background: {mix(SURFACE, GOOD, 0.16)}; color: {GOOD}; border-radius: {p(9)}px; padding: {p(2)}px {p(9)}px; }}
QLabel[role="chip_gold"], QFrame[role="panel"] QLabel[role="chip_gold"] {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #8C6A1C, stop:0.45 #F3D27A, stop:0.55 #FFF1BF, stop:1 #B8862B); color: #2B1E05; font-weight: 700; border-radius: {p(9)}px; padding: {p(2)}px {p(9)}px; }}
QLabel[role="chip_silver"], QFrame[role="panel"] QLabel[role="chip_silver"] {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #3F6A98, stop:0.45 #A9CBEF, stop:0.55 #E6F2FF, stop:1 #4F7BAA); color: #0F1B2A; font-weight: 700; border-radius: {p(9)}px; padding: {p(2)}px {p(9)}px; }}
QLabel[role="chip_fair"], QFrame[role="panel"] QLabel[role="chip_fair"] {{ background: {mix(SURFACE, FAIR, 0.16)}; color: {FAIR}; border-radius: {p(9)}px; padding: {p(2)}px {p(9)}px; }}
QLabel[role="chip_bad"], QFrame[role="panel"] QLabel[role="chip_bad"] {{ background: {mix(SURFACE, ERR, 0.16)}; color: {ERR}; border-radius: {p(9)}px; padding: {p(2)}px {p(9)}px; }}
QLabel[role="good"] {{ color: {GOOD}; }}
QLabel[role="fair"] {{ color: {FAIR}; }}
QFrame[role="panel"] {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: {r10}px; }}
QFrame[role="panel"] QLabel, QFrame[role="panel"] QCheckBox, QFrame[role="panel"] QRadioButton {{ background: transparent; }}
QWidget[role="row"] {{ background: transparent; }}
QFrame[role="sidebar"] {{ background: {SURFACE}; border: 0; border-right: 1px solid {BORDER}; }}
QFrame[role="sidebar"] QWidget {{ background: {SURFACE}; }}
QFrame[role="sidebar"] QFrame[role="panel"] {{ background: {ELEV}; border: 0; }}
QFrame[role="sidebar"] QFrame[role="panel"] QWidget {{ background: transparent; }}
QFrame[role="bar"] {{ background: {SURFACE}; border: 0; border-top: 1px solid {BORDER}; }}
QFrame[role="bar"] QWidget {{ background: {SURFACE}; }}
QFrame[role="banner"] {{ background: {ACCENT_DIM}; border: 1px solid {ACCENT}; border-radius: {r8}px; }}
QFrame[role="banner"] QWidget {{ background: transparent; }}
QFrame[role="toast"] {{ background: {ELEV}; border: 1px solid {mix(BORDER, TEXT, 0.12)}; border-radius: {r10}px; }}
QFrame[role="toast"] QLabel {{ background: transparent; }}
QFrame[role="tile"] {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: {r10}px; }}

QLabel[role="card_title"] {{ font-size: {font_pt(3):.1f}pt; font-weight: 700; }}
QLabel[role="row_title"] {{ font-weight: 600; }}
QLabel[role="empty_title"] {{ font-size: {font_pt(3):.1f}pt; font-weight: 700; }}
QLabel[role="row_help"] {{ color: {DIM}; font-size: {font_pt(-1):.1f}pt; }}
QFrame[role="setting_row"] {{ background: transparent; border: 0; }}
QFrame[role="setting_row"][separator="true"] {{ border-top: 1px solid {mix(SURFACE, TEXT, 0.10)}; }}
QWidget[role="segments"] {{ background: {mix(SURFACE, TEXT, 0.08)}; border-radius: {seg_r}px; }}
QPushButton[kind="segment"] {{ background: transparent; border: 1px solid transparent; border-radius: {max(0, seg_r - p(3))}px;
              padding: {p(4)}px {p(14)}px; min-height: {p(18)}px; color: {DIM}; font-weight: 600; }}
QPushButton[kind="segment"]:hover {{ color: {TEXT}; background: {mix(SURFACE, TEXT, 0.06)}; }}
QPushButton[kind="segment"]:checked {{ background: {ACCENT}; color: {ON_ACCENT}; }}
QPushButton[kind="segment"]:focus {{ border-color: {ACCENT}; }}
QPushButton[kind="pill"] {{ border-radius: {pill_r}px; padding: {p(5)}px {p(16)}px; font-weight: 700; }}
QPushButton[kind="pill"]:checked {{ background: {TEXT}; color: {BG}; border-color: {TEXT}; }}
QPushButton[kind="pill_outline"] {{ background: transparent; border: 1px solid {FAINT}; border-radius: {pill_r}px;
              padding: {p(5)}px {p(16)}px; font-weight: 700; }}
QPushButton[kind="pill_outline"]:hover, QPushButton[kind="pill_outline"]:checked {{ border-color: {TEXT}; }}
QFrame[role="drawer"] {{ background: {mix(SURFACE, TEXT, 0.04)}; border: 1px solid {BORDER}; border-radius: {r10}px; }}
QFrame[role="drawer"] QWidget, QFrame[role="drawer"] QLabel {{ background: transparent; }}
QToolButton[kind="swatch"], QToolButton[kind="swatch"]:hover, QToolButton[kind="swatch"]:checked {{ background: transparent;
              border: 0; padding: 0; }}
QToolButton[kind="style_tile"], QToolButton[kind="style_tile"]:checked, QToolButton[kind="style_tile"]:hover {{
              background: transparent; border: 0; }}
QPushButton {{ background: {ELEV}; border: 1px solid {BORDER}; border-radius: {r6}px;
              padding: {p(5)}px {p(12)}px; min-height: {p(18)}px; }}
QPushButton:hover {{ background: {hover}; }}
QPushButton:pressed {{ background: {BORDER}; }}
QPushButton:disabled {{ color: {FAINT}; background: {mix(BG, ELEV, 0.6)}; border-color: {ELEV}; }}
QPushButton[kind="primary"] {{ background: {ACCENT}; color: {ON_ACCENT}; border-color: {ACCENT}; font-weight: 600; }}
QPushButton[kind="primary"]:hover {{ background: {accent_hover}; border-color: {accent_hover}; }}
QPushButton[kind="primary"]:disabled {{ background: {ELEV}; color: {FAINT}; border-color: {ELEV}; }}
QPushButton[kind="danger"] {{ color: {ERR}; }}
QPushButton[segment="first"] {{ border-top-right-radius: 0; border-bottom-right-radius: 0; }}
QPushButton[segment="middle"] {{ border-radius: 0; border-left: 0; }}
QPushButton[segment="last"] {{ border-top-left-radius: 0; border-bottom-left-radius: 0; border-left: 0; }}
QPushButton[shift="true"] {{ padding: {p(3)}px {p(6)}px; }}
QPushButton[kind="danger"]:hover {{ background: {mix(ELEV, ERR, 0.18)}; }}
QPushButton[kind="flat"] {{ background: transparent; border: 0; color: {DIM}; }}
QPushButton[kind="flat"]:hover {{ color: {TEXT}; background: {ELEV}; }}
QPushButton[kind="nav"] {{ background: transparent; border: 0; border-radius: {r8}px;
              text-align: left; padding: {p(8)}px {p(10)}px; color: {DIM}; }}
QPushButton[kind="nav"]:hover {{ color: {TEXT}; background: {ELEV}; }}
QPushButton[kind="nav"]:checked {{ color: {TEXT}; background: {ACCENT_DIM}; font-weight: 600; }}
QPushButton[kind="tab"] {{ background: transparent; border: 0; border-bottom: 2px solid transparent; border-radius: 0;
              padding: {p(6)}px {p(12)}px; color: {DIM}; }}
QPushButton[kind="tab"]:hover {{ color: {TEXT}; }}
QPushButton[kind="tab"]:checked {{ color: {TEXT}; border-bottom-color: {ACCENT}; font-weight: 600; }}
QPushButton[kind="tile"] {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: {r10}px;
              padding: {p(12)}px {p(14)}px; text-align: left; font-weight: 600; }}
QPushButton[kind="tile"]:hover {{ border-color: {ACCENT}; background: {mix(SURFACE, ACCENT, 0.06)}; }}
QPushButton[kind="tile"]:checked {{ border: 2px solid {ACCENT}; background: {mix(SURFACE, ACCENT, 0.14)}; }}
QPushButton[kind="live"] {{ background: {mix(SURFACE, ACCENT, 0.14)}; border: 1px solid {ACCENT}; color: {TEXT};
              font-weight: 600; }}
QPushButton[kind="live"]:hover {{ background: {mix(SURFACE, ACCENT, 0.24)}; }}
QPushButton[kind="live_tile"] {{ background: {mix(SURFACE, ACCENT, 0.12)}; border: 2px solid {ACCENT};
              border-radius: {r10}px; padding: {p(14)}px {p(16)}px; text-align: left; }}
QPushButton[kind="live_tile"]:hover {{ background: {mix(SURFACE, ACCENT, 0.2)}; }}
QToolButton {{ background: transparent; border: 1px solid transparent; border-radius: {r6}px; padding: {p(4)}px; }}
QToolButton:hover {{ background: {ELEV}; }}
QToolButton:checked {{ background: {ACCENT_DIM}; border-color: {ACCENT}; }}
QToolButton:disabled {{ background: transparent; }}
QToolButton::menu-indicator {{ image: none; }}
QPushButton:focus, QToolButton:focus {{ border-color: {ACCENT}; }}
QPushButton[kind="primary"]:focus {{ border-color: {TEXT}; }}
QCheckBox::indicator:focus, QRadioButton::indicator:focus {{ border-color: {ACCENT}; }}

QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {{ background: {SURFACE}; border: 1px solid {BORDER};
              border-radius: {r6}px; padding: {p(5)}px {p(8)}px; selection-background-color: {ACCENT_DIM}; }}
QLineEdit:hover, QComboBox:hover {{ border-color: {mix(BORDER, TEXT, 0.15)}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QLineEdit[role="big"], QPlainTextEdit[role="big"] {{ padding: {p(9)}px {p(10)}px; font-size: {font_pt(1.5):.1f}pt; border-radius: {r8}px; }}
QComboBox::drop-down {{ border: 0; width: {p(20)}px; }}
QComboBox QAbstractItemView {{ background: {ELEV}; border: 1px solid {BORDER}; selection-background-color: {ACCENT_DIM}; padding: {p(4)}px; }}
QCheckBox, QRadioButton {{ background: transparent; spacing: {p(8)}px; }}
QCheckBox::indicator, QRadioButton::indicator, QTreeView::indicator, QListView::indicator {{ width: {p(15)}px; height: {p(15)}px; border: 1px solid {box_border};
              background: {SURFACE}; border-radius: {p(4)}px; }}
QRadioButton::indicator {{ border-radius: {(p(15) + 2) // 2}px; }}
QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: {ACCENT}; }}
QCheckBox::indicator:checked, QRadioButton::indicator:checked, QTreeView::indicator:checked, QListView::indicator:checked,
QTreeView::indicator:indeterminate {{ background: {ACCENT}; border-color: {ACCENT}; }}
{check_rule}

QTableView, QTreeWidget, QListWidget {{ background: {SURFACE}; alternate-background-color: {mix(SURFACE, BG, 0.35)};
              border: 1px solid {BORDER}; border-radius: {r8}px; gridline-color: transparent;
              selection-background-color: {SELECT}; selection-color: {TEXT}; }}
/* 1.4.4 (B118): no item rule for the track table (it paints its cells itself: smooth scrolling) */
QTreeWidget::item:hover, QListWidget::item:hover {{ background: {row_hover}; }}
QTreeWidget::item:selected, QListWidget::item:selected {{ background: {SELECT}; color: {TEXT}; }}
/* 1.4.3-rc.2 (B114): one continuous, square highlight per row (each column and the arrow area were rounded apart);
   rounded "pills" only for lone items (Settings sections, menus) */
QTreeWidget::item, QListWidget::item {{ padding: {p(4)}px {p(4)}px; border-radius: 0; }}
QListWidget#settingsSections::item {{ border-radius: {r6}px; }}
QTreeWidget, QListWidget {{ padding: {p(4)}px; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: {SURFACE}; color: {FAINT}; border: 0; border-bottom: 1px solid {BORDER};
              padding: {p(6)}px {p(8)}px; font-weight: 600; font-size: {font_pt(-1):.1f}pt; }}
/* 1.3.1-rc.2 (C99): a thin line between columns shows where to grab a border */
QHeaderView::section:horizontal {{ border-right: 1px solid {BORDER}; }}
QHeaderView::section:horizontal:hover {{ border-right: 1px solid {FAINT}; }}
QHeaderView::section:hover {{ color: {TEXT}; }}
/* 1.4.0-rc.4 (B80): header corners follow the rounded frame */
QHeaderView::section:horizontal:first {{ border-top-left-radius: {max(0, r8 - 1)}px; }}
QHeaderView::section:horizontal:last {{ border-top-right-radius: {max(0, r8 - 1)}px; }}
QTableCornerButton::section {{ background: {SURFACE}; border: 0; }}

QProgressBar {{ background: {BORDER}; border: 0; border-radius: {p(3)}px; max-height: {p(6)}px; min-height: {p(6)}px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: {p(3)}px; }}
QSlider::groove:horizontal {{ height: {p(4)}px; background: {BORDER}; border-radius: {p(2)}px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: {p(2)}px; }}
QSlider::handle:horizontal {{ width: {p(12)}px; margin: -{p(4)}px 0; background: {TEXT}; border-radius: {min(p(12), 3 * p(4)) // 2}px; }}
QSlider::handle:horizontal:hover {{ background: {ACCENT}; }}
QScrollBar:vertical {{ background: transparent; width: {p(10)}px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: {p(10)}px; margin: 0; }}
QScrollBar::handle {{ background: {BORDER}; min-height: {p(24)}px; min-width: {p(24)}px; border-radius: {p(3)}px; margin: {p(2)}px; }}
QScrollBar::handle:hover {{ background: {FAINT}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ width: 0; height: 0; background: none; }}
QScrollArea {{ border: 0; background: transparent; }}
QMenu {{ background: {ELEV}; border: 1px solid {BORDER}; border-radius: {r8}px; padding: {p(4)}px; }}
QMenu::item {{ padding: {p(6)}px {p(18)}px {p(6)}px {p(10)}px; background: transparent; border-radius: {r6}px; }}
QMenu::item:selected {{ background: {ACCENT_DIM}; }}
QMenu::item:disabled {{ color: {FAINT}; }}
QMenu::icon {{ padding-left: {p(8)}px; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: {p(4)}px {p(6)}px; }}
QTabWidget::pane {{ border: 1px solid {BORDER}; border-radius: {r8}px; top: -1px; }}
QTabBar::tab {{ background: transparent; color: {DIM}; padding: {p(6)}px {p(14)}px; border: 0;
              border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom: 2px solid {ACCENT}; }}
QTabBar::tab:hover {{ color: {TEXT}; }}
QSplitter::handle {{ background: transparent; }}
QDialog {{ background: {BG}; }}
QToolButton[kind="primary"], QFrame[role="bar"] QToolButton[kind="primary"] {{ background: {ACCENT}; border-color: {ACCENT};
              border-radius: {p(34) // 2}px; }}
QToolButton[kind="primary"]:hover, QFrame[role="bar"] QToolButton[kind="primary"]:hover {{ background: {accent_hover}; }}
""" + (_recoredbox_rules() if rec else _ios_rules() if CURRENT_STYLE == "ios"
       else _vintage_rules() if CURRENT_STYLE == "vintage" else "")     # Vibe (C301) : la feuille de base seule


def rec_colors() -> dict:
    """1.5.0-rc.2 (C295) ; 1.5.0-rc.3 (C297) : teintes propres au style reCOREdbox, tirées du fond choisi (avec le
    gris Rekordbox : volet #111, barres #1B1B1B, en-têtes #262626, lignes #151515 / #1C1C1C, traits #262626,
    boutons #2B2B2B bord #3A3A3A). Le style ne choisit pas les couleurs : il les dispose comme Rekordbox."""
    dark = luminance(BG) < 0.5
    shade = "#000000"
    return {
        "browser": mix(BG, SURFACE, 0.3) if dark else mix(SURFACE, shade, 0.03),         # volet, arborescence
        "field": mix(BG, shade, 0.35) if dark else "#FFFFFF",                              # champs creusés
        "head": ELEV if dark else mix(ELEV, SURFACE, 0.35),                                # en-têtes de colonnes
        "grid": ELEV if dark else mix(SURFACE, BORDER, 0.55),                              # traits entre colonnes
        "alt": mix(SURFACE, TEXT, 0.036) if dark else mix(SURFACE, shade, 0.03),          # ligne alternée
        "bar": mix(SURFACE, ELEV, 0.3) if dark else mix(BG, shade, 0.05),                  # barres, lecteur
        "button": mix(ELEV, TEXT, 0.03) if dark else mix(ELEV, SURFACE, 0.25),
        "button_border": BORDER,
    }


def folder_color() -> str:
    """1.5.0-rc.3 (C297) : dossiers de l'arborescence en orange (Rekordbox) ; ailleurs : couleur normale ("")."""
    return "#E8A33D" if CURRENT_STYLE == "recoredbox" else ""


def loaded_color() -> str:
    """1.5.0-rc.3 (C297) : couleur du son chargé dans le lecteur (ligne de la table) : vert en reCOREdbox."""
    return LOADED if CURRENT_STYLE == "recoredbox" else accent_text()


def nav_active_icon() -> str:
    """1.5.0-rc.3 : couleur de l'icône de l'entrée active du volet : posée sur la couleur pleine (reCOREdbox, iOS,
    Vintage), elle prend la couleur du texte de cette entrée ; Vibe garde l'icône dans la couleur choisie."""
    if CURRENT_STYLE == "ios":                     # 1.5.0-rc.5 (C314) : entrée active en blanc sur gris, sans couleur pleine
        return TEXT
    return ACCENT if CURRENT_STYLE == "vibe" else (on_color(ACCENT) if CURRENT_STYLE == "vintage" else ON_ACCENT)


def play_icon() -> str:
    """1.5.0-rc.5 (C314) : couleur de l'icône du bouton Lecture (Liquid : bouton blanc, icône noire)."""
    return BG if CURRENT_STYLE == "ios" else ON_ACCENT


def selected_icon() -> str:
    """1.5.0-rc.3 : couleur d'une icône de liste sur une ligne sélectionnée (sélection pleine : texte de la
    sélection ; ailleurs : la couleur choisie)."""
    return {"recoredbox": SELECT_TEXT, "vintage": on_color(ACCENT)}.get(CURRENT_STYLE, ACCENT)


def play_size() -> int:
    """1.5.0-rc.3 (C299, C300) : diamètre du bouton Lecture (pixels à 100 %) : bille de verre plus grosse en
    Vintage, 34 en Liquid depuis la rc.7 (C332, lecteur moins haut)."""
    return {"ios": 34, "vintage": 40}.get(CURRENT_STYLE, 34)


def _recoredbox_rules() -> str:
    """1.5.0 (C267) ; 1.5.0-rc.2 (C295) ; 1.5.0-rc.3 (C297) : style reCOREdbox, le look de Rekordbox 6/7 (navigateur
    des modes Export et Performance), ajouté après la feuille commune. Disposition de DJSync gardée. Angles droits,
    texte de 11 px (Arial), lignes de 17 px, traits de colonnes, en-têtes gris, sélection pleine de la couleur choisie
    (bleu Rekordbox proposé), entrée active du volet en bleu plein, petits boutons gris carrés, champs creusés,
    lecteur en bandeau sombre."""
    p = px
    c = rec_colors()
    hover = mix(c["button"], TEXT, 0.08)
    small = f"{font_pt(-0.5):.1f}pt"
    chip = f"border-radius: {p(2)}px; padding: {p(1)}px {p(6)}px;"
    return f"""
QLabel[role="title"] {{ font-size: {font_pt(4):.1f}pt; font-weight: 700; }}
QLabel[role="h2"] {{ font-size: {font_pt(1.5):.1f}pt; font-weight: 700; }}
QLabel[role="section"] {{ font-size: {font_pt(-1.5):.1f}pt; color: {DIM}; }}
QLabel[role="chip"], QFrame[role="panel"] QLabel[role="chip"], QLabel[role="chip_warn"], QFrame[role="panel"] QLabel[role="chip_warn"],
QLabel[role="chip_ok"], QFrame[role="panel"] QLabel[role="chip_ok"], QLabel[role="chip_good"], QFrame[role="panel"] QLabel[role="chip_good"],
QLabel[role="chip_gold"], QFrame[role="panel"] QLabel[role="chip_gold"], QLabel[role="chip_silver"], QFrame[role="panel"] QLabel[role="chip_silver"],
QLabel[role="chip_fair"], QFrame[role="panel"] QLabel[role="chip_fair"], QLabel[role="chip_bad"], QFrame[role="panel"] QLabel[role="chip_bad"] {{ {chip} }}
QFrame[role="panel"] {{ border-radius: 0; }}
QFrame[role="tile"] {{ border-radius: 0; }}
QFrame[role="toast"] {{ border-radius: {p(2)}px; }}
QFrame[role="banner"] {{ border-radius: 0; border-width: 0 0 0 {p(3)}px; }}

QFrame[role="sidebar"] {{ background: {c["browser"]}; border-right: 1px solid {c["button_border"]}; }}
QFrame[role="sidebar"] QWidget {{ background: {c["browser"]}; }}
QFrame[role="sidebar"] QFrame[role="panel"] {{ background: {SURFACE}; border: 0; border-top: 1px solid {c["button_border"]}; }}
QPushButton[kind="nav"], QFrame[role="sidebar"] QPushButton[kind="nav"] {{ background: transparent; border: 0;
              border-radius: 0; padding: {p(3)}px {p(8)}px; color: {TEXT}; min-height: {p(nav_icon())}px; }}
QPushButton[kind="nav"]:hover, QFrame[role="sidebar"] QPushButton[kind="nav"]:hover {{ background: {mix(c["browser"], TEXT, 0.06)}; color: {TEXT}; }}
QPushButton[kind="nav"]:checked, QFrame[role="sidebar"] QPushButton[kind="nav"]:checked {{ background: {ACCENT};
              color: {ON_ACCENT}; font-weight: 400; }}

QFrame[role="bar"] {{ background: {c["bar"]}; border-top: 1px solid {c["button_border"]}; }}
QFrame[role="bar"] QWidget {{ background: {c["bar"]}; }}

QPushButton {{ background: {c["button"]}; border: 1px solid {c["button_border"]}; border-radius: {p(2)}px;
              padding: {p(2)}px {p(8)}px; min-height: {p(14)}px; }}
QPushButton:hover {{ background: {hover}; }}
QPushButton:pressed {{ background: {BORDER}; }}
QPushButton[kind="primary"] {{ background: {ACCENT}; color: {ON_ACCENT}; border-color: {ACCENT}; font-weight: 400; }}
QPushButton[kind="flat"] {{ background: transparent; border: 0; }}
QPushButton[kind="flat"]:hover {{ background: {c["button"]}; }}
QPushButton[kind="tab"] {{ padding: {p(3)}px {p(10)}px; border-bottom: {p(2)}px solid transparent; }}
QPushButton[kind="tab"]:checked {{ background: {mix(SURFACE, TEXT, 0.05)}; border-bottom-color: {ACCENT}; }}
QPushButton[kind="tile"] {{ border-radius: 0; padding: {p(8)}px {p(10)}px; background: {SURFACE}; }}
QPushButton[kind="live_tile"] {{ border-radius: 0; border-width: 1px 1px 1px {p(4)}px; padding: {p(10)}px {p(12)}px; }}
QToolButton {{ border-radius: {p(2)}px; padding: {p(3)}px; }}
QToolButton:checked {{ background: {mix(SURFACE, ACCENT, 0.35)}; border-color: {ACCENT}; }}
QToolButton[kind="primary"], QFrame[role="bar"] QToolButton[kind="primary"] {{ border-radius: {p(3)}px; }}

QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {{ background: {c["field"]}; border: 1px solid {c["button_border"]};
              border-radius: {p(2)}px; padding: {p(2)}px {p(6)}px; }}
QLineEdit[role="big"], QPlainTextEdit[role="big"] {{ padding: {p(6)}px {p(8)}px; font-size: {font_pt(1):.1f}pt; border-radius: {p(2)}px; }}
QComboBox QAbstractItemView {{ border-radius: 0; }}
QCheckBox::indicator, QRadioButton::indicator {{ border-radius: {p(1)}px; width: {p(12)}px; height: {p(12)}px; }}
QRadioButton::indicator {{ border-radius: {(p(12) + 2) // 2}px; }}

QTableView, QTreeWidget, QListWidget {{ border-radius: 0; alternate-background-color: {c["alt"]};
              border: 1px solid {c["button_border"]}; selection-color: {SELECT_TEXT}; }}
QTreeWidget, QListWidget {{ background: {c["browser"]}; }}
QTreeWidget::item, QListWidget::item {{ padding: {p(1)}px {p(4)}px; }}
QTreeWidget::item:selected, QListWidget::item:selected {{ background: {SELECT}; color: {SELECT_TEXT}; }}
QTreeWidget::branch:selected {{ background: {SELECT}; }}
QTreeWidget, QListWidget {{ padding: {p(1)}px; }}
QListWidget#settingsSections::item {{ border-radius: 0; }}
QHeaderView::section {{ background: {c["head"]}; color: {DIM}; border: 0; border-bottom: 1px solid {c["button_border"]};
              padding: {p(2)}px {p(5)}px; font-weight: 400; font-size: {small}; }}
QHeaderView::section:horizontal {{ border-right: 1px solid {c["browser"]}; }}
QHeaderView::section:horizontal:first, QHeaderView::section:horizontal:last {{ border-radius: 0; }}
QTableCornerButton::section {{ background: {c["head"]}; }}

QProgressBar {{ border-radius: 0; max-height: {p(4)}px; min-height: {p(4)}px; }}
QProgressBar::chunk {{ border-radius: 0; }}
QSlider::groove:horizontal {{ border-radius: 0; height: {p(3)}px; }}
QSlider::sub-page:horizontal {{ border-radius: 0; }}
QSlider::handle:horizontal {{ border-radius: {p(1)}px; width: {p(8)}px; }}
QScrollBar:vertical {{ width: {p(8)}px; }}
QScrollBar:horizontal {{ height: {p(8)}px; }}
QScrollBar::handle {{ border-radius: 0; margin: {p(1)}px; }}
QMenu {{ border-radius: 0; padding: {p(2)}px; }}
QMenu::item {{ border-radius: 0; padding: {p(3)}px {p(16)}px {p(3)}px {p(8)}px; }}
QMenu::item:selected {{ background: {SELECT}; color: {SELECT_TEXT}; }}
QTabWidget::pane {{ border-radius: 0; }}
QTabBar::tab {{ padding: {p(3)}px {p(10)}px; }}
"""


def liquid_colors() -> dict:
    """1.5.0-rc.5 (C314) : teintes du style Liquid tirées du fond choisi : volet (noir en sombre), cartes et cartes
    éclairées, pilules, contours, fondu de la couleur choisie en haut de page (`fade`)."""
    dark = luminance(BG) < 0.5
    side = mix(BG, "#000000", 0.85) if dark else mix(BG, "#000000", 0.05)
    return {
        "dark": dark,
        "side": side,
        "side_card": mix(side, TEXT, 0.07 if dark else 0.03),
        "nav_on": mix(side, TEXT, 0.14 if dark else 0.08),
        "card": SURFACE,
        "card_hover": ELEV,
        "chip": mix(BG, TEXT, 0.10 if dark else 0.07),
        "chip_hover": mix(BG, TEXT, 0.16 if dark else 0.11),
        "outline": FAINT,
        "row_hover": mix(BG, TEXT, 0.08 if dark else 0.05),
        "row_sel": mix(BG, TEXT, 0.15 if dark else 0.10),
        "fade": BG if CURRENT_BRIGHTNESS == "oled" else mix(BG, ACCENT, 0.55 if dark else 0.25),   # B160 : noir pur
        "glass": "255, 255, 255" if dark else "0, 0, 0",
    }


def accent_text() -> str:
    """1.5.0-rc.7 (C339) : couleur choisie pour un texte ou une petite icône ; en Liquid, éclaircie (ou foncée en clair)
    pour rester lisible sur un fond de la même teinte."""
    if CURRENT_STYLE != "ios":
        return ACCENT
    return mix(ACCENT, "#FFFFFF", 0.48) if luminance(BG) < 0.5 else mix(ACCENT, "#000000", 0.22)


def faint_text() -> str:
    """1.5.0-rc.7 (C339) : texte très discret (compteurs), un peu plus clair sur le verre."""
    return mix(FAINT, TEXT, 0.35) if CURRENT_STYLE == "ios" else FAINT


def glass_css() -> dict:
    """1.5.0-rc.7 (C339) : matières de verre du style Liquid (valeurs de feuille de style) : presque pas de teinte, un
    liseré plus clair en haut. Le fond (ui/liquid.py, `wallpaper`) est déjà doux : rien à flouter derrière les cartes."""
    dark = luminance(BG) < 0.5
    v = "255, 255, 255"

    def grad(top: float, bottom: float) -> str:
        return f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba({v}, {top}), stop:1 rgba({v}, {bottom}))"

    if dark:
        line, edge = f"rgba({v}, 0.16)", f"rgba({v}, 0.46)"
        return {
            "card": grad(0.06, 0.012), "card_hover": grad(0.12, 0.05), "btn": grad(0.11, 0.03),
            "btn_hover": grad(0.20, 0.09), "field": f"rgba({v}, 0.05)", "field_hover": f"rgba({v}, 0.10)",
            "nav_on": grad(0.17, 0.07), "list": f"rgba({v}, 0.012)",
            "rim": f"border: 1px solid {line}; border-top-color: {edge};", "line": line, "popup": 0.24,
        }
    line, edge = "rgba(0, 0, 0, 0.10)", f"rgba({v}, 0.95)"
    return {
        "card": grad(0.44, 0.18), "card_hover": grad(0.66, 0.40), "btn": grad(0.62, 0.28),
        "btn_hover": grad(0.95, 0.70), "field": f"rgba({v}, 0.50)", "field_hover": f"rgba({v}, 0.72)",
        "nav_on": grad(0.90, 0.60), "list": f"rgba({v}, 0.30)",
        "rim": f"border: 1px solid {line}; border-top-color: {edge};", "line": line, "popup": 0.34,
    }


def fade_height() -> int:
    """1.5.0-rc.5 (C314) : hauteur du fondu de la couleur choisie en haut des pages (Liquid)."""
    return px(340)


def _ios_rules() -> str:
    """1.5.0-rc.7 (C339) : volet, cartes, boutons, champs et listes en verre très transparent (`glass_css`).
    1.5.0-rc.7 (C332) : texte 9 pt, lignes ×2,0, lecteur moins haut. 1.5.0-rc.6 (C325) : plus petit et plus fin (texte 9,5 pt, titres moins grands, graisses 700 / 600 au lieu de
    800 / 700, marges ×1,0, lignes ×2,2). 1.5.0-rc.5 (C314) : Liquid façon moodboard rc.5 (validé le 11/12) : fond #121212, volet noir, cartes #181818
    qui s'éclairent au survol, gros titres gras, boutons en pilule (pleins de la couleur choisie ou contour gris),
    fondu de la couleur choisie en haut des pages (ui/liquid.py), puces et segments en pilule, verre sur le lecteur,
    le haut des pages et les en-têtes de colonnes. La disposition ne change pas (règle des styles)."""
    p = px
    c = liquid_colors()
    v = glass_css()
    g = c["glass"]
    pill = p(14)            # Qt ignore un arrondi plus grand que la demi-hauteur : pilule sûre jusqu'à ≈ 28 px
    return f"""
QLabel[role="title"] {{ font-size: {font_pt(11):.1f}pt; font-weight: 700; }}
QLabel[role="h2"] {{ font-size: {font_pt(3):.1f}pt; font-weight: 700; }}
QLabel[role="card_title"] {{ font-size: {font_pt(3.5):.1f}pt; font-weight: 700; }}
QLabel[role="row_title"] {{ font-weight: 600; }}
QLabel[role="empty_title"] {{ font-size: {font_pt(5):.1f}pt; font-weight: 700; }}
QLabel[role="section"] {{ font-size: {font_pt(-1.5):.1f}pt; font-weight: 700; color: {DIM}; }}
QWidget[liquidClear="true"], QStackedWidget[liquidClear="true"], QScrollArea[liquidClear="true"],
QFrame[liquidClear="true"], QSplitter[liquidClear="true"] {{ background: transparent; }}
QFrame[role="panel"], QFrame[role="tile"] {{ background: {v["card"]}; {v["rim"]} border-radius: {p(14)}px; }}
QFrame[role="panel"][hoverlit="true"]:hover {{ background: {v["card_hover"]}; }}
QFrame[role="toast"] {{ background: {rgba(ELEV, 0.84)}; border-radius: {p(14)}px; {v["rim"]} }}
QFrame[role="banner"] {{ border-radius: {p(8)}px; }}
QFrame[role="sidebar"] {{ background: transparent; border: 0; }}
QFrame[role="sidebar"] QWidget {{ background: transparent; }}
QFrame[role="sidebar"] QFrame[role="panel"] {{ background: {v["card"]}; {v["rim"]} border-radius: {p(10)}px; }}
QPushButton[kind="nav"], QFrame[role="sidebar"] QPushButton[kind="nav"] {{ border-radius: {p(10)}px; border: 1px solid transparent; padding: {p(9)}px {p(11)}px;
              color: {DIM}; font-weight: 600; }}
QPushButton[kind="nav"]:hover, QFrame[role="sidebar"] QPushButton[kind="nav"]:hover {{ background: transparent; color: {TEXT}; }}
QPushButton[kind="nav"]:checked, QFrame[role="sidebar"] QPushButton[kind="nav"]:checked {{ background: {v["nav_on"]}; color: {TEXT};
              {v["rim"]} font-weight: 600; }}
QFrame[role="bar"] {{ background: transparent; border: 0; }}
QFrame[role="bar"] QWidget {{ background: transparent; }}

QPushButton {{ background: {v["btn"]}; {v["rim"]} border-radius: {pill}px;
              padding: {p(5)}px {p(16)}px; min-height: {p(18)}px; font-weight: 600; color: {TEXT}; }}
QPushButton:hover {{ background: {v["btn_hover"]}; }}
QPushButton:pressed {{ background: {c["chip"]}; }}
QPushButton:disabled {{ background: transparent; color: {FAINT}; border: 1px solid {v["line"]}; }}
QPushButton[kind="primary"] {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {rgba(mix(ACCENT, "#FFFFFF", 0.10), 0.95)},
              stop:1 {rgba(ACCENT, 0.80)}); border: 1px solid {rgba(mix(ACCENT, "#FFFFFF", 0.25), 0.8)}; border-top-color: {rgba(mix(ACCENT, "#FFFFFF", 0.6), 0.9)}; color: {ON_ACCENT}; }}
QPushButton[kind="primary"]:hover {{ background: {mix(ACCENT, "#FFFFFF", 0.12)}; border-color: {mix(ACCENT, "#FFFFFF", 0.12)}; }}
QPushButton[kind="primary"]:disabled {{ background: {v["field"]}; border: 1px solid {v["line"]}; color: {faint_text()}; }}
QPushButton[kind="danger"] {{ color: {ERR}; }}
QPushButton[kind="flat"] {{ background: transparent; border: 0; color: {DIM}; font-weight: 600; }}
QPushButton[kind="flat"]:hover {{ background: transparent; color: {TEXT}; }}
QPushButton[kind="tab"] {{ background: {v["btn"]}; {v["rim"]} border-radius: {pill}px; padding: {p(5)}px {p(14)}px;
              color: {TEXT}; font-weight: 600; }}
QPushButton[kind="tab"]:hover {{ background: {v["btn_hover"]}; }}
QPushButton[kind="tab"]:checked {{ background: {TEXT}; color: {BG}; font-weight: 600; border: 1px solid {TEXT}; }}
QPushButton[kind="tile"] {{ background: {v["card"]}; {v["rim"]} border-radius: {p(14)}px; padding: {p(9)}px {p(14)}px;
              font-weight: 600; }}
QPushButton[kind="tile"]:hover {{ background: {v["card_hover"]}; }}
QPushButton[kind="tile"]:checked {{ background: {v["card_hover"]}; border: 2px solid {ACCENT}; }}
QToolButton[kind="tile"] {{ background: {v["btn"]}; border: 2px solid transparent; border-radius: {pill}px;
              padding: {p(5)}px {p(12)}px; font-weight: 600; }}
QToolButton[kind="tile"]:hover {{ background: {v["btn_hover"]}; }}
QToolButton[kind="tile"]:checked {{ background: {v["btn_hover"]}; border: 2px solid {ACCENT}; }}
QPushButton[kind="live_tile"] {{ background: {v["card"]}; {v["rim"]} border-radius: {p(14)}px; padding: {p(18)}px {p(20)}px; }}
QPushButton[kind="live_tile"]:hover {{ background: {v["card_hover"]}; }}
QPushButton[kind="live"] {{ background: {ACCENT}; border: 0; color: {ON_ACCENT}; }}
QPushButton[kind="chip"] {{ background: {v["btn"]}; {v["rim"]} border-radius: {pill}px; padding: {p(7)}px {p(16)}px;
              font-weight: 600; }}
QPushButton[kind="chip"]:hover {{ background: {v["btn_hover"]}; }}
QPushButton[kind="segment"] {{ background: transparent; border: 0; border-radius: {p(12)}px; color: {mix(TEXT, BG, 0.12)}; }}
QPushButton[kind="segment"]:hover {{ background: {v["field_hover"]}; color: {TEXT}; }}
QPushButton[kind="segment"]:checked {{ background: {TEXT}; color: {BG}; font-weight: 600; }}
QWidget[role="segments"] {{ background: {v["field"]}; border-radius: {p(15)}px; }}
QPushButton[kind="pill"] {{ background: {TEXT}; color: {BG}; border: 0; }}
QPushButton[kind="pill"]:hover {{ background: {mix(TEXT, BG, 0.1)}; }}
QFrame[role="drawer"] {{ background: {v["card"]}; {v["rim"]} border-radius: {p(10)}px; }}
QFrame[role="setting_row"][separator="true"] {{ border-top: 1px solid {v["line"]}; }}
QToolButton {{ border-radius: {p(16)}px; border: 0; }}
QToolButton:hover {{ background: {v["field_hover"]}; }}
QToolButton:checked {{ background: {v["btn_hover"]}; border: 0; }}
QToolButton[kind="primary"], QFrame[role="bar"] QToolButton[kind="primary"] {{ background: {TEXT}; border: 0;
              border-radius: {p(play_size()) // 2}px; }}
QToolButton[kind="primary"]:hover, QFrame[role="bar"] QToolButton[kind="primary"]:hover {{ background: {mix(TEXT, BG, 0.08)}; }}

QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {{ background: {v["field"]}; border: 1px solid {v["line"]};
              border-radius: {p(6)}px; padding: {p(6)}px {p(10)}px; }}
QLineEdit {{ border-radius: {pill}px; padding: {p(6)}px {p(14)}px; }}
QLineEdit:hover, QComboBox:hover, QPlainTextEdit:hover {{ background: {v["field_hover"]}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border: 1px solid {TEXT}; }}
QLineEdit[role="big"] {{ border-radius: {p(19)}px; padding: {p(11)}px {p(20)}px; background: rgba({g}, 0.10);
              border: 1px solid rgba({g}, 0.16); }}
QPlainTextEdit[role="big"] {{ border-radius: {p(10)}px; }}
QComboBox QAbstractItemView {{ border-radius: {p(12)}px; background: {rgba(ELEV, v["popup"] + 0.08)}; {v["rim"]} }}
QCheckBox::indicator, QTreeView::indicator, QListView::indicator {{ border-radius: {p(4)}px; background: {v["field"]}; border: 1px solid {mix(BG, TEXT, 0.55)}; }}
QCheckBox::indicator:checked, QTreeView::indicator:checked, QListView::indicator:checked, QTreeView::indicator:indeterminate {{ background: {ACCENT}; border-color: {accent_text()}; }}

QTableView {{ background: {v["list"]}; {v["rim"]} border-radius: {p(12)}px; alternate-background-color: transparent; }}
QTreeWidget, QListWidget {{ background: {v["list"]}; border: 0; border-radius: {p(12)}px; alternate-background-color: transparent;
              padding: {p(4)}px; }}
QTreeWidget::item, QListWidget::item {{ padding: {p(7)}px {p(8)}px; border-radius: {p(6)}px; }}
QTreeWidget::item:hover, QListWidget::item:hover {{ background: {v["field_hover"]}; }}
QTreeWidget::item:selected, QListWidget::item:selected {{ background: {v["nav_on"]}; color: {TEXT}; }}
QTreeWidget::item, QTreeWidget::item:selected {{ border-radius: 0; }}
QTreeWidget::branch:selected {{ background: {v["nav_on"]}; }}
QListWidget#settingsSections::item {{ border-radius: {p(6)}px; font-weight: 600; color: {DIM}; }}
QListWidget#settingsSections::item:selected {{ background: {v["nav_on"]}; color: {TEXT}; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba({g}, 0.07), stop:1 rgba({g}, 0.03));
              color: {DIM}; border: 0; border-bottom: 1px solid rgba({g}, 0.12); padding: {p(8)}px {p(10)}px; font-weight: 600;
              font-size: {font_pt(-1.5):.1f}pt; }}
QHeaderView::section:horizontal {{ border-right: 0; }}
QHeaderView::section:horizontal:hover {{ border-right: 0; color: {TEXT}; }}
QHeaderView::section:horizontal:first, QHeaderView::section:horizontal:last {{ border-radius: 0; }}
QTableCornerButton::section {{ background: transparent; }}

QProgressBar {{ background: rgba({g}, 0.20); border-radius: {p(2)}px; max-height: {p(4)}px; min-height: {p(4)}px; }}
QProgressBar::chunk {{ border-radius: {p(2)}px; }}
QSlider::groove:horizontal {{ height: {p(4)}px; border-radius: {p(2)}px; background: rgba({g}, 0.25); }}
QSlider::sub-page:horizontal {{ background: {TEXT}; border-radius: {p(2)}px; }}
QSlider::sub-page:horizontal:hover {{ background: {ACCENT}; }}
QSlider::handle:horizontal {{ width: {p(12)}px; margin: -{p(4)}px 0; border-radius: {p(6)}px; background: {TEXT}; border: 0; }}
QSlider::handle:horizontal:hover {{ background: {TEXT}; }}
QWidget#qt_scrollarea_vcontainer, QWidget#qt_scrollarea_hcontainer, QAbstractScrollArea::corner {{ background: transparent; }}
QLabel[role="chip"], QFrame[role="panel"] QLabel[role="chip"] {{ background: {v["field_hover"]}; }}
QLabel[role="chip_ok"], QFrame[role="panel"] QLabel[role="chip_ok"] {{ background: {rgba(ACCENT, 0.28)}; color: {accent_text()}; }}
QLabel[role="chip_warn"], QFrame[role="panel"] QLabel[role="chip_warn"] {{ background: {rgba(WARN, 0.18)}; }}
QLabel[role="accent"] {{ color: {accent_text()}; }}
QLabel[role="faint"] {{ color: {faint_text()}; }}
QScrollBar:vertical {{ width: {p(10)}px; }}
QScrollBar:horizontal {{ height: {p(10)}px; }}
QScrollBar::handle {{ border-radius: {p(2)}px; background: rgba({g}, 0.28); margin: {p(2)}px; }}
QScrollBar::handle:hover {{ background: rgba({g}, 0.50); }}
QMenu {{ background: {rgba(ELEV, v["popup"])}; border-radius: {p(12)}px; {v["rim"]} padding: {p(4)}px; }}
QMenu::item {{ border-radius: {p(8)}px; padding: {p(8)}px {p(20)}px {p(8)}px {p(12)}px; }}
QMenu::item:selected {{ background: rgba({g}, 0.14); color: {TEXT}; }}
QToolTip {{ border-radius: {p(10)}px; background: {rgba(ELEV, v["popup"] + 0.15)}; {v["rim"]} }}
QStackedWidget QDialog {{ background: transparent; }}
QTabBar {{ background: transparent; }}
QDialog .QWidget, QDialog .QFrame, QDialog .QStackedWidget, QDialog .QScrollArea, QDialog .QSplitter {{ background: transparent; }}
QTabWidget::pane {{ border: 0; border-radius: {p(10)}px; background: transparent; }}
QTabBar::tab {{ background: {v["btn"]}; color: {TEXT}; border-radius: {pill}px; padding: {p(5)}px {p(14)}px; border: 0;
              margin-right: {p(6)}px; font-weight: 600; }}
QTabBar::tab:hover {{ background: {v["btn_hover"]}; }}
QTabBar::tab:selected {{ background: {TEXT}; color: {BG}; border: 0; font-weight: 600; }}
"""


def metal_image(color: str) -> str:
    """1.5.0-rc.3 (C300) : texture de métal brossé (stries horizontales fines) dans la teinte `color`, écrite une fois
    par couleur dans le dossier temporaire (comme `check_image`) ; "" si Pillow manque."""
    import random
    import tempfile
    from pathlib import Path

    folder = Path(tempfile.gettempdir()) / "djsync-ui"
    path = folder / f"metal_{color.lstrip('#').lower()}.png"
    if not path.is_file():
        try:
            from PIL import Image

            w, h = 256, 128
            base = _rgb(color)
            rnd = random.Random(7)                       # toujours la même texture
            img = Image.new("RGB", (w, h))
            px_ = img.load()
            for y in range(h):
                line = rnd.uniform(-7.0, 7.0)
                for x in range(w):
                    d = line + rnd.uniform(-2.5, 2.5)
                    px_[x, y] = tuple(max(0, min(255, int(c + d))) for c in base)
            folder.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            img.save(tmp, "PNG")
            tmp.replace(path)
        except (OSError, ImportError, ValueError):
            return ""
    return path.as_posix()


def lcd_family() -> str:
    """1.5.0-rc.3 (C300) : police à chasse fixe de l'afficheur LCD (Vintage)."""
    return "'Consolas', 'Lucida Console', 'Menlo', 'DejaVu Sans Mono', monospace"


LCD_GREEN = "#9FE07A"


def _vintage_rules() -> str:
    """1.5.0-rc.3 (C300) : style Vintage, les logiciels des années 2000 qui voulaient « faire moderne », version
    sombre (Windows Media Player 11, Winamp, iTunes métal brossé, Aqua) : cadre en métal brossé (texture, teinte du
    fond choisi), boutons métallisés en 3D (dégradé brillant, reflet sur la moitié haute, bord sombre), listes et
    champs creusés (ombre intérieure), en-têtes de colonnes brillants, sélection en dégradé de la couleur choisie,
    bouton Lecture en bille de verre, afficheur LCD vert pour le son en cours (QFrame[role="lcd"]), jauges en
    segments (vu-mètre), curseurs ronds argentés. La couleur reste au choix : le style, c'est la matière."""
    p = px
    dark = luminance(BG) < 0.5
    hi, lo = "#FFFFFF", "#000000"
    metal = metal_image(BG)
    metal_rule = f'background-image: url("{metal}");' if metal else ""
    deep = mix(BG, lo, 0.62)
    lip = mix(BG, hi, 0.16)
    key = ELEV
    k0, k1, k2, k3 = mix(key, hi, 0.34), mix(key, hi, 0.12), mix(key, lo, 0.08), mix(key, lo, 0.32)
    a0, a1, a2, a3 = mix(ACCENT, hi, 0.45), mix(ACCENT, hi, 0.12), mix(ACCENT, lo, 0.08), mix(ACCENT, lo, 0.35)
    gloss = f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {k0}, stop:0.49 {k1}, stop:0.5 {k2}, stop:1 {k3})"
    gloss_down = f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {k3}, stop:0.5 {k2}, stop:1 {k1})"
    accent_gloss = f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {a0}, stop:0.49 {a1}, stop:0.5 {a2}, stop:1 {a3})"
    on_acc = on_color(ACCENT)
    well = mix(SURFACE, lo, 0.25) if dark else mix(SURFACE, hi, 0.4)
    head = (f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {mix(key, hi, 0.26)}, stop:0.5 {mix(key, hi, 0.07)}, "
            f"stop:0.51 {key}, stop:1 {mix(key, lo, 0.22)})")
    ball = (f"qradialgradient(cx:0.5, cy:0.42, radius:0.62, fx:0.5, fy:0.18, stop:0 {mix(ACCENT, hi, 0.78)}, "
            f"stop:0.42 {mix(ACCENT, hi, 0.12)}, stop:0.85 {mix(ACCENT, lo, 0.3)}, stop:1 {mix(ACCENT, lo, 0.55)})")
    silver = ("qradialgradient(cx:0.4, cy:0.35, radius:0.7, fx:0.4, fy:0.3, stop:0 #FAFAFA, stop:0.55 #C9CDD2, "
              "stop:1 #6E737A)")
    return f"""
QLabel[role="title"] {{ font-size: {font_pt(6):.1f}pt; font-weight: 700; }}
QLabel[role="h2"] {{ font-size: {font_pt(2):.1f}pt; font-weight: 700; }}
QLabel[role="section"] {{ font-size: {font_pt(-1.5):.1f}pt; font-weight: 700; color: {mix(ACCENT, hi, 0.35)}; }}
QFrame[role="panel"], QFrame[role="tile"] {{ border-radius: {p(5)}px; border: 1px solid {deep}; border-top-color: {lip};
              background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {mix(BG, hi, 0.05)}, stop:1 {mix(BG, lo, 0.16)}); }}
QFrame[role="toast"] {{ border-radius: {p(5)}px; border: 1px solid {deep}; border-top-color: {lip}; }}
QFrame[role="banner"] {{ border-radius: {p(5)}px; }}
QFrame[role="sidebar"] {{ background-color: {BG}; {metal_rule} border-right: 1px solid {deep}; }}
QFrame[role="sidebar"] QWidget {{ background: transparent; }}
QFrame[role="sidebar"] QFrame[role="panel"] {{ background: {well}; border: 1px solid {deep}; border-top: 2px solid {lo};
              border-bottom-color: {lip}; border-radius: {p(4)}px; }}
QPushButton[kind="nav"], QFrame[role="sidebar"] QPushButton[kind="nav"] {{ background: transparent; border: 1px solid transparent;
              border-radius: {p(4)}px; padding: {p(6)}px {p(10)}px; color: {TEXT}; font-weight: 400; }}
QPushButton[kind="nav"]:hover, QFrame[role="sidebar"] QPushButton[kind="nav"]:hover {{ background: {mix(BG, hi, 0.07)}; }}
QPushButton[kind="nav"]:checked, QFrame[role="sidebar"] QPushButton[kind="nav"]:checked {{ background: {accent_gloss};
              color: {on_acc}; border: 1px solid {a3}; font-weight: 700; }}
QFrame[role="bar"] {{ background-color: {BG}; {metal_rule} border-top: 1px solid {lip}; }}
QFrame[role="bar"] QWidget {{ background: transparent; }}
QFrame[role="lcd"] {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #0B160B, stop:1 #0F1E0F);
              border: 1px solid {lo}; border-top: 2px solid {lo}; border-bottom-color: {lip}; border-radius: {p(4)}px; }}
QFrame[role="lcd"] QLabel {{ color: {LCD_GREEN}; font-family: {lcd_family()}; background: transparent; }}

QPushButton {{ background: {gloss}; color: {TEXT}; border: 1px solid {deep}; border-top-color: {mix(key, hi, 0.28)};
              border-radius: {p(4)}px; padding: {p(3)}px {p(11)}px; min-height: {p(16)}px; font-weight: 700; }}
QPushButton:hover {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {mix(k0, hi, 0.1)}, stop:0.49 {mix(k1, hi, 0.08)},
              stop:0.5 {k2}, stop:1 {k3}); }}
QPushButton:pressed {{ background: {gloss_down}; }}
QPushButton:disabled {{ color: {FAINT}; background: {mix(key, BG, 0.5)}; border-color: {deep}; }}
QPushButton[kind="primary"] {{ background: {accent_gloss}; color: {on_acc}; border: 1px solid {a3}; border-top-color: {a0}; }}
QPushButton[kind="primary"]:hover {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {mix(a0, hi, 0.15)},
              stop:0.49 {mix(a1, hi, 0.1)}, stop:0.5 {a2}, stop:1 {a3}); }}
QPushButton[kind="flat"] {{ background: transparent; border: 1px solid transparent; color: {TEXT}; font-weight: 400; }}
QPushButton[kind="flat"]:hover {{ background: {gloss}; border: 1px solid {deep}; }}
QPushButton[kind="tab"] {{ background: {gloss}; border: 1px solid {deep}; border-radius: 0; padding: {p(4)}px {p(12)}px;
              color: {TEXT}; }}
QPushButton[kind="tab"]:checked {{ background: {accent_gloss}; color: {on_acc}; border: 1px solid {a3}; }}
QPushButton[kind="tile"] {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {mix(BG, hi, 0.07)}, stop:1 {mix(BG, lo, 0.15)});
              color: {TEXT}; border: 1px solid {deep}; border-top-color: {lip}; border-radius: {p(5)}px; }}
QPushButton[kind="tile"]:checked {{ border: 2px solid {ACCENT}; }}
QPushButton[kind="live_tile"] {{ border-radius: {p(5)}px; }}
QPushButton[kind="danger"] {{ color: {ERR}; }}
QToolButton {{ border-radius: {p(4)}px; }}
QToolButton:hover {{ background: {gloss}; border: 1px solid {deep}; }}
QToolButton:checked {{ background: {accent_gloss}; border: 1px solid {a3}; }}
QToolButton[kind="primary"], QFrame[role="bar"] QToolButton[kind="primary"] {{ background: {ball};
              border: 1px solid {mix(ACCENT, lo, 0.6)}; border-radius: {p(play_size()) // 2}px; }}
QToolButton[kind="primary"]:hover, QFrame[role="bar"] QToolButton[kind="primary"]:hover {{ background: {ball}; border-color: {mix(ACCENT, hi, 0.3)}; }}

QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {{ background: {well}; color: {TEXT}; border: 1px solid {deep};
              border-top: 2px solid {lo}; border-bottom-color: {lip}; border-radius: {p(4)}px; padding: {p(3)}px {p(8)}px; }}
QLineEdit:hover, QComboBox:hover {{ border-color: {deep}; border-bottom-color: {lip}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border: 1px solid {ACCENT}; border-top: 2px solid {mix(ACCENT, lo, 0.4)}; }}
QComboBox QAbstractItemView {{ background: {well}; border: 1px solid {deep}; }}
QCheckBox::indicator, QRadioButton::indicator {{ background: {well}; border: 1px solid {deep}; border-top-color: {lo}; }}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{ background: {accent_gloss}; border-color: {a3}; }}

QTableView, QTreeWidget, QListWidget {{ background: {SURFACE}; alternate-background-color: {mix(SURFACE, TEXT, 0.035)};
              border: 1px solid {deep}; border-top: 2px solid {lo}; border-bottom-color: {lip}; border-radius: {p(3)}px;
              selection-color: {on_acc}; }}
QTreeWidget::item:selected, QListWidget::item:selected, QTreeWidget::branch:selected {{ background: qlineargradient(x1:0,
              y1:0, x2:0, y2:1, stop:0 {mix(ACCENT, hi, 0.28)}, stop:1 {mix(ACCENT, lo, 0.15)}); color: {on_acc}; }}
QHeaderView::section {{ background: {head}; color: {TEXT}; border: 0; border-right: 1px solid {mix(key, lo, 0.4)};
              border-bottom: 1px solid {lo}; padding: {p(3)}px {p(8)}px; font-weight: 700; font-size: {font_pt(-0.5):.1f}pt; }}
QHeaderView::section:horizontal:first, QHeaderView::section:horizontal:last {{ border-radius: 0; }}
QTableCornerButton::section {{ background: {head}; }}

QProgressBar {{ background: {mix(SURFACE, lo, 0.5)}; border: 1px solid {lo}; border-bottom-color: {lip}; border-radius: {p(2)}px;
              max-height: {p(9)}px; min-height: {p(9)}px; padding: 1px; }}
QProgressBar::chunk {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #B6F08F, stop:0.5 #6FD06A, stop:1 #2E9E3E);
              width: {p(4)}px; margin-right: {p(2)}px; border-radius: 0; }}
QSlider::groove:horizontal {{ height: {p(5)}px; background: {mix(SURFACE, lo, 0.4)}; border: 1px solid {lo};
              border-bottom-color: {lip}; border-radius: {p(2)}px; }}
QSlider::sub-page:horizontal {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {a0}, stop:1 {a3}); border-radius: {p(2)}px; }}
QSlider::handle:horizontal {{ width: {p(16)}px; margin: -{p(7)}px 0; border-radius: {p(8)}px; background: {silver};
              border: 1px solid #3E4248; }}
QSlider::handle:horizontal:hover {{ background: {silver}; border-color: {ACCENT}; }}
QScrollBar:vertical, QScrollBar:horizontal {{ background: {mix(SURFACE, lo, 0.3)}; }}
QScrollBar::handle {{ border-radius: {p(3)}px; background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {k0}, stop:1 {k3});
              border: 1px solid {deep}; margin: {p(1)}px; }}
QMenu {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {mix(key, hi, 0.06)}, stop:1 {mix(key, lo, 0.12)});
              border: 1px solid {deep}; border-top-color: {lip}; border-radius: {p(4)}px; }}
QMenu::item:selected {{ background: {accent_gloss}; color: {on_acc}; }}
QTabBar::tab {{ background: {gloss}; border: 1px solid {deep}; color: {TEXT}; }}
QTabBar::tab:selected {{ background: {accent_gloss}; color: {on_acc}; border: 1px solid {a3}; }}
"""


_SYSTEM_FAMILY: Optional[str] = None


# 1.5.0-rc.3 : police de chaque style, par ordre de préférence (la première installée ; sinon celle du système)
STYLE_FONTS = {
    "recoredbox": ("Arial", "Helvetica", "Liberation Sans", "Arimo", "Helvetica Neue"),     # C297 : Rekordbox
    # C299 (SF Pro sur Mac) ; 1.5.0-rc.4 (B146) : hors Mac et Windows, une police proche de SF Pro (Inter,
    # Cantarell, Roboto…) plutôt que celle du système (souvent DejaVu Sans, bien plus large : la barre de la
    # Bibliothèque ne tenait plus à 1280 px)
    "ios": ("Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI", "Inter", "Cantarell", "Roboto", "Ubuntu",
            "Liberation Sans", "Arimo"),
    "vintage": ("Tahoma", "Verdana", "DejaVu Sans", "Bitstream Vera Sans"),                 # C300
}


def style_family() -> str:
    """1.5.0 (C267) : police du style. Vibe (C301) : celle du système (comme en 1.4.5). reCOREdbox : Arial /
    Helvetica ; Liquid : SF Pro (police du système) sur Mac, Segoe UI Variable sous Windows, ailleurs une police
    proche installée (Inter, Cantarell, Roboto… ; 1.5.0-rc.4, B146), sinon celle du système ;
    Vintage : Tahoma / Verdana. Aucune trouvée : celle du système."""
    global _SYSTEM_FAMILY
    try:
        from PySide6.QtGui import QFontDatabase, QGuiApplication

        if _SYSTEM_FAMILY is None:
            _SYSTEM_FAMILY = QGuiApplication.font().family()
        if CURRENT_STYLE == "ios" and sys.platform == "darwin":
            return _SYSTEM_FAMILY or ""
        wanted = STYLE_FONTS.get(CURRENT_STYLE, ())
        if not wanted:
            return _SYSTEM_FAMILY or ""
        families = set(QFontDatabase.families())
        for name in wanted:
            if name in families:
                return name
        return _SYSTEM_FAMILY or ""
    except Exception:  # noqa: BLE001 - sans application Qt : rien à changer
        return ""


def apply(app: object, zoom_percent: Optional[float] = None) -> None:
    """Applique police + feuille de style à l'application Qt (à chaud)."""
    from PySide6.QtGui import QFont

    if zoom_percent is not None:
        set_zoom(zoom_percent)
    f = QFont(app.font())                       # type: ignore[attr-defined]
    family = style_family()
    if family:
        f.setFamily(family)
    f.setPointSizeF(font_pt())
    try:                                        # 1.5.0-rc.2 (C295) : chiffres à chasse fixe (BPM, durées alignés)
        if CURRENT_STYLE in ("recoredbox", "ios"):
            f.setFeature(QFont.Tag("tnum"), 1)
        else:
            f.unsetFeature(QFont.Tag("tnum"))
    except (AttributeError, TypeError):
        pass
    app.setFont(f)                              # type: ignore[attr-defined]
    app.setStyleSheet(stylesheet())             # type: ignore[attr-defined]
    if sys.platform == "darwin":                # 1.5.1 (B164) : après la feuille de style, qui les fait reprendre à Qt
        same_font_everywhere(app)


# Types de widgets pour lesquels macOS donne à Qt une police à part (QApplicationPrivate::initializeWidgetFontHash)
SYSTEM_FONT_CLASSES = ("QMenu", "QMenuBar", "QMessageBox", "QLabel", "QTipLabel", "QTitleBar", "QStatusBar",
                       "QMdiSubWindowTitleBar", "QDockWidgetTitle", "QPushButton", "QCheckBox", "QRadioButton",
                       "QToolButton", "QAbstractItemView", "QListView", "QHeaderView", "QListBox", "QComboMenuItem",
                       "QComboLineEdit", "QSmallFont", "QMiniFont")


def same_font_everywhere(app: object) -> int:
    """1.5.1 (B164) : macOS donne une police à part (10 à 13 pt) aux textes, boutons, menus et listes ; Qt les reprend
    à la première feuille de style posée (et à un changement clair / sombre du système), même après `setFont` : au
    démarrage, une partie des textes gardait la taille du système. Chaque type qui s'écarte de la police de
    l'application la reprend. Nombre de types remis."""
    font, n = app.font(), 0                      # type: ignore[attr-defined]
    for name in SYSTEM_FONT_CLASSES:
        if app.font(name) != font:               # type: ignore[attr-defined]
            app.setFont(font, name)              # type: ignore[attr-defined]
            n += 1
    return n


# ------------------------------------------------------------------ aperçus (1.5.0-rc.2, C288, C291)
_STATE_NAMES = ("BG", "SURFACE", "ELEV", "BORDER", "TEXT", "DIM", "FAINT", "ACCENT", "ON_ACCENT", "ACCENT_DIM",
                "SELECT", "SELECT_TEXT", "CURRENT_THEME", "CURRENT_STYLE", "CURRENT_BACKGROUND", "CURRENT_BRIGHTNESS", "_ZOOM")


def snapshot() -> dict:
    """État complet du thème (couleurs, style, zoom), pour dessiner un aperçu dans un autre style puis revenir."""
    g = globals()
    return {name: g[name] for name in _STATE_NAMES}


def restore(state: dict) -> None:
    globals().update({k: v for k, v in state.items() if k in _STATE_NAMES})


def use(style: Optional[str] = None, background: Optional[str] = None, brightness: Optional[str] = None,
        palette: Optional[str] = None, zoom_percent: Optional[float] = None) -> None:
    """Applique d'un coup un style, un fond, une luminosité, une couleur et un zoom (aperçus) ; None : inchangé."""
    if style is not None:
        apply_style(style)
    apply_background(background if background is not None else CURRENT_BACKGROUND,
                     brightness if brightness is not None else CURRENT_BRIGHTNESS)
    apply_palette(palette if palette is not None else CURRENT_THEME)
    if zoom_percent is not None:
        set_zoom(zoom_percent)

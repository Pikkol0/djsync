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
from typing import Optional, Tuple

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
    # 1.5.0-rc.2 (C297, C298, C299) : fonds proposés par chaque style
    "rekordbox": ("#131313", "#1A1A1A", "#252525", "#303030", "#D9D9D9", "#9B9B9B", "#696969"),
    "core": ("#111214", "#17181B", "#202227", "#2E3037", "#ECEDEF", "#A1A4AC", "#6C6F77"),
    "macos": ("#1E1E1E", "#262627", "#303032", "#3A3A3C", "#F2F2F7", "#9D9DA3", "#69696E"),
    "vintage": ("#15100C", "#1E1712", "#2A2018", "#3D3024", "#F0E4CC", "#BBA98B", "#857559"),      # rc.2 : bois sombre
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
LEGACY_BACKGROUNDS = {"oled": ("default", "oled"), "bright": ("default", "light")}


# 1.5.0 (C267) : styles au choix. 1.5.0-rc.2 : trois styles (Vibe, le style d'avant, au look « app générique »,
# devient Core) :
#   « reCOREdbox » (défaut, C297) : copie de Rekordbox (gris, bleu, tables denses, angles droits) ;
#   « Core » (C298) : l'identité de DJSync, inspirée du matériel DJ (touches en relief, voyant, vu-mètres en
#     segments, faders, titres en Archivo) ;
#   « macOS » (C299) : arrondis, verre (dégradés translucides), pilules, police du système, bleu système ;
#   « Vintage » (C300) : chaîne hi-fi des années 70 (touches en alu brossé, afficheurs ambre, cadres en relief, bois).
# Chaque style propose ses couleurs (fond, luminosité, couleur), modifiables ensuite et retenues par style.
STYLES = ("recoredbox", "core", "macos", "vintage")
LEGACY_STYLES = {"vibe": "core"}
DEFAULT_STYLE = "recoredbox"
STYLE_LOOKS = {"recoredbox": ("rekordbox", "dark", "rekordbox_blue"), "core": ("core", "dark", "violet"),
               "macos": ("macos", "dark", "apple_blue"), "vintage": ("vintage", "dark", "amber")}
CURRENT_STYLE = DEFAULT_STYLE
# fond par défaut (sombre) du style reCOREdbox : (BG, SURFACE, ELEV, BORDER, TEXT, DIM, FAINT)
RECOREDBOX_DARK = ("#19191A", "#1E1E1F", "#2A2A2C", "#343436", "#E3E3E4", "#9D9D9F", "#6D6D70")   # = TINTS["neutral"]


def apply_style(name: str) -> str:
    """1.5.0 (C267) : style actif (inconnu -> reCOREdbox). Suivi de apply_background et apply_palette."""
    global CURRENT_STYLE
    name = LEGACY_STYLES.get(name, name)
    CURRENT_STYLE = name if name in STYLES else DEFAULT_STYLE
    return CURRENT_STYLE


def is_recoredbox() -> bool:
    return CURRENT_STYLE == "recoredbox"


def is_core() -> bool:
    return CURRENT_STYLE == "core"


def is_macos() -> bool:
    return CURRENT_STYLE == "macos"


def row_factor() -> float:
    """Hauteur d'une ligne de table, en hauteurs de texte : Rekordbox très dense, Core et macOS un peu aérés."""
    return {"recoredbox": 1.45, "core": 1.75, "macos": 1.8, "vintage": 1.85}.get(CURRENT_STYLE, 2.0)


def gap(n: float) -> int:
    """1.5.0-rc.2 (C295) : marge ou espacement d'une page au zoom courant ; reCOREdbox serre tout (×0,6)."""
    return px(n * 0.6 if CURRENT_STYLE == "recoredbox" else n)


def nav_icon() -> int:
    """1.5.0-rc.2 (C295) : taille des icônes du volet (plus petites en reCOREdbox, volet compact)."""
    return 15 if CURRENT_STYLE == "recoredbox" else 18


def background_colors(tint: str, brightness: str = "dark", style: Optional[str] = None) -> Tuple[str, ...]:
    """1.4.4 (C238) : (BG, SURFACE, ELEV, BORDER, TEXT, DIM, FAINT) d'une teinte à une luminosité.
    1.5.0-rc.2 (C290) : le style n'y est plus pour rien (`style` gardé pour la compatibilité, ignoré)."""
    dark = TINTS.get(tint) or TINTS["default"]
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
    if name not in TINTS:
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
    # 1.5.0 (C267) : reCOREdbox, sélection pleine (assez foncée pour garder le texte clair lisible)
    strength = {"recoredbox": 0.42, "core": 0.3, "macos": 0.55, "vintage": 0.3}.get(CURRENT_STYLE, 0.22)   # rc.2 : selon le style
    select = dim if luminance(SURFACE) > 0.5 else mix(SURFACE, accent, strength)
    return {"ACCENT": accent, "ON_ACCENT": on_color(accent), "ACCENT_DIM": dim, "SELECT": select}


def apply_palette(name: str) -> str:
    """Active une palette (identifiant inconnu -> défaut). Renvoie l'identifiant appliqué."""
    global ACCENT, ON_ACCENT, ACCENT_DIM, SELECT, CURRENT_THEME
    from .palettes import RETIRED

    name = RETIRED.get(name, name)
    if name not in PALETTES:
        name = DEFAULT_THEME
    c = palette_colors(readable_accent(PALETTES[name]))
    ACCENT, ON_ACCENT, ACCENT_DIM, SELECT = c["ACCENT"], c["ON_ACCENT"], c["ACCENT_DIM"], c["SELECT"]
    CURRENT_THEME = name
    return name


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
    """Taille de police (points) : base x zoom, + `rel` points (titres). 1.5.0-rc.2 (C295) : reCOREdbox est plus
    dense (texte de base à 9 pt, comme une table de Rekordbox) ; Vibe garde 10 pt."""
    base = BASE_PT - 1.0 if CURRENT_STYLE == "recoredbox" else BASE_PT
    return (base + rel) * _ZOOM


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
    check_rule = f'QCheckBox::indicator:checked {{ image: url("{check_png}"); }}' if check_png else ""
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
QCheckBox::indicator, QRadioButton::indicator {{ width: {p(15)}px; height: {p(15)}px; border: 1px solid {box_border};
              background: {SURFACE}; border-radius: {p(4)}px; }}
QRadioButton::indicator {{ border-radius: {(p(15) + 2) // 2}px; }}
QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: {ACCENT}; }}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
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
""" + (_recoredbox_rules() if rec else _core_rules() if CURRENT_STYLE == "core"
       else _macos_rules() if CURRENT_STYLE == "macos" else _vintage_rules() if CURRENT_STYLE == "vintage" else "")


def rec_colors() -> dict:
    """1.5.0-rc.2 (C295) : teintes propres au style reCOREdbox, tirées du fond choisi (le style ne choisit pas
    les couleurs : il les dispose autrement)."""
    dark = luminance(BG) < 0.5
    shade = "#000000"
    return {
        "browser": mix(SURFACE, shade, 0.28) if dark else mix(SURFACE, shade, 0.03),      # volet (arborescence)
        "field": mix(BG, shade, 0.35) if dark else "#FFFFFF",                              # champs creusés
        "head": mix(ELEV, SURFACE, 0.35),                                                   # en-têtes de colonnes
        "grid": mix(SURFACE, BORDER, 0.55),                                                 # traits entre colonnes
        "alt": mix(SURFACE, TEXT, 0.028) if dark else mix(SURFACE, shade, 0.03),           # ligne alternée
        "bar": mix(BG, shade, 0.5) if dark else mix(BG, shade, 0.05),                      # lecteur
        "button": mix(ELEV, SURFACE, 0.25),
        "button_border": mix(BORDER, shade, 0.25) if dark else BORDER,
    }


def _recoredbox_rules() -> str:
    """1.5.0 (C267) ; 1.5.0-rc.2 (C295) : style reCOREdbox, façon Rekordbox, ajouté après la feuille commune (les
    règles suivantes l'emportent). Même avec les mêmes couleurs que Vibe, il se reconnaît à sa FORME : angles droits,
    tout plus serré, volet en arborescence compacte (bande pleine et trait d'accent sur l'entrée active), tables
    denses à lignes alternées et traits de colonnes, en-têtes petits, boutons plats et rectangulaires,
    étiquettes carrées, champs creusés, lecteur en bandeau sombre."""
    p = px
    c = rec_colors()
    hover = mix(c["button"], TEXT, 0.08)
    small = f"{font_pt(-1.5):.1f}pt"
    chip = f"border-radius: {p(2)}px; padding: {p(1)}px {p(6)}px;"
    return f"""
QLabel[role="title"] {{ font-size: {font_pt(2.5):.1f}pt; font-weight: 600; }}
QLabel[role="h2"] {{ font-size: {font_pt(1):.1f}pt; font-weight: 600; }}
QLabel[role="section"] {{ font-size: {small}; color: {DIM}; }}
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
QFrame[role="sidebar"] QFrame[role="panel"] {{ background: {SURFACE}; border: 1px solid {BORDER}; }}
QPushButton[kind="nav"], QFrame[role="sidebar"] QPushButton[kind="nav"] {{ background: transparent; border: 0;
              border-left: {p(3)}px solid transparent; border-radius: 0; padding: {p(3)}px {p(8)}px; color: {DIM};
              font-size: {font_pt(-0.5):.1f}pt; }}
QPushButton[kind="nav"]:hover, QFrame[role="sidebar"] QPushButton[kind="nav"]:hover {{ background: {mix(c["browser"], TEXT, 0.06)}; color: {TEXT}; }}
QPushButton[kind="nav"]:checked, QFrame[role="sidebar"] QPushButton[kind="nav"]:checked {{ background: {SELECT};
              border-left: {p(3)}px solid {ACCENT}; color: {TEXT}; font-weight: 600; }}

QFrame[role="bar"] {{ background: {c["bar"]}; border-top: 1px solid {c["button_border"]}; }}
QFrame[role="bar"] QWidget {{ background: {c["bar"]}; }}

QPushButton {{ background: {c["button"]}; border: 1px solid {c["button_border"]}; border-radius: {p(2)}px;
              padding: {p(3)}px {p(9)}px; min-height: {p(15)}px; }}
QPushButton:hover {{ background: {hover}; }}
QPushButton:pressed {{ background: {BORDER}; }}
QPushButton[kind="primary"] {{ background: {ACCENT}; color: {ON_ACCENT}; border-color: {ACCENT}; }}
QPushButton[kind="flat"] {{ background: transparent; border: 0; }}
QPushButton[kind="flat"]:hover {{ background: {c["button"]}; }}
QPushButton[kind="tab"] {{ padding: {p(4)}px {p(10)}px; border-bottom: {p(2)}px solid transparent; }}
QPushButton[kind="tab"]:checked {{ background: {mix(SURFACE, TEXT, 0.05)}; border-bottom-color: {ACCENT}; }}
QPushButton[kind="tile"] {{ border-radius: 0; padding: {p(8)}px {p(10)}px; background: {SURFACE}; }}
QPushButton[kind="live_tile"] {{ border-radius: 0; border-width: 1px 1px 1px {p(4)}px; padding: {p(10)}px {p(12)}px; }}
QToolButton {{ border-radius: {p(2)}px; padding: {p(3)}px; }}
QToolButton:checked {{ background: {SELECT}; border-color: {ACCENT}; }}

QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {{ background: {c["field"]}; border: 1px solid {c["button_border"]};
              border-radius: {p(2)}px; padding: {p(3)}px {p(6)}px; }}
QLineEdit[role="big"], QPlainTextEdit[role="big"] {{ padding: {p(6)}px {p(8)}px; font-size: {font_pt(1):.1f}pt; border-radius: {p(2)}px; }}
QComboBox QAbstractItemView {{ border-radius: 0; }}
QCheckBox::indicator, QRadioButton::indicator {{ border-radius: {p(1)}px; width: {p(13)}px; height: {p(13)}px; }}
QRadioButton::indicator {{ border-radius: {(p(13) + 2) // 2}px; }}

QTableView, QTreeWidget, QListWidget {{ border-radius: 0; alternate-background-color: {c["alt"]};
              border: 1px solid {c["button_border"]}; }}
QTreeWidget::item, QListWidget::item {{ padding: {p(2)}px {p(4)}px; }}
QTreeWidget, QListWidget {{ padding: {p(2)}px; }}
QListWidget#settingsSections::item {{ border-radius: 0; }}
QHeaderView::section {{ background: {c["head"]}; color: {DIM}; border: 0; border-bottom: 1px solid {c["button_border"]};
              padding: {p(3)}px {p(6)}px; font-weight: 600; font-size: {small}; }}
QHeaderView::section:horizontal {{ border-right: 1px solid {c["grid"]}; }}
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
QMenu::item {{ border-radius: 0; padding: {p(4)}px {p(16)}px {p(4)}px {p(8)}px; }}
QMenu::item:selected {{ background: {SELECT}; }}
QTabWidget::pane {{ border-radius: 0; }}
QTabBar::tab {{ padding: {p(4)}px {p(10)}px; }}
"""


def _core_rules() -> str:
    """1.5.0-rc.2 (C298) : style Core, l'identité de DJSync, inspirée du matériel DJ : touches en relief (dégradé,
    bord inférieur plus sombre), voyant d'accent sur l'entrée active, panneaux à arête claire, vu-mètres en segments
    (barres de progression), faders à curseur rectangulaire, titres en Archivo, étiquettes carrées."""
    p = px
    dark = luminance(BG) < 0.5
    key_top = mix(ELEV, TEXT, 0.07 if dark else 0.02)
    key_bottom = mix(ELEV, "#000000", 0.12 if dark else 0.03)
    edge = mix(BORDER, TEXT, 0.10)
    deep = mix(BORDER, "#000000", 0.35) if dark else mix(BORDER, "#000000", 0.12)
    acc_top = mix(ACCENT, "#FFFFFF", 0.12)
    acc_bottom = mix(ACCENT, "#000000", 0.12)
    title = "font-family: 'Archivo';"
    chip = f"border-radius: {p(2)}px; padding: {p(1)}px {p(7)}px;"
    return f"""
QLabel[role="title"] {{ {title} font-size: {font_pt(7):.1f}pt; font-weight: 700; }}
QLabel[role="h2"] {{ {title} font-size: {font_pt(2.5):.1f}pt; font-weight: 600; }}
QLabel[role="section"] {{ {title} font-size: {font_pt(-1):.1f}pt; font-weight: 700; color: {ACCENT}; }}
QLabel[role="chip"], QFrame[role="panel"] QLabel[role="chip"], QLabel[role="chip_warn"], QFrame[role="panel"] QLabel[role="chip_warn"],
QLabel[role="chip_ok"], QFrame[role="panel"] QLabel[role="chip_ok"], QLabel[role="chip_good"], QFrame[role="panel"] QLabel[role="chip_good"],
QLabel[role="chip_gold"], QFrame[role="panel"] QLabel[role="chip_gold"], QLabel[role="chip_silver"], QFrame[role="panel"] QLabel[role="chip_silver"],
QLabel[role="chip_fair"], QFrame[role="panel"] QLabel[role="chip_fair"], QLabel[role="chip_bad"], QFrame[role="panel"] QLabel[role="chip_bad"] {{ {chip} }}
QFrame[role="panel"], QFrame[role="tile"] {{ border-radius: {p(3)}px; border: 1px solid {BORDER}; border-top: 1px solid {edge};
              border-bottom: 1px solid {deep}; }}
QFrame[role="sidebar"] {{ border-right: 1px solid {deep}; }}
QFrame[role="sidebar"] QFrame[role="panel"] {{ border: 1px solid {BORDER}; border-top: 1px solid {edge}; }}
QPushButton[kind="nav"], QFrame[role="sidebar"] QPushButton[kind="nav"] {{ {title} font-weight: 600; border-radius: {p(3)}px;
              border-left: {p(4)}px solid transparent; padding: {p(7)}px {p(10)}px; }}
QPushButton[kind="nav"]:checked, QFrame[role="sidebar"] QPushButton[kind="nav"]:checked {{ color: {TEXT};
              background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {mix(SURFACE, ACCENT, 0.30)}, stop:1 {SURFACE});
              border-left: {p(4)}px solid {ACCENT}; border-top-left-radius: 0; border-bottom-left-radius: 0; }}
QFrame[role="bar"] {{ border-top: 1px solid {edge}; }}

QPushButton {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {key_top}, stop:1 {key_bottom});
              border: 1px solid {deep}; border-top-color: {edge}; border-bottom: {p(2)}px solid {deep};
              border-radius: {p(3)}px; padding: {p(4)}px {p(11)}px; }}
QPushButton:hover {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {mix(key_top, TEXT, 0.06)}, stop:1 {key_bottom}); }}
QPushButton:pressed {{ background: {key_bottom}; border-bottom-width: 1px; padding-top: {p(5)}px; }}
QPushButton[kind="primary"] {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {acc_top}, stop:1 {acc_bottom});
              border: 1px solid {acc_bottom}; border-bottom: {p(2)}px solid {mix(ACCENT, "#000000", 0.35)}; color: {ON_ACCENT}; }}
QPushButton[kind="flat"], QPushButton[kind="nav"], QPushButton[kind="tab"] {{ border-bottom-width: 0; }}
QPushButton[kind="flat"] {{ background: transparent; border: 0; }}
QPushButton[kind="tab"] {{ {title} font-weight: 600; background: transparent; border: 0; border-radius: 0;
              border-bottom: {p(3)}px solid transparent; }}
QPushButton[kind="tab"]:checked {{ border-bottom: {p(3)}px solid {ACCENT}; }}
QPushButton[kind="tile"] {{ border-radius: {p(3)}px; background: {SURFACE}; border: 1px solid {BORDER}; border-top: 1px solid {edge};
              border-bottom: {p(2)}px solid {deep}; }}
QPushButton[kind="live_tile"] {{ border-radius: {p(3)}px; border: 1px solid {ACCENT}; border-left: {p(5)}px solid {ACCENT}; }}
QToolButton {{ border-radius: {p(3)}px; }}

QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {{ background: {mix(BG, "#000000", 0.25) if dark else "#FFFFFF"};
              border: 1px solid {deep}; border-bottom: 1px solid {edge}; border-radius: {p(3)}px; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border-color: {ACCENT}; }}

QTableView, QTreeWidget, QListWidget {{ border-radius: {p(3)}px; border: 1px solid {deep};
              alternate-background-color: {mix(SURFACE, TEXT, 0.022)}; }}
QHeaderView::section {{ {title} background: {mix(SURFACE, BG, 0.5)}; color: {DIM}; font-weight: 600;
              border: 0; border-bottom: {p(2)}px solid {deep}; padding: {p(5)}px {p(8)}px; }}
QHeaderView::section:horizontal {{ border-right: 0; }}
QHeaderView::section:horizontal:first {{ border-top-left-radius: {p(2)}px; }}
QHeaderView::section:horizontal:last {{ border-top-right-radius: {p(2)}px; }}

QProgressBar {{ background: {mix(BG, "#000000", 0.3)}; border: 1px solid {deep}; border-radius: {p(1)}px;
              max-height: {p(8)}px; min-height: {p(8)}px; padding: 1px; }}
QProgressBar::chunk {{ background: {ACCENT}; width: {p(5)}px; margin-right: {p(2)}px; border-radius: 0; }}
QSlider::groove:horizontal {{ height: {p(4)}px; background: {mix(BG, "#000000", 0.35)}; border: 1px solid {deep}; border-radius: {p(1)}px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: {p(1)}px; }}
QSlider::handle:horizontal {{ width: {p(10)}px; margin: -{p(7)}px 0; border-radius: {p(2)}px;
              background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {mix(TEXT, "#FFFFFF", 0.3)}, stop:0.48 {TEXT},
              stop:0.52 {mix(TEXT, "#000000", 0.45)}, stop:1 {mix(TEXT, "#000000", 0.2)}); border: 1px solid {deep}; }}
QMenu {{ border-radius: {p(3)}px; border-top: 1px solid {edge}; }}
QMenu::item {{ border-radius: {p(2)}px; }}
"""


def _macos_rules() -> str:
    """1.5.0-rc.2 (C299) : style macOS : grands arrondis, matériaux en verre (dégradés translucides, liseré clair en
    haut), volet en verre, sélection en pilule, contrôles segmentés, ascenseurs fins et arrondis, police du système,
    bleu système. Sous Windows 11, la fenêtre prend le matériau Mica (voir ui/glass.py)."""
    p = px
    dark = luminance(BG) < 0.5
    glass_top = "rgba(255, 255, 255, 0.13)" if dark else "rgba(255, 255, 255, 0.85)"
    glass_bottom = "rgba(255, 255, 255, 0.05)" if dark else "rgba(255, 255, 255, 0.55)"
    rim = "rgba(255, 255, 255, 0.16)" if dark else "rgba(0, 0, 0, 0.10)"
    rim_low = "rgba(0, 0, 0, 0.35)" if dark else "rgba(0, 0, 0, 0.16)"
    side = mix(BG, SURFACE, 0.4)
    pill = mix(SURFACE, TEXT, 0.12 if dark else 0.08)
    return f"""
QLabel[role="title"] {{ font-size: {font_pt(8):.1f}pt; font-weight: 700; }}
QLabel[role="h2"] {{ font-size: {font_pt(2.5):.1f}pt; font-weight: 600; }}
QLabel[role="section"] {{ font-size: {font_pt(-1):.1f}pt; font-weight: 600; color: {DIM}; }}
QFrame[role="panel"], QFrame[role="tile"] {{ border-radius: {p(12)}px; border: 1px solid {rim}; border-bottom-color: {rim_low};
              background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {mix(SURFACE, TEXT, 0.035)}, stop:1 {SURFACE}); }}
QFrame[role="toast"] {{ border-radius: {p(14)}px; border: 1px solid {rim}; }}
QFrame[role="banner"] {{ border-radius: {p(10)}px; }}
QFrame[role="sidebar"] {{ background: {side}; border-right: 1px solid {rim_low}; }}
QFrame[role="sidebar"] QWidget {{ background: transparent; }}
QFrame[role="sidebar"] QFrame[role="panel"] {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {glass_top}, stop:1 {glass_bottom});
              border: 1px solid {rim}; border-radius: {p(12)}px; }}
QPushButton[kind="nav"], QFrame[role="sidebar"] QPushButton[kind="nav"] {{ border-radius: {p(7)}px; padding: {p(6)}px {p(10)}px;
              color: {TEXT}; }}
QPushButton[kind="nav"]:hover, QFrame[role="sidebar"] QPushButton[kind="nav"]:hover {{ background: {mix(side, TEXT, 0.06)}; }}
QPushButton[kind="nav"]:checked, QFrame[role="sidebar"] QPushButton[kind="nav"]:checked {{ background: {pill}; color: {TEXT};
              font-weight: 600; }}
QFrame[role="bar"] {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {mix(BG, TEXT, 0.06)}, stop:1 {mix(BG, TEXT, 0.02)});
              border-top: 1px solid {rim}; }}
QFrame[role="bar"] QWidget {{ background: transparent; }}

QPushButton {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {glass_top}, stop:1 {glass_bottom});
              border: 1px solid {rim}; border-bottom-color: {rim_low}; border-radius: {p(7)}px; padding: {p(5)}px {p(13)}px; }}
QPushButton:hover {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {glass_top}, stop:1 {glass_top}); }}
QPushButton:pressed {{ background: {glass_bottom}; }}
QPushButton[kind="primary"] {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {mix(ACCENT, "#FFFFFF", 0.18)},
              stop:1 {ACCENT}); border: 1px solid {mix(ACCENT, "#000000", 0.2)}; color: {ON_ACCENT}; border-radius: {p(7)}px; }}
QPushButton[kind="flat"] {{ background: transparent; border: 0; }}
QPushButton[kind="flat"]:hover {{ background: {mix(BG, TEXT, 0.07)}; }}
QPushButton[kind="tab"] {{ background: transparent; border: 0; border-radius: {p(7)}px; padding: {p(4)}px {p(12)}px; color: {DIM}; }}
QPushButton[kind="tab"]:checked {{ background: {pill}; color: {TEXT}; border: 1px solid {rim}; }}
QPushButton[kind="tile"] {{ border-radius: {p(12)}px; background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {glass_top}, stop:1 {glass_bottom});
              border: 1px solid {rim}; border-bottom-color: {rim_low}; }}
QPushButton[kind="live_tile"] {{ border-radius: {p(14)}px; }}
QToolButton {{ border-radius: {p(7)}px; }}
QToolButton:checked {{ background: {pill}; border-color: {rim}; }}

QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {{ border-radius: {p(7)}px; background: {mix(BG, TEXT, 0.06)};
              border: 1px solid {rim_low}; border-top-color: {rim_low}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border: {p(2)}px solid {mix(ACCENT, BG, 0.25)}; }}
QLineEdit[role="big"], QPlainTextEdit[role="big"] {{ border-radius: {p(10)}px; }}
QComboBox QAbstractItemView {{ border-radius: {p(8)}px; }}
QCheckBox::indicator {{ border-radius: {p(4)}px; }}

QTableView, QTreeWidget, QListWidget {{ border-radius: {p(10)}px; border: 1px solid {rim_low};
              alternate-background-color: {mix(SURFACE, TEXT, 0.03)}; }}
QTreeWidget::item, QListWidget::item {{ border-radius: {p(6)}px; }}
QHeaderView::section {{ background: {SURFACE}; color: {DIM}; border: 0; border-bottom: 1px solid {rim_low};
              padding: {p(5)}px {p(8)}px; font-weight: 600; }}
QHeaderView::section:horizontal {{ border-right: 0; }}
QHeaderView::section:horizontal:first {{ border-top-left-radius: {p(9)}px; }}
QHeaderView::section:horizontal:last {{ border-top-right-radius: {p(9)}px; }}

QProgressBar {{ border-radius: {p(3)}px; }}
QProgressBar::chunk {{ border-radius: {p(3)}px; }}
QSlider::groove:horizontal {{ height: {p(4)}px; border-radius: {p(2)}px; background: {mix(BG, TEXT, 0.14)}; }}
QSlider::handle:horizontal {{ width: {p(18)}px; margin: -{p(7)}px 0; border-radius: {p(9)}px; background: #FFFFFF;
              border: 1px solid {rim_low}; }}
QScrollBar:vertical {{ width: {p(9)}px; }}
QScrollBar:horizontal {{ height: {p(9)}px; }}
QScrollBar::handle {{ border-radius: {p(4)}px; background: {mix(BG, TEXT, 0.25)}; margin: {p(2)}px; }}
QMenu {{ border-radius: {p(10)}px; border: 1px solid {rim}; padding: {p(5)}px; }}
QMenu::item {{ border-radius: {p(6)}px; }}
QMenu::item:selected {{ background: {ACCENT}; color: {ON_ACCENT}; }}
QToolTip {{ border-radius: {p(8)}px; }}
"""


def _vintage_rules() -> str:
    """1.5.0-rc.2 (C300) : style Vintage, une chaîne hi-fi des années 70 : touches en aluminium brossé (texte foncé),
    afficheurs ambre (titres, sections, chiffres sélectionnés), cadres en relief, fond de bois sombre, vu-mètres en
    segments, boutons rotatifs (curseurs ronds argentés)."""
    p = px
    alu_top, alu_mid, alu_bottom = "#E4E2DC", "#C9C6BE", "#A6A29A"
    alu_text = "#2A241C"
    key_top, key_bottom = mix(SURFACE, "#5A4636", 0.55), mix(BG, "#000000", 0.2)     # touches en bakélite, liseré alu
    rim = mix(BORDER, TEXT, 0.18)
    deep = mix(BORDER, "#000000", 0.45)
    glow = ACCENT
    title = "font-family: 'Archivo';"
    return f"""
QLabel[role="title"] {{ {title} font-size: {font_pt(6):.1f}pt; font-weight: 700; color: {glow}; }}
QLabel[role="h2"] {{ {title} font-size: {font_pt(2):.1f}pt; font-weight: 600; color: {mix(TEXT, glow, 0.35)}; }}
QLabel[role="section"] {{ {title} font-size: {font_pt(-1):.1f}pt; font-weight: 700; color: {glow}; }}
QFrame[role="panel"], QFrame[role="tile"] {{ border-radius: {p(4)}px; border: 2px ridge {rim};
              background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {mix(SURFACE, TEXT, 0.03)}, stop:1 {SURFACE}); }}
QFrame[role="sidebar"] {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {mix(BG, "#3A2416", 0.55)},
              stop:1 {mix(BG, "#3A2416", 0.35)}); border-right: 2px groove {rim}; }}
QFrame[role="sidebar"] QWidget {{ background: transparent; }}
QFrame[role="sidebar"] QFrame[role="panel"] {{ background: {mix(BG, "#000000", 0.3)}; border: 2px ridge {rim}; }}
QPushButton[kind="nav"], QFrame[role="sidebar"] QPushButton[kind="nav"] {{ {title} border-radius: {p(3)}px; color: {DIM};
              padding: {p(7)}px {p(10)}px; }}
QPushButton[kind="nav"]:checked, QFrame[role="sidebar"] QPushButton[kind="nav"]:checked {{ color: {glow};
              background: {mix(BG, "#000000", 0.35)}; border: 1px solid {deep}; font-weight: 700; }}
QFrame[role="bar"] {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {mix(BG, "#3A2416", 0.45)},
              stop:1 {mix(BG, "#000000", 0.3)}); border-top: 2px groove {rim}; }}
QFrame[role="bar"] QWidget {{ background: transparent; }}

QPushButton {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {key_top}, stop:1 {key_bottom});
              color: {TEXT}; border: 1px solid #5A554D; border-top: 1px solid {alu_mid}; border-bottom: {p(2)}px solid #0C0907;
              border-radius: {p(3)}px; padding: {p(4)}px {p(11)}px; font-weight: 600; }}
QPushButton:hover {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {mix(key_top, TEXT, 0.08)}, stop:1 {key_bottom}); }}
QPushButton:pressed {{ background: {key_bottom}; border-bottom-width: 1px; }}
QPushButton:disabled {{ color: {FAINT}; background: {key_bottom}; }}
QPushButton[kind="primary"] {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {mix(ACCENT, "#FFFFFF", 0.2)}, stop:1 {mix(ACCENT, "#000000", 0.15)});
              color: {on_color(ACCENT)}; border: 1px solid {mix(ACCENT, "#000000", 0.4)}; border-bottom: {p(2)}px solid {mix(ACCENT, "#000000", 0.55)}; }}
QPushButton[kind="flat"], QPushButton[kind="nav"], QPushButton[kind="tab"] {{ background: transparent; border: 0; color: {DIM}; }}
QPushButton[kind="flat"]:hover {{ color: {TEXT}; background: {mix(BG, TEXT, 0.06)}; }}
QPushButton[kind="tab"] {{ {title} border-radius: 0; border-bottom: {p(3)}px solid transparent; }}
QPushButton[kind="tab"]:checked {{ color: {glow}; border-bottom: {p(3)}px solid {glow}; }}
QPushButton[kind="tile"] {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {mix(SURFACE, TEXT, 0.04)}, stop:1 {SURFACE});
              color: {TEXT}; border: 2px ridge {rim}; border-radius: {p(4)}px; }}
QPushButton[kind="live_tile"] {{ color: {TEXT}; border: 2px solid {glow}; border-radius: {p(4)}px; }}
QPushButton[kind="danger"] {{ color: #9A2A1E; }}
QToolButton {{ border-radius: {p(3)}px; }}
QToolButton:checked {{ background: {mix(BG, "#000000", 0.35)}; border: 1px solid {glow}; }}

QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {{ background: {mix(BG, "#000000", 0.4)}; color: {glow};
              border: 2px inset {rim}; border-radius: {p(3)}px; }}
QLineEdit:focus, QComboBox:focus {{ border: 2px inset {glow}; }}
QTableView, QTreeWidget, QListWidget {{ border: 2px groove {rim}; border-radius: {p(3)}px;
              alternate-background-color: {mix(SURFACE, "#3A2416", 0.25)}; }}
QHeaderView::section {{ {title} background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {alu_mid}, stop:1 {alu_bottom});
              color: {alu_text}; border: 0; border-right: 1px solid #6E6A62; border-bottom: 1px solid #4E4A44;
              padding: {p(4)}px {p(8)}px; font-weight: 700; }}
QHeaderView::section:horizontal:first, QHeaderView::section:horizontal:last {{ border-radius: 0; }}
QProgressBar {{ background: {mix(BG, "#000000", 0.45)}; border: 2px inset {rim}; border-radius: {p(2)}px;
              max-height: {p(9)}px; min-height: {p(9)}px; padding: 1px; }}
QProgressBar::chunk {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {mix(glow, "#2EAA4A", 0.6)}, stop:0.7 {glow},
              stop:1 #E0442A); width: {p(4)}px; margin-right: {p(2)}px; border-radius: 0; }}
QSlider::groove:horizontal {{ height: {p(4)}px; background: {mix(BG, "#000000", 0.45)}; border: 1px solid {deep}; border-radius: {p(2)}px; }}
QSlider::sub-page:horizontal {{ background: {glow}; border-radius: {p(2)}px; }}
QSlider::handle:horizontal {{ width: {p(16)}px; margin: -{p(7)}px 0; border-radius: {p(8)}px;
              background: qradialgradient(cx:0.4, cy:0.35, radius:0.7, fx:0.4, fy:0.35, stop:0 #F4F2EC, stop:0.6 {alu_mid}, stop:1 #6E6A62);
              border: 1px solid #4E4A44; }}
QMenu {{ border: 2px ridge {rim}; border-radius: {p(3)}px; }}
QMenu::item:selected {{ background: {mix(BG, "#000000", 0.35)}; color: {glow}; }}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{ background: {glow}; border-color: {glow}; }}
"""


_SYSTEM_FAMILY: Optional[str] = None


FONT_DIR = __import__("pathlib").Path(__file__).resolve().parent / "fonts"
_FONTS_LOADED: Optional[bool] = None


def load_fonts() -> bool:
    """1.5.0-rc.2 (C295) : Inter (OFL-1.1) fournie avec l'app (normal, demi-gras, gras ; sous-ensemble latin)."""
    global _FONTS_LOADED
    if _FONTS_LOADED is None:
        _FONTS_LOADED = False
        try:
            from PySide6.QtGui import QFontDatabase

            for name in ("Inter-Regular.ttf", "Inter-SemiBold.ttf", "Inter-Bold.ttf",       # C295
                         "Archivo-Regular.ttf", "Archivo-SemiBold.ttf", "Archivo-Bold.ttf"):  # C298 : titres de Core
                path = FONT_DIR / name
                if path.is_file() and QFontDatabase.addApplicationFont(str(path)) >= 0:
                    _FONTS_LOADED = True
        except Exception:  # noqa: BLE001 - sans la police : celle du système
            _FONTS_LOADED = False
    return bool(_FONTS_LOADED)


def style_family() -> str:
    """1.5.0 (C267) : police du style. reCOREdbox : Inter (fournie depuis la 1.5.0-rc.2, C295), sinon celle du
    système ; Vibe : celle du système (retrouvée si on revient de reCOREdbox)."""
    global _SYSTEM_FAMILY
    try:
        from PySide6.QtGui import QFontDatabase, QGuiApplication

        if _SYSTEM_FAMILY is None:
            _SYSTEM_FAMILY = QGuiApplication.font().family()
        load_fonts()
        families = QFontDatabase.families()
        if CURRENT_STYLE == "macos":                     # rc.2 (C299) : police du système (SF sur Mac)
            if sys.platform == "darwin":
                return _SYSTEM_FAMILY or ""
            for name in ("Segoe UI Variable Text", "Segoe UI Variable", "Inter"):
                if name in families:
                    return name
            return _SYSTEM_FAMILY or ""
        if "Inter" in families:                          # reCOREdbox et Core : Inter
            return "Inter"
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
        if CURRENT_STYLE in ("recoredbox", "core"):
            f.setFeature(QFont.Tag("tnum"), 1)
        else:
            f.unsetFeature(QFont.Tag("tnum"))
    except (AttributeError, TypeError):
        pass
    app.setFont(f)                              # type: ignore[attr-defined]
    app.setStyleSheet(stylesheet())             # type: ignore[attr-defined]


# ------------------------------------------------------------------ aperçus (1.5.0-rc.2, C288, C291)
_STATE_NAMES = ("BG", "SURFACE", "ELEV", "BORDER", "TEXT", "DIM", "FAINT", "ACCENT", "ON_ACCENT", "ACCENT_DIM",
                "SELECT", "CURRENT_THEME", "CURRENT_STYLE", "CURRENT_BACKGROUND", "CURRENT_BRIGHTNESS", "_ZOOM")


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

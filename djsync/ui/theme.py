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
    "default": ("#0E0E10", "#151518", "#1C1C21", "#2A2A31", "#E6E6EA", "#9A9AA5", "#62626C"),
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


# 1.5.0 (C267) : deux styles au choix. « reCOREdbox » (défaut) : gris neutres et table dense, coins presque droits,
# sélection pleine ; « Vibe » : le style d'avant (fond presque noir, coins arrondis).
STYLES = ("recoredbox", "vibe")
DEFAULT_STYLE = "recoredbox"
CURRENT_STYLE = DEFAULT_STYLE
# fond par défaut (sombre) du style reCOREdbox : (BG, SURFACE, ELEV, BORDER, TEXT, DIM, FAINT)
RECOREDBOX_DARK = ("#1B1A20", "#1F1E25", "#2D2C34", "#36343E", "#E6E7E9", "#9A9DA3", "#6E7178")


def apply_style(name: str) -> str:
    """1.5.0 (C267) : style actif (inconnu -> reCOREdbox). Suivi de apply_background et apply_palette."""
    global CURRENT_STYLE
    CURRENT_STYLE = name if name in STYLES else DEFAULT_STYLE
    return CURRENT_STYLE


def is_recoredbox() -> bool:
    return CURRENT_STYLE == "recoredbox"


def background_colors(tint: str, brightness: str = "dark", style: Optional[str] = None) -> Tuple[str, ...]:
    """1.4.4 (C238) : (BG, SURFACE, ELEV, BORDER, TEXT, DIM, FAINT) d'une teinte à une luminosité.
    1.5.0 (C267) : en style reCOREdbox, le fond sombre par défaut prend les gris neutres du style."""
    if tint == "default" and brightness == "dark" and (style or CURRENT_STYLE) == "recoredbox":
        return RECOREDBOX_DARK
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
    select = dim if CURRENT_STYLE != "recoredbox" or luminance(SURFACE) > 0.5 else mix(SURFACE, accent, 0.42)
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
    """Taille de police (points) : base x zoom, + `rel` points (titres)."""
    return (BASE_PT + rel) * _ZOOM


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
    # coins arrondis : boutons et champs / listes / cartes ; 1.5.0 (C267) : presque droits en reCOREdbox
    r6, r8, r10 = (p(3), p(4), p(6)) if rec else (p(6), p(8), p(10))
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
""" + (_recoredbox_rules() if rec else "")


def _recoredbox_rules() -> str:
    """1.5.0 (C267) : style reCOREdbox, ajouté après la feuille commune (les règles suivantes l'emportent) :
    plus dense, entrée du volet en gris neutre, en-têtes de table et barre du lecteur plus marqués."""
    p = px
    nav_on = mix(ELEV, TEXT, 0.06)
    head = mix(SURFACE, TEXT, 0.035)
    bar = mix(BG, "#000000", 0.45) if luminance(BG) < 0.5 else mix(BG, "#000000", 0.04)
    return f"""
QPushButton {{ padding: {p(4)}px {p(10)}px; min-height: {p(16)}px; }}
QPushButton[kind="nav"] {{ padding: {p(6)}px {p(10)}px; }}
QPushButton[kind="nav"]:checked {{ color: {TEXT}; background: {nav_on}; font-weight: 600; }}
QFrame[role="sidebar"] QPushButton[kind="nav"]:checked {{ background: {nav_on}; }}
QHeaderView::section {{ background: {head}; color: {DIM}; padding: {p(4)}px {p(8)}px; }}
QTableCornerButton::section {{ background: {head}; }}
QTreeWidget::item, QListWidget::item {{ padding: {p(3)}px {p(4)}px; }}
QFrame[role="bar"] {{ background: {bar}; }}
QFrame[role="bar"] QWidget {{ background: {bar}; }}
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {{ padding: {p(4)}px {p(7)}px; }}
"""


_SYSTEM_FAMILY: Optional[str] = None


def style_family() -> str:
    """1.5.0 (C267) : police du style. reCOREdbox : Inter si elle est installée, sinon celle du système ; Vibe :
    celle du système (retrouvée si on revient de reCOREdbox)."""
    global _SYSTEM_FAMILY
    try:
        from PySide6.QtGui import QFontDatabase, QGuiApplication

        if _SYSTEM_FAMILY is None:
            _SYSTEM_FAMILY = QGuiApplication.font().family()
        if CURRENT_STYLE == "recoredbox" and "Inter" in QFontDatabase.families():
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
    app.setFont(f)                              # type: ignore[attr-defined]
    app.setStyleSheet(stylesheet())             # type: ignore[attr-defined]

"""Couleurs du thème sans dépendance (lues aussi par l'écran de démarrage, avant Qt)."""

BG = "#0B0B0D"
SURFACE = "#121216"
ELEV = "#1A1A20"
TEXT = "#ECECF1"
DIM = "#8D8D99"

# ---- accents : identifiant -> couleur (le nom affiché est la clé i18n « theme.<identifiant> »)
DEFAULT_THEME = "violet"           # 1.5.0 (C267) : le violet des maquettes, celui du logo
# 1.4.0 (C50) : 12 couleurs nettement différentes (il y en avait 20, dont plusieurs presque identiques)
PALETTES = {
    "violet": "#7C5CE0",         # 1.5.0 (C267) : défaut, couleur du logo (remplace l'améthyste)
    "violet_light": "#B79CFF",   # défaut jusqu'à la 1.4.5
    "neon_violet": "#A855FF",
    "electric_blue": "#4D7CFF",
    "sky": "#7CC4FF",
    "turquoise": "#2EE6C5",
    "neon_green": "#39FF88",
    "lime": "#B6F23A",           # accent de la V0.1.0
    "yellow": "#F5FF3D",
    "amber": "#FFB020",
    "orange": "#FF8A2B",
    "red": "#FF3D5A",
    "hot_pink": "#FF3D9A",
    # 1.4.2 (C144) : profondes (ni néon ni pastel), dont un vrai vert franc
    "green": "#2FBF5B",
    "forest": "#4E9F63",
    "teal": "#2A9D8F",
    "royal_blue": "#4F74E3",
    "plum": "#A066C8",
    "bordeaux": "#C8465E",
    "copper": "#CD7A3C",
    "ochre": "#D19A2A",
    # 1.4.2 (C144) : douces
    "sage": "#9CC5A1",
    "periwinkle": "#A6B4F0",
    "rose": "#E8A0B4",
    "sand": "#E0C79A",
    # 1.4.4 (C226) : 16 couleurs par famille (vives, profondes, pastel), teintes bien espacées
    "fuchsia": "#E040FB",
    "aqua": "#22D3EE",
    "vermilion": "#FF5A36",
    "grass": "#5BE34A",
    "petrol": "#2B9AB5",
    "indigo": "#7666E0",
    "raspberry": "#D2477F",
    "brick": "#C95A3C",
    "olive": "#A3A132",
    "moss": "#7FA83F",
    "steel": "#5E8DBA",
    "lilac": "#C9B3F5",
    "pistachio": "#B8E6A0",
    "peach": "#F7B99A",
    "butter": "#F2E394",
    "powder_blue": "#A8D4F2",
    "seafoam": "#9EE3D2",
    "salmon": "#F4A09A",
    "orchid": "#E3A6E8",
    "mauve": "#D4A5C9",
    "ice": "#B5E8F0",
    "celery": "#D6EDA0",
    "spearmint": "#A8E8C0",
    # 1.5.0-rc.2 (C297, C299) : couleurs proposées par les styles reCOREdbox (bleu de Rekordbox) et macOS (bleu système)
    "rekordbox_blue": "#1F6FE5",          # 1.5.0-rc.3 (C297) : bleu de sélection de Rekordbox
    "apple_blue": "#0A84FF",
    # 1.5.0-rc.6 (C330) : famille Néon (couleurs saturées au maximum, façon tubes de néon)
    "neon_red": "#FF1744",
    "neon_orange": "#FF6E1A",
    "neon_yellow": "#FFF01F",
    "neon_lime": "#CCFF00",
    "neon_grass": "#39FF14",
    "neon_mint": "#00FF9C",
    "neon_cyan": "#00F0FF",
    "neon_azure": "#00B3FF",
    "neon_blue": "#2E5CFF",
    "neon_purple": "#BC13FE",
    "neon_magenta": "#FF00E6",
    "neon_pink": "#FF2E88",
}
STYLE_COLORS = ("rekordbox_blue", "apple_blue")    # hors familles : montrées en tête quand leur style est choisi
# 1.4.2 (C144) : familles présentées dans Paramètres ▸ Apparence (dans cet ordre)
FAMILIES = {
    # 1.5.0-rc.6 (C330) : Néon en tête (12 couleurs, du rouge au rose)
    "neon": ("neon_red", "neon_orange", "neon_yellow", "neon_lime", "neon_grass", "neon_mint", "neon_cyan",
             "neon_azure", "neon_blue", "neon_purple", "neon_magenta", "neon_pink"),
    # 1.4.4 (C226) : rangées par teinte (du rouge au rose), 16 par famille
    "vivid": ("red", "vermilion", "orange", "amber", "yellow", "lime", "grass", "neon_green", "turquoise", "aqua",
              "sky", "electric_blue", "violet_light", "neon_violet", "fuchsia", "hot_pink"),
    "deep": ("brick", "copper", "ochre", "olive", "moss", "forest", "green", "teal", "petrol", "steel", "royal_blue",
             "indigo", "violet", "plum", "raspberry", "bordeaux"),
    "soft": ("salmon", "peach", "sand", "butter", "celery", "pistachio", "sage", "spearmint", "seafoam", "ice",
             "powder_blue", "periwinkle", "lilac", "orchid", "mauve", "rose"),
}
# 1.4.4 (C226) : couleurs montrées directement dans Paramètres (« Toutes… » ouvre la grille des familles)
FEATURED = ("violet", "electric_blue", "turquoise", "neon_green", "amber", "red", "hot_pink")
# 1.4.4 (C226) : thèmes prêts à choisir ; 1.4.4 (C238) : (teinte du fond, luminosité, couleur). Les 6 premiers sont
# proposés à l'accueil.
THEMES = {
    "club": ("default", "dark", "violet"),
    "night": ("navy", "dark", "sky"),
    "forest": ("fir", "dark", "sage"),
    "coffee": ("brown", "dark", "amber"),
    "neon": ("default", "oled", "neon_green"),
    "daylight": ("default", "light", "royal_blue"),
    "prune": ("prune", "dark", "rose"),
    "ocean": ("ocean", "oled", "aqua"),
    "lagoon": ("lagoon", "dark", "turquoise"),
    "wine": ("wine", "dark", "bordeaux"),
    "paper": ("graphite", "light", "brick"),
    "mint": ("moss", "light", "forest"),
    "midnight": ("indigo", "oled", "lilac"),
    "contrast": ("high_contrast", "dark", "yellow"),
}
MIN_CONTRAST = 3.0            # accent lisible sur le fond des cartes (vérifié par les tests, C144)
# couleurs retirées -> la plus proche gardée (réglages des versions précédentes)
RETIRED = {"amethyst": "violet", "lavender": "violet_light", "cyan": "turquoise", "mint": "turquoise", "coral": "red",
           "magenta": "hot_pink", "pastel_pink": "hot_pink", "pastel_peach": "orange", "pastel_blue": "sky"}


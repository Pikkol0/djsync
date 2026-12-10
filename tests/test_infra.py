"""Settings, i18n, thème : infrastructure de la V1.1 (aucun écran requis)."""
import json

import pytest

from djsync import i18n
from djsync.models import JOB_STATUS_LABELS, PREFERENCE_LABELS, SEARCH_MODE_LABELS, DownloadJob, SearchMode, TrackResult, format_views
from djsync.settings import Settings, clamp_zoom


@pytest.fixture(autouse=True)
def _english():
    i18n.set_language("en")
    yield
    i18n.set_language("en")


# ------------------------------------------------------------------ i18n
def test_english_is_default_and_french_optional():
    assert i18n.get_language() == "en"
    assert i18n.t("tab.home") == "Home"
    i18n.set_language("fr")
    assert i18n.t("tab.home") == "Accueil"


def test_language_normalisation_and_fallbacks():
    assert i18n.set_language("FR_fr") == "fr"
    assert i18n.set_language("de") == "en"        # inconnue -> anglais
    assert i18n.t("no.such.key") == "no.such.key"  # jamais d'exception
    assert i18n.t("lib.tracks_many", n=5) == "5 tracks"
    assert i18n.t("lib.tracks_many") == "{n} tracks"   # paramètre manquant : texte brut, pas de crash


def test_catalogues_have_identical_keys_and_placeholders():
    import re
    en, fr = i18n.en.STRINGS, i18n.fr.STRINGS
    assert set(en) == set(fr), set(en) ^ set(fr)
    for key in en:
        assert sorted(re.findall(r"{(\w+)}", en[key])) == sorted(re.findall(r"{(\w+)}", fr[key])), key


def test_plural_rules():
    assert i18n.plural("lib.tracks_one", "lib.tracks_many", 1) == "1 track"
    assert i18n.plural("lib.tracks_one", "lib.tracks_many", 0) == "0 tracks"
    i18n.set_language("fr")
    assert i18n.plural("lib.tracks_one", "lib.tracks_many", 0) == "0 son"            # 1.4.2 (A2-8)
    assert i18n.plural("lib.tracks_one", "lib.tracks_many", 2) == "2 sons"


def test_model_labels_follow_the_language():
    assert SEARCH_MODE_LABELS[SearchMode.ALL] == "All"
    assert list(PREFERENCE_LABELS.values())[0] == "Automatic"
    job = DownloadJob(1, TrackResult("id", "t", "a"), status="downloading", percent=42)
    assert job.status_label == "Downloading 42 %"
    i18n.set_language("fr")
    assert SEARCH_MODE_LABELS[SearchMode.ALL] == "Tout"
    assert job.status_label == "Téléchargement 42 %"
    assert TrackResult("id", "t", "a", result_type="video").kind_label == "Vidéo"
    assert format_views(1250) == "1,2 k"
    i18n.set_language("en")
    assert format_views(1250) == "1.2 k" and format_views(None) == "—"


# --------------------------------------------------------------- settings
def test_settings_defaults_are_v11():
    s = Settings()
    assert (s.language, s.theme, s.zoom) == ("en", "rekordbox_blue", 100)          # 1.5.0 (C267) ; rc.2 (C297) : bleu Rekordbox


def test_settings_load_validates_and_roundtrips(tmp_path):
    f = tmp_path / "s.json"
    f.write_text(json.dumps({"zoom": 350, "language": "de", "volume": 9.0, "theme": "cyan", "geometry": "1x1"}))
    s = Settings.load(f)
    assert (s.zoom, s.language, s.volume, s.theme) == (200, "en", 1.0, "cyan")
    s.zoom, s.language = 130, "fr"
    s.save(f)
    again = Settings.load(f)
    assert (again.zoom, again.language) == (130, "fr")


def test_old_v010_settings_file_still_loads(tmp_path):
    f = tmp_path / "s.json"
    f.write_text(json.dumps({"forced_drive": "E", "exclude_words": "live", "geometry": "1200x700"}))
    s = Settings.load(f)
    assert s.forced_drive == "E" and s.language == "en" and s.zoom == 100


@pytest.mark.parametrize("raw, expected", [(50, 80), (85, 85), (100, 100), (149.6, 150), (999, 200), ("120", 120), (None, 100), ("x", 100)])
def test_clamp_zoom(raw, expected):
    assert clamp_zoom(raw) == expected


# ------------------------------------------------------------------ thème
def test_palettes():
    pytest.importorskip("PySide6")
    from djsync.ui import theme

    assert len(theme.PALETTES) == 50 and theme.DEFAULT_THEME == "violet"     # 1.4.0 (C50), 1.4.4 (C226), 1.5.0 (C267)
    from djsync.ui.palettes import FAMILIES, MIN_CONTRAST, STYLE_COLORS, SURFACE

    assert sorted([n for names in FAMILIES.values() for n in names] + list(STYLE_COLORS)) == sorted(theme.PALETTES)
    assert all(theme.contrast(c, SURFACE) >= MIN_CONTRAST for c in theme.PALETTES.values())
    for name, accent in theme.PALETTES.items():
        assert i18n.en.STRINGS[f"theme.{name}"] and i18n.fr.STRINGS[f"theme.{name}"]   # nom traduit
        colors = theme.palette_colors(accent)
        # texte posé sur l'accent lisible (le meilleur de noir/blanc donne toujours >= 4.4 : WCAG « grand texte » = 3)
        assert theme.contrast(colors["ACCENT"], colors["ON_ACCENT"]) >= 4.4, name
    assert theme.apply_palette("turquoise") == "turquoise" and theme.ACCENT == "#2EE6C5"
    assert theme.apply_palette("cyan") == "turquoise"                 # couleur retirée : la plus proche
    assert theme.apply_palette("inconnu") == "violet" and theme.ACCENT == "#7C5CE0"
    assert theme.ACCENT in theme.stylesheet()


def test_zoom_is_fixed_by_the_setting_only():
    """V0.3.0 : plus de zoom automatique selon la taille de la fenêtre ; Qt gère le DPI."""
    pytest.importorskip("PySide6")
    from djsync.ui import theme

    try:
        assert theme.set_zoom(100) == 1.0 and theme.px(32) == 32
        theme.set_zoom(150)
        assert theme.px(32) == 48 and theme.font_pt() == (theme.BASE_PT - (1.0 if theme.is_recoredbox() else 0.0)) * 1.5   # 1.5.0-rc.2 (C295)
        assert theme.set_zoom(999) == 2.0 and theme.set_zoom(10) == 0.8   # bornes 80-200 %
        assert not hasattr(theme, "update_auto")
    finally:
        theme.set_zoom(100)


def test_settings_migration_enables_pdb_growth(tmp_path):
    """V1.0.0 : des réglages enregistrés avec l'ajout de pages désactivé passent à « activé » (une fois) ;
    l'utilisateur peut ensuite le désactiver, ce choix est respecté."""
    import json

    from djsync.settings import Settings

    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"pdb_allow_growth": False, "language": "fr"}), encoding="utf-8")
    s = Settings.load(path)
    assert s.pdb_allow_growth and s.settings_version == 3 and s.language == "fr"   # 1.3.0-rc.3 : migration 2 (C32) ; 1.5.0-rc.2 : 3 (C290)
    s.pdb_allow_growth = False
    s.save(path)
    assert Settings.load(path).pdb_allow_growth is False


def test_offline_errors_get_a_clear_message():
    """Sans Internet : message clair au lieu de « HTTPSConnectionPool… Max retries exceeded »."""
    import requests

    from djsync.ui.controller import is_offline_error

    raw = ("HTTPSConnectionPool(host='music.youtube.com', port=443): Max retries exceeded with url: / "
           "(Caused by NameResolutionError(...))")
    assert is_offline_error(requests.ConnectionError(raw)) and is_offline_error(Exception(raw))
    assert is_offline_error(Exception("ERROR: [youtube] x: Unable to download webpage: <urlopen error [Errno 11001] "
                                      "getaddrinfo failed>"))
    assert not is_offline_error(Exception("ERROR: [youtube] x: Video unavailable"))

"""1.5.0-rc.8 : B159, boutons d'une sélection jamais cachés sous le lecteur flottant (Liquid)."""
from __future__ import annotations

import pytest

from .qt_util import pump
from .test_v122 import demo, usb  # noqa: F401  (fixtures)
from .test_v150_rc3 import _use, quiet  # noqa: F401  (fixture)


@pytest.mark.parametrize("key", ["search", "hq", "import"])
def test_b159_selection_buttons_stay_above_the_floating_player(quiet, key):  # noqa: F811
    """La barre d'actions arrive après le premier affichage (liste vide qui touche le bas) : la place du lecteur
    doit déjà être gardée. Rechercher : même cas quand la recherche part de l'Accueil (tableau montré d'emblée)."""
    _use(quiet, "ios")
    page = quiet.views[key]
    if key == "search":
        page.start_box.hide()
        page.table.show()
    quiet.show_view(key)
    assert pump(quiet, 3, lambda: page.property("liquidUnder") is not None)
    page.sel_bar.show()
    pump(quiet, 0.3, lambda: False)
    bar = quiet.player_bar
    low = page.sel_bar.mapTo(quiet, page.sel_bar.rect().bottomLeft()).y()
    top = bar.mapTo(quiet, bar.rect().topLeft()).y()
    assert low < top, f"{key}: buttons end at {low}, player starts at {top}"

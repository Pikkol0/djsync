"""1.5.0-rc.7 (C352, refait en C353) : quantité de détails à l'écran.

Trois niveaux (Paramètres ▸ Général ▸ Aide à l'écran, et page « Presque prêt » de l'accueil) :
  « all »        complet (par défaut) : tout ;
  « essential »  essentiel : les chiffres (compteurs, tailles, résumés) et les détails, sans les phrases d'aide ;
  « minimal »    minimaliste : le minimum pour comprendre et agir : ni aide, ni chiffres, ni détails secondaires.
Trois genres marqués : `help_text()` (phrase qui explique), `metric()` (chiffre, compteur, taille, résumé chiffré),
`detail()` (élément secondaire qui n'est pas forcément du texte : légende, barre d'espace, sous-ligne d'état,
précision technique). Les titres, noms des sons et leurs données (artiste, BPM, tonalité…), les boutons, les alertes
et les messages d'état ne sont jamais touchés. Les infobulles ont leur propre réglage (C219).
Anciens réglages (C352) : « metrics » devient « essential », « help » devient « all ».

Fonctionnement : chaque élément marqué porte la propriété `textKind` et un filtre d'événements qui lui est propre
(pas de filtre sur toute l'application : coût nul pour le reste). Quand le niveau le cache, il est caché à chaque
affichage ; quand le niveau change, seuls les éléments cachés par ce module sont réaffichés (un élément que la page a
caché elle-même reste caché). Rien n'est reconstruit. `on_change()` : pour ce qui ne se cache pas widget par widget
(colonne de compteurs d'une arborescence).
"""
from __future__ import annotations

from typing import Any, Optional

from PySide6.QtCore import QEvent, QObject

LEVELS = ("all", "essential", "minimal")
OLD = {"metrics": "essential", "help": "all"}      # réglages de C352
HELP = "help"
METRIC = "metric"
DETAIL = "detail"
KINDS = (HELP, METRIC, DETAIL)
_listeners: list = []
_level = "all"
_busy = False
_filter: Optional["_Filter"] = None


def level() -> str:
    return _level


def shows(kind: str) -> bool:
    """Le texte de ce genre est-il montré au niveau actuel ?"""
    if _level == "all" or kind not in KINDS:
        return True
    if _level == "minimal":
        return False
    return kind != HELP                                  # essentiel : chiffres et détails, sans aide


def normalize(value: Any) -> str:
    """Niveau valide (les anciens niveaux de C352 sont convertis)."""
    value = OLD.get(value, value)
    return value if value in LEVELS else "all"


def on_change(callback: Any) -> None:
    """Appelé (sans argument) après chaque changement de niveau."""
    _listeners.append(callback)


def _hide(w: Any) -> None:
    global _busy
    _busy = True
    try:
        w.setProperty("densityHidden", True)
        w.hide()
    finally:
        _busy = False


class _Filter(QObject):
    def eventFilter(self, obj: Any, e: Any) -> bool:  # noqa: N802 (API Qt)
        et = e.type()
        if et == QEvent.Show:
            kind = obj.property("textKind")
            if kind and not shows(kind):
                _hide(obj)
        elif et == QEvent.Hide and not _busy:
            try:
                if obj.isHidden():                    # caché par la page elle-même (pas par un parent caché)
                    obj.setProperty("densityHidden", False)
            except RuntimeError:
                pass
        return False


def _the_filter() -> "_Filter":
    global _filter
    if _filter is None:
        _filter = _Filter()
    return _filter


def mark(w: Any, kind: str) -> Any:
    """Marque `w` comme texte d'aide ou chiffre ; le rend tout de suite (pour l'écrire en ligne)."""
    if w is None:
        return w
    w.setProperty("textKind", kind)
    w.installEventFilter(_the_filter())
    if not shows(kind) and not w.isHidden():
        _hide(w)
    return w


def help_text(w: Any) -> Any:
    return mark(w, HELP)


def metric(w: Any) -> Any:
    return mark(w, METRIC)


def detail(w: Any) -> Any:
    return mark(w, DETAIL)


def set_level(value: str) -> None:
    """Change le niveau et l'applique tout de suite à tous les textes marqués."""
    global _level
    _level = normalize(value)
    try:
        from PySide6.QtWidgets import QApplication

        widgets = QApplication.allWidgets() if QApplication.instance() else []
    except Exception:  # noqa: BLE001
        widgets = []
    for w in widgets:
        try:
            kind = w.property("textKind")
            if not kind:
                continue
            if not shows(kind):
                if not w.isHidden():
                    _hide(w)
            elif w.property("densityHidden"):
                w.setProperty("densityHidden", False)
                if w.parentWidget() is not None:          # B152 : jamais de fenêtre éclair
                    w.show()
        except RuntimeError:
            continue
    for cb in list(_listeners):
        try:
            cb()
        except RuntimeError:                                  # widget détruit
            _listeners.remove(cb)
        except Exception:  # noqa: BLE001
            pass

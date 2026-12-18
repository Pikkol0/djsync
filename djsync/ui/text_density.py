"""1.5.0-rc.7 (C352) : quantité de texte à l'écran.

Quatre niveaux (Paramètres ▸ Général ▸ Aide à l'écran, et page « Presque prêt » de l'accueil) :
  « all »      tout (par défaut) ;
  « metrics »  les chiffres (compteurs, tailles, résumés), sans les phrases d'aide ;
  « help »     les phrases d'aide, sans les chiffres ;
  « minimal »  ni aide ni chiffres.
Les titres, noms des sons et leurs données (artiste, BPM, tonalité…), les boutons, les alertes et les messages
d'état ne sont jamais touchés : seuls les textes marqués ici par `help_text()` ou `metric()` le sont. Les
infobulles ont leur propre réglage (C219).

Fonctionnement : chaque texte marqué porte la propriété `textKind` et un filtre d'événements qui lui est propre
(pas de filtre sur toute l'application : coût nul pour le reste). Quand le niveau le cache, il est caché à chaque
affichage ; quand le niveau change, seuls les textes cachés par ce module sont réaffichés (un texte que la page a
caché elle-même reste caché). Rien n'est reconstruit.
"""
from __future__ import annotations

from typing import Any, Optional

from PySide6.QtCore import QEvent, QObject

LEVELS = ("all", "metrics", "help", "minimal")
HELP = "help"
METRIC = "metric"
_level = "all"
_busy = False
_filter: Optional["_Filter"] = None


def level() -> str:
    return _level


def shows(kind: str) -> bool:
    """Le texte de ce genre est-il montré au niveau actuel ?"""
    if _level == "all" or kind not in (HELP, METRIC):
        return True
    if _level == "minimal":
        return False
    return (kind == METRIC) == (_level == "metrics")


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


def set_level(value: str) -> None:
    """Change le niveau et l'applique tout de suite à tous les textes marqués."""
    global _level
    _level = value if value in LEVELS else "all"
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

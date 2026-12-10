"""1.5.0-rc.2 (C289, C291) : vues de la fenêtre construites à la demande après un changement d'apparence.

Changer la couleur, le style, le fond, la langue ou le zoom reconstruisait TOUTES les vues d'un coup (B23), et
Qt redessinait chaque widget de l'ancienne et de la nouvelle interface : 2 à 3 s de gel. Désormais seule la vue
affichée est reconstruite tout de suite ; les autres le sont à leur première ouverture (ou quand du code les
demande par `views[clé]`), dans l'apparence du moment.

Interface d'un dictionnaire, sauf :
  * `clé in views`, `list(views)`, `len(views)` : toutes les vues connues (construites ou non) ;
  * `views[clé]` : la vue, construite au besoin ;
  * `views.get(clé)`, `values()`, `items()` : seulement les vues déjà construites (rien n'est construit).
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Iterator, List, Optional


class LazyViews:
    def __init__(self, order: List[str], factory: Callable[[str], Any]) -> None:
        self._order = list(order)
        self._factory = factory
        self._built: Dict[str, Any] = {}

    # ---------------------------------------------------------------- dictionnaire
    def __getitem__(self, key: str) -> Any:
        if key not in self._order:
            raise KeyError(key)
        view = self._built.get(key)
        if view is None:
            view = self._built[key] = self._factory(key)
        return view

    def __setitem__(self, key: str, view: Any) -> None:
        if key not in self._order:
            self._order.append(key)
        self._built[key] = view

    def __contains__(self, key: object) -> bool:
        return key in self._order

    def __iter__(self) -> Iterator[str]:
        return iter(list(self._order))

    def __len__(self) -> int:
        return len(self._order)

    def keys(self) -> List[str]:
        return list(self._order)

    def get(self, key: str, default: Any = None) -> Any:
        return self._built.get(key, default)

    def values(self) -> List[Any]:
        return [self._built[k] for k in self._order if k in self._built]

    def items(self) -> List[tuple]:
        return [(k, self._built[k]) for k in self._order if k in self._built]

    # ---------------------------------------------------------------- construction
    def is_built(self, key: str) -> bool:
        return key in self._built

    def build_all(self) -> None:
        for key in self._order:
            self[key]

    def pending(self) -> List[str]:
        return [k for k in self._order if k not in self._built]

    def build_next(self) -> Optional[str]:
        """Construit la prochaine vue manquante (temps libre) ; None quand tout est construit."""
        for key in self._order:
            if key not in self._built:
                self[key]
                return key
        return None

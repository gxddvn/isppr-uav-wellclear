"""Геометрія зустрічі: де й коли двоє зблизяться найбільше й коли порушать безпечну відстань."""

from omyn.core.encounter.geometry import Closest, Relative, closest, entry
from omyn.core.encounter.pairs import Ahead, Apart, Encounter, Meeting, encounters, look_ahead

__all__ = [
    "Ahead",
    "Apart",
    "Closest",
    "Encounter",
    "Meeting",
    "Relative",
    "closest",
    "encounters",
    "entry",
    "look_ahead",
]

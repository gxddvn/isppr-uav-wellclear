"""Геометрія зустрічі: де й коли двоє зблизяться найбільше й коли порушать безпечну відстань."""

from omyn.core.encounter.geometry import Approach, Relative, approach, entry, nearness, violates
from omyn.core.encounter.pairs import Ahead, Apart, Encounter, Meeting, encounters, look_ahead

__all__ = [
    "Ahead",
    "Apart",
    "Approach",
    "Encounter",
    "Meeting",
    "Relative",
    "approach",
    "encounters",
    "entry",
    "look_ahead",
    "nearness",
    "violates",
]

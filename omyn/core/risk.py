"""
Ризик зустрічі від 0 до 1 і чому він такий.

    ризик = найбільше за прогноз (1 − t/T) / (1 + q²)  ×  (1 − w·(1 − v/V))

    t — коли це буде, T — довжина прогнозу;
    q — відстань тоді, у Well Clear: по карті в його радіусах, по висоті в його висотах;
    v — швидкість зближення, V — FAST_CLOSING, w — CLOSING_WEIGHT.

Ризик — не рівень тривоги: рівень залежить лише від часу до порушення, а ризик ще й від того, наскільки близько
розійдуться. Рівень каже, коли діяти, ризик — що небезпечніше.

Ризик від кількох загроз разом — найбільший з них. Не середнє: воно меншало б від кожного далекого апарата. І не
сума: кілька далеких разом не стають небезпекою.
"""

from dataclasses import dataclass
from enum import StrEnum

from omyn.core import config
from omyn.core.encounter import Encounter


class ReasonCode(StrEnum):
    TIME = "time"  # скільки секунд до порушення, а якщо його не буде — до найближчої точки
    HORIZONTAL = "horizontal"  # на скільки метрів розійдуться по карті
    VERTICAL = "vertical"  # і по висоті
    CLOSING = "closing"  # швидкість зближення, м/с


@dataclass(frozen=True, slots=True)
class Reason:
    code: ReasonCode
    value: float
    weight: float  # наскільки ця складова небезпечна сама по собі, від 0 до 1


@dataclass(frozen=True, slots=True)
class Risk:
    value: float
    reasons: tuple[Reason, ...]  # три найважливіші, найважливіша перша


def assess(encounter: Encounter) -> Risk:
    fast = min(encounter.closing / config.FAST_CLOSING, 1.0)
    value = encounter.exposure * (1 - config.CLOSING_WEIGHT * (1 - fast))
    return Risk(value, _reasons(encounter, fast))


def _reasons(encounter: Encounter, fast: float) -> tuple[Reason, ...]:
    size = encounter.size
    time = encounter.closest_in if encounter.violation_in is None else encounter.violation_in
    horizontal, vertical = encounter.closest.horizontal, abs(encounter.closest.vertical)
    reasons = [
        Reason(ReasonCode.TIME, time, max(1 - time / config.FORECAST_S, 0.0)),
        Reason(ReasonCode.HORIZONTAL, horizontal, 1 / (1 + (horizontal / size.radius) ** 2)),
        Reason(ReasonCode.VERTICAL, vertical, 1 / (1 + (vertical / size.height) ** 2)),
        Reason(ReasonCode.CLOSING, encounter.closing, fast),
    ]
    return tuple(sorted(reasons, key=lambda reason: -reason.weight)[:3])

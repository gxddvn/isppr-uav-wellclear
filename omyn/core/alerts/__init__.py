"""
Рівні тривоги за часом до порушення Well Clear.

Рівень зростає одразу, а спадає лише тоді, коли HOLD_S секунд поспіль небезпека була меншою. Прогноз збігається з
польотом, тому підтверджувати тривогу кількома перевірками, як це робить DAIDALUS, не треба.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum

from omyn.core import config
from omyn.core.encounter import Encounter

Pair = tuple[str, str]


class Level(StrEnum):
    CALM = "calm"
    WARNING = "warning"  # до порушення менше ніж WARNING_S
    DANGER = "danger"  # менше ніж DANGER_S
    VIOLATION = "violation"  # усередині Well Clear
    CRITICAL = "critical"  # усередині NMAC: ще не удар, але майже

    @property
    def rank(self) -> int:
        """Що більше, то небезпечніше. Самі рівні не порівнюємо: як рядки вони стоять за абеткою."""
        return RANKS[self]


RANKS = {level: rank for rank, level in enumerate(Level)}


@dataclass(frozen=True, slots=True)
class Alert:
    encounter: Encounter
    level: Level
    calmer_since: float | None = None  # від якої миті небезпека менша за рівень
    calmer: Level = Level.CALM  # найбільша, яку бачили відтоді

    @property
    def pair(self) -> Pair:
        return self.encounter.one, self.encounter.other


def level_of(encounter: Encounter) -> Level:
    """Наскільки зустріч небезпечна просто зараз, без утримання."""
    if encounter.nmac_in == 0:
        return Level.CRITICAL
    if encounter.violation_in is None or encounter.violation_in > config.WARNING_S:
        return Level.CALM
    if encounter.violation_in == 0:
        return Level.VIOLATION
    return Level.DANGER if encounter.violation_in <= config.DANGER_S else Level.WARNING


def watch(before: Mapping[Pair, Alert], encounters: Iterable[Encounter], time: float) -> dict[Pair, Alert]:
    """Тривоги в цю мить. Спокійних тут немає. З порожнім before рівні будуть такими, як є, без утримання."""
    alerts = {}
    for encounter in encounters:
        pair = encounter.one, encounter.other
        alert = _held(before.get(pair), encounter, time)
        if alert.level is not Level.CALM:
            alerts[pair] = alert
    return alerts


def _held(before: Alert | None, encounter: Encounter, time: float) -> Alert:
    level = level_of(encounter)
    if before is None or level.rank >= before.level.rank:
        return Alert(encounter, level)
    if before.calmer_since is None:
        return Alert(encounter, before.level, time, level)
    calmer = max(before.calmer, level, key=lambda one: one.rank)
    if time - before.calmer_since < config.HOLD_S:
        return Alert(encounter, before.level, before.calmer_since, calmer)
    if level is calmer:
        return Alert(encounter, level)
    return Alert(encounter, calmer, time, level)


__all__ = ["Alert", "Level", "Pair", "level_of", "watch"]

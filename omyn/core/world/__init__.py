"""
Що є на сцені: апарати, сценарій і знімок політу.

Усе незмінне: дія людини створює новий сценарій, крок політу — новий знімок.
"""

from dataclasses import dataclass
from enum import StrEnum

from omyn.core.config import STEP_S


class Kind(StrEnum):
    QUADCOPTER = "quadcopter"
    FPV = "fpv"
    WING = "wing"
    PLANE = "plane"
    HELICOPTER = "helicopter"


@dataclass(frozen=True, slots=True)
class Place:
    """Де апарат і куди дивиться."""

    x: float
    y: float
    altitude: float
    course: float


@dataclass(frozen=True, slots=True)
class Aircraft:
    """Апарат у сценарії."""

    id: str
    kind: Kind
    number: int  # назву «Квадрокоптер 1» складає сторінка: ядро слів не знає
    start: Place
    speed: float
    turn_rate: float = 0.0  # градуси за секунду, плюс — праворуч. Поки маршрутів немає, апарат кружляє


@dataclass(frozen=True, slots=True)
class Scenario:
    """Те, що зібрала людина. Політ його не міняє."""

    aircraft: tuple[Aircraft, ...]


@dataclass(frozen=True, slots=True)
class Flight:
    """Одна мить польоту. Місця стоять у тому самому порядку, що й апарати в сценарії."""

    step: int
    places: tuple[Place, ...]

    @property
    def time(self) -> float:
        return self.step * STEP_S

    @classmethod
    def begin(cls, scenario: Scenario) -> "Flight":
        return cls(step=0, places=tuple(aircraft.start for aircraft in scenario.aircraft))

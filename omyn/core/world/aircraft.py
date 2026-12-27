"""Апарати: дрони, якими керує оператор, і літаки з гелікоптерами, з якими треба розійтися."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from omyn.core import config
from omyn.core.config import Limits


class Kind(StrEnum):
    QUADCOPTER = "quadcopter"
    FPV = "fpv"
    WING = "wing"
    PLANE = "plane"
    HELICOPTER = "helicopter"


DRONES = frozenset({Kind.QUADCOPTER, Kind.FPV, Kind.WING})
LIMITS: Mapping[Kind, Limits] = {
    Kind.QUADCOPTER: config.QUADCOPTER,
    Kind.FPV: config.FPV,
    Kind.WING: config.WING,
    Kind.PLANE: config.PLANE,
    Kind.HELICOPTER: config.HELICOPTER,
}


@dataclass(frozen=True, slots=True)
class Place:
    """Де апарат і куди дивиться."""

    x: float
    y: float
    altitude: float
    course: float


@dataclass(frozen=True, slots=True)
class Waypoint:
    """Точка маршруту. Висота й швидкість — ті, з якими апарат до неї прилітає."""

    x: float
    y: float
    altitude: float
    speed: float | None = None  # None — звичайна швидкість апарата


class AtEnd(StrEnum):
    """Що робити після останньої точки маршруту."""

    HOVER = "hover"
    REPEAT = "repeat"  # знову до першої точки
    BACK = "back"  # до місця старту; хто не вміє зависати, кружляє там
    AHEAD = "ahead"  # далі прямо


@dataclass(frozen=True, slots=True)
class Aircraft:
    """Апарат у сценарії. Без маршруту летить прямо своїм курсом."""

    id: str
    kind: Kind
    number: int  # назву «Квадрокоптер 1» складає сторінка: ядро слів не знає
    start: Place
    speed: float
    route: tuple[Waypoint, ...] = ()
    at_end: AtEnd = AtEnd.AHEAD
    name: str | None = None  # лише якщо людина дала свою
    turn_rate: float = 0.0  # градуси за секунду. Тимчасово, доки рух не вміє маршрутів (UW-CORE-003)

    @property
    def is_drone(self) -> bool:
        """Поради отримують лише дрони, решта летить своїм шляхом."""
        return self.kind in DRONES

    @property
    def limits(self) -> Limits:
        return LIMITS[self.kind]

    @property
    def can_hover(self) -> bool:
        return self.limits.slowest == 0

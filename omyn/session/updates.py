"""Що сесія розповідає про себе: сцена, розраховані шляхи, знімок польоту."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from omyn.core.motion import Route
from omyn.core.world import Scenario


class State(StrEnum):
    STOPPED = "stopped"
    FLYING = "flying"
    PAUSED = "paused"


@dataclass(frozen=True, slots=True)
class Scene:
    """Що стоїть на сцені. Приходить, коли щось із цього змінилося."""

    scenario: Scenario
    can_undo: bool
    can_redo: bool
    unsaved: bool
    type: Literal["scene"] = "scene"


@dataclass(frozen=True, slots=True)
class Routes:
    """Шляхи всіх апаратів. Приходять, коли хтось летітиме інакше або шлях продовжено."""

    routes: tuple[Route, ...]
    type: Literal["routes"] = "routes"


@dataclass(frozen=True, slots=True)
class AircraftNow:
    id: str
    x: float
    y: float
    altitude: float
    min_altitude: float  # район під апаратом: нижче дрону не можна
    course: float
    speed: float


@dataclass(frozen=True, slots=True)
class Frame:
    """Де всі зараз."""

    time: float
    state: State
    rate: float  # у скільки разів швидше за справжній час
    since: float  # від цієї секунди
    till: float  # до цієї політ можна перемотати
    aircraft: tuple[AircraftNow, ...]
    type: Literal["frame"] = "frame"


Update = Scene | Routes | Frame

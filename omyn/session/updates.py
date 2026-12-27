"""Що сесія розповідає про себе: сцена, знімок політу, події."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from omyn.core.world import Aircraft


class State(StrEnum):
    STOPPED = "stopped"
    FLYING = "flying"
    PAUSED = "paused"


@dataclass(frozen=True, slots=True)
class Scene:
    """Що стоїть на сцені. Приходить, коли змінився сценарій."""

    aircraft: tuple[Aircraft, ...]
    type: Literal["scene"] = "scene"


@dataclass(frozen=True, slots=True)
class AircraftNow:
    id: str
    x: float
    y: float
    altitude: float
    course: float
    speed: float


@dataclass(frozen=True, slots=True)
class Frame:
    """Де всі зараз."""

    time: float
    state: State
    aircraft: tuple[AircraftNow, ...]
    type: Literal["frame"] = "frame"


@dataclass(frozen=True, slots=True)
class Marked:
    """Програма почула клік по апарату. Тимчасове, як і команда Mark."""

    aircraft: str
    time: float
    type: Literal["marked"] = "marked"


Update = Scene | Frame | Marked

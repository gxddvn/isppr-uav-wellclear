"""Сценарій: усе, що зібрала людина. Політ його не міняє."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

from omyn.core import config
from omyn.core.world.aircraft import Aircraft
from omyn.core.world.obstacle import Obstacle


class Control(StrEnum):
    """Хто маневрує, коли є загроза."""

    ADVISE = "advise"  # програма лише радить
    ACT = "act"  # маневрує сама, якщо оператор не відповів


@dataclass(frozen=True, slots=True)
class City:
    """Яке це місто. Сама карта — окремий файл: вона велика й від дій людини не міняється."""

    id: str  # номер місця в OpenStreetMap: relation/421866
    name: str
    center: tuple[float, float]  # широта й довгота точки, від якої рахуємо метри


@dataclass(frozen=True, slots=True)
class Scenario:
    aircraft: tuple[Aircraft, ...] = ()
    obstacles: tuple[Obstacle, ...] = ()
    city: City | None = None
    min_altitude: float = config.MIN_ALTITUDE  # де району немає або йому нічого не задано
    districts: Mapping[str, float] = field(default_factory=dict)  # район → мінімальна висота; створюємо щоразу новий
    control: Control = Control.ADVISE

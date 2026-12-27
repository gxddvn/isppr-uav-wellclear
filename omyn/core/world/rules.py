"""Що може стояти на сцені. Ті самі правила для правок людини й для файлів."""

import math
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum

from omyn.core import config
from omyn.core.world.aircraft import Aircraft, AtEnd, Place, Waypoint
from omyn.core.world.obstacle import Obstacle
from omyn.core.world.scenario import Scenario


class FaultCode(StrEnum):
    """Що не так. Словами це пояснює сторінка."""

    BAD_PLACE = "bad_place"  # далеко від міста або не число
    BAD_ALTITUDE = "bad_altitude"
    BAD_SPEED = "bad_speed"  # цей тип апарата так не літає
    BAD_SIZE = "bad_size"
    CANNOT_HOVER = "cannot_hover"  # літак і дрон-крило не зависають
    SAME_ID = "same_id"
    TOO_MANY = "too_many"


@dataclass(frozen=True, slots=True)
class Fault:
    code: FaultCode
    id: str | None = None  # з яким об'єктом чи районом
    least: float | None = None  # дозволені межі, якщо йдеться про число
    most: float | None = None


def find_fault(scenario: Scenario) -> Fault | None:
    """Перше, що не так зі сценарієм."""
    return next(_faults(scenario), None)


def _faults(scenario: Scenario) -> Iterator[Fault]:
    for objects, most in ((scenario.aircraft, config.MOST_AIRCRAFT), (scenario.obstacles, config.MOST_OBSTACLES)):
        if len(objects) > most:
            yield Fault(FaultCode.TOO_MANY, most=most)
    if scenario.city and not (abs(scenario.city.center[0]) <= 85 and abs(scenario.city.center[1]) <= 180):
        yield Fault(FaultCode.BAD_PLACE, scenario.city.id)  # градуси; біля самих полюсів пласкої карти не буває
    ids = Counter([aircraft.id for aircraft in scenario.aircraft] + [obstacle.id for obstacle in scenario.obstacles])
    yield from (Fault(FaultCode.SAME_ID, id) for id, count in ids.items() if count > 1)

    for district, altitude in ((None, scenario.min_altitude), *scenario.districts.items()):
        yield from _number(FaultCode.BAD_ALTITUDE, district, altitude, 0, config.HIGHEST_DISTRICT)
    for aircraft in scenario.aircraft:
        yield from _aircraft(aircraft)
    for obstacle in scenario.obstacles:
        yield from _obstacle(obstacle)


def _aircraft(aircraft: Aircraft) -> Iterator[Fault]:
    limits, route = aircraft.limits, aircraft.route
    if len(route) > config.MOST_POINTS:
        yield Fault(FaultCode.TOO_MANY, aircraft.id, most=config.MOST_POINTS)
    if not math.isfinite(aircraft.start.course):
        yield Fault(FaultCode.BAD_PLACE, aircraft.id)
    places: tuple[Place | Waypoint, ...] = (aircraft.start, *route)
    for place in places:
        yield from _place(aircraft.id, place.x, place.y)
        yield from _number(FaultCode.BAD_ALTITUDE, aircraft.id, place.altitude, 0, config.HIGHEST)

    slowest = max(limits.slowest, config.SLOWEST_ON_ROUTE) if route else limits.slowest
    for speed in (aircraft.speed, *(point.speed for point in route if point.speed is not None)):
        yield from _number(FaultCode.BAD_SPEED, aircraft.id, speed, slowest, limits.fastest)
    if aircraft.at_end is AtEnd.HOVER and not aircraft.can_hover:
        yield Fault(FaultCode.CANNOT_HOVER, aircraft.id)


def _obstacle(obstacle: Obstacle) -> Iterator[Fault]:
    yield from _place(obstacle.id, obstacle.x, obstacle.y)
    yield from _number(FaultCode.BAD_ALTITUDE, obstacle.id, obstacle.bottom, 0, config.HIGHEST)
    yield from _number(FaultCode.BAD_SIZE, obstacle.id, obstacle.top, 0, config.HIGHEST)
    yield from _number(FaultCode.BAD_SIZE, obstacle.id, obstacle.radius, 0, config.WIDEST)
    if obstacle.top <= obstacle.bottom or obstacle.radius == 0:
        yield Fault(FaultCode.BAD_SIZE, obstacle.id)


def _place(id: str, x: float, y: float) -> Iterator[Fault]:
    if not math.hypot(x, y) <= config.FARTHEST:  # саме так: NaN не менший і не більший ні за що
        yield Fault(FaultCode.BAD_PLACE, id, most=config.FARTHEST)


def _number(code: FaultCode, id: str | None, value: float, least: float, most: float) -> Iterator[Fault]:
    if not least <= value <= most:
        yield Fault(code, id, least, most)

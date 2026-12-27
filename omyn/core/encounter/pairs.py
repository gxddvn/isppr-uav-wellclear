"""Усі зустрічі, які бачить прогноз: дрон з іншим апаратом або з перешкодою."""

import math
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum

import numpy as np
from numpy.typing import NDArray

from omyn.core import config
from omyn.core.config import Zone
from omyn.core.encounter.geometry import Numbers, Relative, closest, entry
from omyn.core.motion import Flight, State
from omyn.core.world import Obstacle, ObstacleKind


class Meeting(StrEnum):
    HEAD_ON = "head_on"
    OVERTAKING = "overtaking"
    CROSSING = "crossing"
    OBSTACLE = "obstacle"
    ZONE = "zone"  # заборонена зона


@dataclass(frozen=True, slots=True)
class Apart:
    """Скільки метрів між двома. Для перешкоди — до її краю: 0, якщо апарат над нею або на її висоті."""

    horizontal: float
    vertical: float  # плюс — інший вище


@dataclass(frozen=True, slots=True)
class Encounter:
    """Дрон one зустрічається з other. Час — від цієї миті, секунди."""

    one: str
    other: str
    meeting: Meeting
    now: Apart
    closest: Apart
    closest_in: float
    x: float  # де тоді буде дрон
    y: float
    altitude: float
    zones: float  # на скільки Well Clear розійдуться: менше 1 — порушення, 0 — удар
    closing: float  # швидкість зближення до найближчої точки, м/с; якщо вже розлітаються — 0
    violation_in: float | None  # через скільки порушать Well Clear, 0 — уже
    nmac_in: float | None  # і критичне зближення


@dataclass(frozen=True, eq=False, slots=True)
class Ahead:
    """Де будуть усі апарати протягом прогнозу. Рядок — апарат, стовпчик — мить."""

    times: Numbers  # від цієї миті
    x: Numbers
    y: Numbers
    z: Numbers


def look_ahead(flight: Flight, seconds: float = config.FORECAST_S) -> Ahead:
    times = np.arange(0, seconds + config.FORECAST_STEP_S / 2, config.FORECAST_STEP_S)
    if not flight.flying:
        nothing = np.empty((0, len(times)))
        return Ahead(times, nothing, nothing, nothing)
    x, y, z = zip(*(one.track.places(flight.time + times) for one in flight.flying), strict=True)
    return Ahead(times, np.stack(x), np.stack(y), np.stack(z))


def encounters(flight: Flight, obstacles: tuple[Obstacle, ...]) -> list[Encounter]:
    """Усі, хто протягом прогнозу підійде до дрона хоча б на FAR_AWAY безпечних відстаней."""
    ahead = look_ahead(flight)
    return [*_with_aircraft(flight, ahead), *_with_obstacles(flight, obstacles, ahead)]


def _with_aircraft(flight: Flight, ahead: Ahead) -> Iterator[Encounter]:
    drone = np.array([one.aircraft.is_drone for one in flight.flying], dtype=bool)
    first, second = np.triu_indices(len(drone), 1)
    first, second = np.where(drone[first], first, second), np.where(drone[first], second, first)  # першим — дрон
    small = drone[first] & drone[second]
    radius, height = _sizes(small, config.WELL_CLEAR_DRONES, config.WELL_CLEAR_MANNED)
    boxes = [(a.min(axis=1), a.max(axis=1)) for a in (ahead.x, ahead.y, ahead.z)]
    near = drone[first] & _may_meet(
        [(low[first], high[first]) for low, high in boxes],
        [(low[second], high[second]) for low, high in boxes],
        (config.FAR_AWAY * radius, config.FAR_AWAY * height),
    )
    if not near.any():
        return
    first, second, small, radius, height = first[near], second[near], small[near], radius[near], height[near]
    x, y, z = (a[second] - a[first] for a in (ahead.x, ahead.y, ahead.z))
    where = Relative(ahead.times, x, y, z)
    found = closest(where, radius, height)
    violation = entry(where, radius, height)
    nmac = entry(where, *_sizes(small, config.NMAC_DRONES, config.NMAC_MANNED))
    for pair in np.flatnonzero(found.zones <= config.FAR_AWAY):
        one, other = flight.flying[first[pair]], flight.flying[second[pair]]
        moment = float(found.time[pair])
        then = one.track.state(flight.time + moment)
        yield _encounter(
            one=one.aircraft.id,
            other=other.aircraft.id,
            meeting=_meeting(then, other.track.state(flight.time + moment)),
            now=Apart(float(np.hypot(x[pair, 0], y[pair, 0])), float(z[pair, 0])),
            closest=Apart(float(found.horizontal[pair]), float(found.vertical[pair])),
            closest_in=moment,
            then=then,
            zones=float(found.zones[pair]),
            violation=violation[pair],
            nmac=nmac[pair],
        )


def _with_obstacles(flight: Flight, obstacles: tuple[Obstacle, ...], ahead: Ahead) -> Iterator[Encounter]:
    drones = np.array([row for row, one in enumerate(flight.flying) if one.aircraft.is_drone], dtype=int)
    if not len(drones) or not obstacles:
        return
    center = np.array([(one.x, one.y, (one.top + one.bottom) / 2) for one in obstacles])
    size = np.array([(one.radius, one.radius, (one.top - one.bottom) / 2) for one in obstacles])
    first, second = np.repeat(drones, len(obstacles)), np.tile(np.arange(len(obstacles)), len(drones))
    safe = config.WELL_CLEAR_OBSTACLE
    near = _may_meet(
        [(a.min(axis=1)[first], a.max(axis=1)[first]) for a in (ahead.x, ahead.y, ahead.z)],
        [(low, high) for low, high in zip((center - size)[second].T, (center + size)[second].T, strict=True)],
        (config.FAR_AWAY * safe.radius, config.FAR_AWAY * safe.height),
    )
    if not near.any():
        return
    first, second = first[near], second[near]
    x, y, z = (center[second, axis, None] - a[first] for axis, a in enumerate((ahead.x, ahead.y, ahead.z)))
    where = Relative(ahead.times, x, y, z)
    radius, height = size[second, 0], size[second, 2]
    found = closest(where, radius + safe.radius, height + safe.height)
    violation = entry(where, radius + safe.radius, height + safe.height)
    nmac = entry(where, radius + config.NMAC_OBSTACLE.radius, height + config.NMAC_OBSTACLE.height)
    for pair in range(len(first)):
        one, obstacle = flight.flying[first[pair]], obstacles[second[pair]]
        moment = float(found.time[pair])
        then = one.track.state(flight.time + moment)
        nearest = _to_edge(obstacle, then)
        zones = math.hypot(nearest.horizontal / safe.radius, nearest.vertical / safe.height)
        if zones <= config.FAR_AWAY:
            yield _encounter(
                one=one.aircraft.id,
                other=obstacle.id,
                meeting=Meeting.ZONE if obstacle.kind is ObstacleKind.ZONE else Meeting.OBSTACLE,
                now=_to_edge(obstacle, one.track.state(flight.time)),
                closest=nearest,
                closest_in=moment,
                then=then,
                zones=zones,
                violation=violation[pair],
                nmac=nmac[pair],
            )


def _encounter(
    *,
    one: str,
    other: str,
    meeting: Meeting,
    now: Apart,
    closest: Apart,
    closest_in: float,
    then: State,
    zones: float,
    violation: float,
    nmac: float,
) -> Encounter:
    nearer = math.hypot(now.horizontal, now.vertical) - math.hypot(closest.horizontal, closest.vertical)
    return Encounter(
        one=one,
        other=other,
        meeting=meeting,
        now=now,
        closest=closest,
        closest_in=closest_in,
        x=then.x,
        y=then.y,
        altitude=then.altitude,
        zones=zones,
        closing=max(nearer / closest_in, 0.0) if closest_in > 0 else 0.0,
        violation_in=float(violation) if math.isfinite(violation) else None,
        nmac_in=float(nmac) if math.isfinite(nmac) else None,
    )


Ranges = list[tuple[Numbers, Numbers]]  # найменше й найбільше по кожній осі


def _may_meet(own: Ranges, other: Ranges, spare: tuple[Numbers | float, Numbers | float]) -> NDArray[np.bool_]:
    """Швидкий відбір: коробки, у яких двоє будуть протягом прогнозу, з запасом торкаються."""
    radius, height = spare
    near = [
        (low - other_high <= gap) & (other_low - high <= gap)
        for (low, high), (other_low, other_high), gap in zip(own, other, (radius, radius, height), strict=True)
    ]
    return near[0] & near[1] & near[2]


def _sizes(small: NDArray[np.bool_], drones: Zone, manned: Zone) -> tuple[Numbers, Numbers]:
    return np.where(small, drones.radius, manned.radius), np.where(small, drones.height, manned.height)


def _to_edge(obstacle: Obstacle, now: State) -> Apart:
    horizontal = max(math.hypot(obstacle.x - now.x, obstacle.y - now.y) - obstacle.radius, 0.0)
    vertical = max(obstacle.bottom - now.altitude, 0.0) + min(obstacle.top - now.altitude, 0.0)
    return Apart(horizontal, vertical)


def _meeting(one: State, other: State) -> Meeting:
    if not one.speed or not other.speed:
        return Meeting.CROSSING
    angle = abs((one.course - other.course + 180) % 360 - 180)
    if angle < config.OVERTAKING:
        return Meeting.OVERTAKING
    return Meeting.HEAD_ON if angle > config.HEAD_ON else Meeting.CROSSING

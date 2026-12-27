"""
Розрахований шлях апарата для показу: лінія на сцені, профіль висоти, довжина й час.

Береться з того самого шляху, яким апарат летить, тому лінія не може розійтися з польотом.
"""

import math
from dataclasses import dataclass

import numpy as np

from omyn.core import config
from omyn.core.motion.flight import Flying
from omyn.core.motion.legs import Leg, Numbers
from omyn.core.motion.track import Track, extend, horizon
from omyn.core.world import AtEnd, Ground, Obstacle

ARC = 10.0  # дугу показуємо шматками по стільки градусів
PUSH_S = 1.0  # а розгін — по стільки секунд


@dataclass(frozen=True, slots=True)
class PathPoint:
    """Між сусідніми точками шлях прямий."""

    time: float
    distance: float  # скільки метрів пройдено від старту
    x: float
    y: float
    altitude: float


@dataclass(frozen=True, slots=True)
class Floor:
    """Від цієї миті під апаратом така мінімальна висота."""

    time: float
    altitude: float


@dataclass(frozen=True, slots=True)
class Passing:
    """Коли апарат у точці маршруту."""

    point: int
    time: float


@dataclass(frozen=True, slots=True)
class Nearby:
    """Перешкода біля шляху: де до неї найближче."""

    obstacle: str
    time: float
    distance: float  # на якому метрі шляху
    away: float  # скільки метрів до її краю на карті, 0 — шлях іде над нею, під нею або крізь неї


@dataclass(frozen=True, slots=True)
class Route:
    aircraft: str
    points: tuple[PathPoint, ...]
    floor: tuple[Floor, ...]
    passed: tuple[Passing, ...]
    nearby: tuple[Nearby, ...]
    ends: float | None  # коли маршрут закінчиться чи піде на нове коло; None — апарат летить без кінця
    length: float | None  # скільки це метрів


def lay_out(one: Flying, time: float, ground: Ground, obstacles: tuple[Obstacle, ...]) -> Route:
    """Увесь шлях: від старту до кінця маршруту, а якщо кінця немає, то на кілька хвилин наперед."""
    track, ends = _whole(one, time, ground)
    until = horizon(time)
    if ends is not None:
        until = ends if one.aircraft.at_end in (AtEnd.HOVER, AtEnd.BACK) else max(ends, until)
    # Усі точки там, де апарат уже є: маршрут закінчився, не почавшись
    legs = [leg for leg in track.legs if leg.begin < until] or [track.legs[0]]
    times = _moments(track, legs, until)
    x, y, altitude = track.places(times)
    distance = _distance(legs, times)
    points = zip(times, distance, x, y, altitude, strict=True)
    return Route(
        aircraft=one.aircraft.id,
        points=tuple(PathPoint(*(round(float(value), 2) for value in point)) for point in points),
        floor=_floor(track, times[0], until, ground),
        passed=tuple(_passed(track.legs, until, len(one.aircraft.route))),
        nearby=tuple(_nearby(obstacles, times, distance, x, y)),
        ends=None if ends is None else round(ends, 2),
        length=None if ends is None else round(float(np.interp(ends, times, distance)), 1),
    )


def _whole(one: Flying, time: float, ground: Ground) -> tuple[Track, float | None]:
    """Шлях, продовжений до кінця маршруту, і коли цей кінець."""
    track, aircraft = one.track, one.aircraft
    order = one.order(time)
    if not aircraft.route or (order is not None and order.until is None):  # коли маневр скінчиться, ще не відомо
        return track, None
    until = track.until
    while True:
        ends = _end(track.legs, one, time)
        if ends is not None:
            return extend(track, aircraft, ends, ground), ends
        if until >= time + config.LONGEST_ROUTE_S:
            return track, None
        until = min(time + 2 * (until - time), time + config.LONGEST_ROUTE_S)
        track = extend(track, aircraft, until, ground)


def _end(legs: tuple[Leg, ...], one: Flying, time: float) -> float | None:
    if one.aircraft.at_end is AtEnd.REPEAT:
        pairs = zip(legs, legs[1:], strict=False)
        return next((b.begin for a, b in pairs if b.begin > time and b.aim.goal == 0 < a.aim.goal), None)
    last = len(one.aircraft.route) - (one.aircraft.at_end is not AtEnd.BACK)
    begins = None
    for leg in reversed(legs):  # від кінця: до правки маршруту номери точок були інші
        if leg.aim.goal <= last:
            break
        begins = leg.begin
    return begins


def _moments(track: Track, legs: list[Leg], until: float) -> Numbers:
    """Миті, між якими шлях можна малювати прямим."""
    times = [track.heights[0], np.array([leg.begin for leg in legs])]
    for leg, end in zip(legs, [*(leg.begin for leg in legs[1:]), until], strict=True):
        if leg.turn or leg.push:
            step = ARC / abs(leg.turn) if leg.turn else PUSH_S
            times.append(np.linspace(leg.begin, end, math.ceil((end - leg.begin) / step) + 1))
    together = np.concatenate(times)
    moments: Numbers = np.unique(np.round(together[together < until], 6))
    return np.append(moments, until)


def _distance(legs: list[Leg], times: Numbers) -> Numbers:
    distance, before = np.zeros(len(times)), 0.0
    ends = [*(leg.begin for leg in legs[1:]), float(times[-1])]
    for leg, end in zip(legs, ends, strict=True):
        here = times >= leg.begin
        distance[here] = before + leg.distance(times[here] - leg.begin)
        before += leg.distance(end - leg.begin)
    return distance


def _floor(track: Track, begin: float, until: float, ground: Ground) -> tuple[Floor, ...]:
    times = np.arange(begin, max(until, begin + config.FORECAST_STEP_S), config.FORECAST_STEP_S)
    altitudes = ground.min_altitude(*track.places(times)[:2])
    changed = np.concatenate(([True], np.diff(altitudes) != 0))
    return tuple(
        Floor(round(float(time), 2), float(altitude))
        for time, altitude in zip(times[changed], altitudes[changed], strict=True)
    )


def _passed(legs: tuple[Leg, ...], until: float, points: int) -> list[Passing]:
    passed = []
    for before, after in zip(legs, legs[1:], strict=False):
        if after.begin > until:
            break
        goal, following = before.aim.goal, after.aim.goal
        if following < goal:  # нове коло, а не пройдені точки
            following = points
        passed += [Passing(point, round(after.begin, 2)) for point in range(goal, min(following, points))]
    return passed


def _nearby(obstacles: tuple[Obstacle, ...], times: Numbers, distance: Numbers, x: Numbers, y: Numbers) -> list[Nearby]:
    along_x, along_y = np.diff(x), np.diff(y)
    squared = along_x**2 + along_y**2
    nearby = []
    for obstacle in obstacles:
        to_x, to_y = obstacle.x - x[:-1], obstacle.y - y[:-1]
        with np.errstate(divide="ignore", invalid="ignore"):  # апарат висів на місці
            part = np.where(squared > 0, np.clip((to_x * along_x + to_y * along_y) / squared, 0, 1), 0)
        away = np.hypot(to_x - part * along_x, to_y - part * along_y) - obstacle.radius
        nearest = int(np.argmin(away))
        if away[nearest] <= config.NEAR_ROUTE:
            at = nearest + part[nearest]
            order = np.arange(len(times))
            nearby.append(
                Nearby(
                    obstacle=obstacle.id,
                    time=round(float(np.interp(at, order, times)), 2),
                    distance=round(float(np.interp(at, order, distance)), 1),
                    away=round(max(float(away[nearest]), 0.0), 1),
                )
            )
    return nearby

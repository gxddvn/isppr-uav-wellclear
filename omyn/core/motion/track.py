"""Шлях апарата: від старту до миті, до якої його складено. Далі його можна продовжити."""

import math
from bisect import bisect_right
from dataclasses import dataclass, replace

import numpy as np

from omyn.core import config
from omyn.core.motion.climb import climb, corners, grid
from omyn.core.motion.legs import Aim, Leg, Numbers, State
from omyn.core.motion.maneuver import Action, Order
from omyn.core.motion.pen import Pen
from omyn.core.motion.pilot import Heights, Pilot
from omyn.core.world import Aircraft, Ground

TINY = 1e-6  # секунди
REMEMBER_S = 240.0  # план висот пам'ятаємо не весь: horizon лишає від польоту до кінця шляху щонайбільше 210 секунд
LOOK_BEYOND_S = 60.0  # щонайменше на стільки далі дивимось на райони, секунди


@dataclass(frozen=True, eq=False, slots=True)
class Track:
    legs: tuple[Leg, ...]
    heights: tuple[Numbers, Numbers]  # миті й висота в них, між ними рівномірно
    until: float  # до якої миті шлях готовий
    order: Order | None  # маневр, з яким його складено
    # звідки креслити далі: кінець останнього відрізка, наступна точка й висоти за планом
    _end: tuple[float, float, float, float, float]
    _aim: Aim
    _wanted: tuple[tuple[float, ...], tuple[float, ...]]

    def state(self, time: float) -> State:
        leg = self.legs[max(bisect_right(self.legs, time, key=lambda leg: leg.begin) - 1, 0)]
        x, y = leg.place(time)
        return State(x, y, float(np.interp(time, *self.heights)), leg.course_at(time), leg.speed_at(time))

    def places(self, times: Numbers) -> tuple[Numbers, Numbers, Numbers]:
        """x, y та висота в кожну з цих митей. Миті йдуть за зростанням."""
        x, y = _places(self.legs, times)
        return x, y, np.interp(times, *self.heights)

    def aim(self, time: float) -> Aim:
        """Куди апарат летить у цю мить."""
        return self.legs[max(bisect_right(self.legs, time, key=lambda leg: leg.begin) - 1, 0)].aim


def draw(
    aircraft: Aircraft,
    now: State,
    time: float,
    aim: Aim,
    order: Order | None,
    ground: Ground,
    until: float | None = None,
) -> Track:
    """Новий шлях від цієї миті. Для прогнозу маневру вистачає короткого, до until."""
    pilot = Pilot(aircraft, Pen(time, now.x, now.y, now.course, now.speed, aircraft.limits, aim), Heights())
    until = horizon(time) if until is None else until
    if order is None or order.altitude is None:
        pilot.resume()
    if order is not None:
        pilot.carry_out(order, until + _beyond(aircraft, ground))
    return _finish(aircraft, pilot, order, until, (np.array([time]), np.array([now.altitude])), (), ground)


def extend(track: Track, aircraft: Aircraft, until: float, ground: Ground) -> Track:
    """Той самий шлях, продовжений щонайменше до цієї миті."""
    if until <= track.until:
        return track
    pilot = Pilot(aircraft, Pen(*track._end, aircraft.limits, track._aim), Heights(*map(list, track._wanted)))
    return _finish(aircraft, pilot, track.order, until, track.heights, track.legs, ground)


def climb_anew(track: Track, aircraft: Aircraft, time: float, ground: Ground) -> Track:
    """Той самий шлях на карті, але від цієї миті в районів інші мінімальні висоти."""
    before = (np.array([time]), np.array([track.state(time).altitude]))
    after = _climb(aircraft, track.legs, track._wanted, before, track.until, ground)
    return splice(track, replace(track, legs=(), heights=after), time, keep_legs=True)


def splice(before: Track, after: Track, time: float, keep_legs: bool = False) -> Track:
    """Пройдене — з першого шляху, а від цієї миті — другий."""
    legs = before.legs if keep_legs else (*(leg for leg in before.legs if leg.begin < time), *after.legs)
    times, metres = before.heights
    passed = times < time
    if passed.any() and times[passed][-1] < time - TINY:  # висота могла мінятися стрибком: пересунули на паузі
        times, metres = (
            np.insert(times, passed.sum(), time - TINY),
            np.insert(metres, passed.sum(), before.state(time).altitude),
        )
        passed = times < time
    heights = (np.concatenate((times[passed], after.heights[0])), np.concatenate((metres[passed], after.heights[1])))
    return replace(after, legs=legs, heights=heights)


def _finish(
    aircraft: Aircraft,
    pilot: Pilot,
    order: Order | None,
    until: float,
    heights: tuple[Numbers, Numbers],
    legs: tuple[Leg, ...],
    ground: Ground,
) -> Track:
    """Докреслює шлях до until і рахує висоту на новій частині."""
    pen = pilot.pen
    if order is not None and order.until is None and order.maneuver.action is not Action.KEEP:
        pilot.follow(until + _beyond(aircraft, ground), order.speed, order.altitude)
    else:
        pilot.follow(until + _beyond(aircraft, ground))
    legs = (*legs, *pen.legs)

    planned = (tuple(pilot.heights.times), tuple(pilot.heights.metres))
    heights = _climb(aircraft, legs, planned, heights, until, ground)
    pilot.heights.forget(until - REMEMBER_S)
    planned = (tuple(pilot.heights.times), tuple(pilot.heights.metres))
    end = (pen.time, pen.x, pen.y, pen.course, pen.speed)
    return Track(legs, heights, until, order, end, pen.aim, planned)


def _climb(
    aircraft: Aircraft,
    legs: tuple[Leg, ...],
    planned: tuple[tuple[float, ...], tuple[float, ...]],
    before: tuple[Numbers, Numbers],
    until: float,
    ground: Ground,
) -> tuple[Numbers, Numbers]:
    """Висота вздовж шляху: те, що вже є, і далі до until."""
    began, altitude = float(before[0][-1]), float(before[1][-1])
    times = grid(began, until + _beyond(aircraft, ground), [*planned[0], until])
    floor = np.zeros(len(times))
    if aircraft.is_drone:
        floor = ground.min_altitude(*_places(legs, times)) + config.MIN_ALTITUDE_MARGIN
    metres = climb(altitude, times, np.interp(times, *planned), floor, aircraft.limits)
    ready = times <= until
    new = corners(times[ready], metres[ready])
    return np.concatenate((before[0], new[0][1:])), np.concatenate((before[1], new[1][1:]))


def _beyond(aircraft: Aircraft, ground: Ground) -> float:
    """На скільки секунд далі дивимось на райони: до вищого апарат піднімається заздалегідь."""
    return max(LOOK_BEYOND_S, ground.highest_step / aircraft.limits.climb) if aircraft.is_drone else LOOK_BEYOND_S


def horizon(time: float) -> float:
    """До якої миті має бути готовий шлях. Продовжуємо його не щокроку, а раз на хвилину польоту."""
    return (math.floor(time / 60) + 2) * 60 + config.FORECAST_S


def _places(legs: tuple[Leg, ...], times: Numbers) -> tuple[Numbers, Numbers]:
    x, y = np.empty(len(times)), np.empty(len(times))
    borders = np.searchsorted(times, [leg.begin for leg in legs[1:]]).tolist()
    for leg, first, last in zip(legs, [0, *borders], [*borders, len(times)], strict=True):
        if first < last:
            x[first:last], y[first:last] = leg.places(times[first:last])
    return x, y

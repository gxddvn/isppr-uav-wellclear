"""Політ: одна його мить і крок до наступної."""

from dataclasses import dataclass, replace

import numpy as np

from omyn.core.config import STEP_S
from omyn.core.motion.legs import Aim, State
from omyn.core.motion.maneuver import Order
from omyn.core.motion.pilot import direction
from omyn.core.motion.track import Track, climb_anew, draw, extend, horizon, splice
from omyn.core.world import Aircraft, AtEnd, Ground, Scenario, Waypoint


@dataclass(frozen=True, slots=True)
class Flying:
    """Апарат у польоті: який план виконує і яким шляхом летить."""

    aircraft: Aircraft
    track: Track

    def order(self, time: float) -> Order | None:
        """Маневр, яким апарат летить у цю мить. На зворотному шляху до маршруту маневру вже немає."""
        order = self.track.order
        return None if order is None or (order.until is not None and order.until <= time) else order


@dataclass(frozen=True, slots=True)
class Flight:
    """Одна мить польоту. Апарати стоять у тому самому порядку, що й у сценарії."""

    step: int
    flying: tuple[Flying, ...]

    @property
    def time(self) -> float:
        return self.step * STEP_S

    def states(self) -> tuple[State, ...]:
        return tuple(one.track.state(self.time) for one in self.flying)

    def with_other(self, flying: Flying) -> "Flight":
        """Той самий політ, але цей апарат летить інакше."""
        return replace(
            self, flying=tuple(flying if one.aircraft.id == flying.aircraft.id else one for one in self.flying)
        )

    def floors(self, ground: Ground) -> list[float]:
        """Мінімальна висота району під кожним апаратом."""
        states = self.states()
        floors: list[float] = ground.min_altitude(
            np.array([now.x for now in states]), np.array([now.y for now in states])
        ).tolist()
        return floors


def begin(scenario: Scenario, ground: Ground, known: Flight | None = None) -> Flight:
    """Усі на своїх стартах. known — політ із тими самими висотами, який ще не почався: з нього беремо готові шляхи."""
    ready = {one.aircraft.id: one for one in known.flying} if known and known.step == 0 else {}
    flying = []
    for aircraft in scenario.aircraft:
        one = ready.get(aircraft.id)
        flying.append(one if one and one.aircraft == aircraft else take_off(aircraft, ground))
    return Flight(0, tuple(flying))


def advance(flight: Flight, ground: Ground) -> Flight:
    """Один крок. Рахувати майже нічого: шляхи вже складено, лише зрідка їх треба продовжити."""
    step = flight.step + 1
    flying = []
    for one in flight.flying:
        track = extend(one.track, one.aircraft, horizon(step * STEP_S), ground)
        flying.append(one if track is one.track else replace(one, track=track))
    return Flight(step, tuple(flying))


def take_off(aircraft: Aircraft, ground: Ground, time: float = 0.0) -> Flying:
    """Апарат на своєму старті. З маршрутом одразу дивиться на першу точку, інакше політ починався б із петлі."""
    start = aircraft.start
    course = start.course % 360
    if aircraft.route:
        course = direction(start.x, start.y, aircraft.route[0], course)
    now = State(start.x, start.y, start.altitude, course, aircraft.speed)
    aim = Aim(0, start.x, start.y, start.altitude, course)
    return Flying(aircraft, draw(aircraft, now, time, aim, None, ground))


def replan(
    one: Flying,
    time: float,
    ground: Ground,
    order: Order | None = None,
    aircraft: Aircraft | None = None,
    now: State | None = None,
) -> Flying:
    """
    Той самий апарат, який від цієї миті летить інакше: іншим маневром, з іншим маршрутом чи з іншого місця.
    Без order він повертається до плану. Усе, що вже пройдено, лишається.
    """
    aircraft = aircraft or one.aircraft
    state, aim = now or one.track.state(time), _same_goal(one, aircraft, one.track.aim(time))
    if now or aircraft.route != one.aircraft.route or (not aircraft.route and aircraft.speed == 0 < one.aircraft.speed):
        course = state.course
        if aim.goal < len(aircraft.route):
            course = direction(state.x, state.y, aircraft.route[aim.goal], course)
        aim = Aim(aim.goal, state.x, state.y, state.altitude, course)
    track = draw(aircraft, state, time, aim, order, ground)
    return Flying(aircraft, splice(one.track, track, time))


def _same_goal(one: Flying, aircraft: Aircraft, aim: Aim) -> Aim:
    """
    Та сама точка попереду, хоч її номер у новому маршруті й інший. Пройдені точки лишаються пройденими, а нова точка
    перед самою ціллю — ще ні.
    """
    before, after, goal = one.aircraft.route, aircraft.route, aim.goal
    same = _common(before, after)
    if goal > same:
        rest = _common(before[same:][::-1], after[same:][::-1])  # стільки точок однакові від кінця
        goal = goal + len(after) - len(before) if goal >= len(before) - rest else min(goal, len(after) - rest)
    if goal > len(after) and aircraft.at_end is AtEnd.REPEAT:  # уже відпочивав на старті
        goal = 0
    return replace(aim, goal=goal)


def _common(some: tuple[Waypoint, ...], others: tuple[Waypoint, ...]) -> int:
    """Скільки точок від початку однакові."""
    return next((n for n, (a, b) in enumerate(zip(some, others, strict=False)) if a != b), min(len(some), len(others)))


def adapt(flight: Flight, before: Scenario, after: Scenario, ground: Ground) -> Flight:
    """
    Та сама мить польоту після правки сценарію. Новий апарат стартує зі свого місця, прибраний зникає,
    а решта від цієї миті летить за новим планом. ground — уже нові мінімальні висоти.
    """
    known = {one.aircraft.id: one for one in flight.flying}
    same_heights = Ground.same(before, after)
    flying = []
    for aircraft in after.aircraft:
        one = known.get(aircraft.id)
        if one is None:
            one = take_off(aircraft, ground, flight.time)
        elif not _same_plan(one.aircraft, aircraft):
            one = replan(one, flight.time, ground, one.order(flight.time), aircraft)
        elif not same_heights and aircraft.is_drone:
            one = Flying(aircraft, climb_anew(one.track, aircraft, flight.time, ground))
        elif one.aircraft != aircraft:
            one = Flying(aircraft, one.track)
        flying.append(one)
    return Flight(flight.step, tuple(flying))


def _same_plan(one: Aircraft, other: Aircraft) -> bool:
    """Чи летітимуть обидва однаково від тієї самої миті. Старт важить, лише коли апарат до нього повертається."""

    def plan(aircraft: Aircraft) -> tuple[object, ...]:
        returns = aircraft.route and aircraft.at_end in (AtEnd.BACK, AtEnd.REPEAT)
        return aircraft.speed, aircraft.route, aircraft.route and aircraft.at_end, returns and aircraft.start

    return plan(one) == plan(other)

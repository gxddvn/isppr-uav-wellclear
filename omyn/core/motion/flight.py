"""Політ: одна його мить і крок до наступної."""

from dataclasses import dataclass, replace

from omyn.core.config import STEP_S
from omyn.core.motion.legs import Aim, State
from omyn.core.motion.maneuver import Order
from omyn.core.motion.pilot import direction
from omyn.core.motion.track import Track, draw, extend, splice
from omyn.core.world import Aircraft, Ground, Scenario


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


def begin(scenario: Scenario, ground: Ground) -> Flight:
    return Flight(step=0, flying=tuple(take_off(aircraft, ground) for aircraft in scenario.aircraft))


def advance(flight: Flight, ground: Ground) -> Flight:
    """Один крок. Рахувати майже нічого: шляхи вже складено, лише зрідка їх треба продовжити."""
    step = flight.step + 1
    flying = []
    for one in flight.flying:
        track = extend(one.track, one.aircraft, step * STEP_S, ground)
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
    state, aim = now or one.track.state(time), one.track.aim(time)
    if now or aircraft.route != one.aircraft.route:
        goal = min(aim.goal, len(aircraft.route))  # пройдені точки лишаються пройденими
        course = (
            direction(state.x, state.y, aircraft.route[goal], state.course)
            if goal < len(aircraft.route)
            else state.course
        )
        aim = Aim(goal, state.x, state.y, state.altitude, course)
    track = draw(aircraft, state, time, aim, order, ground)
    return Flying(aircraft, splice(one.track, track, time))

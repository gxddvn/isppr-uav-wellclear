"""
Веде апарат за планом: точка за точкою, а якщо є маневр, то спершу маневр, потім назад на маршрут.

Після останньої точки: «повернутися» й «повторити» ведуть до місця старту, у списку на екрані воно перша точка.
"""

import math
from bisect import bisect_right
from dataclasses import dataclass, field

import numpy as np

from omyn.core import config
from omyn.core.motion.legs import Aim
from omyn.core.motion.maneuver import Action, Order
from omyn.core.motion.pen import Pen
from omyn.core.world import Aircraft, AtEnd, Waypoint


@dataclass(slots=True)
class Heights:
    """Висота, якої апарат хоче за планом: ламана в часі."""

    times: list[float] = field(default_factory=list)
    metres: list[float] = field(default_factory=list)

    def add(self, time: float, metres: float) -> None:
        if self.times and time <= self.times[-1]:
            time = self.times[-1] + 1e-6  # стрибок: дві висоти в ту саму мить
        self.times.append(time)
        self.metres.append(metres)

    def cut(self, time: float) -> None:
        """Забути все після цієї миті."""
        at = float(np.interp(time, self.times, self.metres))
        while self.times and self.times[-1] >= time:
            self.times.pop()
            self.metres.pop()
        self.add(time, at)

    def forget(self, time: float) -> None:
        """Прибрати те, що вже ніколи не знадобиться: усе до цієї миті, крім останньої точки перед нею."""
        old = max(bisect_right(self.times, time) - 1, 0)
        del self.times[:old], self.metres[:old]


class Pilot:
    def __init__(self, aircraft: Aircraft, pen: Pen, heights: Heights) -> None:
        self._aircraft = aircraft
        self.pen = pen
        self.heights = heights

    # --- маршрут ---
    def follow(self, until: float, speed: float | None = None, altitude: float | None = None) -> None:
        """Летіти за планом щонайменше до цієї миті. Маневр може задати іншу швидкість або висоту."""
        pen, on_the_spot = self.pen, 0
        while pen.time < until:
            began, goal = pen.time, pen.aim.goal
            target = self._target(goal)
            if target is None or on_the_spot > len(self._aircraft.route) + 1:  # усі точки в одному місці
                self._rest(speed, altitude)
                return
            pen.go_to(target.x, target.y, speed or target.speed or self._aircraft.speed, self._hovers_after(goal))
            if altitude is None:
                self.heights.add(pen.time, target.altitude)
            pen.aim = self._next_aim(target, pen.course)
            on_the_spot = on_the_spot + 1 if pen.time == began else 0

    def _target(self, goal: int) -> Waypoint | None:
        route, start = self._aircraft.route, self._aircraft.start
        if goal < len(route):
            return route[goal]
        if goal == len(route) and route and self._aircraft.at_end in (AtEnd.BACK, AtEnd.REPEAT):
            return Waypoint(start.x, start.y, start.altitude)
        return None

    def _hovers_after(self, goal: int) -> bool:
        last = len(self._aircraft.route) - (self._aircraft.at_end is not AtEnd.BACK)
        return goal == last and self._aircraft.can_hover and self._aircraft.at_end in (AtEnd.HOVER, AtEnd.BACK)

    def _next_aim(self, passed: Waypoint, course: float) -> Aim:
        """Точку пройдено, далі наступна. Якщо наступної немає, тримаємо цей курс."""
        goal = self.pen.aim.goal + 1
        if goal > len(self._aircraft.route) and self._aircraft.at_end is AtEnd.REPEAT:
            goal = 0
        following = self._target(goal)
        if following:
            course = direction(passed.x, passed.y, following, course)
        return Aim(goal, passed.x, passed.y, passed.altitude, course)

    @property
    def _speed(self) -> float:
        """З якою швидкістю рушати тому, хто стоїть."""
        return self._aircraft.speed or self._aircraft.limits.usual

    @property
    def _flies_ahead(self) -> bool:
        """Коли план закінчиться, апарат летітиме прямо, а не лишиться на місці."""
        if self._aircraft.route:
            return self._aircraft.at_end is AtEnd.AHEAD
        return self._aircraft.speed > 0

    def _rest(self, speed: float | None, altitude: float | None) -> None:
        """Після плану: летіти прямо без кінця, зависнути або кружляти."""
        pen = self.pen
        if altitude is None:
            self.heights.add(pen.time, pen.aim.altitude)
        if self._flies_ahead:
            pen.turn_to(pen.aim.course)
            pen.straight(math.inf, speed or self._speed)
        elif self._aircraft.can_hover:
            pen.wait()
        else:
            pen.circle()

    # --- маневр ---
    def carry_out(self, order: Order, until: float) -> None:
        """Летіти маневром до миті, коли час повертатися, а якщо вона невідома, щонайменше до until."""
        pen, end = self.pen, math.inf if order.until is None else order.until
        if order.altitude is not None:
            self.heights.add(pen.time, order.altitude)
        if order.course is not None:
            side = -1 if order.maneuver.action is Action.LEFT else 1
            angle = side * (order.course - pen.course) % 360
            pen.turn_by(side * (angle if angle < 360 - 1e-6 else 0.0))
            pen.straight(math.inf, order.speed or pen.speed or self._speed)
        elif order.maneuver.action is Action.HOVER:
            pen.wait()
        else:
            self.follow(min(until, end), order.speed, order.altitude)
        if order.until is None:
            return
        pen.cut(end)
        self.heights.cut(end)
        self.resume()

    def resume(self) -> None:
        """Назад до плану: на свою пряму й на ту висоту, яка мала бути в цьому місці."""
        pen = self.pen
        self._skip_passed()
        if self._target(pen.aim.goal) is None and not self._flies_ahead:
            pen.go_to(pen.aim.x, pen.aim.y, self._speed, stop=self._aircraft.can_hover)
        elif abs(pen.aside(pen.aim)) > config.ON_ROUTE:
            self._join()
        self.heights.add(pen.time, self._planned_altitude())

    def _join(self) -> None:
        pen = self.pen
        drawn, before = len(pen.legs), (pen.time, pen.x, pen.y, pen.course, pen.speed)
        target = self._target(pen.aim.goal)
        pen.speed_up((target and target.speed) or self._speed)  # хто завис, той сам на пряму не потрапить
        pen.join(pen.aim)
        if pen.along(pen.aim) > self._length():  # до точки ближче, ніж до прямої: летимо одразу до неї
            del pen.legs[drawn:]
            pen.time, pen.x, pen.y, pen.course, pen.speed = before

    def _skip_passed(self) -> None:
        """Точку, повз яку апарат пролетів під час маневру, вважаємо пройденою."""
        pen = self.pen
        for _ in range(len(self._aircraft.route) + 1):
            target = self._target(pen.aim.goal)
            if target is None or pen.along(pen.aim) < self._length():
                return
            pen.aim = self._next_aim(target, pen.aim.course)

    def _length(self) -> float:
        """Довжина прямої, якою апарат зараз має летіти."""
        target, aim = self._target(self.pen.aim.goal), self.pen.aim
        return math.inf if target is None else math.hypot(target.x - aim.x, target.y - aim.y)

    def _planned_altitude(self) -> float:
        target, aim, length = self._target(self.pen.aim.goal), self.pen.aim, self._length()
        if target is None or length == 0:
            return aim.altitude
        passed = min(max(self.pen.along(aim) / length, 0.0), 1.0)
        return aim.altitude + (target.altitude - aim.altitude) * passed


def direction(x: float, y: float, target: Waypoint, otherwise: float) -> float:
    """Курс на точку. Якщо апарат уже в ній, лишаємо той, що був."""
    if math.hypot(target.x - x, target.y - y) <= config.SAME_PLACE:
        return otherwise
    return math.degrees(math.atan2(target.x - x, target.y - y)) % 360

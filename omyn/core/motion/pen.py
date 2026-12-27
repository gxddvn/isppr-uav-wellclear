"""Креслить шлях відрізок за відрізком: повернути, пролетіти прямо, долетіти до точки, стати на пряму."""

import math

from omyn.core import config
from omyn.core.config import Limits
from omyn.core.motion.legs import Aim, Leg

TINY = 1e-9


class Pen:
    def __init__(self, time: float, x: float, y: float, course: float, speed: float, limits: Limits, aim: Aim) -> None:
        self.time, self.x, self.y, self.course, self.speed = time, x, y, course, speed
        self.aim = aim
        self.legs: list[Leg] = []
        self._limits = limits

    @property
    def radius(self) -> float:
        """Радіус дуги на цій швидкості."""
        return self.speed / math.radians(self._limits.turn)

    def _draw(self, seconds: float, turn: float = 0.0, push: float = 0.0) -> None:
        if seconds <= TINY:
            return
        leg = Leg(self.time, self.x, self.y, self.course, self.speed, self.aim, turn, push)
        self.legs.append(leg)
        self.time += seconds
        if math.isfinite(seconds):
            self.x, self.y = leg.place(self.time)
            self.course, self.speed = leg.course_at(self.time), max(leg.speed_at(self.time), 0.0)

    def cut(self, time: float) -> None:
        """Забути все, що накреслено після цієї миті."""
        if time >= self.time:
            return
        while len(self.legs) > 1 and self.legs[-1].begin >= time:
            self.legs.pop()
        last = self.legs[-1]
        self.time, self.aim = time, last.aim
        self.x, self.y = last.place(time)
        self.course, self.speed = last.course_at(time), max(last.speed_at(time), 0.0)

    # --- повороти ---
    def turn_by(self, angle: float) -> None:
        """Плюс — праворуч."""
        if abs(angle) > TINY:
            before = self.course
            self._draw(abs(angle) / self._limits.turn, turn=math.copysign(self._limits.turn, angle))
            self.course = (before + angle) % 360  # точно, без похибки від секунд

    def turn_to(self, course: float) -> None:
        self.turn_by(shortest(course - self.course))

    def circle(self) -> None:
        self._draw(math.inf, turn=self._limits.turn)

    # --- прямі ---
    def straight(self, distance: float, speed: float, stop: bool = False) -> None:
        """
        Пролетіти стільки метрів, дорогою розігнатися чи сповільнитися до цієї швидкості, а в кінці, якщо треба, стати.
        Коли на гальмування місця не вистачає, апарат зупиниться трохи далі: різкіше він не вміє.
        """
        push, v0 = self._limits.push, self.speed
        if stop and math.isfinite(distance):
            # швидкість, з якої ще встигаємо загальмувати, якщо спершу до неї розігнатися
            speed = min(speed, math.sqrt(push * distance + v0 * v0 / 2))
        braking = speed * speed / (2 * push) if stop else 0.0
        changing = abs(speed * speed - v0 * v0) / (2 * push)
        if not stop:
            changing = min(changing, distance)
        reached = math.sqrt(max(v0 * v0 + math.copysign(2 * push * changing, speed - v0), 0.0))
        self._draw(abs(reached - v0) / push, push=math.copysign(push, speed - v0))
        if abs(reached - speed) <= TINY:
            self.speed = speed
        rest = distance - changing - braking
        if self.speed > TINY and rest > TINY:
            self._draw(rest / self.speed)
        if stop:
            self.brake()

    def speed_up(self, speed: float) -> None:
        """Розігнатися, летячи прямо. Хто вже летить швидше, той не гальмує."""
        if self.speed < speed:
            self.straight((speed**2 - self.speed**2) / (2 * self._limits.push), speed)

    def brake(self) -> None:
        self._draw(self.speed / self._limits.push, push=-self._limits.push)
        self.speed = 0.0

    def wait(self) -> None:
        """Висіти на місці."""
        self.brake()
        self._draw(math.inf)

    # --- складніше ---
    def go_to(self, x: float, y: float, speed: float, stop: bool = False) -> None:
        """
        Дуга, доки ніс не подивиться на точку, далі прямо. З двох боків беремо той, яким швидше.
        Точка всередині кола повороту теж досяжна: через інший бік.
        """
        if math.hypot(x - self.x, y - self.y) <= config.SAME_PLACE:
            return
        angle, distance = min((self._tangent(x, y, side) for side in (1, -1)), key=self._seconds)
        self.turn_by(angle)
        self.straight(distance, speed, stop)

    def _tangent(self, x: float, y: float, side: int) -> tuple[float, float]:
        """На який кут повернути цим боком і скільки потім летіти прямо."""
        course, shift = math.radians(self.course), side * self.radius
        east, north = x - self.x - shift * math.cos(course), y - self.y + shift * math.sin(course)  # від центра дуги
        distance = east * east + north * north - shift * shift
        if distance < 0:
            return 0.0, math.inf
        distance = math.sqrt(distance)
        towards = math.degrees(math.atan2(east, north) + math.atan2(shift, distance))
        angle = side * (towards - self.course) % 360
        return side * (angle if angle < 360 - 1e-6 else 0.0), distance

    def _seconds(self, way: tuple[float, float]) -> float:
        angle, distance = way
        return abs(angle) / self._limits.turn + (distance / self.speed if self.speed else 0.0)

    def join(self, line: Aim) -> None:
        """
        Стати на пряму: дуга до неї, прямий відрізок під кутом і дуга назад на її курс. Кут не більший за RETURN_COURSE,
        а коли пряма зовсім близько, стільки, щоб обидві дуги зійшлися.
        """
        aside, angle = self.aside(line), shortest(self.course - line.course)
        if self._spare(0.0, aside, angle) < 0:  # вирівнюючись, перелетимо на інший бік: звідти й повертаємося
            self.turn_to(line.course)
            aside, angle = self.aside(line), 0.0
        cut = config.RETURN_COURSE
        if self._spare(cut, aside, angle) < 0:
            low, high = 0.0, cut
            for _ in range(50):
                cut = (low + high) / 2
                low, high = (cut, high) if self._spare(cut, aside, angle) >= 0 else (low, cut)
            cut = low
        length = self._spare(cut, aside, angle) / math.sin(math.radians(cut)) if cut > TINY else 0.0
        self.turn_to(line.course - math.copysign(cut, aside))
        self.straight(max(length, 0.0), self.speed)
        self.turn_to(line.course)

    def _spare(self, cut: float, aside: float, angle: float) -> float:
        """Скільки метрів убік лишиться пройти прямо, якщо летіти до прямої під кутом cut."""
        side = -math.copysign(1.0, aside)  # де пряма: плюс — праворуч
        first = math.copysign(1.0, shortest(side * cut - angle))
        after = aside + self.radius * first * (_cos(angle) - _cos(cut))
        return -side * after - self.radius * (1 - _cos(cut))

    def aside(self, line: Aim) -> float:
        """На скільки метрів апарат збоку від прямої, плюс — праворуч."""
        course = math.radians(line.course)
        return (self.x - line.x) * math.cos(course) - (self.y - line.y) * math.sin(course)

    def along(self, line: Aim) -> float:
        """Скільки метрів прямої вже пройдено."""
        course = math.radians(line.course)
        return (self.x - line.x) * math.sin(course) + (self.y - line.y) * math.cos(course)


def shortest(angle: float) -> float:
    """Той самий поворот найкоротшим боком, від −180° до 180°."""
    return (angle + 180) % 360 - 180


def _cos(degrees: float) -> float:
    return math.cos(math.radians(degrees))

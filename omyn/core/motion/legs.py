"""
Відрізок шляху: пряма, на якій апарат може розганятися чи гальмувати, або дуга зі сталою швидкістю.

За час t від початку відрізка, де v — швидкість, a — розгін, ω — поворот, c — курс:

    пряма: s = v·t + a·t²/2,  x = x₀ + s·sin c,  y = y₀ + s·cos c
    дуга:  R = v/ω,  x = x₀ + R·(cos c − cos(c + ω·t)),  y = y₀ + R·(sin(c + ω·t) − sin c)
"""

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

Numbers = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class State:
    """Де апарат, куди й як швидко летить у якусь мить."""

    x: float
    y: float
    altitude: float
    course: float
    speed: float


@dataclass(frozen=True, slots=True)
class Aim:
    """Куди апарат летить за планом: пряма, якої він тримається, і номер точки в її кінці."""

    goal: int  # номер точки маршруту; після останньої — старт або політ без кінця, див. pilot.py
    x: float  # звідки починається пряма
    y: float
    altitude: float
    course: float


@dataclass(frozen=True, slots=True)
class Leg:
    begin: float  # секунда польоту
    x: float
    y: float
    course: float
    speed: float
    aim: Aim
    turn: float = 0.0  # градуси за секунду, плюс — праворуч
    push: float = 0.0  # розгін, м/с²

    def moved[T: (float, Numbers)](self, time: T, sin: Callable[[T], T], cos: Callable[[T], T]) -> tuple[T, T]:
        """Місце на карті в цю мить або в кожну з цих митей."""
        t, course = time - self.begin, math.radians(self.course)
        if self.turn:
            rate = math.radians(self.turn)
            radius, after = self.speed / rate, course + rate * t
            return self.x + radius * (math.cos(course) - cos(after)), self.y + radius * (sin(after) - math.sin(course))
        distance = self.distance(t)
        return self.x + distance * math.sin(course), self.y + distance * math.cos(course)

    def distance[T: (float, Numbers)](self, seconds: T) -> T:
        """Скільки метрів пройдено за стільки секунд від початку відрізка."""
        return self.speed * seconds + self.push * seconds * seconds / 2

    def place(self, time: float) -> tuple[float, float]:
        return self.moved(time, math.sin, math.cos)

    def places(self, times: Numbers) -> tuple[Numbers, Numbers]:
        return self.moved(times, np.sin, np.cos)

    def course_at(self, time: float) -> float:
        return (self.course + self.turn * (time - self.begin)) % 360 if self.turn else self.course

    def speed_at(self, time: float) -> float:
        return self.speed + self.push * (time - self.begin) if self.push else self.speed

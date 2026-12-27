"""Маневр: на що апарат може тимчасово змінити свій план."""

from dataclasses import dataclass
from enum import StrEnum

from omyn.core.motion.legs import State


class Action(StrEnum):
    KEEP = "keep"  # летіти, як летів
    CLIMB = "climb"
    DESCEND = "descend"
    LEFT = "left"
    RIGHT = "right"
    SLOWER = "slower"
    FASTER = "faster"
    HOVER = "hover"  # зависнути й перечекати


@dataclass(frozen=True, slots=True)
class Maneuver:
    action: Action
    amount: float = 0.0  # на скільки метрів вище чи нижче, на скільки градусів убік або до якої швидкості, м/с
    speed: float | None = None  # поворот разом із розгоном: з якою швидкістю летіти далі, м/с


@dataclass(frozen=True, slots=True)
class Order:
    """
    Маневр, який почався: чого саме тримається апарат і до якої миті.

    Поворот тримає курс і висоту. Зміна висоти й швидкості лишає апарат на маршруті, тому курсу тут немає.
    """

    maneuver: Maneuver
    until: float | None  # коли повертатися на маршрут; None — ще невідомо
    course: float | None = None
    altitude: float | None = None
    speed: float | None = None

    @classmethod
    def begin(cls, maneuver: Maneuver, now: State, until: float | None = None) -> "Order":
        match maneuver.action:
            case Action.CLIMB:
                return cls(maneuver, until, altitude=now.altitude + maneuver.amount)
            case Action.DESCEND:
                return cls(maneuver, until, altitude=now.altitude - maneuver.amount)
            case Action.LEFT:
                return cls(
                    maneuver, until, course=now.course - maneuver.amount, altitude=now.altitude, speed=maneuver.speed
                )
            case Action.RIGHT:
                return cls(
                    maneuver, until, course=now.course + maneuver.amount, altitude=now.altitude, speed=maneuver.speed
                )
            case Action.SLOWER | Action.FASTER:
                return cls(maneuver, until, speed=maneuver.amount)
            case Action.HOVER:
                return cls(maneuver, until, altitude=now.altitude, speed=0.0)
            case Action.KEEP:
                return cls(maneuver, until)

"""Апарати й перешкоди на сцені: де вони, куди й як швидко рухаються. Як їх малювати, знає app/scene3d."""

import copy
from collections.abc import Mapping, Sequence
from enum import StrEnum
from typing import Any

import numpy as np

from core import config


class SceneObject:
    kind: str  # так тип об'єкта записано у файлах шаблонів
    base_name: str  # з цього починається ім'я нового об'єкта: «UAV #1»
    default_altitude = 0.0
    default_course = 0.0
    moves = True
    # поля, які міняє політ: їх повертає «Стоп»
    flight_state: tuple[str, ...] = ("position", "rotation", "speed", "altitude", "target_altitude", "turn")
    sizes: tuple[str, ...] = ()  # поля з розмірами, які записуємо у файл

    def __init__(
        self, name: str, position: Sequence[float] = (0.0, 0.0, 0.0), rotation: Sequence[float] | None = None
    ) -> None:
        self.name = name
        # власні копії: політ міняє їх на місці
        self.position = list(position)  # x, висота, z: метри від центру карти
        self.rotation = list(rotation or (0.0, self.default_course, 0.0))  # плановий курс, градуси
        self.speed = 0.0  # км/год
        self.altitude = self.default_altitude
        self.target_altitude: float | None = None  # висота, до якої об'єкт іде поступово
        self.turn = 0.0  # на скільки маневр відвернув від цього курсу, градуси; плюс — ліворуч

    @property
    def course(self) -> float:
        """
        Куди об'єкт справді летить: 0 — на північ, 90 — на захід. Одне число для руху, ризику й малювання.
        """
        return self.rotation[1] + self.turn

    def snapshot(self) -> dict[str, Any]:
        """Стан об'єкта, який можна повернути через restore."""
        return {name: copy.copy(getattr(self, name)) for name in self.flight_state}

    def restore(self, snapshot: dict[str, Any]) -> None:
        for name, value in snapshot.items():
            setattr(self, name, copy.copy(value))

    def surface_distance(self, offset: np.ndarray) -> np.ndarray:
        """Від поверхні об'єкта до точки, зсунутої від його місця на offset (x, висота, z), метри."""
        return np.linalg.norm(offset, axis=-1)


class Mode(StrEnum):
    """Маршрут БПЛА — пряма від місця старту за плановим курсом, на висоті старту."""

    ROUTE = "route"  # летить маршрутом
    MANEUVER = "maneuver"  # відхилився, щоб розійтися з кимось
    RETURN = "return"  # повертається на маршрут


class UAV(SceneObject):
    kind = "UAV"
    base_name = "UAV"
    flight_state = (
        *SceneObject.flight_state,
        "mode",
        "route_start",
        "closest",
        "maneuver_in_progress",
        "maneuver_hold_ticks",
        "unanswered_ticks",
    )

    def __init__(
        self, name: str, position: Sequence[float] = (0.0, 0.0, 0.0), rotation: Sequence[float] | None = None
    ) -> None:
        super().__init__(name, position, rotation)
        self.safe_zones = dict(config.ZONE_RADIUS)  # метри
        self.mode = Mode.ROUTE
        self.route_start = list(self.position)  # точка, з якої починається маршрут
        self.closest: dict[str, float] = {}  # найменша відстань до кожного об'єкта від початку маневру, метри
        self.maneuver_in_progress = False  # летить обраним маневром, нової поради поки не треба
        self.maneuver_hold_ticks = 0  # стільки кроків маневр, обраний у червоній зоні, ще тримають
        self.unanswered_ticks = 0  # стільки кроків триває тривога, на яку оператор не відповів


class Obstacle(SceneObject):
    """Інший апарат, з яким можна зіткнутися."""

    kind = "Obstacle"
    base_name = "Plane"
    default_course = -90.0  # новий літак летить на схід, упоперек курсу нового БПЛА


class StaticObstacle(SceneObject):
    """Те, що не рухається. Висота — це висота основи: нова перешкода стоїть на землі."""

    moves = False


class Cylinder(StaticObstacle):  # розміри в метрах
    kind = "CylinderModel"
    base_name = "Cylinder"
    sizes = ("radius", "height")
    radius = config.CYLINDER_RADIUS
    height = config.CYLINDER_HEIGHT

    def surface_distance(self, offset: np.ndarray) -> np.ndarray:
        x, y, z = np.moveaxis(offset, -1, 0)
        aside = np.maximum(np.hypot(x, z) - self.radius, 0.0)
        above_or_below = np.maximum(np.maximum(y - self.height, -y), 0.0)
        return np.hypot(aside, above_or_below)


class Sphere(StaticObstacle):
    kind = "SphereModel"
    base_name = "Sphere"
    sizes = ("diameter",)
    diameter = config.SPHERE_DIAMETER

    def surface_distance(self, offset: np.ndarray) -> np.ndarray:
        radius = self.diameter / 2
        from_centre = offset - np.array([0.0, radius, 0.0])  # куля лежить на своїй основі
        return np.maximum(np.linalg.norm(from_centre, axis=-1) - radius, 0.0)


ObjectClasses = Mapping[str, type[SceneObject]]
CLASSES: ObjectClasses = {cls.kind: cls for cls in (UAV, Obstacle, Cylinder, Sphere)}

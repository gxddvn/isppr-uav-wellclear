"""Апарати й перешкоди на сцені: де вони, куди й як швидко рухаються. Як їх малювати, знає app/scene3d."""

import math
from collections.abc import Mapping, Sequence

from core import config


def turn_of(vector: Sequence[float]) -> float:
    """На скільки градусів напрям (збоку, вгору, вперед) відхиляється від носа апарата."""
    side, _, forward = vector
    return math.degrees(math.atan2(side, forward))


class SceneObject:
    kind: str  # так тип об'єкта записано у файлах шаблонів
    base_name: str  # з цього починається ім'я нового об'єкта: «UAV #1»
    default_altitude = config.DEFAULT_ALTITUDE
    default_course = 0.0

    def __init__(
        self, name: str, position: Sequence[float] = (0.0, 0.0, 0.0), rotation: Sequence[float] | None = None
    ) -> None:
        self.name = name
        # власні копії: політ міняє їх на місці
        self.position = list(position)  # x, висота, z: метри від центру карти
        self.rotation = list(rotation or (0.0, self.default_course, 0.0))  # куди дивиться ніс, градуси
        self.speed = 0.0  # км/год
        self.altitude = self.default_altitude
        self.target_altitude: float | None = None  # висота, до якої об'єкт іде поступово
        self.move_vector = [0.0, 0.0, 1.0]  # напрям відносно носа апарата, його міняють маневри

    @property
    def course(self) -> float:
        """Куди об'єкт справді летить, градуси від півночі. Одне число для руху, ризику й малювання."""
        return self.rotation[1] + turn_of(self.move_vector)


class UAV(SceneObject):
    kind = "UAV"
    base_name = "UAV"
    default_altitude = 0.0

    def __init__(
        self, name: str, position: Sequence[float] = (0.0, 0.0, 0.0), rotation: Sequence[float] | None = None
    ) -> None:
        super().__init__(name, position, rotation)
        self.safe_zones = dict(config.ZONE_RADIUS)  # метри
        self.maneuver_in_progress = False  # летить маневром, який обрав оператор
        self.maneuver_hold_ticks = 0  # стільки кроків програма ще тримає свій маневр


class Obstacle(SceneObject):
    """Інший апарат, з яким можна зіткнутися."""

    kind = "Obstacle"
    base_name = "Plane"
    default_altitude = 0.0
    default_course = -90.0  # новий літак летить на схід, упоперек курсу нового БПЛА


class Cylinder(SceneObject):  # розміри в метрах
    kind = "CylinderModel"
    base_name = "Cylinder"
    radius = config.CYLINDER_RADIUS
    height = config.CYLINDER_HEIGHT


class Sphere(SceneObject):
    kind = "SphereModel"
    base_name = "Sphere"
    diameter = config.SPHERE_DIAMETER


ObjectClasses = Mapping[str, type[SceneObject]]
CLASSES: ObjectClasses = {cls.kind: cls for cls in (UAV, Obstacle, Cylinder, Sphere)}

"""Апарати й перешкоди на сцені: де вони, куди й як швидко рухаються. Як їх малювати, знає app/scene3d."""

from collections.abc import Mapping, Sequence

from core import config


class SceneObject:
    kind: str  # так тип об'єкта записано у файлах шаблонів
    base_name: str  # з цього починається ім'я нового об'єкта: «UAV #1»
    scale = 1.0
    default_altitude = config.DEFAULT_ALTITUDE
    default_move_vector: Sequence[float] = (0, 0, 1)

    def __init__(
        self,
        name: str,
        position: Sequence[float] = (0.0, 0.0, 0.0),
        rotation: Sequence[float] = (0, 0, 0),
    ) -> None:
        self.name = name
        # власні копії: політ міняє їх на місці
        self.position = list(position)
        self.rotation = list(rotation)
        self.speed = 0.0  # км/год
        self.altitude = self.default_altitude
        self.target_altitude: float | None = None  # висота, до якої об'єкт іде поступово
        self.move_vector = list(self.default_move_vector)  # напрям відносно носа апарата


class UAV(SceneObject):
    kind = "UAV"
    base_name = "UAV"
    scale = config.AIRCRAFT_SCALE
    default_altitude = 0.0

    def __init__(self, name: str, position: Sequence[float] = (0, 0, 0), rotation: Sequence[float] = (0, 0, 0)) -> None:
        super().__init__(name, position, rotation)
        self.safe_zones = dict(config.ZONE_RADIUS)
        self.maneuver_in_progress = False  # летить маневром, який обрав оператор
        self.maneuver_hold_ticks = 0  # стільки кроків програма ще тримає свій маневр


class Obstacle(SceneObject):
    """Інший апарат, з яким можна зіткнутися."""

    kind = "Obstacle"
    base_name = "Plane"
    scale = config.AIRCRAFT_SCALE
    default_altitude = 0.0
    default_move_vector = (-1, 0, 0)


class Cylinder(SceneObject):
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

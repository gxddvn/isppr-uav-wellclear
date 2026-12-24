"""Що нейромережа знає про пару апаратів. Той самий код збирає ознаки для навчання й у польоті, тому вони однакові."""

import math

from core.objects import SceneObject

FEATURES = (
    "speed",  # км/год
    "other_speed",
    "course",  # градуси, від 0 до 360
    "other_course",
    "distance",  # метри
    "altitude",  # метри
    "other_altitude",
    # різниці зі знаком: плюс — у БПЛА більше
    "altitude_diff",
    "course_diff",  # від -180 до 180
    "speed_diff",
)


def angle_between(course: float, other_course: float) -> float:
    """На скільки перший курс лівіше за другий, градуси від -180 до 180."""
    return (course - other_course + 180) % 360 - 180


def pair_features(uav: SceneObject, other: SceneObject) -> list[float]:
    """Один рядок для мережі, у порядку FEATURES."""
    return [
        uav.speed,
        other.speed,
        uav.course % 360,
        other.course % 360,
        math.dist(uav.position, other.position),
        uav.altitude,
        other.altitude,
        uav.altitude - other.altitude,
        angle_between(uav.course, other.course),
        uav.speed - other.speed,
    ]

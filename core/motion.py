"""Закон руху. Той самий для польоту й для прогнозу, тому прогноз збігається з тим, що станеться на сцені."""

import math

import numpy as np

from core import config
from core.objects import SceneObject


def velocity(obj: SceneObject) -> tuple[float, float]:
    """Швидкість по карті за осями x і z, м/с."""
    course = math.radians(obj.course)
    speed = obj.speed / config.KMH_PER_MS if obj.moves else 0.0
    return math.sin(course) * speed, math.cos(course) * speed


def altitude_after(obj: SceneObject, seconds: np.ndarray, floor: float) -> np.ndarray:
    """Висота через стільки секунд: об'єкт поступово йде до своєї цілі, а якщо вона нижча за floor — до floor."""
    target = obj.altitude if obj.target_altitude is None else obj.target_altitude
    climb = max(target, floor) - obj.altitude if obj.moves else 0.0
    return obj.altitude + np.clip(climb, -config.CLIMB_SPEED * seconds, config.CLIMB_SPEED * seconds)


def path(obj: SceneObject, seconds: np.ndarray, floor: float = 0.0) -> np.ndarray:
    """Де об'єкт буде через стільки секунд: рядок (x, висота, z) на кожну мить."""
    speed_x, speed_z = velocity(obj)
    altitude = altitude_after(obj, seconds, floor)
    return np.stack((obj.position[0] + speed_x * seconds, altitude, obj.position[2] + speed_z * seconds), axis=-1)

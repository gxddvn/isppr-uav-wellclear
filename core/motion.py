"""Закон руху. Той самий для польоту й для прогнозу, тому прогноз збігається з тим, що станеться на сцені."""

import math

import numpy as np

from core import config
from core.objects import SceneObject


def velocity(obj: SceneObject) -> tuple[float, float]:
    """Швидкість по карті за осями x і z, м/с."""
    yaw = math.radians(obj.rotation[1])
    side, _, forward = obj.move_vector
    speed = obj.speed / config.KMH_PER_MS if obj.moves else 0.0
    return (
        (math.cos(yaw) * side + math.sin(yaw) * forward) * speed,
        (math.cos(yaw) * forward - math.sin(yaw) * side) * speed,
    )


def altitude_after(obj: SceneObject, steps: np.ndarray, floor: float) -> np.ndarray:
    """Висота через стільки кроків: об'єкт поступово йде до своєї цілі, але не нижче floor."""
    target = obj.altitude if obj.target_altitude is None else obj.target_altitude
    climb = max(target, floor) - obj.altitude if obj.moves else 0.0
    return obj.altitude + np.clip(climb, -config.CLIMB_PER_STEP * steps, config.CLIMB_PER_STEP * steps)


def path(obj: SceneObject, steps: np.ndarray, step_s: float, floor: float = 0.0) -> np.ndarray:
    """Де об'єкт буде через стільки кроків по step_s секунд: рядок (x, висота, z) на кожен."""
    speed_x, speed_z = velocity(obj)
    altitude = altitude_after(obj, steps, floor)
    if obj.moves:
        altitude = np.maximum(altitude, floor)
    seconds = steps * step_s
    return np.stack((obj.position[0] + speed_x * seconds, altitude, obj.position[2] + speed_z * seconds), axis=-1)

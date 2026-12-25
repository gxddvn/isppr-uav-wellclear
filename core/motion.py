"""Закон руху. Той самий для польоту й для прогнозу, тому прогноз збігається з тим, що станеться на сцені."""

import math
from collections.abc import Sequence

import numpy as np

from core import config
from core.objects import UAV, Mode, SceneObject


def velocity(obj: SceneObject, course: float) -> np.ndarray:
    """Швидкість по карті за осями x і z, м/с."""
    speed = obj.speed / config.KMH_PER_MS if obj.moves else 0.0
    return np.array([math.sin(math.radians(course)), math.cos(math.radians(course))]) * speed


def offset_from_route(uav: UAV) -> float:
    """На скільки метрів БПЛА збоку від свого маршруту; плюс — ліворуч."""
    course = math.radians(uav.rotation[1])
    x, z = uav.position[0] - uav.route_start[0], uav.position[2] - uav.route_start[2]
    return x * math.cos(course) - z * math.sin(course)


def seconds_to_route(uav: UAV) -> float:
    """За скільки секунд БПЛА, який повертається, буде на маршруті."""
    towards = uav.speed / config.KMH_PER_MS * math.sin(math.radians(config.RETURN_TURN))
    return abs(offset_from_route(uav)) / towards


# Найменші дозволені висоти по дорозі: (з якої секунди, метри). Перша — там, де об'єкт зараз.
Heights = Sequence[tuple[float, float]]
NO_LIMIT: Heights = ((0.0, 0.0),)


def floor_at(altitude: float, second: float, heights: Heights) -> float:
    """
    Нижче об'єкт не опуститься, коли він на такій висоті й на такій секунді шляху.
    Коли попереду вищий район, ця межа діє заздалегідь: щойно лишається рівно стільки часу, скільки треба на підйом.
    """
    floor = 0.0
    for since, height in heights:
        if since <= second:
            floor = height
        elif since - second <= (height - altitude) / config.CLIMB_SPEED + config.CLIMB_EARLY_S:
            floor = max(floor, height)
    return floor


def altitude_after(obj: SceneObject, seconds: np.ndarray, heights: Heights = NO_LIMIT) -> np.ndarray:
    """Висота через стільки секунд: об'єкт поступово йде до своєї цілі, але не нижче дозволеного."""
    if not obj.moves:
        return np.full(len(seconds), obj.altitude)
    target = obj.altitude if obj.target_altitude is None else obj.target_altitude
    if len(heights) == 1:
        climb = max(target, heights[0][1]) - obj.altitude
        return obj.altitude + np.clip(climb, -config.CLIMB_SPEED * seconds, config.CLIMB_SPEED * seconds)
    # висоти міняються по дорозі: рахуємо крок за кроком, точно так, як летітиме БПЛА
    altitudes, climb = [obj.altitude], config.CLIMB_SPEED * config.STEP_S
    for step in range(round(float(seconds[-1]) / config.STEP_S)):
        goal = max(target, floor_at(altitudes[-1], step * config.STEP_S, heights))
        altitudes.append(altitudes[-1] + min(max(goal - altitudes[-1], -climb), climb))
    return np.array(altitudes)[np.rint(seconds / config.STEP_S).astype(int)]


def path_key(obj: SceneObject) -> tuple:
    """Усе, від чого залежить path, крім часу й дозволених висот: однакові ключі — однаковий шлях."""
    route = (obj.mode, *obj.route_start) if isinstance(obj, UAV) else ()
    return (obj.moves, *obj.position, obj.altitude, obj.target_altitude, obj.rotation[1], obj.turn, obj.speed, *route)


def path(obj: SceneObject, seconds: np.ndarray, heights: Heights = NO_LIMIT) -> np.ndarray:
    """Де об'єкт буде через стільки секунд: рядок (x, висота, z) на кожну мить."""
    before_turn = seconds
    if isinstance(obj, UAV) and obj.mode == Mode.RETURN:  # спершу до маршруту, потім уздовж нього
        before_turn = np.minimum(seconds, seconds_to_route(obj))
    x, z = np.outer(velocity(obj, obj.course), before_turn) + np.outer(
        velocity(obj, obj.rotation[1]), seconds - before_turn
    )
    return np.stack((obj.position[0] + x, altitude_after(obj, seconds, heights), obj.position[2] + z), axis=-1)

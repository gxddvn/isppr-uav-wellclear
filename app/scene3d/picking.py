"""Який об'єкт під курсором."""

import numpy as np

from core import config
from core.objects import SceneObject

from .camera import metres_per_pixel, ray_through


def pick(scene, x: float, y: float) -> tuple[SceneObject, np.ndarray] | tuple[None, None]:
    """
    Об'єкт у цій точці екрана, найближчий до камери, і точка сцени, за яку його взяли.
    Апарати здалеку дрібні, тому влучити можна й поруч, але той, на який натиснули точно, важливіший.
    """
    eye, direction = ray_through(scene, x, y)
    hits = []
    for obj in scene.objects:
        along, gap = _closest_approach(eye, direction, obj, scene.camera_distance + config.CAMERA_VIEW_BEYOND)
        if obj.moves:  # відстань рахується до середини апарата, а малюємо його завбільшки AIRCRAFT_SIZE
            gap = max(gap - config.AIRCRAFT_SIZE / 2 * scene.enlarge, 0.0)
        if along > 0 and gap <= config.CLICK_PIXELS * metres_per_pixel(scene, along):
            hits.append((gap > 0, along, obj))
    if not hits:
        return None, None
    _, along, obj = min(hits, key=lambda hit: hit[:2])
    return obj, eye + along * direction


def _closest_approach(eye: np.ndarray, direction: np.ndarray, obj: SceneObject, far: float) -> tuple[float, float]:
    """
    Де промінь найближчий до об'єкта: скільки метрів до цієї точки від камери й від неї до поверхні об'єкта.
    Шукаємо не далі за far, туди ж дістає й картинка.
    """
    near = 0.0
    for _ in range(4):  # відстань до опуклого тіла має один мінімум: щоразу шукаємо його в сто разів точніше
        along = np.linspace(near, far, 201)
        gaps = obj.surface_distance(eye + np.outer(along, direction) - np.array(obj.position))
        best = int(gaps.argmin())  # перший нуль — там, де промінь входить у тіло
        near, far = along[max(best - 1, 0)], along[min(best + 1, 200)]
    return float(along[best]), float(gaps[best])

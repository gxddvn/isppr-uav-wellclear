"""Камера: звідки вона дивиться і що видно в кожній точці екрана."""

import math
from typing import NamedTuple

import numpy as np
from OpenGL.GL import (
    GL_MODELVIEW,
    GL_PROJECTION,
    glFrustum,
    glLoadIdentity,
    glMatrixMode,
    glMultMatrixf,
    glTranslatef,
)

from core import config


class View(NamedTuple):
    """Де камера стоїть і куди дивиться: точка й три напрями завдовжки 1, усе в координатах сцени."""

    eye: np.ndarray
    right: np.ndarray
    up: np.ndarray
    forward: np.ndarray


def view_of(scene) -> View:
    """Дивиться на scene.camera_target з відстані, яку обрав користувач."""
    yaw = math.radians(scene.camera_yaw)
    pitch = math.radians(max(scene.camera_pitch, lowest_pitch(scene)))
    forward = -np.array([math.cos(pitch) * math.sin(yaw), math.sin(pitch), math.cos(pitch) * math.cos(yaw)])
    right = np.array([math.cos(yaw), 0.0, -math.sin(yaw)])
    eye = np.array(scene.camera_target) - scene.camera_distance * forward
    return View(eye, right, np.cross(right, forward), forward)


def lowest_pitch(scene) -> float:
    """Найменший нахил, з якого камера ще над землею, градуси. Апарат високо — на нього можна глянути й знизу."""
    climb = (config.CAMERA_MIN_HEIGHT - scene.camera_target[1]) / scene.camera_distance
    return min(math.degrees(math.asin(min(max(climb, -1.0), 1.0))), config.CAMERA_PITCH_MAX)


def metres_per_pixel(scene, distance: float) -> float:
    """Скільки метрів займає одна точка екрана на такій відстані від камери."""
    return 2 * math.tan(math.radians(config.CAMERA_FIELD_OF_VIEW / 2)) * distance / max(scene.height(), 1)


def ray_through(scene, x: float, y: float) -> tuple[np.ndarray, np.ndarray]:
    """Промінь від камери крізь точку екрана: звідки він іде й у якому напрямі."""
    view, pixel = view_of(scene), metres_per_pixel(scene, 1.0)
    aside, above = (x - scene.width() / 2) * pixel, (scene.height() / 2 - y) * pixel
    direction = view.forward + aside * view.right + above * view.up
    return view.eye, direction / np.linalg.norm(direction)


def apply_camera(scene):
    eye, right, up, forward = view_of(scene)
    glLoadIdentity()
    # OpenGL читає матрицю стовпцями: кожна трійка тут — стовпець. Навпаки камера повернулася б у протилежний бік
    columns = [[*column, 0.0] for column in zip(right.tolist(), up.tolist(), (-forward).tolist(), strict=True)]
    glMultMatrixf([*columns[0], *columns[1], *columns[2], 0.0, 0.0, 0.0, 1.0])
    glTranslatef(*(-eye).tolist())


def set_projection(w, h, distance):
    """distance — від камери до цілі, метри. Ближня межа росте разом із нею, інакше глибині бракує точності."""
    near = max(1.0, distance / 100)
    half_height = math.tan(math.radians(config.CAMERA_FIELD_OF_VIEW / 2)) * near
    half_width = half_height * w / max(h, 1)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    glFrustum(-half_width, half_width, -half_height, half_height, near, distance + config.CAMERA_VIEW_BEYOND)
    glMatrixMode(GL_MODELVIEW)

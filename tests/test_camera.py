"""Камера й миша: що видно на екрані й що робить рух миші чи тачпада."""

import numpy as np
import pytest

from tests.ui import RecordedGL, open_scene
from tests.world import uav


@pytest.fixture
def gl(monkeypatch):
    return RecordedGL(monkeypatch)


def seen_from_camera(calls, point):
    """Де точка світу в очах камери: праворуч, угору й назад від неї, метри. Рахує так само, як OpenGL."""
    [matrix] = [args[0] for name, *args in calls if name == "glMultMatrixf"]
    shift = next(args for name, *args in calls if name == "glTranslatef")  # решта — місця об'єктів
    return (np.array(matrix).reshape(4, 4, order="F") @ [*np.add(point, shift), 1])[:3]


@pytest.mark.parametrize("yaw", range(-180, 180, 30))
@pytest.mark.parametrize("pitch", [0, 25, 60, 89])
def test_uav_stays_in_the_center_and_vertical_stays_vertical_when_the_camera_turns(gl, yaw, pitch):
    scene = open_scene([uav(x=700, y=60, z=-300)])
    scene.camera_yaw, scene.camera_pitch = float(yaw), float(pitch)
    calls = gl.draw(scene)
    assert seen_from_camera(calls, (700, 60, -300)) == pytest.approx([0, 0, -scene.camera_distance], abs=1e-3)
    above = seen_from_camera(calls, (700, 70, -300))
    assert above[0] == pytest.approx(0, abs=1e-3)
    assert above[1] > 0

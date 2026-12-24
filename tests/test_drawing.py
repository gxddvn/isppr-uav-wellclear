"""Що сцена малює. Замість відеокарти виклики OpenGL записує RecordedGL: як це виглядає, видно лише очима."""

import pytest
import trimesh

from app.scene3d.scene3d import MODEL_CLASSES
from tests.ui import RecordedGL, open_scene

MESH = trimesh.creation.box()


@pytest.fixture
def gl(monkeypatch):
    return RecordedGL(monkeypatch)


def names(calls):
    return [call[0] for call in calls]


def test_frame_frees_everything_it_creates(gl):
    scene = open_scene()
    for kind in MODEL_CLASSES:
        scene.add_model(kind)
    calls = names(gl.draw(scene))
    assert calls.count("gluNewQuadric") == calls.count("gluDeleteQuadric") == 2  # вежа й сфера


def test_fifty_models_added_and_deleted_leave_nothing_behind(gl):
    scene = open_scene()
    scene.meshes = dict.fromkeys(("UAV", "Obstacle"), MESH)
    prepared = 0
    for _ in range(3):
        for i in range(50):
            scene.add_model(list(MODEL_CLASSES)[i % len(MODEL_CLASSES)])
        prepared += names(gl.draw(scene)).count("glGenLists")
        scene.objects.clear()
        gl.draw(scene)
    assert prepared == len(scene.meshes)  # 3D-модель одна на всі апарати цього типу

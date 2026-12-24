"""Файл сцени: що записали, те й відкрили, а зламаний файл нічого не міняє."""

import copy
import json

import pytest
from PyQt6.QtWidgets import QFileDialog, QMessageBox

from core.paths import TEMPLATES_DIR
from core.scenario import read_scenario
from tests.ui import open_window
from tests.world import World, plane, uav


@pytest.fixture
def messages(monkeypatch):
    shown = []
    for kind in ("information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, kind, lambda parent, title, text, *args: shown.append(text))
    return shown


@pytest.fixture
def path(monkeypatch, tmp_path):
    """Файл, який користувач вибирає і щоб зберегти, і щоб відкрити."""
    path = str(tmp_path / "scene.json")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (path, ""))
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (path, ""))
    return path


def full_scene():
    """Вікно, в якому змінено все, що зберігає файл."""
    window = open_window([uav(x=12.5, y=61, z=-3, course=33), plane(x=500, z=3000), uav(x=900, name="UAV #2")])
    tower, sphere = window.scene3d.add_model("CylinderModel"), window.scene3d.add_model("SphereModel")
    tower.position[:], tower.altitude, tower.radius, tower.height = [100.0, 5.0, 700.0], 5.0, 33.0, 140.0
    sphere.position[:], sphere.altitude, sphere.diameter = [-80.0, 70.0, 650.0], 70.0, 25.0
    window.district_heights_panel.table.cellWidget(2, 1).setValue(41)
    window.sim_panel.speed_slider.setValue(8)
    return window


def contents(window):
    objects = [
        (type(o), o.name, o.position, o.rotation, o.altitude, o.speed, [getattr(o, size) for size in o.sizes])
        for o in window.flight.objects
    ]
    return copy.deepcopy((objects, window.flight.kyiv_map.min_altitudes(), window.flight.speed_factor))


def test_saved_scene_opens_the_same(messages, path):
    window = full_scene()
    window.templates_panel.save_template()

    opened = open_window()
    assert contents(opened) != contents(window)
    opened.templates_panel.load_template_dialog()
    assert contents(opened) == contents(window)
    assert opened.district_heights_panel.table.cellWidget(2, 1).value() == 41
    assert opened.sim_panel.speed_slider.value() == 8
    assert opened.model_browser.list.count() == 5
    assert messages[-1] == "Шаблон 'scene.json' завантажено!"


def test_opened_scene_flies_the_same(path):
    """Вежа з файлу — така сама загроза, як і вежа, яку щойно поставили."""
    world = World([uav()])
    world.add("Cylinder", z=400)
    opened = World(world.save())
    assert opened.fly("Вправо") == world.fly("Вправо")


def broken(**changes):
    """Файл, у якому все добре, крім changes."""
    return {"name": "x", "objects": [uav()], "min_altitudes": {"Печерський район": 40}, "speed_factor": 1.0} | changes


BROKEN_FILES = {
    "не JSON": "це не JSON {",
    "не словник": [],
    "без об'єктів": {},
    "об'єкти не списком": broken(objects=5),
    "другий об'єкт без координат": broken(objects=[uav(), {"type": "UAV", "id": "UAV #2"}]),
    "координат дві": broken(objects=[uav() | {"position": [1, 2]}]),
    "координата словом": broken(objects=[uav() | {"position": [1, "x", 2]}]),
    "координата NaN": broken(objects=[uav(x=float("nan"))]),
    "швидкість порожня": broken(objects=[uav(speed=None)]),
    "невідомий тип": broken(objects=[uav() | {"type": "Balloon"}]),
    "однакові імена": broken(objects=[uav(), uav(x=100)]),
    "вежа без розміру": broken(objects=[uav() | {"type": "CylinderModel", "radius": 0}]),
    "висота словом": broken(min_altitudes={"Печерський район": "високо"}),
    "невідомі райони": broken(min_altitudes={"Атлантида": 5}),
    "швидкість словом": broken(speed_factor="швидко"),
    "швидкість нульова": broken(speed_factor=0),
}


@pytest.mark.parametrize("flying", [False, True])
@pytest.mark.parametrize("content", BROKEN_FILES.values(), ids=BROKEN_FILES)
def test_broken_file_changes_nothing(messages, path, content, flying):
    window = full_scene()
    if flying:
        window.sim_panel.btn_start.click()
        window.scene3d.update_simulation_step()
    before, selected = contents(window), window.scene3d.selected
    with open(path, "w", encoding="utf-8") as f:
        f.write(content if isinstance(content, str) else json.dumps(content))
    window.templates_panel.load_template_dialog()
    assert len(messages) == 1
    assert messages[0].startswith("Не вдалося завантажити шаблон")
    assert contents(window) == before
    assert window.scene3d.selected is selected
    assert window.scene3d.timer.isActive() is window.flight.in_progress is flying


def test_cancelled_dialog_changes_nothing(messages, monkeypatch):
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: ("", ""))
    window = full_scene()
    before = contents(window)
    window.templates_panel.load_template_dialog()
    assert contents(window) == before
    assert messages == []


def test_old_template_leaves_the_heights_and_the_speed(messages):
    """У старих файлах немає ні висот, ні швидкості, ні розмірів."""
    window = full_scene()
    heights = window.flight.kyiv_map.min_altitudes()
    path = str(TEMPLATES_DIR / "Uav_Scenario_1.json")
    assert set(read_scenario(path)) == {"name", "created_at", "objects"}
    window.templates_panel._load_template_from_path(path)
    assert [o.name for o in window.flight.objects] == ["UAV #1", "Plane #1"]
    assert window.flight.kyiv_map.min_altitudes() == heights
    assert window.flight.speed_factor == 1.6


@pytest.mark.parametrize("factor, slider", [(0.01, 1), (1.0, 5), (99, 10)])
def test_speed_from_a_file_stays_within_the_slider(factor, slider):
    window = open_window([uav()])
    window.scene3d.load_objects([uav()], speed_factor=factor)
    assert window.sim_panel.speed_slider.value() == slider
    assert window.flight.speed_factor == slider / 5

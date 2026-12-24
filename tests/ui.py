"""Сцена й вікно з PyQt для тестів. Логіку польоту перевіряють без неї, через tests/world.py."""

import copy

from PyQt6.QtWidgets import QApplication

from app.main import MainWindow
from app.scene3d.kyiv_map import KyivMapLayer
from app.scene3d.scene3d import MODEL_CLASSES, Scene3D
from app.scene_files import SceneFiles
from core.flight import Flight
from core.paths import MAPS_DIR
from tests.world import FixedModel, plane, uav

_app = QApplication.instance() or QApplication([])


def open_scene(objects=(), min_altitude=0.0):
    """Сцена без 3D-моделей: щоб їх підготувати, потрібна відеокарта."""
    layer = KyivMapLayer("")
    layer.load(MAPS_DIR / "kyiv_map_bounds.json", MAPS_DIR / "kyiv_districts_clean.geojson")
    for district in layer.districts:
        district.min_altitude = float(min_altitude)
    scene = Scene3D(Flight(layer, FixedModel(), MODEL_CLASSES), SceneFiles(layer))
    scene.load_objects(copy.deepcopy(list(objects)))
    return scene


def open_window(objects=()):
    """Уся програма, але теж без 3D-моделей."""
    window = MainWindow(ml_system=FixedModel())
    window.scene3d.meshes = {}
    window.scene3d.load_objects(copy.deepcopy(list(objects)))
    window.project.mark_saved()
    return window


def full_scene():
    """Вікно, в якому змінено все, що зберігає файл."""
    window = open_window([uav(x=12.5, y=61, z=-3, course=33), plane(x=500, z=3000), uav(x=900, name="UAV #2")])
    tower, sphere = window.scene3d.add_model("CylinderModel"), window.scene3d.add_model("SphereModel")
    tower.position[:], tower.altitude, tower.radius, tower.height = [100.0, 5.0, 700.0], 5.0, 33.0, 140.0
    sphere.position[:], sphere.altitude, sphere.diameter = [-80.0, 70.0, 650.0], 70.0, 25.0
    window.district_heights_panel.table.cellWidget(2, 1).setValue(41)
    window.sim_panel.speed_slider.setValue(8)
    window.project.mark_saved()
    return window


def contents(window):
    objects = [
        (type(o), o.name, o.position, o.rotation, o.altitude, o.speed, [getattr(o, size) for size in o.sizes])
        for o in window.flight.objects
    ]
    return copy.deepcopy((objects, window.flight.kyiv_map.min_altitudes(), window.flight.speed_factor))

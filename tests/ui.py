"""Сцена й вікно з PyQt для тестів. Логіку польоту перевіряють без неї, через tests/world.py."""

import copy
import itertools
import sys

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
    """Сцена без решти вікна."""
    layer = KyivMapLayer("")
    layer.load(MAPS_DIR / "kyiv_map_bounds.json", MAPS_DIR / "kyiv_districts_clean.geojson")
    for district in layer.districts:
        district.min_altitude = float(min_altitude)
    scene = Scene3D(Flight(layer, FixedModel(), MODEL_CLASSES), SceneFiles(layer))
    scene.load_objects(copy.deepcopy(list(objects)))
    return scene


def open_window(objects=()):
    """Уся програма."""
    window = MainWindow(ml_system=FixedModel())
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
    window.sim_panel.control.setCurrentIndex(1)
    window.project.mark_saved()
    return window


def contents(window):
    objects = [
        (type(o), o.name, o.position, o.rotation, o.altitude, o.speed, [getattr(o, size) for size in o.sizes])
        for o in window.flight.objects
    ]
    flight = window.flight
    return copy.deepcopy((objects, flight.kyiv_map.min_altitudes(), flight.speed_factor, flight.control))


class RecordedGL:
    """
    Замість відеокарти: записує все, що сцена хотіла намалювати. Показувати вікно для цього не треба.

    calls — (назва функції, її аргументи) у тому порядку, як їх викликано.
    """

    def __init__(self, monkeypatch):
        self.calls: list[tuple] = []
        self._numbers = itertools.count(1)
        for name, module in list(sys.modules.items()):
            if name.startswith("app.scene3d."):
                for function in vars(module).copy():
                    if function.startswith("gl"):
                        monkeypatch.setattr(module, function, self._recorder(function))

    def _recorder(self, name):
        def call(*args):
            self.calls.append((name, *args))
            return next(self._numbers)  # номер створеного: display list, квадрик

        return call

    def draw(self, scene) -> list[tuple]:
        """Один кадр."""
        self.calls.clear()
        scene.paintGL()
        return list(self.calls)

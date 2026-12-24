"""Сцена й вікно з PyQt для тестів. Логіку польоту перевіряють без неї, через tests/world.py."""

import copy

from PyQt6.QtWidgets import QApplication

from app.main import MainWindow
from app.scene3d.kyiv_map import KyivMapLayer
from app.scene3d.scene3d import MODEL_CLASSES, Scene3D
from app.scene_files import SceneFiles
from core.flight import Flight
from core.paths import MAPS_DIR
from tests.world import FixedModel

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
    return window

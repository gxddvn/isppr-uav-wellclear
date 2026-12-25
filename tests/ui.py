"""Сцена й вікно з PyQt для тестів. Логіку польоту перевіряють без неї, через tests/world.py."""

import copy
import itertools
import os
import sys

import numpy as np
from PyQt6.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt6.QtGui import QFont, QFontDatabase, QKeyEvent, QMouseEvent, QWheelEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from app.main import MainWindow
from app.scene3d.camera import metres_per_pixel, view_of
from app.scene3d.kyiv_map import KyivMapLayer
from app.scene3d.scene3d import MODEL_CLASSES, Scene3D
from app.scene_files import SceneFiles
from core.flight import Flight
from core.paths import MAPS_DIR
from tests.world import FixedModel, plane, uav

_app = QApplication.instance() or QApplication([])

if sys.platform == "win32":
    # Без екрана Qt на Windows не бачить жодного шрифту: кожна літера стає широким квадратом, і панелі не вміщаються.
    # Segoe UI 9 — шрифт, яким Windows малює справжнє вікно.
    for _file in ("segoeui.ttf", "segoeuib.ttf"):
        assert QFontDatabase.addApplicationFont(os.path.join(os.environ["SYSTEMROOT"], "Fonts", _file)) != -1, _file
    _app.setFont(QFont("Segoe UI", 9))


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


def type_in(field, text):
    """Набирає число з клавіатури замість того, що в полі. З поля не виходить і Enter не натискає."""
    field.selectAll()
    QTest.keyClick(field, Qt.Key.Key_Delete)
    for letter in text:  # QTest.keyClicks знає лише латиницю
        QApplication.sendEvent(field, QKeyEvent(QEvent.Type.KeyPress, 0, Qt.KeyboardModifier.NoModifier, letter))


LEFT, RIGHT = Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton
SHIFT = Qt.KeyboardModifier.ShiftModifier


def on_screen(scene, point):
    """У якій точці екрана видно цю точку сцени (x, висота, z)."""
    view = view_of(scene)
    offset = np.array(point) - view.eye
    pixel = metres_per_pixel(scene, float(offset @ view.forward))
    return scene.width() / 2 + offset @ view.right / pixel, scene.height() / 2 - offset @ view.up / pixel


def press(scene, x, y, button=LEFT, modifiers=Qt.KeyboardModifier.NoModifier, held=None):
    _send(scene, QEvent.Type.MouseButtonPress, x, y, button, held or button, modifiers)


def move(scene, x, y, held=LEFT, modifiers=Qt.KeyboardModifier.NoModifier):
    _send(scene, QEvent.Type.MouseMove, x, y, Qt.MouseButton.NoButton, held, modifiers)


def release(scene, x, y, button=LEFT):
    _send(scene, QEvent.Type.MouseButtonRelease, x, y, button, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)


def _send(scene, kind, x, y, button, held, modifiers):
    pos = QPointF(x, y)
    QApplication.sendEvent(scene, QMouseEvent(kind, pos, pos, button, held, modifiers))


def click(scene, x, y):
    press(scene, x, y)
    release(scene, x, y)


def drag(scene, start, by, button=LEFT, modifiers=Qt.KeyboardModifier.NoModifier):
    """Тягне від точки start на by точок екрана, трьома рухами."""
    (x, y), (dx, dy) = start, by
    press(scene, x, y, button, modifiers)
    for part in (1 / 3, 2 / 3, 1):
        move(scene, x + dx * part, y + dy * part, button, modifiers)
    release(scene, x + dx, y + dy, button)


def scroll(scene, dy, dx=0):
    """Коліщатко шле 120 за один крок, тачпад — багато менших чисел."""
    nothing, pos = QPoint(0, 0), QPointF(0, 0)
    buttons, keys = Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier
    phase = Qt.ScrollPhase.NoScrollPhase
    QApplication.sendEvent(scene, QWheelEvent(pos, pos, nothing, QPoint(dx, dy), buttons, keys, phase, False))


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

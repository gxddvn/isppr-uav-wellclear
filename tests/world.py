"""
Сцена для тестів: одна точка, через яку тести бачать логіку програми.

Тести не звертаються до класів програми напряму. Коли логіка переїжджає в інше місце,
міняється лише цей файл, а сценарії й очікувані числа лишаються.
"""

import copy
import json
import logging
import math
import re
from unittest import mock

from PyQt6.QtWidgets import QApplication

from app.scene3d import scene3d as scene_module
from core.paths import TEMPLATES_DIR

MANEUVERS = ("Підйом", "Спуск", "Вліво", "Вправо")
ML_RISK = 0.04  # так мережа відповідає на швидкостях зі сцени, тому тестам PyTorch не потрібен

_app = QApplication.instance() or QApplication([])


def _program_log():
    """Список, куди потрапляє кожен рядок логу сцени."""
    lines = []
    handler = logging.Handler()
    handler.emit = lambda record: lines.append(record.getMessage())
    logger = logging.getLogger(scene_module.__name__)
    logger.setLevel(logging.DEBUG)
    logger.handlers = [handler]
    return lines


class FixedModel:
    """Замість нейромережі: завжди той самий ризик. Запам'ятовує ознаки, які їй передали."""

    def __init__(self, risk=ML_RISK):
        self.risk = risk
        self.features = []

    def predict(self, features):
        self.features.append(list(features))
        return self.risk


def uav(x=0.0, y=50.0, z=0.0, course=0.0, speed=120.0, name="UAV #1"):
    return {
        "id": name,
        "type": "UAV",
        "position": [float(x), float(y), float(z)],
        "rotation": [0, course, 0],
        "altitude": float(y),
        "speed": speed,
        "move_vector": [0, 0, 1],
    }


def plane(x=0.0, y=50.0, z=0.0, course=180.0, speed=180.0, name="Plane #1"):
    """course — справжній напрям польоту. Модель літака в програмі повернуто відносно нього на 90°."""
    return {
        "id": name,
        "type": "Obstacle",
        "position": [float(x), float(y), float(z)],
        "rotation": [0, course + 90, 0],
        "altitude": float(y),
        "speed": speed,
        "move_vector": [-1, 0, 0],
    }


def template(name):
    return json.loads((TEMPLATES_DIR / name).read_text(encoding="utf-8"))["objects"]


class World:
    def __init__(self, objects, ml_risk=ML_RISK, min_altitude=0.0, sim_speed=1.0):
        self.model = FixedModel(ml_risk)
        self.log = _program_log()
        with mock.patch.object(scene_module, "load_gltf_model", lambda path: None):
            self.scene = scene_module.Scene3D(ml_system=self.model)
        self.scene.sim_speed = sim_speed
        for district in self.scene.kyiv_map.districts:
            district["min_altitude"] = float(min_altitude)
        self.load(objects)

    # --- сцена ---
    @property
    def objects(self):
        return self.scene.objects

    @property
    def uav(self):
        return next(o for o in self.objects if type(o).__name__ == "UAV")

    @property
    def others(self):
        return [o for o in self.objects if o is not self.uav]

    def load(self, objects):
        self.scene.load_objects_from_template(copy.deepcopy(objects))

    def save(self):
        return json.loads(json.dumps(self.scene.get_objects_data()))

    def add(self, model_type, x=0.0, z=0.0):
        model = self.scene.add_model(model_type)
        model.position[0], model.position[2] = float(x), float(z)
        return model

    # --- ризик і рада ---
    def _threats(self):
        return [o for o in self.objects if type(o).__name__ == "Obstacle"]

    def risk(self):
        return float(scene_module.compute_collaborative_risk(self.uav, self._threats(), self.model))

    def warning_options(self):
        """Що бачить оператор у жовтій зоні."""
        return {m["name"]: m for m in self.scene.handle_warning_zone(self.uav, self._threats())}

    def danger_decision(self):
        """Маневр, який у червоній зоні обирає програма, і оцінки варіантів."""
        start = len(self.log)
        self.scene.handle_danger_zone(self.uav, self._threats())
        lines = self.log[start:]
        scores = [re.search(r"Оцінка «(.+?)».*ризик (-?[\d.]+)", line) for line in lines]
        return {
            "choice": self._chosen(lines)[-1],
            "scores": {m.group(1): float(m.group(2)) for m in scores if m},
            "altitude": self.uav.target_altitude,
        }

    @staticmethod
    def _chosen(lines):
        return [m.group(1) for m in (re.search(r"Маневр «(.+?)»", line) for line in lines) if m]

    # --- політ ---
    def start(self):
        self.scene.start_simulation()

    def stop(self):
        self.scene.stop_simulation()

    def step(self, operator="Підйом"):
        """Один крок. Повертає рішення, які під час нього ухвалили оператор і програма."""
        decisions = []

        def answer(parent, title, label, options, *args):
            picked = next(o for o in options if o.startswith(operator))
            decisions.append(f"оператор: {operator}")
            return picked, True

        start = len(self.log)
        with mock.patch.object(scene_module.QInputDialog, "getItem", answer):
            self.scene.update_simulation_step()
        return decisions + [f"програма: {name}" for name in self._chosen(self.log[start:])]

    def distance(self, other=None):
        """Найменша відстань від БПЛА до інших апаратів."""
        others = [other] if other else self.others
        a = self.uav
        return min(
            math.dist((a.position[0], a.altitude, a.position[2]), (o.position[0], o.altitude, o.position[2]))
            for o in others
        )

    def fly(self, operator="Підйом", max_steps=3000):
        """Летить, доки апарати не розійдуться. Оператор щоразу обирає той самий маневр."""
        self.start()
        closest, max_risk, decisions = math.inf, 0.0, []
        for _ in range(max_steps):
            max_risk = max(max_risk, self.risk())
            decisions += self.step(operator)
            closest = min(closest, self.distance())
            if self.distance() > closest + 40:
                break
        return {
            "closest": round(closest, 2),
            "max_risk": round(max_risk, 3),
            "decisions": decisions,
            "end_altitude": round(self.uav.altitude, 2),
        }

    # --- карта ---
    def drawn_districts(self):
        """Райони так, як їх видно на сцені: назва й перший контур."""
        layer = self.scene.kyiv_map
        return [(d["name"], layer.mirror_polygon_x(d["polygons"][0])) for d in layer.districts]

    def set_min_altitude(self, name, value):
        self.scene.kyiv_map.set_min_altitude_for_district_by_name(name, value)

    def min_altitude_at(self, x, z):
        return self.scene.kyiv_map.get_min_altitude(x, z)

    def contains(self, polygon, x, z):
        return self.scene.kyiv_map.point_in_polygon(x, z, polygon)

    def metres_per_unit(self):
        """Скільки метрів землі в одній одиниці карти (з півдня на північ)."""
        layer = self.scene.kyiv_map
        return (layer.north - layer.south) * 111_320 / (2 * layer.scale)

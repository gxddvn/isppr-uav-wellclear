"""
Сцена для тестів: одна точка, через яку тести бачать логіку програми.

Тести не звертаються до класів програми напряму. Коли логіка переїжджає в інше місце,
міняється лише цей файл, а сценарії й очікувані числа лишаються. PyQt і OpenGL тут не потрібні:
вікно й сцену перевіряють тести, які беруть tests/ui.py.
"""

import copy
import json
import math

import numpy as np

from app import texts
from core import config
from core.flight import Control, Flight
from core.kyiv_map import KyivMap, point_in_polygon
from core.paths import MAPS_DIR, TEMPLATES_DIR

MANEUVERS = tuple(texts.MANEUVERS.values())
ML_RISK = 0.04  # відповідь мережі, коли небезпеки немає


class FixedModel:
    """Замість нейромережі: завжди той самий ризик. Запам'ятовує ознаки, які їй передали."""

    def __init__(self, risk=ML_RISK):
        self.risk = risk
        self.features = []

    def predict_many(self, rows):
        self.features += [list(row) for row in rows]
        return [self.risk] * len(rows)


def uav(x=0.0, y=50.0, z=0.0, course=0.0, speed=120.0, name="UAV #1"):
    return {
        "id": name,
        "type": "UAV",
        "position": [float(x), float(y), float(z)],
        "rotation": [0, course, 0],
        "altitude": float(y),
        "speed": speed,
    }


def plane(x=0.0, y=50.0, z=0.0, course=180.0, speed=180.0, name="Plane #1"):
    return {
        "id": name,
        "type": "Obstacle",
        "position": [float(x), float(y), float(z)],
        "rotation": [0, course, 0],
        "altitude": float(y),
        "speed": speed,
    }


def template(name):
    return json.loads((TEMPLATES_DIR / name).read_text(encoding="utf-8"))["objects"]


def kyiv_map(min_altitude=0.0):
    city = KyivMap()
    city.load(MAPS_DIR / "kyiv_map_bounds.json", MAPS_DIR / "kyiv_districts_clean.geojson")
    for district in city.districts:
        district.min_altitude = float(min_altitude)
    return city


class World:
    def __init__(self, objects, ml_risk=ML_RISK, min_altitude=0.0, sim_speed=1.0, control=Control.ADVISE):
        self.model = None if ml_risk is None else FixedModel(ml_risk)  # None — мережу вимкнено, як у програмі
        self.flight = Flight(kyiv_map(min_altitude), self.model)
        self.flight.speed_factor = sim_speed
        self.load(objects)
        self.flight.control = control

    # --- сцена ---
    @property
    def objects(self):
        return self.flight.objects

    @property
    def uav(self):
        return self.flight.uav

    @property
    def others(self):
        return [o for o in self.objects if o is not self.uav]

    def load(self, objects):
        self.flight.load(copy.deepcopy(objects))

    def save(self):
        return json.loads(json.dumps(self.flight.save()))

    def save_now(self):
        """Де всі об'єкти зараз. save посеред польоту повертає сцену, якою вона була на «Старті»."""
        return {obj.name: (list(obj.position), obj.course) for obj in self.objects}

    def add(self, model_type, x=0.0, z=0.0):
        obj = self.flight.add(f"{model_type}Model")
        obj.position[0], obj.position[2] = float(x), float(z)
        return obj

    # --- ризик і рада ---
    def risk(self):
        return float(self.flight.risk_of(self.uav))

    def threats(self):
        return self.flight.threats_to(self.uav)

    def warning_options(self):
        """Що радимо операторові. move_vector — куди БПЛА справді полетить, якщо це обрати."""
        options = self.flight.warning_options(self.uav)
        return {texts.MANEUVERS[o.maneuver]: {**vars(o), "move_vector": self._flown(o)} for o in options}

    def _flown(self, option):
        """Перший крок після маневру: на схід, угору, на північ; 1 — уся швидкість апарата."""
        trial = copy.deepcopy(self.uav)
        trial.turn = option.turn
        x, y, z = trial.position
        self.flight._move(trial)
        full_step = trial.speed / 3.6 * config.STEP_S
        return [(x - trial.position[0]) / full_step, trial.position[1] - y, (trial.position[2] - z) / full_step]

    def danger_decision(self):
        """Маневр, який програма обирає сама, і оцінки варіантів."""
        decision = self.flight.decide(self.uav)
        return {
            "choice": texts.MANEUVERS[decision.option.maneuver],
            "scores": {texts.MANEUVERS[m]: round(float(score), 3) for m, score in decision.scores.items()},
            "altitude": self.uav.target_altitude,
        }

    # --- політ ---
    def start(self):
        problem = self.flight.prepare_start()
        assert problem is None, problem

    def stop(self):
        self.flight.reset()

    def step(self, operator="Підйом"):
        """Один крок. Повертає рішення, які під час нього ухвалили. Якщо operator — None, оператор мовчить."""

        def answer(_, options):
            return next(o for o in options if texts.MANEUVERS[o.maneuver] == operator) if operator else None

        steps = self.flight.step(answer)
        decisions = []
        for step in steps:
            if step.by_operator:
                decisions.append(f"оператор: {operator}")
            if step.by_program:
                decisions.append(f"програма: {texts.MANEUVERS[step.by_program.option.maneuver]}")
        return decisions

    def distance(self, other=None):
        """Найменша відстань від БПЛА до інших об'єктів."""
        others = [other] if other else self.others
        return min(float(o.surface_distance(np.array(self.uav.position) - np.array(o.position))) for o in others)

    def fly_to_alarm(self):
        """Летить до миті, коли оператор уперше бачить вибір маневру."""
        self.start()
        while self.risk() < config.WARNING_RISK:
            self.step()

    def fly(self, operator="Підйом", max_steps=3000):
        """Летить, доки апарати не розійдуться. Оператор щоразу обирає той самий маневр, а якщо None — мовчить."""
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
        return [(d.name, d.polygons[0]) for d in self.flight.kyiv_map.districts]

    def set_min_altitude(self, name, value):
        self.flight.kyiv_map.set_min_altitude(name, value)

    def min_altitude_at(self, x, z):
        return self.flight.kyiv_map.min_altitude_at(x, z)

    def contains(self, polygon, x, z):
        return point_in_polygon(x, z, polygon)

    def metres_per_unit(self):
        """Скільки метрів землі в одній одиниці карти (з півдня на північ)."""
        city = self.flight.kyiv_map
        (_, south), (_, north) = (city.to_scene(city.west, lat) for lat in (city.south, city.north))
        return (city.north - city.south) * 111_320 / (north - south)

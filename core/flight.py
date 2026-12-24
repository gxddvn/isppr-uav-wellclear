"""Політ: об'єкти на сцені, їхній рух і рішення на кожному кроці. Про вікна й малювання нічого не знає."""

import logging
import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import StrEnum

from core import config
from core.kyiv_map import KyivMap
from core.maneuvers import Decision, Option, danger_decision, warning_options
from core.objects import CLASSES, UAV, Cylinder, ObjectClasses, Obstacle, SceneObject, Sphere, turn_of
from core.risk_model import Network, Threat, find_threats, total_risk

logger = logging.getLogger(__name__)

AskOperator = Callable[[list[Option]], Option | None]  # None — оператор нічого не обрав


class Reason(StrEnum):
    """Чому політ не можна почати."""

    NO_NETWORK = "no_network"
    NO_UAV = "no_uav"
    NOT_SET_UP = "not_set_up"
    TOO_LOW = "too_low"


@dataclass
class StartProblem:
    reason: Reason
    name: str = ""
    altitude: float = 0.0  # найменша дозволена висота, метри


@dataclass
class Step:
    """Що сталося за один крок. Рішення є, лише якщо його ухвалили саме на цьому кроці."""

    threats: list[Threat]  # найнебезпечніша перша
    by_operator: Option | None = None
    by_program: Decision | None = None

    @property
    def risk(self) -> float:
        return total_risk(self.threats)


class Flight:
    def __init__(self, kyiv_map: KyivMap, network: Network | None, classes: ObjectClasses = CLASSES) -> None:
        self.kyiv_map = kyiv_map
        self.network = network
        self.classes = classes  # app підставляє класи, які вміють себе малювати
        self.objects: list[SceneObject] = []
        self.speed_factor = 1.0  # множник швидкості симуляції
        self.start_states: dict[str, tuple[list[float], list[float]]] = {}  # ім'я → позиція й поворот

    # --- об'єкти ---
    @property
    def uav(self) -> UAV | None:
        return next((o for o in self.objects if isinstance(o, UAV)), None)

    @property
    def others(self) -> list[SceneObject]:
        """Апарати, з якими можна зіткнутися."""
        return [o for o in self.objects if isinstance(o, Obstacle)]

    def add(self, kind: str) -> SceneObject:
        cls = self.classes[kind]
        obj = cls(self._unique_name(cls.base_name))
        self.objects.append(obj)
        return obj

    def _unique_name(self, base_name: str) -> str:
        """Перше вільне ім'я: «UAV #1», «UAV #2»…"""
        taken = {o.name for o in self.objects}
        number = 1
        while f"{base_name} #{number}" in taken:
            number += 1
        return f"{base_name} #{number}"

    def save(self) -> list[dict]:
        """Об'єкти у вигляді, в якому їх записано в шаблоні."""
        return [
            {
                "id": o.name,
                "type": o.kind,
                "position": list(o.position),
                "rotation": [0, o.course, 0],
                "altitude": o.altitude,
                "speed": o.speed,
            }
            for o in self.objects
        ]

    def load(self, objects: Iterable[dict]) -> None:
        """Замінює всі об'єкти на записані в шаблоні."""
        self.objects.clear()
        for data in objects:
            kind, name, position, rotation = data["type"], data["id"], data["position"], data["rotation"]
            if kind not in (UAV.kind, Obstacle.kind):
                logger.warning("Шаблон: пропущено %s, тип %s невідомий", name, kind)
                continue
            obj = self.classes[kind](name, position, rotation)
            obj.altitude = data.get("altitude", position[1])
            obj.speed = data.get("speed", 0.0)
            # у старих файлах курс складався з повороту 3D-моделі й окремого напряму руху
            obj.rotation[1] += turn_of(data.get("move_vector", (0, 0, 1)))
            self.objects.append(obj)
        self.start_states.clear()
        self.remember_start(self.objects)
        self.apply_altitudes()
        logger.info("Шаблон завантажено, об'єктів: %d", len(self.objects))

    # --- старт і стоп ---
    def remember_start(self, objects: Iterable[SceneObject]) -> None:
        """Запам'ятовує, куди повернути об'єкти кнопкою «Стоп»."""
        for obj in objects:
            self.start_states[obj.name] = (obj.position.copy(), obj.rotation.copy())

    def reset(self) -> None:
        for obj in self.objects:
            if obj.name in self.start_states:
                position, rotation = self.start_states[obj.name]
                obj.position, obj.rotation = position.copy(), rotation.copy()

    def apply_altitudes(self) -> None:
        """Ставить об'єкти на задану висоту: далі їм нікуди підійматися чи спускатися."""
        for obj in self.objects:
            obj.position[1] = obj.altitude
            obj.target_altitude = obj.altitude

    def prepare_start(self) -> StartProblem | None:
        """Готує об'єкти до польоту. Повертає причину, якщо летіти не можна."""
        if self.network is None:
            return StartProblem(Reason.NO_NETWORK)
        if self.uav is None:
            return StartProblem(Reason.NO_UAV)
        for obj in self.objects:
            if not isinstance(obj, (Cylinder, Sphere)) and (obj.speed <= 0 or obj.altitude <= 0):
                return StartProblem(Reason.NOT_SET_UP, obj.name)
        self.apply_altitudes()
        for obj in self.objects:
            if isinstance(obj, UAV) and obj.altitude < self.min_altitude_for(obj):
                return StartProblem(Reason.TOO_LOW, obj.name, self.min_altitude_for(obj))
        return None

    # --- ризик ---
    def min_altitude_for(self, obj: SceneObject) -> float:
        """Мінімальна висота району під об'єктом разом із запасом."""
        return self.kyiv_map.min_altitude_at(obj.position[0], obj.position[2]) + config.MIN_ALTITUDE_MARGIN

    def threats_to(self, uav: UAV) -> list[Threat]:
        if self.network is None:
            raise RuntimeError("ризик не порахувати без нейромережі")
        return find_threats(uav, self.others, self.network)

    def risk_of(self, uav: UAV) -> float:
        return total_risk(self.threats_to(uav))

    def warning_options(self, uav: UAV) -> list[Option]:
        return warning_options(uav, self.risk_of)

    def decide_in_danger(self, uav: UAV) -> Decision:
        """Програма обирає маневр і одразу починає його."""
        decision = danger_decision(uav, self.others, self.risk_of, self.min_altitude_for(uav))
        uav.target_altitude = decision.option.altitude
        uav.move_vector = decision.option.move_vector
        uav.maneuver_hold_ticks = int(config.MANEUVER_HOLD_S / config.STEP_S)
        return decision

    # --- крок ---
    def step(self, ask_operator: AskOperator) -> Step | None:
        """Один крок симуляції. None — на сцені немає БПЛА, ніхто нікуди не рухається."""
        uav = self.uav
        if uav is None:
            return None
        step = Step(self.threats_to(uav))
        logger.info("Ризик %.3f: %s", step.risk, ", ".join(f"{t.other.name} {t.risk:.3f}" for t in step.threats))

        if uav.maneuver_in_progress:
            self._move(self.objects)
            risk = self.risk_of(uav)
            if risk < config.WARNING_RISK or risk >= config.DANGER_RISK:
                uav.maneuver_in_progress = False
            return step

        if step.risk < config.WARNING_RISK:
            self._move(self.objects)
            return step

        if step.risk < config.DANGER_RISK:
            step.by_operator = ask_operator(self.warning_options(uav))
            if step.by_operator:
                uav.target_altitude = step.by_operator.altitude
                uav.move_vector = step.by_operator.move_vector
                uav.maneuver_in_progress = True
        elif uav.maneuver_hold_ticks > 0:
            uav.maneuver_hold_ticks -= 1
        else:
            step.by_program = self.decide_in_danger(uav)

        self._move(o for o in self.objects if isinstance(o, (UAV, Obstacle)))
        return step

    def _move(self, objects: Iterable[SceneObject]) -> None:
        for obj in objects:
            self._move_one(obj)

    def _move_one(self, obj: SceneObject) -> None:
        """Зсуває об'єкт за напрямом і наближає його висоту до target_altitude."""
        yaw = math.radians(-obj.rotation[1])
        side, _, forward = obj.move_vector
        distance = (obj.speed / config.KMH_PER_MS) * config.STEP_S * self.speed_factor
        obj.position[0] += (math.cos(yaw) * side - math.sin(yaw) * forward) * distance
        obj.position[2] += (math.sin(yaw) * side + math.cos(yaw) * forward) * distance

        if obj.target_altitude is None:
            obj.target_altitude = obj.altitude
        floor = self.min_altitude_for(obj)
        climb = max(obj.target_altitude, floor) - obj.altitude
        if abs(climb) > 1e-6:
            obj.altitude += math.copysign(min(abs(climb), config.CLIMB_PER_STEP), climb)
        obj.position[1] = max(obj.altitude, floor)

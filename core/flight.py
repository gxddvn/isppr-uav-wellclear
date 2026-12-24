"""Політ: об'єкти на сцені, їхній рух і рішення на кожному кроці. Про вікна й малювання нічого не знає."""

import copy
import logging
import math
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

import numpy as np

from core import config, motion
from core.kyiv_map import KyivMap, to_number
from core.maneuvers import Decision, Option, danger_decision, start_maneuver, warning_options
from core.objects import CLASSES, UAV, Mode, ObjectClasses, SceneObject
from core.risk_model import Network, Threat, ask_network, find_threats, risk_at, total_risk, with_network

logger = logging.getLogger(__name__)

AskOperator = Callable[[UAV, list[Option]], Option | None]  # None — оператор нічого не обрав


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
class UavStep:
    """Що сталося з одним БПЛА за один крок. Рішення є, лише якщо його ухвалили саме на цьому кроці."""

    uav: UAV
    threats: list[Threat]  # найнебезпечніша перша
    by_operator: Option | None = None
    cancelled: bool = False  # оператор закрив вікно вибору
    by_program: Decision | None = None

    @property
    def risk(self) -> float:
        return total_risk(self.threats)


def describe_threats(threats: list[Threat]) -> str:
    """Рядок для логу: найнебезпечніші, а решта числом."""
    shown = [str(threat) for threat in threats[: config.THREATS_IN_LOG]]
    if len(threats) > len(shown):
        shown.append(f"і ще {len(threats) - len(shown)}")
    return "; ".join(shown) or "нікого поруч"


class Flight:
    def __init__(self, kyiv_map: KyivMap, network: Network | None, classes: ObjectClasses = CLASSES) -> None:
        self.kyiv_map = kyiv_map
        self.network = network
        self.classes = classes  # app підставляє класи, які вміють себе малювати
        self.objects: list[SceneObject] = []
        self.speed_factor = 1.0  # у скільки разів швидше програвати політ; на сам політ не впливає
        self._start: list[tuple[SceneObject, dict[str, Any]]] | None = None  # сцена на мить «Старту»
        self._forecasts: dict[tuple, np.ndarray] = {}  # пораховані прогнози: за крок той самий потрібен багато разів

    # --- об'єкти ---
    @property
    def uavs(self) -> list[UAV]:
        return [o for o in self.objects if isinstance(o, UAV)]

    @property
    def uav(self) -> UAV | None:
        return next(iter(self.uavs), None)

    def others(self, uav: UAV) -> list[SceneObject]:
        """Усе, з чим цей БПЛА може зіткнутися: літаки, інші БПЛА, вежі й сфери."""
        # за ім'ям, а не за самим об'єктом: маневри приміряють на копії БПЛА
        return [o for o in self.objects if o.name != uav.name]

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
        """Об'єкти у вигляді, в якому їх записано у файлі. Посеред польоту — такі, якими вони були на «Старті»."""
        scene = self._start or [(obj, obj.snapshot()) for obj in self.objects]
        return [
            {
                "id": obj.name,
                "type": obj.kind,
                "position": list(state["position"]),
                "rotation": [0, state["rotation"][1] + state["turn"], 0],
                "altitude": state["altitude"],
                "speed": state["speed"],
                **{size: getattr(obj, size) for size in obj.sizes},
            }
            for obj, state in scene
        ]

    def load(
        self,
        objects: Iterable[dict],
        min_altitudes: Mapping[str, float] | None = None,
        speed_factor: float | None = None,
    ) -> None:
        """
        Замінює сцену на записану у файлі; чого у файлі немає, те лишається, як було. Політ на цьому закінчено.
        Якщо файл зламано, кидає помилку й нічого не міняє: спершу читає все, а вже потім замінює.
        """
        loaded = [self._read_object(data) for data in objects]
        if len({obj.name for obj in loaded}) < len(loaded):
            raise ValueError("два об'єкти з однаковим іменем")
        speed_factor = self.speed_factor if speed_factor is None else to_number(speed_factor)
        if speed_factor <= 0:
            raise ValueError(f"швидкість {speed_factor}")
        if min_altitudes and self.kyiv_map.districts:  # районів немає, якщо не прочитано карту
            self.kyiv_map.set_min_altitudes(min_altitudes)

        self._start = None
        self.speed_factor = speed_factor
        self.objects[:] = loaded
        self.apply_altitudes()
        logger.info("Сцену відкрито, об'єктів: %d", len(self.objects))

    def _read_object(self, data: dict) -> SceneObject:
        kind, name, position, rotation = data["type"], data["id"], data["position"], data["rotation"]
        if kind not in self.classes:
            raise ValueError(f"тип {kind} невідомий")
        x, y, z = map(to_number, position)
        tilt, course, roll = map(to_number, rotation)
        # у старих файлах курс складався з повороту 3D-моделі й окремого напряму руху (збоку, вгору, вперед)
        side, _, forward = data.get("move_vector", (0, 0, 1))
        obj = self.classes[kind](str(name), (x, y, z), (tilt, course + math.degrees(math.atan2(side, forward)), roll))
        obj.altitude = to_number(data.get("altitude", y))
        obj.speed = to_number(data.get("speed", 0.0))
        for name in obj.sizes:
            size = to_number(data.get(name, getattr(obj, name)))
            if size <= 0:
                raise ValueError(f"{name}: {size}")
            setattr(obj, name, size)
        return obj

    # --- старт і стоп ---
    @property
    def in_progress(self) -> bool:
        """Політ триває від «Старту» до «Стопу», на паузі теж."""
        return self._start is not None

    def reset(self) -> None:
        """Закінчує політ і повертає сцену такою, якою вона була на «Старті»."""
        if self._start is None:
            return
        self.objects[:] = [obj for obj, _ in self._start]
        for obj, snapshot in self._start:
            obj.restore(snapshot)
        self._start = None

    def apply_altitudes(self) -> None:
        """Ставить об'єкти на задану висоту: далі їм нікуди підійматися чи спускатися."""
        for obj in self.objects:
            obj.position[1] = obj.altitude
            obj.target_altitude = obj.altitude

    def prepare_start(self) -> StartProblem | None:
        """
        Починає політ і запам'ятовує сцену, щоб «Стоп» її повернув. Повертає причину, якщо летіти не можна.
        Політ, який уже почато, триває далі з того самого місця.
        """
        if self.in_progress:
            return None
        if self.network is None:
            return StartProblem(Reason.NO_NETWORK)
        if self.uav is None:
            return StartProblem(Reason.NO_UAV)
        for obj in self.objects:
            if obj.moves and (obj.speed <= 0 or obj.altitude <= 0):
                return StartProblem(Reason.NOT_SET_UP, obj.name)
        for uav in self.uavs:
            if uav.altitude < self.min_altitude_for(uav):
                return StartProblem(Reason.TOO_LOW, uav.name, self.min_altitude_for(uav))
        self._start = [(obj, obj.snapshot()) for obj in self.objects]
        self.apply_altitudes()
        for uav in self.uavs:
            uav.route_start = list(uav.position)
        return None

    # --- ризик ---
    def min_altitude_for(self, obj: SceneObject) -> float:
        """Мінімальна висота району під об'єктом разом із запасом."""
        return self.kyiv_map.min_altitude_at(obj.position[0], obj.position[2]) + config.MIN_ALTITUDE_MARGIN

    def _floor_for(self, obj: SceneObject) -> float:
        """Нижче об'єкт не опуститься. Висоти районів — правило для БПЛА, чужі апарати про них не знають."""
        return self.min_altitude_for(obj) if isinstance(obj, UAV) else 0.0

    def forecast(self, obj: SceneObject, ahead_s: float = config.FORECAST_S) -> np.ndarray:
        """Шлях об'єкта на стільки секунд уперед, якщо ніхто не змінить того, що робить зараз."""
        floor = self._floor_for(obj)
        key = (ahead_s, floor, *motion.path_key(obj))
        if key not in self._forecasts:
            seconds = np.arange(round(ahead_s / config.STEP_S) + 1) * config.STEP_S
            self._forecasts[key] = motion.path(obj, seconds, floor)
        return self._forecasts[key]

    def threats_to(self, uav: UAV) -> list[Threat]:
        if self.network is None:
            raise RuntimeError("ризик не порахувати без нейромережі")
        return find_threats(uav, self.others(uav), self.network, self.forecast)

    def risk_of(self, uav: UAV) -> float:
        return total_risk(self.threats_to(uav))

    def warning_options(self, uav: UAV) -> list[Option]:
        return warning_options(uav, self.others(uav), self.forecast, self.min_altitude_for(uav))

    def decide_in_danger(self, uav: UAV) -> Decision:
        """Програма обирає маневр і одразу починає його."""
        floor = self.min_altitude_for(uav)
        decision = danger_decision(uav, self.others(uav), self.forecast, floor, self.risk_of(uav))
        start_maneuver(uav, decision.option.altitude, decision.option.turn)
        uav.maneuver_hold_ticks = int(config.MANEUVER_HOLD_S / config.STEP_S)
        return decision

    # --- крок ---
    def step(self, ask_operator: AskOperator) -> list[UavStep]:
        """
        Один крок симуляції, STEP_S секунд польоту: що сталося з кожним БПЛА.
        Якщо БПЛА немає, ніхто нікуди не рухається.
        """
        steps: list[UavStep] = []
        flying_maneuver = [uav for uav in self.uavs if uav.maneuver_in_progress]
        for uav in self.uavs:
            # рахуємо по черзі: наступний БПЛА вже бачить маневр попереднього
            step = UavStep(uav, self.threats_to(uav))
            logger.info("%s, ризик %.3f: %s", uav.name, step.risk, describe_threats(step.threats))
            # скасував — симуляція вже на паузі, про інші БПЛА цього разу не питаємо
            may_ask = not any(earlier.cancelled for earlier in steps)
            self._decide(step, ask_operator if may_ask else None)
            steps.append(step)
        if steps:
            self._forecasts.clear()  # зараз усі зрушать, і старі прогнози вже не знадобляться
            for obj in self.objects:
                if obj.moves:
                    self._move(obj)
        for uav in flying_maneuver:
            if not config.WARNING_RISK <= self.risk_of(uav) < config.DANGER_RISK:
                uav.maneuver_in_progress = False
        for uav in self.uavs:
            if uav.mode == Mode.MANEUVER:
                self._head_back(uav)
        return steps

    def _decide(self, step: UavStep, ask_operator: AskOperator | None) -> None:
        """Середній ризик — маневр обирає оператор, великий — програма."""
        uav = step.uav
        dangerous = [threat for threat in step.threats if threat.risk >= config.WARNING_RISK]
        # від тих, хто вже розходиться з БПЛА, ухилятися нема потреби
        if uav.maneuver_in_progress or all(threat.leaving for threat in dangerous):
            return
        if step.risk < config.DANGER_RISK:
            if ask_operator is None:
                return
            step.by_operator = ask_operator(uav, self.warning_options(uav))
            step.cancelled = step.by_operator is None
            if step.by_operator:
                start_maneuver(uav, step.by_operator.altitude, step.by_operator.turn)
                uav.maneuver_in_progress = True
        elif uav.maneuver_hold_ticks > 0:
            uav.maneuver_hold_ticks -= 1
        else:
            step.by_program = self.decide_in_danger(uav)

    def _move(self, obj: SceneObject) -> None:
        step = np.array([config.STEP_S])
        floor = self._floor_for(obj)
        # спершу шлях, потім висота: шлях рахується від висоти, на якій об'єкт іще зараз
        place = motion.path(obj, step, floor)[0]
        obj.altitude = float(motion.altitude_after(obj, step, floor)[0])
        if isinstance(obj, UAV) and obj.mode == Mode.RETURN and motion.seconds_to_route(obj) <= config.STEP_S:
            obj.mode, obj.turn = Mode.ROUTE, 0.0
            logger.info("%s знову на маршруті", obj.name)
        obj.position[:] = place.tolist()

    # --- повернення на маршрут ---
    def _distances(self, uav: UAV, ahead_s: float) -> list[tuple[SceneObject, np.ndarray]]:
        """Відстань до кожного об'єкта на стільки секунд уперед."""
        path = self.forecast(uav, ahead_s)
        return [(o, o.surface_distance(path - self.forecast(o, ahead_s))) for o in self.others(uav)]

    def _head_back(self, uav: UAV) -> None:
        """
        Повертає БПЛА на маршрут, а якщо там іще хтось є — веде поруч із маршрутом, доки звільниться.
        До апарата, з яким розходимось, повернення не підводить ближче, ніж сам маневр або RETURN_DISTANCE.
        """
        needed = {}  # ближче до цього апарата не можна, метри
        for other, distance in self._distances(uav, config.FORECAST_S):
            now = float(distance[0])
            uav.closest[other.name] = min(now, uav.closest.get(other.name, now))
            if other.moves:
                needed[other.name] = min(uav.closest[other.name], float(distance.min()), config.RETURN_DISTANCE)

        back = copy.copy(uav)
        back.mode = Mode.RETURN
        back.target_altitude = uav.route_start[1]
        back.turn = -math.copysign(config.RETURN_TURN, motion.offset_from_route(uav))
        alongside = copy.copy(uav)
        alongside.turn = 0.0
        if self._is_clear(back, motion.seconds_to_route(back) + config.RETURN_CLEAR_S, needed):
            plan = back
            logger.info("%s повертається на маршрут", uav.name)
        elif uav.turn and self._is_clear(alongside, config.FORECAST_S, needed):
            plan = alongside
            logger.info("%s летить поруч із маршрутом", uav.name)
        else:
            return
        uav.mode, uav.turn, uav.target_altitude = plan.mode, plan.turn, plan.target_altitude
        uav.maneuver_in_progress = False
        uav.maneuver_hold_ticks = 0

    def _is_clear(self, uav: UAV, ahead_s: float, needed: dict[str, float]) -> bool:
        """Чи ні до кого так не підійдемо ближче за needed і чи не буде по дорозі тривоги."""
        distances = self._distances(uav, ahead_s)
        opinions = self._worst_opinions(uav, distances)
        for other, distance in distances:
            closest = float(distance.min())
            if closest <= uav.safe_zones["yellow"] or closest < needed.get(other.name, 0.0) - config.SAME_DISTANCE:
                return False
            # мережа буває обережнішою за зони: тоді тривога почалась би й далі за жовту, і оператора питали б знову
            risk = with_network(float(risk_at(distance.min(), uav.safe_zones)), opinions.get(other.name, 0.0))
            if risk >= config.WARNING_RISK:
                return False
        return True

    def _worst_opinions(self, uav: UAV, distances: list[tuple[SceneObject, np.ndarray]]) -> dict[str, float]:
        """Що мережа думає про кожен апарат. Вона зважає на курс, тож питаємо і про поворот, і про курс маршруту."""
        assert self.network is not None  # без неї політ не почати
        straight = copy.copy(uav)
        straight.turn = 0.0
        others, now = [other for other, _ in distances], [float(distance[0]) for _, distance in distances]
        turning, on_course = (ask_network(tried, others, now, self.network) for tried in (uav, straight))
        return {name: max(opinion, on_course[name]) for name, opinion in turning.items()}

"""Політ: об'єкти на сцені, їхній рух і рішення на кожному кроці. Про вікна й малювання нічого не знає."""

import copy
import itertools
import logging
import math
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

import numpy as np

from core import config, motion
from core.kyiv_map import District, KyivMap, to_number
from core.maneuvers import Decision, Lookahead, Option, danger_decision, start_maneuver, warning_options
from core.objects import CLASSES, UAV, Mode, ObjectClasses, SceneObject
from core.risk_model import (
    Level,
    Network,
    Threat,
    ask_network,
    find_threats,
    level_of,
    risk_at,
    total_risk,
    with_network,
)

logger = logging.getLogger(__name__)

AskOperator = Callable[[UAV, list[Option]], Option | None]  # None — оператор ще не відповів


class Control(StrEnum):
    """Хто маневрує, коли є загроза. Так режим записано й у файлі."""

    ADVISE = "advise"  # програма лише радить, маневр завжди обирає оператор
    ACT = "act"  # спершу радить, а якщо оператор не відповів за ANSWER_S, маневрує програма


@dataclass
class Advice:
    """Порада, на яку оператор ще не відповів."""

    uav: UAV
    options: list[Option]  # найбезпечніший маневр перший
    risk: float = 0.0
    act_in_s: float | None = None  # через скільки секунд польоту програма маневруватиме сама; None — не буде
    age: int = 0  # скільки кроків тому пораховано варіанти


class Reason(StrEnum):
    """Чому політ не можна почати."""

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
    by_program: Decision | None = None

    @property
    def risk(self) -> float:
        return total_risk(self.threats)

    @property
    def level(self) -> Level:
        return level_of(self.risk)


def needs_maneuver(threats: list[Threat]) -> bool:
    """Чи є тривога. Від тих, хто вже розходиться з БПЛА, ухилятися нема потреби."""
    return any(threat.risk >= config.WARNING_RISK and not threat.leaving for threat in threats)


def describe_threats(threats: list[Threat]) -> str:
    """Рядок для логу: найнебезпечніші, а решта числом."""
    shown = [str(threat) for threat in threats[: config.THREATS_IN_LOG]]
    if len(threats) > len(shown):
        shown.append(f"і ще {len(threats) - len(shown)}")
    return "; ".join(shown) or "нікого поруч"


class Flight:
    def __init__(self, kyiv_map: KyivMap, network: Network | None, classes: ObjectClasses = CLASSES) -> None:
        self.kyiv_map = kyiv_map
        self.network = network  # None — ризик рахує лише формула
        self.classes = classes  # app підставляє класи, які вміють себе малювати
        self.objects: list[SceneObject] = []
        self.speed_factor = 1.0  # у скільки разів швидше програвати політ; на сам політ не впливає
        self.control = Control.ADVISE
        self.advice: dict[str, Advice] = {}  # ім'я БПЛА → порада, яка чекає на відповідь
        self._start: list[tuple[SceneObject, dict[str, Any]]] | None = None  # сцена на мить «Старту»
        self._forecasts: dict[tuple, np.ndarray] = {}  # пораховані прогнози: за крок той самий потрібен багато разів
        self._heights: dict[tuple, motion.Heights] = {}  # і дозволені висоти по дорозі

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
        control: str = Control.ADVISE,
    ) -> None:
        """
        Замінює сцену на записану у файлі. Висоти районів і швидкість, яких у файлі немає, лишаються, як були.
        А сама програма маневрує, лише якщо так сказано у файлі. Політ на цьому закінчено.
        Якщо файл зламано, кидає помилку й нічого не міняє: спершу читає все, а вже потім замінює.
        """
        loaded = [self._read_object(data) for data in objects]
        if len({obj.name for obj in loaded}) < len(loaded):
            raise ValueError("два об'єкти з однаковим іменем")
        speed_factor = self.speed_factor if speed_factor is None else to_number(speed_factor)
        if speed_factor <= 0:
            raise ValueError(f"швидкість {speed_factor}")
        control = Control(control)
        if min_altitudes and self.kyiv_map.districts:  # районів немає, якщо не прочитано карту
            self.kyiv_map.set_min_altitudes(min_altitudes)

        self._start = None
        self.advice.clear()
        self.speed_factor = speed_factor
        self.control = control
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
        self.advice.clear()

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

    def _heights_ahead(self, obj: SceneObject, ahead_s: float) -> motion.Heights:
        """
        Найменші дозволені висоти на шляху. Висоти районів — правило для БПЛА, чужі апарати про них не знають.
        Дивимось далі за ahead_s: до району, який почнеться пізніше, підійматися треба вже зараз.
        """
        if not isinstance(obj, UAV):
            return motion.NO_LIMIT
        lowest = obj.altitude if obj.target_altitude is None else min(obj.altitude, obj.target_altitude)
        # райони, над якими БПЛА й так летить вище, на шлях не впливають
        matter = [d for d in self.kyiv_map.districts if d.min_altitude + config.MIN_ALTITUDE_MARGIN > lowest]
        if not matter:
            return motion.NO_LIMIT
        highest = max(district.min_altitude for district in matter) + config.MIN_ALTITUDE_MARGIN
        ahead_s += (highest - lowest) / config.CLIMB_SPEED + config.CLIMB_EARLY_S
        key = (ahead_s, tuple((district.name, district.min_altitude) for district in matter), *motion.path_key(obj))
        if key not in self._heights:
            self._heights[key] = self._find_heights(obj, matter, ahead_s)
        return self._heights[key]

    def _find_heights(self, uav: UAV, districts: list[District], ahead_s: float) -> motion.Heights:
        """Шлях складається з прямих відрізків. Дозволена висота міняється там, де вони перетинають межі районів."""
        corners = [0.0, ahead_s]
        if uav.mode == Mode.RETURN and motion.seconds_to_route(uav) < ahead_s:
            corners.insert(1, motion.seconds_to_route(uav))
        borders = {0.0, ahead_s}
        for start, finish in itertools.pairwise(corners):
            a, b = self._places(uav, [start, finish])
            for district in districts:
                borders.update(start + share * (finish - start) for share in district.border_crossings(a, b))
        seconds = sorted(borders)
        middles = self._places(uav, [(a + b) / 2 for a, b in itertools.pairwise(seconds)])
        heights = [(0.0, self.min_altitude_for(uav))]
        for since, (x, z) in zip(seconds[:-1], middles, strict=True):
            height = self.kyiv_map.min_altitude_at(x, z) + config.MIN_ALTITUDE_MARGIN
            if height != heights[-1][1]:
                heights.append((since, height))
        return tuple(heights)

    @staticmethod
    def _places(uav: UAV, seconds: list[float]) -> list[tuple[float, float]]:
        """Де на карті БПЛА буде на цих секундах: (x, z)."""
        x, _, z = motion.path(uav, np.array(seconds)).T
        return list(zip(x.tolist(), z.tolist(), strict=True))

    def _floor_for(self, uav: UAV) -> float:
        """Нижче БПЛА зараз не опуститься."""
        return max(self.min_altitude_for(uav), motion.floor_at(uav.altitude, 0.0, self._heights_ahead(uav, 0.0)))

    def forecast(self, obj: SceneObject, ahead_s: float = config.FORECAST_S) -> np.ndarray:
        """Шлях об'єкта на стільки секунд уперед, якщо ніхто не змінить того, що робить зараз."""
        heights = self._heights_ahead(obj, ahead_s)
        key = (ahead_s, heights, *motion.path_key(obj))
        if key not in self._forecasts:
            seconds = np.arange(round(ahead_s / config.STEP_S) + 1) * config.STEP_S
            self._forecasts[key] = motion.path(obj, seconds, heights)
        return self._forecasts[key]

    def threats_to(self, uav: UAV) -> list[Threat]:
        return find_threats(uav, self.others(uav), self.network, self.forecast)

    def risk_of(self, uav: UAV) -> float:
        return total_risk(self.threats_to(uav))

    def warning_options(self, uav: UAV) -> list[Option]:
        return warning_options(self._lookahead(uav))

    def _lookahead(self, uav: UAV) -> Lookahead:
        return Lookahead(uav, self.others(uav), self.forecast, self._floor_for(uav), self._goes_too_low)

    def _goes_too_low(self, uav: UAV) -> bool:
        """Чи опиниться БПЛА за час прогнозу нижче дозволеного: до вищого району буває ближче, ніж треба на підйом."""
        path = self.forecast(uav)
        since, allowed = np.array(self._heights_ahead(uav, config.FORECAST_S)).T
        seconds = np.arange(len(path)) * config.STEP_S
        here = np.searchsorted(since, seconds, side="right") - 1
        return bool((path[:, 1] < allowed[here] - config.SAME_DISTANCE).any())

    def decide(self, uav: UAV) -> Decision:
        """Програма обирає маневр і одразу починає його."""
        risk = self.risk_of(uav)
        decision = danger_decision(self._lookahead(uav), risk)
        self._maneuver(uav, decision.option, risk)
        return decision

    def _maneuver(self, uav: UAV, option: Option, risk: float) -> None:
        start_maneuver(uav, option.altitude, option.turn)
        uav.maneuver_in_progress = True
        uav.maneuver_hold_ticks = round(config.MANEUVER_HOLD_S / config.STEP_S) if risk >= config.DANGER_RISK else 0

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
            self._decide(step, ask_operator)
            steps.append(step)
        if steps:
            self._forecasts.clear()  # зараз усі зрушать, і старі прогнози вже не знадобляться
            self._heights.clear()
            for obj in self.objects:
                if obj.moves:
                    self._move(obj)
        for uav in flying_maneuver:
            self._check_maneuver(uav)
        for uav in self.uavs:
            if uav.mode == Mode.MANEUVER:
                self._head_back(uav)
        return steps

    def _decide(self, step: UavStep, ask_operator: AskOperator) -> None:
        """Є тривога — радимо маневр. Політ не чекає: доки оператор не відповів, БПЛА летить, як летів."""
        uav = step.uav
        if not needs_maneuver(step.threats):
            uav.unanswered_ticks = 0
        if uav.maneuver_in_progress or not needs_maneuver(step.threats):
            self.advice.pop(uav.name, None)
            return

        advice = self._advise(uav, step.risk)
        chosen = ask_operator(uav, advice.options)
        if chosen:
            # числа поради могли застаріти на пів секунди, а після вибору вони лишаються на екрані: рахуємо їх ще раз
            step.by_operator = self._lookahead(uav).option(chosen.maneuver, chosen.altitude, chosen.turn)
            self._maneuver(uav, step.by_operator, step.risk)
            uav.unanswered_ticks = 0
        elif advice.act_in_s == 0:
            # лічильник не скидаємо: якщо маневр не допоміг, удруге на того самого оператора не чекаємо
            step.by_program = self.decide(uav)
        else:
            uav.unanswered_ticks += 1
            return
        del self.advice[uav.name]

    def _advise(self, uav: UAV, risk: float) -> Advice:
        """Порада для БПЛА. Варіанти перераховуємо не щокроку: інакше чисел на екрані не прочитати."""
        advice = self.advice.get(uav.name)
        if advice is None or advice.age >= round(config.ADVICE_REFRESH_S / config.STEP_S):
            advice = self.advice[uav.name] = Advice(uav, self.warning_options(uav))
        advice.age += 1
        advice.risk = risk
        advice.act_in_s = self._act_in_s(uav, risk)
        return advice

    def _act_in_s(self, uav: UAV, risk: float) -> float | None:
        """Через скільки секунд програма маневруватиме сама. None — ніколи, вона лише радить."""
        if self.control != Control.ACT:
            return None
        # мовчання рахуємо від початку тривоги: якщо зона почервоніла пізніше, пораду оператор уже бачив
        wait_s = config.ANSWER_IN_DANGER_S if risk >= config.DANGER_RISK else config.ANSWER_S
        return max(0, round(wait_s / config.STEP_S) - uav.unanswered_ticks) * config.STEP_S

    def set_control(self, control: Control) -> None:
        """Хто маневрує. Змінити можна й посеред тривоги: тоді програма чекає на оператора від цієї миті."""
        self.control = control
        for uav in self.uavs:
            uav.unanswered_ticks = 0
        for advice in self.advice.values():
            advice.act_in_s = self._act_in_s(advice.uav, advice.risk)

    def _check_maneuver(self, uav: UAV) -> None:
        """Чи потрібна нова порада: загроза минула або, навпаки, маневр не допоміг."""
        risk = self.risk_of(uav)
        if risk < config.WARNING_RISK:
            uav.maneuver_in_progress = False
        elif risk >= config.DANGER_RISK:
            if uav.maneuver_hold_ticks > 0:
                uav.maneuver_hold_ticks -= 1
            else:
                uav.maneuver_in_progress = False

    def _move(self, obj: SceneObject) -> None:
        step = np.array([config.STEP_S])
        # спершу шлях, потім висота: шлях рахується від висоти, на якій об'єкт іще зараз
        place = motion.path(obj, step, self._heights_ahead(obj, 0.0))[0]
        obj.altitude = float(place[1])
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
        opinions = self._worst_opinions(uav)
        for other, distance in distances:
            closest = float(distance.min())
            if closest <= uav.safe_zones["yellow"] or closest < needed.get(other.name, 0.0) - config.SAME_DISTANCE:
                return False
            # мережа буває обережнішою за зони: тоді тривога почалась би й далі за жовту, і оператора питали б знову
            risk = with_network(float(risk_at(distance.min(), uav.safe_zones)), opinions.get(other.name, 0.0))
            if risk >= config.WARNING_RISK:
                return False
        return True

    def _worst_opinions(self, uav: UAV) -> dict[str, float]:
        """Що мережа думає про кожен апарат. Вона зважає на курс, тож питаємо і про поворот, і про курс маршруту."""
        if self.network is None:
            return {}
        straight = copy.copy(uav)
        straight.turn = 0.0
        turning, on_course = (ask_network(tried, self.others(uav), self.network) for tried in (uav, straight))
        return {name: max(turning.get(name, 0.0), on_course.get(name, 0.0)) for name in turning | on_course}

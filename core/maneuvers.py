"""
Вибір маневру: варіанти для оператора й рішення програми, коли вона маневрує сама.

Кожен маневр оцінюємо прогнозом: БПЛА летить ним, решта апаратів теж рухається, і дивимось, як близько
вони зійдуться. Ризик маневру — це ризик найменшої відстані.
"""

import copy
import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum

import numpy as np

from core import config
from core.objects import UAV, Mode, SceneObject
from core.risk_model import Forecast, choose_safest, risk_at

logger = logging.getLogger(__name__)


class Maneuver(StrEnum):
    CLIMB = "climb"
    DESCEND = "descend"
    LEFT = "left"
    RIGHT = "right"


@dataclass
class Option:
    maneuver: Maneuver
    altitude: float
    turn: float  # поворот від планового курсу, градуси; плюс — ліворуч
    risk: float  # якщо виконати маневр, а інші летітимуть як зараз
    closest: float  # на скільки метрів тоді підійде найближчий об'єкт


@dataclass
class Decision:
    """Що обрала програма, за яким критерієм і який найгірший ризик кожного маневру."""

    option: Option
    strategy: str
    scores: dict[Maneuver, float]


# --- припущення про те, що робитимуть інші апарати ---
def _keeps_flying(other: SceneObject) -> None:
    pass


def _turns(angle: float) -> Callable[[SceneObject], None]:
    def change(other: SceneObject) -> None:
        other.rotation = [other.rotation[0], other.rotation[1] + angle, other.rotation[2]]
        if isinstance(other, UAV) and other.mode == Mode.RETURN:
            other.mode = Mode.MANEUVER  # на маршрут уже не повертає

    return change


def _climbs(metres: float) -> Callable[[SceneObject], None]:
    def change(other: SceneObject) -> None:
        other.target_altitude = other.altitude + metres

    return change


GUESSES = (  # перше — те, яке показуємо оператору
    _keeps_flying,
    _turns(-config.GUESS_TURN),
    _turns(config.GUESS_TURN),
    _climbs(config.GUESS_CLIMB),
    _climbs(-config.GUESS_CLIMB),
)


def start_maneuver(uav: UAV, altitude: float, turn: float) -> None:
    uav.target_altitude = altitude
    uav.turn = turn
    uav.mode = Mode.MANEUVER
    uav.closest = {}


class Lookahead:
    """Інші апарати на кілька секунд уперед, для кожного припущення про їхній рух."""

    def __init__(self, uav: UAV, others: Sequence[SceneObject], forecast: Forecast, floor: float) -> None:
        self.uav = uav
        self.floor = floor  # найменша дозволена висота
        self.altitude = max(uav.altitude, floor)  # від неї рахуємо маневри
        self.others = others
        self.forecast = forecast
        self.paths = [[forecast(self._changed(other, guess)) for other in others] for guess in GUESSES]

    @staticmethod
    def _changed(other: SceneObject, guess: Callable[[SceneObject], None]) -> SceneObject:
        other = copy.copy(other)
        if other.moves:
            guess(other)
        return other

    def _distances(self, altitude: float, turn: float, guesses: slice = slice(None)) -> list[list[np.ndarray]]:
        """Відстань до кожного об'єкта під час маневру, за кожним припущенням."""
        uav = copy.copy(self.uav)
        start_maneuver(uav, altitude, turn)
        uav_path = self.forecast(uav)
        return [
            [o.surface_distance(uav_path - path) for o, path in zip(self.others, paths, strict=True)]
            for paths in self.paths[guesses]
        ]

    def risks(self, altitude: float, turn: float) -> list[float]:
        """Ризик маневру за кожним припущенням."""
        return [max(map(self._risk, distances)) for distances in self._distances(altitude, turn)]

    def _risk(self, distance: np.ndarray) -> float:
        risk = risk_at(distance, self.uav.safe_zones)
        # коли найменша відстань однакова, кращий той маневр, після якого розійдуться швидше
        score = float(risk.max() + config.TIE_BREAK * risk.mean()) / (1 + config.TIE_BREAK)
        return round(score, 6)  # різниця, менша за мільйонну, — це похибка обчислень, а не інший ризик

    def option(self, maneuver: Maneuver, altitude: float, turn: float) -> Option:
        [distances] = self._distances(altitude, turn, slice(0, 1))
        closest = min(float(distance.min()) for distance in distances)
        return Option(maneuver, altitude, turn, max(map(self._risk, distances)), closest)

    def altitude_option(self, maneuver: Maneuver, up: int) -> Option | None:
        """
        Найменша зміна висоти, після якої спокійно. Якщо такої немає — та, що дає найменший ризик.
        None — спускатися нікуди: БПЛА вже біля найменшої дозволеної висоти.
        """
        best = None
        for step in range(1, config.ALTITUDE_MAX_STEPS + 1):
            altitude = self.altitude + up * step * config.ALTITUDE_STEP
            if altitude < self.floor:
                break
            option = self.option(maneuver, altitude, turn=0.0)
            if best is None or option.risk < best.risk:
                best = option
            if option.risk < config.WARNING_RISK:
                break
        return best


def warning_options(uav: UAV, others: Sequence[SceneObject], forecast: Forecast, floor: float) -> list[Option]:
    """Варіанти для оператора, найбезпечніший перший."""
    options = _options(Lookahead(uav, others, forecast, floor))
    return sorted(options, key=lambda option: option.risk)


def danger_decision(uav: UAV, others: Sequence[SceneObject], forecast: Forecast, floor: float, risk: float) -> Decision:
    """Маневр, який програма виконує сама: найбезпечніший з огляду на все, що можуть зробити інші."""
    ahead = Lookahead(uav, others, forecast, floor)
    options = _options(ahead)
    risks = np.array([ahead.risks(option.altitude, option.turn) for option in options])
    index, strategy = choose_safest(risks, risk)
    scores = {option.maneuver: float(row.max()) for option, row in zip(options, risks, strict=True)}
    logger.debug("Найгірший ризик маневрів: %s", scores)
    return Decision(options[int(index)], strategy, scores)


def _options(ahead: Lookahead) -> list[Option]:
    options = [
        ahead.altitude_option(Maneuver.CLIMB, 1),
        ahead.altitude_option(Maneuver.DESCEND, -1),
        # з двох однаково безпечних боків беремо правий: так само розходяться пілоти назустріч один одному
        ahead.option(Maneuver.RIGHT, ahead.altitude, -config.TURN),
        ahead.option(Maneuver.LEFT, ahead.altitude, config.TURN),
    ]
    return [option for option in options if option]

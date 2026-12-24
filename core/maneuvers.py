"""Вибір маневру: варіанти для оператора в жовтій зоні й рішення програми в червоній."""

import copy
import logging
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum

import numpy as np

from core import config
from core.objects import UAV, SceneObject
from core.risk_model import choose_safest, compute_distance

logger = logging.getLogger(__name__)

RiskOf = Callable[[UAV], float]  # ризик для БПЛА в такому стані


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
    risk: float


@dataclass
class Decision:
    """Що обрала програма, за яким критерієм і як оцінила кожен маневр (менше — краще)."""

    option: Option
    strategy: str
    scores: dict[Maneuver, float]


def warning_options(uav: UAV, risk_of: RiskOf) -> list[Option]:
    """Для кожного маневру: скільки треба змінити, щоб ризик став малим, і яким він буде."""
    directions = {
        Maneuver.CLIMB: (0, 1),
        Maneuver.DESCEND: (0, -1),
        Maneuver.LEFT: (1, 0),
        Maneuver.RIGHT: (-1, 0),
    }
    options = []
    for maneuver, (side, up) in directions.items():
        changed = copy.copy(uav)
        changed.turn = side * config.TURN
        for _ in range(config.WARNING_MAX_STEPS):
            changed.altitude += up * config.WARNING_ALTITUDE_STEP
            risk = risk_of(changed)
            if risk < config.WARNING_RISK:
                break
        options.append(Option(maneuver, changed.altitude, changed.turn, round(risk, 3)))
    return options


def danger_decision(uav: UAV, others: Sequence[SceneObject], risk_of: RiskOf, floor: float) -> Decision:
    """
    Маневр, який програма виконує сама. floor — найменша дозволена висота.

    Спершу маневри, що збільшують різницю висот від усіх апаратів одразу. Якщо таких немає —
    оцінює всі, але сильно штрафує зменшення цієї різниці.
    """
    candidates = {
        Maneuver.CLIMB: (uav.altitude + config.DANGER_ALTITUDE_STEP, 0.0),
        Maneuver.DESCEND: (max(floor, uav.altitude - config.DANGER_ALTITUDE_STEP), 0.0),
        Maneuver.LEFT: (uav.altitude, config.TURN),
        Maneuver.RIGHT: (uav.altitude, -config.TURN),
    }

    def separates(altitude: float) -> bool:
        return all(abs(altitude - o.altitude) > abs(uav.altitude - o.altitude) for o in others)

    separating = {m: move for m, move in candidates.items() if separates(move[0])}
    considered = separating or candidates

    scores: dict[Maneuver, float] = {}
    risks = np.zeros((len(considered), len(others)))
    for row, (maneuver, (altitude, turn)) in enumerate(considered.items()):
        score = _danger_score(uav, others, risk_of, floor, altitude, turn, penalize_closer=not separating)
        risks[row, :] = score
        scores[maneuver] = score
        logger.debug("Оцінка маневру %s: висота %s, ризик %.3f", maneuver, altitude, score)

    risk = risk_of(uav)
    index, strategy = choose_safest(risks, risk)
    chosen = list(considered)[int(index)]
    altitude, turn = considered[chosen]
    return Decision(Option(chosen, max(floor, altitude), turn, risk), strategy, scores)


def _danger_score(
    uav: UAV,
    others: Sequence[SceneObject],
    risk_of: RiskOf,
    floor: float,
    altitude: float,
    turn: float,
    penalize_closer: bool,
) -> float:
    course = math.radians(turn)
    speed = max(uav.speed / config.KMH_PER_MS, config.MIN_FORECAST_SPEED)
    forecast_x = uav.position[0] + math.sin(course) * speed * config.LOOKAHEAD_S
    forecast_z = uav.position[2] + math.cos(course) * speed * config.LOOKAHEAD_S

    total = 0.0
    closer_total = 0.0
    for other in others:
        distance = compute_distance([forecast_x, 0, forecast_z], [other.position[0], 0, other.position[2]])
        height_over = altitude - other.altitude
        closer = max(0.0, abs(uav.altitude - other.altitude) - abs(height_over))
        closer_total += closer

        risk = risk_of(uav)
        risk += closer * config.CLOSER_PENALTY
        if height_over > config.ABOVE_BONUS_FROM:
            risk -= config.ABOVE_BONUS
        risk += 1.0 / (distance + config.DISTANCE_EPSILON)
        if altitude <= floor + config.MIN_ALTITUDE_MARGIN:
            risk += config.LOW_PENALTY
        if altitude - uav.altitude > config.STEEP_CLIMB_FROM:
            risk += config.STEEP_CLIMB_PENALTY
        total += risk

    if penalize_closer:
        total += closer_total * config.NO_SEPARATION_FACTOR
    return total

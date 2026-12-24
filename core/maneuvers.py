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
from core.risk_model import compute_distance, hybrid_decision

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
    move_vector: list[float]
    risk: float


@dataclass
class Decision:
    """Що обрала програма, за яким критерієм і як оцінила кожен маневр (менше — краще)."""

    option: Option
    strategy: str
    scores: dict[Maneuver, float]


def normalize(vector: Sequence[float]) -> list[float]:
    norm = math.sqrt(sum(c * c for c in vector))
    return [c / norm if norm > 0 else 0.0 for c in vector]


def warning_options(uav: UAV, risk_of: RiskOf) -> list[Option]:
    """Для кожного маневру: скільки треба змінити, щоб ризик став малим, і яким він буде."""
    directions = {
        Maneuver.CLIMB: (0, 1),
        Maneuver.DESCEND: (0, -1),
        Maneuver.LEFT: (-1, 0),
        Maneuver.RIGHT: (1, 0),
    }
    options = []
    for maneuver, (side, up) in directions.items():
        changed = copy.copy(uav)
        for _ in range(config.WARNING_MAX_STEPS):
            changed.altitude += up * config.WARNING_ALTITUDE_STEP
            # бічна частка йде в усі три складові, тому «вліво» й «вправо» несиметричні: UW-FIX-009
            changed.move_vector = normalize([c + side * config.WARNING_SIDE_STEP for c in (0, 0, 1)])
            risk = risk_of(changed)
            if risk < config.WARNING_RISK:
                break
        options.append(Option(maneuver, changed.altitude, changed.move_vector, round(risk, 3)))
    return options


def danger_decision(uav: UAV, others: Sequence[SceneObject], risk_of: RiskOf, floor: float) -> Decision:
    """
    Маневр, який програма виконує сама. floor — найменша дозволена висота.

    Спершу маневри, що збільшують різницю висот від усіх апаратів одразу. Якщо таких немає —
    оцінює всі, але сильно штрафує зменшення цієї різниці.
    """
    side = config.DANGER_SIDE_SHIFT
    candidates = {
        Maneuver.CLIMB: (uav.altitude + config.DANGER_ALTITUDE_STEP, normalize([0, 0, 1])),
        Maneuver.DESCEND: (max(floor, uav.altitude - config.DANGER_ALTITUDE_STEP), normalize([0, 0, 1])),
        Maneuver.LEFT: (uav.altitude, normalize([-side, 0, 1])),
        Maneuver.RIGHT: (uav.altitude, normalize([side, 0, 1])),
    }

    def separates(altitude: float) -> bool:
        return all(abs(altitude - o.altitude) > abs(uav.altitude - o.altitude) for o in others)

    separating = {m: move for m, move in candidates.items() if separates(move[0])}
    considered = separating or candidates

    scores: dict[Maneuver, float] = {}
    payoff_matrix = np.zeros((len(considered), len(others)))
    for row, (maneuver, (altitude, move_vector)) in enumerate(considered.items()):
        score = _danger_score(uav, others, risk_of, floor, altitude, move_vector, penalize_closer=not separating)
        payoff_matrix[row, :] = score
        scores[maneuver] = score
        logger.debug("Оцінка маневру %s: висота %s, ризик %.3f", maneuver, altitude, score)

    risk = risk_of(uav)
    index, strategy = hybrid_decision(payoff_matrix, risk)
    chosen = list(considered)[int(index)]
    altitude, move_vector = considered[chosen]
    return Decision(Option(chosen, max(floor, altitude), normalize(move_vector), risk), strategy, scores)


def _danger_score(
    uav: UAV,
    others: Sequence[SceneObject],
    risk_of: RiskOf,
    floor: float,
    altitude: float,
    move_vector: Sequence[float],
    penalize_closer: bool,
) -> float:
    direction = normalize(move_vector)
    speed = max(uav.speed / config.KMH_PER_MS, config.MIN_FORECAST_SPEED)
    forecast_x = uav.position[0] + direction[0] * speed * config.LOOKAHEAD_S
    forecast_z = uav.position[2] + direction[2] * speed * config.LOOKAHEAD_S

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

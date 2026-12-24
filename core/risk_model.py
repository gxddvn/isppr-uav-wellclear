import math
from collections.abc import Sequence
from typing import Protocol

import numpy as np

from core import config
from core.objects import UAV, SceneObject


def compute_distance(obj1_pos: Sequence[float], obj2_pos: Sequence[float]) -> float:
    return np.linalg.norm(np.array(obj1_pos) - np.array(obj2_pos))


class Network(Protocol):
    def predict(self, features: list[float]) -> float: ...


def compute_collaborative_risk(
    uav: UAV,
    obstacles: Sequence[SceneObject],
    ml_system: Network,
    gamma: float = config.RISK_GAMMA,
    min_altitude: float = 0.0,
) -> float:
    if not obstacles:
        return 0.0

    red_R = uav.safe_zones["red"] * uav.scale
    yellow_R = uav.safe_zones["yellow"] * uav.scale
    green_R = uav.safe_zones["green"] * uav.scale

    risks = []

    for obs in obstacles:
        dist = np.linalg.norm(np.array(uav.position) - np.array(obs.position))
        alt_diff = abs(uav.altitude - obs.altitude)
        heading_diff = abs((uav.rotation[1] - obs.rotation[1] + 180) % 360 - 180)
        speed_diff = abs(uav.speed - obs.speed)

        if dist > green_R:
            zone = None
            geo_risk = 0.0
        elif dist > yellow_R:
            zone = "green"
            zone_R = green_R
        elif dist > red_R:
            zone = "yellow"
            zone_R = yellow_R
        else:
            zone = "red"
            zone_R = red_R

        if zone is not None:
            min_risk, max_risk = config.ZONE_RISK[zone]

            factor = np.clip((zone_R - dist) / zone_R, 0.0, 1.0)
            height_factor = (1 - min(alt_diff / (config.ALTITUDE_DIFF_SAFE * uav.scale), 1.0)) ** 2
            heading_factor = 1.0 + config.HEADING_WEIGHT * (1.0 - math.cos(math.radians(heading_diff)))
            speed_factor = 1.0 + min(speed_diff / config.SPEED_DIFF_MAX, 1.0) * config.SPEED_WEIGHT
            base = factor * height_factor * heading_factor * speed_factor

            if zone == "red":
                base *= config.RED_ZONE_BOOST

            geo_risk = min_risk + base * (max_risk - min_risk)
            geo_risk = np.clip(geo_risk, min_risk, max_risk)

        features = [
            uav.speed,
            obs.speed,
            uav.rotation[1],
            obs.rotation[1],
            dist,
            uav.altitude,
            obs.altitude,
            alt_diff,
            heading_diff,
            speed_diff,
        ]

        ml_risk = float(ml_system.predict(features))
        risk = config.FORMULA_WEIGHT * geo_risk + config.NETWORK_WEIGHT * ml_risk
        if zone == "red" and risk < config.DANGER_RISK:
            risk = config.DANGER_RISK
        risks.append(np.clip(risk, 0.0, 1.0))

    avg_risk = (sum(r**gamma for r in risks) / len(risks)) ** (1.0 / gamma)
    return np.clip(avg_risk, 0.0, 1.0)


def wald(payoff_matrix: np.ndarray) -> np.intp:
    min_values = np.min(payoff_matrix, axis=1)
    return np.argmax(min_values)


def hurwicz(payoff_matrix: np.ndarray, alpha: float = config.HURWICZ_ALPHA) -> np.intp:
    min_values = np.min(payoff_matrix, axis=1)
    max_values = np.max(payoff_matrix, axis=1)
    H = alpha * min_values + (1 - alpha) * max_values
    return np.argmax(H)


def laplace(payoff_matrix: np.ndarray) -> np.intp:
    avg_values = np.mean(payoff_matrix, axis=1)
    return np.argmax(avg_values)


def hybrid_decision(payoff_matrix: np.ndarray, current_risk: float) -> tuple[np.intp, str]:
    """Критерій залежить від ризику. Повертає номер рядка матриці й назву критерію."""
    if current_risk > config.DANGER_RISK:
        decision = wald(payoff_matrix)
        strategy = "Wald (Safe)"
    elif config.WARNING_RISK < current_risk <= config.DANGER_RISK:
        alpha = np.clip(current_risk, *config.HURWICZ_ALPHA_RANGE)
        decision = hurwicz(payoff_matrix, alpha=alpha)
        strategy = f"Hurwicz (α={alpha:.2f})"
    else:
        decision = laplace(payoff_matrix)
        strategy = "Laplace (Neutral)"

    return decision, strategy

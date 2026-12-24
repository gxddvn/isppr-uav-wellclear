import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from core import config
from core.objects import UAV, SceneObject


def compute_distance(obj1_pos: Sequence[float], obj2_pos: Sequence[float]) -> float:
    return np.linalg.norm(np.array(obj1_pos) - np.array(obj2_pos))


class Network(Protocol):
    def predict(self, features: list[float]) -> float: ...


@dataclass
class Threat:
    """Один з об'єктів навколо БПЛА і наскільки він небезпечний."""

    other: SceneObject
    risk: float  # від 0 до 1


def find_threats(uav: UAV, obstacles: Sequence[SceneObject], ml_system: Network) -> list[Threat]:
    """Ризик від кожного об'єкта окремо, найнебезпечніший перший."""
    red_R = uav.safe_zones["red"]
    yellow_R = uav.safe_zones["yellow"]
    green_R = uav.safe_zones["green"]

    threats = []

    for obs in obstacles:
        dist = float(obs.surface_distance(np.array(uav.position) - np.array(obs.position)))
        # відстань до поверхні вежі чи кулі вже враховує висоту
        alt_diff = abs(uav.altitude - obs.altitude) if obs.moves else 0.0
        heading_diff = abs((uav.course - obs.course + 180) % 360 - 180)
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
            height_factor = (1 - min(alt_diff / config.ALTITUDE_DIFF_SAFE, 1.0)) ** 2
            heading_factor = 1.0 + config.HEADING_WEIGHT * (1.0 - math.cos(math.radians(heading_diff)))
            speed_factor = 1.0 + min(speed_diff / config.SPEED_DIFF_MAX, 1.0) * config.SPEED_WEIGHT
            base = factor * height_factor * heading_factor * speed_factor

            if zone == "red":
                base *= config.RED_ZONE_BOOST

            geo_risk = min_risk + base * (max_risk - min_risk)
            geo_risk = np.clip(geo_risk, min_risk, max_risk)

        if not obs.moves:  # мережа вчилась лише на парах апаратів
            threats.append(Threat(obs, float(geo_risk)))
            continue

        features = [
            uav.speed,
            obs.speed,
            uav.course,
            obs.course,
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
        threats.append(Threat(obs, float(np.clip(risk, 0.0, 1.0))))

    return sorted(threats, key=lambda threat: threat.risk, reverse=True)


def total_risk(threats: Sequence[Threat]) -> float:
    """
    Загальний ризик — це ризик найнебезпечнішого об'єкта. Не середнє: воно меншало б від кожного далекого апарата.
    І не сума: тоді кілька далеких разом давали б тривогу, хоча поруч нікого немає.
    """
    return max((threat.risk for threat in threats), default=0.0)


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

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from core import config
from core.objects import UAV, SceneObject


def compute_distance(obj1_pos: Sequence[float], obj2_pos: Sequence[float]) -> float:
    return np.linalg.norm(np.array(obj1_pos) - np.array(obj2_pos))


class Network(Protocol):
    def predict(self, features: list[float]) -> float: ...


Forecast = Callable[[SceneObject], np.ndarray]  # шлях об'єкта вперед: рядок (x, висота, z) на кожну мить


@dataclass
class Threat:
    """Один з об'єктів навколо БПЛА і наскільки він небезпечний."""

    other: SceneObject
    risk: float  # від 0 до 1
    distance: float  # зараз, метри
    closest: float  # найменша відстань за час прогнозу, метри
    closest_in: float  # через скільки секунд вона буде; 0 — ближче вже не стане
    leaving: bool  # розходяться і самі вийдуть із жовтої зони

    def __str__(self) -> str:
        text = f"{self.other.name} {self.risk:.3f}, до нього {self.distance:.0f} м"
        return f"{text}, через {self.closest_in:.1f} с буде {self.closest:.0f} м" if self.closest_in else text


def risk_at(distance: np.ndarray, zones: Mapping[str, float]) -> np.ndarray:
    """Наскільки небезпечно бути на такій відстані, від 0 до 1. Куди летять апарати, тут не враховано."""
    risk = np.zeros_like(distance)
    for zone in ("green", "yellow", "red"):
        radius = zones[zone]
        low, high = config.ZONE_RISK[zone]
        closeness = (radius - distance) / radius * (config.RED_ZONE_BOOST if zone == "red" else 1.0)
        risk = np.where(distance <= radius, np.clip(low + closeness * (high - low), low, high), risk)
    return risk


def find_threats(uav: UAV, others: Sequence[SceneObject], network: Network, forecast: Forecast) -> list[Threat]:
    """
    Ризик від кожного об'єкта окремо, найнебезпечніший перший.

    Дивимось, де апарати будуть, а не лише де вони зараз: для кожної миті прогнозу беремо ризик тієї відстані,
    яка тоді буде, і зменшуємо його тим більше, чим пізніше це станеться. Ризик пари — найбільше з цих чисел.
    """
    uav_path = forecast(uav)
    urgency = np.linspace(1.0, 0.0, len(uav_path))  # зараз — повний ризик, у кінці прогнозу — жодного
    threats = []
    for other in others:
        distance = other.surface_distance(uav_path - forecast(other))
        risk = float(np.max(risk_at(distance, uav.safe_zones) * urgency))
        if other.moves:  # мережа вчилась лише на парах апаратів
            risk = _with_network(risk, uav, other, float(distance[0]), network)
        closest = int(np.argmin(distance))
        threats.append(
            Threat(
                other,
                risk,
                distance=float(distance[0]),
                closest=float(distance[closest]),
                closest_in=closest / (len(distance) - 1) * config.FORECAST_S,
                leaving=closest == 0 and float(distance[-1]) > uav.safe_zones["yellow"],
            )
        )
    return sorted(threats, key=lambda threat: threat.risk, reverse=True)


def _with_network(risk: float, uav: UAV, other: SceneObject, distance: float, network: Network) -> float:
    """Додає до формули думку нейромережі."""
    heading_diff = abs((uav.course - other.course + 180) % 360 - 180)
    features = [
        uav.speed,
        other.speed,
        uav.course,
        other.course,
        distance,
        uav.altitude,
        other.altitude,
        abs(uav.altitude - other.altitude),
        heading_diff,
        abs(uav.speed - other.speed),
    ]
    mixed = config.FORMULA_WEIGHT * risk + config.NETWORK_WEIGHT * float(network.predict(features))
    if distance <= uav.safe_zones["red"]:
        mixed = max(mixed, config.DANGER_RISK)
    return min(max(mixed, 0.0), 1.0)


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

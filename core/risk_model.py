from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

import numpy as np

from core import config
from core.features import pair_features
from core.objects import UAV, SceneObject


class Network(Protocol):
    def predict_many(self, rows: list[list[float]]) -> Sequence[float | None]:
        """Ризик для кожного рядка ознак (core.features). None — такого мережа не вчила."""
        ...


class Level(StrEnum):
    """Рівень тривоги. Названий так само, як зона в config.ZONE_RADIUS, на межі якої він починається."""

    SAFE = "green"
    WARNING = "yellow"
    DANGER = "red"


def level_of(risk: float) -> Level:
    if risk >= config.DANGER_RISK:
        return Level.DANGER
    return Level.WARNING if risk >= config.WARNING_RISK else Level.SAFE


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
    unknown_to_network: bool = False  # мережу не питали: таких швидкостей, відстаней чи висот вона не вчила

    def __str__(self) -> str:
        text = f"{self.other.name} {self.risk:.3f}, до нього {self.distance:.0f} м"
        if self.closest_in:
            text += f", через {self.closest_in:.1f} с буде {self.closest:.0f} м"
        return f"{text}, мережа такого не вчила" if self.unknown_to_network else text


def risk_at(distance: np.ndarray, zones: Mapping[str, float]) -> np.ndarray:
    """
    Наскільки небезпечно бути на такій відстані, від 0 до 1. Куди летять апарати, тут не враховано.

    На межах зон ризик рівно такий, з якого починається тривога, а між ними росте без стрибків:
    тому зона на сцені й рівень тривоги завжди збігаються.
    """
    borders = (0.0, zones["red"], zones["yellow"], zones["green"])
    return np.interp(distance, borders, (1.0, config.DANGER_RISK, config.WARNING_RISK, 0.0))


def find_threats(uav: UAV, others: Sequence[SceneObject], network: Network | None, forecast: Forecast) -> list[Threat]:
    """
    Ризик від кожного об'єкта окремо, найнебезпечніший перший.

    Дивимось, де апарати будуть, а не лише де вони зараз: для кожної миті прогнозу беремо ризик тієї відстані,
    яка тоді буде, і зменшуємо його тим більше, чим пізніше це станеться. Ризик пари — найбільше з цих чисел.
    """
    if not others:
        return []
    uav_path = forecast(uav)
    urgency = np.linspace(1.0, 0.0, len(uav_path))  # зараз — повний ризик, у кінці прогнозу — жодного
    # рядок — об'єкт, стовпець — мить прогнозу: рахувати всіх разом набагато швидше, ніж по одному
    distances = np.array([other.surface_distance(uav_path - forecast(other)) for other in others])
    risks = (risk_at(distances, uav.safe_zones) * urgency).max(axis=1).tolist()
    closest = distances.argmin(axis=1).tolist()
    opinions = ask_network(uav, others, network) if network else {}
    threats = []
    for other, distance, risk, when in zip(others, distances, risks, closest, strict=True):
        risk = with_network(risk, opinions.get(other.name, 0.0))
        threats.append(
            Threat(
                other,
                risk,
                distance=float(distance[0]),
                closest=float(distance[when]),
                closest_in=when / (len(distance) - 1) * config.FORECAST_S,
                leaving=when == 0 and float(distance[-1]) > uav.safe_zones["yellow"],
                unknown_to_network=network is not None and other.moves and other.name not in opinions,
            )
        )
    return sorted(threats, key=lambda threat: threat.risk, reverse=True)


def with_network(risk: float, opinion: float) -> float:
    """Додає до формули думку нейромережі. Мережа може лише підняти ризик: зменшити тривогу їй не можна."""
    return min(max(risk, config.FORMULA_WEIGHT * risk + config.NETWORK_WEIGHT * opinion), 1.0)


def ask_network(uav: UAV, others: Sequence[SceneObject], network: Network) -> dict[str, float]:
    """
    Думка нейромережі про кожен апарат, за його іменем. Питаємо про всіх разом: по одному в багато разів довше.
    Апарата, про якого мережа нічого не знає, у відповіді немає. Перешкод теж: вона вчилась лише на парах апаратів.
    """
    moving = [other for other in others if other.moves]
    if not moving:
        return {}
    answers = network.predict_many([pair_features(uav, other) for other in moving])
    return {other.name: float(risk) for other, risk in zip(moving, answers, strict=True) if risk is not None}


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


def choose_safest(risks: np.ndarray, current_risk: float) -> tuple[np.intp, str]:
    """
    Рядок із найменшим ризиком: рядки — маневри, стовпці — можливі обставини.

    Критерії написано для виграшів, вони шукають найбільше число. Тому віддаємо їм безпеку, а не ризик.
    """
    return hybrid_decision(1.0 - risks, current_risk)

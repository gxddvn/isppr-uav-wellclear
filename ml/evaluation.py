"""
Порівнює нейромережу з простими правилами на зустрічах, яких ніхто з них не бачив.

    python -m ml.evaluation

Правила — з одного рядка: «ближче за N метрів — один ризик, далі — інший». N і обидва ризики підібрано на даних
для навчання, тих самих, на яких вчилась мережа. Мережу (config.NETWORK_ENABLED) варто вмикати, лише якщо
її квадрат помилки менший, ніж у кожного правила.
"""

import logging
from dataclasses import dataclass

import numpy as np

from core import config
from core.data_generator import open_or_create
from core.features import FEATURES
from core.paths import CHECK_DATA_PATH, TRAINING_DATA_PATH
from core.risk_model import risk_at, with_network
from ml.ml_system import MLSystem

logger = logging.getLogger(__name__)


# --- оцінки ---
def squared_error(risk: np.ndarray, danger: np.ndarray) -> float:
    """Середній квадрат помилки: 0 — ризик щоразу вгадано точно. Для «завжди 50 %» це 0,25."""
    return float(np.mean((risk - danger) ** 2))


def ranking(risk: np.ndarray, danger: np.ndarray) -> float:
    """
    Як часто небезпечна зустріч має більший ризик, ніж безпечна (ROC AUC): 1 — завжди, 0,5 — навмання.
    Рівний ризик рахуємо за половину.
    """
    values, place, count = np.unique(risk, return_inverse=True, return_counts=True)
    ranks = (np.cumsum(count) - (count - 1) / 2)[place]  # у рівних — спільне середнє місце
    dangerous = danger == 1
    n, others = dangerous.sum(), (~dangerous).sum()
    return float((ranks[dangerous].sum() - n * (n + 1) / 2) / (n * others))


# --- чим відповідають ---
@dataclass
class Rule:
    """Ближче за limit метрів — ризик near, далі — far."""

    limit: float
    near: float
    far: float

    @classmethod
    def fit(cls, distance: np.ndarray, danger: np.ndarray) -> "Rule":
        """Найкраще таке правило для цих зустрічей: перебираємо всі межі."""
        order = np.argsort(distance)
        distance, danger = distance[order], danger[order]
        count = np.arange(1, len(danger))
        near = np.cumsum(danger)[:-1] / count
        far = (danger.sum() - np.cumsum(danger)[:-1]) / (len(danger) - count)
        # помилка кожної половини — це розкид міток у ній
        error = count * near * (1 - near) + (len(danger) - count) * far * (1 - far)
        best = int(error.argmin())
        return cls(float(distance[best : best + 2].mean()), float(near[best]), float(far[best]))

    def risk(self, distance: np.ndarray) -> np.ndarray:
        return np.where(distance < self.limit, self.near, self.far)


def column(features: np.ndarray, name: str) -> np.ndarray:
    return features[:, FEATURES.index(name)]


def forecast_distances(features: np.ndarray) -> np.ndarray:
    """Відстань на кожну мить прогнозу, якщо обидва летітимуть прямо, як у core/flight.py. Рядок — зустріч."""
    above = column(features, "altitude_diff")
    aside = np.sqrt(np.maximum(column(features, "distance") ** 2 - above**2, 0.0))
    bearing, turn = np.radians(column(features, "bearing")), np.radians(-column(features, "course_diff"))
    speed, other_speed = (column(features, name) / config.KMH_PER_MS for name in ("speed", "other_speed"))
    # очима БПЛА: він стоїть на місці, вісь y — його курс
    seconds = np.arange(round(config.FORECAST_S / config.STEP_S) + 1) * config.STEP_S
    x = (aside * np.sin(bearing))[:, None] + np.outer(other_speed * np.sin(turn), seconds)
    y = (aside * np.cos(bearing))[:, None] + np.outer(other_speed * np.cos(turn) - speed, seconds)
    return np.sqrt(x**2 + y**2 + above[:, None] ** 2)


def formula_risk(distances: np.ndarray) -> np.ndarray:
    """Ризик, який рахує програма без мережі: core.risk_model.find_threats."""
    return (risk_at(distances, config.ZONE_RADIUS) * np.linspace(1.0, 0.0, distances.shape[1])).max(axis=1)


def network_risk(network: MLSystem, features: np.ndarray) -> np.ndarray:
    """Відповіді мережі. Де вона нічого не каже, ризику не додає, тобто 0: так само в програмі."""
    return np.array([risk or 0.0 for risk in network.predict_many(features.tolist())])


# --- порівняння ---
Data = tuple[np.ndarray, np.ndarray]  # ознаки й мітки


def compare(network: MLSystem, training: Data, check: Data) -> dict[str, tuple[float, float]]:
    """Хто відповідає → квадрат помилки й ROC AUC на зустрічах для перевірки."""
    features, danger = check
    distances = {  # за чим судить правило: на даних для навчання і для перевірки
        "зараз ближче": (column(training[0], "distance"), column(features, "distance")),
        "за прогнозом буде ближче": tuple(forecast_distances(x).min(axis=1) for x in (training[0], features)),
    }
    results = {}
    for name, (known, new) in distances.items():
        rule = Rule.fit(known, training[1])
        # порядок зустрічей — за самою відстанню: двох значень правила для нього замало
        results[f"Правило «{name} {rule.limit:.0f} м»"] = squared_error(rule.risk(new), danger), ranking(-new, danger)
    opinion = network_risk(network, features)
    results["Нейромережа"] = squared_error(opinion, danger), ranking(opinion, danger)
    return results


def alarms(risk: np.ndarray, danger: np.ndarray) -> tuple[float, float]:
    """Для якої частки небезпечних і безпечних зустрічей такий ризик одразу дає тривогу."""
    alarm = risk >= config.WARNING_RISK
    return float(alarm[danger == 1].mean()), float(alarm[danger == 0].mean())


def main() -> None:
    training, check = open_or_create(TRAINING_DATA_PATH), open_or_create(CHECK_DATA_PATH)
    features, danger = check
    network = MLSystem()
    logger.info("Зустрічей %d, небезпечних %.1f %%", len(danger), danger.mean() * 100)
    logger.info("%-42s %15s %8s", "", "квадрат помилки", "ROC AUC")
    for name, (error, auc) in compare(network, training, check).items():
        logger.info("%-42s %15.4f %8.3f", name, error, auc)

    formula = formula_risk(forecast_distances(features))
    opinion = network_risk(network, features)
    together = np.array([with_network(*pair) for pair in zip(formula.tolist(), opinion.tolist(), strict=True)])
    for name, risk in {"формула": formula, "формула з мережею": together}.items():
        dangerous, safe = alarms(risk, danger)
        logger.info("Тривога, %s: %.1f %% небезпечних, %.1f %% безпечних", name, dangerous * 100, safe * 100)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()

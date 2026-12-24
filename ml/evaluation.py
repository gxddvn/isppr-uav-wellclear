"""
Перевіряє нейромережу на зустрічах, яких вона під час навчання не бачила.

    python -m ml.evaluation
"""

import logging

import numpy as np

from core.data_generator import open_or_create
from core.paths import CHECK_DATA_PATH
from ml.ml_system import MLSystem

logger = logging.getLogger(__name__)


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


def network_risk(network: MLSystem, features: np.ndarray) -> np.ndarray:
    """Відповіді мережі. Де вона нічого не каже, ризику не додає, тобто 0: так само в програмі."""
    return np.array([risk or 0.0 for risk in network.predict_many(features.tolist())])


def main() -> None:
    features, danger = open_or_create(CHECK_DATA_PATH)
    risk = network_risk(MLSystem(), features)
    logger.info("Зустрічей %d, небезпечних %.1f %%", len(danger), danger.mean() * 100)
    logger.info("Квадрат помилки: %.4f", squared_error(risk, danger))
    logger.info("ROC AUC: %.3f", ranking(risk, danger))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()

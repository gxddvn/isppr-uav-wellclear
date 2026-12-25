import logging
import zipfile
import zlib
from os import PathLike

import numpy as np
import torch

from core import config
from core.features import FEATURES
from core.paths import NETWORK_PATH
from ml.models import CollisionModel

logger = logging.getLogger(__name__)

# Так закінчується читання зламаного файлу мережі. OSError — коли файлу немає.
LOAD_ERRORS = (OSError, ValueError, LookupError, RuntimeError, EOFError, TypeError, zipfile.BadZipFile, zlib.error)


class MLSystem:
    """Готова нейромережа. Програма її лише читає, а вчить окрема команда: python -m ml.train_model."""

    def __init__(self, path: str | PathLike[str] = NETWORK_PATH):
        logger.info("Готую нейромережу")
        # у файлі самі числа: запустити з нього код numpy не дозволяє
        with np.load(path, allow_pickle=False) as file:
            saved = {name: file[name] for name in file.files}
        if saved.pop("features").tolist() != list(FEATURES):
            raise ValueError(f"{path}: мережу вчили на інших ознаках, ніж у core/features.py")
        numbers = [saved.pop(name).astype(float) for name in ("mean", "std", "low", "high")]
        if any(column.shape != (len(FEATURES),) for column in numbers):  # інакше помилка чекала б першого кроку польоту
            raise ValueError(f"{path}: на кожну ознаку має бути по одному числу")
        self.mean, self.std, self.low, self.high = numbers
        self.model = CollisionModel(len(FEATURES))
        self.model.load_state_dict({name: torch.from_numpy(weights) for name, weights in saved.items()})
        self.model.eval()
        logger.info("Нейромережа готова")

    def predict(self, features):
        return self.predict_many([features])[0]

    def predict_many(self, rows):
        """
        Ризик для кожного рядка ознак, None — такого мережа не вчила: поза межами навчання вона лише вгадує.
        Сто рядків разом коштують майже стільки ж, скільки один.
        """
        features = np.asarray(rows, dtype=float)
        known = ((features >= self.low) & (features <= self.high)).all(axis=1)
        with torch.no_grad():
            risks = self.model(normalize(features, self.mean, self.std))[:, 0].tolist()
        return [risk if is_known else None for risk, is_known in zip(risks, known, strict=True)]


def normalize(features: np.ndarray, mean: np.ndarray, std: np.ndarray) -> torch.Tensor:
    """Мережі зручніші числа одного розміру: і швидкість, і відстань у середньому 0 з розкидом 1."""
    return torch.tensor((features - mean) / std, dtype=torch.float32)


def save_network(path: str | PathLike[str], model: CollisionModel, mean: np.ndarray, std: np.ndarray) -> None:
    """Усе, що потрібно для відповіді, в одному файлі: ваги й межі з різних навчань не змішати."""
    ranges = [config.NETWORK_RANGE.get(name, (-np.inf, np.inf)) for name in FEATURES]
    low, high = zip(*ranges, strict=True)
    weights = {name: value.numpy() for name, value in model.state_dict().items()}
    np.savez(path, features=np.array(FEATURES), mean=mean, std=std, low=low, high=high, **weights)

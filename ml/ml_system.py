import logging
import os
import pickle

import joblib
import torch

from core import config
from core.features import FEATURES
from core.paths import ML_MODELS_DIR, MODEL_SCALER_PATH, MODEL_WEIGHTS_PATH
from ml.models import CollisionModel

logger = logging.getLogger(__name__)

# Так PyTorch і joblib реагують на зламані файли ваг і нормалізатора. OSError — коли файлу немає.
LOAD_ERRORS = (OSError, ValueError, LookupError, RuntimeError, EOFError, pickle.UnpicklingError)


class MLSystem:
    """Готова нейромережа. Програма її лише читає, а вчить окрема команда: python -m ml.train_model."""

    def __init__(self, model_dir=ML_MODELS_DIR):
        logger.info("Готую нейромережу")
        self.model = CollisionModel(len(FEATURES))
        weights_path = os.path.join(model_dir, MODEL_WEIGHTS_PATH.name)
        self.model.load_state_dict(torch.load(weights_path, map_location=torch.device("cpu")))
        self.model.eval()
        self.scaler = joblib.load(os.path.join(model_dir, MODEL_SCALER_PATH.name))
        logger.info("Нейромережа готова")

    @staticmethod
    def knows(row):
        """Чи вчилась мережа на таких числах. Поза ними вона лише вгадує."""
        return all(low <= row[FEATURES.index(name)] <= high for name, (low, high) in config.NETWORK_RANGE.items())

    def predict(self, features):
        return self.predict_many([features])[0]

    def predict_many(self, rows):
        """Ризик для кожного рядка ознак, None — такого мережа не вчила."""
        known = [row for row in rows if self.knows(row)]
        answers = iter(self._ask(known) if known else [])
        return [next(answers) if self.knows(row) else None for row in rows]

    def _ask(self, rows):
        """Сто рядків разом коштують майже стільки ж, скільки один."""
        features = torch.tensor(self.scaler.transform(rows), dtype=torch.float32)
        with torch.no_grad():
            return self.model(features)[:, 0].tolist()

import logging
import os
import pickle

import joblib
import pandas as pd
import torch
from sklearn.preprocessing import StandardScaler

from core import config
from core.data_generator import generate_synthetic_dataset
from core.features import FEATURES
from core.paths import DATASET_DIR, ML_MODELS_DIR, MODEL_SCALER_PATH, MODEL_WEIGHTS_PATH
from ml.models import CollisionModel

logger = logging.getLogger(__name__)

INPUT_DIM = len(FEATURES)

# Так PyTorch і joblib реагують на зламані файли ваг, нормалізатора й набору даних.
LOAD_ERRORS = (OSError, ValueError, LookupError, RuntimeError, EOFError, pickle.UnpicklingError)


class MLSystem:
    def __init__(self, dataset_dir=DATASET_DIR, model_dir=ML_MODELS_DIR):
        self.dataset_dir = dataset_dir
        self.model_dir = model_dir
        self.model_path = os.path.join(self.model_dir, MODEL_WEIGHTS_PATH.name)
        self.scaler_path = os.path.join(self.model_dir, MODEL_SCALER_PATH.name)
        self.model = None
        self.scaler = None

        logger.info("Готую нейромережу")
        self.setup()

    def setup(self):
        dataset_file = os.path.join(self.dataset_dir, "synthetic_dataset.csv")
        if not os.path.exists(dataset_file):
            logger.info("Набору даних немає, генерую новий")
            generate_synthetic_dataset(num_samples=5000, output_dir=self.dataset_dir)

        if not os.path.exists(self.model_path):
            logger.info("Ваг немає, починаю навчання")
            self.train_and_save()

        self.model, self.scaler = self.load_model_and_scaler()
        logger.info("Нейромережа готова")

    def load_model_and_scaler(self):
        if not os.path.exists(self.model_path):
            raise FileNotFoundError("Модель не знайдена. Виконай train_and_save().")

        model = CollisionModel(INPUT_DIM)
        state_dict = torch.load(self.model_path, map_location=torch.device("cpu"))
        model.load_state_dict(state_dict)
        model.eval()

        scaler = joblib.load(self.scaler_path) if os.path.exists(self.scaler_path) else StandardScaler()
        return model, scaler

    def train_and_save(self):
        dataset_path = os.path.join(self.dataset_dir, "synthetic_dataset.csv")
        df = pd.read_csv(dataset_path)
        X = df.drop("collision_risk", axis=1).values
        y = df["collision_risk"].to_numpy()

        if X.shape[1] != INPUT_DIM:
            raise ValueError(f"Dataset has {X.shape[1]} features, expected {INPUT_DIM}")

        self.scaler = StandardScaler()
        X_scaled = self.scaler.fit_transform(X)
        joblib.dump(self.scaler, self.scaler_path)

        X_tensor = torch.tensor(X_scaled, dtype=torch.float32)
        y_tensor = torch.tensor(y.reshape(-1, 1), dtype=torch.float32)

        model = CollisionModel(INPUT_DIM)
        criterion = torch.nn.BCELoss()
        optimizer = torch.optim.Adam(model.parameters(), lr=0.001)

        for epoch in range(50):
            optimizer.zero_grad()
            outputs = model(X_tensor)
            loss = criterion(outputs, y_tensor)
            loss.backward()
            optimizer.step()
            if (epoch + 1) % 10 == 0:
                logger.info("Епоха %d/50, похибка %.4f", epoch + 1, loss.item())

        torch.save(model.state_dict(), self.model_path)
        self.model = model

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
        if self.model is None or self.scaler is None:
            raise RuntimeError("ML System is not initialized correctly")
        features_scaled = self.scaler.transform(rows)
        X_tensor = torch.tensor(features_scaled, dtype=torch.float32)
        with torch.no_grad():
            return self.model(X_tensor)[:, 0].tolist()

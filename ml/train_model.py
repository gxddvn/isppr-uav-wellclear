"""
Вчить нейромережу на зустрічах із core/data_generator.py і записує ваги для програми.

    python -m ml.train_model

Той самий код дає ті самі ваги: випадкові числа щоразу однакові.
"""

import logging

import joblib
import numpy as np
import torch
from sklearn.preprocessing import StandardScaler

from core.data_generator import open_or_create
from core.paths import ML_MODELS_DIR, MODEL_SCALER_PATH, MODEL_WEIGHTS_PATH, TRAINING_DATA_PATH
from ml.models import CollisionModel

logger = logging.getLogger(__name__)

SEED = 1
EPOCHS = 40
BATCH = 128  # зустрічей за один крок навчання
LEARNING_RATE = 0.001


def train(features: np.ndarray, danger: np.ndarray, epochs: int = EPOCHS) -> tuple[CollisionModel, StandardScaler]:
    torch.manual_seed(SEED)
    torch.set_num_threads(1)  # кілька потоків додають числа в різному порядку, і ваги трохи різні
    scaler = StandardScaler().fit(features)
    inputs = torch.tensor(scaler.transform(features), dtype=torch.float32)
    answers = torch.tensor(danger, dtype=torch.float32)[:, None]

    model = CollisionModel(features.shape[1])
    optimizer = torch.optim.Adam(model.parameters(), lr=LEARNING_RATE)
    for epoch in range(1, epochs + 1):
        total = 0.0
        for batch in torch.randperm(len(inputs)).split(BATCH):
            optimizer.zero_grad()
            loss = torch.nn.functional.binary_cross_entropy(model(inputs[batch]), answers[batch])
            loss.backward()
            optimizer.step()
            total += loss.item() * len(batch)
        if epoch % 10 == 0:
            logger.info("Епоха %d/%d, похибка %.4f", epoch, epochs, total / len(inputs))
    return model.eval(), scaler


def main() -> None:
    model, scaler = train(*open_or_create(TRAINING_DATA_PATH))
    ML_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(scaler, MODEL_SCALER_PATH)
    torch.save(model.state_dict(), MODEL_WEIGHTS_PATH)
    logger.info("Ваги збережено: %s", MODEL_WEIGHTS_PATH)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()

"""
Вчить нейромережу на зустрічах із core/data_generator.py і записує ваги для програми.

    python -m ml.train_model

Той самий код дає ті самі ваги: випадкові числа щоразу однакові.
"""

import logging

import numpy as np
import torch

from core.data_generator import open_or_create
from core.paths import NETWORK_PATH, TRAINING_DATA_PATH
from ml.ml_system import normalize, save_network
from ml.models import CollisionModel

logger = logging.getLogger(__name__)

SEED = 1
EPOCHS = 40
BATCH = 128  # зустрічей за один крок навчання
LEARNING_RATE = 0.001


def train(features: np.ndarray, danger: np.ndarray, epochs: int = EPOCHS) -> CollisionModel:
    torch.manual_seed(SEED)
    torch.set_num_threads(1)  # кілька потоків додають числа в різному порядку, і ваги трохи різні
    inputs = normalize(features, features.mean(axis=0), features.std(axis=0))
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
    return model.eval()


def main() -> None:
    features, danger = open_or_create(TRAINING_DATA_PATH)
    model = train(features, danger)
    NETWORK_PATH.parent.mkdir(parents=True, exist_ok=True)
    save_network(NETWORK_PATH, model, features.mean(axis=0), features.std(axis=0))
    logger.info("Мережу збережено: %s", NETWORK_PATH)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()

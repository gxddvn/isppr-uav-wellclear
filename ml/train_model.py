import logging

import joblib
import pandas as pd
import torch
from sklearn.preprocessing import StandardScaler

from core.paths import DATASET_PATH, ML_MODELS_DIR, MODEL_SCALER_PATH, MODEL_WEIGHTS_PATH
from ml.models import CollisionModel

logger = logging.getLogger(__name__)


def load_data():
    df = pd.read_csv(DATASET_PATH)
    X = df.drop("collision_risk", axis=1).values
    y = df["collision_risk"].values
    return X, y


def train_and_save():
    ML_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    X, y = load_data()
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    joblib.dump(scaler, MODEL_SCALER_PATH)
    logger.info("Нормалізатор збережено")

    X_tensor = torch.tensor(X_scaled, dtype=torch.float32)
    y_tensor = torch.tensor(y.reshape(-1, 1), dtype=torch.float32)

    model = CollisionModel(X.shape[1])
    criterion = torch.nn.BCELoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=0.001)

    for epoch in range(15):
        optimizer.zero_grad()
        outputs = model(X_tensor)
        loss = criterion(outputs, y_tensor)
        loss.backward()
        optimizer.step()
        if (epoch + 1) % 5 == 0:
            logger.info("Епоха %d/15, похибка %.4f", epoch + 1, loss.item())

    torch.save(model.state_dict(), MODEL_WEIGHTS_PATH)
    logger.info("Ваги збережено: %s", MODEL_WEIGHTS_PATH)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    train_and_save()

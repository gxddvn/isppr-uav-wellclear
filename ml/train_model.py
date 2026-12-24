import joblib
import pandas as pd
import torch
from sklearn.preprocessing import StandardScaler

from core.paths import DATASET_PATH, ML_MODELS_DIR, MODEL_SCALER_PATH, MODEL_WEIGHTS_PATH
from ml.models import CollisionModel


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
    print("✅ Scaler saved")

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
            print(f"Epoch {epoch + 1}/15, Loss: {loss.item():.4f}")

    torch.save(model.state_dict(), MODEL_WEIGHTS_PATH)
    print(f"✅ Model weights saved to {MODEL_WEIGHTS_PATH}")


if __name__ == "__main__":
    train_and_save()

"""Шляхи до файлів програми. Рахуються від місця коду, тому не залежать від поточної теки."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ASSETS_DIR = ROOT / "app" / "assets"
MAPS_DIR = ASSETS_DIR / "maps"
MODELS_3D_DIR = ASSETS_DIR / "models"
STYLE_PATH = ROOT / "app" / "style.qss"

TEMPLATES_DIR = ROOT / "templates"
DEMO_PATH = TEMPLATES_DIR / "Demo.json"  # сценарій, з яким відкривається програма

DATASETS_DIR = ROOT / "ml" / "datasets"
TRAINING_DATA_PATH = DATASETS_DIR / "training.csv"
CHECK_DATA_PATH = DATASETS_DIR / "check.csv"  # на ньому перевіряємо, як мережа навчилась
ML_MODELS_DIR = ROOT / "ml" / "models"
MODEL_WEIGHTS_PATH = ML_MODELS_DIR / "collision_model_weights.pt"
MODEL_SCALER_PATH = ML_MODELS_DIR / "collision_model_scaler.pkl"

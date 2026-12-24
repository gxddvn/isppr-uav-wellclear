"""Команди навчання й оцінки: python -m ml.train_model і python -m ml.evaluation."""

import numpy as np
import pytest

pytest.importorskip("torch")
from core import data_generator  # noqa: E402
from core.data_generator import generate  # noqa: E402
from core.paths import CHECK_DATA_PATH, TRAINING_DATA_PATH  # noqa: E402
from ml import evaluation, train_model  # noqa: E402
from ml.evaluation import network_risk, ranking, squared_error  # noqa: E402
from ml.ml_system import MLSystem  # noqa: E402


@pytest.fixture
def clean_clone(tmp_path, monkeypatch):
    """Тека, в якій немає ні даних, ні ваг. Зустрічей і епох мало, щоб тест тривав секунду."""
    training, check = tmp_path / "datasets" / "training.csv", tmp_path / "datasets" / "check.csv"
    seeds = {path: seed for path, (_, seed) in data_generator.DATASETS.items()}
    small = {training: (400, seeds[TRAINING_DATA_PATH]), check: (200, seeds[CHECK_DATA_PATH])}
    monkeypatch.setattr(data_generator, "DATASETS", small)
    monkeypatch.setattr(train_model, "TRAINING_DATA_PATH", training)
    monkeypatch.setattr(evaluation, "CHECK_DATA_PATH", check)
    for name in ("ML_MODELS_DIR", "MODEL_WEIGHTS_PATH", "MODEL_SCALER_PATH"):
        path = getattr(train_model, name)
        monkeypatch.setattr(train_model, name, tmp_path / "models" / path.name if path.suffix else tmp_path / "models")
    monkeypatch.setattr(evaluation, "MLSystem", lambda: MLSystem(tmp_path / "models"))
    return tmp_path


def test_both_commands_work_on_a_clean_clone(clean_clone, caplog):
    train_model.main()
    with caplog.at_level("INFO"):
        evaluation.main()
    assert "Зустрічей 200" in caplog.text
    assert "ROC AUC" in caplog.text


def test_program_does_not_train_the_network_itself(tmp_path):
    with pytest.raises(FileNotFoundError):
        MLSystem(tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_training_twice_gives_the_same_network():
    rows = generate(300, seed=1)
    (first, _), (second, _) = (train_model.train(rows[:, :-1], rows[:, -1], epochs=2) for _ in range(2))
    for a, b in zip(first.parameters(), second.parameters(), strict=True):
        assert a.equal(b)


def test_saved_network_tells_dangerous_encounters_from_safe_ones():
    _, seed = data_generator.DATASETS[CHECK_DATA_PATH]
    rows = generate(2000, seed)
    assert ranking(network_risk(MLSystem(), rows[:, :-1]), rows[:, -1]) > 0.9


@pytest.mark.parametrize(
    "risk, expected",
    [([0.1, 0.2, 0.8, 0.9], 1.0), ([0.9, 0.8, 0.2, 0.1], 0.0), ([0.5] * 4, 0.5), ([0.1, 0.5, 0.5, 0.9], 0.875)],
)
def test_ranking(risk, expected):
    assert ranking(np.array(risk), np.array([0, 0, 1, 1])) == expected


def test_squared_error():
    assert squared_error(np.array([0.5, 1.0]), np.array([1, 1])) == 0.125

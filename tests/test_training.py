"""Команди навчання й оцінки: python -m ml.train_model і python -m ml.evaluation."""

import numpy as np
import pytest

pytest.importorskip("torch")
from core import config, data_generator  # noqa: E402
from core.data_generator import generate, random_encounter  # noqa: E402
from core.features import pair_features  # noqa: E402
from core.paths import CHECK_DATA_PATH, TRAINING_DATA_PATH  # noqa: E402
from ml import evaluation, train_model  # noqa: E402
from ml.evaluation import (  # noqa: E402
    Rule,
    compare,
    forecast_distances,
    formula_risk,
    network_risk,
    ranking,
    squared_error,
)
from ml.ml_system import MLSystem  # noqa: E402
from tests.world import World, plane, uav  # noqa: E402


@pytest.fixture
def clean_clone(tmp_path, monkeypatch):
    """Тека, в якій немає ні даних, ні ваг. Зустрічей і епох мало, щоб тест тривав секунду."""
    training, check = tmp_path / "datasets" / "training.csv", tmp_path / "datasets" / "check.csv"
    seeds = {path: seed for path, (_, seed) in data_generator.DATASETS.items()}
    small = {training: (400, seeds[TRAINING_DATA_PATH]), check: (200, seeds[CHECK_DATA_PATH])}
    monkeypatch.setattr(data_generator, "DATASETS", small)
    for command in (train_model, evaluation):
        monkeypatch.setattr(command, "TRAINING_DATA_PATH", training)
    monkeypatch.setattr(evaluation, "CHECK_DATA_PATH", check)
    network = tmp_path / "models" / "network.npz"
    monkeypatch.setattr(train_model, "NETWORK_PATH", network)
    monkeypatch.setattr(evaluation, "MLSystem", lambda: MLSystem(network))
    return tmp_path


def test_both_commands_work_on_a_clean_clone(clean_clone, caplog):
    train_model.main()
    with caplog.at_level("INFO"):
        evaluation.main()
    assert "Зустрічей 200" in caplog.text
    assert "ROC AUC" in caplog.text


def test_program_does_not_train_the_network_itself(tmp_path):
    with pytest.raises(FileNotFoundError):
        MLSystem(tmp_path / "network.npz")
    assert list(tmp_path.iterdir()) == []


def test_training_twice_gives_the_same_network():
    rows = generate(300, seed=1)
    first, second = (train_model.train(rows[:, :-1], rows[:, -1], epochs=2) for _ in range(2))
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


def test_evaluation_judges_the_same_formula_as_the_program():
    rng = np.random.default_rng(8)
    pairs = [random_encounter(rng) for _ in range(40)]
    distances = forecast_distances(np.array([pair_features(*pair) for pair in pairs]))
    risks = formula_risk(distances)
    for (one, other), distance, risk in zip(pairs, distances, risks, strict=True):
        x, y, z = other.position
        world = World(
            [
                uav(y=one.altitude, course=one.rotation[1], speed=one.speed),
                plane(x=x, y=y, z=z, course=other.rotation[1], speed=other.speed),
            ],
            ml_risk=None,
        )
        [threat] = world.threats()
        assert (threat.closest, threat.risk) == (pytest.approx(distance.min()), pytest.approx(risk))


def test_rule_finds_the_border_between_dangerous_and_safe():
    rule = Rule.fit(np.array([50.0, 10, 30, 20, 60, 40]), np.array([0, 1, 1, 1, 0, 0]))
    assert rule == Rule(limit=35, near=1, far=0)
    assert rule.risk(np.array([34, 36])).tolist() == [1, 0]


def test_network_is_on_only_if_it_beats_every_rule():
    """Перевчили мережу, і вона стала кращою чи гіршою — вирішити наново, чи вмикати її (config.NETWORK_ENABLED)."""
    training, check = (generate(*data_generator.DATASETS[path]) for path in (TRAINING_DATA_PATH, CHECK_DATA_PATH))
    results = compare(MLSystem(), *((rows[:, :-1], rows[:, -1]) for rows in (training, check)))
    error, _ = results.pop("Нейромережа")
    assert config.NETWORK_ENABLED == (error < min(rule_error for rule_error, _ in results.values()))


def test_real_network_never_lowers_the_risk():
    network = MLSystem()
    for distance in (20, 60, 150, 300, 600):
        for course in (0, 90, 180):
            objects = [uav(), plane(z=distance, course=course)]
            alone, together = World(objects, ml_risk=None), World(objects)
            together.flight.network = network
            assert together.risk() >= alone.risk()


def test_squared_error():
    assert squared_error(np.array([0.5, 1.0]), np.array([1, 1])) == 0.125

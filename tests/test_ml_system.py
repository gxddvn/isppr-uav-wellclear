"""Нейромережа: збережені ваги завантажуються й дають ті самі відповіді."""

import pytest

pytest.importorskip("torch")
from ml.ml_system import MLSystem  # noqa: E402


@pytest.fixture(scope="module")
def system():
    return MLSystem()


@pytest.mark.parametrize(
    "features, expected",
    [
        ([30, 25, 10, 20, 400, 100, 110, -10, -10, 5], 0.6097),
        ([30, 25, 10, 20, 60, 100, 110, -10, -10, 5], 0.6288),
    ],
)
def test_prediction_is_as_recorded(system, features, expected):
    assert system.predict(features) == pytest.approx(expected, abs=1e-3)


@pytest.mark.parametrize(
    "features",
    [
        [120, 25, 10, 20, 400, 100, 110, -10, -10, 95],
        [30, 180, 10, 20, 400, 100, 110, -10, -10, -150],
        [30, 25, 10, 20, 9000, 100, 110, -10, -10, 5],
        [30, 25, 10, 20, 400, 900, 910, -10, -10, 5],
    ],
    ids=["fast", "fast other", "far", "high"],
)
def test_network_says_nothing_about_what_it_never_learned(system, features):
    known = [30, 25, 10, 20, 400, 100, 110, -10, -10, 5]
    assert system.predict(features) is None
    assert system.predict_many([known, features, known]) == [system.predict(known), None, system.predict(known)]

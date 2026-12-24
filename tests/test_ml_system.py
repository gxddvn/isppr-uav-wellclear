"""Нейромережа: збережені ваги завантажуються й дають ті самі відповіді."""

import pytest

pytest.importorskip("torch")
from ml.ml_system import MLSystem  # noqa: E402


@pytest.fixture(scope="module")
def system():
    return MLSystem(log_func=lambda message: None)


@pytest.mark.parametrize(
    "features, expected",
    [
        ([30, 25, 10, 20, 400, 100, 110, -10, -10, 5], 0.6097),
        ([30, 25, 10, 20, 60, 100, 110, -10, -10, 5], 0.6288),
        ([120, 180, 0, 270, 60, 50, 50, 0, 90, 60], 0.0439),
    ],
)
def test_prediction_is_as_recorded(system, features, expected):
    assert system.predict(features) == pytest.approx(expected, abs=1e-3)

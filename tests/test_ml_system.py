"""Нейромережа: збережені ваги завантажуються, а відповіді мають сенс."""

import pytest

pytest.importorskip("torch")
from core.features import pair_features  # noqa: E402
from ml.ml_system import MLSystem  # noqa: E402
from tests.world import World, plane, uav  # noqa: E402


@pytest.fixture(scope="module")
def system():
    return MLSystem()


def pair(**other):
    """Ознаки БПЛА на 120 км/год курсом на північ і літака."""
    world = World([uav(), plane(**other)])
    return pair_features(world.uav, world.others[0])


HEAD_ON = pair(z=300)


def test_approaching_plane_is_more_dangerous_than_a_departing_one(system):
    departing = pair(z=-300)
    assert system.predict(HEAD_ON) > system.predict(departing)


@pytest.mark.parametrize(
    "features",
    [pair(z=300, speed=900), pair(z=9000), pair(z=300, y=900), pair(z=300, y=450)],
    ids=["fast", "far", "high", "much higher"],
)
def test_network_says_nothing_about_what_it_never_learned(system, features):
    assert system.predict(features) is None
    known = pytest.approx(system.predict(HEAD_ON))
    assert system.predict_many([HEAD_ON, features, HEAD_ON]) == [known, None, known]

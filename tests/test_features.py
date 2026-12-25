"""Мережа бачить на сцені те саме, на чому вчилась."""

import math

import pytest

from core.data_generator import generate
from core.features import FEATURES
from tests.world import World, plane, uav


def test_dataset_and_scene_describe_the_same_situation_the_same_way():
    for row in generate(60, seed=3)[:, :-1].tolist():
        seen = dict(zip(FEATURES, row, strict=True))
        aside = math.sqrt(seen["distance"] ** 2 - seen["altitude_diff"] ** 2)
        towards = math.radians(seen["course"] + seen["bearing"])
        x, z = math.sin(towards) * aside, math.cos(towards) * aside
        world = World(
            [
                uav(y=seen["altitude"], course=seen["course"], speed=seen["speed"]),
                plane(x=x, y=seen["other_altitude"], z=z, course=seen["other_course"], speed=seen["other_speed"]),
            ]
        )
        world.threats()
        assert world.model.features == [pytest.approx(row, abs=1e-6)]


@pytest.mark.parametrize("course", [0, 90, -135])
@pytest.mark.parametrize("side, bearing", [((0, 1), 0), ((1, 0), 90), ((0, -1), -180), ((-1, 0), -90)])
def test_bearing_is_the_side_the_operator_sees(course, side, bearing):
    """Літак попереду, ліворуч, позаду й праворуч від БПЛА, куди б той не летів."""
    left, ahead = side
    turn = math.radians(course)
    x, z = ahead * math.sin(turn) + left * math.cos(turn), ahead * math.cos(turn) - left * math.sin(turn)
    world = World([uav(course=course), plane(x=x * 100, z=z * 100)])
    world.threats()
    [row] = world.model.features
    seen = row[FEATURES.index("bearing")]
    assert (seen - bearing + 180) % 360 - 180 == pytest.approx(0, abs=1e-6)


@pytest.mark.parametrize("turns", [-1, 0, 1])
def test_full_turn_changes_nothing(turns):
    """Курс 270° на сцені буває записано як -90°."""
    world = World([uav(course=270 + turns * 360), plane(course=10 - turns * 360, z=300)])
    world.threats()
    [row] = world.model.features
    seen = dict(zip(FEATURES, row, strict=True))
    assert (seen["course"], seen["other_course"], seen["course_diff"]) == (270, 10, -100)


def test_threat_the_network_never_learned_is_named_in_the_log():
    world = World([uav(), plane(z=300)])
    assert "мережа такого не вчила" not in str(world.threats()[0])
    calm = world.risk()
    world.model.predict_many = lambda rows: [None] * len(rows)
    [threat] = world.threats()
    assert threat.risk == calm
    assert "мережа такого не вчила" in str(threat)


def test_obstacles_are_not_a_question_for_the_network():
    world = World([uav()])
    world.add("Cylinder", z=100)
    [threat] = world.threats()
    assert world.model.features == []
    assert "мережа" not in str(threat)

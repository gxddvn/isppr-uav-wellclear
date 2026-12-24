"""Мережа бачить на сцені те саме, на чому вчилась."""

import math

import pytest

from core.data_generator import generate_synthetic_dataset
from core.features import FEATURES
from tests.world import World, plane, uav


def test_dataset_and_scene_describe_the_same_situation_the_same_way(tmp_path):
    rows = generate_synthetic_dataset(num_samples=60, output_dir=tmp_path)
    for row in rows.to_dict("records"):
        aside = math.sqrt(row["distance"] ** 2 - row["altitude_diff"] ** 2)
        world = World(
            [
                uav(y=row["altitude"], course=row["course"], speed=row["speed"]),
                plane(y=row["other_altitude"], z=aside, course=row["other_course"], speed=row["other_speed"]),
            ]
        )
        world.threats()
        assert world.model.features == [pytest.approx([row[name] for name in FEATURES])]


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

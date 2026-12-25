"""
Помилки, які знайшов аудит, і правильна поведінка замість них.

Позначка known_bug: помилка ще є, тест падає, її задача — в дужках. Коли помилку виправлено, тест проходить,
і strict робить прогін червоним: прибери позначку й перезапиши золоті сценарії (python -m tests.golden).
Тест без позначки береже вже зроблене виправлення.
"""

import copy
import itertools
import math

import pytest

from tests.golden import load_scenarios, objects_of
from tests.world import World, plane, template, uav


def known_bug(task):
    return pytest.mark.xfail(reason=task, raises=AssertionError, strict=True)


def scenario_1():
    return template("Uav_Scenario_1.json")


def heading_change(move_vector):
    """Поворот від курсу на північ, градуси. Плюс — на схід, тобто праворуч."""
    return math.degrees(math.atan2(move_vector[0], move_vector[2]))


# --- порада маневру ---


def test_two_planes_above_and_below_mean_a_sideways_maneuver():
    world = World([uav(), plane(y=58, z=20), plane(y=44, z=-20, name="Plane #2")])
    assert world.danger_decision()["choice"] in ("Вліво", "Вправо")


def test_plane_above_a_uav_on_the_floor_means_a_sideways_maneuver():
    world = World([uav(y=55), plane(y=65, z=20)], min_altitude=50)
    assert world.danger_decision()["choice"] in ("Вліво", "Вправо")


def test_every_maneuver_shows_its_own_risk():
    """Літак летить назустріч на 10 м вище й трохи збоку: підніматися небезпечніше, ніж спускатися."""
    options = World([uav(), plane(x=10, y=60, z=300)]).warning_options()
    assert options["Підйом"]["risk"] > options["Спуск"]["risk"]
    assert len({option["risk"] for option in options.values()}) == 4


def test_maneuver_with_the_lowest_shown_risk_gives_the_largest_distance():
    wrong = {}
    for title, scenario in load_scenarios().items():
        world = World(objects_of(scenario))
        world.fly_to_alarm()
        options = world.warning_options()
        advised = min(options, key=lambda name: options[name]["risk"])
        closest = {name: copy.deepcopy(world).fly(operator=name)["closest"] for name in options}
        if closest[advised] != max(closest.values()):
            wrong[title] = advised, closest
    assert wrong == {}


def test_left_and_right_turn_by_the_same_angle():
    options = World([uav(), plane(z=60)]).warning_options()
    left, right = (heading_change(options[name]["move_vector"]) for name in ("Вліво", "Вправо"))
    assert left == pytest.approx(-right)
    assert right > 0


@pytest.mark.parametrize("name", ["Вліво", "Вправо"])
def test_turn_keeps_the_ground_speed(name):
    x, _, z = World([uav(), plane(z=60)]).warning_options()[name]["move_vector"]
    assert math.hypot(x, z) == pytest.approx(1.0)


@pytest.mark.parametrize("height", [5, 5.5, 10])
def test_no_maneuver_goes_below_the_minimum_altitude(height):
    options = World([uav(y=height), plane(y=12, z=60)]).warning_options()
    assert min(option["altitude"] for option in options.values()) >= 5


# --- ризик ---


def test_tower_ahead_raises_the_alarm():
    world = World([uav()])
    world.add("Cylinder", z=100)
    assert world.fly(max_steps=100)["max_risk"] >= 0.3


def test_two_uavs_see_each_other():
    world = World([uav(), uav(z=60, course=180, name="UAV #2")])
    assert world.risk() >= 0.3


def test_tower_stands_on_the_ground():
    world = World([uav()])
    tower = world.add("Cylinder", z=100)
    world.start()
    assert tower.position[1] == 0


def test_distant_plane_does_not_lower_the_risk():
    near = plane(z=10)
    alone = World([uav(), near]).risk()
    assert World([uav(), near, plane(z=2000, name="Plane #2")]).risk() >= alone


@pytest.mark.parametrize("near", [10, 60, 200, 600])
def test_crowd_of_distant_planes_changes_nothing(near):
    alone = World([uav(), plane(z=near)]).risk()
    crowd = [plane(x=x, z=2000, name=f"Plane #{n}") for n, x in enumerate(range(-1000, 1001, 250), start=2)]
    assert World([uav(), plane(z=near), *crowd]).risk() == pytest.approx(alone)


def test_head_on_is_riskier_than_the_same_course():
    assert World([uav(), plane(z=60, course=180)]).risk() > World([uav(), plane(z=60, course=0)]).risk()


def test_network_gets_signed_differences_like_in_its_dataset():
    world = World([uav(y=50, speed=120), plane(y=60, z=60, speed=180)])
    world.risk()
    *_, altitude_diff, _heading_diff, speed_diff = world.model.features[-1]
    assert (altitude_diff, speed_diff) == (50 - 60, 120 - 180)


def test_approaching_plane_is_riskier_than_a_departing_one():
    assert World([uav(), plane(z=60, course=180)]).risk() > World([uav(), plane(z=-60, course=180)]).risk()


@pytest.mark.parametrize("title", load_scenarios())
def test_alarm_comes_before_the_yellow_zone(title):
    world = World(objects_of(load_scenarios()[title]))
    world.fly_to_alarm()
    assert world.distance() > 90


@pytest.mark.parametrize("distance", [85, 89])
def test_yellow_zone_always_means_a_yellow_alarm(distance):
    assert min(World([uav(), plane(z=distance, course=course)]).risk() for course in (0, 180)) >= 0.3


def test_risk_grows_smoothly_as_the_plane_gets_closer():
    jumps = []
    for course in (0, 180):  # літак летить геть і назустріч
        risks = [World([uav(), plane(z=distance, course=course)]).risk() for distance in range(95, 24, -1)]
        jumps += [b - a for a, b in itertools.pairwise(risks)]
    assert max(jumps) < 0.05


# --- карта й одиниці ---


def test_point_over_a_drawn_district_gets_its_altitude():
    world = World([uav()])
    districts = world.drawn_districts()
    for height, (name, _) in enumerate(districts, start=100):
        world.set_min_altitude(name, height)

    wrong = []
    for height, (name, polygon) in enumerate(districts, start=100):
        x, z = inner_point(world, polygon)
        if world.min_altitude_at(x, z) != height:
            wrong.append(name)
    assert wrong == []


def inner_point(world, polygon):
    """Точка всередині контуру: середина найдовшого відрізка на рівні центру мас вершин."""
    z = sum(p[1] for p in polygon) / len(polygon)
    crossings = sorted(
        x1 + (z - z1) * (x2 - x1) / (z2 - z1)
        for (x1, z1), (x2, z2) in zip(polygon, polygon[1:] + polygon[:1], strict=True)
        if (z1 > z) != (z2 > z)
    )
    left, right = max(zip(crossings[::2], crossings[1::2], strict=True), key=lambda pair: pair[1] - pair[0])
    x = (left + right) / 2
    assert world.contains(polygon, x, z)
    return x, z


def test_flight_time_matches_the_speed():
    world = World([uav(speed=120)])
    world.start()
    for _ in range(200):  # 10 секунд
        world.step()
    metres = world.uav.position[2] * world.metres_per_unit()
    assert metres == pytest.approx(120 / 3.6 * 10, rel=0.05)


# --- політ і файли ---


def test_stop_and_start_repeat_the_same_flight():
    world = World(scenario_1())
    first = world.fly(operator="Спуск")
    world.stop()
    assert world.fly(operator="Спуск") == first


def test_uav_returns_to_its_course_after_the_maneuver():
    world = World([uav(), plane(z=250)])
    world.fly(operator="Вліво")
    for _ in range(400):
        world.step("Вліво")
    assert world.uav.position[0] == pytest.approx(0, abs=1)


def test_playback_speed_does_not_change_the_flight():
    slow, usual, fast = (World(scenario_1(), sim_speed=speed) for speed in (0.2, 1.0, 2.0))
    for world in (slow, usual, fast):
        world.start()
    for _ in range(200):  # десять секунд: тривога, маневр і повернення
        decisions = [world.step("Спуск") for world in (slow, usual, fast)]
        assert decisions[0] == decisions[1] == decisions[2]
        assert slow.save_now() == usual.save_now() == fast.save_now()


def test_saved_scene_opens_with_its_tower_and_sphere():
    world = World([uav()])
    world.add("Cylinder", z=100)
    world.add("Sphere", x=50)
    saved = world.save()
    assert [o["type"] for o in saved] == ["UAV", "CylinderModel", "SphereModel"]
    assert World(saved).save() == saved


def test_broken_file_leaves_the_scene_alone():
    world = World([uav()])
    before = copy.deepcopy(world.save())
    with pytest.raises(KeyError):
        world.load([{"type": "UAV", "id": "без координат"}])
    assert world.save() == before

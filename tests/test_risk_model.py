"""Правильна частина core/risk_model.py: межі ризику й критерії рішень на матриці виграшів (більше — краще)."""

import copy
import itertools
import math

import numpy as np
import pytest

from core import config
from core.risk_model import choose_safest, hurwicz, hybrid_decision, laplace, wald
from tests.world import World, plane, uav

#            стовпці — можливі обставини
PAYOFFS = np.array(
    [
        [5.0, 5.0, 5.0],  # 0: завжди добре
        [0.0, 20.0, 1.0],  # 1: або найкраще, або найгірше
        [4.0, 9.0, 9.0],  # 2: найкраще в середньому
    ]
)


def test_no_aircraft_nearby_means_no_risk():
    assert World([uav()]).risk() == 0.0


@pytest.mark.parametrize("ml_risk", [0.0, 0.5, 1.0])
@pytest.mark.parametrize("distance", [1, 29, 31, 89, 91, 289, 291])
def test_risk_stays_between_zero_and_one(distance, ml_risk):
    assert 0.0 <= World([uav(), plane(z=distance)], ml_risk=ml_risk).risk() <= 1.0


def test_network_is_one_fifth_of_the_risk():
    calm, alarmed = (World([uav(), plane(z=2000)], ml_risk=r).risk() for r in (0.0, 1.0))
    assert alarmed - calm == pytest.approx(0.2)


@pytest.mark.parametrize("distance", [20, 60, 200])
def test_network_never_lowers_the_risk(distance):
    calmer, as_formula = (World([uav(), plane(z=distance)], ml_risk=r).risk() for r in (0.0, 0.5))
    assert calmer == as_formula


@pytest.mark.parametrize("distance, risk", [(0, 1.0), (30, 0.7), (90, 0.3), (290, 0.0)])
def test_zone_borders_are_the_alarm_thresholds(distance, risk):
    """Обидва летять поруч тим самим курсом, тож відстань не міняється."""
    assert World([uav(), plane(x=distance, course=0, speed=120)], ml_risk=0.0).risk() == pytest.approx(risk)


def test_wald_picks_the_best_worst_case():
    assert wald(PAYOFFS) == 0


def test_laplace_picks_the_best_average():
    assert laplace(PAYOFFS) == 2


@pytest.mark.parametrize("alpha, expected", [(1.0, 0), (0.7, 1), (0.0, 1)])
def test_hurwicz_balances_worst_and_best(alpha, expected):
    assert hurwicz(PAYOFFS, alpha=alpha) == expected


@pytest.mark.parametrize(
    "risk, strategy, expected",
    [
        (0.1, "Laplace", 2),
        (0.3, "Laplace", 2),
        (0.31, "Hurwicz", 1),
        (0.7, "Hurwicz", 1),
        (0.71, "Wald", 0),
    ],
)
def test_higher_risk_makes_the_strategy_more_careful(risk, strategy, expected):
    decision, name = hybrid_decision(PAYOFFS, risk)
    assert name.startswith(strategy)
    assert decision == expected


@pytest.mark.parametrize("current_risk, strategy", [(0.1, "Laplace"), (0.5, "Hurwicz"), (0.9, "Wald")])
@pytest.mark.parametrize("safe", [0, 1])
def test_every_criterion_chooses_the_lower_risk(current_risk, strategy, safe):
    risks = np.array([[0.9, 0.8, 0.95], [0.1, 0.3, 0.2]])
    if safe == 0:
        risks = risks[::-1]
    choice, name = choose_safest(risks, current_risk)
    assert name.startswith(strategy)
    assert choice == safe


# --- курс ---
def test_old_file_opens_with_the_same_flight():
    """У старих файлах курс літака записано поворотом 3D-моделі на 90° і напрямом «вбік»."""
    old = {**plane(z=100), "rotation": [0, 180 + 90, 0], "move_vector": [-1, 0, 0]}
    world, expected = World([uav(), old]), World([uav(), plane(z=100, course=180)])
    assert world.risk() == pytest.approx(expected.risk())
    for w in (world, expected):
        w.start()
        w.step()
    assert world.others[0].position == pytest.approx(expected.others[0].position)


def test_saved_course_is_the_direction_of_flight():
    saved = World([uav(), plane(z=600, course=130)]).save()[1]
    assert saved["rotation"] == [0, 130, 0]
    assert "move_vector" not in saved


# --- кілька загроз ---
def test_every_threat_is_listed_with_its_own_risk():
    world = World([uav(), plane(z=200, name="Plane #1"), plane(z=40, name="Plane #2")])
    assert [t.other.name for t in world.threats()] == ["Plane #2", "Plane #1"]
    for name, z in (("Plane #1", 200), ("Plane #2", 40)):
        [threat] = [t for t in world.threats() if t.other.name == name]
        assert threat.risk == World([uav(), plane(z=z)]).risk()
    assert world.risk() == world.threats()[0].risk


# --- нерухомі перешкоди й інші БПЛА ---
@pytest.mark.parametrize(
    ("kind", "x", "y", "z", "distance"),
    [
        ("Cylinder", 0, 50, 100, 80),  # поруч із вежею: до її стінки, радіус 20 м
        ("Cylinder", 0, 110, 0, 30),  # над вежею: до її верху, висота 80 м
        ("Cylinder", 30, 120, 40, 50),  # збоку й вище
        ("Sphere", 0, 20, 100, 80),  # куля діаметром 40 м лежить на землі
        ("Sphere", 0, 75, 0, 35),
    ],
)
def test_distance_to_an_obstacle_is_counted_to_its_surface(kind, x, y, z, distance):
    world = World([uav(y=y)])
    world.add(kind, x=x, z=z)
    assert world.distance() == pytest.approx(distance)


def test_each_uav_decides_for_itself():
    asked = []

    def worst_option(uav, options):
        asked.append(uav.name)
        return options[-1]

    world = World([uav(), uav(z=300, course=180, name="UAV #2")])
    world.start()
    world.flight.step(worst_option)
    assert asked == ["UAV #1", "UAV #2"]


def test_second_uav_is_not_asked_when_the_first_one_solved_the_conflict():
    asked = []

    def safest_option(uav, options):
        asked.append(uav.name)
        return options[0]

    world = World([uav(), uav(z=300, course=180, name="UAV #2")])
    world.start()
    for _ in range(100):
        world.flight.step(safest_option)
    assert asked == ["UAV #1"]


def test_every_uav_gets_its_own_advice_until_somebody_maneuvers():
    asked = []
    world = World([uav(), uav(z=300, course=180, name="UAV #2")])
    world.start()
    world.flight.step(lambda uav, options: asked.append(uav.name))  # поки нічого не обрав
    assert asked == ["UAV #1", "UAV #2"]
    assert set(world.flight.advice) == {"UAV #1", "UAV #2"}


def test_obstacles_do_not_move():
    world = World([uav()], min_altitude=30)
    tower, ball = world.add("Cylinder", z=300), world.add("Sphere", x=300)
    world.start()
    for _ in range(50):
        world.step()
    assert (tower.position, ball.position) == ([0, 0, 300], [300, 0, 0])


# --- зближення ---
def test_equal_distance_above_and_aside_is_equally_risky():
    """Обидва летять поруч із БПЛА тим самим курсом і з тією самою швидкістю."""
    above, aside = plane(y=75, course=0, speed=120), plane(x=25, course=0, speed=120)
    assert World([uav(), above]).risk() == pytest.approx(World([uav(), aside]).risk())


def test_risk_grows_while_approaching_and_falls_while_departing():
    world = World([uav(), plane(x=40, z=500)])
    world.start()
    distances, risks = [], []
    for _ in range(250):
        distances.append(world.distance())
        risks.append(world.risk())
        for obj in world.objects:  # летять прямо, без маневрів
            world.flight._move(obj)
    closest = distances.index(min(distances))
    assert risks[: closest + 1] == sorted(risks[: closest + 1])
    assert risks[closest:] == sorted(risks[closest:], reverse=True)


def test_threat_knows_where_and_when_it_will_be_closest():
    [threat] = World([uav(speed=120), plane(x=30, z=250, speed=180)]).threats()
    assert threat.closest_in == pytest.approx(250 / (300 / 3.6), abs=0.05)
    assert threat.closest == pytest.approx(30, abs=0.1)
    assert not threat.leaving


@pytest.mark.parametrize("z", [-60, -20])
def test_nobody_is_asked_about_a_departing_plane(z):
    world = World([uav(), plane(z=z)])
    world.start()
    assert world.step() == []


@pytest.mark.parametrize("speed", [0.2, 1.0, 2.0])
def test_forecast_matches_the_flight(speed):
    """Прогноз і політ — один закон руху, з будь-якою швидкістю програвання."""
    world = World([uav(course=30), plane(z=2000)], sim_speed=speed)
    world.start()
    world.uav.target_altitude = 57.5
    forecast = world.flight.forecast(world.uav)
    for _ in range(20):
        world.step()
    assert world.uav.position == pytest.approx(forecast[20].tolist())
    assert np.hypot(world.uav.position[0], world.uav.position[2]) == pytest.approx(120 / 3.6)  # за секунду


# --- вибір маневру ---
def test_operator_sees_the_safest_maneuver_first():
    risks = [option["risk"] for option in World([uav(), plane(x=10, y=60, z=300)]).warning_options().values()]
    assert risks == sorted(risks)


def test_maneuver_is_scored_with_other_aircraft_moving():
    """Літак перетинає курс попереду. Де він зараз, безпечно, а де буде, поки БПЛА летить туди, — ні."""
    options = World([uav(), plane(x=250, z=0, course=-90)]).warning_options()
    assert options["Вліво"]["risk"] > 0.9  # просто на літак, що летить назустріч
    assert options["Вправо"]["risk"] < options["Вліво"]["risk"]


def test_program_expects_that_the_plane_may_turn_too():
    """Програма зважає і на гірший випадок, тому її оцінка маневру не краща за ту, яку бачить оператор."""
    world = World([uav(), plane(z=200)])
    shown = world.warning_options()
    scores = copy.deepcopy(world).danger_decision()["scores"]
    assert all(scores[name] >= round(shown[name]["risk"], 3) for name in scores)
    assert scores["Вправо"] > shown["Вправо"]["risk"]


# --- мінімальна висота ---
def test_margin_is_added_to_the_district_height_once():
    world = World([uav(y=55), plane(y=75, z=300)], min_altitude=20)
    assert world.warning_options()["Спуск"]["altitude"] >= 25
    world.danger_decision()
    assert world.flight.min_altitude_for(world.uav) == 25


def test_descending_is_not_offered_at_the_minimum_altitude():
    world = World([uav(y=25), plane(y=45, z=300)], min_altitude=20)
    assert set(world.warning_options()) == {"Підйом", "Вправо", "Вліво"}
    assert set(world.danger_decision()["scores"]) == {"Підйом", "Вправо", "Вліво"}


def test_uav_climbs_gradually_over_a_higher_district():
    world = World([uav(y=50)])
    world.start()
    for name in world.flight.kyiv_map.min_altitudes():
        world.set_min_altitude(name, 60)
    heights = [50.0]
    for _ in range(30):
        world.step()
        heights.append(world.uav.position[1])
    assert max(b - a for a, b in itertools.pairwise(heights)) == pytest.approx(1)
    assert heights[-1] == world.uav.altitude == 65


@pytest.mark.parametrize("height", [45, 200])
@pytest.mark.parametrize("speed", [30, 120])
@pytest.mark.parametrize("course", range(0, 360, 45))
def test_uav_is_high_enough_when_it_enters_a_higher_district(course, speed, height):
    """Підйом закінчується на самій межі: не пізніше, але й не набагато раніше."""
    centre = "Печерський район"
    world = World([uav(y=45, course=course, speed=speed)], min_altitude=25)
    world.set_min_altitude(centre, height)
    x, z = world.flight.kyiv_map.to_scene(30.5573, 50.4346)  # Лавра
    flown = speed / 3.6 * config.STEP_S  # метрів за крок
    back = next(n for n in itertools.count() if world.min_altitude_at(*behind(x, z, course, n * flown)) < height)
    climb = (height + 5 - 45) / 20  # секунди
    x, z = behind(x, z, course, back * flown + speed / 3.6 * (climb + 1))
    world.uav.position[0], world.uav.position[2] = x, z
    world.start()

    began = None
    for step in itertools.count():
        world.step()
        assert world.uav.altitude >= world.flight.min_altitude_for(world.uav)
        if began is None and world.uav.altitude > 45:
            began = step
        if world.min_altitude_at(world.uav.position[0], world.uav.position[2]) == height:
            break
    assert world.uav.altitude == height + 5
    assert (step - began) * config.STEP_S < climb + 0.2


def behind(x, z, course, metres):
    return x - math.sin(math.radians(course)) * metres, z - math.cos(math.radians(course)) * metres


def test_uav_climbs_in_time_when_it_returns_to_its_route():
    """Маршрут веде над вищим районом, а повернення до нього — навскоси."""
    world = World([uav(y=45, speed=60)], min_altitude=25)
    world.set_min_altitude("Печерський район", 45)
    x, z = world.flight.kyiv_map.to_scene(30.5573, 50.4346)
    edge = next(n for n in itertools.count() if world.min_altitude_at(x, z - n) < 45)
    world.uav.position[0], world.uav.position[2] = x, z - edge - 100
    world.start()
    world.uav.position[0] += 60
    world.uav.mode, world.uav.turn = "return", -45
    for _ in range(round(150 / (60 / 3.6) / config.STEP_S)):
        world.step()
        assert world.uav.altitude >= world.flight.min_altitude_for(world.uav)
    assert world.uav.mode == "route"
    assert world.uav.altitude == 50


def test_other_aircraft_ignore_the_district_heights():
    world = World([uav(), plane(y=10, z=2000)], min_altitude=30)
    world.start()
    world.step()
    assert world.others[0].position[1] == 10

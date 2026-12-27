import dataclasses
import itertools
import math
import time

import numpy as np
import pytest
from speed import SLOWER

from omyn.core import config, motion
from omyn.core.encounter import Meeting, Relative, approach, encounters, entry
from omyn.core.world import (
    LIMITS,
    NO_DISTRICTS,
    Aircraft,
    AtEnd,
    Ground,
    Kind,
    Obstacle,
    ObstacleKind,
    Place,
    Scenario,
    Waypoint,
)


def meet(*objects):
    """Зустрічі в першу мить польоту."""
    aircraft = tuple(one for one in objects if isinstance(one, Aircraft))
    obstacles = tuple(one for one in objects if isinstance(one, Obstacle))
    scenario = Scenario(aircraft, obstacles, min_altitude=0)
    return encounters(motion.begin(scenario, Ground(scenario, NO_DISTRICTS)), obstacles)


def drone(id, x, y, course, speed=10.0, altitude=60.0, kind=Kind.QUADCOPTER, **more):
    return Aircraft(id, kind, 1, Place(x, y, altitude, course), speed, **more)


def plane(x, y, course, speed=50.0, altitude=60.0):
    return drone("p", x, y, course, speed, altitude, Kind.PLANE)


# --- класичні випадки, пораховані вручну ---
def test_head_on():
    """1000 м назустріч по 10 м/с, збоку 20 м. Коло 30 м починається за √(30² − 20²) до найближчої точки."""
    [found] = meet(drone("a", 0, 0, 0), drone("b", 20, 1000, 180))
    assert found.meeting is Meeting.HEAD_ON
    assert (found.closest_in, found.closest.horizontal, found.closest.vertical) == pytest.approx((50, 20, 0))
    assert found.violation_in == pytest.approx((1000 - math.sqrt(500)) / 20)
    assert found.nmac_in is None  # 20 м більше за 15
    assert (found.x, found.y, found.altitude) == pytest.approx((0, 500, 60))
    assert (found.now.horizontal, found.zones) == pytest.approx((math.hypot(20, 1000), 20 / 30))


def test_parallel():
    [found] = meet(drone("a", 0, 0, 90), drone("b", 0, 40, 90))
    assert found.meeting is Meeting.OVERTAKING
    assert (found.closest.horizontal, found.zones, found.closing) == pytest.approx((40, 40 / 30, 0))
    assert found.violation_in is None
    [found] = meet(drone("a", 0, 0, 90), drone("b", 0, 25, 90))
    assert found.violation_in == 0


def test_crossing_at_right_angle():
    """a на північ 10 м/с, b на захід 30 м/с. Відносна швидкість √1000, прямі розходяться на |300·3 − 1000| / √10."""
    [found] = meet(drone("a", 0, 0, 0), plane(1000, 300, 270, 30))
    assert found.meeting is Meeting.CROSSING
    assert found.closest_in == pytest.approx((1000 * 30 + 300 * 10) / 1000)
    assert found.closest.horizontal == pytest.approx(100 / math.sqrt(10))
    until_circle = math.sqrt(610**2 - 1000) / math.sqrt(1000)
    assert found.violation_in == pytest.approx(33 - until_circle)
    assert found.nmac_in == pytest.approx(33 - math.sqrt(152**2 - 1000) / math.sqrt(1000))


def test_overtaking():
    [found] = meet(drone("a", 0, 500, 0, 10), drone("w", 0, 0, 0, 25, 62, Kind.WING))
    assert found.meeting is Meeting.OVERTAKING
    assert (found.closest_in, found.closest.vertical, found.closing) == pytest.approx((500 / 15, 2, 15), abs=0.1)
    assert found.violation_in == pytest.approx(470 / 15)


def test_height_counts_too():
    """Квадрокоптер піднімається на літак, що летить поруч тим самим курсом."""
    climbing = drone("a", 0, 0, 0, 27, 20, route=(Waypoint(0, 2700, 220),), kind=Kind.FPV)
    [found] = meet(climbing, plane(0, 0, 0, 27, 220))
    assert found.now.vertical == 200
    assert found.violation_in == pytest.approx((200 - 76) / 2, abs=0.5)  # піднімається на 200 м за 100 секунд
    assert not meet(drone("a", 0, 0, 0), drone("b", 0, 1000, 180, altitude=120))  # за 60 м по висоті розминуться


def test_flying_apart():
    [found] = meet(drone("a", 0, 0, 180), drone("b", 0, 50, 0))
    assert (found.closest_in, found.closing, found.violation_in) == (0, 0, None)


# --- перешкоди ---
TOWER = Obstacle("t", ObstacleKind.TOWER, 1, 10, 1000, top=100, radius=5)


def test_tower_ahead():
    [found] = meet(drone("a", 0, 0, 0, 20), TOWER)
    assert found.meeting is Meeting.OBSTACLE
    assert found.violation_in == pytest.approx((1000 - math.sqrt(35**2 - 10**2)) / 20)
    assert (found.closest_in, found.closest.horizontal, found.closest.vertical) == pytest.approx((50, 5, 0))
    assert found.now.horizontal == pytest.approx(math.hypot(10, 1000) - 5)


def test_over_the_tower():
    [found] = meet(drone("a", 0, 0, 0, 20, altitude=120), TOWER)
    assert (found.violation_in, found.closest.vertical) == (None, -20)
    [found] = meet(drone("a", 0, 0, 0, 20, altitude=110), TOWER)
    assert found.violation_in is not None


def test_under_a_high_zone():
    high = Obstacle("z", ObstacleKind.ZONE, 1, 0, 1000, top=500, radius=300, bottom=100)
    [found] = meet(drone("a", 0, 0, 0, 20, altitude=60), high)
    assert (found.meeting, found.violation_in, found.closest.vertical) == (Meeting.ZONE, None, 40)


def test_plane_does_not_care_about_towers():
    assert meet(plane(0, 0, 0), TOWER) == []


# --- хто з ким ---
def test_everyone_is_checked_not_only_the_first_drone():
    found = meet(plane(0, 100, 0), drone("a", 0, 0, 0), drone("b", 20, 0, 0), drone("c", 40, 0, 0))
    pairs = {(one.one, one.other) for one in found}
    assert pairs == {("a", "p"), ("b", "p"), ("c", "p"), ("a", "b"), ("a", "c"), ("b", "c")}


def test_two_planes_are_not_our_business():
    second = dataclasses.replace(plane(0, 1000, 180), id="p2")
    assert meet(plane(0, 0, 0), second) == []


def test_empty_scene():
    assert meet() == []


# --- проти перебору ---
def random_scene(random):
    aircraft = []
    for number in range(8):
        kind = list(Kind)[number % 5]
        limits = LIMITS[kind]
        points = [Waypoint(*random.uniform(-1500, 1500, 2), random.uniform(40, 200)) for _ in range(4)]
        start = Place(*random.uniform(-1500, 1500, 2), random.uniform(40, 200), 0)
        speed = random.uniform(max(limits.slowest, 5), limits.fastest)
        aircraft.append(Aircraft(f"a{number}", kind, 1, start, speed, tuple(points), AtEnd.AHEAD))
    obstacles = tuple(
        Obstacle(f"o{n}", ObstacleKind.TOWER, n, *random.uniform(-1500, 1500, 2), random.uniform(50, 150), 20)
        for n in range(4)
    )
    return Scenario(tuple(aircraft), obstacles, min_altitude=0)


@pytest.mark.parametrize("seed", range(4))
def test_same_as_looking_every_hundredth_of_a_second(seed):
    scenario = random_scene(np.random.default_rng(seed))
    flight = motion.begin(scenario, Ground(scenario, NO_DISTRICTS))
    found = {(one.one, one.other): one for one in encounters(flight, scenario.obstacles)}
    times = np.arange(0, config.FORECAST_S, 0.01)
    paths = {one.aircraft.id: np.stack(one.track.places(times)) for one in flight.flying}
    drones = [one for one in scenario.aircraft if one.is_drone]
    checked = 0
    for one, other in [
        *((a, b) for a, b in itertools.combinations(scenario.aircraft, 2) if a.is_drone or b.is_drone),
        *itertools.product(drones, scenario.obstacles),
    ]:
        if isinstance(other, Obstacle):
            zone, extra = config.WELL_CLEAR_DRONES, other.radius
            middle = (other.top + other.bottom) / 2
            apart = paths[one.id] - np.array([[other.x], [other.y], [middle]])
            height = zone.height + middle - other.bottom
        else:
            both = one.is_drone and other.is_drone
            zone, extra = config.WELL_CLEAR_DRONES if both else config.WELL_CLEAR_MANNED, 0
            apart, height = paths[one.id] - paths[other.id], zone.height
        inside = (np.hypot(apart[0], apart[1]) < zone.radius + extra) & (abs(apart[2]) < height)
        encounter = found.get((one.id, other.id)) or found.get((other.id, one.id))
        if inside.sum() > 50:  # коротший дотик губиться за похибкою прямих замість дуг
            assert encounter, "зустріч загубилася"
            assert encounter.violation_in == pytest.approx(times[np.argmax(inside)], abs=0.3)
            checked += 1
        elif encounter and not inside.any() and encounter.violation_in is not None:
            assert encounter.zones > 0.9  # лише на самій межі
        if encounter and not extra:
            zones = np.sqrt((apart[0] ** 2 + apart[1] ** 2) / zone.radius**2 + apart[2] ** 2 / zone.height**2)
            assert encounter.zones == pytest.approx(zones.min(), abs=0.05)
    assert checked > 2


def test_formulas_on_many_pairs_at_once():
    times = np.array([0.0, 1.0, 2.0])
    where = Relative(
        times,
        x=np.array([[-2.0, 0.0, 2.0], [5.0, 5.0, 5.0], [0.0, 0.0, 0.0]]),
        y=np.zeros((3, 3)),
        z=np.array([[0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [3.0, 1.5, 0.0]]),
    )
    radius, height = np.ones(3), np.ones(3)
    assert entry(where, radius, height).tolist() == pytest.approx([0.5, math.inf, 1 + 1 / 3])
    found = approach(where, radius, height)
    assert found.enters.tolist() == entry(where, radius, height).tolist()
    assert (found.time.tolist(), found.zones.tolist()) == ([1, 0, 2], [0, 5, 0])


def test_of_two_meetings_the_first_violation_counts():
    """Через 10 с розійдуться на 20 м, а через 60 с на 5: показати треба ту, що скоріше."""
    around = (Waypoint(20, 500, 60), Waypoint(1500, 500, 60), Waypoint(1500, -500, 60), Waypoint(5, -500, 60))
    looping = drone("b", 20, 200, 0, 20, route=(*around, Waypoint(5, 1000, 60)), at_end=AtEnd.AHEAD)
    [found] = meet(drone("a", 0, 400, 0, 0), looping)
    assert found.closest_in == pytest.approx(10, abs=0.1)
    assert found.closest.horizontal == pytest.approx(20, abs=0.1)


def test_fifty_aircraft_and_a_hundred_obstacles_are_quick():
    random = np.random.default_rng(1)
    aircraft = tuple(
        Aircraft(f"a{n}", list(Kind)[n % 5], n, Place(*random.uniform(-3000, 3000, 2), 60, random.uniform(0, 360)), 27)
        for n in range(50)
    )
    aircraft = tuple(dataclasses.replace(one, speed=one.limits.usual) for one in aircraft)
    obstacles = tuple(
        Obstacle(f"o{n}", ObstacleKind.TOWER, n, *random.uniform(-3000, 3000, 2), 100, 10) for n in range(100)
    )
    flight = motion.begin(Scenario(aircraft, obstacles), Ground(Scenario(), NO_DISTRICTS))
    began = time.process_time()
    for _ in range(10):
        encounters(flight, obstacles)
    assert (time.process_time() - began) / 10 < 0.06 * SLOWER  # рахуємо чотири рази за секунду

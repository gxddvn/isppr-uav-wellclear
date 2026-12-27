import math

import pytest

from omyn.core import motion
from omyn.core.motion import Flight
from omyn.core.world import Aircraft, Kind, Place, Scenario


def fly(aircraft: Aircraft, seconds: float) -> Place:
    scenario = Scenario((aircraft,))
    flight = Flight.begin(scenario)
    while flight.time < seconds - 1e-9:
        flight = motion.advance(scenario, flight)
    return flight.places[0]


@pytest.mark.parametrize(("course", "x", "y"), [(0, 0, 100), (90, 100, 0), (180, 0, -100), (270, -100, 0)])
def test_course_is_counted_from_north_clockwise(course, x, y):
    place = fly(Aircraft("a", Kind.WING, 1, Place(0, 0, 50, course), speed=10), seconds=10)
    assert (place.x, place.y) == (pytest.approx(x, abs=1e-6), pytest.approx(y, abs=1e-6))
    assert place.altitude == 50


def test_full_circle_ends_where_it_began():
    start = Place(x=-150, y=20, altitude=60, course=0)
    place = fly(Aircraft("a", Kind.WING, 1, start, speed=15, turn_rate=6), seconds=60)
    assert math.dist((place.x, place.y), (start.x, start.y)) < 1e-6
    assert place.course == pytest.approx(0, abs=1e-6) or place.course == pytest.approx(360, abs=1e-6)


def test_turn_follows_the_true_circle():
    speed, turn_rate, seconds = 15, 6, 15  # чверть кола
    radius = speed / math.radians(turn_rate)
    place = fly(Aircraft("a", Kind.WING, 1, Place(0, 0, 60, 0), speed=speed, turn_rate=turn_rate), seconds=seconds)
    assert (place.x, place.y) == (pytest.approx(radius, abs=0.01), pytest.approx(radius, abs=0.01))
    assert place.course == pytest.approx(90)

import dataclasses
import math

import numpy as np
import pytest

from omyn.core import config, motion
from omyn.core.motion import Action, Maneuver, Order
from omyn.core.motion.track import draw
from omyn.core.world import LIMITS, Aircraft, AtEnd, District, Districts, Ground, Kind, Place, Scenario, Waypoint

NO_DISTRICTS = Districts()
LOW = Scenario(min_altitude=0)


def aircraft(kind=Kind.QUADCOPTER, start=Place(0, 0, 60, 0), speed=None, **more):  # noqa: B008
    return Aircraft("a", kind, 1, start, LIMITS[kind].usual if speed is None else speed, **more)


def ground(scenario=LOW, districts=NO_DISTRICTS):
    return Ground(scenario, districts)


def take_off(one, over=None):
    over = over or ground()
    return motion.begin(Scenario((one,)), over).flying[0]


def order(one, time, action, amount=0.0, until=None):
    return motion.replan(one, time, ground(), Order.begin(Maneuver(action, amount), one.track.state(time), until))


def states(track, seconds, since=0.0):
    """Стани щокроку."""
    return [track.state(since + step * config.STEP_S) for step in range(round(seconds / config.STEP_S) + 1)]


def place(state):
    return pytest.approx((state.x, state.y), abs=1e-6)


# --- прямо ---
@pytest.mark.parametrize(("course", "x", "y"), [(0, 0, 100), (90, 100, 0), (180, 0, -100), (270, -100, 0)])
def test_course_is_counted_from_north_clockwise(course, x, y):
    now = take_off(aircraft(start=Place(0, 0, 50, course), speed=10)).track.state(10)
    assert place(now) == (x, y)
    assert (now.altitude, now.speed) == (50, 10)


def test_hovering_drone_stays():
    now = take_off(aircraft(start=Place(5, 6, 50, 0), speed=0)).track.state(500)
    assert (now.x, now.y, now.altitude) == (5, 6, 50)


# --- той самий політ ---
ROUTE = (Waypoint(0, 700, 120), Waypoint(600, 800, 80), Waypoint(300, -100, 100))


def scene():
    return Scenario(
        (
            dataclasses.replace(aircraft(route=ROUTE, at_end=AtEnd.REPEAT), id="q"),
            dataclasses.replace(aircraft(Kind.WING, route=ROUTE, at_end=AtEnd.BACK), id="w"),
            dataclasses.replace(aircraft(Kind.FPV, route=ROUTE, at_end=AtEnd.HOVER), id="f"),
            dataclasses.replace(aircraft(Kind.PLANE, start=Place(9000, 0, 300, 250)), id="p"),
        )
    )


def test_same_scenario_gives_the_same_flight():
    def flight():
        now = motion.begin(scene(), ground())
        moments = []
        for _ in range(4000):
            now = motion.advance(now, ground())
            moments.append(now.states())
        return moments

    assert flight() == flight()


def test_forecast_is_the_flight_itself():
    """Прогноз на 90 с з будь-якої миті збігається з тим, що станеться, і тоді, коли шлях дорогою продовжували."""
    now = motion.begin(scene(), ground())
    promised = {}
    for _ in range(round(400 / config.STEP_S)):
        for one, state in zip(now.flying, now.states(), strict=True):
            for x, y, altitude in promised.pop((one.aircraft.id, now.step), []):
                assert (state.x, state.y, state.altitude) == pytest.approx((x, y, altitude), abs=1e-6)
            if now.step % 500 == 0:
                ahead = np.arange(0, config.FORECAST_S + 0.1, 5.0)
                for seconds, *at in zip(ahead, *one.track.places(now.time + ahead), strict=True):
                    key = one.aircraft.id, now.step + round(seconds / config.STEP_S)
                    promised.setdefault(key, []).append(at)
        now = motion.advance(now, ground())


# --- межі апарата ---
@pytest.mark.parametrize("at_end", AtEnd)
@pytest.mark.parametrize("kind", Kind)
def test_aircraft_never_does_more_than_it_can(kind, at_end):
    """Маршрути з різкими поворотами, близькими точками й стрибками висоти."""
    limits = LIMITS[kind]
    if at_end is AtEnd.HOVER and limits.slowest > 0:
        pytest.skip("не вміє зависати")
    random = np.random.default_rng(3)
    for _ in range(5):
        far = 30 * limits.usual
        route = tuple(
            Waypoint(
                *random.uniform(-far, far, 2), random.uniform(0, 300), random.uniform(limits.usual, limits.fastest)
            )
            for _ in range(5)
        )
        path = states(take_off(aircraft(kind, route=route, at_end=at_end)).track, 200)
        for before, after in zip(path, path[1:], strict=False):
            step = config.STEP_S * 1.0001 + 1e-9
            assert -limits.descent * step <= after.altitude - before.altitude <= limits.climb * step
            assert abs(after.speed - before.speed) <= limits.push * step
            assert abs((after.course - before.course + 180) % 360 - 180) <= limits.turn * step
            assert limits.slowest - 1e-6 <= after.speed <= limits.fastest + 1e-6
            assert math.dist((before.x, before.y), (after.x, after.y)) <= limits.fastest * step


@pytest.mark.parametrize("kind", Kind)
def test_every_point_of_the_route_is_visited(kind):
    far = 60 * LIMITS[kind].usual
    route = tuple(Waypoint(x * far, y * far, h) for x, y, h in [(0, 1, 120), (1, 1, 60), (1, 0, 90)])
    track = take_off(aircraft(kind, route=route)).track
    path = states(track, 400)
    for point in route:
        nearest = min(path, key=lambda now: math.dist((now.x, now.y), (point.x, point.y)))
        assert math.dist((nearest.x, nearest.y), (point.x, point.y)) < 2
        assert nearest.altitude == pytest.approx(point.altitude, abs=1)


@pytest.mark.parametrize("kind", Kind)
def test_sharp_turns_are_flown_by_every_kind(kind):
    """Пилка й розвороти майже назад: кожен тип проходить усі точки по черзі, хай і великою дугою."""
    far = 40 * LIMITS[kind].usual
    corners = [(0, 1), (0.15, 0), (0.3, 1), (0.35, 0.1), (1, 0.1), (0.2, 0.15)]
    route = tuple(Waypoint(x * far, y * far, 100 + 20 * (number % 2)) for number, (x, y) in enumerate(corners))
    end = AtEnd.AHEAD if LIMITS[kind].slowest else AtEnd.HOVER
    one = take_off(aircraft(kind, start=Place(0, 0, 100, 0), route=route, at_end=end))
    laid = motion.lay_out(one, 0, ground(), ())
    assert [passing.point for passing in laid.passed] == list(range(len(route)))
    for passing in laid.passed:
        point = route[passing.point]
        near = min(laid.points, key=lambda at: abs(at.time - passing.time))  # саме тоді, коли обіцяно
        assert math.dist((near.x, near.y), (point.x, point.y)) < 2


def test_point_inside_the_turning_circle_is_reached_too():
    one = aircraft(Kind.WING, route=(Waypoint(0, 300, 60), Waypoint(40, 300, 60)))
    path = states(take_off(one).track, 120)
    assert min(math.dist((now.x, now.y), (40, 300)) for now in path) < 1.5


def test_route_starts_nose_first():
    one = aircraft(start=Place(0, 0, 60, 200), route=(Waypoint(300, 0, 60),))
    path = states(take_off(one).track, 19)
    assert path[0].course == 90
    assert all(abs(now.y) < 1e-6 for now in path)


# --- кінець маршруту ---
def finish(kind, at_end):
    one = aircraft(kind, route=(Waypoint(0, 1000, 60), Waypoint(1000, 1000, 60)), at_end=at_end)
    return take_off(one).track


def test_drone_stops_exactly_at_the_last_point():
    now = finish(Kind.QUADCOPTER, AtEnd.HOVER).state(209)
    assert (now.x, now.y, now.speed) == pytest.approx((1000, 1000, 0), abs=0.01)


def test_it_flies_on_straight():
    first, second = (finish(Kind.PLANE, AtEnd.AHEAD).state(time) for time in (150, 151))
    assert first.course == second.course
    assert math.dist((first.x, first.y), (second.x, second.y)) == pytest.approx(50)


def test_it_returns_to_the_start_and_rests_there():
    now = finish(Kind.QUADCOPTER, AtEnd.BACK).state(290)
    assert (now.x, now.y, now.speed) == pytest.approx((0, 0, 0), abs=0.01)
    radius = 22 / math.radians(LIMITS[Kind.WING].turn)
    circling = [finish(Kind.WING, AtEnd.BACK).state(time) for time in range(190, 210)]  # зависнути крило не вміє
    assert all(math.hypot(now.x, now.y) <= 2 * radius + 1 and now.speed == 22 for now in circling)


def test_it_repeats_the_route_from_the_start():
    path = states(finish(Kind.FPV, AtEnd.REPEAT), 209)
    assert any(math.hypot(now.x, now.y) < 0.6 for now in path[2000:])
    assert path[-1].y > 100  # і знову до першої точки


def test_route_in_one_place_does_not_hang_the_program():
    here = Waypoint(0, 0, 60)
    for kind in (Kind.QUADCOPTER, Kind.WING):
        take_off(aircraft(kind, route=(here, here, here), at_end=AtEnd.REPEAT)).track.state(100)


# --- маневр і повернення ---
MANEUVERS = [
    (Action.LEFT, 90),
    (Action.RIGHT, 15),
    (Action.RIGHT, 60),
    (Action.CLIMB, 40),
    (Action.DESCEND, 30),
    (Action.SLOWER, 14),
    (Action.FASTER, 20),
    (Action.HOVER, 0),
]


@pytest.mark.parametrize(("action", "amount"), MANEUVERS)
@pytest.mark.parametrize("kind", [Kind.QUADCOPTER, Kind.WING])
@pytest.mark.parametrize("route", [(), (Waypoint(0, 5000, 60),)])
def test_after_a_maneuver_the_drone_returns_to_its_line(action, amount, kind, route):
    if action is Action.HOVER and kind is Kind.WING:
        pytest.skip("не вміє зависати")
    one = order(take_off(aircraft(kind, start=Place(0, 0, 60, 0), route=route)), 10, action, amount, until=40)
    path = states(one.track, 140)
    moved = max(abs(now.x) + abs(now.altitude - 60) + abs(now.speed - path[0].speed) for now in path)
    assert moved > 0.9
    assert (path[-1].x, path[-1].altitude, path[-1].speed) == pytest.approx((0, 60, path[0].speed), abs=0.01)
    assert path[-1].course == pytest.approx(0, abs=1e-6) or path[-1].course == pytest.approx(360, abs=1e-6)


def test_turn_holds_the_course_until_told_to_return():
    one = order(take_off(aircraft()), 10, Action.RIGHT, 45)
    assert one.order(100).until is None
    assert one.track.state(100).course == pytest.approx(45)
    back = motion.replan(one, 100, ground())
    assert back.order(100) is None
    assert back.track.state(200).x == pytest.approx(0, abs=0.01)
    assert back.track.state(50) == one.track.state(50)  # пройдене лишилося


def test_point_passed_during_the_maneuver_is_not_visited_again():
    route = (Waypoint(0, 400, 60), Waypoint(0, 3000, 60))
    one = order(take_off(aircraft(route=route)), 10, Action.RIGHT, 30, until=45)
    path = states(one.track, 150, since=10)
    assert all(after.y >= before.y - 1e-6 for before, after in zip(path, path[1:], strict=False))


@pytest.mark.parametrize("until", [31, 33, 60])
def test_drone_that_hovered_off_its_line_still_returns(until):
    """Відлетів убік і там завис, а то й не встиг загальмувати: на пряму треба ще розігнатися."""
    away = order(take_off(aircraft()), 10, Action.RIGHT, 60)
    one = order(away, 30, Action.HOVER, until=until)
    now = one.track.state(until + 60)
    assert away.track.state(30).x > 100
    assert (now.x, now.speed) == pytest.approx((0, 15), abs=0.01)


def test_hovering_drone_comes_back_to_its_place():
    one = order(take_off(aircraft(speed=0)), 5, Action.LEFT, 90, until=20)
    now = one.track.state(100)
    assert abs(one.track.state(20).x) > 100
    assert (now.x, now.y, now.speed) == pytest.approx((0, 0, 0), abs=0.01)


# --- зміна плану дорогою ---
def test_new_route_keeps_the_passed_points_passed():
    one = take_off(aircraft(route=(Waypoint(0, 300, 60), Waypoint(0, 2000, 60))))
    changed = dataclasses.replace(one.aircraft, route=(Waypoint(0, 300, 60), Waypoint(900, 900, 60)))
    after = motion.replan(one, 30, ground(), aircraft=changed)
    assert after.track.state(29) == one.track.state(29)
    path = states(after.track, 80, since=30)
    assert min(math.dist((now.x, now.y), (900, 900)) for now in path) < 1
    assert min(now.y for now in path) > 400  # назад до першої точки не літав


def test_moved_aircraft_flies_on_from_the_new_place():
    one = take_off(aircraft())
    now = dataclasses.replace(one.track.state(10), x=500, y=500, altitude=90, course=90)
    after = motion.replan(one, 10, ground(), now=now)
    assert place(after.track.state(12)) == (530, 500)
    assert after.track.state(12).altitude == 90
    assert after.track.state(9.95) == one.track.state(9.95)


# --- мінімальна висота ---
def square(x, y, half):
    return ((x - half, y - half), (x + half, y - half), (x + half, y + half), (x - half, y + half))


HIGH = Districts((District("high", "Високий", (square(0, 2000, 500),)),))
RULES = Scenario(min_altitude=30, districts={"high": 90})


@pytest.mark.parametrize("kind", [Kind.QUADCOPTER, Kind.WING, Kind.FPV])
@pytest.mark.parametrize("route", [(), (Waypoint(0, 5000, 60),)])
def test_drone_climbs_before_a_higher_district_and_descends_after(kind, route):
    over = ground(RULES, HIGH)
    path = states(take_off(aircraft(kind, route=route), over).track, 200)
    for now in path:
        floor = over.min_altitude(np.array([now.x]), np.array([now.y]))[0] + config.MIN_ALTITUDE_MARGIN
        assert now.altitude >= floor - 1e-6
    assert max(now.altitude for now in path) == pytest.approx(95)
    assert path[0].altitude == path[-1].altitude == pytest.approx(60)


def test_climb_to_a_very_high_district_begins_in_time():
    """Крилу до 505 м підніматися майже дві хвилини."""
    far = Districts((District("high", "Високий", (square(0, 7000, 500),)),))
    over = ground(Scenario(min_altitude=30, districts={"high": 500}), far)
    flight = motion.begin(Scenario((aircraft(Kind.WING),)), over)
    for _ in range(round(320 / config.STEP_S)):
        flight = motion.advance(flight, over)
        assert flight.states()[0].altitude >= flight.floors(over)[0] + config.MIN_ALTITUDE_MARGIN - 1e-6


def test_drone_that_starts_too_low_climbs_at_once():
    path = states(take_off(aircraft(start=Place(0, 0, 0, 0)), ground(RULES, HIGH)).track, 10)
    assert path[-1].altitude == 35


def test_plane_does_not_know_about_districts():
    track = take_off(aircraft(Kind.PLANE, start=Place(0, 0, 50, 0)), ground(RULES, HIGH)).track
    assert {now.altitude for now in states(track, 100)} == {50}


def test_descent_stops_at_the_lowest_allowed():
    over = ground(RULES, HIGH)
    one = take_off(aircraft(), over)
    down = Order.begin(Maneuver(Action.DESCEND, 50), one.track.state(5), None)
    assert motion.replan(one, 5, over, down).track.state(30).altitude == 35


# --- складання шляху ---
def test_short_forecast_of_a_maneuver_is_the_same_path():
    one = take_off(aircraft(route=ROUTE))
    turn = Order.begin(Maneuver(Action.RIGHT, 45), one.track.state(10), 30)
    short = draw(one.aircraft, one.track.state(10), 10, one.track.aim(10), turn, ground(), until=100)
    full = motion.replan(one, 10, ground(), turn).track
    times = np.arange(10, 100, 0.5)
    assert np.allclose(short.places(times), full.places(times), atol=1e-9)


def test_history_of_a_long_flight_stays_small():
    """Година польоту по колу: пам'ятаємо повороти, а не кожен крок."""
    now = motion.begin(scene(), ground())
    for _ in range(round(3600 / config.STEP_S)):
        now = motion.advance(now, ground())
    track = now.flying[0].track
    assert len(track.legs) < 500 and len(track.heights[0]) < 500 and len(track._wanted[0]) < 30

import dataclasses

import pytest
from speed import SLOWER

from omyn.contract.samples import two_drones
from omyn.core import config
from omyn.core.world import (
    Aircraft,
    AtEnd,
    Control,
    District,
    Districts,
    FaultCode,
    Kind,
    ObstacleKind,
    Place,
    Scenario,
    Waypoint,
)
from omyn.session import Refusal, Refused, Routes, Scene, Session, State
from omyn.session import commands as do

SQUARE = ((-1000, -1000), (1000, -1000), (1000, 1000), (-1000, 1000))
CITY = Districts((District("d1", "Район", (SQUARE,)),))


def scene_with_obstacle():
    session = Session(two_drones(), CITY)
    session.execute(do.AddObstacle(ObstacleKind.TOWER, 100, 300))
    return session.scenario


@pytest.fixture
def session():
    return Session(scene_with_obstacle(), CITY)


def fly(session, seconds):
    """Летить стільки секунд і повертає знімки щокроку."""
    if not session.flying:
        session.execute(do.Start())
    frames = []
    for _ in range(round(seconds / config.STEP_S)):
        session.advance()
        frames.append(session.frame())
    return frames


def places(frames):
    return [(frame.time, frame.aircraft) for frame in frames]


def one(session, id="a1"):
    return next(aircraft for aircraft in session.frame().aircraft if aircraft.id == id)


def refusal(session, command):
    with pytest.raises(Refused) as refused:
        session.execute(command)
    return refused.value


# --- політ ---
def test_stop_returns_everything_to_the_start(session):
    before = session.frame()
    fly(session, 3)
    assert session.frame().aircraft != before.aircraft
    session.execute(do.Stop())
    assert session.frame() == before


def test_pause_keeps_the_moment(session):
    fly(session, 0.05)
    session.execute(do.Pause())
    assert (session.frame().state, session.frame().time) == (State.PAUSED, 0.05)
    session.execute(do.Start())
    assert (session.frame().state, session.frame().time) == (State.FLYING, 0.05)


def test_step_flies_one_second_and_stands(session):
    expected = fly(Session(session.scenario, CITY), 2)
    for second in (1, 2):
        session.execute(do.Step())
        assert session.frame().state is State.PAUSED
        assert session.frame().aircraft == expected[second * 20 - 1].aircraft


@pytest.mark.parametrize(
    ("before", "command", "reason"),
    [
        ([], do.Pause(), Refusal.NOT_FLYING),
        ([do.Start()], do.Start(), Refusal.ALREADY_FLYING),
        ([do.Start()], do.Step(), Refusal.PAUSE_FIRST),
        ([do.Start()], do.Remove("a1"), Refusal.PAUSE_FIRST),
        ([do.Start()], do.Undo(), Refusal.PAUSE_FIRST),
        ([], do.Undo(), Refusal.NOTHING_TO_UNDO),
        ([], do.Redo(), Refusal.NOTHING_TO_REDO),
        ([], do.SetRate(3), Refusal.NO_SUCH_RATE),
        ([], do.Rewind(0), Refusal.NO_SUCH_MOMENT),
        ([do.Start()], do.Rewind(5), Refusal.NO_SUCH_MOMENT),
        ([do.Start()], do.Rewind(float("nan")), Refusal.NO_SUCH_MOMENT),
        ([], do.Remove("nobody"), Refusal.NO_SUCH_OBJECT),
        ([], do.Copy("nobody"), Refusal.NO_SUCH_OBJECT),
        ([], do.MoveAircraft("nobody", x=1), Refusal.NO_SUCH_OBJECT),
        ([], do.ChangeObstacle("a1", x=1), Refusal.NO_SUCH_OBJECT),
        ([], do.SetMinAltitude("nowhere", 50), Refusal.NO_SUCH_OBJECT),
        ([], do.ChangeAircraft("a1", speed=300), FaultCode.BAD_SPEED),
        ([], do.ChangeAircraft("a2", at_end=AtEnd.HOVER), FaultCode.CANNOT_HOVER),
        ([do.Start(), do.Pause()], do.MoveAircraft("a1", altitude=-5), FaultCode.BAD_ALTITUDE),
        ([do.Start(), do.Pause()], do.MoveAircraft("a1", x=float("nan")), FaultCode.BAD_PLACE),
    ],
)
def test_refused_command_changes_nothing(session, before, command, reason):
    for earlier in before:
        session.execute(earlier)
    frame, scenario = session.frame(), session.scenario
    assert refusal(session, command).reason is reason
    assert (session.frame(), session.scenario) == (frame, scenario)


def test_refusal_names_the_limits(session):
    refused = refusal(session, do.ChangeAircraft("a2", speed=5))
    assert (refused.least, refused.most) == (14, 36)


# --- правки ---
EDITS = [
    do.AddAircraft(Kind.PLANE, 500, 0, course=90),
    do.AddObstacle(ObstacleKind.ZONE, 0, 0),
    do.ChangeAircraft("a1", speed=9, name="Розвідник"),
    do.ChangeAircraft("a1", at_end=AtEnd.HOVER),
    do.SetRoute("a1", (Waypoint(10, 20, 60),)),
    do.SetRoute("a2", ()),
    do.ChangeObstacle("o3", x=5, top=70),
    do.Copy("a1"),
    do.Copy("o3"),
    do.Remove("a1"),
    do.Remove("o3"),
    do.SetMinAltitude(altitude=70),
    do.SetMinAltitude("d1", 80),
    do.SetControl(Control.ACT),
]
MOVE = do.MoveAircraft("a1", x=50, y=60, altitude=70, course=80)


def names(command):
    return command.type


@pytest.mark.parametrize("command", [*EDITS, MOVE], ids=names)
def test_every_edit_can_be_undone_and_returned(session, command):
    before, frame = session.scenario, session.frame()
    session.execute(command)
    after, frame_after = session.scenario, session.frame()
    assert after != before
    session.execute(do.Undo())
    assert (session.scenario, session.frame()) == (before, frame)
    session.execute(do.Redo())
    assert (session.scenario, session.frame()) == (after, frame_after)


@pytest.mark.parametrize("command", [*EDITS, MOVE], ids=names)
def test_every_edit_on_pause_can_be_undone_and_returned(session, command):
    fly(session, 7.35)
    session.execute(do.Pause())
    before, frame = session.scenario, session.frame()
    expected = places(fly(session, 12))
    session.execute(do.Rewind(7.35))
    session.execute(command)
    after, frame_after = session.scenario, session.frame()
    session.execute(do.Undo())
    assert (session.scenario, session.frame().aircraft) == (before, frame.aircraft)
    session.execute(do.Redo())
    assert (session.scenario, session.frame().aircraft) == (after, frame_after.aircraft)
    session.execute(do.Undo())
    assert places(fly(session, 12)) == expected  # і летить далі так, ніби правки не було


@pytest.mark.parametrize("command", EDITS, ids=names)
def test_start_and_stop_keep_the_scenario_with_edits_made_on_pause(session, command):
    fly(session, 5)
    session.execute(do.Pause())
    session.execute(command)
    edited = session.scenario
    fly(session, 5)
    session.execute(do.Stop())
    assert session.scenario == edited
    fresh = Session(edited, CITY)
    assert session.frame().aircraft == fresh.frame().aircraft
    assert places(fly(session, 15)) == places(fly(fresh, 15))


@pytest.mark.parametrize("command", EDITS, ids=names)
def test_scenario_edit_can_be_undone_after_the_flight_went_on(session, command):
    before = session.scenario
    fly(session, 5)
    session.execute(do.Pause())
    session.execute(command)
    fly(session, 5)
    session.execute(do.Pause())
    session.execute(do.Undo())
    assert session.scenario == before
    assert session.frame().time == 10
    session.execute(do.Stop())
    assert session.frame().aircraft == Session(before, CITY).frame().aircraft


def test_aircraft_moved_on_pause_returns_to_its_start(session):
    start, scenario = one(session), session.scenario
    fly(session, 5)
    session.execute(do.Pause())
    session.execute(MOVE)
    moved = one(session)
    assert (moved.x, moved.y, moved.altitude, moved.course) == (50, 60, 70, 80)
    assert session.scenario == scenario
    session.execute(do.Stop())
    assert one(session) == start


def test_moved_aircraft_cannot_be_undone_once_the_flight_went_on(session):
    session.execute(do.ChangeAircraft("a1", speed=9))
    fly(session, 5)
    session.execute(do.Pause())
    session.execute(MOVE)
    fly(session, 1)
    session.execute(do.Pause())
    place = one(session)
    session.execute(do.Undo())  # скасовує швидкість, а не пересування
    assert session.scenario.aircraft[0].speed == 15
    assert (one(session).x, one(session).y) == (place.x, place.y)
    assert refusal(session, do.Undo()).reason is Refusal.NOTHING_TO_UNDO


def test_new_aircraft_starts_where_it_was_put(session):
    fly(session, 5)
    session.execute(do.Pause())
    done = session.execute(do.AddAircraft(Kind.HELICOPTER, 700, 0))
    assert (one(session, done.created).x, one(session, done.created).altitude) == (700, 150)
    fly(session, 2)
    assert one(session, done.created).y == pytest.approx(90)


def test_numbers_and_ids(session):
    created = [session.execute(do.AddAircraft(Kind.QUADCOPTER, x, 0)).created for x in (100, 200)]
    assert [one.number for one in session.scenario.aircraft if one.kind == "quadcopter"] == [1, 2, 3]
    session.execute(do.Remove(created[0]))
    again = session.execute(do.AddAircraft(Kind.QUADCOPTER, 300, 0)).created
    assert session.scenario.aircraft[-1].number == 2  # вільний номер, але об'єкт новий
    assert again not in {*created, "a1", "a2", "o3"}


def test_same_edit_twice_is_one_action(session):
    session.execute(do.ChangeAircraft("a1", speed=9))
    session.execute(do.ChangeAircraft("a1", speed=9))
    session.execute(do.Undo())
    assert refusal(session, do.Undo()).reason is Refusal.NOTHING_TO_UNDO


def test_new_edit_forgets_what_was_undone(session):
    session.execute(EDITS[0])
    session.execute(do.Undo())
    session.execute(EDITS[1])
    assert refusal(session, do.Redo()).reason is Refusal.NOTHING_TO_REDO


def test_control_can_be_switched_in_flight_and_undo_does_not_touch_it(session):
    session.execute(do.ChangeAircraft("a1", speed=9))
    fly(session, 1)
    session.execute(do.SetControl(Control.ACT))
    session.execute(do.Stop())
    session.execute(do.Undo())
    assert (session.scenario.control, session.scenario.aircraft[0].speed) == (Control.ACT, 15)


def test_there_is_always_something_to_undo(session):
    """Перемикач повернули в польоті назад. Скасовувати вже нічого, і кнопка про це знає."""
    speed = session.scenario.aircraft[0].speed
    session.execute(do.ChangeAircraft("a1", speed=9))
    session.execute(do.SetControl(Control.ACT))
    session.execute(do.Start())
    session.execute(do.SetControl(Control.ADVISE))
    session.execute(do.Stop())
    session.execute(do.Undo())
    assert session.scenario.aircraft[0].speed == speed
    assert refusal(session, do.Undo()).reason is Refusal.NOTHING_TO_UNDO
    session.execute(do.Redo())
    assert session.scenario.aircraft[0].speed == 9
    assert refusal(session, do.Redo()).reason is Refusal.NOTHING_TO_REDO


def test_route_of_a_circling_aircraft_shows_the_lap_it_is_on():
    square = (Waypoint(100, 0, 60), Waypoint(100, 100, 60), Waypoint(0, 100, 60), Waypoint(0, 0, 60))
    drone = Aircraft("a1", Kind.QUADCOPTER, 1, Place(0, 0, 60, 90), 20, square, AtEnd.REPEAT)
    session = Session(Scenario((drone,)))
    news = session.execute(do.Start()).updates
    for _ in range(100 * 20):
        for update in news:
            if isinstance(update, Routes):
                ends = update.routes[0].ends
        time = session.frame().time
        assert time <= ends < time + 40  # коло триває близько 25 с
        news = session.advance()


# --- перемотка ---
def test_rewound_flight_is_the_same_flight(session):
    first = fly(session, 30)
    session.execute(do.Rewind(12))
    assert session.frame().state is State.PAUSED
    assert session.frame().aircraft == first[12 * 20 - 1].aircraft
    assert places(fly(session, 18)) == places(first[12 * 20 :])


def test_flight_can_be_scrolled_forward_too(session):
    frames = fly(session, 10.35)
    session.execute(do.Rewind(2))
    assert (session.frame().since, session.frame().till) == (0, 10.35)
    session.execute(do.Rewind(10.35))
    assert session.frame().aircraft == frames[-1].aircraft
    session.execute(do.Rewind(9))
    session.execute(do.Start())  # далі за дев'яту секунду політ уже інший
    assert session.frame().till == 9


def test_edit_after_rewinding_forgets_the_rest(session):
    fly(session, 10)
    session.execute(do.Rewind(4))
    session.execute(do.ChangeAircraft("a1", speed=9))
    assert session.frame().till == 4
    session.execute(do.Rewind(3))
    session.execute(do.Rewind(4))
    assert session.scenario.aircraft[0].speed == 9


def test_rewinding_does_not_undo_edits(session):
    fly(session, 10)
    session.execute(do.Pause())
    session.execute(do.Remove("a2"))
    created = session.execute(do.AddAircraft(Kind.FPV, 0, 0)).created
    scenario = session.scenario
    session.execute(do.Rewind(3))
    assert session.scenario == scenario
    assert [aircraft.id for aircraft in session.frame().aircraft] == ["a1", created]


def test_heights_of_districts_work_once_the_map_is_here():
    """Сцену відкрили без карти міста, а завантажили її посеред польоту: далі нижче 90 м ніхто не літає."""
    scenario = dataclasses.replace(two_drones(), districts={"d1": 90})
    session = Session(scenario)
    fly(session, 5)
    assert one(session).altitude == 60
    session.learn(CITY)
    fly(session, 15)
    assert one(session).altitude >= 90
    session.execute(do.Rewind(3))  # цю мить записано, коли карти ще не було
    fly(session, 15)
    assert one(session).altitude >= 90


def test_undo_does_not_bring_back_a_flight_that_knew_no_districts():
    session = Session(dataclasses.replace(two_drones(), districts={"d1": 90}))
    fly(session, 5)
    session.execute(do.Pause())
    session.execute(do.ChangeAircraft("a1", speed=9))
    session.learn(CITY)
    session.execute(do.Undo())
    fly(session, 15)
    assert one(session).altitude >= 90


def test_only_the_last_hour_is_remembered(session, monkeypatch):
    assert config.REMEMBERED_S == 3600
    monkeypatch.setattr(config, "REMEMBERED_S", 60)  # справжня година рахувалася б 8 секунд
    fly(session, 160)
    frame = session.frame()
    assert (frame.since, frame.till) == (100, 160)
    assert refusal(session, do.Rewind(99)).least == 100
    session.execute(do.Rewind(100))


# --- що бачить сторінка ---
def kinds(updates):
    return [update.type for update in updates]


def test_updates_tell_only_what_changed():
    session = Session(two_drones())
    assert kinds(session.everything()) == ["scene", "routes", "threats", "suggestions", "events", "frame"]
    assert kinds(session.execute(do.Start()).updates) == ["frame"]
    assert session.advance() == []
    assert kinds(session.execute(do.Pause()).updates) == ["frame"]
    assert kinds(session.execute(do.ChangeAircraft("a1", name="Око")).updates) == ["scene", "routes", "frame"]


def test_unsaved_is_what_differs_from_the_file(session):
    def unsaved():
        return next(update for update in session.everything() if isinstance(update, Scene)).unsaved

    assert not unsaved()
    session.execute(do.Remove("a1"))
    assert unsaved()
    session.execute(do.Undo())
    assert not unsaved()
    session.execute(do.Remove("a2"))
    session.saved()
    assert not unsaved()
    session.execute(do.Undo())
    assert unsaved()


def routes(session):
    return next(update for update in session.everything() if isinstance(update, Routes)).routes


def test_shown_path_is_where_the_aircraft_flies(session):
    shown = {route.aircraft: route.points for route in routes(session)}
    flown = {
        (id, frame.time): aircraft for frame in fly(session, 60) for aircraft in frame.aircraft for id in [aircraft.id]
    }
    checked = 0
    for id, points in shown.items():
        for point in points:
            now = flown.get((id, round(point.time, 2)))
            if now:
                assert (now.x, now.y, now.altitude) == pytest.approx((point.x, point.y, point.altitude), abs=0.2)
                checked += 1
    assert checked > 3


def test_route_knows_its_length_and_time():
    session = Session(Scenario())
    id = session.execute(do.AddAircraft(Kind.QUADCOPTER, 0, 0, altitude=60, speed=10)).created
    [straight] = routes(session)
    assert (straight.ends, straight.length) == (None, None)
    session.execute(do.SetRoute(id, (Waypoint(0, 500, 60), Waypoint(0, 1000, 60))))
    [route] = routes(session)
    assert route.length == 1000
    assert route.ends == pytest.approx(101.25)  # 987,5 м на 10 м/с, а на гальмування 12,5 м і 2,5 с
    assert [(passed.point, passed.time) for passed in route.passed] == [(0, 50), (1, 101.25)]
    session.execute(do.ChangeAircraft(id, at_end=AtEnd.BACK))
    assert routes(session)[0].length == pytest.approx(2000, abs=120)
    session.execute(do.ChangeAircraft(id, at_end=AtEnd.REPEAT))
    assert routes(session)[0].length == pytest.approx(2000, abs=120)


@pytest.mark.parametrize("at_end", AtEnd)
@pytest.mark.parametrize("kind", Kind)
def test_route_may_go_nowhere(kind, at_end):
    """Єдина точка там, де апарат і стоїть, лише вище: летіти нікуди, але сцена має лишитися живою."""
    one = Aircraft("a1", kind, 1, Place(0, 0, 60, 90), 30, (Waypoint(0, 0, 90),), at_end)
    session = Session(Scenario((one,)))
    [route] = next(update for update in session.everything() if isinstance(update, Routes)).routes
    assert route.points
    session.execute(do.Start())
    for _ in range(100):
        session.advance()


def test_long_route_is_shown_to_its_end():
    session = Session(Scenario())
    id = session.execute(do.AddAircraft(Kind.WING, 0, 0, altitude=60, speed=20)).created
    session.execute(do.SetRoute(id, (Waypoint(0, 60_000, 60),)))
    session.execute(do.ChangeAircraft(id, at_end=AtEnd.AHEAD))
    assert routes(session)[0].ends == 3000


def test_route_shows_floor_and_obstacles_nearby():
    session = Session(Scenario(), CITY)
    session.execute(do.SetMinAltitude("d1", 80))
    session.execute(do.AddAircraft(Kind.QUADCOPTER, 0, -1500, altitude=60, speed=10))
    near = session.execute(do.AddObstacle(ObstacleKind.TOWER, 50, -500)).created
    session.execute(do.AddObstacle(ObstacleKind.TOWER, 600, 0))
    [route] = routes(session)
    assert [floor.altitude for floor in route.floor] == [30, 80]
    assert route.floor[1].time == pytest.approx(50, abs=0.6)
    [nearby] = route.nearby
    assert (nearby.obstacle, nearby.time, nearby.distance, nearby.away) == (near, 100, 1000, 45)


def test_frame_tells_the_lowest_allowed_altitude():
    session = Session(Scenario(), CITY)
    session.execute(do.SetMinAltitude("d1", 45))
    for x in (0, 5000):
        session.execute(do.AddAircraft(Kind.FPV, x, 0))
    assert [aircraft.min_altitude for aircraft in session.frame().aircraft] == [45, 30]


def test_fifty_aircraft_fly_much_faster_than_real_time():
    import time

    first = two_drones().aircraft[0]
    aircraft = []
    for n in range(50):  # кожен облітає свій трикутник і нікому не заважає
        x, y = n % 7 * 900 - 2700, n // 7 * 900 - 2700
        route = (Waypoint(x + 300, y + 300, 90), Waypoint(x - 300, y + 300, 60), Waypoint(x, y - 300, 110))
        start = Place(x, y, 60, 0)
        aircraft.append(
            dataclasses.replace(first, id=f"a{n}", number=n + 1, start=start, route=route, at_end=AtEnd.REPEAT)
        )
    session = Session(Scenario(tuple(aircraft)), CITY)
    began = time.process_time()
    fly(session, 10)
    assert time.process_time() - began < 10 / 8 * SLOWER  # навіть на ×8 встигає

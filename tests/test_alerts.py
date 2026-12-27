import dataclasses
import math

import pytest
from speed import SLOWER

from omyn.core import config
from omyn.core.alerts import Level, level_of, watch
from omyn.core.encounter import Apart, Encounter, Meeting
from omyn.core.world import Aircraft, Kind, ObstacleKind, Place, Scenario
from omyn.data.demos import CROSSING, DEMOS, DENSE, HEAD_ON
from omyn.session import Events, Session, Threats
from omyn.session import commands as do


def encounter(violation_in, nmac_in=None):
    apart = Apart.of(100, 0)
    return Encounter(
        one="a",
        other="b",
        meeting=Meeting.HEAD_ON,
        size=config.WELL_CLEAR_DRONES,
        now=apart,
        closest=apart,
        closest_in=10,
        x=0,
        y=0,
        altitude=60,
        zones=0.5,
        exposure=0.5,
        closing=20,
        violation_in=violation_in,
        nmac_in=nmac_in,
    )


@pytest.mark.parametrize(
    ("violation_in", "nmac_in", "level"),
    [
        (None, None, Level.CALM),
        (55.1, 60, Level.CALM),
        (55, None, Level.WARNING),
        (25.1, None, Level.WARNING),
        (25, 26, Level.DANGER),
        (0.1, 1, Level.DANGER),
        (0, 3, Level.VIOLATION),
        (0, 0, Level.CRITICAL),
    ],
)
def test_level_is_the_time_left(violation_in, nmac_in, level):
    assert level_of(encounter(violation_in, nmac_in)) is level


def test_every_level_is_higher_than_the_one_before():
    ranks = [level.rank for level in (Level.CALM, Level.WARNING, Level.DANGER, Level.VIOLATION, Level.CRITICAL)]
    assert ranks == sorted(set(ranks))


def levels(times_to_violation):
    """Рівні щочверть секунди, якщо прогноз бачить такий час до порушення."""
    alerts, seen = {}, []
    for number, violation_in in enumerate(times_to_violation):
        alerts = watch(alerts, [encounter(violation_in)], number * config.ALERT_EVERY_S)
        seen.append(alerts["a", "b"].level if alerts else Level.CALM)
    return seen


HELD = round(config.HOLD_S / config.ALERT_EVERY_S)


def test_alert_rises_at_once_and_falls_after_a_while():
    seen = levels([60, 50, 20, *[None] * 30])
    assert seen[:3] == [Level.CALM, Level.WARNING, Level.DANGER]
    assert set(seen[3 : 3 + HELD]) == {Level.DANGER}
    assert set(seen[3 + HELD :]) == {Level.CALM}


def test_alert_does_not_blink():
    """Небезпека то є, то немає: рівень стоїть рівно."""
    assert set(levels([20, 30] * 40)) == {Level.DANGER}
    seen = levels([20, *[50, None] * 40])
    assert set(seen[: HELD + 1]) == {Level.DANGER}
    assert set(seen[HELD + 1 :]) == {Level.WARNING}  # спадає до найбільшої з тих, що ще бачили


# --- п'ять готових сценаріїв, UW-DOC-005 ---
def fly(session, seconds):
    if not session.flying:
        session.execute(do.Start())
    updates = []
    for _ in range(round(seconds / config.STEP_S)):
        updates += session.advance()
    return updates


def last(session, kind):
    return next(update for update in session.everything() if isinstance(update, kind))


def story(scenario, seconds=90):
    """Коли якої тривоги досягла кожна пара."""
    session = Session(scenario)
    fly(session, seconds)
    return {(event.one, event.other, event.level): event.time for event in last(session, Events).events if event.level}


EXPECTED = {  # перша тривога, небезпека, порушення й чи дійшло до критичного зближення
    "head_on": {("wing", "plane"): (11.75, 41.75, 66.75, True)},
    "overtaking": {("quad", "wing"): (3.25, 33.25, 58.25, True)},
    "crossing": {("quad", "heli"): (20.25, 50.25, 75.25, True)},
    "dense": {
        ("quad2", "fpv"): (12.25, 42.25, 67.25, True),
        ("quad1", "fpv"): (12.75, 42.75, 67.75, False),
        ("quad1", "quad2"): (13.25, 43.25, 68.25, True),
        ("quad3", "heli"): (16.25, 46.25, 71.25, False),
    },
    "tower": {("quad", "tower"): (21.25, 51.25, 76.25, True)},
}


@pytest.mark.parametrize("name", DEMOS)
def test_demo_scenario_alerts_in_time(name):
    seen = story(DEMOS[name])
    assert {(one, other) for one, other, _ in seen} == set(EXPECTED[name])
    for pair, (warning, danger, violation, critical) in EXPECTED[name].items():
        assert seen[*pair, Level.WARNING] == warning
        assert seen[*pair, Level.DANGER] == danger
        assert seen[*pair, Level.VIOLATION] == violation
        assert ((*pair, Level.CRITICAL) in seen) == critical


def test_no_false_alarms_when_they_pass_safely():
    wing, plane = HEAD_ON.aircraft
    higher = dataclasses.replace(plane, start=dataclasses.replace(plane.start, altitude=190))
    assert story(dataclasses.replace(HEAD_ON, aircraft=(wing, higher))) == {}


# --- у сесії ---
def test_page_hears_about_threats():
    session = Session(HEAD_ON)
    assert last(session, Threats).threats == ()
    updates = fly(session, 12)
    [threat] = [update for update in updates if isinstance(update, Threats)][-1].threats
    assert (threat.one, threat.other, threat.level, threat.meeting) == ("wing", "plane", "warning", "head_on")
    assert (threat.violation_in, threat.closest_in) == (54.6, 62.7)
    assert (threat.closest.horizontal, threat.closest.vertical) == pytest.approx((60, 20), abs=0.1)
    assert (threat.x, threat.y) == pytest.approx((0, 25 * 74.7), abs=2)
    assert {aircraft.level for aircraft in session.frame().aircraft} == {Level.WARNING}


def test_most_dangerous_threat_is_the_first():
    session = Session(DENSE)
    fly(session, 45)
    levels = [threat.level.rank for threat in last(session, Threats).threats]
    assert levels == sorted(levels, reverse=True)
    assert len(levels) == 4


def test_nothing_is_said_before_the_start():
    near = dataclasses.replace(CROSSING, aircraft=(CROSSING.aircraft[0],))
    session = Session(near)
    session.execute(do.AddObstacle(ObstacleKind.TOWER, 0, 200))
    assert last(session, Threats).threats == ()
    updates = session.execute(do.Start()).updates
    assert [update.type for update in updates] == ["threats", "suggestions", "events", "frame"]


def test_edit_on_pause_is_judged_at_once():
    session = Session(HEAD_ON)
    fly(session, 45)
    session.execute(do.Pause())
    session.execute(do.MoveAircraft("wing", x=3000))
    assert last(session, Threats).threats == ()  # без утримання: небезпеку прибрала людина
    session.execute(do.Undo())
    assert last(session, Threats).threats[0].level is Level.DANGER
    session.execute(do.Remove("plane"))
    assert last(session, Threats).threats == ()
    session.execute(do.AddObstacle(ObstacleKind.TOWER, 0, 25 * 45 + 100))
    assert [threat.level for threat in last(session, Threats).threats] == [Level.DANGER]


def test_rewound_flight_has_the_same_alerts():
    session = Session(HEAD_ON)
    fly(session, 88)
    session.execute(do.Rewind(0))
    seen = {}
    for second in range(1, 89):
        fly(session, 1)
        seen[second] = last(session, Threats), last(session, Events)
    for second in (86, 70, 43, 5):
        session.execute(do.Rewind(second))
        assert (last(session, Threats), last(session, Events)) == seen[second]


def test_alert_is_held_even_when_they_fly_apart_fast():
    """Лоб у лоб розлітаються так, що за дві секунди вже далеко. Тривога однаково тримається, скільки обіцяно."""
    one = Aircraft("a", Kind.QUADCOPTER, 1, Place(0, 0, 60, 0), 20)
    other = Aircraft("b", Kind.QUADCOPTER, 2, Place(20, 1200, 60, 180), 20)
    session = Session(Scenario((one, other)))
    fly(session, 45)
    [*_, clear] = last(session, Events).events
    out = (1200 + math.sqrt(config.WELL_CLEAR_DRONES.radius**2 - 20**2)) / 40  # тоді виходять із зони
    assert clear.code == "clear"
    assert clear.time == pytest.approx(out + config.HOLD_S, abs=2 * config.ALERT_EVERY_S)


def test_crowd_flies_faster_than_real_time():
    """50 апаратів серед 100 веж: загрози майже в усіх, і кожному потрібна порада."""
    import time

    session = Session(DENSE)
    for number in range(43):
        kind = list(Kind)[number % 5]
        session.execute(do.AddAircraft(kind, -2000 + 100 * number, 2000 - 70 * number, course=number * 40))
    for number in range(100):
        session.execute(do.AddObstacle(ObstacleKind.TOWER, -2000 + 40 * number, (number * 617) % 4000 - 2000))
    began = time.process_time()
    fly(session, 3)
    assert time.process_time() - began < 3 * SLOWER

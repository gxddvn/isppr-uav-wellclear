"""Ризик має зростати разом із небезпекою. Випадки — з таблиці старої програми, research/risk-model-v0."""

import itertools

import pytest

from omyn.core import motion
from omyn.core.encounter import encounters
from omyn.core.risk import ReasonCode, assess
from omyn.core.world import NO_DISTRICTS, Aircraft, Ground, Kind, Obstacle, ObstacleKind, Place, Scenario
from omyn.data.demos import DEMOS, HEAD_ON
from omyn.session import Session, Threats
from omyn.session import commands as do


def risk(*others, speed=25.0, altitude=60.0):
    """Найбільший ризик для дрона-крила, який летить на північ із точки (0, 0)."""
    wing = Aircraft("w", Kind.WING, 1, Place(0, 0, altitude, 0), speed)
    aircraft = (wing, *(one for one in others if isinstance(one, Aircraft)))
    obstacles = tuple(one for one in others if isinstance(one, Obstacle))
    scenario = Scenario(aircraft, obstacles, min_altitude=0)
    found = encounters(motion.begin(scenario, Ground(scenario, NO_DISTRICTS)), obstacles)
    return max((assess(one).value for one in found), default=0.0)


def plane(x, y, course, altitude=60.0, speed=50.0, id="p"):
    return Aircraft(id, Kind.PLANE, 1, Place(x, y, altitude, course), speed)


def rises(values):
    return all(a < b for a, b in itertools.pairwise(values))


def test_closer_is_riskier():
    assert rises([risk(plane(0, y, 180)) for y in (6000, 5000, 4000, 3000, 2000, 1000, 100)])


def test_smaller_miss_is_riskier():
    assert rises([risk(plane(x, 3000, 180)) for x in (1500, 1000, 600, 300, 100, 0)])


def test_height_matters_at_any_distance():
    """У старій формулі 20 і 80 м різниці були однакові."""
    assert rises([risk(plane(0, 3000, 180, altitude)) for altitude in (210, 140, 110, 80, 60)])


def test_faster_closing_is_riskier():
    """Та сама відстань і той самий час до зустрічі."""
    assert rises([risk(plane(0, 40 * (25 + speed), 180, speed=speed)) for speed in (30, 45, 60)])


def test_approaching_is_riskier_than_leaving():
    """У старій формулі зустрічний, попутний і той, що летить геть, мали той самий ризик."""
    towards, same_way, away = (
        risk(one) for one in (plane(0, 700, 180), plane(0, 700, 0, speed=27), plane(0, -700, 180))
    )
    assert towards > 0.8
    assert towards > 1.5 * max(same_way, away)
    crossing_towards, crossing_away = risk(plane(1400, 700, 270)), risk(plane(1400, 700, 90))
    assert crossing_towards > 3 * crossing_away


def test_far_aircraft_do_not_lower_the_risk():
    near = plane(0, 2000, 180)
    alone = risk(near)
    for count in (1, 3, 5):
        far = [plane(50_000 + 1000 * n, 0, 90, id=f"far{n}") for n in range(count)]
        assert risk(near, *far) == alone


def test_tower_on_the_way_is_a_risk():
    towers = [risk(Obstacle("t", ObstacleKind.TOWER, 1, 0, y, 100, 5)) for y in (2000, 1000, 500, 100)]
    assert rises(towers) and towers[-1] > 0.7
    assert risk(Obstacle("t", ObstacleKind.TOWER, 1, 0, -100, 100, 5)) < 0.1


def test_risk_is_smooth():
    """Стрибків, як колись на межі червоної зони, немає."""
    values = [risk(plane(20, y, 180)) for y in range(200, 6500, 25)]
    assert max(abs(a - b) for a, b in itertools.pairwise(values)) < 0.02
    values = [risk(plane(x, 2500, 180)) for x in range(0, 1500, 10)]
    assert max(abs(a - b) for a, b in itertools.pairwise(values)) < 0.02


@pytest.mark.parametrize("scenario", DEMOS.values(), ids=DEMOS)
def test_risk_is_between_zero_and_one_and_explained(scenario):
    flight = motion.begin(scenario, ground := Ground(scenario, NO_DISTRICTS))
    seen = []
    for _ in range(1800):
        flight = motion.advance(flight, ground)
        if flight.step % 40 == 0:
            for found in encounters(flight, scenario.obstacles):
                risk = assess(found)
                assert 0 <= risk.value <= 1
                assert len({reason.code for reason in risk.reasons}) == 3
                assert [reason.weight for reason in risk.reasons] == sorted(
                    (reason.weight for reason in risk.reasons), reverse=True
                )
                seen.append(risk.value)
    assert max(seen) > 0.7


def test_reasons_say_what_is_dangerous():
    session = Session(HEAD_ON)
    session.execute(do.Start())
    for _ in range(20 * 50):
        session.advance()
    threats = next(update for update in session.everything() if isinstance(update, Threats))
    [threat] = threats.threats
    assert threats.risk == threat.risk > 0.6
    reasons = {reason.code: reason.value for reason in threat.reasons}
    assert reasons == {ReasonCode.HORIZONTAL: 60, ReasonCode.VERTICAL: 20, ReasonCode.TIME: 16.6}

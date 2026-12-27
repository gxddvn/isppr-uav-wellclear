import dataclasses
import math
import subprocess
import sys

import numpy as np
import pytest

from omyn.core import config
from omyn.core.world import (
    DRONES,
    LIMITS,
    Aircraft,
    AtEnd,
    City,
    District,
    Districts,
    FaultCode,
    Ground,
    Kind,
    Obstacle,
    ObstacleKind,
    Place,
    Scenario,
    Waypoint,
    find_fault,
)

HERE = Place(x=0, y=0, altitude=60, course=0)


def square(x, y, half):
    return ((x - half, y - half), (x + half, y - half), (x + half, y + half), (x - half, y + half))


DOWNTOWN = District("relation/1", "Центр", (square(0, 0, 1000), square(300, 300, 120)))  # друге — дірка
SUBURB = District("relation/2", "Околиця", (square(2500, 0, 1500),))


# --- типи ---
def test_scenario_cannot_be_changed():
    scenario = Scenario(aircraft=(Aircraft("a1", Kind.WING, 1, HERE, speed=22),))
    with pytest.raises(dataclasses.FrozenInstanceError):
        scenario.control = "act"
    with pytest.raises(dataclasses.FrozenInstanceError):
        scenario.aircraft[0].start.x = 5


def test_every_kind_has_sensible_limits():
    assert set(LIMITS) == set(Kind)
    for limits in LIMITS.values():
        assert 0 <= limits.slowest < limits.usual <= limits.fastest
        assert min(limits.climb, limits.descent, limits.turn, limits.push) > 0


def test_who_hovers_and_who_is_a_drone():
    def kinds(wanted):
        return {kind for kind in Kind if wanted(Aircraft("a", kind, 1, HERE, speed=30))}

    assert kinds(lambda one: one.can_hover) == {Kind.QUADCOPTER, Kind.FPV, Kind.HELICOPTER}
    assert kinds(lambda one: one.is_drone) == DRONES == {Kind.QUADCOPTER, Kind.FPV, Kind.WING}


def test_core_needs_neither_window_nor_files():
    """У ядрі немає ні Qt, ні рендера, ні pydantic: лише Python і numpy."""
    code = (
        "import sys, importlib, pkgutil, omyn.core;"
        "[importlib.import_module(m.name) for m in pkgutil.walk_packages(omyn.core.__path__, 'omyn.core.')];"
        "assert not {'PySide6', 'pydantic', 'omyn.data', 'omyn.desktop'} & set(sys.modules)"
    )
    subprocess.run([sys.executable, "-c", code], check=True)


# --- правила ---
def drone(**changes):
    return dataclasses.replace(Aircraft("a1", Kind.QUADCOPTER, 1, HERE, speed=15), **changes)


def tower(**changes):
    return dataclasses.replace(Obstacle("o1", ObstacleKind.TOWER, 1, x=100, y=0, top=80, radius=5), **changes)


def test_ordinary_scenario_is_fine():
    route = (Waypoint(100, 0, 120), Waypoint(100, 500, 80, speed=12))
    assert find_fault(Scenario()) is None
    assert find_fault(Scenario((drone(route=route, at_end=AtEnd.HOVER),), (tower(),), City("c", "К", (50, 30)))) is None


@pytest.mark.parametrize(
    ("scenario", "code"),
    [
        (Scenario((drone(speed=22),)), FaultCode.BAD_SPEED),
        (Scenario((drone(speed=math.nan),)), FaultCode.BAD_SPEED),
        (Scenario((drone(kind=Kind.WING, speed=5),)), FaultCode.BAD_SPEED),
        (Scenario((drone(speed=0, route=(Waypoint(9, 9, 60),)),)), FaultCode.BAD_SPEED),
        (Scenario((drone(route=(Waypoint(9, 9, 60, speed=99),)),)), FaultCode.BAD_SPEED),
        (Scenario((drone(start=Place(0, 0, -1, 0)),)), FaultCode.BAD_ALTITUDE),
        (Scenario((drone(start=Place(math.inf, 0, 60, 0)),)), FaultCode.BAD_PLACE),
        (Scenario((drone(start=Place(0, 0, 60, math.nan)),)), FaultCode.BAD_PLACE),
        (Scenario((drone(route=(Waypoint(math.nan, 0, 60),)),)), FaultCode.BAD_PLACE),
        (Scenario((drone(kind=Kind.WING, speed=22, at_end=AtEnd.HOVER),)), FaultCode.CANNOT_HOVER),
        (Scenario((drone(), drone())), FaultCode.SAME_ID),
        (Scenario((drone(),), (tower(id="a1"),)), FaultCode.SAME_ID),
        (Scenario(obstacles=(tower(radius=0),)), FaultCode.BAD_SIZE),
        (Scenario(obstacles=(tower(bottom=90),)), FaultCode.BAD_SIZE),
        (Scenario(min_altitude=-5), FaultCode.BAD_ALTITUDE),
        (Scenario(districts={"relation/1": math.nan}), FaultCode.BAD_ALTITUDE),
        (Scenario(tuple(drone(id=str(n)) for n in range(config.MOST_AIRCRAFT + 1))), FaultCode.TOO_MANY),
        (Scenario((drone(route=(Waypoint(0, 9, 60),) * (config.MOST_POINTS + 1)),)), FaultCode.TOO_MANY),
    ],
)
def test_impossible_scenario_has_a_reason(scenario, code):
    assert find_fault(scenario).code is code


def test_fault_names_the_object_and_its_limits():
    fault = find_fault(Scenario((drone(), drone(id="a2", speed=40))))
    assert (fault.id, fault.least, fault.most) == ("a2", 0, 21)


# --- райони ---
def names_at(districts, *points):
    x, y = np.array(points, dtype=float).T
    return [districts.all[number].name if number >= 0 else None for number in districts.at(x, y)]


def test_point_belongs_to_the_district_it_is_drawn_in():
    districts = Districts((DOWNTOWN, SUBURB))
    assert names_at(districts, (0, 0), (-999, 999), (2500, 0), (1001, 0)) == ["Центр", "Центр", "Околиця", "Околиця"]
    assert names_at(districts, (-1001, 0), (0, 5000), (9999, 0)) == [None, None, None]


def test_hole_in_a_district_is_not_the_district():
    assert names_at(Districts((DOWNTOWN,)), (300, 300), (300, 175), (419, 300), (421, 300)) == [
        None,
        "Центр",
        None,
        "Центр",
    ]


def test_fast_search_agrees_with_the_exact_one():
    """Межа навскоси через клітинки: тут швидка й точна відповіді розійшлися б найперше."""
    star = tuple(
        (r * math.cos(a), r * math.sin(a)) for a, r in zip(np.arange(24) * math.pi / 12, [900, 350] * 12, strict=True)
    )
    districts = Districts((District("s", "Зірка", (star,)), SUBURB))
    x, y = np.random.default_rng(1).uniform(-1500, 4500, (2, 20_000))
    assert np.array_equal(districts.at(x, y), districts._exactly(x, y))
    assert set(districts.at(x, y)) == {-1, 0, 1}


def test_min_altitude_is_the_one_of_the_district():
    scenario = Scenario(min_altitude=30, districts={"relation/1": 45})
    ground = Ground(scenario, Districts((DOWNTOWN, SUBURB)))
    x = np.array([0.0, 2500.0, 99_999.0])
    assert ground.min_altitude(x, np.zeros(3)).tolist() == [45, 30, 30]


def test_without_districts_one_height_for_the_whole_map():
    assert Ground(Scenario(min_altitude=25), Districts()).min_altitude(np.zeros(2), np.zeros(2)).tolist() == [25, 25]

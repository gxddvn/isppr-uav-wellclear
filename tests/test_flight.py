"""Політ від «Старту» до «Стопу»: що він міняє на сцені й що повертає назад."""

import copy

import pytest

from tests.world import MANEUVERS, World, plane, uav


def state(world):
    """Геть усе, що є в об'єктах, навіть поля, про які flight_state забув."""
    return copy.deepcopy([vars(o) for o in world.objects])


# --- «Стоп» ---
@pytest.mark.parametrize("plane_at, decided_by", [(400, "оператор"), (60, "програма")])
@pytest.mark.parametrize("operator", MANEUVERS)
def test_stop_returns_everything_as_it_was(operator, plane_at, decided_by):
    world = World([uav(), plane(x=10, y=58, z=plane_at)])
    world.add("Cylinder", x=80, z=300)
    before = state(world)
    assert any(decision.startswith(decided_by) for decision in world.fly(operator)["decisions"])
    assert state(world) != before
    world.stop()
    assert state(world) == before


def test_stop_returns_a_model_that_was_added_and_never_edited():
    world = World([uav()])
    added = world.flight.add("Obstacle")
    added.position[:] = 500.0, 60.0, 700.0
    added.speed, added.altitude = 100.0, 60.0
    world.start()
    for _ in range(100):
        world.step()
    world.stop()
    assert (added.position, added.altitude) == ([500, 60, 700], 60)


def test_new_model_does_not_get_the_place_of_a_deleted_one():
    world = World([uav(), plane(x=300, z=2000)])
    world.start()
    world.stop()
    del world.objects[1]
    added = world.flight.add("Obstacle")
    assert added.name == "Plane #1"
    added.position[:] = -900.0, 60.0, 0.0
    added.speed, added.altitude = 100.0, 60.0
    world.start()
    world.step()
    world.stop()
    assert added.position == [-900, 60, 0]


def test_start_after_a_pause_continues_the_same_flight():
    paused, whole = World([uav(), plane(y=60, z=400)]), World([uav(), plane(y=60, z=400)])
    for world in (paused, whole):
        world.start()
        for _ in range(10):
            world.step("Спуск")
    assert paused.uav.target_altitude < paused.uav.altitude  # спуск іще не закінчено
    paused.start()  # «Пауза», а потім знову «Старт»
    for world in (paused, whole):
        for _ in range(60):
            world.step("Спуск")
    assert state(paused) == state(whole)
    paused.stop()
    assert paused.uav.position == [0, 50, 0]


def test_stop_without_a_flight_changes_nothing():
    world = World([uav()])
    world.start()
    world.stop()
    world.uav.position[0] = 25.0  # після «Стопу» БПЛА перетягнули
    world.stop()
    assert world.uav.position[0] == 25

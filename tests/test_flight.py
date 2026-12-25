"""Політ від «Старту» до «Стопу»: що він міняє на сцені й що повертає назад."""

import copy

import pytest

from core.features import FEATURES
from tests.golden import load_scenarios, objects_of
from tests.world import MANEUVERS, World, plane, uav


def state(world):
    """Геть усе, що є в об'єктах, навіть поля, про які flight_state забув."""
    return copy.deepcopy([vars(o) for o in world.objects])


# --- «Стоп» ---
@pytest.mark.parametrize("plane_at", [400, 150])
@pytest.mark.parametrize("operator", [*MANEUVERS, None])  # None — оператор мовчить, маневрує програма
def test_stop_returns_everything_as_it_was(operator, plane_at):
    world = World([uav(), plane(x=10, y=58, z=plane_at)], control="act")
    world.add("Cylinder", x=80, z=300)
    before = state(world)
    decided_by = "оператор" if operator else "програма"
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


# --- повернення на маршрут ---
def fly_with_advice(world, seconds):
    """Оператор щоразу бере першу пораду. Повертає найменшу відстань і скільки разів його питали."""
    asked = []

    def first(uav, options):
        asked.append(uav.name)
        return options[0]

    world.start()
    closest = world.distance()
    for _ in range(round(seconds / 0.05)):
        world.flight.step(first)
        closest = min(closest, world.distance())
    return closest, len(asked)


def on_route(uav, x=0.0, altitude=50.0):
    return (uav.position[0], uav.altitude, uav.course) == (pytest.approx(x, abs=1e-6), altitude, uav.rotation[1])


def test_uav_returns_to_its_altitude_and_route():
    for operator in MANEUVERS:
        world = World([uav(), plane(x=10, y=58, z=400)])
        world.fly(operator)
        for _ in range(300):
            world.step(operator)
        assert on_route(world.uav), operator


def test_uav_returns_after_the_maneuver_of_the_program():
    world = World([uav(), plane(z=150)], control="act")
    assert "програма: Вправо" in world.fly(None)["decisions"]
    for _ in range(400):
        world.step(None)
    assert on_route(world.uav)


@pytest.mark.parametrize("kind", ["Cylinder", "Sphere"])
def test_uav_flies_around_an_obstacle_and_returns(kind):
    world = World([uav()])
    obstacle = world.add(kind, z=400)
    closest, asked = fly_with_advice(world, 25)
    assert closest > 90  # поза жовтою зоною весь час, і коли повертався
    assert asked == 1
    assert on_route(world.uav)
    assert world.uav.position[2] > obstacle.position[2]


def test_uav_overtakes_a_slower_plane_and_only_then_returns():
    """Повернутися раніше означало б знову його наздоганяти."""
    world = World([uav(), plane(x=5, z=200, course=0, speed=80)])
    closest, asked = fly_with_advice(world, 40)
    assert closest > 90
    assert asked == 1
    assert on_route(world.uav)
    assert world.uav.position[2] > world.others[0].position[2]


@pytest.mark.parametrize("title", load_scenarios())
def test_return_does_not_bring_the_uav_closer_than_the_maneuver(title):
    objects = objects_of(load_scenarios()[title])
    staying, returning = World(objects), World(objects)
    staying.flight._head_back = lambda uav: None
    kept, _ = fly_with_advice(staying, 30)
    closest, asked = fly_with_advice(returning, 30)
    assert closest == pytest.approx(kept, abs=0.02)
    assert asked == 1
    assert returning.uav.mode == "route"


def test_two_uavs_pass_each_other_and_both_stay_on_their_routes():
    world = World([uav(), uav(x=5, z=600, course=180, name="UAV #2")])
    closest, _ = fly_with_advice(world, 30)
    assert closest > 90
    assert all(on_route(u, x) for u, x in zip(world.flight.uavs, (0, 5), strict=True))


def test_forecast_knows_about_the_turn_back_to_the_route():
    """Прогноз повернення — той самий шлях, яким БПЛА потім і летить: до маршруту, а далі вздовж нього."""
    world = World([uav(), plane(z=400)])
    world.start()
    while world.uav.mode != "return":
        world.step("Вліво")
    forecast = world.flight.forecast(world.uav)
    for _ in range(200):
        world.step("Вліво")
    assert world.uav.mode == "route"
    assert world.uav.position == pytest.approx(forecast[200].tolist())


@pytest.mark.parametrize("operator", MANEUVERS)
@pytest.mark.parametrize("on_other_courses", [0.62, 0.3])
def test_operator_is_not_asked_again_and_again_about_the_same_plane(operator, on_other_courses):
    """Повільних апаратів мережа боїться більше: тривога є, хоч найближче буде 110 м. Її думка залежить і від курсу."""
    world = World([uav(y=100, course=10, speed=30), plane(x=89, y=100, z=67, course=20, speed=25)])
    world.model.predict_many = lambda rows: [
        0.62 if row[FEATURES.index("course_diff")] < 30 else on_other_courses for row in rows
    ]
    world.start()
    questions = 0
    for _ in range(60 * 20):
        questions += len(world.step(operator))
    assert questions == 1
    assert world.uav.mode == "route"
    assert world.uav.altitude == 100

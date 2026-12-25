"""Крок симуляції не робить зайвої роботи: 50 об'єктів тримають 20 кроків на секунду."""

import random
import time

from PyQt6.QtWidgets import QTextEdit

from app.widgets.console_panel import ConsolePanel
from core import config, kyiv_map, motion
from tests import ui  # noqa: F401  створює QApplication
from tests.world import World, plane, uav


def crowd(uavs=5, planes=35, towers=10, size=1500):
    """Випадкова сцена, щоразу та сама."""
    rnd = random.Random(7)

    def place():
        return {"x": rnd.uniform(-size, size), "z": rnd.uniform(-size, size), "course": rnd.uniform(0, 360)}

    world = World(
        [uav(**place(), y=rnd.uniform(55, 70), name=f"UAV #{i}") for i in range(uavs)]
        + [plane(**place(), y=rnd.uniform(45, 75), name=f"Plane #{i}") for i in range(planes)],
    )
    for _ in range(towers):
        world.add("Cylinder", x=rnd.uniform(-size, size), z=rnd.uniform(-size, size))
    return world


def test_fifty_objects_keep_the_pace():
    world = crowd()
    assert len(world.objects) == 50
    world.start()
    seconds = []
    for _ in range(60):
        begin = time.perf_counter()
        world.flight.step(lambda _, options: options[0])
        seconds.append(time.perf_counter() - begin)
    # запас великий, на Mac крок триває 4 мс: тест має помітити сповільнення в рази, а не завантажений комп'ютер
    assert sorted(seconds)[len(seconds) // 2] < config.STEP_S


def test_forecast_of_every_object_is_made_once_per_step(monkeypatch):
    made = []
    path = motion.path
    monkeypatch.setattr(motion, "path", lambda obj, seconds, *rest: made.append(obj.name) or path(obj, seconds, *rest))
    world = crowd()
    world.start()
    world.flight.step(lambda _, options: None)
    moving = [o.name for o in world.objects if o.moves]
    # прогноз для ризику, один на всіх БПЛА, і ще раз шлях за сам крок
    assert sorted(made) == sorted([o.name for o in world.objects] + moving)


def test_network_is_asked_once_per_uav():
    world = crowd(uavs=3, planes=20, towers=5)
    world.start()
    questions = []
    answer = world.model.predict_many
    world.model.predict_many = lambda rows: questions.append(len(rows)) or answer(rows)
    world.flight.step(lambda _, options: options[0])
    assert questions[:3] == [22, 22, 22]  # про всіх, хто летить: 20 літаків і 2 інші БПЛА


def test_district_borders_are_checked_once_per_place(monkeypatch):
    checked = []
    inside = kyiv_map.point_in_polygon
    monkeypatch.setattr(
        kyiv_map,
        "point_in_polygon",
        lambda x, z, polygon: checked.append((x, z, len(polygon))) or inside(x, z, polygon),
    )
    world = crowd()
    world.start()
    for district in world.flight.kyiv_map.districts:
        district.min_altitude = 100.0  # вище, ніж летять БПЛА: дозволені висоти на шляху доводиться шукати щокроку
    at_start = len(checked)
    for _ in range(3):
        world.flight.step(lambda _, options: options[0])
    assert len(checked) > at_start
    assert len(checked) == len(set(checked))
    places = {(x, z) for x, z, _ in checked}
    assert len(checked) < 3 * len(places)  # районів десять, а перебираємо лише ті, до яких близько


def test_console_keeps_only_the_last_lines():
    console = ConsolePanel()
    for number in range(config.CONSOLE_LINES + 50):
        console.log(f"рядок {number}")
    lines = console.findChild(QTextEdit).toPlainText().split("\n")
    assert len(lines) == config.CONSOLE_LINES
    assert lines[-1] == f"рядок {config.CONSOLE_LINES + 49}"


def test_log_names_only_the_most_dangerous(caplog):
    world = crowd()
    world.start()
    with caplog.at_level("INFO", logger="core.flight"):
        world.flight.step(lambda _, options: options[0])
    [line, *_] = [r.getMessage() for r in caplog.records if "ризик" in r.getMessage()]
    assert line.endswith("і ще 46")
    assert len(line) < 300

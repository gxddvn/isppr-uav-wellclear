"""Записи для сторінки-прев'ю: свіжі, такі самі, як політ у програмі, і в кожному всі розходяться."""

import json
import math
from pathlib import Path

import pytest

from omyn.contract import ChangeSettings, OpenDemo, write_program
from omyn.contract.__main__ import flight
from omyn.contract.recordings import AFTER_RETURN_S, text, unpacked
from omyn.core.world import Control, Scenario
from omyn.data.cities import Cities
from omyn.data.demos import Demo
from omyn.desktop.desk import Desk
from omyn.session import Session, commands


@pytest.fixture(scope="module", params=Demo)
def demo(request) -> Demo:
    return request.param


@pytest.fixture(scope="module")
def saved(demo) -> list[dict]:
    return [json.loads(line) for line in unpacked(flight(demo).read_bytes()).splitlines()]


def same(one: object, other: object) -> bool:
    """
    Те саме, а число може відрізнятися на одиницю в останньому записаному знаку: 2,25 у різних системах заокруглиться то
    до 2,2, то до 2,3.
    """
    if isinstance(one, dict) and isinstance(other, dict):
        return one.keys() == other.keys() and all(same(value, other[key]) for key, value in one.items())
    if isinstance(one, list) and isinstance(other, list):
        return len(one) == len(other) and all(map(same, one, other))
    if isinstance(one, float) and isinstance(other, float):
        signs = max(len(str(value).partition(".")[2]) for value in (one, other))
        return abs(one - other) < 1.5 * 10**-signs
    return one == other


def test_recordings_are_fresh(demo, saved):
    """Змінилося ядро або сценарій — запиши польоти наново: uv run python -m omyn.contract."""
    now = [json.loads(line) for line in text(demo).splitlines()]
    assert len(now) == len(saved), f"запис {demo} застарів"
    for before, after in zip(saved, now, strict=True):
        assert same(before, after), f"запис {demo} застарів: {before['type']}"


def test_stale_recording_is_noticed():
    assert same([{"x": 2.2, "id": "a"}], [{"x": 2.3, "id": "a"}])
    for other in ([{"x": 2.4, "id": "a"}], [{"x": 2.2, "id": "b"}], [{"x": 2.201, "id": "a"}, {}], [{"id": "a"}]):
        assert not same([{"x": 2.2, "id": "a"}], other)


def test_program_flies_the_same(demo, tmp_path):
    """Той самий сценарій, відкритий у програмі з меню: ті самі числа, та сама порада, той самий маневр."""
    desk = Desk(Session(Scenario()), Cities(tmp_path), tmp_path)
    desk.execute(ChangeSettings(control=Control.ACT))
    _, *told = desk.execute(OpenDemo(demo))  # перше — назва проєкту
    told += desk.session.execute(commands.Start()).updates
    recorded = text(demo).splitlines()
    while len(told) < len(recorded):
        told += [*desk.session.advance(), desk.session.frame()]
    assert [write_program(message) for message in told] == recorded


def test_everyone_passes_safely(demo, saved):
    frames = [message for message in saved if message["type"] == "frame"]
    assert frames[0]["state"] == "stopped" and all(frame["state"] == "flying" for frame in frames[1:])
    assert {one["level"] for frame in frames for one in frame["aircraft"]} == {"calm", "warning"}
    assert any(message["type"] == "suggestions" and message["suggestions"] for message in saved)

    [*_, events] = [message["events"] for message in saved if message["type"] == "events"]
    turned = {event["one"] for event in events if event["code"] == "maneuver"}
    assert turned == {event["one"] for event in events if event["code"] == "return"}
    assert all(event["by"] == "program" for event in events if event["code"] == "maneuver")
    assert frames[-1]["time"] == pytest.approx(events[-1]["time"] + AFTER_RETURN_S)

    scenario = saved[0]["scenario"]
    things = {one["id"]: one for one in scenario["obstacles"]}
    for one, other in {(event["one"], event["other"]) for event in events if event["code"] == "threat"}:
        away = [math.dist(place(frame, one, things), place(frame, other, things)) for frame in frames]
        assert away.index(min(away)) < len(away) - 1, f"{one} і {other} ще зближуються, а запис скінчився"


def place(frame: dict, id: str, things: dict[str, dict]) -> tuple[float, float]:
    one = things.get(id) or next(one for one in frame["aircraft"] if one["id"] == id)
    return one["x"], one["y"]


def test_recordings_are_light():
    assert sum(flight(demo).stat().st_size for demo in Demo) < 500_000
    assert {path.name for path in Path(flight(Demo.TOWER)).parent.iterdir()} == {flight(demo).name for demo in Demo}

import json
import threading
import time
from pathlib import Path

import pytest
from openstreetmap import CENTER, TOWN, found_text, map_text, service
from speed import SLOWER

from omyn.contract import Outside
from omyn.contract.samples import two_drones
from omyn.core.world import Aircraft, City, Kind, Place, Scenario
from omyn.data.cities import Cities
from omyn.desktop.desk import Desk, NeedFile
from omyn.desktop.session_thread import Chosen, SessionThread
from omyn.session import Session, Threats
from omyn.session.commands import SetRate, Start


class Page:
    """Сторінка для тесту: надсилає команди й пам'ятає все, що почула."""

    def __init__(self, session: Session, folder: Path) -> None:
        self.choices = []  # що людина вибере в системному вікні
        self.closed = threading.Event()
        self.shown = []  # що програма попросила відкрити поза вікном
        self.heard = []
        self.threads = set()
        self._news = threading.Condition()
        self._number = 0
        desk = Desk(session, Cities(folder), folder)
        self.thread = SessionThread(desk, self._hear, self._choose, self.closed.set, self.shown.append)
        self.thread.start()

    def _choose(self, need: NeedFile, chosen: Chosen) -> None:
        threading.Timer(0.05, chosen, [self.choices.pop(0)]).start()  # відповідь приходить згодом і з іншого потоку

    def _hear(self, text: str) -> None:
        with self._news:
            self.heard.append(json.loads(text))
            self.threads.add(threading.current_thread().name)
            self._news.notify_all()

    def send(self, **command) -> dict:
        """Надсилає команду й чекає на відповідь."""
        self._number += 1
        number = self._number
        self.thread.ask(json.dumps({"number": number, "command": command}))
        return self.wait(lambda message: message.get("number") == number)

    def wait(self, wanted) -> dict:
        with self._news:
            assert self._news.wait_for(lambda: any(map(wanted, self.heard)), timeout=5), "програма мовчить"
            return next(filter(wanted, self.heard))

    def frames(self) -> list[dict]:
        return [message for message in self.heard if message["type"] == "frame"]


@pytest.fixture
def open_page(tmp_path):
    pages = []

    def opened(session: Session) -> Page:
        pages.append(Page(session, tmp_path))
        return pages[-1]

    yield opened
    for page in pages:
        page.thread.finish()
        assert not page.thread.is_alive()


def test_opened_page_gets_everything_and_then_the_answer(open_page):
    page = open_page(Session(two_drones()))
    page.send(type="open")
    assert [message["type"] for message in page.heard] == [
        "hello",
        "settings",
        "cities",
        "project",
        "scene",
        "routes",
        "threats",
        "suggestions",
        "events",
        "frame",
        "reply",
    ]


def test_flight_goes_in_real_time_in_its_own_thread(open_page):
    page = open_page(Session(two_drones()))
    page.send(type="start")
    began = time.monotonic()
    page.wait(lambda message: message.get("time", 0) >= 1)
    assert 0.9 < time.monotonic() - began < 1.6 * SLOWER
    assert page.threads == {"session"}
    steps = [round(frame["time"] / 0.05) for frame in page.frames()]
    assert steps == list(range(len(steps)))  # жодного кроку не пропущено


def places(frames) -> list:
    return [[one["x"] for one in frame["aircraft"]] for frame in frames]


def expected(steps: int) -> list:
    """Той самий політ без потоку."""
    session = Session(two_drones())
    session.execute(Start())
    moments = []
    for _ in range(steps):
        session.advance()
        moments.append([one.x for one in session.frame().aircraft])
    return moments


@pytest.mark.parametrize(("rate", "steps"), [(0.5, 1), (2, 2), (8, 8)])
def test_rate_changes_only_how_fast_it_is_shown(open_page, rate, steps):
    page = open_page(Session(two_drones()))
    page.send(type="set_rate", rate=rate)
    page.send(type="start")
    began, seconds = time.monotonic(), 0.8 * rate
    page.wait(lambda message: message.get("time", 0) >= seconds)
    assert 0.6 < time.monotonic() - began < 1.4 * SLOWER
    frames = page.frames()[2:]  # перші два — відповіді на команди
    assert [frame["time"] for frame in frames[:3]] == pytest.approx([steps * 0.05 * n for n in (1, 2, 3)])
    assert places(frames[:6]) == expected(6 * steps)[steps - 1 :: steps]


def test_slow_program_flies_slower_but_the_same(open_page):
    class Slow(Session):
        def advance(self):
            time.sleep(0.08)
            return super().advance()

    page = open_page(Slow(two_drones()))
    page.send(type="start")
    page.wait(lambda message: message.get("time", 0) >= 0.5)
    page.send(type="pause")
    assert places(page.frames()[1:11]) == expected(10)


def test_nothing_comes_while_paused(open_page):
    page = open_page(Session(two_drones()))
    page.send(type="start")
    page.send(type="pause")
    heard = len(page.heard)
    time.sleep(0.2)
    assert len(page.heard) == heard


def test_refusal_has_a_reason(open_page):
    page = open_page(Session(two_drones()))
    assert page.send(type="pause")["refused"] == "not_flying"
    refused = page.send(type="change_aircraft", id="a1", speed=100)
    assert (refused["refused"], refused["least"], refused["most"]) == ("bad_speed", 0.5, 21)


def test_settings_are_changed_in_flight(open_page):
    page = open_page(Session(two_drones()))
    page.send(type="start")
    assert page.send(type="change_settings", theme="blue")["refused"] is None
    [settings] = [message for message in page.heard if message["type"] == "settings"]
    assert settings["theme"] == "blue" and page.frames()[-1]["state"] == "flying"
    assert page.send(type="remove_city", id="relation/421866")["refused"] == "city_in_use"


def test_flight_goes_on_while_a_file_is_chosen(open_page, tmp_path):
    page = open_page(Session(two_drones()))
    page.send(type="start")
    page.choices = [None, tmp_path / "сцена.omyn", tmp_path / "немає.omyn"]
    frames = len(page.frames())
    assert page.send(type="save_file")["refused"] == "not_chosen"
    assert page.send(type="save_file")["refused"] is None
    assert [message["name"] for message in page.heard if message["type"] == "project"] == ["сцена"]
    assert page.send(type="open_file")["refused"] == "cannot_read"
    assert page.frames()[-1]["state"] == "flying" and len(page.frames()) > frames
    assert page.threads == {"session"}


def test_program_closes_only_when_nothing_is_lost(open_page):
    page = open_page(Session(two_drones()))
    page.send(type="add_aircraft", kind="fpv", x=10, y=20)
    assert page.send(type="leave")["refused"] == "unsaved" and not page.closed.is_set()
    page.send(type="leave", lose=True)
    assert page.closed.wait(1)


def test_licenses_and_code_are_shown_outside(open_page):
    page = open_page(Session(Scenario()))
    assert page.send(type="open_outside", what="licenses")["refused"] is None
    assert page.send(type="open_outside", what="code")["refused"] is None
    assert page.shown == [Outside.LICENSES, Outside.CODE]
    page.thread.ask('{"number": 9, "command": {"type": "open_outside", "what": "file:///etc"}}')
    page.wait(lambda message: message.get("code") == "bad_message")
    assert len(page.shown) == 2, "сторінка просить лише за назвою, а не за адресою"


def test_new_object_comes_with_its_id(open_page):
    page = open_page(Session(two_drones()))
    created = page.send(type="add_aircraft", kind="fpv", x=10, y=20)["created"]
    [scene] = [message for message in page.heard if message["type"] == "scene"]
    assert created in [one["id"] for one in scene["scenario"]["aircraft"]]


def test_nonsense_does_not_stop_the_program(open_page):
    page = open_page(Session(two_drones()))
    page.thread.ask("не json")
    page.wait(lambda message: message.get("code") == "bad_message")
    assert page.send(type="start")["refused"] is None


def test_error_in_the_program_pauses_the_flight(open_page):
    class Broken(Session):
        def advance(self):
            if self._now.flight.step == 3:
                raise ZeroDivisionError
            return super().advance()

    page = open_page(Broken(two_drones()))
    page.send(type="start")
    page.wait(lambda message: message.get("code") == "internal")
    page.wait(lambda message: message.get("state") == "paused")
    assert page.send(type="stop")["refused"] is None  # програма жива


def test_news_told_before_an_error_is_not_lost(open_page):
    """На ×8 за раз робимо вісім кроків. Зламався третій — новини перших двох сторінка вже має."""

    class Broken(Session):
        def advance(self):
            step = self._now.flight.step
            if step == 2:
                raise ZeroDivisionError
            return [*super().advance(), Threats((), risk=step + 0.5)]

    session = Broken(two_drones())
    session.execute(SetRate(8))
    page = open_page(session)
    page.send(type="start")
    page.wait(lambda message: message.get("code") == "internal")
    assert [message["risk"] for message in page.heard if message["type"] == "threats"][-2:] == [0.5, 1.5]


def test_error_while_telling_does_not_stop_the_program(open_page):
    class Broken(Session):
        def everything(self):
            raise ZeroDivisionError

    page = open_page(Broken(two_drones()))
    assert page.send(type="open")["refused"] == "internal"
    assert page.send(type="start")["refused"] is None


def test_command_that_broke_the_program_still_gets_its_answer(open_page):
    class Broken(Session):
        def execute(self, command):
            if command.type == "undo":
                raise ZeroDivisionError
            return super().execute(command)

    page = open_page(Broken(two_drones()))
    page.send(type="start")
    assert page.send(type="undo")["refused"] == "internal"
    assert page.frames()[-1]["state"] == "paused"
    assert page.send(type="start")["refused"] is None


# --- місто з інтернету ---
@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setattr("omyn.data.cities.service.REST_S", 0.01)
    with service() as server:
        addresses = {"search": server.address, "map": server.address}
        (tmp_path / "settings.json").write_text(json.dumps({"services": addresses}), encoding="utf-8")
        yield server


def finished(message) -> bool:
    return message["type"] == "download" and message["stage"] is None


def test_city_is_found_loaded_and_opened(open_page, server):
    page = open_page(Session(two_drones()))
    server.body, server.found = map_text(TOWN), found_text(("Містечко", "Область"))
    assert page.send(type="find_city", text="Містечко")["refused"] is None
    found = page.wait(lambda message: message["type"] == "found")
    assert found["places"] == [{"id": "relation/7", "name": "Містечко", "region": "Область, Україна"}]

    assert page.send(type="new_scene", city="relation/7")["refused"] == "no_such_city"  # карти ще немає
    assert page.send(type="download_city", id="relation/7")["refused"] is None
    assert page.wait(finished)["problem"] is None
    cities = [message for message in page.heard if message["type"] == "cities"][-1]
    assert "relation/7" in [city["id"] for city in cities["cities"]]

    assert page.send(type="new_scene", city="relation/7", lose=True)["refused"] is None
    scene = [message for message in page.heard if message["type"] == "scene"][-1]
    assert scene["scenario"]["city"]["id"] == "relation/7"
    assert scene["scenario"]["aircraft"] == []


def test_unknown_city_is_not_loaded(open_page, server):
    page = open_page(Session(two_drones()))
    assert page.send(type="download_city", id="relation/7")["refused"] == "no_such_city"
    assert server.asked == []


def test_no_internet_is_told(open_page, tmp_path):
    nowhere = "http://127.0.0.1:9/"
    services = {"services": {"search": nowhere, "map": nowhere}}
    (tmp_path / "settings.json").write_text(json.dumps(services), encoding="utf-8")
    page = open_page(Session(two_drones()))
    page.send(type="find_city", text="Містечко")
    found = page.wait(lambda message: message["type"] == "found")
    assert (found["text"], found["problem"]) == ("Містечко", "no_internet")


@pytest.mark.parametrize("flying", [False, True])
def test_map_loaded_for_the_open_scene(open_page, server, flying):
    """Проєкт відкрили без карти його міста. Її завантажили — і висоти районів діють, а правки нікуди не поділися."""
    server.body = map_text(TOWN)
    drone = Aircraft("a1", Kind.QUADCOPTER, 1, Place(-500, 500, 30, 90), speed=10)
    town = City("relation/7", "Містечко", CENTER)
    scenario = Scenario((drone,), city=town, min_altitude=20, districts={"relation/31": 70})
    page = open_page(Session(scenario))
    page.send(type="change_aircraft", id="a1", speed=5)
    if flying:
        page.send(type="start")
    page.send(type="download_city", id="relation/7")
    assert page.wait(finished)["problem"] is None
    project = [message for message in page.heard if message["type"] == "project"][-1]
    assert (project["scene"], [one["id"] for one in project["districts"]]) == (0, ["relation/31", "relation/32"])
    page.send(type="pause" if flying else "step")
    assert page.frames()[-1]["aircraft"][0]["min_altitude"] == 70
    [route] = [message for message in page.heard if message["type"] == "routes"][-1]["routes"]
    assert max(point["altitude"] for point in route["points"]) == pytest.approx(75, abs=0.5)
    assert page.send(type="undo")["refused"] is None

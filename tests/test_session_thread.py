import json
import threading
import time

import pytest

from omyn.data import first_scenario
from omyn.desktop.session_thread import SessionThread
from omyn.session import Session


class Page:
    """Сторінка для тесту: надсилає команди й пам'ятає все, що почула."""

    def __init__(self, session: Session) -> None:
        self.heard = []
        self.threads = set()
        self._news = threading.Condition()
        self._number = 0
        self.thread = SessionThread(session, self._hear)
        self.thread.start()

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
def open_page():
    pages = []

    def opened(session: Session) -> Page:
        pages.append(Page(session))
        return pages[-1]

    yield opened
    for page in pages:
        page.thread.finish()
        assert not page.thread.is_alive()


def test_opened_page_gets_everything_and_then_the_answer(open_page):
    page = open_page(Session(first_scenario()))
    page.send(type="open")
    assert [message["type"] for message in page.heard] == ["hello", "scene", "frame", "reply"]


def test_flight_goes_in_real_time_in_its_own_thread(open_page):
    page = open_page(Session(first_scenario()))
    page.send(type="start")
    began = time.monotonic()
    page.wait(lambda message: message.get("time", 0) >= 1)
    assert 0.9 < time.monotonic() - began < 1.6
    assert page.threads == {"session"}
    steps = [round(frame["time"] / 0.05) for frame in page.frames()]
    assert steps == list(range(len(steps)))  # жодного кроку не пропущено


def test_slow_program_flies_slower_but_the_same(open_page):
    class Slow(Session):
        def advance(self):
            time.sleep(0.08)
            return super().advance()

    page = open_page(Slow(first_scenario()))
    page.send(type="start")
    page.wait(lambda message: message.get("time", 0) >= 0.5)
    page.send(type="pause")
    expected = Session(first_scenario())
    expected_places = [[one.x for one in expected.advance().aircraft] for _ in range(10)]
    assert [[one["x"] for one in frame["aircraft"]] for frame in page.frames()[1:11]] == expected_places


def test_nothing_comes_while_paused(open_page):
    page = open_page(Session(first_scenario()))
    page.send(type="start")
    page.send(type="pause")
    heard = len(page.heard)
    time.sleep(0.2)
    assert len(page.heard) == heard


def test_refusal_has_a_reason(open_page):
    page = open_page(Session(first_scenario()))
    assert page.send(type="pause")["refused"] == "not_flying"
    assert page.send(type="mark", aircraft="a1")["refused"] is None


def test_nonsense_does_not_stop_the_program(open_page):
    page = open_page(Session(first_scenario()))
    page.thread.ask("не json")
    page.wait(lambda message: message.get("code") == "bad_message")
    assert page.send(type="start")["refused"] is None


def test_error_in_the_program_pauses_the_flight(open_page):
    class Broken(Session):
        def advance(self):
            if self._flight.step == 3:
                raise ZeroDivisionError
            return super().advance()

    page = open_page(Broken(first_scenario()))
    page.send(type="start")
    page.wait(lambda message: message.get("code") == "internal")
    page.wait(lambda message: message.get("state") == "paused")
    assert page.send(type="stop")["refused"] is None  # програма жива


def test_command_that_broke_the_program_still_gets_its_answer(open_page):
    class Broken(Session):
        def execute(self, command):
            if command.type == "mark":
                raise ZeroDivisionError
            return super().execute(command)

    page = open_page(Broken(first_scenario()))
    page.send(type="start")
    assert page.send(type="mark", aircraft="a1")["refused"] == "internal"
    assert page.frames()[-1]["state"] == "paused"
    assert page.send(type="start")["refused"] is None

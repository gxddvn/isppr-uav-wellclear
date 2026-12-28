"""
Записані польоти для сторінки-прев'ю: п'ять готових сценаріїв, які вона грає у звичайному браузері без програми.

Рахує їх та сама сесія, що й у програмі, у режимі «маневрує сама». Тож той самий політ побачить кожен, хто відкриє
сценарій у програмі, вибере цей режим і натисне «Старт». Запис триває, доки всі, хто маневрував, повернуть на маршрут.
"""

import gzip
from dataclasses import replace

from omyn.contract.messages import ProgramMessage
from omyn.contract.messages import write_program as write
from omyn.core.world import Control
from omyn.data.demos import DEMOS, Demo
from omyn.session import Event, Events, Session, commands
from omyn.session.updates import EventCode

AFTER_RETURN_S = 15  # стільки ще дивимося після останнього повороту на маршрут: видно, що розійшлися
LONGEST_S = 300  # довше ніхто не дивитиметься: такий сценарій для прев'ю не годиться


def recording(demo: Demo) -> list[ProgramMessage]:
    """Усе, що сесія каже сторінці, від відкритої сцени до кінця запису. Перший знімок — ще до старту."""
    session = Session(replace(DEMOS[demo], control=Control.ACT))
    messages: list[ProgramMessage] = [*session.everything(), *session.execute(commands.Start()).updates]
    events: tuple[Event, ...] = ()
    while (time := session.frame().time) < _end(events):
        if time > LONGEST_S:
            raise RuntimeError(f"{demo}: за {LONGEST_S} с не розійшлися")
        news = session.advance()
        events = next((one.events for one in news if isinstance(one, Events)), events)
        messages += [*news, session.frame()]
    return messages


def _end(events: tuple[Event, ...]) -> float:
    """Коли закінчити. Доки хтось маневрує або ще ніхто не починав, кінця немає."""
    away: set[str] = set()
    back = float("inf")
    for event in events:
        if event.code is EventCode.MANEUVER:
            away.add(event.one)
        elif event.code is EventCode.RETURN:
            away.discard(event.one)
            back = event.time
    return float("inf") if away else back + AFTER_RETURN_S


def text(demo: Demo) -> str:
    """Запис рядками: одне повідомлення — один рядок."""
    return "".join(f"{write(message)}\n" for message in recording(demo))


def packed(recorded: str) -> bytes:
    return gzip.compress(recorded.encode(), mtime=0)  # без дати: той самий політ — той самий файл


def unpacked(file: bytes) -> str:
    return gzip.decompress(file).decode()

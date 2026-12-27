"""
Потік сесії: по черзі виконує команди й робить кроки політу. Те, що не політ і не правки, передає в Desk.

Окремий, бо поки Python рахує в потоці вікна, сцена стоїть. Qt тут немає, тож потік можна перевірити без вікна.
"""

import logging
import queue
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter as now  # monotonic у Windows рахує кроками по 16 мс

from omyn.contract import (
    DeskCommand,
    DeskRefusal,
    Hello,
    Open,
    Outside,
    PageMessage,
    Problem,
    ProblemCode,
    ProgramMessage,
    Reply,
    read_page,
)
from omyn.contract import write_program as write
from omyn.core.config import STEP_S
from omyn.desktop.about import VERSION
from omyn.desktop.city_thread import CityNews
from omyn.desktop.desk import CloseWindow, Desk, DeskRefused, Done, NeedFile, ShowOutside
from omyn.session import Refused

logger = logging.getLogger(__name__)


Chosen = Callable[[Path | None], None]  # шлях, який вибрала людина. None — передумала


class SessionThread(threading.Thread):
    def __init__(
        self,
        desk: Desk,
        deliver: Callable[[str], None],
        choose_file: Callable[[NeedFile, Chosen], None] = lambda need, chosen: chosen(None),
        close_window: Callable[[], None] = lambda: None,
        show_outside: Callable[[Outside], None] = lambda what: None,
    ) -> None:
        """
        deliver отримує готові повідомлення для сторінки, choose_file показує системне вікно, close_window закриває
        програму, show_outside відкриває теку чи сайт. Викликаємо їх із цього потоку, і чекати вони не мають. Відповідь
        chosen може прийти з будь-якого.
        """
        super().__init__(name="session", daemon=True)
        self._choose_file = choose_file
        self._close_window = close_window
        self._show_outside = show_outside
        self._desk = desk
        self._session = desk.session
        self._deliver = deliver
        self._inbox: queue.SimpleQueue[str | Callable[[], None] | None] = queue.SimpleQueue()
        self._next_frame = 0.0
        desk.go_online(lambda news: self._inbox.put(lambda: self._hear(news)))

    def ask(self, text: str) -> None:
        """Передати повідомлення від сторінки. Не чекає, поки його виконають."""
        self._inbox.put(text)

    def finish(self) -> None:
        self._inbox.put(None)
        self.join(timeout=2)

    def run(self) -> None:
        while True:
            wait = max(0.0, self._next_frame - now()) if self._session.flying else None
            try:
                text = self._inbox.get(timeout=wait)  # спершу команди: інакше на важкому польоті «Пауза» не спрацює
            except queue.Empty:
                self._fly()
                continue
            if text is None:
                return
            if callable(text):
                text()
            else:
                self._read(text)

    def _fly(self) -> None:
        """
        Кроки до наступного знімка. На швидкості ×8 їх вісім, а на ×0,5 один, але вдвічі рідше: довжина кроку завжди
        та сама, тому й політ той самий.
        """
        steps = self._steps
        # Не встигаємо — політ іде повільніше, але жодного кроку не пропускаємо
        self._next_frame = max(self._next_frame + steps * STEP_S / self._session.rate, now())
        try:
            for _ in range(steps):
                self._send(*self._session.advance())  # одразу: якщо зламається наступний крок, ці новини вже там
        except Exception:
            self._pause_after_error()
            self._send(Problem(code=ProblemCode.INTERNAL))
        self._send(self._session.frame())

    @property
    def _steps(self) -> int:
        return max(round(self._session.rate), 1)

    def _read(self, text: str) -> None:
        try:
            message = read_page(text)
        except ValueError:
            logger.exception("Незрозуміле повідомлення від сторінки: %.200s", text)
            self._send(Problem(code=ProblemCode.BAD_MESSAGE))
            return
        before = self._session.flying, self._session.rate
        self._execute(message)
        if self._session.flying and before != (True, self._session.rate):
            self._next_frame = now() + self._steps * STEP_S / self._session.rate

    def _execute(self, message: PageMessage) -> None:
        with self._answering(message.number):
            command = message.command
            if isinstance(command, Open):
                self._send(Hello(VERSION), *self._desk.everything(), Reply(message.number))
            elif isinstance(command, DeskCommand):
                self._finish(message.number, self._desk.execute(command))
            else:
                done = self._session.execute(command)
                self._send(*done.updates, Reply(message.number, created=done.created))

    def _finish(self, number: int, done: Done) -> None:
        """Відповідь сторінці. Якщо треба вибрати файл, то лише коли людина вибере: доти політ триває."""
        match done:
            case NeedFile():
                self._choose_file(done, lambda path: self._inbox.put(lambda: self._chosen(number, done, path)))
            case CloseWindow():
                self._send(Reply(number))
                self._close_window()
            case ShowOutside(what=what):
                self._show_outside(what)
                self._send(Reply(number))
            case _:
                self._send(*done, Reply(number))

    def _chosen(self, number: int, need: NeedFile, path: Path | None) -> None:
        with self._answering(number):
            if path is None:
                raise DeskRefused(DeskRefusal.NOT_CHOSEN)
            self._send(*need.then(path), Reply(number))

    def _hear(self, news: CityNews) -> None:
        try:
            self._send(*self._desk.hear(news))
        except Exception:
            self._pause_after_error()
            self._send(self._session.frame(), Problem(code=ProblemCode.INTERNAL))

    @contextmanager
    def _answering(self, number: int) -> Iterator[None]:
        """На кожну команду сторінка отримує відповідь, навіть коли зламалося саме виконання."""
        try:
            yield
        except Refused as refused:
            self._send(Reply(number, refused=refused.reason, least=refused.least, most=refused.most))
        except DeskRefused as refused:
            self._send(Reply(number, refused=refused.reason))
        except Exception:
            self._pause_after_error()
            self._send(self._session.frame(), Reply(number, refused=ProblemCode.INTERNAL))

    def _send(self, *messages: ProgramMessage) -> None:
        for message in messages:
            self._deliver(write(message))

    def _pause_after_error(self) -> None:
        """Помилка в програмі ставить політ на паузу, а не вбиває потік: інакше вікно мовчки перестало б відповідати."""
        logger.exception("Помилка в сесії")
        self._session.hold()

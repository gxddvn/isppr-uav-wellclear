"""
Потік сесії: по черзі виконує команди й робить кроки політу. Те, що не політ і не правки, передає в Desk.

Окремий, бо поки Python рахує в потоці вікна, сцена стоїть. Qt тут немає, тож потік можна перевірити без вікна.
"""

import logging
import queue
import threading
from collections.abc import Callable
from time import perf_counter as now  # monotonic у Windows рахує кроками по 16 мс

from omyn.contract import (
    DeskCommand,
    Hello,
    Open,
    PageMessage,
    Problem,
    ProblemCode,
    ProgramMessage,
    Reply,
    read_page,
)
from omyn.contract import write_program as write
from omyn.core.config import STEP_S
from omyn.desktop.desk import Desk, DeskRefused
from omyn.session import Refused

logger = logging.getLogger(__name__)


class SessionThread(threading.Thread):
    def __init__(self, desk: Desk, deliver: Callable[[str], None]) -> None:
        """deliver отримує готові повідомлення для сторінки. Викликаємо його з цього потоку."""
        super().__init__(name="session", daemon=True)
        self._desk = desk
        self._session = desk.session
        self._deliver = deliver
        self._inbox: queue.SimpleQueue[str | None] = queue.SimpleQueue()
        self._next_frame = 0.0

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
        try:
            if isinstance(message.command, Open):
                self._send(Hello(), *self._desk.everything(), *self._session.everything(), Reply(message.number))
                return
            if isinstance(message.command, DeskCommand):
                self._send(*self._desk.execute(message.command), Reply(message.number))
                return
            done = self._session.execute(message.command)
            self._send(*done.updates, Reply(message.number, created=done.created))
        except Refused as refused:
            reply = Reply(message.number, refused=refused.reason, least=refused.least, most=refused.most)
            self._send(reply)
        except DeskRefused as refused:
            self._send(Reply(message.number, refused=refused.reason))
        except Exception:
            self._pause_after_error()
            self._send(self._session.frame(), Reply(message.number, refused=ProblemCode.INTERNAL))

    def _send(self, *messages: ProgramMessage) -> None:
        for message in messages:
            self._deliver(write(message))

    def _pause_after_error(self) -> None:
        """Помилка в програмі ставить політ на паузу, а не вбиває потік: інакше вікно мовчки перестало б відповідати."""
        logger.exception("Помилка в сесії")
        self._session.hold()

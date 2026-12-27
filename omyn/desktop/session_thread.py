"""
Потік сесії: по черзі виконує команди й робить кроки політу.

Окремий, бо поки Python рахує в потоці вікна, сцена стоїть. Qt тут немає, тож потік можна перевірити без вікна.
"""

import logging
import queue
import threading
from collections.abc import Callable
from time import perf_counter as now  # monotonic у Windows рахує кроками по 16 мс

from omyn.contract import Hello, Open, PageMessage, Problem, ProblemCode, ProgramMessage, Reply, read_page
from omyn.contract import write_program as write
from omyn.core.config import STEP_S
from omyn.session import Refused, Session

logger = logging.getLogger(__name__)


class SessionThread(threading.Thread):
    def __init__(self, session: Session, deliver: Callable[[str], None]) -> None:
        """deliver отримує готові повідомлення для сторінки. Викликаємо його з цього потоку."""
        super().__init__(name="session", daemon=True)
        self._session = session
        self._deliver = deliver
        self._inbox: queue.SimpleQueue[str | None] = queue.SimpleQueue()
        self._next_step = 0.0

    def ask(self, text: str) -> None:
        """Передати повідомлення від сторінки. Не чекає, поки його виконають."""
        self._inbox.put(text)

    def finish(self) -> None:
        self._inbox.put(None)
        self.join(timeout=2)

    def run(self) -> None:
        while True:
            wait = max(0.0, self._next_step - now()) if self._session.flying else None
            try:
                text = self._inbox.get(timeout=wait)  # спершу команди: інакше на важкому польоті «Пауза» не спрацює
            except queue.Empty:
                # Не встигаємо — політ іде повільніше, але жодного кроку не пропускаємо: результат той самий
                self._next_step = max(self._next_step + STEP_S, now())
                self._step()
                continue
            if text is None:
                return
            self._read(text)

    def _step(self) -> None:
        try:
            frame = self._session.advance()
        except Exception:
            self._pause_after_error()
            self._send(Problem(code=ProblemCode.INTERNAL), self._session.frame())
        else:
            self._send(frame)

    def _read(self, text: str) -> None:
        try:
            message = read_page(text)
        except ValueError:
            logger.exception("Незрозуміле повідомлення від сторінки: %.200s", text)
            self._send(Problem(code=ProblemCode.BAD_MESSAGE))
            return
        flew = self._session.flying
        self._execute(message)
        if self._session.flying and not flew:
            self._next_step = now() + STEP_S

    def _execute(self, message: PageMessage) -> None:
        if isinstance(message.command, Open):
            self._send(Hello(), self._session.scene(), self._session.frame(), Reply(message.number))
            return
        try:
            updates = self._session.execute(message.command)
        except Refused as refused:
            self._send(Reply(message.number, refused=refused.reason))
        except Exception:
            self._pause_after_error()
            self._send(self._session.frame(), Reply(message.number, refused=ProblemCode.INTERNAL))
        else:
            self._send(*updates, Reply(message.number))

    def _send(self, *messages: ProgramMessage) -> None:
        for message in messages:
            self._deliver(write(message))

    def _pause_after_error(self) -> None:
        """Помилка в програмі ставить політ на паузу, а не вбиває потік: інакше вікно мовчки перестало б відповідати."""
        logger.exception("Помилка в сесії")
        self._session.hold()

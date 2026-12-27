"""
Зразки повідомлень: справжній записаний політ і по одній команді кожного виду.

Обидві мови перевіряють себе на тих самих зразках: Python їх читає, TypeScript звіряє з типами.
Записаний політ ще й показує сторінку у звичайному браузері, без програми.
"""

from omyn.contract.messages import PAGE, Hello, Open, PageMessage, Problem, ProblemCode, ProgramMessage, Reply
from omyn.contract.messages import write_program as write
from omyn.contract.typescript import HEADER
from omyn.data import first_scenario
from omyn.session import Command, Mark, Pause, Refusal, Session, Start, Stop

STEPS = 100  # 5 секунд польоту


def commands() -> list[PageMessage]:
    asked: list[Open | Command] = [Open(), Start(), Mark(aircraft="a1"), Pause(), Stop()]
    return [PageMessage(number=number, command=command) for number, command in enumerate(asked, start=1)]


def flight() -> list[ProgramMessage]:
    """Знімки одного польоту, від старту."""
    session = Session(first_scenario())
    return [*session.execute(Start()), *(session.advance() for _ in range(STEPS))]


def others() -> list[ProgramMessage]:
    """Решта повідомлень, по одному кожного виду."""
    session = Session(first_scenario())
    return [
        Hello(),
        session.scene(),
        *session.execute(Mark(aircraft="a1")),
        Reply(number=1),
        Reply(number=2, refused=Refusal.NOT_FLYING),
        Problem(code=ProblemCode.INTERNAL),
    ]


def samples() -> str:
    """Файл ui/link/samples.ts."""
    return "\n".join(
        [
            HEADER,
            'import type { Frame, PageMessage, ProgramMessage } from "./contract";\n',
            _list("commands", "PageMessage", [PAGE.dump_json(command).decode() for command in commands()]),
            _list("messages", "ProgramMessage", [write(message) for message in others()]),
            _list("flight", "Frame", [write(message) for message in flight()]),
        ]
    )


def _list(name: str, kind: str, items: list[str]) -> str:
    return "\n".join([f"export const {name}: readonly {kind}[] = [", *(f"  {item}," for item in items), "];\n"])

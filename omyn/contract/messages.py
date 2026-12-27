"""
Від сторінки йдуть команди з номером, від програми — відповіді на них, знімки й події.

Самі команди, знімки й події описано в сесії. Тут лише те, що потрібне для розмови зі сторінкою.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter

from omyn.core.world import FaultCode
from omyn.session import Command, Refusal, Update

CONTRACT_VERSION = 1  # зростає, коли стара сторінка вже не зрозуміє нову програму


@dataclass(frozen=True, slots=True)
class Open:
    """Сторінка відкрилася й чекає на все, що треба показати."""

    type: Literal["open"] = "open"


@dataclass(frozen=True, slots=True)
class PageMessage:
    number: int  # з цим номером прийде відповідь
    command: Annotated[Open | Command, Field(discriminator="type")]


@dataclass(frozen=True, slots=True)
class Hello:
    """Перше, що чує сторінка."""

    contract: int = CONTRACT_VERSION
    type: Literal["hello"] = "hello"


class ProblemCode(StrEnum):
    BAD_MESSAGE = "bad_message"  # сторінка надіслала те, чого програма не розуміє
    INTERNAL = "internal"  # помилка в самій програмі, подробиці в журналі


@dataclass(frozen=True, slots=True)
class Reply:
    """Команду виконано, або чому ні."""

    number: int
    refused: Refusal | FaultCode | ProblemCode | None = None
    least: float | None = None  # дозволені межі, якщо відмовлено через число
    most: float | None = None
    created: str | None = None  # номер об'єкта, якого додала команда
    type: Literal["reply"] = "reply"


@dataclass(frozen=True, slots=True)
class Problem:
    """Помилка, яка не є відповіддю на команду."""

    code: ProblemCode
    type: Literal["problem"] = "problem"


ProgramMessage = Hello | Update | Reply | Problem

PAGE: TypeAdapter[PageMessage] = TypeAdapter(PageMessage)
PROGRAM: TypeAdapter[ProgramMessage] = TypeAdapter(Annotated[ProgramMessage, Field(discriminator="type")])


def read_page(text: str) -> PageMessage:
    """Команда від сторінки. Незрозуміла — pydantic.ValidationError, це ValueError."""
    return PAGE.validate_json(text)


def write_program(message: ProgramMessage) -> str:
    return PROGRAM.dump_json(message).decode()
